# Đọc hits, aggregation, highlight và kết quả phân trang

Elasticsearch Java API Client trả kết quả tìm kiếm qua `SearchResponse<TDocument>`. Từ response này, ứng dụng có thể đọc danh sách document trong `hits`, tổng số kết quả, điểm relevance, aggregation, highlight fragment và thông tin phân trang. Cách đọc đúng các phần này giúp API backend trả dữ liệu phù hợp cho giao diện mà không tải quá nhiều document hoặc hiểu sai số lượng kết quả.

Một request search có thể vừa lấy document vừa tính aggregation. Tuy nhiên, khi chỉ cần số liệu tổng hợp, nên đặt `size(0)` để không tải danh sách hits không cần thiết. Với phân trang, `from/size` phù hợp cho các trang đầu; khi cần duyệt sâu hoặc dữ liệu thay đổi liên tục, nên dùng `search_after` cùng Point in Time (PIT).

## 1. Cấu trúc SearchResponse

Với Java API Client, một request search thường có dạng:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .query(q -> q.match(m -> m
            .field("name")
            .query("wireless keyboard")
        )),
    Product.class
);
```

`Product` là POJO hoặc record do ứng dụng định nghĩa để ánh xạ `_source`. Response chứa nhiều nhóm thông tin:

| Thành phần | Ý nghĩa |
|---|---|
| `response.hits()` | Danh sách hit và thông tin tổng số kết quả |
| `response.hits().hits()` | Các document thực tế được trả về trong trang hiện tại |
| `response.hits().total()` | Tổng số document khớp, nếu request yêu cầu Elasticsearch tính total |
| `response.aggregations()` | Kết quả aggregation được đặt tên trong request |
| `response.timedOut()` | Cho biết search có hết thời gian chờ hay không |
| `response.shards()` | Thống kê shard thành công/thất bại |
| `response.took()` | Thời gian Elasticsearch xử lý request, tính bằng millisecond |

Đọc `hits` không đồng nghĩa với việc mọi document khớp đều đã được trả về. Response chỉ chứa số hit theo `size`; phần còn lại cần được lấy bằng pagination. Total hits và aggregation cũng có thể được tính theo các giới hạn khác nhau.

## 2. Đọc danh sách hits và `_source`

Mỗi `Hit<TDocument>` cung cấp metadata và document đã deserialize:

```java
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;

SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(20)
        .query(q -> q.match(m -> m
            .field("name")
            .query("wireless keyboard")
        )),
    Product.class
);

for (Hit<Product> hit : response.hits().hits()) {
    System.out.println("id=" + hit.id());
    System.out.println("score=" + hit.score());
    System.out.println("source=" + hit.source());
}
```

Các thuộc tính thường dùng:

| Thuộc tính | Ý nghĩa |
|---|---|
| `hit.id()` | Document ID (`_id`) |
| `hit.index()` | Index chứa document |
| `hit.score()` | Điểm relevance `_score`, có thể không có giá trị hữu ích với truy vấn không tính score |
| `hit.source()` | Document `_source` được deserialize thành `Product` |
| `hit.sort()` | Các giá trị sort của hit, cần cho `search_after` |
| `hit.highlight()` | Map field sang danh sách highlight fragment |
| `hit.fields()` | Các giá trị trả về qua `fields` hoặc doc values khi request yêu cầu |

`_source` có thể bị tắt ở mapping hoặc bị giới hạn bởi request, do đó không nên giả định `hit.source()` luôn khác `null`. Khi ứng dụng chỉ cần một số field, có thể dùng source filtering để giảm payload:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(20)
        .source(src -> src
            .filter(f -> f
                .includes("name", "price", "category")
                .excludes("internal_notes")
            )
        )
        .query(q -> q.matchAll(m -> m)),
    Product.class
);
```

Source filtering giảm lượng `_source` truyền về client, nhưng không biến `_source` thành cơ chế thay thế cho mapping hoặc field-level security. Nếu ứng dụng cần field nhạy cảm, phải kiểm soát quyền truy cập và thiết kế dữ liệu ngay từ Elasticsearch.

## 3. Đọc total hits và quan hệ chính xác

`response.hits().total()` cung cấp số document khớp. Ví dụ:

```java
var totalHits = response.hits().total();

if (totalHits != null) {
    System.out.println("Total: " + totalHits.value());
    System.out.println("Relation: " + totalHits.relation());
}
```

Trường `relation` cho biết total là chính xác hay chỉ là cận dưới:

- `eq`: số lượng là chính xác.
- `gte`: số lượng ít nhất bằng giá trị trả về; Elasticsearch có thể dừng đếm chính xác sau ngưỡng cấu hình.

Mặc định, Elasticsearch giới hạn công việc đếm total hits để giảm chi phí. Nếu giao diện cần số lượng chính xác, có thể yêu cầu `track_total_hits`:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .trackTotalHits(t -> t.enabled(true))
        .query(q -> q.matchAll(m -> m)),
    Product.class
);
```

Đếm chính xác trên tập dữ liệu lớn có thể tốn tài nguyên hơn. Chỉ bật khi nghiệp vụ thực sự cần con số chính xác; với giao diện phân trang thông thường, total dạng lower bound có thể đã đủ.

Nếu request tắt total hit tracking, `total()` có thể không được trả về. Ứng dụng nên xử lý trường hợp `null` thay vì gọi trực tiếp `.value()` mà không kiểm tra.

## 4. Đọc relevance score và thứ tự kết quả

Với query có scoring như `match`, Elasticsearch tính `_score` để xếp hạng hit. Java client đọc score bằng `hit.score()`:

```java
for (Hit<Product> hit : response.hits().hits()) {
    Double score = hit.score();
    if (score != null) {
        System.out.printf("%s -> %.3f%n", hit.id(), score);
    }
}
```

Không nên diễn giải `_score` như xác suất hoặc phần trăm phù hợp. Score có ý nghĩa tương đối trong ngữ cảnh query, analyzer, dữ liệu và các shard tham gia. Hai query khác nhau có thể tạo thang điểm khác nhau.

Với query chỉ dùng filter hoặc truy vấn không cần relevance, score có thể bằng `null`, bằng 0 hoặc không mang ý nghĩa xếp hạng. Nếu nghiệp vụ cần thứ tự ổn định theo thời gian, giá hoặc mã sản phẩm, hãy khai báo `sort` thay vì dựa vào `_score`.

## 5. Aggregation: tính toán trên tập kết quả

Aggregation giúp nhóm và tính toán dữ liệu mà không cần tải toàn bộ document về Java. Một request có thể chứa nhiều aggregation được đặt tên; response trả về `Map<String, Aggregate>`.

Ví dụ đếm số sản phẩm theo category và tính giá trung bình:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(0)
        .aggregations("by_category", a -> a
            .terms(t -> t
                .field("category.keyword")
                .size(10)
            )
        )
        .aggregations("average_price", a -> a
            .avg(v -> v.field("price"))
        ),
    Product.class
);
```

`size(0)` yêu cầu không trả hits, vì ví dụ chỉ cần kết quả aggregation. Đọc kết quả:

```java
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsAggregate;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;

StringTermsAggregate categories = response.aggregations()
    .get("by_category")
    .sterms();

for (StringTermsBucket bucket : categories.buckets().array()) {
    String category = bucket.key().stringValue();
    long count = bucket.docCount();
    System.out.printf("%s: %d%n", category, count);
}

double averagePrice = response.aggregations()
    .get("average_price")
    .avg()
    .value();
```

Trong ví dụ, `sterms()` đọc kết quả terms aggregation trên field dạng keyword; `avg()` đọc metric aggregation. Kiểu aggregate cần đọc phải tương ứng với loại aggregation đã khai báo. Nếu tên aggregation sai hoặc kiểu không khớp, việc truy cập có thể lỗi.

### Terms aggregation và giới hạn bucket

Terms aggregation trả về các bucket có giá trị phổ biến theo field. Tham số `size(10)` chỉ yêu cầu tối đa 10 bucket hàng đầu; nó không có nghĩa toàn bộ giá trị category đều được trả về.

```java
.aggregations("by_status", a -> a
    .terms(t -> t.field("status.keyword").size(20))
)
```

Các bucket được chọn theo thứ tự mặc định dựa trên document count. Với terms aggregation phân tán qua nhiều shard, kết quả top bucket có thể chịu ảnh hưởng của `shard_size` và sai số phân phối. Nếu cần kết quả chính xác cho mọi giá trị có cardinality cao, hãy cân nhắc composite aggregation và duyệt theo `after_key` thay vì tăng `size` quá lớn.

### Kết hợp filter và aggregation

