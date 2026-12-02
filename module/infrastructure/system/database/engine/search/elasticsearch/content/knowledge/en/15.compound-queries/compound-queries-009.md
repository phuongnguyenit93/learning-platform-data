# Giới hạn độ phức tạp và ngăn truy vấn tốn tài nguyên từ đầu vào

Một API tìm kiếm thường nhận dữ liệu do người dùng nhập: từ khóa, danh sách bộ lọc, khoảng giá, ngày tháng, sắp xếp và số kết quả cần trả. Nếu ứng dụng chuyển nguyên đầu vào đó thành Query DSL mà không giới hạn, một request có thể tạo ra hàng nghìn mệnh đề, mở rộng wildcard trên nhiều term, chạy script trên tập document lớn hoặc sinh hàng chục nghìn aggregation bucket. Một truy vấn hợp lệ về cú pháp vẫn có thể làm tăng CPU, heap, I/O và độ trễ của cả cluster.

Bài học thuộc chương **Truy vấn kết hợp** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Mục tiêu là thiết kế một **ngân sách truy vấn (query budget)**, kiểm soát cấu trúc và giá trị đầu vào, giới hạn các thao tác tốn tài nguyên, đồng thời quan sát và xử lý request quá tải. Các ví dụ áp dụng cho Query DSL, full-text search, relevance scoring, aggregation, vector search và ứng dụng Java/Spring Data Elasticsearch.

Nguyên tắc xuyên suốt: **ứng dụng quyết định người dùng được phép tìm theo những trường và thao tác nào**. Không nên cho client gửi tùy ý toàn bộ Query DSL hoặc Query String rồi chuyển thẳng xuống Elasticsearch. Việc xác thực đầu vào, giới hạn phạm vi truy vấn và giới hạn tài nguyên phải được thực hiện ở cả tầng ứng dụng lẫn Elasticsearch.

## 1. Vì sao đầu vào tìm kiếm có thể gây quá tải?

Một request tìm kiếm có thể tốn tài nguyên theo nhiều cách khác nhau:

| Dạng đầu vào | Truy vấn có thể được tạo | Rủi ro |
| --- | --- | --- |
| Chuỗi rất dài | `match`, `query_string`, synonym expansion | Nhiều token, nhiều clause, tốn CPU phân tích và tìm kiếm |
| Danh sách ID rất lớn | `terms` query với hàng chục nghìn giá trị | Request lớn, rewrite và lookup tốn tài nguyên |
| Wildcard mở đầu bằng `*` | `*phone`, `*abc*` | Phải xét rất nhiều term, có thể tốn CPU |
| Regex phức tạp | `regexp` query với pattern rộng | Determinization/rewrite và term expansion đắt |
| Fuzzy search quá rộng | `fuzziness` cao, prefix dài hoặc expansion lớn | Sinh nhiều term ứng viên |
| Tìm trên mọi field | `multi_match` với `fields: ["*"]` hoặc field expansion | Nhiều field cùng tham gia query |
| Nhiều nested/join | `nested`, `has_child`, `has_parent` | Tốn công xử lý quan hệ và join |
| Script trên nhiều document | `script_score`, script query | CPU tăng theo số document ứng viên |
| Aggregation nhiều tầng | Nhiều `terms` bucket lồng nhau | Số bucket và bộ nhớ tăng theo tổ hợp |
| Deep pagination | `from` lớn cùng `size` lớn | Mỗi shard phải giữ nhiều hit trung gian |
| Sort/highlight trên nhiều field | Nhiều sort key, highlight field dài | Tăng công việc đọc, tính toán và response |

Không phải mọi truy vấn trong danh sách đều nguy hiểm trong mọi trường hợp. Chi phí phụ thuộc mapping, số document, số shard, cardinality, cache, phần cứng và cách query được thực thi. Mục tiêu là **nhận diện những cấu trúc có khả năng tăng chi phí nhanh**, sau đó giới hạn chúng theo nghiệp vụ.

### 1.1. Một query có thể khuếch đại chi phí qua nhiều lớp

~~~mermaid
flowchart TD
    A["Đầu vào người dùng"] --> B["API validation"]
    B --> C["Query builder"]
    C --> D["Query DSL"]
    D --> E["Parse / rewrite / expand"]
    E --> F["Shard execution"]
    F --> G["Merge hits và aggregation"]
    G --> H["Serialize response"]
    H --> I["Client"]
    E --> J["Wildcard / fuzzy / nhiều clause"]
    F --> K["CPU / heap / I/O / queue"]
    G --> L["Buckets / deep pagination"]
    H --> M["Payload quá lớn"]
~~~

Giới hạn chỉ ở một tầng không đủ. Ví dụ, API giới hạn body còn 20 KB nhưng vẫn cho phép người dùng gửi một wildcard rộng; body nhỏ vẫn có thể tạo truy vấn đắt. Ngược lại, một query rẻ nhưng trả hàng chục nghìn hit và field lớn vẫn có thể gây áp lực mạng và bộ nhớ.

## 2. Thiết kế query budget trước khi xây Query DSL

**Query budget** là tập giới hạn mà một request phải tuân thủ trước khi được gửi đến Elasticsearch. Ngân sách cần dựa trên trải nghiệm sản phẩm và tải hệ thống, không nên chọn số tùy tiện.

Một ngân sách tìm kiếm có thể gồm:

| Hạng mục | Giới hạn cần định nghĩa | Ví dụ cách áp dụng |
| --- | --- | --- |
| Độ dài từ khóa | Số ký tự và số token tối đa | Tối đa 200 ký tự và 20 token sau chuẩn hóa |
| Field được tìm | Danh sách field cho phép | Chỉ `name`, `description`, `brand` |
| Filter | Số lượng và loại filter | Tối đa 10 filter, field phải thuộc allowlist |
| Terms list | Số phần tử trong một danh sách | Tối đa 500 ID hoặc category |
| Kết quả | `size` tối đa | Tối đa 100 hit cho API tương tác |
| Pagination | Độ sâu tối đa | Dùng `search_after` cho danh sách dài |
| Sort | Field và hướng sort được phép | `price`, `created_at`, `_score` |
| Aggregations | Số aggregation, bucket và độ sâu | Chỉ cho facet đã định nghĩa |
| Fuzzy/wildcard/regex | Có cho phép không, và giới hạn tham số | Tắt mặc định hoặc chỉ cho một số field |
| Thời gian | Deadline của API và Elasticsearch | Timeout theo SLA endpoint |
| Đồng thời | Request đang chạy trên mỗi user/tenant | Semaphore hoặc rate limit |
| Response | Dung lượng và field được trả | Source filtering, giới hạn highlight |

