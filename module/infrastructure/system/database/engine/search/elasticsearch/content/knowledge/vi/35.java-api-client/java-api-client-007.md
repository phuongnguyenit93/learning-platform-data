# Xây Query DSL có kiểu và truy vấn có điều kiện

Khi ứng dụng tìm kiếm theo nhiều tiêu chí, câu truy vấn thường thay đổi theo dữ liệu đầu vào. Người dùng có thể nhập từ khóa, chọn danh mục, chọn nhiều thương hiệu, đặt khoảng giá, lọc trạng thái còn hàng hoặc giới hạn thời gian. Nếu ghép JSON bằng chuỗi, code nhanh chóng trở nên khó đọc, dễ sai dấu ngoặc và khó kiểm soát giá trị đầu vào.

Elasticsearch Java API Client cung cấp các kiểu dữ liệu và builder có kiểu cho Query DSL. Thay vì tạo JSON thủ công, ứng dụng tạo một đối tượng `Query`, kết hợp các điều kiện bằng `bool`, rồi truyền đối tượng đó vào Search API. Cách này giúp IDE gợi ý cấu trúc, compiler kiểm tra kiểu dữ liệu của request và code có thể chia thành các điều kiện nhỏ để tái sử dụng.

Điểm cần nhớ: client kiểm tra cấu trúc Java của request, nhưng không thể xác minh mọi tên field có tồn tại trong mapping hay field đó có đúng kiểu ở cluster hay không. Field name vẫn là chuỗi. Vì vậy, thiết kế mapping, xác thực đầu vào và kiểm thử truy vấn vẫn là phần bắt buộc của ứng dụng.

## 1. Query DSL và mô hình kiểu của Java API Client

Query DSL là cấu trúc JSON mô tả điều kiện tìm kiếm. Ví dụ sau yêu cầu document phải có `status` bằng `published`, đồng thời `published_at` phải từ ngày 1 tháng 1 năm 2026 trở đi:

```json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "published" } },
        { "range": { "published_at": { "gte": "2026-01-01" } } }
      ]
    }
  }
}
```

Trong Java API Client, các biến thể Query DSL được biểu diễn bằng kiểu `Query`. Đây là một tagged union: tại một thời điểm, một đối tượng `Query` chứa một loại query cụ thể như `term`, `match`, `range`, `bool`, `nested` hoặc `exists`.

Ví dụ, `TermQuery` là một kiểu riêng, nhưng để đưa nó vào Search API, ta chuyển nó thành biến thể `Query`:

```java
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch._types.query_dsl.TermQuery;

Query statusQuery = TermQuery.of(t -> t
    .field("status")
    .value("published")
)._toQuery();
```

Có thể viết trực tiếp bằng builder của `Query`:

```java
Query statusQuery = Query.of(q -> q
    .term(t -> t
        .field("status")
        .value(v -> v.stringValue("published"))
    )
);
```

Hai cách trên tạo cùng một loại query. Cách thứ nhất hữu ích khi muốn đặt một query con vào biến riêng; cách thứ hai ngắn gọn khi cấu trúc không cần tái sử dụng.

### 1.1. Strongly typed có nghĩa gì?

Java API Client cung cấp các kiểu riêng cho request, response và từng nhánh Query DSL. Ví dụ:

| Thành phần | Kiểu Java thường dùng | Mục đích |
|---|---|---|
| Query tổng quát | `Query` | Đại diện một biến thể Query DSL |
| Tìm kiếm toàn văn | `MatchQuery`, `MultiMatchQuery` | Phân tích nội dung và tìm theo từ khóa |
| So sánh chính xác | `TermQuery`, `TermsQuery` | So sánh term đã index |
| Khoảng giá trị | `RangeQuery` | Lọc số, ngày hoặc term theo khoảng |
| Kết hợp logic | `BoolQuery` | Kết hợp must, filter, should và must_not |
| Truy vấn nested | `NestedQuery` | Tìm trong mảng object có mapping `nested` |
| Giá trị field | `FieldValue` | Biểu diễn giá trị string, number, boolean hoặc JSON value |

Các request và query object sau khi tạo là immutable. Builder dùng để tạo object là mutable và không thread-safe. Không dùng lại một builder sau khi đã gọi `build()`; hãy tạo builder mới cho lần tạo object tiếp theo. Lambda builder giúp viết cấu trúc lồng nhau mà không phải gọi `new Builder()` ở mọi cấp.

### 1.2. Kiểm tra biến thể Query

Do `Query` là tagged union, client cung cấp các phương thức để kiểm tra loại query đang chứa:

```java
if (statusQuery.isTerm()) {
    String field = statusQuery.term().field();
    System.out.println("Term field: " + field);
}

System.out.println("Query kind: " + statusQuery._kind());
```

Chỉ gọi accessor như `term()`, `bool()` hoặc `range()` sau khi đã xác định đúng biến thể bằng `isTerm()`, `isBool()` hoặc `_kind()`. Nếu gọi accessor của biến thể khác, client ném `IllegalStateException`.

## 2. Chuẩn bị mapping và dữ liệu mẫu

