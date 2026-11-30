# ElasticsearchOperations và NativeQuery cho truy vấn chuyên biệt

Bài học thuộc chương **Spring Data Elasticsearch** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Nội dung cũng thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch.

Spring Data Elasticsearch cung cấp một lớp thao tác theo mô hình domain để ứng dụng làm việc với document, index và truy vấn mà không phải tự quản lý từng HTTP request. Khi truy vấn chỉ gồm điều kiện đơn giản, repository hoặc CriteriaQuery có thể đủ. Khi cần Query DSL chuyên biệt như nested query, function score, aggregation, geo query, field collapse hoặc kNN, **ElasticsearchOperations kết hợp NativeQuery** cho phép tận dụng đầy đủ các builder có kiểu dữ liệu của Elasticsearch Java API Client.

Bài học tập trung vào cách chọn đúng abstraction, xây dựng NativeQuery, thực thi qua ElasticsearchOperations, đọc SearchHits và kết quả aggregation, xử lý phân trang/streaming và vận hành truy vấn phức tạp an toàn.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt ElasticsearchOperations, DocumentOperations, SearchOperations và IndexOperations.
- Dùng ElasticsearchOperations để lưu, lấy, đếm và tìm kiếm document.
- Chọn giữa CriteriaQuery, StringQuery và NativeQuery.
- Xây dựng bool query với must, should, must_not và filter.
- Viết nested query, range query, aggregation và truy vấn vector bằng NativeQuery.
- Đọc SearchHits, SearchHit, score, sort values, highlight và aggregations.
- Phân trang dữ liệu và xử lý tập kết quả lớn bằng streaming.
- Kiểm soát mapping field, alias, quyền truy cập và hiệu năng.
- Kiểm thử truy vấn chuyên biệt bằng dữ liệu đại diện và đối chiếu REST DSL.

## 1. ElasticsearchOperations trong Spring Data Elasticsearch

### 1.1. Các abstraction chính

Spring Data Elasticsearch chia các thao tác theo phạm vi của Elasticsearch API:

| Abstraction | Trách nhiệm | Ví dụ |
|---|---|---|
| ElasticsearchOperations | Điểm truy cập tổng hợp cho thao tác document và search | Inject vào service để xử lý nghiệp vụ |
| DocumentOperations | Lưu, cập nhật, lấy và xóa document | save, get, delete |
| SearchOperations | Thực thi query và trả về search result | search, count, searchForStream, multiSearch |
| IndexOperations | Quản lý index-level metadata | create index, mapping, settings, alias |

ElasticsearchOperations là abstraction thường được inject vào service. Khi cần quản lý index cụ thể, lấy IndexOperations từ operations bằng entity class hoặc IndexCoordinates.

### 1.2. Vì sao dùng Operations thay cho gọi client trực tiếp?

ElasticsearchOperations giúp ứng dụng làm việc với domain object và các kiểu kết quả của Spring Data. Lớp này phối hợp mapping converter, entity metadata, callback và exception translation của Spring.

Một service có thể gọi:

- save(entity) để ghi document.
- get(id, Entity.class) để lấy document theo ID.
- delete(id, Entity.class) để xóa document.
- search(query, Entity.class, index) để chạy truy vấn.
- count(query, Entity.class, index) để đếm document phù hợp.
- indexOps(Entity.class) để lấy thao tác quản lý index.

Khi truy vấn cần API Elasticsearch chuyên sâu, NativeQuery đưa Query DSL của Java API Client vào cùng abstraction này.

### 1.3. Operations không tự động tạo mọi index

Việc có bean ElasticsearchOperations không có nghĩa index và mapping đã được tạo. Với cách dùng Operations trực tiếp, ứng dụng cần chủ động tạo index/mapping nếu quy trình triển khai yêu cầu.

Có thể dùng IndexOperations để kiểm tra và quản lý index. Spring Data Elasticsearch cũng có cơ chế tạo index/mapping khi khởi tạo repository nếu được cấu hình. Hãy chọn một nơi chịu trách nhiệm schema migration để tránh nhiều instance cùng thay đổi mapping trong lúc khởi động.

## 2. Chuẩn bị entity và mapping

Ví dụ xuyên suốt bài học là catalog sản phẩm. Ứng dụng cần tìm kiếm theo tên, lọc theo category/status, lọc giá và thời gian, đồng thời truy vấn các biến thể sản phẩm.

### 2.1. Entity Product

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;

import java.time.Instant;
import java.util.List;

@Document(indexName = "products")
public class Product {

    @Id
    private String id;