### 2.1. Giới hạn theo use case, không theo một con số toàn cục

Một trang autocomplete có thể cần:

- Query ngắn, debounce ở UI.
- Một hoặc hai field tìm kiếm.
- Kết quả tối đa 10–20 mục.
- Không aggregation hoặc chỉ một aggregation nhỏ.
- Timeout ngắn.

Một trang báo cáo quản trị có thể cần:

- Khoảng thời gian rộng hơn.
- Aggregation theo ngày và category.
- Không trả hàng nghìn document.
- Timeout dài hơn nhưng concurrency thấp hơn.

Hai use case không nên dùng chung một query budget. Hãy phân loại endpoint theo **mức độ tương tác, độ ưu tiên, kích thước dữ liệu và deadline**.

### 2.2. Từ chối đầu vào sai trước khi gửi request

Ví dụ:

- Từ khóa rỗng hoặc chỉ có dấu phân cách: yêu cầu nhập lại.
- `size = -1` hoặc `size = 1000000`: từ chối hoặc chuẩn hóa về giới hạn đã công bố.
- `price_min > price_max`: lỗi validation nghiệp vụ.
- Sort field không nằm trong allowlist: từ chối.
- Wildcard/regex vượt chính sách: từ chối hoặc yêu cầu một chế độ tìm kiếm khác.
- Danh sách ID vượt giới hạn: chia batch có kiểm soát hoặc yêu cầu thu hẹp.

Không nên âm thầm sửa mọi đầu vào sai theo cách làm thay đổi ý nghĩa tìm kiếm. Với giới hạn có thể chuẩn hóa an toàn như `size`, API có thể clamp và trả metadata cho client biết giới hạn áp dụng; với điều kiện nghiệp vụ sai, nên trả lỗi validation rõ ràng.

## 3. Không chuyển nguyên Query DSL do client gửi

Một thiết kế dễ gặp nhưng rủi ro:

~~~text
Client gửi JSON query bất kỳ
       |
       v
API nhận body
       |
       v
Chuyển thẳng body thành Elasticsearch request
~~~

Nếu client được quyền tự khai báo:

- Query type (`wildcard`, `regexp`, `script_score`, `nested`, ...).
- Tên field bất kỳ.
- Số lượng clause không giới hạn.
- `size`, `from`, `aggs`, `highlight`, `sort` không giới hạn.
- Script hoặc truy vấn query-string có cú pháp tùy ý.

thì API đã trao gần như toàn bộ quyền quyết định chi phí truy vấn cho client.

Thiết kế tốt hơn:

~~~mermaid
flowchart TD
    A["Request DTO có cấu trúc"] --> B["Xác thực kiểu và giá trị"]
    B --> C["Kiểm tra allowlist field / operator"]
    C --> D["Áp query budget"]
    D --> E["Server-side query builder"]
    E --> F["Query DSL đã kiểm soát"]
    F --> G["Elasticsearch"]
    B -->|Không hợp lệ| H["400 Validation Error"]
    C -->|Không được phép| H
    D -->|Vượt ngân sách| I["413 / 422 / 429 theo chính sách API"]
~~~

Client chỉ gửi các giá trị nghiệp vụ như `keyword`, `category`, `priceRange`, `sort`, `pageToken`; server tự xây dựng cấu trúc DSL. Tên field và operator được lấy từ danh sách cho phép trong mã ứng dụng.

### 3.1. Allowlist quan trọng hơn blacklist

Blacklist kiểu “cấm `script` và `regexp`” dễ bỏ sót query type mới hoặc một đường vòng tương đương. Allowlist xác định rõ API hỗ trợ:

| Thành phần | Ví dụ allowlist |
| --- | --- |
| Search fields | `name`, `description`, `brand` |
| Filter fields | `category`, `status`, `price`, `created_at`, `in_stock` |
| Operators | `match`, `term`, `terms`, `range` theo từng field |
| Sort | `price asc/desc`, `created_at desc`, `_score desc` |
| Aggregations | `categories`, `brands`, `price_ranges` đã định nghĩa |
| Page size | 10, 20, 50, tối đa 100 |

Không phải field nào cũng được dùng với mọi operator. Ví dụ `match` phù hợp với `text`; `term` phù hợp với `keyword`, boolean hoặc numeric khi cần exact value; `range` chỉ dùng trên kiểu hỗ trợ range và đúng ngữ nghĩa.

### 3.2. Tên field không phải giá trị thông thường

Không thể bảo vệ field bằng cách chỉ escape giá trị. Field name, sort direction, aggregation type và query operator là **cấu trúc DSL**. Hãy ánh xạ chúng từ enum/allowlist:

~~~java
enum ProductSort {
    PRICE_ASC,
    PRICE_DESC,
    NEWEST,
    RELEVANCE
}
~~~

Sau đó server chuyển enum sang field/hướng sort cố định. Không nối chuỗi tên field lấy từ request vào query JSON.

## 4. Giới hạn các query có khả năng tốn tài nguyên

Elasticsearch có cluster setting:

~~~http
GET /_cluster/settings?include_defaults=true&filter_path=*.search.allow_expensive_queries
~~~

`search.allow_expensive_queries` kiểm soát việc có cho thực thi những query được Elasticsearch phân loại là expensive hay không. Có thể đặt setting trong môi trường thử nghiệm:

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "search.allow_expensive_queries": false
  }
}
~~~

Đây là setting ở phạm vi cluster và có thể ảnh hưởng nhiều ứng dụng đang dùng cluster. **Chỉ thử trong môi trường lab hoặc sau khi đánh giá toàn bộ workload**, vì một số truy vấn hiện có có thể bị từ chối. Khôi phục theo chính sách vận hành sau thử nghiệm:

~~~http
PUT /_cluster/settings
Content-Type: application/json

{
  "persistent": {
    "search.allow_expensive_queries": null
  }
}
~~~

Setting này không thay thế validation ở API và cũng không chặn mọi truy vấn tốn tài nguyên. Danh sách query bị ảnh hưởng phụ thuộc kiểu query, mapping và phiên bản Elasticsearch; cần kiểm tra tài liệu của phiên bản đang triển khai.

### 4.1. Wildcard và regexp