Ví dụ trong bài sử dụng index `products` với dữ liệu sản phẩm. Mapping tách field dùng tìm kiếm toàn văn khỏi field dùng lọc chính xác, đồng thời khai báo `offers` là nested để minh họa điều kiện trên cùng một phần tử mảng.

```http
PUT /products
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "tenant_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "price": { "type": "double" },
      "stock": { "type": "long" },
      "active": { "type": "boolean" },
      "created_at": { "type": "date" },
      "tags": { "type": "keyword" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller_id": { "type": "keyword" },
          "price": { "type": "double" },
          "available": { "type": "boolean" }
        }
      }
    }
  }
}
```

Một document có thể trông như sau:

```json
{
  "product_id": "P-1001",
  "tenant_id": "tenant-01",
  "name": "Tai nghe Bluetooth chống ồn X200",
  "description": "Tai nghe không dây có chống ồn chủ động",
  "category": "audio",
  "brand": "Acme",
  "price": 1290000,
  "stock": 12,
  "active": true,
  "created_at": "2026-10-15T08:30:00Z",
  "tags": ["bluetooth", "wireless", "noise-cancelling"],
  "offers": [
    { "seller_id": "S-01", "price": 1250000, "available": true },
    { "seller_id": "S-02", "price": 1190000, "available": false }
  ]
}
```

Các field như `category`, `brand`, `active`, `stock` và `price` thường phù hợp với filter context. Field `name` và `description` phù hợp với full-text query. Không dùng `term` để tìm từ ngữ trên field `text`; analyzer có thể đã tách và chuẩn hóa nội dung. Với so sánh chính xác tên, dùng `name.keyword`.

## 3. Cài đặt client và kiểu dữ liệu ứng dụng

Tài liệu chính thức hiện dùng Java 17 trở lên cho Java API Client 9.x. Phiên bản client cần phù hợp với nhánh phiên bản Elasticsearch server; client không tự động hiểu các tính năng mới của server nếu phiên bản client chưa được phát hành để hỗ trợ chúng.

Ví dụ dependency Maven:

```xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>${elasticsearch.version}</version>
</dependency>
```

Đặt version tương ứng với server trong dependency management của dự án. Client kết nối và vòng đời transport đã được trình bày ở bài cấu hình kết nối; phần dưới giả định ứng dụng đã có một `ElasticsearchClient` dùng chung.

Khai báo kiểu dữ liệu để deserialize `_source`:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public record ProductDocument(
    @JsonProperty("product_id")
    String productId,
    String name,
    String description,
    String category,
    String brand,
    Double price,
    Long stock,
    Boolean active,
    @JsonProperty("created_at")
    String createdAt,
    List<String> tags
) {}
```

Nếu tên thuộc tính Java khác tên field JSON, hãy cấu hình Jackson mapping tương ứng, ví dụ `@JsonProperty("product_id")`. Có thể dùng class DTO riêng cho document thay vì để entity nghiệp vụ phụ thuộc trực tiếp vào cấu trúc index.

## 4. Các query cơ bản và chọn đúng loại query

Java API Client có builder cho từng loại query. Việc chọn query cần dựa trên mapping và ý nghĩa nghiệp vụ.

| Query | Khi dùng | Field thường phù hợp |
|---|---|---|
| `term` | Giá trị chính xác, không phân tích chuỗi | `keyword`, boolean, số |
| `terms` | Một trong nhiều giá trị chính xác | `keyword`, enum |
| `match` | Tìm nội dung đã được analyzer xử lý | `text` |
| `multi_match` | Tìm cùng nội dung trên nhiều field | Nhiều field `text` |
| `range` | Lọc khoảng số, ngày hoặc term | Số, date, keyword có thứ tự phù hợp |
| `exists` | Field có giá trị được index | Bất kỳ field hỗ trợ exists |
| `prefix` / `wildcard` | Tìm theo tiền tố hoặc pattern term | Thường là `keyword` |
| `nested` | Điều kiện trên object trong nested array | Field có mapping `nested` |

### 4.1. Term query cho exact match

```java
Query byBrand = Query.of(q -> q
    .term(t -> t
        .field("brand")
        .value(FieldValue.of("Acme"))
    )
);
```

`FieldValue` là một tagged union biểu diễn giá trị scalar như string, number hoặc boolean. Có thể dùng overload phù hợp để compiler chọn đúng kiểu:

```java
FieldValue stringValue = FieldValue.of("Acme");
FieldValue numericValue = FieldValue.of(1290000.0);
FieldValue booleanValue = FieldValue.of(true);
```

Term query không chạy analyzer trên chuỗi đầu vào. Nếu `brand` được index dưới dạng `keyword` với giá trị `Acme`, truy vấn `Acme` có thể khớp; `acme` có thể không khớp vì exact term thường phân biệt hoa thường.

### 4.2. Terms query cho danh sách giá trị

```java
import co.elastic.clients.elasticsearch._types.FieldValue;
import java.util.List;

List<FieldValue> brands = List.of(
    FieldValue.of("Acme"),
    FieldValue.of("Northwind"),
    FieldValue.of("Contoso")
);

