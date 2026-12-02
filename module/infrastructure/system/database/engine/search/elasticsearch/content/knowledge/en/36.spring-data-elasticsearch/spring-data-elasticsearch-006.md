# SearchHit, SearchPage, aggregation và metadata kết quả

## 1. Mục tiêu và phạm vi

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, một search response không chỉ chứa danh sách document. Ứng dụng còn có thể cần biết document đến từ index nào, có ID và routing gì, được xếp hạng với score bao nhiêu, sort theo giá trị nào, phần văn bản nào được highlight, tổng số hit có chính xác hay chỉ là cận dưới, thời gian thực thi, shard statistics và các aggregation đi kèm.

Spring Data Elasticsearch đóng gói thông tin này qua các kiểu kết quả:

- SearchHit<T>: metadata gắn với một document.
- SearchHits<T>: tập các hit và metadata chung của một lần search.
- SearchPage<T>: một Page chứa SearchHit<T>, thường dùng trong repository paging.
- SearchHitsIterator<T> và SearchScrollHits<T>: các kiểu kết quả phục vụ streaming hoặc scroll.
- AggregationsContainer<?>: vùng chứa aggregation do client implementation cung cấp.

Bài học tập trung vào cách đọc và sử dụng các metadata này trong ElasticsearchOperations, repository và NativeQuery; cách tạo terms/metric/date histogram aggregations; và cách chọn pagination phù hợp.

Sau bài học, người học có thể:

1. Giải thích quan hệ giữa SearchHit, SearchHits và SearchPage.
2. Đọc document content cùng ID, index, routing, score, sort values, highlight, inner hits và explanation.
3. Đọc total hits, total hits relation, max score, execution duration, suggest, PIT ID và shard statistics.
4. Viết repository method trả SearchHits<T> hoặc SearchPage<T>.
5. Dùng NativeQuery để kết hợp query, pageable, sort và aggregation.
6. Đọc aggregation result thông qua ElasticsearchAggregations và ElasticsearchAggregation.
7. Phân biệt bucket aggregation với metric aggregation và hiểu các giới hạn của terms aggregation.
8. Dùng search_after cùng sort values và Point in Time (PIT) cho deep pagination.
9. Chọn giữa page/offset, search-after, scroll và streaming theo use case.
10. Tránh các lỗi phổ biến khi chuyển kết quả search thành DTO/API response.

Ví dụ API trong bài dựa trên Spring Data Elasticsearch 6.2.0 và Elasticsearch Java API Client mà phiên bản đó tích hợp. Khi dùng phiên bản khác, cần đối chiếu API Javadoc tương ứng; không trộn lớp của client cũ với client.elc hiện hành.

## 2. Mô hình dữ liệu dùng trong ví dụ

### 2.1. Product document

Ta dùng index products với các field phục vụ tìm kiếm, lọc, sort và aggregation:

```http
PUT /products
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Mapping cần chọn đúng kiểu dữ liệu:

- name và description là text để full-text search.
- name.keyword, category, brand, status là keyword để exact match, sort và terms aggregation.
- price là numeric để sum/avg/stats.
- created_at là date để sort và date histogram.

Terms aggregation trên text thường không phù hợp vì fielddata mặc định bị tắt. Với category/brand, dùng keyword.

### 2.2. Entity Java

```java
import java.time.Instant;
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;

@Document(indexName = "products")
public class Product {
    @Id
    private String id;

    @Field(type = FieldType.Keyword)
    private String sku;

    @MultiField(
        mainField = @Field(type = FieldType.Text),
        otherFields = {
            @InnerField(suffix = "keyword", type = FieldType.Keyword)
        }
    )
    private String name;

    @Field(type = FieldType.Text)
    private String description;

    @Field(type = FieldType.Keyword)
    private String category;

    @Field(type = FieldType.Keyword)
    private String brand;

    @Field(type = FieldType.Double)
    private Double price;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(name = "created_at", type = FieldType.Date)
    private Instant createdAt;

    // Constructors, getters and setters omitted.
}
```

Để có multi-field name.keyword, cần khai báo mapping bằng index template hoặc annotation multi-field phù hợp với phiên bản Spring Data. Ví dụ rút gọn trên minh họa entity field; mapping thực tế ở Elasticsearch là nguồn quyết định aggregation/sort có chạy được hay không.

## 3. Cấu trúc kết quả search

### 3.1. Quan hệ giữa ba kiểu chính

```mermaid
flowchart TD
    A["Search response"] --> B["SearchHits<T>"]
    B --> C["SearchHit<T> #1"]
    B --> D["SearchHit<T> #2"]
    B --> E["SearchHit<T> ..."]
    B --> F["Metadata chung"]
    F --> F1["totalHits + relation"]
    F --> F2["maxScore + executionDuration"]
    F --> F3["aggregations + suggest"]
    F --> F4["PIT ID + shard statistics"]
    G["SearchPage<T>"] --> H["Page<SearchHit<T>>"]
    G --> B
```

Một SearchHit<T> mô tả một kết quả. SearchHits<T> là tập hit và metadata của toàn bộ search. SearchPage<T> bổ sung giao diện Page của Spring Data Commons để truy cập page number, page size, sort, tổng số phần tử và điều hướng trang; nó cũng cung cấp getSearchHits() để lấy metadata search gốc.

Không đồng nhất SearchHits<T> với List<T>:

- List<T> chỉ giữ entity content.
- List<SearchHit<T>> giữ metadata theo từng document.
- SearchHits<T> giữ cả danh sách SearchHit<T> và metadata cấp search.
- SearchPage<T> giữ thông tin paging cùng SearchHits<T>.

Nếu chuyển SearchHits<T> thành List<T> quá sớm, ứng dụng sẽ mất score, highlight, sort values và những thông tin cần để giải thích kết quả hoặc tạo trang tiếp theo.

### 3.2. SearchHit<T>: metadata theo từng document

SearchHit<T> cung cấp các thông tin quan trọng:

| Method | Ý nghĩa | Use case |
| --- | --- | --- |
| getContent() | Entity đã được map sang kiểu T | Trả dữ liệu sản phẩm cho tầng nghiệp vụ. |
| getId() | Elasticsearch document ID | Link chi tiết hoặc thao tác document. |
| getIndex() | Index chứa document | Search qua alias/wildcard nhiều index. |
| getRouting() | Routing value nếu có | Debug hoặc tạo link/operation theo tenant. |
| getScore() | Relevance score của hit | Hiển thị/điều tra ranking khi query có score. |
| getSortValues() | Giá trị sort của hit | Làm cursor cho search_after. |
| getHighlightFields() | Map field → danh sách đoạn highlight | Hiển thị snippet trong trang tìm kiếm. |
| getInnerHits() | Các nested/inner hits theo tên | Hiển thị thành phần con match trong document cha. |
| getNestedMetaData() | Metadata vị trí nested hit | Xác định nested path/offset. |
| getExplanation() | Explanation nếu request yêu cầu | Debug vì sao document có score đó. |
| getMatchedQueries() | Named query đã match và score tương ứng | Hiển thị nhãn/badge theo điều kiện query. |

Ví dụ đọc metadata:

```java
SearchHits<Product> searchHits = operations.search(query, Product.class);

