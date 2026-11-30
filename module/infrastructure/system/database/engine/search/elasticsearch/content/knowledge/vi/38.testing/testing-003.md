# Kiểm thử CRUD, mapping, pipeline và optimistic concurrency

Một luồng ghi Elasticsearch có thể trả HTTP thành công nhưng vẫn tạo document sai mapping, chạy ingest pipeline không đúng thứ tự, làm mất cập nhật đồng thời hoặc chưa hiển thị kết quả trong search. Vì vậy, kiểm thử cần xác nhận cả request, trạng thái document, mapping, kết quả pipeline và hành vi khi có xung đột.

Bài này xây dựng chiến lược kiểm thử cho bốn phần cốt lõi:

1. **CRUD:** tạo, đọc, ghi đè, cập nhật một phần, xóa và xử lý bulk.
2. **Mapping:** field type, dynamic mapping, strict mapping, analyzer và lỗi dữ liệu không hợp lệ.
3. **Ingest pipeline:** processor, thứ tự xử lý, nhánh lỗi, mô phỏng và kết quả khi index thật.
4. **Optimistic concurrency control (OCC):** kiểm tra `if_seq_no`/`if_primary_term`, xung đột stale-write và race giữa hai writer.

Các ví dụ dùng REST API của Elasticsearch để làm rõ hành vi phía server. Phần cuối trình bày cách chạy integration test bằng Testcontainers, JUnit và Spring Data Elasticsearch. Chọn đúng phiên bản Elasticsearch server tương thích với Java client/Spring Data đang dùng.

## 1. Mục tiêu và phạm vi kiểm thử

Một test có giá trị cần xác nhận kết quả quan sát được từ Elasticsearch, không chỉ xác nhận method của ứng dụng đã được gọi. Ví dụ, test `saveProduct()` nên kiểm tra document thực sự được lưu với `_id` và field đúng; test mapping nên kiểm tra một document sai kiểu bị từ chối; test OCC nên chứng minh writer dùng token cũ nhận `409`.

| Nhóm | Điều cần chứng minh | Bằng chứng kiểm thử |
| --- | --- | --- |
| CRUD | Semantics của create/index/update/delete đúng | HTTP status, `result`, `_source`, `found`, document count |
| Mapping | Elasticsearch hiểu field theo schema dự kiến | `GET _mapping`, valid write, invalid write |
| Pipeline | Processor chạy đúng thứ tự và tạo document mong đợi | `_simulate`, response index, document sau khi đọc |
| OCC | Writer cũ không ghi đè thay đổi mới | `_seq_no`, `_primary_term`, response `409` |
| Bulk | Lỗi từng item được nhận diện dù request thành công | `errors`, `items[]`, status/error của từng item |
| Search visibility | Test không nhầm real-time GET với near-real-time search | `refresh=wait_for` hoặc Refresh API có chủ đích |
| Isolation | Test không phụ thuộc dữ liệu hoặc index của test khác | Index/pipeline riêng, cleanup và fixture xác định |

Kiểm thử CRUD, mapping và pipeline nên chạy trên Elasticsearch thật. Mock `ElasticsearchClient` hữu ích để kiểm tra cách service tạo request hoặc xử lý exception, nhưng không mô phỏng mapping engine, ingest processor, refresh, shard routing hay OCC của server.

## 2. Chọn các tầng kiểm thử

Không cần khởi động Elasticsearch cho mọi test. Chia test theo mục tiêu giúp phản hồi nhanh và vẫn giữ được bằng chứng tích hợp.

| Tầng | Phạm vi | Công cụ phù hợp | Có cần Elasticsearch thật? |
| --- | --- | --- | --- |
| Unit test | DTO, mapping code, query builder, retry policy, xử lý response | JUnit, Mockito, AssertJ | Không |
| API contract test | JSON request/response, status code, lỗi dự kiến | HTTP fixture hoặc test client | Không nhất thiết |
| Integration test | CRUD, mapping, pipeline, refresh, OCC, bulk | Testcontainers + Elasticsearch | Có |
| Application integration | Repository, converter, custom repository, service wiring | `@DataElasticsearchTest` hoặc `@SpringBootTest` + Testcontainers | Có |
| System/acceptance test | Luồng API qua nhiều service, security, alias, index lifecycle | Môi trường tích hợp gần production | Có |
| Performance/resilience test | Throughput, latency, bulk pressure, shard/replica, recovery | Benchmark và cluster chuyên dụng | Có, thường nhiều node |

Một Elasticsearch container đơn node rất phù hợp để kiểm tra semantics document và mapping. Nó không chứng minh hành vi replica, shard relocation, failover, rolling upgrade hoặc cluster coordination; các kịch bản đó cần môi trường nhiều node riêng.

## 3. Dựng môi trường kiểm thử cô lập

### 3.1. Dùng Testcontainers

Testcontainers chạy Elasticsearch từ Docker image chính thức trong vòng đời test. Pin image theo phiên bản server mà ứng dụng hỗ trợ; không dùng tag `latest` vì một lần cập nhật image có thể làm test thay đổi ngoài ý muốn.

Dependency Maven với Testcontainers Elasticsearch 2.x:

```xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-elasticsearch</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
```

JUnit Jupiter cần module tích hợp JUnit của Testcontainers cùng release train được dự án quản lý. Nếu dự án dùng Testcontainers BOM, import BOM rồi bỏ version riêng trên các module để tránh lệch phiên bản.

Ví dụ khai báo container cho Elasticsearch 9.x:

```java
@Testcontainers
class ProductElasticsearchIT {

static final DockerImageName ELASTICSEARCH_IMAGE = DockerImageName
    .parse("docker.elastic.co/elasticsearch/elasticsearch")
    .withTag("9.5.2");

@Container
static final ElasticsearchContainer elasticsearch =
    new ElasticsearchContainer(ELASTICSEARCH_IMAGE);
}
```

`9.5.2` chỉ là tag minh họa theo ví dụ hiện hành của Testcontainers. Thay bằng patch version đã được dự án phê duyệt và tương thích với client/server trong dependency management. Testcontainers module 2.x dùng package khác với một số ví dụ Testcontainers 1.x; kiểm tra import theo phiên bản đang dùng.

Từ Elasticsearch 8, security và HTTPS được bật mặc định trong image chính thức. Test phải cấu hình authentication và trust CA từ container, hoặc chủ động tắt security chỉ trong container dùng cho test cô lập. Không tắt xác minh TLS trong môi trường production để làm test chạy qua.

### 3.2. Cấu hình kết nối cho ứng dụng

Nếu dùng Spring Boot, cung cấp endpoint động từ container cho test context. Với HTTPS, cấu hình client tin cậy CA mà Testcontainers cung cấp và dùng credential do container phát sinh. Không hardcode password, port cố định hoặc endpoint của cluster dùng chung.

Với Spring Boot, `@DataElasticsearchTest` tạo test slice cho `ElasticsearchTemplate`, document classes và repositories. Boot 4.x dùng package `org.springframework.boot.data.elasticsearch.test.autoconfigure`; Boot 3.x dùng package `org.springframework.boot.test.autoconfigure.data.elasticsearch`. Hãy dùng annotation/import thuộc đúng major version.

Ví dụ test slice:

```java
@DataElasticsearchTest
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository repository;

    @Test
    void savesAndLoadsProduct() {
        Product product = new Product("p-100", "Wireless Mouse", "accessories");

        repository.save(product);

        assertThat(repository.findById("p-100"))
            .get()
            .extracting(Product::getName)
            .isEqualTo("Wireless Mouse");
    }
}
```

Đoạn test trên giả định endpoint test đã được cấu hình và repository dùng đúng test index. `findById` đọc document theo ID; nếu test cần chứng minh document đã searchable qua query, hãy kiểm tra sau refresh như phần 5. Elasticsearch không tự rollback dữ liệu sau mỗi test như một số test slice database quan hệ; cần xóa index/document hoặc dùng index riêng.

### 3.3. Cô lập index và pipeline

Mỗi test suite nên dùng prefix riêng, ví dụ `it-products-<run-id>`. Tạo index trong setup và xóa trong teardown. Nếu chạy song song, dùng index name riêng theo class/test hoặc UUID để tránh hai test cùng xóa dữ liệu của nhau.

Áp dụng các nguyên tắc:

- Một primary shard và không replica thường đủ cho test đơn node; đặt `number_of_replicas: 0` để tránh trạng thái yellow không liên quan đến test.
- Dùng mapping và settings tường minh, tránh dựa vào mapping còn sót từ lần chạy trước.
- Đặt pipeline ID riêng cho test; xóa pipeline nếu test đã tạo.
- Không dùng wildcard xóa index trên cluster chia sẻ.
- Nếu test thất bại, lưu response/log và tên index trước khi cleanup để dễ điều tra.
- Dùng dữ liệu fixture cố định và `_id` xác định để test có thể lặp lại.

## 4. Thiết kế fixture index và mapping

Tạo index với mapping rõ ràng giúp test có hợp đồng dữ liệu ổn định:

```http
PUT it-products
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "name": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "active": { "type": "boolean" },
      "created_at": { "type": "date" }
    }
  }
}
```

Trong test, dùng index riêng thay vì index production. `dynamic: strict` giúp test phát hiện field ngoài hợp đồng; nếu ứng dụng chủ ý dùng dynamic mapping, hãy viết test riêng để xác nhận field được suy luận đúng.

Kiểm tra mapping được tạo:

```http
GET it-products/_mapping
```

Assertion nên xác nhận các field quan trọng có đúng type. Không chỉ kiểm tra index đã tồn tại, vì index có thể được tạo với mapping sai mà request CRUD đơn giản vẫn thành công.

## 5. Hiểu refresh trước khi viết assertion

GET theo ID mặc định là real-time và có thể thấy document vừa được ghi. Search API là near-real-time: document chỉ xuất hiện trong search sau khi shard refresh.

Các cách làm cho search test xác định:

| Cách | Hành vi | Khi dùng |
| --- | --- | --- |
| `refresh=wait_for` | Chờ refresh tự nhiên làm thay đổi của request nhìn thấy được | Integration test cần ghi xong rồi search ngay |
| `POST /index/_refresh` | Chủ động refresh shard của index | Test cần refresh một batch hoặc nhiều thao tác trước assertion |
| `refresh=true` | Buộc refresh shard liên quan ngay | Chỉ dùng khi cần kiểm tra hành vi force refresh cụ thể |
| Không truyền `refresh` | Dùng mặc định; search có thể chưa thấy ngay | Kiểm tra hành vi production gần thực tế hoặc test bất đồng bộ |

Ví dụ:

```http
PUT it-products/_doc/p-100?refresh=wait_for
{
  "name": "Wireless Mouse",
  "category": "accessories",
  "price": 450000,
  "active": true,
  "created_at": "2026-11-29T09:00:00Z"
}

POST it-products/_search
{
  "query": {
    "term": {
      "category": "accessories"
    }
  }
}
```

`refresh=wait_for` đợi refresh tiếp theo thay vì luôn buộc refresh tức thời. Tránh thêm `refresh=true` cho mọi request trong test suite lớn vì nó tạo nhiều segment nhỏ và làm tăng chi phí index/search. Nếu test dùng Bulk, một request bulk với `refresh=wait_for` có thể chờ các shard mà batch đã chạm tới.

## 6. Kiểm thử Create và Index

Hai API có semantics khác nhau:

- `_create/{id}` chỉ tạo document nếu ID chưa tồn tại. Ghi trùng ID trả `409`.
- `_doc/{id}` với thao tác index sẽ tạo mới hoặc thay thế toàn bộ document đã tồn tại.

### 6.1. Create chỉ tạo một lần

```http
PUT it-products/_create/p-100?refresh=wait_for
{
  "name": "Wireless Mouse",
  "category": "accessories",
  "price": 450000,
  "active": true
}
```

Test nên xác nhận lần đầu trả `201` với `result: created`; lần thứ hai cùng ID trả `409` và document gốc vẫn nguyên vẹn.

### 6.2. Index thay thế toàn bộ document

```http
PUT it-products/_doc/p-100?refresh=wait_for
{
  "name": "Wireless Mouse Pro",
  "category": "accessories",
  "price": 590000,
  "active": true
}
```

Sau thao tác này, kiểm tra `name` và `price` đã đổi. Nếu field trước đó không có trong source mới, nó sẽ không còn trong `_source`. Đây là khác biệt quan trọng với partial update.

## 7. Kiểm thử Read, Update và Delete

### 7.1. Get theo ID

```http
GET it-products/_doc/p-100
```

Kiểm tra `found: true`, `_id` đúng và `_source` chứa dữ liệu mong đợi. Sau khi xóa, GET trả `found: false`. Dùng GET để xác nhận trạng thái document không cần chờ refresh.

### 7.2. Partial update

```http
POST it-products/_update/p-100?refresh=wait_for
{
  "doc": {
    "price": 520000
  }
}
```

Test phải xác nhận `price` đổi trong khi các field không được gửi như `name`, `category` vẫn giữ nguyên. Có thể kiểm tra `result: updated`; nếu update không thay đổi giá trị, `_update` có thể trả `noop` khi `detect_noop` được bật.

### 7.3. Upsert

```http
POST it-products/_update/p-200?refresh=wait_for
{
  "doc": {
    "name": "Keyboard",
    "category": "accessories",
    "price": 850000
  },
  "doc_as_upsert": true
}
```

Test cần bao phủ cả hai nhánh: document chưa tồn tại thì được tạo từ `doc`; document đã tồn tại thì chỉ field trong `doc` được cập nhật.

### 7.4. Delete

```http
DELETE it-products/_doc/p-100?refresh=wait_for
```

Kiểm tra lần đầu có `result: deleted`; GET tiếp theo cho `found: false`. Gọi delete lại cần kiểm tra semantics `not_found` theo contract của ứng dụng. Nếu thao tác delete có điều kiện OCC, kiểm tra stale token trả `409` thay vì xóa document đã được người khác cập nhật.

## 8. Kiểm thử Bulk và lỗi từng item

Bulk API giảm overhead khi ghi nhiều document, nhưng HTTP `200` không có nghĩa tất cả item thành công. Response có trường `errors` và mảng `items` theo thứ tự thao tác.

Ví dụ một batch có một item hợp lệ và một item sai kiểu `price`:

```http
POST it-products/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{ "index": { "_id": "p-201" } }
{ "name": "Monitor", "category": "display", "price": 3200000, "active": true }
{ "index": { "_id": "p-202" } }
{ "name": "Desk Lamp", "category": "lighting", "price": "unknown", "active": true }
```

Test nên xác nhận:

1. Response request có thể là `200`.
2. `errors` là `true` khi một item thất bại.
3. Item `p-201` thành công và có thể đọc lại.
4. Item `p-202` có lỗi mapping/parsing và không được xem là đã ghi thành công.
5. Consumer/service báo lỗi theo từng item, không đánh dấu toàn batch thành công chỉ từ HTTP status.

NDJSON phải có newline sau từng dòng, bao gồm dòng cuối. Không pretty-print JSON source thành nhiều dòng trong Bulk body. Test parser/build request nên kiểm tra cả cặp action/source và action `delete` không có source line đi kèm.