Query byBrands = Query.of(q -> q
    .terms(t -> t
        .field("brand")
        .terms(v -> v.value(brands))
    )
);
```

Terms query khớp document nếu field chứa ít nhất một giá trị trong danh sách. Nếu danh sách đầu vào rỗng, thông thường nên bỏ điều kiện này khỏi truy vấn động thay vì gửi một terms query rỗng.

### 4.3. Match query cho full-text

```java
String text = "tai nghe chống ồn";

Query byName = Query.of(q -> q
    .match(m -> m
        .field("name")
        .query(text)
    )
);
```

Match query phân tích văn bản truy vấn theo analyzer của field. Đây là lựa chọn phổ biến cho nội dung tìm kiếm. Có thể cấu hình `operator`, `minimumShouldMatch`, `fuzziness` và các tùy chọn khác theo yêu cầu chất lượng tìm kiếm.

### 4.4. Multi-match query trên nhiều field

```java
Query byText = Query.of(q -> q
    .multiMatch(m -> m
        .query("tai nghe Bluetooth")
        .fields("name^3", "description")
    )
);
```

`name^3` tăng trọng số field `name` so với `description`. Boost tác động đến relevance score, không thay đổi điều kiện filter bắt buộc.

### 4.5. Range query có kiểu

Ở Java API Client 9.x, `RangeQuery` có các biến thể cho số, số nguyên dài, ngày và term. Chọn biến thể phù hợp với mapping:

```java
Query priceRange = Query.of(q -> q
    .range(r -> r
        .number(n -> n
            .field("price")
            .gte(500000.0)
            .lte(2000000.0)
        )
    )
);

Query stockRange = Query.of(q -> q
    .range(r -> r
        .longNumber(n -> n
            .field("stock")
            .gt(0L)
        )
    )
);

Query createdAfter = Query.of(q -> q
    .range(r -> r
        .date(d -> d
            .field("created_at")
            .gte("2026-01-01T00:00:00Z")
        )
    )
);
```

Các toán tử `gt`, `gte`, `lt`, `lte` lần lượt là lớn hơn, lớn hơn hoặc bằng, nhỏ hơn và nhỏ hơn hoặc bằng. Dùng cận mở hay đóng đúng với quy tắc nghiệp vụ; khoảng thời gian thường dễ kiểm soát khi dùng cận đầu bao gồm và cận cuối loại trừ.

### 4.6. Exists query

```java
Query hasDescription = Query.of(q -> q
    .exists(e -> e.field("description"))
);
```

`exists` kiểm tra field có giá trị được index hay không. Một giá trị `null`, mảng rỗng hoặc field không tồn tại thường không tạo indexed value; hành vi cụ thể còn phụ thuộc mapping và `null_value`.

## 5. Kết hợp điều kiện bằng Bool Query

Bool query là nền tảng để tạo truy vấn có điều kiện. Nó có bốn nhóm clause:

| Clause | Logic | Tác động đến score | Ví dụ |
|---|---|---|---|
| `must` | AND | Có | Tên sản phẩm phải khớp nội dung tìm kiếm |
| `filter` | AND | Không | Danh mục, trạng thái, khoảng giá |
| `should` | OR hoặc tăng điểm | Có | Ưu tiên thương hiệu hoặc từ khóa phụ |
| `must_not` | NOT | Không | Loại sản phẩm bị ẩn hoặc ngừng bán |

Ví dụ: tìm sản phẩm có tên phù hợp, thuộc danh mục audio, đang hoạt động và còn hàng:

```java
Query query = Query.of(q -> q
    .bool(b -> b
        .must(m -> m
            .match(mm -> mm
                .field("name")
                .query("tai nghe Bluetooth")
            )
        )
        .filter(f -> f
            .term(t -> t
                .field("category")
                .value("audio")
            )
        )
        .filter(f -> f
            .term(t -> t
                .field("active")
                .value(true)
            )
        )
        .filter(f -> f
            .range(r -> r
                .longNumber(n -> n
                    .field("stock")
                    .gt(0L)
                )
            )
        )
    )
);
```

Các điều kiện `filter` là bắt buộc nhưng không tham gia tính relevance score. Điều kiện `must` vừa bắt buộc vừa ảnh hưởng score. Với catalog search, phần lớn điều kiện cấu trúc như category, brand, active, stock và price nên nằm trong filter context; phần nội dung tìm kiếm nên nằm trong query context.

### 5.1. Loại trừ bằng must_not

```java
Query excludeInactive = Query.of(q -> q
    .bool(b -> b
        .filter(f -> f.term(t -> t.field("category").value("audio")))
        .mustNot(m -> m.term(t -> t.field("active").value(false)))
    )
);
```

`must_not` loại document thỏa điều kiện. Với field có thể thiếu, hãy xác định rõ nghiệp vụ: document thiếu `active` có nên được xem là không hoạt động hay không. Nếu cần yêu cầu field phải tồn tại, kết hợp `exists` với điều kiện phù hợp.

### 5.2. Should và minimum_should_match

`should` có thể tăng điểm cho kết quả phù hợp với một trong các lựa chọn. Nếu bool query có `should` nhưng không có `must` hoặc `filter`, mặc định ít nhất một `should` phải khớp. Khi bool query đã có `must` hoặc `filter`, `minimum_should_match` mặc định là `0`, nghĩa là các clause `should` chỉ mang tính tùy chọn. Nếu muốn bắt buộc ít nhất một clause `should` khớp, phải đặt rõ `minimumShouldMatch("1")`.

```java
Query brandPreference = Query.of(q -> q
    .bool(b -> b
        .filter(f -> f.term(t -> t.field("category").value("audio")))
        .should(s -> s.term(t -> t.field("brand").value("Acme")))
        .should(s -> s.term(t -> t.field("brand").value("Northwind")))
        .minimumShouldMatch("1")
    )
);
```

Ví dụ trên yêu cầu sản phẩm thuộc category audio và brand phải là Acme hoặc Northwind. Nếu bỏ `minimumShouldMatch("1")`, hai điều kiện brand có thể chỉ tăng score; sản phẩm audio của thương hiệu khác vẫn có thể xuất hiện.

## 6. Tạo Query object có thể tái sử dụng

Một truy vấn lớn nên được chia thành các query nhỏ theo nghiệp vụ. Mỗi query con có thể được kiểm thử độc lập và kết hợp lại bằng bool query.

```java
Query textQuery = Query.of(q -> q
    .multiMatch(m -> m
        .query("wireless headphones")
        .fields("name^3", "description")
    )
);