for (SearchHit<Product> hit : searchHits) {
    Product product = hit.getContent();

    System.out.println("id       = " + hit.getId());
    System.out.println("index    = " + hit.getIndex());
    System.out.println("routing  = " + hit.getRouting());
    System.out.println("score    = " + hit.getScore());
    System.out.println("product  = " + product.getName());
    System.out.println("sort     = " + hit.getSortValues());

    List<String> snippets = hit.getHighlightField("description");
    snippets.forEach(snippet -> System.out.println("highlight = " + snippet));
}
```

getHighlightField("description") trả danh sách rỗng khi field không có highlight; có thể dùng trực tiếp mà không cần kiểm tra null. getExplanation() có thể null nếu query không bật explain. getRouting() và getNestedMetaData() cũng có thể không có giá trị.

getScore() không phải lúc nào cũng có ý nghĩa xếp hạng. Nếu query chỉ filter hoặc kết quả được sort theo field, score có thể không hữu ích tùy request. Không nên coi score là xác suất.

### 3.3. SearchHits<T>: metadata chung của search

SearchHits<T> cung cấp:

| Method | Ý nghĩa |
| --- | --- |
| getSearchHits() / getSearchHit(index) | Danh sách hoặc một hit theo vị trí. |
| getTotalHits() | Tổng số document match theo tracking đã cấu hình. |
| getTotalHitsRelation() | Cho biết total hits chính xác hay chỉ là cận dưới. |
| getMaxScore() | Score cao nhất trong kết quả. |
| getExecutionDuration() | Thời gian thực thi search được Elasticsearch trả về. |
| getAggregations() / hasAggregations() | Aggregation results nếu request có yêu cầu. |
| getSuggest() / hasSuggest() | Suggest response nếu request có suggest. |
| getPointInTimeId() | PIT ID mới được trả về trong search dùng PIT. |
| getSearchShardStatistics() | Thống kê shard của search nếu có. |

Ví dụ:

```java
System.out.println("total hits = " + searchHits.getTotalHits());
System.out.println("relation   = " + searchHits.getTotalHitsRelation());
System.out.println("max score  = " + searchHits.getMaxScore());
System.out.println("duration   = " + searchHits.getExecutionDuration());
System.out.println("has aggs   = " + searchHits.hasAggregations());
System.out.println("has suggest= " + searchHits.hasSuggest());
System.out.println("shards     = " + searchHits.getSearchShardStatistics());
```

### 3.4. Total hits relation: chính xác hay cận dưới

getTotalHits() phải được đọc cùng getTotalHitsRelation():

- EQUAL_TO: Elasticsearch đã đếm chính xác tổng số hit.
- GREATER_THAN_OR_EQUAL_TO: số trả về là cận dưới; tổng thật có thể lớn hơn.
- OFF: total hits tracking bị tắt, không nên dùng giá trị total hits như một con số đầy đủ.

Việc đếm toàn bộ hit có thể tốn tài nguyên. Nếu query đặt giới hạn track_total_hits_up_to, Elasticsearch có thể dừng đếm sau ngưỡng. Khi đó giao diện không được ghi “chính xác N kết quả” nếu relation là GREATER_THAN_OR_EQUAL_TO; nên hiển thị “N+ kết quả” hoặc thông điệp phù hợp.

Nếu nghiệp vụ cần con số chính xác, cấu hình tracking phù hợp và chấp nhận chi phí. Không mặc định yêu cầu exact total cho mọi trang search.

### 3.5. Execution duration và shard statistics

getExecutionDuration() phản ánh thời gian thực thi do Elasticsearch báo về, không phải toàn bộ thời gian người dùng chờ ở trình duyệt. Nó không thay thế latency đo tại ứng dụng, vốn còn gồm network, queue, serialization và xử lý sau search.

getSearchShardStatistics() giúp quan sát số shard được tham gia/thành công/thất bại và lỗi shard nếu có. Khi kết quả thiếu hoặc không ổn định, cần kiểm tra shard failures thay vì chỉ dựa vào số hit. Metadata shard có thể null tùy đường thực thi/response.

## 4. Truy vấn bằng repository và ElasticsearchOperations

### 4.1. Repository trả SearchHits

Repository method có thể trả SearchHits<T>, List<SearchHit<T>> hoặc Stream<SearchHit<T>> khi cần metadata theo document:

```java
import org.springframework.data.elasticsearch.repository.ElasticsearchRepository;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.annotations.Highlight;
import org.springframework.data.elasticsearch.annotations.HighlightField;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    SearchHits<Product> findByStatus(String status);

    @Highlight(fields = {
        @HighlightField(name = "description")
    })
    SearchHits<Product> findByNameOrDescription(String name, String description);
}
```

Ví dụ gọi repository:

```java
SearchHits<Product> hits = productRepository.findByStatus("published");