Wildcard query cho phép pattern:

~~~json
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "*phone*"
      }
    }
  }
}
~~~

Pattern bắt đầu bằng `*` hoặc `?` có thể cần xét lượng term lớn. Regex có thể còn phức tạp hơn:

~~~json
{
  "query": {
    "regexp": {
      "sku": {
        "value": ".*phone.*"
      }
    }
  }
}
~~~

Khuyến nghị:

- Không cho phép wildcard/regexp tùy ý trên endpoint tìm kiếm thông thường.
- Không cho phép leading wildcard nếu use case không thực sự cần.
- Giới hạn độ dài pattern và số lần gọi.
- Chỉ cho phép trên field đã thiết kế phù hợp; benchmark với dữ liệu có cardinality thực tế.
- Cân nhắc `prefix`, `index_prefixes`, `search_as_you_type` hoặc field `wildcard` tùy use case.
- Dùng `search.allow_expensive_queries` như hàng rào bổ sung, không làm lớp bảo vệ duy nhất.

`wildcard` field type được thiết kế cho một số workload tìm pattern trên chuỗi máy sinh dài; nó không làm mọi pattern trở thành miễn phí. Cần thử đúng query, mapping và phiên bản.

### 4.2. Prefix query và autocomplete

Prefix query:

~~~json
{
  "query": {
    "prefix": {
      "name": {
        "value": "blue"
      }
    }
  }
}
~~~

Prefix trên một field `text`/`keyword` có thể phải mở rộng qua nhiều term. Nếu nghiệp vụ là autocomplete, hãy cân nhắc:

- Mapping `search_as_you_type`.
- Edge n-gram với `min_gram`/`max_gram` được kiểm soát.
- `index_prefixes` cho field text khi phù hợp.
- Completion suggester cho danh sách gợi ý đã chuẩn bị.

Không gửi prefix query cho chuỗi rỗng. Prefix rỗng có thể tương đương việc khớp gần như mọi term và tạo tải rất lớn.

### 4.3. Fuzzy query

Fuzzy search hữu ích để chịu lỗi chính tả:

~~~json
{
  "query": {
    "fuzzy": {
      "name": {
        "value": "bluetooh",
        "fuzziness": "AUTO",
        "prefix_length": 2,
        "max_expansions": 25
      }
    }
  }
}
~~~

Chi phí có thể tăng theo số term ứng viên và cấu hình expansion. Hãy:

- Chỉ bật trên field text phù hợp.
- Dùng `AUTO` hoặc khoảng edit distance thấp theo ngôn ngữ và UX.
- Đặt `prefix_length` và `max_expansions` có giới hạn.
- Không bật fuzzy đồng loạt trên hàng chục field trong mỗi request.
- Không chạy fuzzy khi từ khóa quá ngắn.

Fuzzy query không phải công cụ semantic search; nó xử lý sai khác ký tự theo edit distance. Đừng dùng nó để thay synonym hoặc vector search.

### 4.4. Query string và simple query string

`query_string` hỗ trợ cú pháp phong phú như AND/OR, ngoặc, wildcard, field scope và các toán tử khác. Điều này hữu ích cho công cụ tìm kiếm nâng cao nhưng tạo thêm bề mặt đầu vào cần kiểm soát.

~~~json
{
  "query": {
    "query_string": {
      "query": "name:(bluetooth AND headset) AND price:[100000 TO 2000000]",
      "default_field": "name"
    }
  }
}
~~~

`simple_query_string` có cú pháp dễ chịu hơn và bỏ qua một số lỗi cú pháp thay vì ném lỗi như `query_string`:

~~~json
{
  "query": {
    "simple_query_string": {
      "query": "bluetooth +headset -wired",
      "fields": ["name", "description"],
      "default_operator": "and"
    }
  }
}
~~~

Dù tên là “simple”, query vẫn có thể tạo nhiều term/clause và mở rộng trên nhiều field. Nếu sản phẩm chỉ cần ô tìm kiếm đơn giản, `match`/`multi_match` do server xây dựng thường dễ giới hạn hơn. Nếu cung cấp cú pháp nâng cao, cần giới hạn độ dài, field, operator, số token và timeout; không cho phép người dùng chỉ định field tùy ý.

### 4.5. Multi-match trên nhiều field

`multi_match` tiện để tìm một chuỗi trên nhiều field, nhưng số field càng lớn thì query càng phức tạp:

~~~json
{
  "query": {
    "multi_match": {
      "query": "bluetooth headset",
      "fields": ["name^3", "brand", "description"]
    }
  }
}
~~~

Tránh `fields: ["*"]` cho endpoint công khai. Mapping thay đổi có thể làm số field tham gia truy vấn tăng mà không cần thay đổi code client. Hãy dùng danh sách field tường minh và kiểm thử khi thêm multi-field.

## 5. Giới hạn số lượng clause và danh sách terms

Query DSL cho phép kết hợp nhiều clause qua `bool`, `terms`, `multi_match`, synonym và query rewrite. Nếu số clause tăng lớn, chi phí parse, rewrite và thực thi cũng tăng.

### 5.1. Bool clause

Ví dụ một query do client tạo có hàng nghìn `should`:

~~~json
{
  "query": {
    "bool": {
      "should": [
        { "term": { "tag": "tag-0001" } },
        { "term": { "tag": "tag-0002" } },
        { "term": { "tag": "tag-0003" } }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

Với vài giá trị, cấu trúc này có thể hợp lý; với hàng nghìn hoặc hàng chục nghìn giá trị, nên cân nhắc `terms` query hoặc thiết kế lại API. Dù vậy, `terms` cũng có giới hạn riêng và không phải cách để bỏ qua query budget.

Trong các phiên bản Elasticsearch hiện đại, giới hạn Boolean clause được xác định động dựa trên tài nguyên node và số search thread; setting cũ `indices.query.bool.max_clause_count` đã thay đổi/deprecated hoặc không còn tác dụng theo phiên bản. **Không dựa vào việc tăng một setting cũ để chấp nhận hàng nghìn clause.** Kiểm tra tài liệu đúng phiên bản và giữ số clause ở mức ứng dụng có thể dự đoán.

### 5.2. Terms query và index.max_terms_count

Khi cần so khớp một trong nhiều giá trị, dùng `terms`:

~~~json
{
  "query": {
    "terms": {
      "category": ["audio", "accessory", "gaming"]
    }
  }
}
~~~

Số lượng giá trị trong một `terms` query có giới hạn bởi setting `index.max_terms_count` của index. Mặc định thường gặp là 65.536 giá trị, nhưng hãy xác minh trên phiên bản và cấu hình đang dùng:

~~~http
GET /products/_settings?include_defaults=true&filter_path=*.settings.index.max_terms_count,*.defaults.index.max_terms_count
~~~

Không nên nâng giới hạn lên rất cao chỉ để nhận mọi danh sách từ client. Hãy đặt giới hạn API thấp hơn theo use case; nếu cần truy vấn tập ID lớn, cân nhắc chia batch hoặc dùng thiết kế dữ liệu khác. `terms lookup` có thể lấy danh sách terms từ một document nhưng vẫn cần kiểm soát kích thước danh sách và chi phí.

### 5.3. Synonym và expansion

Một từ khóa có thể được mở rộng thành nhiều lựa chọn qua synonym, multi-term query hoặc fuzzy expansion. Nếu một query có 20 token và mỗi token được mở rộng thành nhiều biến thể, số đường truy vấn có thể tăng đáng kể.

Để kiểm soát:

- Quản lý synonym dictionary và review rule trước khi phát hành.
- Tránh synonym quá rộng hoặc chuỗi synonym đệ quy khó kiểm soát.
- Dùng Analyze API để quan sát token graph.
- Đo query sau khi cập nhật synonym.
- Giới hạn số field và loại query được kết hợp với synonym.

## 6. Giới hạn kết quả, pagination và response

Ngay cả khi query execution không quá đắt, trả quá nhiều kết quả cũng có thể làm request chậm và tốn bộ nhớ.

### 6.1. Giới hạn size và max_result_window

Một truy vấn như:

~~~json
{
  "from": 0,
  "size": 100000
}
~~~

có thể bị từ chối do giới hạn `index.max_result_window`. Giá trị mặc định thường gặp của `max_result_window` là 10.000, nhưng cần kiểm tra setting của index:

~~~http
GET /products/_settings?include_defaults=true&filter_path=*.settings.index.max_result_window
~~~

Không tăng `max_result_window` chỉ để hỗ trợ deep pagination. Với `from` lớn, mỗi shard cần giữ các hit trung gian cho các trang trước và trang hiện tại, rồi coordinating node phải merge kết quả.

### 6.2. Dùng search_after cho pagination sâu

Với trang dữ liệu lớn, cân nhắc `search_after` cùng sort ổn định và **Point in Time (PIT)**:

~~~http
POST /products/_pit?keep_alive=1m
~~~

Sau khi nhận PIT ID:

~~~http
POST /_search
Content-Type: application/json

{
  "size": 50,
  "pit": {
    "id": "<PIT_ID>",
    "keep_alive": "1m"
  },
  "sort": [
    { "created_at": "desc" },
    { "_shard_doc": "asc" }
  ],
  "query": {
    "term": {
      "status": "active"
    }
  }
}
~~~

Lấy `sort` values của hit cuối trang hiện tại và gửi vào `search_after` ở request tiếp theo:

~~~json
{
  "search_after": [
    "2026-11-29T10:00:00Z",
    12345
  ]
}
~~~

Đây là ví dụ khung; giá trị sort thực tế phải lấy nguyên từ hit cuối cùng. PIT giữ một view dữ liệu ổn định trong thời gian mở; cần đóng PIT khi hoàn tất:

~~~http
DELETE /_pit
Content-Type: application/json

{
  "id": "<PIT_ID>"
}
~~~

PIT có chi phí giữ context/segment; đặt `keep_alive` vừa đủ và không mở PIT không giới hạn. Với endpoint tương tác, giới hạn số trang hoặc thời gian tồn tại token phân trang.

### 6.3. Giới hạn total hits

Nếu giao diện chỉ cần biết “có hơn 10.000 kết quả hay không”, không nhất thiết phải đếm chính xác toàn bộ hit:

~~~json
{
  "track_total_hits": 10000,
  "size": 20,
  "query": {
    "match": {
      "name": "bluetooth"
    }
  }
}
~~~

`track_total_hits` có thể dùng `false` hoặc một ngưỡng số để giới hạn công việc đếm chính xác. Response có thể biểu thị total là quan hệ `eq` hoặc `gte`. Giao diện cần diễn giải đúng rằng số lượng là chính xác hay chỉ là cận dưới.

### 6.4. Giới hạn _source và highlight

Không trả toàn bộ document nếu UI chỉ cần vài field:

~~~json
{
  "_source": ["id", "name", "price", "thumbnail"],
  "size": 20,
  "query": {
    "match": {
      "name": "bluetooth"
    }
  }
}
~~~

Highlight cũng cần giới hạn field, fragment và số fragment:

~~~json
{
  "highlight": {
    "fields": {
      "description": {
        "fragment_size": 120,
        "number_of_fragments": 1
      }
    }
  }
}
~~~

Không cho client yêu cầu highlight mọi field hoặc trả fragment rất dài. Highlight trên field lớn hoặc nhiều hit có thể tăng chi phí xử lý và response.

## 7. Giới hạn aggregation và bucket

Aggregation có thể tạo ra lượng kết quả rất lớn, đặc biệt khi lồng nhiều `terms` aggregation có cardinality cao.

Ví dụ:

~~~json
{
  "size": 0,
  "aggs": {
    "brands": {
      "terms": {
        "field": "brand",
        "size": 100
      },
      "aggs": {
        "categories": {
          "terms": {
            "field": "category",
            "size": 100
          }
        }
      }
    }
  }
}
~~~

Với 100 brand và tối đa 100 category mỗi brand, số bucket có thể tăng theo tích số lượng ở từng tầng (cộng các bucket cha và bucket khác). Thêm nhiều tầng có thể làm tăng mạnh bộ nhớ và thời gian reduce.

### 7.1. search.max_buckets

`search.max_buckets` giới hạn tổng số bucket aggregation trong một response. Giá trị mặc định thường gặp là 65.536, nhưng phải kiểm tra theo phiên bản:

~~~http
GET /_cluster/settings?include_defaults=true&filter_path=*.search.max_buckets
~~~

Không nâng giới hạn chỉ để query lồng sâu chạy được. Hãy giảm `size` từng aggregation, chọn field cardinality phù hợp, dùng composite aggregation cho việc duyệt bucket lớn theo trang, hoặc tạo báo cáo tổng hợp trước.

### 7.2. Composite aggregation cho bucket lớn

Nếu cần duyệt qua nhiều nhóm, composite aggregation cho phép phân trang bucket bằng `after` key:

~~~http
GET /products/_search
Content-Type: application/json

{
  "size": 0,
  "aggs": {
    "by_brand_category": {
      "composite": {
        "size": 100,
        "sources": [
          { "brand": { "terms": { "field": "brand" } } },
          { "category": { "terms": { "field": "category" } } }
        ]
      }
    }
  }
}
~~~

Nếu response có `after_key`, truyền nó vào `after` của request tiếp theo. Composite aggregation hữu ích để duyệt nhiều bucket theo trang, nhưng vẫn cần giới hạn kích thước mỗi trang và số request.

### 7.3. Không cho phép aggregation tùy ý

Với API tìm kiếm sản phẩm, thường chỉ cần một số facet như category, brand, price range. Server nên xây aggregation cố định hoặc lấy cấu hình từ allowlist. Tránh để client tự chọn hàng trăm field hoặc tạo cây aggregation lồng nhau tùy ý.

## 8. Nested, join, script và vector search

Một số query type có chi phí phụ thuộc cấu trúc dữ liệu và số document ứng viên.

### 8.1. Nested query

`nested` query tìm trên nested documents và cần kết hợp kết quả nested với parent document. Nếu một document có nhiều nested object, mỗi object đều góp thêm công việc lập chỉ mục và truy vấn.

Giới hạn:

- Chỉ dùng nested khi cần bảo toàn quan hệ giữa các phần tử trong mảng object.
- Hạn chế độ sâu nested và số nested object trên mỗi document theo mapping settings.
- Filter candidate set trước khi chạy các nested query phức tạp.
- Không cho client tự tạo nested path tùy ý.

### 8.2. Join field và has_child/has_parent

Quan hệ parent/child trong Elasticsearch có thể yêu cầu join qua các document liên quan trong cùng index. Các query như `has_child` và `has_parent` có thể đắt, đặc biệt khi số child lớn hoặc dữ liệu phân bố rộng.

Nếu use case chủ yếu là đọc cùng nhau, cân nhắc denormalize dữ liệu vào document hoặc cập nhật bản sao có kiểm soát. Không dùng join chỉ vì dữ liệu nguồn vốn là quan hệ SQL.

### 8.3. Script query và script_score

Script cho phép tính toán linh hoạt nhưng có thể chạy trên nhiều document:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "name": "bluetooth"
        }
      },
      "script": {
        "source": "doc.containsKey('popularity') && doc['popularity'].size() != 0 ? doc['popularity'].value * params.weight : 0.0",
        "params": {
          "weight": 0.1
        }
      }
    }
  }
}
~~~