Query activeFilter = Query.of(q -> q
    .term(t -> t.field("active").value(true))
);

Query priceFilter = Query.of(q -> q
    .range(r -> r
        .number(n -> n.field("price").gte(500000.0).lte(3000000.0))
    )
);

Query catalogQuery = Query.of(q -> q
    .bool(b -> b
        .must(textQuery)
        .filter(activeFilter)
        .filter(priceFilter)
    )
);
```

`Query` sau khi tạo là immutable, vì vậy có thể dùng lại ở nhiều request. Không chia sẻ builder mutable giữa các thread. Với điều kiện tenant hoặc quyền truy cập, hãy thêm filter bắt buộc ở lớp repository/service để caller không thể vô tình bỏ qua.

## 7. Xây truy vấn động từ tiêu chí tìm kiếm

Trong ứng dụng thực tế, mỗi bộ lọc là tùy chọn. Người dùng có thể chỉ nhập từ khóa, hoặc chỉ chọn danh mục, hoặc kết hợp nhiều tiêu chí. Không nên tạo mọi tổ hợp truy vấn bằng `if/else` lồng nhau. Hãy tạo danh sách `must` và `filter`, thêm query khi tiêu chí có giá trị, sau đó ghép danh sách bằng bool.

### 7.1. Khai báo Search Criteria

```java
import java.time.Instant;
import java.util.List;