    @MultiField(
        mainField = @Field(type = FieldType.Text, analyzer = "standard"),
        otherFields = {
            @InnerField(suffix = "keyword", type = FieldType.Keyword)
        }
    )
    private String name;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.Double)
    private Double price;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    @Field(type = FieldType.Nested)
    private List<ProductVariant> variants;

    // Constructors, getters and setters
}
```

Biến thể có thể được ánh xạ thành nested document:

```java
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

public class ProductVariant {

    @Field(type = FieldType.Keyword)
    private String color;

    @Field(type = FieldType.Keyword)
    private String size;

    @Field(type = FieldType.Boolean)
    private Boolean available;

    // Constructors, getters and setters
}
```

`@Document` khai báo index mặc định của entity. `@Id` xác định document ID. `@Field` mô tả kiểu field trong Elasticsearch. `@MultiField` tạo field text và subfield keyword để cùng một giá trị có thể phục vụ full-text search và sort/aggregation.

Nếu ứng dụng dùng tên field khác tên property Java, hãy kiểm tra mapping được tạo và tên field mà Query DSL cần tham chiếu. Với NativeQuery, nên viết rõ tên field theo mapping thực tế của Elasticsearch.

### 2.2. IndexCoordinates

Có thể dùng index mặc định từ `@Document`, hoặc truyền IndexCoordinates để chỉ rõ index/alias cần truy vấn:

```java
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;

IndexCoordinates products = IndexCoordinates.of("products");
```

Dùng alias giúp service không phụ thuộc tên index vật lý. Cần bảo đảm mapping của các index mà alias trỏ tới tương thích với entity được dùng để deserialize kết quả.

## 3. Inject ElasticsearchOperations vào service

Thông thường Spring Boot hoặc cấu hình Spring Data Elasticsearch đã tạo bean ElasticsearchOperations. Service chỉ cần constructor injection:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.stereotype.Service;

@Service
public class ProductSearchService {

    private final ElasticsearchOperations operations;
    private final IndexCoordinates productsIndex =
        IndexCoordinates.of("products");

    public ProductSearchService(ElasticsearchOperations operations) {
        this.operations = operations;
    }
}
```

Dùng cùng một bean trong suốt vòng đời ứng dụng. Không tạo template hoặc client mới cho mỗi lần gọi service. Nếu ứng dụng cần nhiều cluster hoặc nhiều cấu hình client, hãy khai báo bean có qualifier rõ ràng và inject đúng instance.

## 4. Chọn kiểu Query phù hợp

Spring Data Elasticsearch có ba kiểu Query thường dùng:

| Kiểu Query | Cách xây dựng | Khi phù hợp |
|---|---|---|
| CriteriaQuery | Ghép Criteria bằng Java API của Spring Data | Điều kiện đơn giản, ít phụ thuộc cú pháp Elasticsearch |
| StringQuery | Truyền JSON Query DSL dạng chuỗi | Đã có JSON query cố định hoặc cần chuyển tiếp query được quản lý bên ngoài |
| NativeQuery | Dùng builder của Elasticsearch Java API Client | Truy vấn chuyên biệt, aggregation, nested, vector, collapse, suggest và các tính năng Query DSL |

CriteriaQuery thuận tiện cho điều kiện đơn giản. StringQuery cho phép giữ nguyên JSON nhưng dễ phát sinh lỗi cú pháp, khó refactor và thiếu kiểm tra kiểu khi query thay đổi. NativeQuery phù hợp khi cần kiểm soát chi tiết Query DSL mà vẫn sử dụng builder có kiểu dữ liệu.

### 4.1. CriteriaQuery cho truy vấn đơn giản

Ví dụ tìm sản phẩm theo category và giá:

```java
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.CriteriaQuery;

Criteria criteria = new Criteria("category").is("keyboard")
    .and("price").greaterThanEqual(500000.0)
    .and("price").lessThanEqual(3000000.0);

CriteriaQuery query = new CriteriaQuery(criteria);

var results = operations.search(
    query,
    Product.class,
    productsIndex
);
```

CriteriaQuery giúp diễn đạt điều kiện theo property mà không cần tự xây dựng toàn bộ cấu trúc Query DSL. Với truy vấn lồng nhau hoặc cần nhiều tính năng Elasticsearch chuyên biệt, chuyển sang NativeQuery sẽ rõ ràng hơn.

### 4.2. NativeQuery dùng Query DSL của Elasticsearch Java API Client

NativeQuery nằm trong package `org.springframework.data.elasticsearch.client.elc`. Nó sử dụng các builder từ Elasticsearch Java API Client, vì vậy có thể biểu diễn các query variant mà Criteria API không hỗ trợ đầy đủ.