Hãy thu hẹp tập ứng viên bằng query/filter trước khi tính script. Dùng script đã lưu hoặc script source được kiểm soát, truyền giá trị qua `params`, không cho client gửi mã script. Kiểm tra field có tồn tại và xử lý missing value để tránh lỗi runtime.

### 8.4. Vector search và hybrid search

Vector search có thể tốn tài nguyên theo số vector, số chiều, cấu trúc ANN và số candidate. Với `knn`, kiểm soát:

- `k` và `num_candidates` theo use case.
- Số vector và kích thước dimension.
- Filter trước/trong kNN theo khả năng của phiên bản.
- Số shard, replica và concurrency.
- Kích thước embedding và thời gian inference nếu ứng dụng gọi model.

Không cho client đặt `k` hoặc `num_candidates` tùy ý với giá trị rất lớn. Với hybrid search, giới hạn cả phần lexical query lẫn vector query; nếu dùng reranker/script score, giới hạn số candidate đưa vào bước rerank.

## 9. Timeout, partial results và giới hạn tải đồng thời

### 9.1. Search timeout

Search API hỗ trợ tham số `timeout`:

~~~http
GET /products/_search?timeout=2s
Content-Type: application/json

{
  "size": 20,
  "query": {
    "match": {
      "name": "bluetooth"
    }
  }
}
~~~

Timeout giúp giới hạn thời gian chờ ở tầng search, nhưng cần hiểu:

- Nó không phải một hard real-time guarantee chính xác đến từng millisecond.
- Elasticsearch có thể trả kết quả partial và đánh dấu `timed_out: true` tùy `allow_partial_search_results`.
- Client cần kiểm tra cờ `timed_out`, `_shards.failed` và trạng thái response.
- Timeout không thay thế rate limiting, concurrency control hoặc query budget.

Nếu API cần kết quả đầy đủ, hãy quyết định rõ cách xử lý partial result: trả lỗi retryable, trả trạng thái không đầy đủ, hay chấp nhận theo use case. Không hiển thị partial aggregation như số liệu chính xác nếu không cảnh báo.

### 9.2. Rate limit và concurrency ở tầng ứng dụng

Giới hạn tốc độ theo:

- Người dùng hoặc API key.
- Tenant.
- Endpoint/search profile.
- Mức độ đắt của query.
- Tổng concurrency của service.

Một request nhẹ có thể được phép chạy nhiều hơn một request aggregation lớn. Có thể dùng token bucket, leaky bucket hoặc semaphore theo nhóm endpoint. Khi vượt ngưỡng, trả HTTP 429 từ API gateway/service với thông tin retry phù hợp.

Không để một tenant gửi số lượng request không giới hạn chỉ vì từng request riêng lẻ hợp lệ.

### 9.3. Circuit breaker và backpressure

Khi Elasticsearch quá tải hoặc queue tăng, service nên giảm tốc độ nhận việc:

1. Đặt giới hạn số request search đồng thời.
2. Dùng timeout và cancellation ở client.
3. Khi nhận 429/503, áp dụng backoff và jitter; không retry nóng.
4. Ưu tiên endpoint tương tác quan trọng hơn batch/reporting khi hệ thống cần bảo vệ.
5. Dùng circuit breaker để tạm ngừng gọi dependency khi lỗi liên tục, sau đó thử phục hồi có kiểm soát.

Circuit breaker không phải cách bỏ qua kết quả lỗi. API phải trả trạng thái rõ ràng để caller biết tìm kiếm tạm thời không khả dụng.

## 10. Lab: xây API tìm kiếm có query budget

Ta tạo index lab cho sản phẩm:

~~~http
PUT /products-query-guard-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "status": { "type": "keyword" },
      "created_at": { "type": "date" },
      "in_stock": { "type": "boolean" }
    }
  }
}
~~~