public record ProductSearchCriteria(
    String text,
    String category,
    List<String> brands,
    Double minPrice,
    Double maxPrice,
    Boolean inStock,
    Instant createdAfter
) {}
```

`Boolean inStock` có ba trạng thái: `true` nghĩa là chỉ lấy sản phẩm còn hàng; `false` nghĩa là chỉ lấy sản phẩm hết hàng; `null` nghĩa là không lọc theo tồn kho. Đây là một cách biểu diễn điều kiện tùy chọn phổ biến.

### 7.2. Viết Query Builder theo tiêu chí

```java
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ProductQueryFactory {

    public Query build(ProductSearchCriteria criteria, String tenantId) {
        validate(criteria);
        if (!hasText(tenantId)) {
            throw new IllegalArgumentException("tenantId is required");
        }

        List<Query> must = new ArrayList<>();
        List<Query> filters = new ArrayList<>();

        // Tenant scope is obtained from the authenticated security context.
        filters.add(Query.of(q -> q
            .term(t -> t.field("tenant_id").value(tenantId))
        ));

        if (hasText(criteria.text())) {
            must.add(Query.of(q -> q
                .multiMatch(m -> m
                    .query(criteria.text().trim())
                    .fields("name^3", "description")
                )
            ));
        }

        if (hasText(criteria.category())) {
            filters.add(Query.of(q -> q
                .term(t -> t
                    .field("category")
                    .value(criteria.category().trim())
                )
            ));
        }

        if (criteria.brands() != null && !criteria.brands().isEmpty()) {
            List<FieldValue> brandValues = criteria.brands().stream()
                .filter(ProductQueryFactory::hasText)
                .map(String::trim)
                .map(FieldValue::of)
                .toList();

            if (!brandValues.isEmpty()) {
                filters.add(Query.of(q -> q
                    .terms(t -> t
                        .field("brand")
                        .terms(v -> v.value(brandValues))
                    )
                ));
            }
        }

        if (criteria.minPrice() != null || criteria.maxPrice() != null) {
            filters.add(Query.of(q -> q
                .range(r -> r
                    .number(n -> {
                        n.field("price");
                        if (criteria.minPrice() != null) {
                            n.gte(criteria.minPrice());
                        }
                        if (criteria.maxPrice() != null) {
                            n.lte(criteria.maxPrice());
                        }
                        return n;
                    })
                )
            ));
        }

        if (Boolean.TRUE.equals(criteria.inStock())) {
            filters.add(Query.of(q -> q
                .range(r -> r.longNumber(n -> n
                    .field("stock")
                    .gt(0L)
                ))
            ));
        } else if (Boolean.FALSE.equals(criteria.inStock())) {
            filters.add(Query.of(q -> q
                .range(r -> r.longNumber(n -> n
                    .field("stock")
                    .lte(0L)
                ))
            ));
        }

        if (criteria.createdAfter() != null) {
            filters.add(Query.of(q -> q
                .range(r -> r.date(d -> d
                    .field("created_at")
                    .gte(criteria.createdAfter().toString())
                ))
            ));
        }

        return Query.of(q -> q.bool(b -> {
            if (!must.isEmpty()) {
                b.must(must);
            }
            if (!filters.isEmpty()) {
                b.filter(filters);
            }
            return b;
        }));
    }

    private void validate(ProductSearchCriteria criteria) {
        Objects.requireNonNull(criteria, "criteria is required");

        if (hasText(criteria.text()) && criteria.text().length() > 200) {
            throw new IllegalArgumentException("text must be <= 200 characters");
        }
        if (criteria.brands() != null && criteria.brands().size() > 50) {
            throw new IllegalArgumentException("at most 50 brands are allowed");
        }
        if (criteria.minPrice() != null
                && (!Double.isFinite(criteria.minPrice()) || criteria.minPrice() < 0)) {
            throw new IllegalArgumentException("minPrice must be finite and >= 0");
        }
        if (criteria.maxPrice() != null
                && (!Double.isFinite(criteria.maxPrice()) || criteria.maxPrice() < 0)) {
            throw new IllegalArgumentException("maxPrice must be finite and >= 0");
        }
        if (criteria.minPrice() != null && criteria.maxPrice() != null
                && criteria.minPrice() > criteria.maxPrice()) {
            throw new IllegalArgumentException("minPrice must be <= maxPrice");
        }
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }
}
```

Điểm quan trọng của cách xây dựng này:

- Mỗi tiêu chí được chuyển thành một `Query` độc lập.
- Điều kiện full-text nằm trong `must`; điều kiện cấu trúc nằm trong `filter`.
- Không tạo `terms` query khi danh sách thương hiệu rỗng.
- Range query chỉ thêm cận có giá trị; không gửi `null` vào builder.
- Tenant filter luôn được thêm từ `tenantId` lấy ở security context; caller không được tự chọn tenant bằng request body.
- Nếu một ứng dụng đơn tenant muốn cho phép truy vấn không có tiêu chí, có thể dùng `match_all` có chủ đích. Với ứng dụng đa tenant, giữ tenant/visibility filter bắt buộc ngay cả khi không có tiêu chí tìm kiếm.
- Validation kiểm tra tính hợp lệ của khoảng giá trước khi gửi request.

### 7.3. Gọi Search API với Query được tạo động

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;

public class ProductSearchService {

    private final ElasticsearchClient client;
    private final ProductQueryFactory queryFactory;

    public ProductSearchService(
            ElasticsearchClient client,
            ProductQueryFactory queryFactory) {
        this.client = client;
        this.queryFactory = queryFactory;
    }

    public SearchResponse<ProductDocument> search(
            ProductSearchCriteria criteria,
            String tenantId) throws java.io.IOException {

        // tenantId phải được lấy từ security context đã xác thực.
        Query query = queryFactory.build(criteria, tenantId);

        return client.search(s -> s
            .index("products")
            .query(query)
            .size(20),
            ProductDocument.class
        );
    }
}
```

`SearchResponse<ProductDocument>` cho phép đọc `_source` thành kiểu Java đã khai báo:

```java
String tenantId = securityContext.currentTenantId();
SearchResponse<ProductDocument> response = service.search(criteria, tenantId);

response.hits().hits().forEach(hit -> {
    ProductDocument product = hit.source();
    if (product != null) {
        System.out.println(product.name() + " - " + product.price());
    }
});
```

Kiểu generic kiểm tra kiểu dữ liệu ứng dụng mà client deserialize. Nếu mapping hoặc JSON thực tế không tương thích với DTO, lỗi vẫn có thể xảy ra lúc runtime.

## 8. Kết hợp điều kiện OR và nhóm logic lồng nhau

Không phải mọi điều kiện đều là AND. Một bộ lọc có thể yêu cầu category là audio hoặc computer, trong khi trạng thái phải active. Dùng một bool lồng nhau để biểu diễn nhóm OR:

```java
Query categoryGroup = Query.of(q -> q
    .bool(b -> b
        .should(s -> s.term(t -> t
            .field("category")
            .value("audio")
        ))
        .should(s -> s.term(t -> t
            .field("category")
            .value("computer")
        ))
        .minimumShouldMatch("1")
    )
);

Query finalQuery = Query.of(q -> q
    .bool(b -> b
        .filter(categoryGroup)
        .filter(f -> f.term(t -> t
            .field("active")
            .value(true)
        ))
    )
);
```

Biểu thức tương đương `(category = audio OR category = computer) AND active = true`. Khi dùng nhóm `should` trong bool query đã có `must` hoặc `filter`, hãy đặt `minimumShouldMatch` nếu muốn OR trở thành điều kiện bắt buộc.

Tránh lồng quá nhiều bool query khi có thể làm phẳng danh sách clause. Cấu trúc lồng nhau chỉ nên phản ánh nhóm logic thực sự cần thiết; query quá phức tạp làm code khó đọc và khó kiểm soát hiệu năng.