## 9. Kiểm thử Mapping và Dynamic Mapping

Mapping quyết định cách Elasticsearch index, tìm kiếm, sort và aggregate field. Test mapping cần kiểm tra cả schema được tạo và hành vi khi document được ghi.

### 9.1. Kiểm tra type và field behavior

Với mapping ở phần 4:

- `name` là `text`, phù hợp full-text query.
- `category` là `keyword`, phù hợp exact match và aggregation.
- `price` là `long`, không nhận chuỗi tùy ý như `"unknown"`.
- `active` là `boolean`.
- `created_at` là `date`.

Gọi `GET it-products/_mapping` rồi assert từng type quan trọng. Nếu cần xác nhận analyzer, dùng `_analyze` hoặc kiểm tra query result với dữ liệu fixture có dấu câu, chữ hoa/thường và từ cần tách.

### 9.2. Test dynamic mapping

`dynamic: true` (mặc định) cho phép Elasticsearch thêm field mới khi index document. `dynamic: false` giữ field mới trong `_source` nhưng không thêm mapping/index cho field đó; `dynamic: strict` từ chối document có field không khai báo.

Ví dụ test strict mapping:

```http
PUT it-products/_doc/p-300
{
  "name": "USB Hub",
  "category": "accessories",
  "price": 250000,
  "unexpected_field": "not-allowed"
}
```

Kỳ vọng request thất bại với lỗi `strict_dynamic_mapping_exception`. Sau đó GET `p-300` phải cho `found: false`. Test này chứng minh document bị từ chối toàn bộ khi mapping strict gặp field lạ.

### 9.3. Test sai kiểu dữ liệu

```http
PUT it-products/_doc/p-301
{
  "name": "USB Hub",
  "category": "accessories",
  "price": "two hundred",
  "active": true
}
```

Kỳ vọng lỗi `mapper_parsing_exception` hoặc lỗi parse tương ứng của field `price`. Không nên chỉ assert request có lỗi; hãy kiểm tra loại lỗi và field liên quan để tránh test qua chỉ vì lỗi không đúng nguyên nhân.

### 9.4. Mapping không thể tùy ý đổi type

Elasticsearch cho phép thêm field hoặc một số thay đổi mapping, nhưng phần lớn field type đã được tạo không thể đổi trực tiếp sau khi có dữ liệu. Nếu `price` đã là `long`, không thể đổi tại chỗ thành `keyword` bằng Update Mapping API. Test migration schema cần tạo index mới với mapping mới, reindex dữ liệu và kiểm tra alias cutover.

## 10. Kiểm thử Ingest Pipeline bằng Simulate API

`_simulate` chạy pipeline với document mẫu và trả kết quả sau processor mà không index dữ liệu. Đây là cách nhanh để kiểm tra logic biến đổi, nhánh lỗi và thứ tự processor.

Tạo pipeline chuẩn hóa sản phẩm:

```http
PUT _ingest/pipeline/it-product-normalize
{
  "description": "Normalize product fields for integration tests",
  "processors": [
    {
      "lowercase": {
        "field": "category"
      }
    },
    {
      "trim": {
        "field": "name"
      }
    },
    {
      "set": {
        "field": "pipeline_tested",
        "value": true
      }
    }
  ]
}
```

Mô phỏng pipeline:

```http
POST _ingest/pipeline/it-product-normalize/_simulate?verbose=true
{
  "docs": [
    {
      "_index": "it-products",
      "_id": "p-400",
      "_source": {
        "name": "  Wireless Mouse  ",
        "category": "ACCESSORIES",
        "price": 450000
      }
    }
  ]
}
```

Assertion trên response cần xác nhận `name` đã trim thành `Wireless Mouse`, `category` thành `accessories`, `pipeline_tested` là `true`, và pipeline xuất hiện trong danh sách pipeline đã thực thi. Với `verbose=true`, response có thêm kết quả từng processor giúp xác định bước làm sai dữ liệu.

Simulate API yêu cầu `read_pipeline` khi dùng pipeline đã lưu. API này không tạo document và không thay đổi index; vì thế vẫn cần một integration test ghi document thật để kiểm tra pipeline kết hợp với mapping.

## 11. Kiểm thử Pipeline Failure và on_failure

Pipeline cần có test cho dữ liệu hợp lệ, dữ liệu không hợp lệ và hành vi khi processor thất bại.

Ví dụ convert `quantity` sang integer và ghi lại lỗi:

```http
PUT _ingest/pipeline/it-product-quantity
{
  "processors": [
    {
      "convert": {
        "field": "quantity",
        "type": "integer"
      }
    }
  ],
  "on_failure": [
    {
      "set": {
        "field": "ingest_error",
        "value": "{{ _ingest.on_failure_message }}"
      }
    }
  ]
}
```

Mô phỏng một document có `quantity: "not-a-number"`; xác nhận pipeline đi vào `on_failure` và tạo `ingest_error` theo cấu hình. Nếu pipeline không có `on_failure`, test cần xác nhận lỗi processor làm ingest thất bại và document không được ghi.