Thêm dữ liệu:

~~~http
POST /products-query-guard-lab/_bulk?refresh=wait_for
Content-Type: application/x-ndjson

{"index":{"_id":"p-1"}}
{"product_id":"p-1","name":"Tai nghe Bluetooth chống ồn","brand":"acme","category":"audio","price":1290000,"status":"active","created_at":"2026-11-29T09:00:00Z","in_stock":true}
{"index":{"_id":"p-2"}}
{"product_id":"p-2","name":"Bàn phím không dây","brand":"other","category":"accessory","price":890000,"status":"active","created_at":"2026-11-28T09:00:00Z","in_stock":true}
{"index":{"_id":"p-3"}}
{"product_id":"p-3","name":"Loa Bluetooth mini","brand":"acme","category":"audio","price":590000,"status":"active","created_at":"2026-11-27T09:00:00Z","in_stock":false}
~~~

### Bước 1. Định nghĩa request DTO ở tầng ứng dụng

Ví dụ JSON mà API cho phép nhận:

~~~json
{
  "keyword": "bluetooth",
  "categories": ["audio"],
  "minPrice": 500000,
  "maxPrice": 2000000,
  "inStock": true,
  "sort": "PRICE_ASC",
  "pageSize": 20
}
~~~

API **không nhận** một object `query` tùy ý. Server sẽ kiểm tra:

| Field | Validation |
| --- | --- |
| `keyword` | Không quá 200 ký tự; tối đa 20 token sau chuẩn hóa; không rỗng |
| `categories` | Tối đa 20 phần tử; mỗi phần tử thuộc category hợp lệ |
| `minPrice`, `maxPrice` | Không âm; min không lớn hơn max |
| `inStock` | Boolean |
| `sort` | Enum `PRICE_ASC`, `PRICE_DESC`, `NEWEST`, `RELEVANCE` |
| `pageSize` | Mặc định 20, tối đa 100 |

### Bước 2. Server tạo Query DSL đã kiểm soát

~~~http
GET /products-query-guard-lab/_search
Content-Type: application/json

{
  "size": 20,
  "track_total_hits": 10000,
  "_source": [
    "product_id",
    "name",
    "brand",
    "category",
    "price",
    "created_at",
    "in_stock"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": {
              "query": "bluetooth",
              "operator": "and"
            }
          }
        }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "terms": { "category": ["audio"] } },
        { "range": { "price": { "gte": 500000, "lte": 2000000 } } },
        { "term": { "in_stock": true } }
      ]
    }
  },
  "sort": [
    { "price": "asc" },
    { "product_id": "asc" }
  ]
}
~~~

Query chỉ dùng field và operator đã được server cho phép. `size`, `track_total_hits`, source fields và sort cũng do server kiểm soát. Trong ứng dụng thật, không hardcode một giá trị filter như `audio`; server lấy giá trị đã validate từ request và serialize an toàn.

### Bước 3. Thử các đầu vào cần bị từ chối

| Đầu vào | Lý do từ chối hoặc chuẩn hóa |
| --- | --- |
| `pageSize = 100000` | Vượt giới hạn kết quả |
| `sort = "_script"` | Sort field không nằm trong allowlist |
| `categories` có 50.000 giá trị | Vượt terms-list budget |
| `keyword` dài 50.000 ký tự | Vượt giới hạn độ dài |
| Client gửi `script_score` | Query type không được API cho phép |
| Client gửi `query: {"wildcard": ...}` | API không nhận Query DSL tùy ý |
| `minPrice = 2000000`, `maxPrice = 500000` | Khoảng giá không hợp lệ |

### Bước 4. Thử expensive query control trong lab

Kiểm tra setting:

~~~http
GET /_cluster/settings?include_defaults=true&filter_path=*.search.allow_expensive_queries
~~~

Trong cluster lab riêng, có thể tạm đặt `search.allow_expensive_queries` thành `false` rồi thử các loại query được phiên bản hiện tại xem là expensive. Ghi nhận lỗi và kiểm tra query nào vẫn chạy. Sau bài thực hành, khôi phục setting về giá trị kế thừa bằng `null` nếu trước đó setting persistent chưa được cấu hình riêng.

Không thực hiện thay đổi cluster-wide trên môi trường production chỉ để thử nghiệm bài học.

### Bước 5. Kiểm tra bucket và pagination budget

Thử aggregation facet có giới hạn:

~~~http
GET /products-query-guard-lab/_search
Content-Type: application/json

{
  "size": 0,
  "query": {
    "term": {
      "status": "active"
    }
  },
  "aggs": {
    "categories": {
      "terms": {
        "field": "category",
        "size": 20
      }
    },
    "brands": {
      "terms": {
        "field": "brand",
        "size": 20
      }
    }
  }
}
~~~

Đây là hai aggregation độc lập có số bucket bị giới hạn. Nếu lồng `terms` theo nhiều field, hãy tính tổng số bucket dự kiến và kiểm tra `search.max_buckets`.

Thử deep pagination bằng `from` lớn để thấy giới hạn `max_result_window`; sau đó thiết kế `search_after` với sort ổn định và PIT cho luồng phân trang dài.

## 11. Ví dụ Java: validate request và xây query bằng allowlist

Một DTO request có thể được xác thực trước khi gọi Elasticsearch:

~~~java
public record ProductSearchRequest(
    String keyword,
    List<String> categories,
    Long minPrice,
    Long maxPrice,
    Boolean inStock,
    ProductSort sort,
    Integer pageSize
) {}

public enum ProductSort {
    PRICE_ASC,
    PRICE_DESC,
    NEWEST,
    RELEVANCE
}
~~~

Ví dụ validation ở tầng service:

~~~java
void validate(ProductSearchRequest request) {
    if (request.keyword() == null || request.keyword().isBlank()) {
        throw new IllegalArgumentException("keyword is required");
    }
    if (request.keyword().length() > 200) {
        throw new IllegalArgumentException("keyword is too long");
    }
    if (request.categories() != null && request.categories().size() > 20) {
        throw new IllegalArgumentException("too many categories");
    }
    if (request.minPrice() != null && request.minPrice() < 0) {
        throw new IllegalArgumentException("minPrice must be non-negative");
    }
    if (request.maxPrice() != null && request.maxPrice() < 0) {
        throw new IllegalArgumentException("maxPrice must be non-negative");
    }
    if (request.minPrice() != null && request.maxPrice() != null
            && request.minPrice() > request.maxPrice()) {
        throw new IllegalArgumentException("invalid price range");
    }
    if (request.pageSize() != null
            && (request.pageSize() < 1 || request.pageSize() > 100)) {
        throw new IllegalArgumentException("pageSize must be between 1 and 100");
    }
}
~~~