## 9. Truy vấn nested object đúng ngữ nghĩa

Nếu một document chứa mảng object và các điều kiện phải cùng khớp trên một phần tử, mapping phải dùng `nested` và query cũng phải dùng `nested`.

Giả sử sản phẩm có hai offer:

```json
{
  "offers": [
    { "seller_id": "S-01", "price": 1250000, "available": true },
    { "seller_id": "S-02", "price": 900000, "available": false }
  ]
}
```

Muốn tìm sản phẩm có offer của seller `S-01`, giá dưới 1.300.000 và đang có hàng:

```java
Query matchingOffer = Query.of(q -> q
    .nested(n -> n
        .path("offers")
        .query(nq -> nq
            .bool(b -> b
                .filter(f -> f.term(t -> t
                    .field("offers.seller_id")
                    .value("S-01")
                ))
                .filter(f -> f.range(r -> r
                    .number(nr -> nr
                        .field("offers.price")
                        .lt(1300000.0)
                    )
                ))
                .filter(f -> f.term(t -> t
                    .field("offers.available")
                    .value(true)
                ))
            )
        )
    )
);
```

Nested query bảo đảm các điều kiện seller, price và available cùng được đánh giá trong một nested object. Nếu `offers` chỉ là `object` thông thường, Elasticsearch có thể làm phẳng các giá trị mảng và kết hợp field từ các phần tử khác nhau, dẫn đến kết quả không đúng nghiệp vụ. Mapping `nested` làm tăng chi phí lưu trữ và truy vấn; chỉ dùng khi cần bảo toàn quan hệ giữa các field trong từng phần tử.

## 10. Phân biệt query context và filter context

Query context trả lời câu hỏi document phù hợp đến mức nào. Filter context chỉ trả lời document có thỏa điều kiện hay không.

| Điều kiện | Nên dùng | Lý do |
|---|---|---|
| Tên sản phẩm chứa từ khóa | `must` + `match`/`multi_match` | Cần relevance score |
| Category bằng audio | `filter` + `term` | Điều kiện chính xác, không cần score |
| Giá trong khoảng | `filter` + `range` | Điều kiện số học, không cần score |
| Chỉ sản phẩm active | `filter` + `term` | Điều kiện trạng thái |
| Loại sản phẩm bị ẩn | `must_not` | Loại trừ document |
| Thương hiệu ưu tiên | `should` | Có thể tăng score hoặc trở thành điều kiện bắt buộc nếu đặt `minimum_should_match` |

Filter context bỏ qua scoring và có thể tận dụng cache. Không phải mọi filter đều chắc chắn được cache; Elasticsearch quyết định dựa trên điều kiện thực thi và chiến lược cache. Tránh dùng `must` cho mọi điều kiện chỉ vì dễ viết, vì điều đó làm scoring tốn công ở những field không có ý nghĩa relevance.

## 11. Xây dựng truy vấn từ JSON đã có

Trong quá trình phát triển, nhóm thường thử Query DSL trong Kibana Dev Tools trước rồi mới chuyển sang Java. Java API Client hỗ trợ `withJson()` trên builder để đọc JSON vào object có kiểu.

```java
import co.elastic.clients.elasticsearch.core.SearchRequest;
import java.io.StringReader;

String queryJson = """
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
""";

SearchRequest request = SearchRequest.of(s -> s
    .index("products")
    .withJson(new StringReader(queryJson))
    .size(20)
);
```

`withJson()` hữu ích khi chuyển một truy vấn JSON đã kiểm chứng sang Java hoặc khi một phần cấu trúc quá linh hoạt. JSON vẫn phải đúng schema của `SearchRequest`; deserializer sẽ kiểm tra cấu trúc và kiểu. Khi truy vấn được dùng thường xuyên, hãy chuyển phần ổn định sang builder có kiểu để dễ tái sử dụng và kiểm thử.

Không ghép chuỗi JSON từ dữ liệu người dùng. Nếu cần điều kiện động, hãy dùng builder và đưa giá trị qua `FieldValue` hoặc setter có kiểu. `withJson()` không thay thế bước xác thực field, quyền truy cập và giới hạn truy vấn.

## 12. Kiểm tra truy vấn trước khi đưa vào ứng dụng

Một query có thể hợp lệ về cú pháp Java nhưng sai về mapping hoặc nghiệp vụ. Nên kiểm tra ở nhiều lớp.

### 12.1. Kiểm tra mapping

Xác nhận field tồn tại và đúng kiểu:

```http
GET /products/_mapping
```

Đặc biệt kiểm tra:

- `term` và `terms` trỏ đến field `keyword`, boolean hoặc numeric thích hợp.
- `match` và `multi_match` trỏ đến field `text` hoặc kiểu hỗ trợ full-text.
- `range` dùng đúng biến thể date, number, long number hoặc term.
- Nested query trỏ đúng `path` đã khai báo `type: nested`.
- Multi-index search không gặp mapping conflict giữa các index.

### 12.2. Validate Query API

Elasticsearch có Validate Query API để kiểm tra request có hợp lệ trên index đích hay không:

```http
POST /products/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "gte": 500000, "lte": 2000000 } } }
      ]
    }
  }
}
```

