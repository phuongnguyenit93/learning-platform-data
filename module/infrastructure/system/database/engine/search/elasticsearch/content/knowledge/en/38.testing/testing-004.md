# Kiểm thử truy vấn với bộ kết quả kỳ vọng và các trường hợp biên

Một truy vấn Elasticsearch có thể trả về HTTP 200 nhưng vẫn sai với yêu cầu nghiệp vụ: thiếu document, thừa document, sắp xếp không ổn định, lọc nhầm document có field null hoặc ghép điều kiện nested sai. Vì vậy, kiểm thử truy vấn cần xác nhận cả tập kết quả, thứ tự khi thứ tự là một phần của hợp đồng, metadata của response và hành vi ở các ranh giới dữ liệu.

Bài học này xây dựng một bộ dữ liệu sản phẩm cố định rồi kiểm tra các truy vấn bằng kết quả kỳ vọng. Các ví dụ dùng Elasticsearch thật qua Testcontainers, Java API Client và một phần Spring Data Elasticsearch. Cách làm áp dụng cho full-text search, filter, range, nested query, pagination và aggregation.

## 1. Mục tiêu của kiểm thử truy vấn

Một bài kiểm thử truy vấn tốt trả lời được bốn câu hỏi:

1. Truy vấn có tìm đúng document theo yêu cầu không?
2. Truy vấn có loại đúng document không phù hợp không?
3. Kết quả có đúng thứ tự, tổng số, aggregation và metadata mà API công bố không?
4. Hành vi có còn đúng ở trường hợp biên như tập lọc rỗng, field thiếu, null, ngày ở đúng ranh giới, giá trị trùng hoặc nhiều phần tử nested không?

Không nên chỉ kiểm tra response khác null hoặc HTTP status bằng 200. Với một truy vấn trả sai 0 kết quả, sai 1 document hoặc sai thứ tự, ứng dụng vẫn có thể chạy hoàn toàn bình thường.

## 2. Chọn đúng tầng kiểm thử

| Tầng | Điều cần kiểm tra | Công cụ phù hợp |
|---|---|---|
| Unit test | Quy tắc chuyển input thành Query DSL, allowlist field, default sort, xử lý input rỗng | JUnit, AssertJ, Mockito |
| Integration test | Mapping, analyzer, Query DSL, nested semantics, range, sort, pagination, aggregation | Elasticsearch thật, Testcontainers |
| API contract test | JSON response, total hits, thứ tự, lỗi validation, status code | Spring Boot test, MockMvc/WebTestClient |
| Performance test | Throughput, latency, cardinality, concurrency, query cost | Công cụ load test và cluster riêng |

Mock Elasticsearch client chỉ xác nhận ứng dụng đã gọi một method hoặc tạo một request. Nó không chứng minh Elasticsearch hiểu analyzer, mapping hoặc Query DSL như kỳ vọng. Những kiểm tra về semantics truy vấn phải chạy trên Elasticsearch thật.

## 3. Thiết kế fixture cố định

Fixture là bộ document nhỏ, có ID ổn định và được chọn để phân biệt rõ từng điều kiện. Ví dụ dùng năm sản phẩm:

| ID | Tên | Category | Price | Active | Created at (UTC) |
|---|---|---|---:|---|---|
| SKU-101 | Cà phê Arabica | beverage | 120 | true | 2025-01-10 09:00 |
| SKU-102 | Trà xanh | beverage | 80 | true | 2025-01-11 00:00 |
| SKU-103 | Máy xay cà phê | appliance | 950 | true | 2025-01-12 12:00 |
| SKU-104 | Cà phê Robusta | beverage | 90 | false | 2025-01-10 23:59:59 |
| SKU-105 | Cà phê Decaf | beverage | 120 | true | 2025-01-10 10:00 |

Các document còn có tags, description và variants dạng nested. Bộ fixture được thiết kế có chủ đích:

- SKU-101 và SKU-105 có cùng giá để kiểm tra tie-breaker khi sort.
- SKU-102 có description là chuỗi rỗng.
- SKU-104 có description là null.
- SKU-101 có hai variant: black/250g và brown/500g. Không có variant black/500g.
- SKU-104 không active để kiểm tra điều kiện boolean.
- SKU-102 nằm đúng thời điểm kết thúc của một khoảng ngày.
- Tên sản phẩm có dấu tiếng Việt để kiểm tra analyzer.

Dữ liệu phải đủ nhỏ để có thể tính kết quả bằng tay. Khi thêm fixture, hãy cập nhật bảng expected result cùng test; không để bộ dữ liệu thay đổi mà assertion vẫn dùng kết quả cũ.

## 4. Mapping là một phần của điều kiện kiểm thử

Query test chỉ có ý nghĩa khi mapping giống với mapping mà ứng dụng dự kiến dùng. Cùng một chuỗi có thể được tìm kiếm khác nhau tùy field là keyword hay text, analyzer, normalizer và nested mapping.

Ví dụ mapping:

~~~http
PUT products-query-test
Content-Type: application/json

{
  "settings": {
    "analysis": {
      "analyzer": {
        "vi_folded": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "name": { "type": "text", "analyzer": "vi_folded" },
      "category": { "type": "keyword" },
      "price": { "type": "double" },
      "active": { "type": "boolean" },
      "createdAt": { "type": "date" },
      "description": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "variants": {
        "type": "nested",
        "properties": {
          "color": { "type": "keyword" },
          "size": { "type": "keyword" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
~~~

Ở đây:

- name là text và được phân tích bằng analyzer chuyển chữ thường, bỏ dấu.
- category, sku, tags, description và thuộc tính của variants là keyword.
- price là double; active là boolean; createdAt là date.
- variants là nested để các điều kiện color/size phải khớp trên cùng một phần tử.

Nếu mapping production thay đổi, hãy kiểm tra lại fixture và test. Không tái sử dụng một index cũ với mapping không còn giống cấu hình hiện tại.

## 5. Tạo Elasticsearch test instance bằng Testcontainers

Integration test nên chạy trên một phiên bản Elasticsearch được cố định, gần với phiên bản production. Testcontainers tạo và hủy container cùng vòng đời test, tránh phụ thuộc vào cluster dùng chung trên máy developer.

Các dependency Maven thường dùng:

~~~xml
<dependencies>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>elasticsearch</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
</dependencies>
~~~

Quản lý version Testcontainers bằng BOM trong dependency management của dự án. Không trộn các module Testcontainers ở những version khác nhau.

Ví dụ cấu hình Spring Boot test:

~~~java
import org.junit.jupiter.api.Test;
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.elasticsearch.ElasticsearchContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers(disabledWithoutDocker = true)
@SpringBootTest
class ProductSearchQueryIT {

    @Container
    static final ElasticsearchContainer ELASTICSEARCH =
        new ElasticsearchContainer(
            DockerImageName.parse(
                "docker.elastic.co/elasticsearch/elasticsearch:8.18.1"
            )
        ).withEnv("xpack.security.enabled", "false");

    @DynamicPropertySource
    static void elasticsearchProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.elasticsearch.uris",
            ELASTICSEARCH::getHttpHostAddress);
    }

    @Autowired
    ElasticsearchClient client;
}
~~~

Ví dụ dùng image 8.18.1 để minh họa và tắt security trong container test để tập trung vào query semantics. Kiểm thử authentication/TLS cần một cấu hình riêng. Hãy thay bằng version đã chọn cho dự án và xác nhận tương thích với Spring Data Elasticsearch/Spring Boot. Docker phải sẵn sàng để chạy test.

## 6. Tạo index riêng cho từng test

Không để nhiều test cùng ghi vào một index cố định nếu test có thể chạy song song. Dùng index name duy nhất theo test, tạo mapping trước khi nạp fixture và xóa index sau khi test kết thúc.

~~~java
import java.io.IOException;
import java.io.StringReader;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

private String index;

@BeforeEach
void createIndex() throws IOException {
    index = "products-query-it-" +
        UUID.randomUUID().toString().replace("-", "");

    client.indices().create(request -> request
        .index(index)
        .withJson(new StringReader(MAPPING_JSON))
    );
}

@AfterEach
void deleteIndex() throws IOException {
    if (index != null) {
        client.indices().delete(request -> request.index(index));
    }
}
~~~

Khai báo MAPPING_JSON bằng JSON settings và mappings ở phần trước, ví dụ dùng Java text block. Cách tạo index ngẫu nhiên giúp test độc lập, có thể chạy lại và không đọc nhầm dữ liệu của test khác.

Nếu dùng một index cố định để tiết kiệm thời gian, phải tuần tự hóa các test dùng index đó và xóa toàn bộ fixture trước mỗi lần chạy. Không chạy song song trên cùng một index có dữ liệu mutable.

## 7. Nạp fixture và chờ dữ liệu có thể search

Bulk API phù hợp để nạp nhiều document trong test. Chọn refresh policy rõ ràng. Có thể dùng refresh=wait_for trong bulk request hoặc gọi refresh sau khi nạp.

Ví dụ document model:

~~~java
import java.util.List;

public record Variant(
    String color,
    String size,
    int stock
) {}

public record ProductDocument(
    String sku,
    String name,
    String category,
    double price,
    boolean active,
    String createdAt,
    String description,
    List<String> tags,
    List<Variant> variants
) {}
~~~

Nạp fixture:

~~~java
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import static org.assertj.core.api.Assertions.assertThat;

BulkResponse response = client.bulk(bulk -> bulk
    .refresh(Refresh.WaitFor)
    .operations(op -> op.index(i -> i.index(index).id("SKU-101")
        .document(new ProductDocument(
            "SKU-101", "Cà phê Arabica", "beverage", 120, true,
            "2025-01-10T09:00:00Z", "Hạt Arabica",
            List.of("coffee", "arabica"),
            List.of(
                new Variant("black", "250g", 8),
                new Variant("brown", "500g", 0)
            )
        )))
    )
    .operations(op -> op.index(i -> i.index(index).id("SKU-102")
        .document(new ProductDocument(
            "SKU-102", "Trà xanh", "beverage", 80, true,
            "2025-01-11T00:00:00Z", "",
            List.of("tea", "green"),
            List.of(new Variant("green", "100g", 5))
        )))
    )
    .operations(op -> op.index(i -> i.index(index).id("SKU-103")
        .document(new ProductDocument(
            "SKU-103", "Máy xay cà phê", "appliance", 950, true,
            "2025-01-12T12:00:00Z", "Máy xay",
            List.of("appliance", "coffee"),
            List.of(new Variant("black", "1L", 2))
        )))
    )
    .operations(op -> op.index(i -> i.index(index).id("SKU-104")
        .document(new ProductDocument(
            "SKU-104", "Cà phê Robusta", "beverage", 90, false,
            "2025-01-10T23:59:59Z", null,
            List.of("coffee", "robusta"),
            List.of(new Variant("brown", "250g", 10))
        )))
    )
    .operations(op -> op.index(i -> i.index(index).id("SKU-105")
        .document(new ProductDocument(
            "SKU-105", "Cà phê Decaf", "beverage", 120, true,
            "2025-01-10T10:00:00Z", "Không caffeine",
            List.of("coffee", "decaf"),
            List.of(new Variant("black", "250g", 4))
        )))
    )
);

assertThat(response.errors()).isFalse();
~~~

Đoạn code giả định class có các import Java API Client và AssertJ tương ứng. Trong dự án thực tế, có thể đưa fixture vào factory method để các test chỉ khai báo phần dữ liệu cần thay đổi.

Không dùng Thread.sleep() để chờ refresh. Dùng refresh=wait_for hoặc API refresh rõ ràng để test có tính xác định.

## 8. Viết assertion trên tập ID kỳ vọng

Với query không yêu cầu thứ tự, so sánh tập ID theo kiểu không phụ thuộc thứ tự. Với query có sort, so sánh danh sách theo đúng thứ tự.

Ví dụ helper:

~~~java
import java.util.List;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

private List<String> ids(SearchResponse<ProductDocument> response) {
    return response.hits().hits().stream()
        .map(Hit::id)
        .toList();
}
~~~

Một truy vấn filter có kết quả kỳ vọng:

~~~java
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;
import static org.assertj.core.api.Assertions.assertThat;

SearchResponse<ProductDocument> response = client.search(search -> search
    .index(index)
    .query(q -> q.bool(b -> b
        .filter(f -> f.term(t -> t.field("active")
            .value(FieldValue.of(true))))
        .filter(f -> f.term(t -> t.field("category")
            .value(FieldValue.of("beverage"))))
        .filter(f -> f.range(r -> r.number(n -> n
            .field("price")
            .gte(100.0)
            .lte(150.0)
        )))
    ))
    .sort(s -> s.field(f -> f.field("sku").order(SortOrder.Asc))),
    ProductDocument.class
);

assertThat(ids(response))
    .containsExactly("SKU-101", "SKU-105");
assertThat(response.hits().total().value()).isEqualTo(2L);
~~~

Kết quả đúng là SKU-101 và SKU-105 vì cả hai active, thuộc beverage và có giá trong khoảng 100 đến 150. SKU-104 bị loại vì inactive; SKU-102 vì giá thấp; SKU-103 vì category khác và giá cao.

## 9. Bảng expected result dùng làm oracle

Với fixture ở trên, các kết quả sau có thể được tính trước:

| Điều kiện | Expected IDs |
|---|---|
| category = beverage | SKU-101, SKU-102, SKU-104, SKU-105 |
| active = true | SKU-101, SKU-102, SKU-103, SKU-105 |
| active = true AND price từ 100 đến 150 | SKU-101, SKU-105 |
| match name với cụm ca phe | SKU-101, SKU-103, SKU-104, SKU-105 |
| tags chứa arabica hoặc decaf | SKU-101, SKU-105 |
| createdAt từ 2025-01-10 inclusive đến 2025-01-11 exclusive | SKU-101, SKU-104, SKU-105 |
| description tồn tại theo keyword mapping | SKU-101, SKU-102, SKU-103, SKU-105 |
| nested color=brown AND size=500g | SKU-101 |
| nested color=black AND size=500g | Không có document |

Bảng này là oracle của test suite. Nếu một truy vấn thay đổi expected IDs, cần xem đó là thay đổi hợp đồng và review nguyên nhân, không cập nhật expected values chỉ để làm test xanh.

## 10. Kiểm thử exact match và full-text match

### 10.1. Keyword query

Field keyword phù hợp với so khớp chính xác, lọc category, ID, tag hoặc trạng thái. Dùng term query:

~~~http
POST products-query-test/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "category": "beverage"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Expected IDs: SKU-101, SKU-102, SKU-104, SKU-105.

Không dùng term query để tìm từ trong text field đã phân tích. Term query không tự áp dụng analyzer như match query.

### 10.2. Full-text query

Với analyzer vi_folded, chuỗi có dấu Cà phê được chuẩn hóa thành token ca và phe. Có thể kiểm tra trực tiếp analyzer:

~~~http
POST products-query-test/_analyze
Content-Type: application/json

{
  "analyzer": "vi_folded",
  "text": "Cà phê"
}
~~~

Expected tokens: ca, phe. Nếu analyzer thay đổi, query tiếng Việt có thể thay đổi kết quả dù code Query DSL không đổi.

Kiểm tra match query:

~~~http
POST products-query-test/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "ca phe"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Expected IDs: SKU-101, SKU-103, SKU-104, SKU-105. SKU-103 có tên Máy xay cà phê nên cũng chứa cả hai token sau khi phân tích.

### 10.3. Các trường hợp biên của text

- Chuỗi chỉ có khoảng trắng.
- Chuỗi rỗng.
- Chữ hoa/chữ thường.
- Có dấu và không dấu.
- Ký tự Unicode kết hợp dấu.
- Dấu câu, dấu gạch nối và ký tự đặc biệt.
- Cụm từ đảo thứ tự.
- Một token rất phổ biến hoặc không có token nào.

Kiểm thử riêng match, match_phrase và simple_query_string nếu ứng dụng hỗ trợ các kiểu tìm kiếm khác nhau. Đừng giả định chúng có cùng semantics.

## 11. Kiểm thử bool query và minimum_should_match

Một lỗi thường gặp là hiểu nhầm should luôn là điều kiện bắt buộc. Trong bool query, nếu có must hoặc filter, should mặc định có thể chỉ đóng vai trò tăng điểm; số lượng should bắt buộc mặc định là 0.

Ví dụ chỉ lọc active và thêm should category beverage:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } }
      ],
      "should": [
        { "term": { "category": "beverage" } }
      ]
    }
  }
}
~~~