Aggregation mặc định tính trên tập document sau khi query/filter của search đã được áp dụng. Ví dụ chỉ thống kê sản phẩm đang bán:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(0)
        .query(q -> q.term(t -> t
            .field("status")
            .value("ACTIVE")
        ))
        .aggregations("by_category", a -> a
            .terms(t -> t.field("category.keyword").size(10))
        ),
    Product.class
);
```

Nếu cần nhiều nhóm thống kê trên các tập con khác nhau trong cùng một query, có thể dùng filter aggregation hoặc named filters. Cần phân biệt query-level filter (lọc cả hits và aggregation) với aggregation-level filter (chỉ lọc một aggregation cụ thể).

## 6. Highlight: đọc các đoạn văn bản khớp

Highlight trả về các fragment của field văn bản có chứa phần khớp với query. Nó hữu ích cho trang kết quả tìm kiếm để làm nổi bật cụm từ người dùng nhập.

Ví dụ yêu cầu highlight field `description`:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .size(10)
        .query(q -> q.match(m -> m
            .field("description")
            .query("wireless keyboard")
        ))
        .highlight(h -> h
            .preTags("<mark>")
            .postTags("</mark>")
            .fields("description", f -> f
                .numberOfFragments(3)
                .fragmentSize(120)
            )
        ),
    Product.class
);
```

Đọc fragment từ từng hit:

```java
for (Hit<Product> hit : response.hits().hits()) {
    Map<String, List<String>> highlight = hit.highlight();
    List<String> fragments = highlight == null
        ? List.of()
        : highlight.getOrDefault("description", List.of());

    for (String fragment : fragments) {
        System.out.println(fragment);
    }
}
```

Highlight là metadata riêng của hit, không thay đổi `_source` hoặc nội dung đã lưu. Một field không có fragment khi không có phần khớp, field không được yêu cầu highlight hoặc highlighter không thể tạo fragment theo cấu hình.

### Các tùy chọn highlight thường dùng

| Tùy chọn | Ý nghĩa |
|---|---|
| `preTags` | Chuỗi chèn trước phần khớp |
| `postTags` | Chuỗi chèn sau phần khớp |
| `numberOfFragments` | Số fragment tối đa cho field |
| `fragmentSize` | Độ dài fragment mục tiêu |
| `fields` | Các field cần highlight |

Highlighter thường được dùng trên field `text`. Nếu dữ liệu nằm trong multi-field, hãy chọn đúng subfield có nội dung văn bản. Highlight có thể tốn CPU và bộ nhớ, đặc biệt khi request trên nhiều field hoặc document dài; chỉ bật cho các field cần hiển thị.

**Lưu ý bảo mật giao diện:** fragment có thể chứa nội dung do người dùng nhập. Nếu render HTML, cần escape nội dung không tin cậy và chỉ cho phép markup highlight đã kiểm soát. Không mặc định rằng chuỗi fragment là HTML an toàn.

## 7. Phân trang cơ bản bằng `from` và `size`

Với các trang đầu, `from` và `size` là cách phân trang dễ hiểu:

```java
int page = 2;
int pageSize = 20;
int from = page * pageSize;

SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .from(from)
        .size(pageSize)
        .sort(sort -> sort.field(f -> f
            .field("created_at")
            .order(SortOrder.Desc)
        ))
        .sort(sort -> sort.field(f -> f
            .field("product_id")
            .order(SortOrder.Asc)
        )),
    Product.class
);
```

Trong ví dụ, `page` được đánh số từ 0. Field `created_at` quyết định thứ tự chính; `product_id` là khóa phụ duy nhất giúp thứ tự ổn định khi nhiều document có cùng timestamp.

`from/size` phù hợp cho phân trang nông, ví dụ trang 1 đến một vài trang tiếp theo. Elasticsearch mặc định giới hạn `index.max_result_window` (thường là 10.000) cho tổng `from + size`. Tăng giới hạn này quá cao có thể làm mỗi shard phải giữ và xử lý nhiều kết quả trung gian, tiêu thụ heap và CPU.

Không tăng `max_result_window` chỉ để hỗ trợ nút “trang cuối” trên hàng triệu document. Với phân trang sâu, dùng `search_after` và PIT.

## 8. Phân trang sâu bằng `search_after`

`search_after` dùng giá trị sort của hit cuối cùng ở trang trước làm điểm bắt đầu cho trang tiếp theo. Request tiếp theo phải giữ nguyên query và sort để tiếp tục cùng thứ tự.

Ví dụ trang đầu:

```java
SearchResponse<Product> firstPage = client.search(s -> s
        .index("products")
        .size(100)
        .query(q -> q.matchAll(m -> m))
        .sort(sort -> sort.field(f -> f
            .field("created_at")
            .order(SortOrder.Asc)
        ))
        .sort(sort -> sort.field(f -> f
            .field("product_id")
            .order(SortOrder.Asc)
        )),
    Product.class
);

List<Hit<Product>> hits = firstPage.hits().hits();
if (!hits.isEmpty()) {
    List<FieldValue> searchAfter = hits.get(hits.size() - 1).sort();
    // Truyền searchAfter vào request kế tiếp.
}
```

Request kế tiếp:

```java
SearchResponse<Product> nextPage = client.search(s -> s
        .index("products")
        .size(100)
        .query(q -> q.matchAll(m -> m))
        .sort(sort -> sort.field(f -> f
            .field("created_at")
            .order(SortOrder.Asc)
        ))
        .sort(sort -> sort.field(f -> f
            .field("product_id")
            .order(SortOrder.Asc)
        ))
        .searchAfter(searchAfter),
    Product.class
);
```

`searchAfter` phải lấy từ `hit.sort()` của hit cuối trang trước. Không tự tạo giá trị sort theo suy đoán và không đổi query/sort giữa các trang.

### Vì sao cần sort ổn định?

Nếu nhiều document có cùng giá trị sort, thứ tự giữa chúng có thể thay đổi. Một khóa phụ duy nhất như `product_id` giúp phân biệt các document. Field dùng để sort nên có kiểu phù hợp và doc values được bật; không dùng field `text` phân tích làm sort key nếu chưa có subfield keyword.

`search_after` không tạo snapshot nhất quán của dữ liệu. Nếu index thay đổi giữa các request, document mới hoặc thay đổi sort value có thể khiến kết quả bị bỏ qua hoặc xuất hiện lặp. Với quá trình duyệt cần giữ cùng một góc nhìn dữ liệu, kết hợp `search_after` với Point in Time.

## 9. Dùng Point in Time (PIT) với `search_after`

PIT giữ một góc nhìn ổn định của index trong khoảng thời gian được chỉ định. Kết hợp PIT và `search_after` phù hợp cho export, batch processing hoặc giao diện cần duyệt sâu qua nhiều trang trong khi index vẫn nhận ghi.

Mở PIT:

```java
var pitResponse = client.openPointInTime(o -> o
    .index("products")
    .keepAlive(t -> t.time("2m"))
);

String pitId = pitResponse.id();
```

Khi đã có PIT, request search dùng PIT thay cho index name và giữ nguyên query/sort:

```java
SearchResponse<Product> page = client.search(s -> s
        .pit(p -> p
            .id(pitId)
            .keepAlive(t -> t.time("2m"))
        )
        .size(100)
        .query(q -> q.matchAll(m -> m))
        .sort(sort -> sort.field(f -> f
            .field("created_at")
            .order(SortOrder.Asc)
        ))
        .sort(sort -> sort.field(f -> f
            .field("product_id")
            .order(SortOrder.Asc)
        )),
    Product.class
);
```

Ví dụ duyệt nhiều trang bằng `SearchRequest.Builder`:

```java
import co.elastic.clients.elasticsearch.core.SearchRequest;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.SortOrder;

String currentPitId = pitId;
List<FieldValue> searchAfter = null;

try {
    while (true) {
        final String requestPitId = currentPitId;

        SearchRequest.Builder request = new SearchRequest.Builder()
            .pit(p -> p
                .id(requestPitId)
                .keepAlive(t -> t.time("2m"))
            )
            .size(100)
            .query(q -> q.matchAll(m -> m))
            .sort(sort -> sort.field(f -> f
                .field("created_at")
                .order(SortOrder.Asc)
            ))
            .sort(sort -> sort.field(f -> f
                .field("product_id")
                .order(SortOrder.Asc)
            ));

        if (searchAfter != null) {
            request.searchAfter(searchAfter);
        }

        SearchResponse<Product> response = client.search(
            request.build(), Product.class
        );

        if (response.pitId() != null) {
            currentPitId = response.pitId();
        }

        List<Hit<Product>> pageHits = response.hits().hits();
        if (pageHits.isEmpty()) {
            break;
        }

        for (Hit<Product> hit : pageHits) {
            process(hit.source());
        }

        searchAfter = pageHits.get(pageHits.size() - 1).sort();
    }
} finally {
    final String pitIdToClose = currentPitId;
    client.closePointInTime(c -> c.id(pitIdToClose));
}
```