Nếu kiểm tra nhánh `on_failure` bằng cách index thật vào mapping strict, khai báo `ingest_error` trong mapping. Nếu không, request có thể thất bại vì mapping từ chối field lỗi được thêm vào, khiến test không còn phân biệt được processor failure với mapping failure.

Đừng chỉ test một pipeline bằng `_simulate` rồi kết luận index flow đúng. Cần kiểm tra:

- Request chỉ định `?pipeline=<id>` chạy đúng pipeline.
- Index có `index.default_pipeline` chạy pipeline mặc định khi request không chỉ định pipeline khác.
- `index.final_pipeline` vẫn chạy ở cuối theo cấu hình index; request không thể bỏ qua final pipeline bằng cách chọn `_none`.
- Mapping có chấp nhận field được pipeline sinh ra hay không.
- Processor `reroute` có thể đổi index đích; test phải xác nhận document đến đúng đích dự kiến.

## 12. Kiểm thử pipeline cùng thao tác index thật

Sau khi simulate thành công, index một document qua pipeline và đọc lại:

```http
PUT it-products/_doc/p-401?pipeline=it-product-normalize&refresh=wait_for
{
  "name": "  Gaming Mouse  ",
  "category": "GAMING",
  "price": 990000
}

GET it-products/_doc/p-401
```

Test cần xác nhận document lưu trong `_source` đã được chuẩn hóa và các field còn lại không bị mất. Nếu pipeline tạo field `pipeline_tested` nhưng mapping strict chưa khai báo field này, request sẽ thất bại; đây là test hữu ích để chứng minh mapping và pipeline khớp nhau.

Trong happy-path test, khai báo `pipeline_tested` trong mapping trước khi index. Tạo thêm một test negative giữ nguyên pipeline nhưng dùng index strict không có field đó; test này phải xác nhận lỗi mapping. Như vậy hai test phân biệt được lỗi pipeline với lỗi schema.

Có thể test default/final pipeline bằng cách tạo index riêng với settings `index.default_pipeline` hoặc `index.final_pipeline`, rồi index document mà không truyền `pipeline` ở request. Test riêng trường hợp `pipeline: _none` để xác nhận default pipeline bị bỏ qua, còn final pipeline vẫn được thực thi.

## 13. Optimistic concurrency control hoạt động thế nào?

Mỗi lần thay đổi document, Elasticsearch gán sequence number do primary shard điều phối. `_primary_term` nhận diện term của primary shard. Cặp `_seq_no` và `_primary_term` xác định lần sửa gần nhất của document.

Khi client đọc document, nó giữ lại hai giá trị này. Lúc ghi lại, client gửi `if_seq_no` và `if_primary_term`. Elasticsearch chỉ chấp nhận thao tác nếu document chưa bị thay đổi kể từ lần đọc. Nếu token đã cũ, server trả `409 version_conflict_engine_exception`.

OCC ngăn lost update khi nhiều writer cùng sửa một document. Nó không tự giải quyết nghiệp vụ khi có conflict; ứng dụng phải quyết định đọc lại, merge, retry có kiểm tra hoặc trả lỗi cho caller.

## 14. Kiểm thử OCC với một writer stale

Tạo document ban đầu:

```http
PUT it-products/_doc/p-500?refresh=wait_for
{
  "name": "Keyboard",
  "category": "accessories",
  "price": 850000,
  "stock": 10
}
```

Đọc document và lưu token:

```http
GET it-products/_doc/p-500
```

Giả sử response trả `_seq_no: 12` và `_primary_term: 3`. Đây chỉ là giá trị minh họa; test phải đọc giá trị thực từ response, không hardcode token.

Writer A cập nhật bằng token vừa đọc:

```http
POST it-products/_update/p-500?if_seq_no=12&if_primary_term=3&refresh=wait_for
{
  "doc": {
    "stock": 9
  }
}
```

Writer A thành công và sequence number của document thay đổi. Writer B vẫn giữ token cũ và thử cập nhật:

```http
POST it-products/_update/p-500?if_seq_no=12&if_primary_term=3
{
  "doc": {
    "price": 800000
  }
}
```

Kỳ vọng Writer B nhận `409`. Đọc lại document để xác nhận `stock` của Writer A còn nguyên và `price` không bị Writer B ghi đè. Bài test chứng minh stale write bị từ chối thay vì âm thầm ghi đè trạng thái mới.

## 15. Kiểm thử hai writer chạy đồng thời

Một test race nên tạo tình huống có thể lặp lại:

1. Index một document ban đầu.
2. Hai worker cùng GET document và nhận cùng `_seq_no`/`_primary_term`.
3. Dùng barrier/latch để hai worker gửi conditional update gần như đồng thời.
4. Thu thập kết quả của cả hai request.
5. Xác nhận đúng một request thành công và một request nhận `409`.
6. Đọc document cuối cùng và xác nhận nó tương ứng với writer thắng; không giả định trước writer nào sẽ thắng.

Pseudo-code JUnit:

```java
var snapshotA = getProduct("p-500");
var snapshotB = getProduct("p-500");

assertThat(snapshotA.seqNo()).isEqualTo(snapshotB.seqNo());
assertThat(snapshotA.primaryTerm()).isEqualTo(snapshotB.primaryTerm());

var start = new CountDownLatch(1);
var resultA = executor.submit(() -> {
    start.await();
    return conditionalUpdate("p-500", snapshotA, Map.of("stock", 8));
});
var resultB = executor.submit(() -> {
    start.await();
    return conditionalUpdate("p-500", snapshotB, Map.of("price", 820000));
});

start.countDown();
var outcomes = List.of(resultA.get(), resultB.get());

assertThat(outcomes).filteredOn(Result::isSuccess).hasSize(1);
assertThat(outcomes).filteredOn(Result::isConflict).hasSize(1);
```

Đây là khung logic, `getProduct`, `conditionalUpdate` và `Result` là helper của test suite. Helper phải truyền chính xác `if_seq_no` và `if_primary_term`, nhận diện HTTP `409` và không tự retry conflict trong bài test này. Nếu helper tự retry, test sẽ không còn chứng minh được stale-write bị từ chối.

### 15.1. Phân biệt OCC với retry_on_conflict

`retry_on_conflict` của Update API cho phép Elasticsearch thử lại một update script/partial update khi có conflict trong lúc thực thi. OCC với `if_seq_no`/`if_primary_term` là điều kiện do client đưa ra dựa trên snapshot mà client đã đọc.

Hai cơ chế giải quyết các mục tiêu khác nhau. Test stale-write cần giữ token cũ và xác nhận `409`; không thêm retry tự động làm thay đổi kết quả. Test logic retry nghiệp vụ cần đọc lại trạng thái mới và tính lại thay đổi theo invariant, không chỉ gửi lại payload cũ.

## 16. OCC với Delete và Bulk

OCC không chỉ áp dụng cho index/update; Delete API cũng hỗ trợ `if_seq_no` và `if_primary_term`.

Ví dụ xóa có điều kiện:

```http
DELETE it-products/_doc/p-500?if_seq_no=<seq_no_moi_nhat>&if_primary_term=<primary_term_hien_tai>
```

Hai placeholder trên phải được thay bằng token thực đọc từ GET hoặc response của lần update gần nhất. Test nên xác nhận token đúng thì xóa thành công; token cũ thì nhận `409` và document vẫn tồn tại. OCC không khả dụng nếu index được tạo với `index.disable_sequence_numbers: true`; test fixture cần giữ sequence numbers được bật.

Bulk item `index`, `create` và `update` có thể mang điều kiện concurrency tương ứng trong metadata. Bulk response phải được kiểm tra ở cấp item. Một bulk request có thể chứa item thành công cùng item conflict; không được xem request là transaction nguyên tử.

## 17. Kiểm thử qua Java API Client

Nếu ứng dụng dùng Elasticsearch Java API Client, test nên gọi đúng client/transport được cấu hình cho production. Ví dụ dưới đây minh họa luồng conditional update; tên kiểu response có thể thay đổi theo major version của client, nên giữ dependency theo BOM và đối chiếu API reference của phiên bản dự án.

```java
IndexResponse created = client.index(request -> request
    .index(indexName)
    .id("p-600")
    .document(product)
);

long seqNo = created.seqNo();
long primaryTerm = created.primaryTerm();

UpdateResponse<Product> updated = client.update(request -> request
        .index(indexName)
        .id("p-600")
        .ifSeqNo(seqNo)
        .ifPrimaryTerm(primaryTerm)
        .doc(Map.of("price", 720000)),
    Product.class
);

assertThat(updated.result()).isEqualTo(Result.Updated);
```

Test tiếp theo có thể dùng lại `seqNo`/`primaryTerm` cũ để xác nhận client nhận exception cho status `409`. Không so sánh sequence number với một hằng số; chỉ kiểm tra token được trả về và sự thay đổi tương đối sau mỗi lần ghi.

Với Spring Data Elasticsearch, kiểm tra cả `ElasticsearchRepository` và `ElasticsearchOperations` nếu ứng dụng sử dụng cả hai. Repository test xác nhận entity mapping và query method; Operations test xác nhận custom query, bulk hoặc index operations. Nếu OCC được triển khai bằng Java API Client trực tiếp, cần test cả lớp adapter đang truyền token, không chỉ test REST API thủ công.

## 18. Bộ test case mẫu cho CRUD, mapping, pipeline và OCC