for (SearchHit<Product> hit : hits) {
    Product product = hit.getContent();
    System.out.printf(
        "id=%s score=%f name=%s%n",
        hit.getId(),
        hit.getScore(),
        product.getName()
    );
}
```

Nếu chỉ trả List<Product>, ứng dụng sẽ không còn SearchHit metadata. Chọn return type dựa trên nhu cầu của tầng gọi; không cần giữ metadata nếu use case chỉ cần entity.

### 4.2. Repository trả SearchPage

Khi cần phân trang theo mô hình Spring Data Page và vẫn giữ search metadata:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.elasticsearch.core.SearchPage;

public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    SearchPage<Product> findByStatus(String status, Pageable pageable);
}

Pageable pageable = PageRequest.of(0, 20);
SearchPage<Product> page =
    productRepository.findByStatus("published", pageable);

System.out.println("page number = " + page.getNumber());
System.out.println("page size   = " + page.getSize());
System.out.println("total pages = " + page.getTotalPages());
System.out.println("total items = " + page.getTotalElements());

SearchHits<Product> searchMetadata = page.getSearchHits();
System.out.println("max score   = " + searchMetadata.getMaxScore());
System.out.println("total rel.  = " + searchMetadata.getTotalHitsRelation());

for (SearchHit<Product> hit : page.getContent()) {
    System.out.println(hit.getId() + " " + hit.getContent().getName());
}
```

SearchPage<T> có generic là entity type T, nhưng content của Page là SearchHit<T>. Vì vậy vòng lặp nhận SearchHit<Product>, không phải Product. Gọi getSearchHits() để truy cập metadata cấp search như aggregations và execution duration.

### 4.3. Dùng ElasticsearchOperations với CriteriaQuery

CriteriaQuery phù hợp với điều kiện đơn giản có thể biểu diễn bằng Criteria:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.query.Criteria;
import org.springframework.data.elasticsearch.core.query.CriteriaQuery;
import org.springframework.data.elasticsearch.core.query.Query;

Criteria criteria = new Criteria("status").is("published")
    .and("price").lessThanEqual(500.0);

Query query = new CriteriaQuery(criteria);
query.setPageable(PageRequest.of(0, 20));

SearchHits<Product> hits = operations.search(
    query,
    Product.class,
    IndexCoordinates.of("products")
);
```

Criteria API giúp diễn đạt điều kiện theo property và Spring Data sẽ chuyển chúng thành query Elasticsearch. Cần nhớ AND/OR của Criteria được chuyển thành bool must/should; hãy kiểm tra semantics khi ghép nhiều subCriteria.

### 4.4. Khi nào dùng NativeQuery?

NativeQuery là lựa chọn cho truy vấn phức tạp hoặc khi cần sử dụng trực tiếp query/aggregation builders của Elasticsearch Java API Client. Ví dụ:

- bool query nhiều nhánh, nested query hoặc function score.
- terms/date histogram/metric aggregation.
- highlight, rescore, field collapse hoặc search extensions.
- search-after và Point in Time.

StringQuery nhận Query DSL dạng JSON string, hữu ích khi đã có sẵn JSON query nhưng kém an toàn kiểu hơn NativeQuery. CriteriaQuery dễ đọc cho điều kiện đơn giản. Không cần dùng NativeQuery cho mọi truy vấn.

## 5. Metadata nâng cao trên từng hit

### 5.1. Highlight fields

Highlight trả về các đoạn văn bản được Elasticsearch đánh dấu theo query. Dùng repository annotation:

```java
@Highlight(fields = {
    @HighlightField(name = "name"),
    @HighlightField(name = "description")
})
SearchHits<Product> findByNameOrDescription(String name, String description);
```

Đọc highlight:

```java
for (SearchHit<Product> hit : hits) {
    List<String> nameSnippets = hit.getHighlightField("name");
    List<String> descriptionSnippets = hit.getHighlightField("description");

    nameSnippets.forEach(System.out::println);
    descriptionSnippets.forEach(System.out::println);
}
```

Highlight là metadata hiển thị, không phải bản source đã sửa. Không ghi snippet highlight ngược lại document. Các tag đánh dấu mặc định có thể cần được cấu hình theo frontend; nếu render HTML, phải escape nội dung không tin cậy và chỉ cho phép markup được kiểm soát.

### 5.2. Inner hits và nested metadata

Khi query nested có inner_hits, SearchHit cha có thể chứa SearchHits con theo tên inner hit. Dùng getInnerHits(name) để đọc. Mỗi inner hit lại có content và metadata riêng.

Inner hits hữu ích khi một order có nhiều line items và query chỉ match một vài line item. Ứng dụng có thể hiển thị chính xác item đã match thay vì toàn bộ mảng items.

Không giả định mọi SearchHit đều có inner hits. Nếu query không khai báo inner_hits hoặc document không có nested object match, giá trị tương ứng có thể không tồn tại.

### 5.3. Explanation và matched queries

Nếu query yêu cầu explain, SearchHit có thể cung cấp Explanation. Explanation giúp debug score, nhưng tạo overhead và không nên bật cho mọi request production.

Named queries có thể được trả về trong getMatchedQueries(). Đây là cách xác định những nhánh điều kiện nào đã match, ví dụ một sản phẩm khớp nhãn “popular” hoặc “discounted”. Cần đặt tên query trong NativeQuery DSL trước khi đọc metadata này.

### 5.4. Source filtering và DTO

Source filtering giúp giảm lượng dữ liệu truyền về:

```java
import org.springframework.data.elasticsearch.annotations.SourceFilters;

@SourceFilters(includes = {"name", "price", "category"})
SearchHits<Product> findByStatus(String status);
```

Khi chỉ include một số field, các property còn lại của entity có thể null. Không chuyển entity đó sang update request vì có thể ghi đè dữ liệu bị thiếu. Với response API, nên map sang DTO chỉ chứa các field được yêu cầu thay vì coi entity source-filtered là document đầy đủ.

## 6. SearchPage và phân trang thông thường

### 6.1. PageRequest, Sort và SearchPage

SearchPage hỗ trợ cách điều hướng quen thuộc:

```java
Pageable pageable = PageRequest.of(
    0,
    20,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.asc("sku")
    )
);

SearchPage<Product> firstPage =
    productRepository.findByStatus("published", pageable);