NativeQuery dùng integration với Elasticsearch Java API Client mới và có từ Spring Data Elasticsearch 4.4. Các ví dụ theo kiểu builder ELC hiện đại; khi áp dụng, hãy để Spring Boot/Spring Data BOM quản lý các phiên bản tương thích và kiểm tra API của đúng release dự án. Không trộn kiểu query hoặc import từ các ví dụ cũ dùng High Level REST Client.

Ví dụ import:

```java
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.SearchHits;
```

Trong các ví dụ dưới đây, lambda `withQuery` nhận builder của Elasticsearch Java API Client. Bạn không cần import riêng kiểu Query DSL nếu chỉ dùng builder lambda.

## 5. Bool query: kết hợp điều kiện tìm kiếm và lọc

Một truy vấn sản phẩm thường có hai nhóm điều kiện:

- Điều kiện ảnh hưởng relevance score, ví dụ match tên sản phẩm.
- Điều kiện lọc bắt buộc, ví dụ status, category, giá và thời gian.

Dùng bool query để ghép các nhánh:

- `must`: điều kiện phải khớp và có thể ảnh hưởng score.
- `should`: điều kiện tăng điểm hoặc điều kiện tùy chọn tùy `minimum_should_match`.
- `must_not`: loại document khớp điều kiện.
- `filter`: điều kiện bắt buộc nhưng không tính relevance score.

### 5.1. Ví dụ tìm kiếm sản phẩm đang bán

```java
import co.elastic.clients.elasticsearch._types.FieldValue;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;

NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.bool(b -> b
        .must(m -> m.match(mm -> mm
            .field("name")
            .query("wireless mechanical keyboard")
        ))
        .filter(f -> f.term(t -> t
            .field("status")
            .value(FieldValue.of("active"))
        ))
        .filter(f -> f.term(t -> t
            .field("category")
            .value(FieldValue.of("keyboard"))
        ))
        .mustNot(mn -> mn.term(t -> t
            .field("brand")
            .value(FieldValue.of("blocked-brand"))
        ))
    ))
    .withPageable(PageRequest.of(0, 20))
    .build();

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);
```

Query tìm sản phẩm có nội dung phù hợp với cụm từ, đồng thời chỉ giữ sản phẩm đang active thuộc category keyboard và loại bỏ brand nằm trong danh sách bị chặn.

### 5.2. Tách filter ra khỏi query

NativeQuery còn có `withFilter`. Có thể dùng nó khi toàn bộ query chính phục vụ relevance, còn một nhóm điều kiện chỉ giới hạn tập document:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.match(m -> m
        .field("name")
        .query("wireless keyboard")
    ))
    .withFilter(f -> f.bool(b -> b
        .filter(ff -> ff.term(t -> t
            .field("status")
            .value(FieldValue.of("active"))
        ))
        .filter(ff -> ff.term(t -> t
            .field("category")
            .value(FieldValue.of("keyboard"))
        ))
    ))
    .withPageable(PageRequest.of(0, 20))
    .build();
```

Filter không đóng góp vào score. Các filter dạng term/range thường có thể được Elasticsearch xử lý hiệu quả và có cơ hội dùng filter cache khi phù hợp. Không nên đưa điều kiện phân loại chính xác vào match query nếu nghiệp vụ yêu cầu so khớp keyword.

### 5.3. Khi nào dùng should?

Dùng `should` để tăng score cho kết quả thỏa thêm tiêu chí:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.bool(b -> b
        .must(m -> m.match(mm -> mm
            .field("name")
            .query("keyboard")
        ))
        .should(s -> s.term(t -> t
            .field("brand")
            .value(FieldValue.of("keychron"))
            .boost(2.0f)
        ))
        .should(s -> s.term(t -> t
            .field("featured")
            .value(FieldValue.of(true))
            .boost(1.5f)
        ))
        .minimumShouldMatch("0")
    ))
    .build();
```

Trong ví dụ có `must`, các nhánh `should` chỉ đóng vai trò tăng điểm vì `minimumShouldMatch` bằng 0. Nếu muốn ít nhất một nhánh should phải khớp, đặt `minimumShouldMatch("1")` hoặc cấu hình phù hợp với logic truy vấn.

## 6. Range query và sort

Range query dùng để lọc theo khoảng số hoặc thời gian. Với date field, dùng date range builder:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.bool(b -> b
        .filter(f -> f.range(r -> r.date(d -> d
            .field("createdAt")
            .gte("2026-11-01T00:00:00Z")
            .lt("2026-12-01T00:00:00Z")
        )))
        .filter(f -> f.range(r -> r.number(n -> n
            .field("price")
            .gte(co.elastic.clients.json.JsonData.of(500000))
            .lte(co.elastic.clients.json.JsonData.of(3000000))
        )))
    ))
    .withSort(s -> s.field(f -> f
        .field("createdAt")
        .order(co.elastic.clients.elasticsearch._types.SortOrder.Desc)
    ))
    .withPageable(PageRequest.of(0, 20))
    .build();