| ID | Thiết lập | Thao tác | Kỳ vọng |
| --- | --- | --- | --- |
| CRUD-01 | Index rỗng | `_create` ID mới | `201`, `created` |
| CRUD-02 | ID đã tồn tại | `_create` cùng ID | `409`, document cũ giữ nguyên |
| CRUD-03 | ID đã tồn tại | `_doc/{id}` với source mới | `updated`, source được thay thế toàn bộ |
| CRUD-04 | Document tồn tại | `_update` một field | Field mục tiêu đổi, field khác giữ nguyên |
| CRUD-05 | Document không tồn tại | `_update` với `doc_as_upsert` | Document được tạo |
| CRUD-06 | Document tồn tại | Delete | `deleted`, GET trả `found: false` |
| CRUD-07 | Một Bulk item sai mapping | Bulk hai item | `errors: true`, item thành công vẫn tồn tại |
| MAP-01 | Mapping explicit | GET mapping | Field type khớp schema |
| MAP-02 | `dynamic: strict` | Index field không khai báo | `400`, strict mapping error, không có document |
| MAP-03 | `price: long` | Ghi chuỗi không parse được | Mapping parse error đúng field |
| MAP-04 | Dynamic mapping bật | Ghi field mới | Mapping có field theo quy tắc suy luận |
| PIPE-01 | Pipeline lowercase/trim | `_simulate` | Source sau xử lý đúng |
| PIPE-02 | Processor convert thất bại | `_simulate` | `on_failure` chạy hoặc lỗi được trả đúng contract |
| PIPE-03 | Pipeline tồn tại | Index thật qua pipeline | Document lưu có field đã chuẩn hóa |
| PIPE-04 | Default/final pipeline | Index không truyền pipeline | Đúng pipeline được chạy theo settings |
| OCC-01 | Có token hiện tại | Conditional update | Thành công, token mới được cấp |
| OCC-02 | Có token cũ | Conditional update | `409`, dữ liệu mới không bị ghi đè |
| OCC-03 | Hai writer cùng token | Gửi đồng thời | Một thành công, một conflict |
| OCC-04 | Delete với token cũ | Conditional delete | `409`, document còn tồn tại |

Mỗi test nên có assertion về trạng thái cuối. Chỉ assert exception/status code là chưa đủ nếu mục tiêu là chứng minh dữ liệu không bị thay đổi sai.

## 19. Tổ chức test suite và cleanup

Một cấu trúc suite có thể tách theo trách nhiệm:

```text
src/test/java/
  support/
    ElasticsearchContainerConfig.java
    TestIndexManager.java
    ElasticsearchFixtures.java
  crud/
    ProductCrudIT.java
    ProductBulkIT.java
  mapping/
    ProductMappingIT.java
  pipeline/
    ProductPipelineIT.java
  concurrency/
    ProductOptimisticConcurrencyIT.java
  repository/
    ProductRepositoryIT.java
```

`TestIndexManager` nên tạo index/pipeline và cleanup bằng tên cụ thể. Dùng `try/finally` hoặc JUnit lifecycle để xóa tài nguyên ngay cả khi assertion thất bại. Không cleanup bằng wildcard rộng như `DELETE test-*` trên cluster dùng chung.

Với test chạy song song:

- Sinh suffix ngẫu nhiên cho index/pipeline ID.
- Không chia sẻ document ID giữa test class nếu cùng index.
- Không để test này refresh hoặc xóa index của test khác.
- Chỉ dùng container static dùng chung khi tài nguyên bên trong đã được cô lập theo test.
- Nếu kiểm thử template hoặc alias toàn cluster, tạo tên riêng và cleanup sau test.

## 20. Kiểm thử Index Template và Mapping Template

Nếu ứng dụng tạo index theo index template, test cần xác nhận template thực sự được áp dụng cho tên index dự kiến. Có thể dùng Simulate Index Template API trước khi tạo index:

```http
POST _index_template/_simulate_index/it-products-000001
```

Response cho biết settings, mappings và aliases được áp dụng. Sau đó tạo index có tên tương ứng và gọi `GET it-products-000001/_mapping` để xác nhận cấu hình thực tế.

Kiểm thử hai lớp này giúp phát hiện lỗi pattern, priority hoặc component template. Chỉ test JSON template trong source control không chứng minh template có hiệu lực như dự kiến khi ghép với các template khác trong cluster.

## 21. Kiểm thử độ ổn định và lỗi biên

Ngoài happy path, nên có test cho:

- Document thiếu field bắt buộc theo validation của ứng dụng.
- Field `null`, mảng rỗng, chuỗi rỗng và kiểu dữ liệu không đúng.
- Ngày không hợp lệ hoặc timestamp lệch format.
- `_id` trùng, routing thiếu hoặc routing khác khi đọc/xóa.
- Pipeline processor lỗi, field không tồn tại và `on_failure`.
- Index đóng, không tồn tại hoặc user thiếu privilege.
- Bulk partial failure, timeout và retry.
- Stale OCC token, hai writer đồng thời và delete cạnh tranh update.
- Search trước và sau refresh.

Test lỗi authorization nên dùng user/API key riêng có privilege tối thiểu. Đừng dùng superuser trong toàn bộ integration suite nếu production chạy bằng service account giới hạn quyền; nếu không, test sẽ bỏ qua lỗi cấu hình privilege.

## 22. Chạy trong CI và quản lý phiên bản

Testcontainers cần một Docker-compatible runtime trong môi trường CI. CI phải cấp quyền truy cập Docker socket hoặc runtime được hỗ trợ, đủ memory cho Elasticsearch và quyền tải image.

Các nguyên tắc:

- Pin Elasticsearch image theo phiên bản production hỗ trợ.
- Đồng bộ major/minor của Java API Client với ma trận tương thích dự án.
- Chạy test CRUD/mapping/pipeline/OCC ở pull request nếu thời gian cho phép.
- Cache Docker layers/image nếu CI hỗ trợ để giảm thời gian tải.
- Thu thập container logs khi test fail; giữ lại test report và response lỗi.
- Không kết nối test CI vào cluster production hoặc cluster staging dùng chung dữ liệu.
- Chạy thêm compatibility matrix với các phiên bản server được hỗ trợ trước đợt nâng cấp.