if (firstPage.hasNext()) {
    SearchPage<Product> secondPage =
        productRepository.findByStatus(
            "published",
            firstPage.nextPageable()
        );
}
```

Sort property phải tương thích với mapping. Với text field cần sort theo keyword subfield, không sort trực tiếp theo analyzed text. Tên property trong Spring Data có thể được chuyển sang tên field theo mapping/converter; hãy xác minh field mapping khi sort không hoạt động.

### 6.2. Giới hạn from/size và deep pagination

PageRequest thường được chuyển thành from/size. Elasticsearch giới hạn tổng số hit có thể truy cập qua cơ chế này bằng index.max_result_window (mặc định thường là 10.000). Tăng giới hạn lớn làm tăng bộ nhớ và chi phí mỗi shard vì Elasticsearch phải giữ các hit ứng viên trước khi coordinating node hợp nhất.

Page/offset phù hợp cho:

- Trang kết quả đầu và các trang gần đầu.
- UI cần nhảy đến một page cụ thể.
- Tập dữ liệu vừa phải và tổng số hit có thể đếm hợp lý.

Với export hoặc duyệt hàng trăm nghìn/millions document, không nên tăng max_result_window vô hạn. Dùng search_after với PIT hoặc streaming/scroll phù hợp hơn.

### 6.3. Sort phải ổn định

Khi dùng offset pagination, document mới được index hoặc xóa trong lúc người dùng chuyển trang có thể làm một document lặp lại hoặc bị bỏ qua. Sort theo field không duy nhất cũng có thể tạo thứ tự không ổn định giữa các lần search.

Nên thêm tie-breaker duy nhất, ví dụ createdAt rồi sku hoặc ID. Với deep pagination, search_after cần thứ tự sort ổn định và cursor từ hit cuối trang trước.

## 7. Aggregation trong Spring Data Elasticsearch

### 7.1. Aggregation dùng để làm gì?

Aggregation tổng hợp các document phù hợp với query thành bucket hoặc metric. Search hit trả lời “document nào khớp?”, còn aggregation trả lời “nhóm document có phân bố ra sao?” hoặc “giá trị tổng hợp là bao nhiêu?”.

Các nhóm thường gặp:

| Nhóm | Ví dụ | Kết quả |
| --- | --- | --- |
| Bucket | terms, date_histogram, range, filters | Nhóm document theo giá trị/khoảng thời gian. |
| Metric | avg, sum, min, max, stats, cardinality | Tính toán trên một field. |
| Pipeline | derivative, moving_fn, cumulative_sum | Tính trên kết quả của aggregation khác. |

Use case phổ biến:

- Facet đếm sản phẩm theo category/brand.
- Tính average/min/max price cho tập kết quả.
- Biểu đồ số đơn hàng theo ngày hoặc tháng.
- Phân tích số lượng theo status, tenant hoặc region.

Aggregation thường được đặt cùng query trong một request. Query xác định tập document đầu vào; aggregation xử lý tập document match đó. Kích thước trang hit không giới hạn tập document dùng cho aggregation.

### 7.2. Dùng NativeQuery để tạo aggregation

CriteriaQuery phù hợp với điều kiện đơn giản. Khi cần aggregation, NativeQuery cho phép sử dụng builder của Elasticsearch Java API Client:

```java
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.SearchHits;

NativeQuery query = NativeQuery.builder()
    .withQuery(q -> q
        .bool(b -> b
            .filter(f -> f
                .term(t -> t.field("status").value("published"))
            )
            .must(m -> m
                .match(mm -> mm
                    .field("name")
                    .query("wireless")
                )
            )
        )
    )
    .withAggregation("by_category", Aggregation.of(a -> a
        .terms(t -> t
            .field("category")
            .size(10)
        )
    ))
    .withAggregation("average_price", Aggregation.of(a -> a
        .avg(avg -> avg.field("price"))
    ))
    .withPageable(PageRequest.of(0, 10))
    .build();

SearchHits<Product> result =
    operations.search(query, Product.class, IndexCoordinates.of("products"));
```

Query ở trên vừa trả tối đa 10 SearchHit<Product>, vừa trả terms buckets theo category và average price. Aggregation không bị giới hạn ở 10 hit đang hiển thị; nó được tính trên toàn bộ document match query, trừ khi aggregation có filter riêng.

### 7.3. Aggregation-only query

Nếu chỉ cần số liệu, không cần trả document:

```java
NativeQuery aggregationOnly = NativeQuery.builder()
    .withQuery(q -> q
        .term(t -> t.field("status").value("published"))
    )
    .withAggregation("by_brand", Aggregation.of(a -> a
        .terms(t -> t.field("brand").size(20))
    ))
    .withAggregation("total_price", Aggregation.of(a -> a
        .sum(sum -> sum.field("price"))
    ))
    .withMaxResults(0)
    .build();

SearchHits<Product> aggregationResult =
    operations.search(aggregationOnly, Product.class);
```

Max results bằng 0 yêu cầu không trả search hits; aggregation vẫn được trả trong SearchHits metadata. Cách này giảm dữ liệu truyền về khi màn hình chỉ hiển thị chart/facet.

### 7.4. Đọc aggregation container

SearchHits.getAggregations() trả AggregationsContainer<?> và có thể null nếu request không có aggregation. Với client implementation hiện hành, container cụ thể là ElasticsearchAggregations:

```java
import org.springframework.data.elasticsearch.core.AggregationsContainer;
import org.springframework.data.elasticsearch.client.elc.ElasticsearchAggregations;
import org.springframework.data.elasticsearch.client.elc.ElasticsearchAggregation;

AggregationsContainer<?> container = result.getAggregations();

if (container instanceof ElasticsearchAggregations aggregations) {
    ElasticsearchAggregation categoryAggregation =
        aggregations.get("by_category");

    if (categoryAggregation != null) {
        // Đọc typed Aggregate bên dưới.
    }
}
```

Không cast container nếu chưa xác định client implementation. AggregationsContainer là abstraction của Spring Data; các client implementation khác có thể cung cấp kiểu concrete khác.

### 7.5. Đọc terms aggregation theo kiểu dữ liệu

ElasticsearchAggregation giữ một Spring Data Aggregation wrapper; gọi getAggregate() để lấy Aggregate từ Elasticsearch Java API Client. Sau đó kiểm tra variant trước khi đọc:

```java
import co.elastic.clients.elasticsearch._types.aggregations.Aggregate;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;