Với fixture hiện tại, kết quả vẫn gồm SKU-101, SKU-102, SKU-103 và SKU-105. SKU-103 vẫn khớp vì should là optional.

Nếu yêu cầu category phải là beverage, thêm minimum_should_match:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "active": true } }
      ],
      "should": [
        { "term": { "category": "beverage" } }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

Expected IDs: SKU-101, SKU-102, SKU-105. Hãy có test riêng cho bool query có filter/must kết hợp should để phát hiện lỗi logic này.

## 12. Kiểm thử nested query và lỗi ghép chéo object

Nếu variants là nested, mỗi phần tử được index như một nested document độc lập. Điều kiện màu và kích thước phải khớp trong cùng một variant.

SKU-101 có:

- Variant A: black, 250g.
- Variant B: brown, 500g.

Truy vấn đúng:

~~~json
{
  "query": {
    "nested": {
      "path": "variants",
      "query": {
        "bool": {
          "filter": [
            { "term": { "variants.color": "black" } },
            { "term": { "variants.size": "500g" } }
          ]
        }
      }
    }
  }
}
~~~

Expected result: không có document. Không có variant nào đồng thời black và 500g.

Đổi color thành brown thì expected ID là SKU-101. Đây là cặp test quan trọng để phân biệt nested mapping với object mapping thông thường, nơi các điều kiện có thể khớp ở hai phần tử khác nhau.

## 13. Kiểm thử null, missing và empty string

Elasticsearch không xem null, missing và chuỗi rỗng là cùng một trạng thái:

| Giá trị trong document | Với field keyword |
|---|---|
| Field không được gửi | Không có indexed value |
| Field có null | Không có indexed value, trừ khi mapping có null_value |
| Field là chuỗi rỗng | Có thể được index như một giá trị keyword |
| Field là chuỗi thông thường | Được index như giá trị keyword |
| Field là mảng rỗng | Không có indexed value |

Trong fixture:

- SKU-102 có description là chuỗi rỗng.
- SKU-104 có description là null.
- Các sản phẩm còn lại có description bình thường.

Với exists query trên description kiểu keyword, expected IDs là SKU-101, SKU-102, SKU-103 và SKU-105. SKU-102 vẫn có indexed empty string; SKU-104 bị loại vì null.

~~~http
POST products-query-test/_search
Content-Type: application/json

{
  "query": {
    "exists": {
      "field": "description"
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Nếu mapping dùng null_value, kết quả sẽ thay đổi. Vì vậy, test exists phải được viết theo mapping thực tế. Với text field, analyzer có thể loại bỏ nội dung chuỗi rỗng khỏi inverted index; không suy rộng hành vi của keyword sang text.

## 14. Kiểm thử range và ranh giới số

Range query cần kiểm tra rõ inclusive và exclusive:

- gte: lớn hơn hoặc bằng.
- gt: lớn hơn.
- lte: nhỏ hơn hoặc bằng.
- lt: nhỏ hơn.

Ví dụ price gte 100 và lte 150 phải bao gồm giá trị đúng 100 và 150. Nên có fixture nằm chính xác tại hai biên.

Kiểm thử các trường hợp:

- Giá trị ngay dưới biên.
- Giá trị bằng biên dưới.
- Giá trị ở giữa.
- Giá trị bằng biên trên.
- Giá trị ngay trên biên.
- Giá trị âm nếu nghiệp vụ cấm.
- Giá trị rất lớn hoặc vượt miền kiểu dữ liệu.
- Field thiếu hoặc null.

Với double/float, tránh so sánh số thực bằng phép bằng tuyệt đối khi kết quả được tính toán. Dùng tolerance phù hợp hoặc kiểu số fixed-point như scaled_float nếu nghiệp vụ yêu cầu độ chính xác tiền tệ.

## 15. Kiểm thử date range và timezone

Ngày tháng thường lỗi ở ranh giới ngày, múi giờ và daylight saving time. Dùng timestamp cố định có timezone rõ ràng trong fixture. Tránh dùng thời điểm hiện tại trong test vì kết quả phụ thuộc thời điểm chạy.

Truy vấn từ đầu ngày 10/01/2025 UTC đến trước đầu ngày 11/01/2025 UTC:

~~~json
{
  "query": {
    "range": {
      "createdAt": {
        "gte": "2025-01-10T00:00:00Z",
        "lt": "2025-01-11T00:00:00Z"
      }
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Expected IDs: SKU-101, SKU-104, SKU-105. SKU-102 có thời điểm đúng 00:00 ngày 11/01 nên bị loại vì biên trên là exclusive.

Nếu API nhận ngày địa phương, chuyển đổi về Instant/UTC theo timezone đã định nghĩa trước khi tạo query. Test riêng thời điểm 23:59:59, 00:00:00, offset khác UTC và khoảng ngày có thay đổi DST nếu nghiệp vụ sử dụng timezone đó.

## 16. Kiểm thử mảng và terms query

Field keyword có thể chứa nhiều giá trị. Term query tìm document có một giá trị cụ thể; terms query thường có semantics OR giữa các giá trị truyền vào.

Ví dụ tags chứa arabica hoặc decaf:

~~~json
{
  "query": {
    "terms": {
      "tags": ["arabica", "decaf"]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
~~~

Expected IDs: SKU-101 và SKU-105.

Hãy kiểm thử:

- Mảng một phần tử.
- Mảng có nhiều phần tử.
- Phần tử trùng lặp.
- Mảng rỗng.
- Giá trị null trong mảng nếu ứng dụng cho phép.
- Chuỗi có hoa/thường khác nhau.
- Giá trị không tồn tại.

Quy định rõ input list rỗng có nghĩa là bỏ filter hay trả về không có kết quả. Đây là quyết định ở API/application layer; không để behavior vô tình phụ thuộc vào cách builder tạo Query DSL.

## 17. Kiểm thử sort ổn định

Nếu hai document có cùng giá, chỉ sort theo price không xác định thứ tự tương đối giữa chúng. Kết quả có thể thay đổi theo shard, segment hoặc lần refresh.

Với fixture, SKU-101 và SKU-105 đều có price 120. Dùng tie-breaker duy nhất:

~~~json
{
  "sort": [
    { "price": "asc" },
    { "sku": "asc" }
  ]
}
~~~

Expected order:

1. SKU-102 (80)
2. SKU-104 (90)
3. SKU-101 (120)
4. SKU-105 (120)
5. SKU-103 (950)

Trong test, dùng containsExactly để kiểm tra thứ tự khi sort là hợp đồng. Nếu thứ tự không thuộc hợp đồng, dùng containsExactlyInAnyOrder hoặc so sánh Set để tránh test phụ thuộc thứ tự không được đảm bảo.

Không sort theo _id như một field thông thường cho aggregation hoặc sort. Hãy map một field keyword có giá trị duy nhất như sku và dùng nó làm tie-breaker.

## 18. Kiểm thử pagination

Với sort price asc, sku asc và page size 2:

| Trang | Expected IDs |
|---|---|
| Page 0 | SKU-102, SKU-104 |
| Page 1 | SKU-101, SKU-105 |
| Page 2 | SKU-103 |
| Page 3 | Không có kết quả |

Test phải xác nhận:

- Kích thước trang đúng.
- Không trùng document giữa các trang.
- Không bỏ sót document.
- Tổng số trang đúng theo total hits.
- Trang vượt cuối trả danh sách rỗng.
- Page index âm và size bằng 0/âm bị validation từ chối ở application layer.

Với deep pagination, dùng search_after kết hợp sort ổn định và PIT khi cần snapshot nhất quán. Không dùng from/size để duyệt số lượng document lớn vượt max_result_window. Khi test search_after, lấy sort values của hit cuối trang trước làm cursor trang sau và xác nhận không lặp ID.

## 19. Kiểm thử total hits và partial results

Kết quả search có hits và total hits. Nếu request dùng track_total_hits=false hoặc giới hạn số hit cần đếm, total có thể chỉ là lower bound thay vì con số chính xác.

Khi hợp đồng API cần tổng chính xác trên fixture nhỏ, cấu hình track_total_hits phù hợp và kiểm tra cả value lẫn relation. Với dữ liệu lớn, nếu chỉ cần biết có thêm kết quả hay không, không nhất thiết yêu cầu đếm chính xác mọi hit.

Test thêm các trường hợp:

- Không có hit.
- Một hit.
- Nhiều hit.
- Total hits vượt ngưỡng track_total_hits.
- Shard timeout hoặc failed shard.
- allow_partial_search_results bật/tắt theo chính sách.

Không biến response partial thành kết quả đầy đủ mà không thông báo cho caller. Nếu ứng dụng cần dữ liệu đầy đủ để ra quyết định, hãy fail closed khi response thiếu shard hoặc timeout.

## 20. Kiểm thử aggregation

Aggregation là một phần của kết quả truy vấn và cần expected buckets rõ ràng. Với fixture:

~~~http
POST products-query-test/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "by_category": {
      "terms": {
        "field": "category",
        "size": 10,
        "order": {
          "_key": "asc"
        }
      }
    },
    "price_stats": {
      "stats": {
        "field": "price"
      }
    }
  }
}
~~~

Expected buckets:

| Key | doc_count |
|---|---:|
| appliance | 1 |
| beverage | 4 |

Expected price stats:

- count = 5
- min = 80
- max = 950
- sum = 1.360
- avg = 272

Kiểm tra cả key, doc_count, thứ tự bucket nếu có order, và các giá trị metric. Với giá trị average dạng floating point, so sánh với tolerance.

Đừng chỉ assert số bucket bằng 2. Một lỗi filter có thể vẫn trả hai bucket nhưng phân bố doc_count sai.

## 21. Kiểm thử relevance score và highlight

BM25 score phụ thuộc term frequency, field length, document frequency và tập dữ liệu. Giá trị score có thể thay đổi khi fixture, analyzer, shard hoặc version Elasticsearch thay đổi.

Với test chức năng, ưu tiên kiểm tra:

- Tập ID được match.
- Document quan trọng nằm trong top N nếu đó là yêu cầu sản phẩm.
- Field score tồn tại và là số hữu hạn.
- Highlight chứa đoạn văn bản phù hợp, nhưng không phụ thuộc chính xác markup nếu markup không phải hợp đồng API.

Không hardcode score như 1.7324 nếu không có lý do đặc biệt. Nếu ranking là nghiệp vụ quan trọng, tạo bộ relevance fixture lớn hơn, xác định các cặp query-document và kiểm tra thứ tự hoặc metric ranking trong môi trường ổn định.

Ví dụ highlight:

~~~json
{
  "query": {
    "match": {
      "name": "ca phe"
    }
  },
  "highlight": {
    "fields": {
      "name": {}
    }
  }
}
~~~

Test xác nhận hit có highlight field name và snippet chứa phần match. Không mặc định snippet luôn có cùng độ dài hoặc cùng vị trí khi analyzer/highlighter thay đổi.

## 22. Kiểm thử query bằng Java API Client

Một test integration có thể thực hiện query trực tiếp bằng client được Spring Boot cấu hình:

~~~java
import java.io.IOException;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void filtersReturnOnlyExpectedProducts() throws IOException {
    SearchResponse<ProductDocument> response = client.search(search -> search
        .index(index)
        .query(q -> q.bool(b -> b
            .filter(f -> f.term(t -> t.field("active")
                .value(FieldValue.of(true))))
            .filter(f -> f.term(t -> t.field("category")
                .value(FieldValue.of("beverage"))))
            .filter(f -> f.range(r -> r.number(n -> n
                .field("price")
                .gte(100.0)
                .lte(150.0)
            )))
        ))
        .sort(s -> s.field(f -> f.field("sku").order(SortOrder.Asc))),
        ProductDocument.class
    );

    assertThat(ids(response))
        .containsExactly("SKU-101", "SKU-105");
    assertThat(response.hits().total().value()).isEqualTo(2L);
}
~~~

Đặt assertion vào test có tên phản ánh yêu cầu nghiệp vụ. Nếu kết quả sai, tên test và expected IDs giúp người đọc nhận ra điều kiện nào bị vi phạm.

## 23. Kiểm thử query với Spring Data Elasticsearch

Khi ứng dụng dùng ElasticsearchOperations, có thể xây dựng NativeQuery và kiểm tra SearchHits:

~~~java
import java.util.List;
import co.elastic.clients.elasticsearch._types.FieldValue;
import static org.assertj.core.api.Assertions.assertThat;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;

NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.bool(b -> b
        .filter(f -> f.term(t -> t.field("active")
            .value(FieldValue.of(true))))
        .filter(f -> f.term(t -> t.field("category")
            .value(FieldValue.of("beverage"))))
    ))
    .withSort(Sort.by(Sort.Order.asc("sku")))
    .withPageable(PageRequest.of(0, 10))
    .build();

SearchHits<ProductDocument> hits = operations.search(
    query,
    ProductDocument.class,
    IndexCoordinates.of(index)
);

List<String> ids = hits.getSearchHits().stream()
    .map(SearchHit::getId)
    .toList();

assertThat(ids).containsExactly(
    "SKU-101", "SKU-102", "SKU-105"
);
~~~

Ví dụ giả định entity mapping tương thích với ProductDocument và index hiện tại. Spring Data SearchHits cung cấp total hits, score, sort values và metadata liên quan; hãy kiểm tra đúng phần metadata mà service của bạn sử dụng.

## 24. Kiểm thử input edge cases ở application layer

Không phải mọi edge case nên được gửi đến Elasticsearch. Validate input trước khi build query:

| Input | Hành vi nên được xác định |
|---|---|
| Query text null | Bỏ điều kiện text hoặc trả validation error theo API |
| Query text rỗng/toàn khoảng trắng | Không tạo match query vô nghĩa |
| Danh sách category rỗng | Bỏ filter hoặc trả no results theo contract |
| Page index âm | Trả validation error |
| Page size bằng 0/âm | Trả validation error |
| Page size quá lớn | Giới hạn hoặc từ chối |
| Sort field không allowlist | Trả validation error |
| Sort direction không hợp lệ | Trả validation error |
| Giá min lớn hơn giá max | Từ chối hoặc chuẩn hóa theo hợp đồng |
| Ngày bắt đầu sau ngày kết thúc | Từ chối |
| Ký tự đặc biệt trong query string | Escape/validate theo parser được chọn |
| Mảng chứa null | Loại bỏ hoặc từ chối rõ ràng |

Viết unit test cho lớp chuyển đổi SearchRequest DTO thành Query DSL. Các test này nhanh và dễ kiểm tra hàng loạt input sai mà không cần khởi động Elasticsearch.

## 25. Kiểm tra lỗi query và lỗi mapping

Phân biệt ba kết quả:

1. Query hợp lệ, không có document phù hợp: response thành công với hits rỗng.
2. Query hợp lệ, có document phù hợp: response có hits.
3. Query không hợp lệ hoặc field/value không tương thích: Elasticsearch có thể trả lỗi parsing/validation.

Không bắt mọi lỗi rồi trả danh sách rỗng. Cách đó biến lỗi mapping, lỗi DSL và lỗi server thành một kết quả nghiệp vụ có vẻ hợp lệ.

Các tình huống cần test:

- Sai kiểu dữ liệu trong range query.
- Query builder tạo field sai tên.
- Dùng term query trên text field khi kỳ vọng exact keyword.
- Query nested trên field không phải nested.
- Sort/aggregation trên field không hỗ trợ doc values.
- Analyzer hoặc normalizer không tồn tại.
- Index chưa được tạo hoặc alias trỏ sai.

Assert lỗi ở tầng service/controller theo hợp đồng API, đồng thời giữ nguyên nguyên nhân để logging và troubleshooting.

## 26. Tính xác định và tránh flaky tests

Một query test có thể lúc xanh lúc đỏ nếu phụ thuộc thứ tự không được đảm bảo hoặc dữ liệu dùng chung:

- Không dùng thời điểm hiện tại trong fixture; dùng timestamp cố định.
- Không phụ thuộc thứ tự khi query không có sort.
- Khi cần thứ tự, thêm tie-breaker duy nhất.
- Dùng index riêng cho mỗi test hoặc cô lập test chạy tuần tự.
- Chờ refresh bằng API, không sleep tùy ý.
- Không gọi API bên ngoài hoặc dựa vào dữ liệu production.
- Cố định version Elasticsearch image trong CI.
- Đặt timeout đủ cho startup container nhưng không che giấu test treo.
- Xóa index và tài nguyên test sau khi hoàn tất.
- Ghi expected IDs trong assertion để lỗi dễ đọc.

Nếu một test chỉ thất bại khi chạy song song, kiểm tra shared index, alias, fixture cleanup và biến trạng thái dùng chung trước khi tăng timeout.

## 27. Tổ chức test suite

Có thể chia test theo hành vi truy vấn:

~~~text
ProductSearchQueryIT
  exactFiltersReturnExpectedIds
  fullTextQueryHandlesVietnameseDiacritics
  boolShouldRequiresMinimumMatchWhenNeeded
  nestedFiltersMustMatchSameVariant
  existsDistinguishesNullFromEmptyKeyword
  dateRangeUsesInclusiveStartExclusiveEnd
  termsQueryMatchesAnyConfiguredTag
  sortUsesUniqueTieBreaker
  paginationHasNoDuplicatesOrGaps
  aggregationReturnsExpectedBucketsAndMetrics
  emptySearchReturnsZeroHits
  invalidInputIsRejectedBeforeSearch
~~~

Mỗi test nên kiểm tra một hành vi chính. Tránh một test khổng lồ vừa kiểm tra filter, sort, highlight, aggregation và pagination; khi fail sẽ khó xác định nguyên nhân.

## 28. Lab thực hành

**Bước 1 — Khởi tạo test environment**

Tạo Spring Boot integration test với Testcontainers. Khởi động Elasticsearch và xác nhận client kết nối được.

**Bước 2 — Tạo index và fixture**

Tạo mapping với analyzer vi_folded, các field keyword, numeric, date và nested variants. Nạp năm document theo bảng fixture.

**Bước 3 — Viết filter tests**

Kiểm tra category, active và price range. Assertion phải so sánh đúng ID, không chỉ kiểm tra số hit.

**Bước 4 — Viết full-text và nested tests**

Kiểm tra query ca phe tìm được bốn sản phẩm. Kiểm tra color=black AND size=500g không match SKU-101.

**Bước 5 — Viết boundary tests**

Kiểm tra null/empty description, ngày 10/01 đến trước 11/01, giá ở đúng biên và mảng tags.

**Bước 6 — Viết sort/pagination tests**

Kiểm tra thứ tự giá tăng dần có sku tie-breaker. Duyệt ba trang và xác nhận không trùng hoặc thiếu ID.

**Bước 7 — Viết aggregation tests**

Kiểm tra category buckets có count 1 và 4; price stats có count 5, min 80, max 950, sum 1360, average 272.

**Bước 8 — Chạy test nhiều lần**

Chạy suite riêng lẻ, chạy toàn bộ suite và bật parallel execution nếu dự án hỗ trợ. Xác nhận kết quả không thay đổi giữa các lần chạy.

## 29. Checklist review query tests

**Fixture và mapping**

- [ ] Fixture có ID ổn định và expected values được tính trước.
- [ ] Mapping test khớp với mapping ứng dụng sử dụng.
- [ ] Analyzer/normalizer được kiểm tra riêng.
- [ ] Có field thiếu, null, empty và multi-valued.
- [ ] Có dữ liệu đúng ranh giới số và thời gian.

**Query semantics**

- [ ] Term và match query được phân biệt.
- [ ] Bool must/filter/should và minimum_should_match được kiểm tra.
- [ ] Nested conditions phải khớp cùng nested object.
- [ ] Range inclusive/exclusive có test.
- [ ] Sort có tie-breaker duy nhất khi cần thứ tự ổn định.
- [ ] Pagination không có duplicate hoặc gap.
- [ ] Aggregation kiểm tra key, doc_count và metric.
- [ ] Relevance test không hardcode score không ổn định.

**Test isolation**

- [ ] Elasticsearch version được cố định.
- [ ] Mỗi test có index riêng hoặc cleanup rõ ràng.
- [ ] Refresh được xử lý tường minh.
- [ ] Không phụ thuộc sleep hoặc dữ liệu ngoài.
- [ ] Test có thể chạy lại và chạy song song an toàn.

**Assertions và lỗi**

- [ ] So sánh ID set/order theo đúng hợp đồng.
- [ ] Kiểm tra total hits và relation khi cần.
- [ ] Phân biệt zero hits với query error.
- [ ] Input sai bị validation ở application layer.
- [ ] Có test cho partial results/timeout nếu ứng dụng hỗ trợ.

## 30. Kết luận

Kiểm thử truy vấn Elasticsearch phải xác nhận kết quả theo dữ liệu kỳ vọng và semantics thực tế của mapping. Bộ fixture nhỏ, cố định giúp tính trước expected IDs và tạo được các trường hợp biên có ý nghĩa: dấu tiếng Việt, null/empty, range boundary, nested object, multi-valued field, sort trùng, pagination và aggregation.

Unit test phù hợp để kiểm tra cách ứng dụng tạo query và validate input. Integration test trên Elasticsearch thật xác nhận analyzer, mapping và Query DSL hoạt động đúng. Khi kết hợp hai tầng, test suite vừa nhanh trong các quy tắc ứng dụng, vừa đáng tin cậy với hành vi tìm kiếm thực tế.

## Tài liệu tham khảo chính thức

- [Elasticsearch — Search your data](https://www.elastic.co/docs/solutions/search)
- [Elasticsearch — Query DSL](https://www.elastic.co/docs/reference/query-languages/query-dsl)
- [Elasticsearch — Match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-match-query)
- [Elasticsearch — Term query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-term-query)
- [Elasticsearch — Bool query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query)
- [Elasticsearch — Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query)
- [Elasticsearch — Exists query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-exists-query)
- [Elasticsearch — Range query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-range-query)
- [Elasticsearch — Sort search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/sort-search-results)
- [Elasticsearch — Paginate search results](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch — Aggregations](https://www.elastic.co/docs/explore-analyze/query-filter/aggregations)
- [Elasticsearch — Test framework and integration testing guidance](https://www.elastic.co/guide/en/elasticsearch/reference/current/testing-framework.html)
- [Testcontainers — Elasticsearch module](https://java.testcontainers.org/modules/elasticsearch/)
- [Spring Data Elasticsearch — Search operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