Một container đơn node đủ cho phần lớn test semantics. Test về replica, shard allocation, node failure, security realm, snapshot/restore và cross-cluster cần job riêng với topology gần production.

## 23. Troubleshooting khi test thất bại

### Test ghi thành công nhưng Search không thấy document

Kiểm tra refresh. GET theo ID có thể thấy document ngay vì Get API realtime, trong khi Search API chưa thấy trước lần refresh. Dùng `refresh=wait_for` cho test cần đồng bộ hoặc chủ động gọi Refresh API sau batch.

### Mapping test fail với lỗi không mong đợi

Đọc `error.type`, `reason` và `caused_by`. Xác nhận index đang dùng đúng mapping, không bị tạo từ lần test trước hoặc index template có priority khác. Đọc `GET _mapping` trước khi điều tra sâu.

### Pipeline simulate đúng nhưng index thật thất bại

Simulate không thực hiện ghi vào shard. Kiểm tra mapping đích, default/final pipeline, alias/reroute, ingest permission và các processor phụ thuộc field do mapping/source cung cấp. Chạy thêm một request index thật trên test index cô lập.

### Bulk trả HTTP 200 nhưng test báo lỗi

Đọc `errors` và `items[]`. Bulk là nhiều thao tác độc lập; một item mapping failure không rollback item đã thành công. Assertion phải kiểm tra từng item thay vì chỉ nhìn status của request.

### OCC test lúc pass lúc fail

Kiểm tra hai worker có thật sự đọc cùng token trước barrier hay không. Không đọc lại document bên trong helper ngay trước update vì như vậy mỗi writer có token mới khác nhau. Không retry tự động trong test stale-write. Xác nhận exception thực sự là `409` và kiểm tra trạng thái cuối.

### Testcontainer khởi động chậm hoặc không sẵn sàng

Kiểm tra Docker runtime, memory, image pull, startup logs và health/wait strategy. Không thay bằng `Thread.sleep` cố định dài; dùng readiness check và timeout có giới hạn.

### Test để lại index/pipeline sau khi chạy

Kiểm tra teardown có chạy khi assertion ném exception không. Dùng tên resource riêng, ghi resource ID vào test log và cleanup theo ID cụ thể.

## 24. Checklist hoàn thành

- [ ] Elasticsearch test image được pin theo phiên bản đã chọn.
- [ ] Test dùng index và pipeline cô lập, có cleanup an toàn.
- [ ] CRUD bao phủ create, duplicate create, replace, partial update, upsert và delete.
- [ ] Test phân biệt real-time GET với near-real-time Search.
- [ ] Mapping test kiểm tra field types, dynamic mode và lỗi dữ liệu không hợp lệ.
- [ ] Pipeline test dùng `_simulate` cho processor và nhánh lỗi.
- [ ] Pipeline test có ít nhất một lần index thật để xác nhận mapping/processor phối hợp.
- [ ] Bulk test đọc `errors` và từng item response.
- [ ] OCC test lấy token thực từ response, không hardcode `_seq_no`/`_primary_term`.
- [ ] Stale write trả `409` và không ghi đè document mới.
- [ ] Race test có hai writer dùng cùng snapshot/token và chỉ một writer thành công.
- [ ] Spring Data repository/Operations được kiểm thử trên Elasticsearch thật nếu ứng dụng sử dụng chúng.
- [ ] CI lưu logs khi container/test thất bại và không dùng cluster production.
- [ ] Kịch bản multi-node được chạy riêng nếu cần kiểm tra replica/failover.

## Tài liệu tham khảo

- [Elastic Docs: Create a new document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-create)
- [Elastic Docs: Index a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-index)
- [Elastic Docs: Update a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-update)
- [Elastic Docs: Delete a document](https://www.elastic.co/docs/api/elasticsearch/operation/operation-delete)
- [Elastic Docs: Bulk API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-bulk)
- [Elastic Docs: Mapping reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference)
- [Elastic Docs: Dynamic mapping](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dynamic)
- [Elastic Docs: Simulate an ingest pipeline](https://www.elastic.co/docs/api/elasticsearch/operation/operation-ingest-simulate)
- [Elastic Docs: Simulate data ingestion](https://www.elastic.co/docs/api/elasticsearch/operation/operation-simulate-ingest)
- [Elastic Docs: Optimistic concurrency control](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/optimistic-concurrency-control)
- [Elastic Docs: Refresh parameter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/refresh-parameter)
- [Testcontainers for Java: Elasticsearch module](https://java.testcontainers.org/modules/elasticsearch/)
- [Spring Boot: Auto-configured Data Elasticsearch tests](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html)

Kiểm thử CRUD, mapping, pipeline và OCC cần chạy trên một Elasticsearch thật với dữ liệu cô lập. Khi test xác nhận cả response, trạng thái document, search visibility và kết quả xung đột, nó sẽ bảo vệ được những hành vi quan trọng nhất của luồng ghi và cập nhật dữ liệu.