if (container instanceof ElasticsearchAggregations aggregations) {
    ElasticsearchAggregation categoryAggregation =
        aggregations.get("by_category");

    if (categoryAggregation != null) {
        Aggregate aggregate =
            categoryAggregation.aggregation().getAggregate();

        if (aggregate.isSterms()) {
            for (StringTermsBucket bucket :
                    aggregate.sterms().buckets().array()) {
                String category = bucket.key().stringValue();
                long documentCount = bucket.docCount();

                System.out.printf(
                    "category=%s count=%d%n",
                    category,
                    documentCount
                );
            }
        }
    }
}
```

Aggregate là tagged union: terms string trả variant sterms, terms numeric có variant tương ứng khác. Luôn kiểm tra isSterms()/isLterms()/isDterms() trước khi gọi accessor. Gọi sai accessor sẽ gây IllegalStateException.

Buckets có thể được biểu diễn dưới dạng array hoặc keyed map tùy loại aggregation/cấu hình. Ví dụ terms aggregation thông thường dùng array. Với aggregation có keyed buckets, cần kiểm tra variant của Buckets trước khi gọi array() hoặc keyed().

### 7.6. Đọc metric aggregation

Metric aggregation trả một giá trị hoặc một nhóm thống kê, không phải danh sách bucket. Ví dụ đọc average price:

```java
if (container instanceof ElasticsearchAggregations aggregations) {
    ElasticsearchAggregation averageAggregation =
        aggregations.get("average_price");

    if (averageAggregation != null) {
        Aggregate aggregate =
            averageAggregation.aggregation().getAggregate();

        if (aggregate.isAvg()) {
            Double averagePrice = aggregate.avg().value();
            if (averagePrice != null) {
                System.out.println("average price = " + averagePrice);
            }
        }
    }
}
```

Với sum, dùng isSum()/sum().value(); với min/max dùng variant tương ứng. Giá trị metric có thể null khi không có document/value phù hợp; kiểm tra kết quả trước khi dùng như một số hợp lệ.

### 7.7. Date histogram aggregation

Date histogram nhóm document theo interval thời gian. Ví dụ số sản phẩm được tạo theo tháng:

```java
import co.elastic.clients.elasticsearch._types.aggregations.Aggregation;
import co.elastic.clients.elasticsearch._types.aggregations.CalendarInterval;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.core.SearchHits;

NativeQuery monthlyQuery = NativeQuery.builder()
    .withAggregation("products_per_month", Aggregation.of(a -> a
        .dateHistogram(h -> h
            .field("created_at")
            .calendarInterval(CalendarInterval.Month)
            .timeZone("Asia/Ho_Chi_Minh")
        )
    ))
    .withMaxResults(0)
    .build();

SearchHits<Product> monthlyResult =
    operations.search(monthlyQuery, Product.class);
```

Date histogram có thể dùng calendar interval (ngày/tháng/năm theo lịch) hoặc fixed interval (khoảng thời gian cố định). Chọn theo ý nghĩa nghiệp vụ; tháng lịch không có số milliseconds cố định. Time zone ảnh hưởng ranh giới bucket, đặc biệt khi báo cáo theo ngày làm việc tại một khu vực.

### 7.8. Nested aggregations và filter scope

Aggregation lồng nhau cho phép phân tích theo nhiều cấp, ví dụ category rồi brand. Mỗi bucket con chỉ tổng hợp document nằm trong bucket cha. Filter aggregation có thể tạo các tập con khác nhau trong cùng một request.

Khi đọc nested aggregation, cần đi theo đúng cây kết quả: aggregation cha → bucket → aggregation con. Không giả định mọi bucket có cùng loại aggregation con hoặc có dữ liệu.

## 8. Metadata và độ chính xác của aggregation

### 8.1. Terms aggregation không phải lúc nào cũng có count chính xác tuyệt đối

Terms aggregation được phân tán theo shard. Mỗi shard gửi candidate buckets về coordinating node để reduce. Với cardinality cao và size nhỏ, một số term có thể không nằm trong candidate list của shard, làm count bucket toàn cục có sai số.

Các trường cần quan sát:

- doc_count: số document được ghi nhận trong bucket.
- doc_count_error_upper_bound: cận trên của sai số count khi được tính/trả về.
- sum_other_doc_count: tổng document count của các bucket không được trả trong danh sách top buckets.
- size: số bucket tối đa trả về.
- shard_size: số candidate bucket lấy từ mỗi shard; tăng có thể cải thiện độ chính xác nhưng tăng memory/network.

Không dùng terms aggregation size nhỏ để suy ra danh sách đầy đủ mọi giá trị có cardinality lớn. Nếu cần duyệt toàn bộ bucket, xem composite aggregation và pagination.

### 8.2. Cardinality là ước lượng

Cardinality aggregation dùng thuật toán ước lượng để đếm số giá trị duy nhất. Precision threshold có thể điều chỉnh trade-off giữa độ chính xác và memory, nhưng không biến cardinality thành phép đếm chính xác tuyệt đối trong mọi trường hợp.

Nếu nghiệp vụ yêu cầu đối soát chính xác, cân nhắc dữ liệu đã chuẩn hóa, composite aggregation hoặc nguồn dữ liệu transactional phù hợp thay vì chỉ dựa vào cardinality.

### 8.3. Query, hit count và aggregation scope

Một query có thể đồng thời trả:

- Search hits: chịu ảnh hưởng bởi from/size/pageable.
- Total hits: chịu ảnh hưởng bởi track_total_hits.
- Aggregations: thường tính trên toàn bộ document match query, không chỉ trang hit đang trả.

Nếu cần aggregation chỉ trên một subset khác với query chính, dùng filter aggregation hoặc cấu trúc query/aggregation phù hợp. Không lấy số hit của trang hiện tại rồi coi đó là denominator của aggregation toàn cục.

## 9. Deep pagination bằng search_after và PIT

### 9.1. Vì sao không dùng page offset cho dữ liệu lớn?

PageRequest dựa trên from/size. Khi from tăng cao, mỗi shard phải giữ và xử lý nhiều hit trước khi coordinator có thể lấy đúng đoạn trang cần trả. Điều này làm tăng memory, CPU và network.

Với tập dữ liệu lớn, search_after dùng sort values của hit cuối trang trước làm cursor. Request tiếp theo tiếp tục sau cursor đó, không phải bỏ qua một offset lớn.

### 9.2. Search_after cần sort ổn định

Query phải có sort rõ ràng. Nếu sort field không duy nhất, thêm tie-breaker duy nhất để không có hai document cùng vị trí sort:

```java
import co.elastic.clients.elasticsearch._types.SortOrder;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.client.elc.NativeQueryBuilder;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;