Đoạn code minh họa quy trình; `Product` và `process(...)` là kiểu/hàm của ứng dụng. Trong triển khai thực tế, cần đặt timeout và giới hạn thời gian batch, xử lý lỗi khi PIT hết hạn, và chỉ tiếp tục từ `searchAfter` đã lưu cùng PIT tương ứng.

Một số điểm cần nhớ:

- Mỗi request có thể gia hạn `keep_alive`; chọn thời lượng đủ cho khoảng nghỉ giữa các trang, không giữ PIT lâu hơn cần thiết.
- Dùng PIT ID mới nhất trả về từ search response nếu response cung cấp ID cập nhật.
- Đóng PIT bằng `closePointInTime` khi hoàn tất hoặc khi batch bị hủy.
- PIT tiêu thụ tài nguyên vì giữ các segment cần thiết cho góc nhìn nhất quán; không mở quá nhiều PIT hoặc giữ chúng quá lâu.
- Với PIT, Elasticsearch bổ sung tie-breaker nội bộ `_shard_doc`; vẫn nên giữ sort nghiệp vụ rõ ràng để thứ tự kết quả dễ hiểu.

## 10. Kết hợp hits, aggregation và highlight trong một response

Một trang tìm kiếm sản phẩm có thể cần hits để hiển thị, total để phân trang, aggregation để dựng bộ lọc category và highlight để đánh dấu từ khóa:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .from(0)
        .size(10)
        .trackTotalHits(t -> t.enabled(true))
        .query(q -> q.match(m -> m
            .field("description")
            .query("wireless keyboard")
        ))
        .sort(sort -> sort.score(sc -> sc.order(SortOrder.Desc)))
        .highlight(h -> h
            .preTags("<mark>")
            .postTags("</mark>")
            .fields("description", f -> f
                .numberOfFragments(2)
                .fragmentSize(150)
            )
        )
        .aggregations("categories", a -> a
            .terms(t -> t.field("category.keyword").size(10))
        ),
    Product.class
);
```

Đọc từng phần:

```java
// 1. Hits
for (Hit<Product> hit : response.hits().hits()) {
    Product product = hit.source();
    Map<String, List<String>> highlight = hit.highlight();
    List<String> fragments = highlight == null
        ? List.of()
        : highlight.getOrDefault("description", List.of());
    renderProduct(product, fragments);
}

// 2. Total hits
var total = response.hits().total();
if (total != null) {
    showTotal(total.value(), total.relation());
}

// 3. Category buckets
var categoryAgg = response.aggregations().get("categories").sterms();
for (var bucket : categoryAgg.buckets().array()) {
    showCategory(bucket.key().stringValue(), bucket.docCount());
}
```

`renderProduct`, `showTotal` và `showCategory` là hàm giao diện của ứng dụng. Ví dụ minh họa rằng một response có thể phục vụ nhiều thành phần UI mà không cần gọi nhiều request độc lập. Tuy nhiên, nếu aggregation rất nặng hoặc dữ liệu thống kê ít thay đổi, có thể tách request/cache aggregation để giảm chi phí mỗi lần người dùng đổi trang.

## 11. Kiểm tra partial results và lỗi shard

Không nên chỉ đọc `hits` rồi bỏ qua trạng thái request. Một search có thể hết timeout hoặc một số shard thất bại nhưng vẫn trả kết quả một phần.

```java
if (response.timedOut()) {
    logger.warn("Elasticsearch search timed out");
}