Trong mã production, nên dùng Bean Validation hoặc validator riêng để chuẩn hóa lỗi trả về. Cần giới hạn **số token** sau khi phân tích keyword, không chỉ số ký tự; một chuỗi ngắn vẫn có thể tạo nhiều token qua tokenizer/synonym.

Chuyển enum sort thành DSL cố định:

~~~java
switch (request.sort()) {
    case PRICE_ASC -> sortBy("price", SortOrder.Asc);
    case PRICE_DESC -> sortBy("price", SortOrder.Desc);
    case NEWEST -> sortBy("created_at", SortOrder.Desc);
    case RELEVANCE -> sortByScoreDescending();
}
~~~

`sortBy` ở đây là hàm minh họa của lớp query builder ứng dụng. Ý nghĩa quan trọng là **client không thể chọn tùy ý tên field hoặc script sort**.

Với Java API Client hoặc Spring Data Elasticsearch:

- Xây Query DSL từ DTO đã validate.
- Dùng typed builder và truyền giá trị qua API, không nối JSON bằng chuỗi.
- Chỉ dùng field names trong allowlist.
- Giới hạn `size`, `track_total_hits`, aggregation và highlight.
- Đặt timeout ở client và Search API phù hợp với deadline endpoint.
- Ghi metric về query profile, lỗi và độ trễ mà không log dữ liệu nhạy cảm.

## 12. Quan sát query tốn tài nguyên

Không thể kiểm soát tốt nếu không biết request nào đang gây tải.

### 12.1. Slow log

Elasticsearch hỗ trợ search slow log theo shard. Có thể cấu hình ngưỡng theo query phase/fetch phase trên index settings phù hợp phiên bản. Slow log giúp tìm:

- Query chạy lâu.
- Index/shard có độ trễ bất thường.
- Endpoint hoặc kiểu query lặp lại gây tải.
- Query có aggregation hoặc sort tốn thời gian.

Không đặt ngưỡng quá thấp trong production vì log volume có thể tăng mạnh. Kết hợp log với request ID, tenant ID đã pseudonymize và tên endpoint; không ghi raw query chứa PII/secret.

### 12.2. Profile API

Profile API cho thấy thời gian thực thi các thành phần query:

~~~http
GET /products-query-guard-lab/_search
Content-Type: application/json

{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "bluetooth" } }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

Profile có overhead và response chi tiết lớn; dùng cho chẩn đoán có chọn lọc, không bật mặc định cho mọi request.

### 12.3. Cluster và thread pool

Một số API:

~~~http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/thread_pool/search?v
GET /_nodes/stats/jvm,thread_pool,indices,breaker
GET /_cat/indices?v
~~~

Quan sát:

- Search thread pool queue/rejected.
- CPU, heap, garbage collection và memory pressure.
- Circuit breaker trips.
- Search latency, indexing/merge và disk I/O.
- Shard count, shard size và phân bố tải.

Một request đắt có thể làm tăng queue trên nhiều node; cần tìm tương quan giữa endpoint, query class và thời điểm tải tăng.

### 12.4. Log ở tầng ứng dụng

Mỗi request nên có metadata quan sát:

- Request ID/correlation ID.
- Endpoint và search profile.
- Số ký tự/số token của keyword.
- Số filter, số terms, page size và số aggregation.
- Thời gian build query, thời gian Elasticsearch xử lý và thời gian serialize response.
- Số hit/bucket trả về, timeout và lỗi.

Không cần log toàn bộ raw query hoặc `_source`. Hãy bảo vệ log như dữ liệu production và chỉ giữ thông tin đủ để phân tích chi phí.

## 13. Các giới hạn Elasticsearch cần phân biệt

Không có một setting duy nhất giới hạn mọi dạng truy vấn. Các giới hạn sau bảo vệ những tài nguyên khác nhau:

| Setting/tham số | Phạm vi | Bảo vệ điều gì | Lưu ý |
| --- | --- | --- | --- |
| `search.allow_expensive_queries` | Cluster | Ngăn một số loại query được phân loại expensive | Không chặn mọi query đắt; phụ thuộc query/mapping/version |
| `index.max_terms_count` | Index | Số term trong một `terms` query | API nên đặt budget thấp hơn theo use case |
| `search.max_buckets` | Cluster | Tổng bucket aggregation trong response | Giảm bucket/depth trước khi tăng limit |
| `index.max_result_window` | Index | Kết hợp `from` + `size` cho search window | Dùng `search_after` cho deep pagination |
| `index.max_inner_result_window` | Index | Window cho inner hits và một số result window lồng | Kiểm tra khi dùng nested/inner hits |
| `index.max_regex_length` | Index | Độ dài pattern regexp | Không thay thế giới hạn complexity của pattern |
| `max_determinized_states` | Query parameter | Giới hạn state khi chuyển regex thành automaton | Có thể có trong regexp query; không tăng tùy tiện |
| `timeout` | Search request | Giới hạn thời gian chờ ở tầng search | Có thể trả partial result; không phải hard deadline |
| `track_total_hits` | Search request | Giới hạn chi phí đếm hit chính xác | Client phải hiểu `gte`/`eq` |
| `size` | Search request | Số hit yêu cầu trả về | Đặt max ở API, không chỉ dựa cluster setting |
| Query clause limit | Query execution | Số clause được phép sau rewrite | Cách tính/setting thay đổi theo phiên bản |

Các giá trị mặc định có thể thay đổi giữa các phiên bản Elasticsearch. Trước khi sửa setting, kiểm tra `include_defaults`, tài liệu phiên bản triển khai và workload đang chạy. **Không tăng mọi giới hạn cùng lúc** để giải quyết một request bị từ chối.