NativeQuery firstQuery = NativeQuery.builder()
    .withQuery(q -> q
        .term(t -> t.field("status").value("published"))
    )
    .withSort(s -> s.field(f -> f
        .field("created_at")
        .order(SortOrder.Desc)
    ))
    .withSort(s -> s.field(f -> f
        .field("sku")
        .order(SortOrder.Asc)
    ))
    .withMaxResults(100)
    .build();

SearchHits<Product> firstPage =
    operations.search(firstQuery, Product.class, IndexCoordinates.of("products"));

if (firstPage.hasSearchHits()) {
    SearchHit<Product> lastHit =
        firstPage.getSearchHit(firstPage.getSearchHits().size() - 1);

    List<Object> cursor = lastHit.getSortValues();
    // Truyền cursor này vào withSearchAfter(...) của query kế tiếp.
}
```

Sort values phải được lấy từ SearchHit cuối trang, giữ nguyên thứ tự và kiểu dữ liệu mà Elasticsearch trả về. Không tự tạo cursor từ field trong entity vì nó có thể khác định dạng sort value của server.

### 9.3. PIT giữ snapshot ổn định

Nếu index vẫn nhận ghi/xóa trong lúc duyệt, các trang search_after không có snapshot có thể nhìn thấy dữ liệu thay đổi giữa các request. Point in Time tạo một view nhất quán trong một khoảng keep-alive.

Quy trình:

1. Mở PIT cho index/alias cần duyệt.
2. Gửi search đầu tiên với PIT và sort ổn định.
3. Lấy sort values của hit cuối trang.
4. Gửi request tiếp theo với search_after và PIT ID mới nhất được response trả về.
5. Gia hạn keep-alive cho các request tiếp theo.
6. Đóng PIT trong finally khi hoàn tất hoặc hủy công việc.

Ví dụ khung triển khai:

```java
import java.time.Duration;
import java.util.List;
import co.elastic.clients.elasticsearch._types.SortOrder;
import org.springframework.data.elasticsearch.client.elc.NativeQuery;
import org.springframework.data.elasticsearch.client.elc.NativeQueryBuilder;
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHits;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.query.Query;

Duration keepAlive = Duration.ofMinutes(1);
String pitId = operations.openPointInTime(
    IndexCoordinates.of("products"),
    keepAlive
);

try {
    List<Object> searchAfter = null;
    boolean hasMore = true;

    while (hasMore) {
        NativeQueryBuilder queryBuilder = NativeQuery.builder()
            .withQuery(q -> q
                .term(t -> t.field("status").value("published"))
            )
            .withSort(s -> s.field(f -> f
                .field("created_at")
                .order(SortOrder.Desc)
            ))
            .withSort(s -> s.field(f -> f
                .field("sku")
                .order(SortOrder.Asc)
            ))
            .withPointInTime(new Query.PointInTime(pitId, keepAlive))
            .withMaxResults(100);

        if (searchAfter != null) {
            queryBuilder.withSearchAfter(searchAfter);
        }

        SearchHits<Product> page = operations.search(
            queryBuilder.build(),
            Product.class
        );

        List<SearchHit<Product>> pageHits = page.getSearchHits();
        for (SearchHit<Product> hit : pageHits) {
            process(hit.getContent());
        }

        if (page.getPointInTimeId() != null) {
            pitId = page.getPointInTimeId();
        }

        if (pageHits.isEmpty()) {
            hasMore = false;
        } else {
            searchAfter = pageHits.get(pageHits.size() - 1).getSortValues();
        }
    }
} finally {
    operations.closePointInTime(pitId);
}
```

Đây là khung minh họa cho batch reader; cần bổ sung cancellation, giới hạn thời gian và xử lý lỗi theo yêu cầu ứng dụng. Nếu response trả PIT ID mới, dùng ID mới cho request tiếp theo và đóng ID mới nhất ở cuối.

PIT giữ tài nguyên và có thời hạn. Không mở PIT rồi để người dùng giữ cursor vô thời hạn. Đặt keep-alive vừa đủ, luôn đóng PIT và giám sát các job bị dừng bất thường.

### 9.4. Scroll và SearchHitsIterator

SearchOperations.searchForStream trả SearchHitsIterator<T>. Iterator này dựa trên scroll context và phải được đóng:

```java
import org.springframework.data.elasticsearch.core.SearchHit;
import org.springframework.data.elasticsearch.core.SearchHitsIterator;
import org.springframework.data.elasticsearch.core.mapping.IndexCoordinates;
import org.springframework.data.elasticsearch.core.query.Query;

Query exportQuery = Query.findAll();