```

Dùng cận `gte` và `lt` cho khoảng thời gian thường giúp biểu diễn các khoảng liền nhau không bị chồng lấn. Ví dụ khoảng tháng 11 bắt đầu từ ngày 1 và kết thúc trước ngày 1 tháng 12 theo UTC.

Sort phải dùng field có mapping hỗ trợ sort, thường là keyword, numeric hoặc date. Không sort trực tiếp trên text field nếu không có field phù hợp như subfield keyword.

## 7. Nested query cho mảng object có quan hệ

Nếu variants được mapping là nested, mỗi phần tử được truy vấn trong phạm vi object riêng. Điều này quan trọng khi cần bảo đảm các điều kiện cùng khớp trên một variant.

Ví dụ tìm sản phẩm có một variant vừa màu đen vừa còn hàng:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.nested(n -> n
        .path("variants")
        .query(nq -> nq.bool(b -> b
            .filter(f -> f.term(t -> t
                .field("variants.color")
                .value(FieldValue.of("black"))
            ))
            .filter(f -> f.term(t -> t
                .field("variants.available")
                .value(FieldValue.of(true))
            ))
        ))
    ))
    .build();

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);
```

Nếu variants được mapping là object thông thường thay vì nested, Elasticsearch có thể ghép điều kiện giữa các phần tử khác nhau của cùng một mảng object. Vì vậy, mapping và query phải được thiết kế cùng nhau.

## 8. Aggregation với NativeQuery

NativeQuery có thể thêm một hoặc nhiều aggregation bằng `withAggregation`. Điều này hữu ích khi cần trả về danh sách kết quả và thống kê trong cùng một request.

Ví dụ lấy sản phẩm phù hợp với query và thống kê số lượng theo category cùng giá trung bình:

```java
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;

NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.match(m -> m
        .field("name")
        .query("keyboard")
    ))
    .withAggregation("by_category", Aggregation.of(a -> a
        .terms(t -> t
            .field("category")
            .size(20)
        )
    ))
    .withAggregation("average_price", Aggregation.of(a -> a
        .avg(avg -> avg.field("price"))
    ))
    .withPageable(PageRequest.of(0, 10))
    .build();

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);
```

Query áp dụng cho cả hit và aggregation: aggregation chỉ thống kê tập document đã thỏa query. Nếu cần một aggregation dùng filter riêng, hãy thiết kế filter aggregation trong Query DSL thay vì giả định `withFilter` là phạm vi riêng cho aggregation.

### 8.1. Đọc metadata aggregation

`SearchHits.getAggregations()` trả về `AggregationsContainer<?>`. Với client Elasticsearch hiện đại, implementation thường là `ElasticsearchAggregations`, cung cấp map aggregation theo tên.

```java
import org.springframework.data.elasticsearch.client.elc.ElasticsearchAggregation;
import org.springframework.data.elasticsearch.client.elc.ElasticsearchAggregations;

if (hits.hasAggregations()) {
    ElasticsearchAggregations aggregations =
        (ElasticsearchAggregations) hits.getAggregations();

    ElasticsearchAggregation byCategory =
        aggregations.get("by_category");

    var categoryAggregate =
        byCategory.aggregation().getAggregate();

    // categoryAggregate là typed Aggregate của Elasticsearch Java API Client.
    // Với terms trên keyword, đọc variant sterms();
    // với terms trên field số, đọc variant lterms() hoặc variant tương ứng.
}
```

`Aggregate` là một kiểu union; variant cần đọc phụ thuộc loại aggregation và mapping của field. Với terms aggregation trên keyword, kết quả thường là string terms. Với numeric terms, kiểu bucket khác. Không ép tất cả kết quả aggregation thành cùng một kiểu bucket.

Nếu ứng dụng hỗ trợ nhiều kiểu index hoặc nhiều phiên bản schema, kiểm tra tên aggregation và variant trước khi đọc. Nên chuyển kết quả thành DTO báo cáo của ứng dụng thay vì để tầng controller phụ thuộc trực tiếp vào model Elasticsearch.

### 8.2. Aggregation-only query

Nếu chỉ cần số liệu, không cần trả về danh sách document, có thể giới hạn số hit bằng `withMaxResults(0)` và chỉ đọc aggregations:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.matchAll(m -> m))
    .withAggregation("by_category", Aggregation.of(a -> a
        .terms(t -> t.field("category").size(20))
    ))
    .withMaxResults(0)
    .build();