## 14. Lỗi thường gặp khi bảo vệ search endpoint

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cho client gửi Query DSL tùy ý | Client kiểm soát cấu trúc và chi phí query | Dùng request DTO và server-side query builder |
| Chỉ giới hạn body bytes | Query nhỏ vẫn có thể mở rộng thành rất nhiều term/clause | Giới hạn token, field, operator và query class |
| Dùng blacklist query type | Dễ bỏ sót cách viết/loại query khác | Allowlist field và operator |
| Cho phép `fields: ["*"]` | Mapping thêm field có thể làm query mở rộng | Danh sách field tường minh |
| Cho phép wildcard `*term*` mọi lúc | Có thể phải xét rất nhiều term | Tắt mặc định, giới hạn field/pattern |
| Nâng `max_result_window` để phân trang | Tốn bộ nhớ và CPU khi `from` sâu | `search_after` + PIT |
| Nâng `search.max_buckets` cho dashboard | Aggregation có thể tiêu thụ nhiều heap hơn | Giảm cardinality, dùng composite và trang bucket |
| Timeout nhưng không kiểm tra `timed_out` | Hiển thị partial result như kết quả đầy đủ | Kiểm tra cờ timeout và shard failures |
| Retry 429 ngay lập tức | Tạo vòng lặp quá tải | Backoff, jitter và giảm concurrency |
| Chỉ dựa `search.allow_expensive_queries` | Query rẻ theo phân loại vẫn có thể quá tải do volume | Kết hợp query budget, rate limit, timeout |
| Bật Profile API trên mọi request | Tăng overhead và payload | Dùng profiling có chọn lọc |
| Dùng score để bảo vệ quyền truy cập | Document không được phép vẫn có thể xuất hiện | Authorization/filter bảo mật riêng |

## 15. Checklist thiết kế một search endpoint

Trước khi đưa endpoint vào production, xác nhận:

- [ ] Client chỉ gửi request DTO có schema, không gửi Query DSL tùy ý.
- [ ] Search fields, filter fields, sort fields và aggregation đã có allowlist.
- [ ] Độ dài keyword, số token và danh sách terms được giới hạn.
- [ ] Không cho wildcard/regexp/script/fuzzy rộng nếu nghiệp vụ không cần.
- [ ] `size`, pagination, highlight và `_source` có giới hạn.
- [ ] Deep pagination dùng `search_after` và PIT khi phù hợp.
- [ ] Aggregation có giới hạn bucket và độ sâu.
- [ ] Timeout và chính sách partial result được định nghĩa.
- [ ] Rate limit/concurrency có phân biệt tenant và mức độ đắt.
- [ ] 429/503 được xử lý với backoff, không retry nóng.
- [ ] Mapping và query được benchmark với dữ liệu gần production.
- [ ] Có slow log, metric và correlation ID để điều tra.
- [ ] Không log PII, credential hoặc toàn bộ `_source`.
- [ ] Query budget được kiểm thử hồi quy khi thêm field, synonym hoặc aggregation mới.

## 16. Bài tập tự kiểm tra

1. Vì sao giới hạn HTTP body ở 20 KB không bảo đảm query luôn rẻ? Nêu ba ví dụ về query nhỏ nhưng có thể tốn tài nguyên.
2. Thiết kế allowlist cho API tìm kiếm sản phẩm: field nào được match, filter, sort và aggregate? Vì sao không nên dùng `fields: ["*"]`?
3. Một client gửi `terms` với 40.000 ID. Bạn sẽ kiểm tra giới hạn nào ở Elasticsearch và giới hạn nào ở tầng API?
4. Khi nào `search.allow_expensive_queries=false` có thể làm một truy vấn hiện tại bị từ chối? Vì sao setting này không thay thế rate limit?
5. Một trang báo cáo có hai tầng `terms` aggregation, mỗi tầng size 1.000. Ước lượng số bucket có thể sinh và đề xuất cách giảm tải.
6. Vì sao tăng `index.max_result_window` không phải cách tốt để hỗ trợ người dùng đi tới trang thứ 500?
7. Thiết kế pagination dùng PIT + `search_after`. Vì sao cần sort ổn định và đóng PIT sau khi dùng?
8. Một query `script_score` chạy trên 5 triệu document. Bạn sẽ thu hẹp candidate set và giới hạn input như thế nào?
9. Nếu Search API trả `timed_out: true` nhưng có hits, ứng dụng nên xử lý thế nào để không hiển thị dữ liệu partial như kết quả hoàn chỉnh?
10. Khi nhận 429 từ Elasticsearch, vì sao retry ngay trong vòng lặp có thể làm tình hình tệ hơn? Thiết kế backoff và concurrency control.
11. Phân biệt query validation, query timeout, `search.allow_expensive_queries` và circuit breaker. Mỗi cơ chế bảo vệ lớp tài nguyên nào?
12. Viết request DTO và pseudocode query builder cho API nhận keyword, category, price range, sort và page size; nêu các đầu vào phải từ chối.

## 17. Tổng kết

Truy vấn tốn tài nguyên thường xuất phát từ **cấu trúc query mở rộng quá lớn, field không được giới hạn, pagination sâu, aggregation nhiều bucket, script hoặc concurrency vượt khả năng cluster**. Một query đúng cú pháp chưa chắc phù hợp để cho phép trên API công khai.

Hãy định nghĩa **query budget** theo từng use case; dùng request DTO, validation và allowlist để server xây Query DSL; giới hạn wildcard, regexp, fuzzy, terms, clause, result window, bucket, highlight và script; dùng `search_after`/PIT cho phân trang sâu; đặt timeout, rate limit, concurrency và backpressure. Ở Elasticsearch, kết hợp `search.allow_expensive_queries`, các giới hạn index/cluster và giám sát slow log, Profile API, thread pool, heap và circuit breaker.

Khi các giới hạn được thiết kế đồng bộ giữa ứng dụng và cluster, hệ thống vẫn đáp ứng nhu cầu tìm kiếm linh hoạt mà giảm nguy cơ một đầu vào bất thường làm ảnh hưởng các request khác. Đây là phần quan trọng trong vận hành Elasticsearch an toàn, ổn định và có thể mở rộng.

### Tài liệu tham khảo

- [Elasticsearch – Search settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings)
- [Elasticsearch – Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
- [Elasticsearch – Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context)
- [Elasticsearch – Query DSL](https://www.elastic.co/docs/reference/query-languages/querydsl)
- [Elasticsearch – Terms query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-terms-query)
- [Elasticsearch – Search pagination](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Elasticsearch – Composite aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-composite-aggregation)
- [Elasticsearch – Search profiling](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Elasticsearch – Search slow log](https://www.elastic.co/docs/deploy-manage/monitor/logging-configuration/slow-logs)
- [Elasticsearch – Circuit breaker settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