if (response.shards() != null && response.shards().failed() > 0) {
    logger.error("Search failed on {} shards", response.shards().failed());
}
```

Nếu nghiệp vụ không chấp nhận kết quả thiếu shard, có thể yêu cầu không trả partial search result ở request:

```java
SearchResponse<Product> response = client.search(s -> s
        .index("products")
        .allowPartialSearchResults(false)
        .query(q -> q.matchAll(m -> m)),
    Product.class
);
```

Khi tắt partial results, request có thể thất bại nếu shard cần thiết không sẵn sàng. Chọn hành vi dựa trên nghiệp vụ: dashboard khám phá có thể chấp nhận kết quả một phần nếu hiển thị cảnh báo; báo cáo tài chính hoặc kiểm tra toàn vẹn có thể cần đầy đủ dữ liệu.

## 12. Tối ưu payload và chi phí truy vấn

Một số thực hành giúp Java client và Elasticsearch xử lý kết quả hiệu quả hơn:

- Chỉ chọn `size` vừa đủ cho giao diện; tránh trả hàng trăm hoặc hàng nghìn document khi chỉ hiển thị một trang.
- Dùng source filtering hoặc `fields` để giới hạn dữ liệu trả về.
- Đặt `size(0)` khi chỉ cần aggregation.
- Chỉ yêu cầu highlight cho field thực sự hiển thị và giới hạn số fragment.
- Chỉ bật exact total hits khi cần số lượng chính xác.
- Dùng `from/size` cho phân trang nông; dùng PIT + `search_after` cho duyệt sâu.
- Đặt sort ổn định và dùng field có doc values phù hợp.
- Không chạy nhiều aggregation cardinality cao không cần thiết trên mọi request.
- Đặt timeout và kiểm soát concurrency ở tầng ứng dụng.
- Theo dõi response size, `took`, shard failures, timeout và latency phía client.

Một request trả quá nhiều `_source` có thể gây áp lực cho heap của ứng dụng, GC và network. Tăng `size` cũng làm tăng công việc thu thập top hits ở shard và coordinating node. Hãy đo response size và latency thực tế thay vì chỉ dựa vào số document.

## 13. Các lỗi thường gặp khi đọc response

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `hit.source()` là `null` | `_source` bị tắt hoặc request không trả source | Kiểm tra mapping và source filtering; dùng `fields` nếu phù hợp |
| Total không bằng số document thực tế | `relation` là `gte`, total tracking bị giới hạn hoặc tắt | Kiểm tra `total.relation`; bật exact tracking khi cần |
| Không có highlight | Field không khớp query, chưa cấu hình highlight hoặc field không phù hợp | Kiểm tra field mapping, query và highlight config |
| Highlight fragment chứa HTML không mong muốn | Nội dung source có markup hoặc ký tự không tin cậy | Escape nội dung trước khi render, chỉ cho phép tag được kiểm soát |
| Aggregation không đọc được bằng `sterms()` | Đang đọc sai loại aggregate hoặc tên aggregation | Kiểm tra tên và kiểu aggregation đã khai báo |
| Terms aggregation thiếu category | `size` giới hạn số bucket hoặc phân phối top terms giữa shard | Điều chỉnh `size`/`shard_size` hoặc dùng composite aggregation |
| Trang sâu bị từ chối | `from + size` vượt `index.max_result_window` | Chuyển sang `search_after` và PIT |
| Có hit trùng hoặc bị bỏ qua khi phân trang | Sort không ổn định hoặc dữ liệu thay đổi giữa request | Thêm tie-breaker duy nhất và dùng PIT |
| Search response có kết quả nhưng thiếu dữ liệu | Timeout hoặc shard failure | Kiểm tra `timedOut`, `_shards.failed` và cân nhắc tắt partial results |

## 14. Checklist triển khai

- [ ] Dùng `SearchResponse<T>` với document class phù hợp mapping.
- [ ] Kiểm tra `hit.id()`, `hit.score()`, `hit.source()` và nullability.
- [ ] Kiểm tra `hits.total()` và `relation` trước khi hiển thị tổng số.
- [ ] Dùng aggregation có tên rõ ràng và đọc đúng union variant.
- [ ] Dùng `size(0)` khi chỉ cần thống kê.
- [ ] Chỉ highlight các field văn bản cần thiết và escape fragment khi render HTML.
- [ ] Dùng `from/size` cho trang đầu; không tăng result window tùy tiện.
- [ ] Dùng `search_after` với sort ổn định cho phân trang sâu.
- [ ] Dùng PIT khi cần duyệt nhất quán qua dữ liệu đang thay đổi.
- [ ] Đóng PIT sau khi hoàn tất và xử lý lỗi/timeout trong vòng đời PIT.
- [ ] Kiểm tra `timedOut` và số shard thất bại trước khi coi kết quả là đầy đủ.
- [ ] Giới hạn payload, aggregation, highlight và total tracking theo nhu cầu.

Java API Client cho phép ứng dụng đọc hits, aggregation, highlight và pagination từ một API có kiểu dữ liệu. Hãy kiểm tra total hit relation, đọc đúng kiểu aggregation, xử lý highlight an toàn và chọn cơ chế phân trang theo độ sâu. Với dữ liệu lớn hoặc thay đổi liên tục, PIT kết hợp `search_after` giúp duyệt kết quả ổn định hơn và tránh chi phí cao của `from/size` sâu.