```

Aggregation có thể tốn tài nguyên khi cardinality cao hoặc có nhiều bucket lồng nhau. Hãy đặt size, giới hạn bucket và filter đúng phạm vi nghiệp vụ.

## 9. Truy vấn chuyên biệt khác

### 9.1. Geo query

NativeQuery có thể dùng các query builder địa lý của Elasticsearch Java API Client, chẳng hạn geo distance, geo bounding box hoặc geo shape. Trường nguồn phải có mapping phù hợp như `geo_point` hoặc `geo_shape`.

Một truy vấn tìm cửa hàng trong bán kính quanh vị trí người dùng cần xác định:

- Field địa lý và kiểu mapping.
- Tọa độ tâm.
- Bán kính và đơn vị.
- Sort theo khoảng cách nếu cần xếp hạng gần nhất.
- Điều kiện nghiệp vụ bổ sung như trạng thái mở cửa hoặc category.

Không dùng tọa độ đầu vào trực tiếp mà không kiểm tra phạm vi latitude/longitude và quyền truy cập dữ liệu theo tenant.

### 9.2. Highlight

Khi tìm kiếm full-text, highlight giúp giao diện hiển thị đoạn văn bản chứa từ khớp. NativeQuery kế thừa khả năng cấu hình highlight từ query builder của Spring Data.

Highlight là metadata của kết quả search, không phải một phần dữ liệu gốc trong entity. Đọc highlight từ SearchHit và render an toàn ở giao diện; không coi fragment HTML do search trả về là nội dung đã được tin cậy để chèn thẳng vào trang.

### 9.3. Field collapse

Field collapse giúp trả về một kết quả đại diện cho mỗi giá trị của một field, ví dụ một sản phẩm cho mỗi brand hoặc một bài viết cho mỗi nhóm. Trường collapse phải phù hợp với yêu cầu sort và mapping. Nếu cần nhiều kết quả cho mỗi nhóm hoặc phân trang bucket sâu, cân nhắc composite aggregation hoặc một thiết kế dữ liệu khác.

### 9.4. kNN vector search

Các phiên bản Spring Data Elasticsearch hỗ trợ `NativeQuery.withKnnSearches` từ 5.4. Cấu hình cụ thể phụ thuộc phiên bản client và kiểu vector mapping.

Ví dụ truy vấn gần đúng theo vector:

```java
import java.util.List;

List<Float> queryVector = embeddingService.embed(
    "wireless keyboard for office"
);

NativeQuery query = NativeQuery.builder()
    .withKnnSearches(knn -> knn
        .field("embedding")
        .queryVector(queryVector)
        .k(10)
        .numCandidates(100)
    )
    .build();

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);
```

Field `embedding` phải được mapping phù hợp và document phải có vector đã được tạo bằng cùng quy trình embedding. `numCandidates` lớn hơn có thể cải thiện chất lượng tìm kiếm nhưng tăng chi phí. Hãy đánh giá recall, latency và tài nguyên bằng dữ liệu thực tế.

Có thể kết hợp vector search với filter theo category, tenant hoặc trạng thái. Kiểm tra khả năng hỗ trợ filter của kNN theo phiên bản Elasticsearch và loại truy vấn đang dùng.

## 10. Thực thi query và đọc SearchHits

### 10.1. SearchHits và SearchHit

`operations.search(...)` trả về SearchHits, không chỉ là danh sách entity. Mỗi SearchHit chứa metadata của một kết quả:

- Document ID.
- Score.
- Sort values.
- Highlight fields.
- Inner hits nếu query có sử dụng.
- Entity đã được map về kiểu Java.

SearchHits cung cấp metadata toàn request:

- Total hits và quan hệ total hits.
- Max score.
- Danh sách SearchHit.
- Aggregations và suggest result.
- Execution duration.
- Search shard statistics nếu có.

Ví dụ duyệt kết quả:

```java
SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    productsIndex
);

System.out.println("Total hits: " + hits.getTotalHits());
System.out.println("Relation: " + hits.getTotalHitsRelation());
System.out.println("Max score: " + hits.getMaxScore());
System.out.println("Duration: " + hits.getExecutionDuration());

for (var hit : hits.getSearchHits()) {
    Product product = hit.getContent();

    System.out.println("ID: " + hit.getId());
    System.out.println("Score: " + hit.getScore());
    System.out.println("Name: " + product.getName());
    System.out.println("Highlights: " + hit.getHighlightFields());
}
```

Total hits relation có thể cho biết số lượng chính xác hoặc chỉ là cận dưới tùy cách Elasticsearch được yêu cầu đếm. Nếu API nghiệp vụ cần số lượng chính xác, cấu hình track total hits phù hợp và cân nhắc chi phí.

### 10.2. Khi chỉ cần entity

Nếu không cần score, highlight hoặc aggregation, có thể chuyển SearchHits thành danh sách content:

```java
List<Product> products = hits.getSearchHits()
    .stream()
    .map(hit -> hit.getContent())
    .toList();