`valid: true` xác nhận query có thể được phân tích và rewrite hợp lệ theo index được chỉ định. Nó không chứng minh truy vấn trả đúng document hoặc đạt latency mong muốn. Dùng `_search` với dữ liệu kiểm thử để xác minh kết quả và dùng Profile API khi cần phân tích chi phí thực thi.

### 12.3. Kiểm tra query object trong unit test

Có thể tách `ProductQueryFactory` khỏi lớp gọi client để kiểm tra điều kiện đã được thêm đúng:

```java
import static org.junit.jupiter.api.Assertions.*;

import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import org.junit.jupiter.api.Test;

import java.util.List;

class ProductQueryFactoryTest {

    private final ProductQueryFactory factory = new ProductQueryFactory();

    @Test
    void addsOnlyProvidedFilters() {
        ProductSearchCriteria criteria = new ProductSearchCriteria(
            "headphones",
            "audio",
            List.of("Acme", "Northwind"),
            500000.0,
            2000000.0,
            true,
            null
        );

        Query query = factory.build(criteria, "tenant-01");

        assertTrue(query.isBool());
        assertEquals(1, query.bool().must().size());
        assertEquals(5, query.bool().filter().size());
    }

    @Test
    void emptyCriteriaStillRestrictsTenant() {
        ProductSearchCriteria criteria = new ProductSearchCriteria(
            null, null, List.of(), null, null, null, null
        );

        Query query = factory.build(criteria, "tenant-01");

        assertTrue(query.isBool());
        assertTrue(query.bool().must().isEmpty());
        assertEquals(1, query.bool().filter().size());
    }
}
```

Unit test trên kiểm tra cấu trúc query được tạo. Integration test với Elasticsearch thật hoặc Testcontainers vẫn cần thiết để xác nhận mapping, analyzer, nested semantics và kết quả thực tế.

## 13. Bảo vệ truy vấn động và dữ liệu đầu vào

Typed builder giảm lỗi cấu trúc, nhưng không tự động bảo vệ ứng dụng khỏi mọi đầu vào không hợp lệ. Hãy áp dụng các nguyên tắc sau:

- **Allowlist field:** không lấy tên field tùy ý từ request HTTP rồi đưa thẳng vào `.field(...)`. Ánh xạ lựa chọn của người dùng sang một tập field cố định trong code.
- **Kiểm tra giá trị:** giới hạn độ dài từ khóa, số lượng brand, khoảng giá, ngày bắt đầu/kết thúc và kích thước trang.
- **Bỏ qua tiêu chí rỗng đúng cách:** không tạo terms query từ danh sách rỗng hoặc range với cả hai cận null.
- **Bảo đảm filter phân quyền:** tenant ID, visibility và quyền đọc phải được thêm ở server side; không để client quyết định bỏ filter này.
- **Giới hạn query cost:** không cho người dùng tùy ý tạo wildcard đầu chuỗi, regexp phức tạp, fuzzy expansion lớn hoặc truy vấn trên mọi index.
- **Không log dữ liệu nhạy cảm:** query text có thể chứa thông tin cá nhân hoặc dữ liệu bí mật; log tên operation và metadata đã làm sạch khi có thể.
- **Phân biệt query với filter:** chỉ dùng query context cho điều kiện cần relevance; các điều kiện ràng buộc nghiệp vụ đặt trong filter.

Nếu cho phép người dùng chọn kiểu sắp xếp, hãy dùng enum và map sang field cố định:

```java
public enum ProductSort {
    NEWEST,
    PRICE_LOW_TO_HIGH,
    PRICE_HIGH_TO_LOW
}
```

Không truyền chuỗi sort tùy ý từ người dùng thành field path hoặc script. Ứng dụng nên quyết định mapping từ `ProductSort` sang `SortOptions`.

## 14. Lỗi thường gặp khi xây Query DSL bằng Java

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Compiler không tìm thấy setter hoặc variant | Dùng API từ phiên bản client khác | Đối chiếu Javadoc của đúng nhánh client và server |
| Query hợp lệ nhưng không có hit | Dùng `term` trên `text`, sai keyword hoặc analyzer | Kiểm tra mapping và dùng `match` hoặc `.keyword` phù hợp |
| Filter `should` không bắt buộc | Bool đã có `must`/`filter`, `minimum_should_match` mặc định bằng 0 | Đặt `minimumShouldMatch("1")` nếu OR là bắt buộc |
| Nested query không trả kết quả | Mapping field là `object` thay vì `nested`, hoặc sai path | Kiểm tra mapping và nested path |
| Builder ném lỗi sau build | Tái sử dụng builder đã được build | Tạo builder mới; chỉ tái sử dụng immutable query object |
| Query dynamic có điều kiện sai | Thêm điều kiện với null hoặc list rỗng | Validate criteria trước khi thêm clause |
| Kết quả thiếu tenant filter | Filter bảo mật nằm ở client hoặc bị bỏ qua | Thêm tenant scope ở server side, không phụ thuộc đầu vào caller |
| Query trả kết quả quá rộng | Bool `should` không có minimum match, hoặc không có filter bắt buộc | Viết lại logic bool và thêm điều kiện bắt buộc |
| Query chậm khi tải cao | Quá nhiều clause, wildcard/fuzzy, high-cardinality hoặc scoring không cần thiết | Đo Profile API, thu hẹp phạm vi và giảm chi phí query |