try (SearchHitsIterator<Product> iterator =
        operations.searchForStream(
            exportQuery,
            Product.class,
            IndexCoordinates.of("products")
        )) {

    while (iterator.hasNext()) {
        SearchHit<Product> hit = iterator.next();
        export(hit.getId(), hit.getContent());
    }
}
```

Scroll phù hợp cho batch export/reindex kiểu đọc tuần tự, không phải lựa chọn mặc định cho trang search tương tác. Luôn đóng iterator để giải phóng scroll context. Với phân trang deep có yêu cầu snapshot và cursor rõ ràng, ưu tiên PIT + search_after.

### 9.5. So sánh cách phân trang

| Cách | Điểm mạnh | Giới hạn/use case |
| --- | --- | --- |
| PageRequest (from/size) | Dễ tích hợp Page/SearchPage, nhảy đến page cụ thể | Không phù hợp offset rất sâu; chịu max_result_window. |
| search_after | Hiệu quả cho duyệt tuần tự, không phải bỏ qua offset lớn | Cần sort ổn định và giữ cursor. |
| PIT + search_after | Cursor ổn định khi index có ghi mới trong lúc duyệt | Phải quản lý PIT lifecycle và keep-alive. |
| Scroll/SearchHitsIterator | Duyệt batch lớn tuần tự, có iterator | Giữ scroll context; phải đóng; không dành cho UI pagination thông thường. |

## 10. Troubleshooting

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không đọc được score | Query dùng filter hoặc sort theo field | Chỉ dùng score khi request thực sự có relevance scoring; không diễn giải NaN/0 như ranking. |
| Highlight rỗng | Query chưa bật highlight, field không match hoặc field không hỗ trợ highlight | Kiểm tra annotation/query highlight và mapping field. |
| Sort theo text lỗi | Field text không có doc values/fielddata phù hợp | Dùng keyword multi-field. |
| SearchPage không có content | Query không match hoặc page offset vượt số kết quả | Kiểm tra total hits, page number, query và time filter. |
| Total hits hiển thị sai | Relation là GREATER_THAN_OR_EQUAL_TO do giới hạn tracking | Đọc getTotalHitsRelation và hiển thị cận dưới; bật exact tracking khi cần. |
| Aggregation không xuất hiện | Query không yêu cầu aggregation hoặc đọc sai container | Kiểm tra hasAggregations và kiểu client container. |
| Class cast khi đọc aggregation | Đang cast container sang kiểu implementation khác | Kiểm tra instanceof ElasticsearchAggregations và import đúng package. |
| IllegalStateException khi đọc bucket | Gọi sai Aggregate variant hoặc Buckets variant | Kiểm tra isSterms/isLterms/isAvg và isArray/isKeyed trước accessor. |
| Terms aggregation thiếu bucket | Size/shard_size nhỏ hoặc field cardinality cao | Tăng candidate size có kiểm soát hoặc dùng composite aggregation. |
| Count của terms bucket lệch | Distributed terms aggregation có count error | Đọc doc_count_error_upper_bound và sum_other_doc_count. |
| Average/sum là null hoặc không có giá trị | Không có document/value hợp lệ trong bucket | Kiểm tra query scope, field mapping và missing values. |
| search_after lặp hoặc bỏ document | Sort không duy nhất hoặc cursor bị tự tạo sai | Thêm tie-breaker duy nhất; dùng nguyên sortValues từ hit cuối trang. |
| PIT search lỗi sau một thời gian | PIT hết keep-alive hoặc dùng ID cũ | Gia hạn keep-alive, cập nhật PIT ID từ response và đóng đúng ID cuối. |
| Scroll context bị giữ lâu | Iterator không được close hoặc job bị dừng | Dùng try-with-resources và theo dõi thời gian job. |
| Aggregation chậm | Cardinality cao, nhiều buckets hoặc sub-aggregations lớn | Giảm bucket size, lọc dữ liệu, dùng composite hoặc tách báo cáo. |

## 11. Lab: tìm kiếm sản phẩm, phân trang và facet

Lab dùng index riêng products-spring-search-lab. Thực hiện trong cluster thử nghiệm.

### Bước 1 — Tạo index và dữ liệu

```http
PUT /products-spring-search-lab
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text",
        "fields": {
          "keyword": {
            "type": "keyword"
          }
        }
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "brand": {
        "type": "keyword"
      },
      "price": {
        "type": "double"
      },
      "status": {
        "type": "keyword"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}

POST /products-spring-search-lab/_bulk?refresh=true
{"index":{"_id":"p-001"}}
{"sku":"P-001","name":"Wireless Keyboard","description":"Compact wireless keyboard","category":"accessories","brand":"Acme","price":49.9,"status":"published","created_at":"2026-11-01T10:00:00Z"}
{"index":{"_id":"p-002"}}
{"sku":"P-002","name":"Mechanical Keyboard","description":"Mechanical keyboard with tactile switches","category":"accessories","brand":"Northwind","price":89.0,"status":"published","created_at":"2026-11-02T10:00:00Z"}
{"index":{"_id":"p-003"}}
{"sku":"P-003","name":"USB-C Hub","description":"Multiport laptop adapter","category":"adapters","brand":"Acme","price":39.5,"status":"published","created_at":"2026-11-03T10:00:00Z"}
{"index":{"_id":"p-004"}}
{"sku":"P-004","name":"Desk Lamp","description":"LED lamp with adjustable arm","category":"home","brand":"Lumen","price":35.0,"status":"draft","created_at":"2026-11-04T10:00:00Z"}
{"index":{"_id":"p-005"}}
{"sku":"P-005","name":"Wireless Mouse","description":"Ergonomic wireless mouse","category":"accessories","brand":"Acme","price":25.0,"status":"published","created_at":"2026-11-05T10:00:00Z"}
```

### Bước 2 — Tạo repository

```java
public interface ProductRepository
        extends ElasticsearchRepository<Product, String> {

    SearchPage<Product> findByStatus(String status, Pageable pageable);
}
```

### Bước 3 — Đọc SearchHit metadata

Gọi repository với page size 2, in ID, score, index, sort values và content. Kiểm tra SearchPage.getSearchHits() để đọc total hits relation và execution duration.

### Bước 4 — Tạo facet aggregation

```java
NativeQuery facetQuery = NativeQuery.builder()
    .withQuery(q -> q
        .term(t -> t.field("status").value("published"))
    )
    .withAggregation("categories", Aggregation.of(a -> a
        .terms(t -> t.field("category").size(10))
    ))
    .withAggregation("average_price", Aggregation.of(a -> a
        .avg(avg -> avg.field("price"))
    ))
    .withMaxResults(0)
    .build();