```

Giữ SearchHits ở tầng service khi controller hoặc business logic cần score, total hits, execution duration hoặc metadata khác.

## 11. Phân trang và tập kết quả lớn

### 11.1. Phân trang thông thường

NativeQuery hỗ trợ Pageable:

```java
NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q.matchAll(m -> m))
    .withPageable(PageRequest.of(0, 25))
    .build();

SearchHits<Product> firstPage = operations.search(
    query,
    Product.class,
    productsIndex
);
```

Phân trang offset phù hợp cho các trang đầu với kích thước vừa phải. Elasticsearch giới hạn tổng số kết quả có thể lấy qua from/size bằng `index.max_result_window` mặc định thường là 10.000. Tăng giới hạn không phải cách tối ưu cho phân trang sâu.

### 11.2. Search after và Point in Time

Với tập dữ liệu lớn cần duyệt tuần tự, dùng search_after kết hợp Point in Time (PIT) thường phù hợp hơn offset pagination. NativeQuery kế thừa các thuộc tính như sort, searchAfter và pointInTime từ BaseQuery.

Quy trình tổng quát:

1. Mở PIT cho index cần duyệt.
2. Tạo query có sort ổn định, bao gồm tie-breaker duy nhất.
3. Lấy sort values của hit cuối trang.
4. Dùng các sort values đó làm search_after cho trang tiếp theo.
5. Tiếp tục cho đến khi hết kết quả.
6. Đóng PIT trong finally hoặc try/finally để giải phóng tài nguyên.

PIT giữ một góc nhìn dữ liệu ổn định trong thời gian duyệt. Nó tiêu thụ tài nguyên và cần được đóng khi hoàn tất. Không giữ PIT quá lâu hoặc tạo quá nhiều PIT đồng thời.

### 11.3. Streaming bằng SearchHitsIterator

SearchOperations cung cấp `searchForStream` để đọc kết quả theo từng batch. Iterator này sử dụng scroll context và phải được đóng.

```java
import org.springframework.data.elasticsearch.core.SearchHitsIterator;