## 15. Bài thực hành

Một cửa hàng trực tuyến cần API tìm kiếm sản phẩm. Endpoint nhận từ khóa, danh mục, danh sách thương hiệu, khoảng giá, trạng thái tồn kho và thời gian tạo sản phẩm. Mục tiêu là xây dựng truy vấn có kiểu, có thể thêm/bỏ từng điều kiện theo request.

Hãy thực hiện các nhiệm vụ sau:

1. Tạo mapping `products` với `tenant_id`, `category` và `brand` kiểu `keyword`; `name` kiểu `text` kèm `name.keyword`; `price` kiểu `double`; `stock` kiểu `long`; `created_at` kiểu `date`.
2. Tạo `TermQuery`, `TermsQuery`, `MatchQuery`, `MultiMatchQuery`, `RangeQuery` và `ExistsQuery` cho các field tương ứng.
3. Ghép full-text query trong `must` và các điều kiện danh mục, thương hiệu, giá, tồn kho trong `filter`.
4. Thêm `must_not` để loại sản phẩm inactive.
5. Thêm nhóm `should` cho hai thương hiệu ưu tiên; thử cả trường hợp có và không có `minimumShouldMatch` để quan sát khác biệt.
6. Tạo `ProductSearchCriteria` với các trường tùy chọn và viết factory tạo `Query` từ criteria.
7. Thử criteria chỉ có từ khóa, chỉ có danh mục, có danh sách brand rỗng, có khoảng giá một cận và không có điều kiện nào.
8. Thêm validation để từ chối minPrice lớn hơn maxPrice, số brand vượt giới hạn hoặc ngày không hợp lệ.
9. Tạo nested mapping cho `offers`; tìm sản phẩm có một offer vừa đúng seller vừa có giá trong giới hạn.
10. Viết unit test kiểm tra số clause `must` và `filter`, đồng thời chạy Validate Query API và integration test trên dữ liệu mẫu.
11. Đảm bảo mọi truy vấn đều có tenant filter bắt buộc trong service; thử gửi request thiếu tenant để xác nhận ứng dụng từ chối hoặc lấy tenant từ security context.
12. So sánh request Query DSL với JSON mong đợi và đo thời gian truy vấn với các bộ lọc khác nhau.

**Câu hỏi tự kiểm tra**

1. `Query` là tagged union như thế nào và tại sao nó có nhiều biến thể?
2. Khác biệt giữa builder lambda và gọi builder rồi `build()` là gì?
3. Strongly typed trong Java API Client có đảm bảo field name tồn tại trong mapping không?
4. Khi nào dùng `term`, khi nào dùng `match`?
5. Tại sao `filter` phù hợp với category, brand và khoảng giá?
6. Bool query có bốn clause nào và mỗi clause có tác dụng gì?
7. Vì sao `should` có thể trở thành điều kiện tùy chọn khi bool đã có `filter`?
8. Khi nào phải đặt `minimumShouldMatch`?
9. Làm thế nào tạo terms query từ `List<String>`?
10. Vì sao phải bỏ qua list rỗng khi tạo điều kiện động?
11. Nested query giải quyết vấn đề gì với mảng object?
12. `withJson()` có thể hữu ích trong trường hợp nào và cần kiểm soát điều gì?
13. Validate Query API kiểm tra được gì và không chứng minh được điều gì?
14. Vì sao tenant filter phải được thêm ở server side?

## 16. Tài liệu tham khảo

- [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java) — tổng quan client, strongly typed requests/responses và tương thích phiên bản.
- [Getting started with the Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/getting-started) — cài đặt, Java version và truy vấn đầu tiên.
- [Searching for documents](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/searching) — xây query, kết hợp query con và tìm kiếm document.
- [Building API objects](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/building-objects) — builder, lambda và vòng đời builder.
- [Variant types](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/variant-types) — tagged union như `Query` và cách chọn biến thể.
- [Creating API objects from JSON data](https://www.elastic.co/docs/reference/elasticsearch/clients/java/api-conventions/loading-json) — dùng `withJson()` để nạp JSON vào builder có kiểu.
- [Boolean query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query) — ý nghĩa `must`, `filter`, `should`, `must_not` và `minimum_should_match`.
- [Term-level queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/term-level-queries) — term, terms, range, exists, prefix và wildcard.
- [Full-text queries](https://www.elastic.co/docs/reference/query-languages/query-dsl/full-text-queries) — match, multi_match và các truy vấn văn bản.
- [Nested query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-nested-query) — truy vấn các object được index bằng nested mapping.
- [Validate Query API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-indices-validate-query) — kiểm tra cú pháp và rewrite của query trên index.
- [FieldValue Javadoc, Java client 9.5.0](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/_types/FieldValue.html) — các biến thể giá trị scalar và cách tạo `FieldValue`.
- [RangeQuery Javadoc, Java client 9.5.0](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.5.0/co/elastic/clients/elasticsearch/_types/query_dsl/RangeQuery.html) — các biến thể range theo kiểu dữ liệu.