SearchHits<Product> facetHits = operations.search(
    facetQuery,
    Product.class,
    IndexCoordinates.of("products-spring-search-lab")
);
```

Đọc categories bằng ElasticsearchAggregations, sau đó kiểm tra Aggregate variant là string terms trước khi duyệt buckets. Đọc average_price bằng variant avg. Kết quả mong đợi có các category accessories và adapters; category home không xuất hiện vì document đó có status draft.

### Bước 5 — Tạo highlight

Thêm highlight cho description và gọi repository/search query tương ứng. In getHighlightField("description") và so sánh với content gốc.

### Bước 6 — Phân trang và search_after

Đọc trang đầu với hai hit, lấy sort values của hit cuối. Gửi request kế tiếp với cùng query/sort và search_after cursor. Thêm PIT nếu lab được chạy đồng thời với ingestion; đóng PIT khi kết thúc.

### Bước 7 — Tiêu chí pass

- Phân biệt được entity content với SearchHit metadata.
- Đọc được ID, index, score, sort values và highlight.
- Đọc được total hits relation và execution duration.
- Tạo SearchPage và điều hướng trang.
- Tạo terms aggregation và metric aggregation bằng NativeQuery.
- Đọc đúng ElasticsearchAggregations và kiểm tra Aggregate variant.
- Giải thích vì sao facet chỉ đếm document match query.
- Dùng sort values cho search_after và đóng PIT/iterator sau khi dùng.

## 12. Checklist trước khi đưa search API vào production

### Result metadata

1. API có thực sự cần SearchHit metadata hay chỉ cần entity content?
2. Response có phân biệt total hits chính xác và cận dưới không?
3. Score có ý nghĩa với query/sort hiện tại không?
4. Highlight đã được escape trước khi render chưa?
5. Explanation có chỉ bật cho debug hoặc use case được kiểm soát không?
6. Source filtering có làm entity thiếu field và vô tình được dùng để update không?

### Pagination

1. Page size có giới hạn hợp lý không?
2. Sort có dùng field phù hợp mapping và có tie-breaker ổn định không?
3. Có tránh offset pagination quá sâu không?
4. Search-after có dùng sort values nguyên bản từ hit cuối không?
5. PIT có keep-alive vừa đủ và luôn được đóng không?
6. SearchHitsIterator/scroll có luôn được close không?

### Aggregations

1. Field aggregation có mapping keyword/numeric/date đúng không?
2. Terms size/shard_size có phù hợp cardinality và memory không?
3. Có kiểm tra doc_count_error_upper_bound và sum_other_doc_count khi cần không?
4. Có hiểu cardinality là ước lượng không?
5. Aggregation có được giới hạn bằng query/filter đúng nghiệp vụ không?
6. Response có kiểm tra container/variant trước khi cast và gọi accessor không?

## 13. Bài tập củng cố

1. Viết repository method trả SearchHits và SearchPage; so sánh dữ liệu metadata có thể đọc từ từng kiểu.
2. Tạo highlight cho name và description; map snippets vào SearchResultDto.
3. Bật explain cho một query và đọc Explanation của từng hit.
4. Tạo named queries và đọc matchedQueries.
5. Tạo nested query với inner_hits; hiển thị các nested item đã match.
6. Tạo terms aggregation theo brand và category; đọc từng bucket.
7. Kết hợp terms aggregation với avg/sum/min/max trên price.
8. Tạo date histogram theo ngày và theo tháng, so sánh calendar interval với fixed interval.
9. Tạo aggregation-only query và kiểm tra không trả search hits.
10. Quan sát totalHitsRelation khi giới hạn track total hits.
11. Duyệt 100.000 document bằng PIT + search_after và đóng PIT đúng cách.
12. So sánh scroll iterator với search_after cho một batch export.
13. Viết DTO API giữ totalHitsRelation, page metadata, hit ID, score và highlight.
14. Phân tích sai số terms aggregation và chọn size/shard_size phù hợp.

**Tiêu chí hoàn thành:** người học đọc và chuyển đổi đúng SearchHit/SearchHits/SearchPage metadata, tạo và đọc aggregation typed, hiểu total hits relation và giới hạn của terms/cardinality, đồng thời chọn được cách phân trang phù hợp giữa Page, search_after/PIT và scroll.

## 14. Tài liệu tham khảo chính thức

- [Spring Data Elasticsearch — Elasticsearch Operations](https://docs.spring.io/spring-data/elasticsearch/reference/elasticsearch/template.html)
- [Spring Data Elasticsearch — SearchHits API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchHits.html)
- [Spring Data Elasticsearch — SearchHit API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchHit.html)
- [Spring Data Elasticsearch — SearchPage API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchPage.html)
- [Spring Data Elasticsearch — TotalHitsRelation API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/TotalHitsRelation.html)
- [Spring Data Elasticsearch — SearchOperations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchOperations.html)
- [Spring Data Elasticsearch — SearchHitsIterator API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/core/SearchHitsIterator.html)
- [Spring Data Elasticsearch — NativeQueryBuilder API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/NativeQueryBuilder.html)
- [Spring Data Elasticsearch — ElasticsearchAggregations API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/ElasticsearchAggregations.html)
- [Spring Data Elasticsearch — ElasticsearchAggregation API](https://docs.spring.io/spring-data/elasticsearch/reference/api/java/org/springframework/data/elasticsearch/client/elc/ElasticsearchAggregation.html)
- [Spring Data Elasticsearch — Query methods and return types](https://docs.spring.io/spring-data/elasticsearch/reference/6.2/elasticsearch/repositories/elasticsearch-repository-queries.html)
- [Spring Data Elasticsearch — Point in Time support](https://docs.spring.io/spring-data/elasticsearch/reference/6.2/elasticsearch/misc.html)
- [Elasticsearch Java API Client — StringTermsAggregate](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/_types/aggregations/StringTermsAggregate.html)
- [Elasticsearch Java API Client — Buckets](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/_types/aggregations/Buckets.html)

Các API và response shape phụ thuộc Spring Data Elasticsearch/client version. Hãy dùng Javadoc cùng version với dependency thực tế, kiểm tra mapping và integration test trên đúng cluster version trước khi release. Nội dung này tập trung vào cách đọc và sử dụng kết quả; không thay thế việc tối ưu query/aggregation theo cardinality và workload thực tế.