try (SearchHitsIterator<Product> iterator =
         operations.searchForStream(
             query,
             Product.class,
             productsIndex
         )) {

    while (iterator.hasNext()) {
        Product product = iterator.next().getContent();
        process(product);
    }
}
```

Không gom toàn bộ dữ liệu lớn vào ArrayList nếu mục tiêu là giảm bộ nhớ. Xử lý từng hit và bảo đảm iterator được đóng kể cả khi xử lý gặp exception.

Scroll phù hợp cho một số tác vụ batch/export. Với phân trang tương tác sâu hoặc workload cần snapshot nhất quán, xem xét search_after + PIT.

## 12. Multi-search và tách truy vấn

Khi dashboard cần nhiều widget độc lập, có thể gửi nhiều query trong một multi-search thay vì tuần tự gọi nhiều request search riêng biệt.

Ví dụ các query có thể gồm:

- Danh sách sản phẩm phù hợp.
- Số lượng theo category.
- Giá trung bình theo brand.
- Số sản phẩm đang active.

SearchOperations cung cấp `multiSearch` với danh sách query và entity class. Hãy dùng cùng một IndexCoordinates khi các truy vấn nhắm đến cùng index, hoặc overload nhận danh sách index nếu từng query cần nguồn riêng.

Multi-search giảm số lần round-trip ở tầng ứng dụng nhưng không làm cho mỗi truy vấn miễn phí. Mỗi sub-search vẫn tiêu thụ tài nguyên shard. Giới hạn số query mỗi batch và đo thời gian tổng.

## 13. Tối ưu NativeQuery

### 13.1. Chỉ lấy field cần thiết

Nếu entity lớn nhưng màn hình chỉ cần vài field, dùng source filtering hoặc fields/doc values phù hợp. Điều này giảm dữ liệu truyền qua mạng và chi phí deserialize.

Không tắt `_source` một cách tùy tiện nếu ứng dụng cần map document về domain entity hoặc dùng update/reindex sau này.

### 13.2. Đưa điều kiện lọc vào filter context

Điều kiện như tenant, status, category và khoảng thời gian thường không cần score. Dùng filter giúp tách relevance khỏi logic lọc và có thể cải thiện hiệu quả thực thi.

Luôn áp dụng tenant filter ở server-side service layer hoặc cơ chế bảo mật Elasticsearch. Không tin tenantId do client gửi nếu chưa được xác thực với principal.

### 13.3. Kiểm soát aggregation

- Chỉ nhóm theo field keyword/numeric/date phù hợp.
- Đặt size cho terms aggregation.
- Dùng composite aggregation khi cần duyệt bucket lớn theo trang.
- Tránh nhiều tầng cardinality cao nếu không cần.
- Tách aggregation-only query khỏi truy vấn trả về nhiều document.
- Xác minh kết quả cardinality nếu nghiệp vụ cần số đếm chính xác.

### 13.4. Giới hạn phân trang và timeout

Đặt page size theo kích thước payload và UX. Không cho client tùy ý yêu cầu hàng chục nghìn kết quả. Đặt timeout ở query và ở tầng HTTP/service để tránh request treo vô hạn.

Timeout của search không đồng nghĩa mọi shard đều đã dừng ngay lập tức. Theo dõi partial result và shard failure nếu ứng dụng cần kết quả nghiêm ngặt.

### 13.5. Theo dõi query thực tế

Dùng slow log, search stats, application tracing và metrics để xác định truy vấn chậm. Ghi log query name, index alias, thời gian thực thi, page size và trạng thái lỗi; tránh ghi dữ liệu nhạy cảm hoặc toàn bộ query chứa thông tin cá nhân.

Có thể dùng profile API trong môi trường kiểm tra để phân tích query plan, nhưng không bật profile cho mọi request production vì chi phí bổ sung.

## 14. Bảo mật và kiểm soát truy vấn

NativeQuery có sức biểu đạt lớn nên tầng service cần kiểm soát những gì người dùng cuối được phép yêu cầu.

- Không nhận một object Query DSL tùy ý từ request HTTP rồi chuyển thẳng xuống Elasticsearch.
- Allowlist field được phép sort, filter, aggregate và highlight.
- Validate kiểu dữ liệu, khoảng thời gian, page size và danh sách ID.
- Thêm tenant filter từ thông tin đã xác thực ở server.
- Dùng index privileges và DLS/FLS nếu cần ranh giới bảo mật ở cluster.
- Không để API truy vấn chuyên biệt trở thành đường vòng bỏ qua authorization của repository hoặc service.
- Giới hạn quyền của service account theo index và thao tác thực tế.

Alias filter không thay thế security policy. Query filter do ứng dụng tự xây dựng cũng không thay thế DLS khi cần bảo vệ dữ liệu trước nhiều loại client truy cập trực tiếp.

## 15. Xử lý lỗi khi chạy Operations

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Field not found hoặc query lỗi | Mapping không có field hoặc sai tên | Đọc mapping và kiểm tra tên field thực tế |
| Query trả về rỗng | Filter quá chặt, sai keyword/text hoặc sai timezone | Đối chiếu request DSL và document mẫu |
| Nested query không có kết quả | Field được map là object thay vì nested | Kiểm tra mapping và thiết kế lại index nếu cần |
| Aggregation không có bucket | Field thiếu doc values hoặc query lọc hết dữ liệu | Kiểm tra mapping, filter và sample document |
| Sort lỗi | Sort trên text field không có keyword subfield | Dùng field keyword hoặc mapping phù hợp |
| Too many buckets | Aggregation cardinality cao hoặc size quá lớn | Giảm bucket, filter, dùng composite |
| Circuit breaker | Query/aggregation vượt giới hạn tài nguyên | Giảm cardinality, concurrency, page size |
| Connection/timeout | Cluster hoặc network chậm | Kiểm tra health, timeout, connection pool và retry |
| Mapping exception | Entity mapping không khớp index hiện có | Kiểm tra @Field, converter và schema migration |

Spring Data dịch nhiều lỗi client thành DataAccessException tương ứng. Nên phân loại lỗi theo nguyên nhân: validation/mapping, authorization, conflict, timeout hoặc cluster overload. Chỉ retry lỗi tạm thời; không retry vô hạn query sai field hoặc thiếu quyền.

## 16. Kiểm thử truy vấn chuyên biệt

### 16.1. Kiểm thử logic

Với mỗi NativeQuery, chuẩn bị document đại diện cho:

- Một document khớp toàn bộ điều kiện.
- Document chỉ khớp match nhưng sai filter.
- Document có field thiếu hoặc null.
- Document có nhiều phần tử nested.
- Document nằm ở ranh giới range.
- Document có giá trị keyword khác nhau về chữ hoa/thường nếu normalizer được dùng.

Kiểm tra kết quả SearchHits, score, sort values và aggregations riêng biệt. Không chỉ assert danh sách ID nếu query có relevance hoặc aggregation.

### 16.2. Kiểm thử mapping và integration

Test nên chạy với Elasticsearch version phù hợp với môi trường triển khai. Dùng index riêng cho test, tạo mapping trước khi nạp fixture và xóa index test sau khi hoàn tất.

Kiểm tra:

- Query builder tạo ra kết quả đúng.
- Mapping converter map entity và field đúng.
- Alias hoặc IndexCoordinates trỏ đúng index.
- Nested query giữ quan hệ object.
- Aggregation trả đúng bucket/metric.
- PIT/streaming được đóng khi test kết thúc.
- Lỗi mapping và permission được xử lý đúng.

Mock ElasticsearchOperations phù hợp để test service logic và cách service xây dựng/dispatch query. Mock không chứng minh Elasticsearch thực thi Query DSL đúng; cần integration test cho các query chuyên biệt.

## 17. Bài thực hành

Xây dựng service tìm kiếm catalog với các chức năng:

1. Tạo Product entity có name, category, status, price, createdAt và variants nested.
2. Inject ElasticsearchOperations vào ProductSearchService.
3. Viết CriteriaQuery cho truy vấn category và khoảng giá.
4. Viết NativeQuery bool để tìm sản phẩm theo tên và lọc status/category.
5. Viết nested query để tìm variant màu đen còn hàng.
6. Thêm range query theo thời gian và sort theo createdAt.
7. Thêm terms aggregation theo category và average price.
8. Đọc SearchHits và trả score, total hits, duration về DTO.
9. Dùng SearchHitsIterator để xuất một tập dữ liệu lớn theo batch.
10. Thêm kNN query nếu phiên bản Spring Data Elasticsearch và mapping vector hỗ trợ.
11. Viết integration test cho từng trường hợp đúng/sai.
12. Đo thời gian query và điều chỉnh filter, page size, aggregation size.

### Câu hỏi thảo luận

- Khi nào ElasticsearchOperations phù hợp hơn repository?
- CriteriaQuery và NativeQuery khác nhau ở mức biểu đạt nào?
- Vì sao NativeQuery dùng builder từ Elasticsearch Java API Client?
- Khi nào nên dùng `withFilter` thay cho `must`?
- Vì sao nested query cần mapping nested?
- `SearchHits` khác danh sách entity ở những thông tin nào?
- Khi nào total hits chỉ là lower bound?
- Vì sao aggregation có thể trả kết quả dù danh sách hit rỗng?
- Khi nào dùng search_after + PIT thay cho PageRequest?
- Vì sao SearchHitsIterator phải được đóng?
- Multi-search giảm round-trip nhưng vẫn có chi phí shard như thế nào?
- Làm sao bảo đảm NativeQuery không bỏ qua tenant authorization?

## 18. Checklist production

- [ ] Đã inject ElasticsearchOperations như bean dùng chung.
- [ ] Đã xác định entity mapping và index/alias đích.
- [ ] Đã chọn CriteriaQuery hoặc NativeQuery theo độ phức tạp.
- [ ] Đã dùng đúng package NativeQuery của Elasticsearch Java Client integration.
- [ ] Đã phân biệt must/should/must_not/filter.
- [ ] Đã xác minh nested query khớp mapping nested.
- [ ] Đã giới hạn page size, sort field và aggregation size.
- [ ] Đã kiểm soát total hits và timeout theo yêu cầu API.
- [ ] Đã xử lý SearchHits metadata và aggregation result theo kiểu dữ liệu.
- [ ] Đã đóng SearchHitsIterator và PIT sau khi dùng.
- [ ] Đã kiểm tra late/partial results và shard failures khi cần.
- [ ] Đã áp dụng tenant filter và authorization phía server.
- [ ] Đã giới hạn quyền service account và không nhận raw Query DSL từ client.
- [ ] Đã có integration test trên Elasticsearch version tương thích.
- [ ] Đã theo dõi query latency, slow log, failures và circuit breaker.

## 19. Tài liệu tham khảo

- [Spring Data Elasticsearch — Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
- [Spring Data Elasticsearch — Object Mapping](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/object-mapping.html)
- [Spring Data Elasticsearch — Miscellaneous Operation Support](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/misc.html)
- [NativeQuery API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/NativeQuery.html)
- [NativeQueryBuilder API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/NativeQueryBuilder.html)
- [ElasticsearchOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/ElasticsearchOperations.html)
- [SearchOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchOperations.html)
- [SearchHits API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchHits.html)

ElasticsearchOperations cung cấp lớp thao tác domain thống nhất cho ứng dụng Spring. NativeQuery mở rộng khả năng đó bằng toàn bộ Query DSL có kiểu dữ liệu của Elasticsearch Java API Client. Khi chọn đúng query abstraction, đọc SearchHits đầy đủ, kiểm soát filter/aggregation và quản lý phân trang/streaming đúng cách, ứng dụng có thể triển khai truy vấn chuyên biệt mà vẫn giữ được cấu trúc service, mapping và kiểm soát bảo mật của Spring Data Elasticsearch.

