# Bảo vệ đầu vào truy vấn và giới hạn yêu cầu tốn tài nguyên

## 1. Vì sao truy vấn tìm kiếm cần được bảo vệ?

Một API tìm kiếm thường nhận từ người dùng các giá trị như từ khóa, bộ lọc, khoảng giá, ngày tháng, trường sắp xếp và số kết quả. Nếu backend chuyển trực tiếp các giá trị này thành Query DSL tùy ý, một request nhỏ có thể khiến Elasticsearch phải quét nhiều dữ liệu, mở rộng nhiều nhánh query, chạy script trên nhiều document hoặc tạo quá nhiều aggregation buckets.

Một số tình huống rủi ro:

- Người dùng gửi wildcard bắt đầu bằng dấu sao, khiến truy vấn phải xét nhiều term.
- Một biểu thức regular expression có độ phức tạp cao làm tăng chi phí tìm kiếm.
- Một request yêu cầu hàng chục nghìn kết quả hoặc trang sâu bằng from/size, làm tăng bộ nhớ và CPU.
- Một aggregation có cardinality cao tạo quá nhiều buckets.
- Một query chạy script, join hoặc runtime field trên lượng document lớn.
- Một tenant thay index name hoặc bỏ tenant filter để tìm dữ liệu ngoài phạm vi được cấp.

Bảo vệ truy vấn cần kết hợp hai lớp. Ứng dụng xác thực người gọi, kiểm tra input và chỉ xây dựng các dạng query đã cho phép. Elasticsearch giới hạn thao tác tốn tài nguyên, kiểm soát memory và thực thi quyền truy cập trên index.

Bài học này trình bày cách xây dựng API search có giới hạn rõ ràng, cách chọn Query DSL an toàn và cách theo dõi request khi cluster chịu tải.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Thiết kế API search theo allowlist các field, operator và sort option.
2. Kiểm tra độ dài, kiểu dữ liệu, số lượng filter và phạm vi thời gian.
3. Phân biệt match, simple_query_string và query_string.
4. Giảm rủi ro từ wildcard, prefix, fuzzy, regexp và script query.
5. Bật hoặc đánh giá search.allow_expensive_queries.
6. Giới hạn kết quả, pagination và aggregation buckets.
7. Dùng timeout, track_total_hits và max_concurrent_shard_requests đúng cách.
8. Hiểu request circuit breaker, parent breaker và in-flight request breaker.
9. Giới hạn QPS và concurrency ở API gateway hoặc application.
10. Cô lập dữ liệu theo tenant bằng index privilege, filter và document-level security.
11. Xây dựng search request bằng Elasticsearch Java API Client.
12. Kiểm thử input độc hại, tải cao và tình huống timeout.

## 2. Mô hình bảo vệ nhiều lớp

Một request từ trình duyệt không nên đi thẳng vào Elasticsearch. Backend phải là nơi kiểm soát danh tính, quyền truy cập và cấu trúc truy vấn.

```mermaid
flowchart TD
    U["Client / Browser"] --> G["API Gateway<br/>Authentication + Rate Limit"]
    G --> A["Search API"]
    A --> V["Validate DTO<br/>Length / Range / Allowlist"]
    V --> Q["Build fixed Query DSL"]
    Q --> E["Elasticsearch"]
    E --> P["Privileges + Query Limits<br/>Circuit Breakers"]
    P --> R["Bounded Search Response"]
    R --> A
    A --> U
```

| Lớp | Trách nhiệm |
| --- | --- |
| API Gateway | Xác thực, rate limit, giới hạn request body và connection |
| Application API | Kiểm tra DTO, quyền tenant, field và operator |
| Query builder | Sinh Query DSL theo mẫu được kiểm soát |
| Elasticsearch security | Xác thực và giới hạn index privileges |
| Query settings | Chặn expensive queries, giới hạn bucket và result window |
| Circuit breakers | Từ chối request có nguy cơ dùng quá nhiều memory |
| Monitoring | Đo latency, timeout, rejection, heap và slow query |

Không có một setting đơn lẻ nào thay thế được tất cả các lớp trên. Circuit breaker bảo vệ memory nhưng không xác định tenant nào được xem document; allowlist query ngăn query tùy ý nhưng không giới hạn số request mỗi giây.

## 3. Không nhận Query DSL tùy ý từ client

Không thiết kế public endpoint nhận một JSON Query DSL bất kỳ rồi chuyển nguyên vẹn vào Elasticsearch:

```json
{
  "query": {
    "wildcard": {
      "message": {
        "value": "*"
      }
    }
  },
  "size": 100000,
  "sort": [
    "_script"
  ]
}
```

Nếu API nhận raw query, client có thể tự chọn index, field, query type, script, số kết quả, sort, aggregation và pagination.

Thay vào đó, định nghĩa request DTO có trường nghiệp vụ rõ ràng:

```json
{
  "keyword": "wireless keyboard",
  "category": "accessories",
  "minPrice": 20,
  "maxPrice": 150,
  "sort": "newest",
  "page": 0,
  "pageSize": 20
}
```

Backend ánh xạ DTO sang một tập Query DSL cố định. Người dùng chỉ chọn giá trị của các tham số đã được cho phép.

### 3.1. Allowlist tốt hơn denylist

Allowlist chỉ định rõ những gì được phép:

- Field tìm kiếm: name, description.
- Field filter: tenant_id, status, category, created_at, price.
- Sort option: newest, price_asc, price_desc, relevance.
- Page size: tối đa 50.
- Khoảng thời gian: tối đa 90 ngày với endpoint tương tác.
- Operator: match, term, range và simple_query_string với flags giới hạn.

Denylist cố gắng loại bỏ chuỗi nguy hiểm nhưng dễ bỏ sót biến thể, cú pháp escape hoặc query type mới.

### 3.2. Tách giá trị khỏi cấu trúc

Giá trị keyword có thể do người dùng cung cấp sau khi kiểm tra. Field name, query type, sort direction, index target và script source phải được chọn từ cấu hình backend.

Không ghép chuỗi JSON hoặc DSL bằng cách nối trực tiếp input. Dùng JSON serializer hoặc Java API Client builder để tránh lỗi cú pháp và tránh input làm thay đổi cấu trúc query.

## 4. Xác thực input trước khi tạo query

Một DTO search cần có giới hạn cụ thể.

| Input | Quy tắc đề xuất |
| --- | --- |
| keyword | Tối đa 128 ký tự; trim whitespace; từ chối chuỗi rỗng nếu endpoint yêu cầu |
| category | Chỉ nhận mã category có trong danh mục |
| minPrice/maxPrice | Số hữu hạn, không âm, min không lớn hơn max |
| page | Số nguyên không âm và giới hạn page sâu |
| pageSize | Từ 1 đến 50 |
| sort | Enum allowlist |
| fromDate/toDate | Đúng định dạng, toDate sau fromDate, khoảng tối đa theo use case |
| filters | Số filter tối đa; mỗi filter có kiểu rõ ràng |
| fields | Không nhận tên field tự do từ client |

### 4.1. Kiểm tra độ dài keyword

Độ dài query string ảnh hưởng parser, số token và số nhánh query có thể sinh ra. Giới hạn độ dài trước khi gọi Elasticsearch.

Không chỉ kiểm tra byte length. Với Unicode, nên giới hạn cả số code point hoặc số ký tự theo quy tắc của ứng dụng.

### 4.2. Kiểm tra số lượng filter

Một request có thể chứa hàng nghìn filter nhỏ. Giới hạn số lượng filter, số giá trị trong terms filter và độ sâu của cấu trúc request.

Elasticsearch có giới hạn nội bộ cho nhiều query type, nhưng ứng dụng vẫn cần mức giới hạn thấp hơn phù hợp với API công khai.

### 4.3. Kiểm tra range

Range ngày hoặc số cần có cận dưới và cận trên hợp lệ. Không cho phép client gửi một khoảng thời gian vô hạn nếu use case chỉ cần tìm trong 30 hoặc 90 ngày gần nhất.

Nếu endpoint cần truy vấn lịch sử dài, tạo endpoint riêng với quota, quyền và timeout phù hợp.

## 5. Chỉ cho phép field được tìm kiếm

Không nhận field name tùy ý:

```json
{
  "field": "some_internal_field",
  "value": "..."
}
```

Thay bằng enum hoặc mapping server-side:

```java
enum SearchField {
    NAME,
    DESCRIPTION
}

String[] fieldsFor(SearchField field) {
    return switch (field) {
        case NAME -> new String[] {"name"};
        case DESCRIPTION -> new String[] {"description"};
    };
}
```

Với full-text search, chỉ chọn text field phù hợp. Với exact filter, dùng keyword hoặc field có mapping tương ứng. Không tìm kiếm mặc định trên mọi field.

### 5.1. Tránh default field là tất cả

Query string query có thể dùng index.query.default_field. Mặc định wildcard field pattern có thể mở rộng sang nhiều field đủ điều kiện. Nếu mapping có nhiều field, một keyword đơn giản có thể sinh query trên phạm vi rộng.

Hãy khai báo rõ fields trong query và trong index template nếu ứng dụng cần default field.

### 5.2. Sort cũng cần allowlist

Không nhận tên sort field tự do. Sort trên field không có doc values hoặc field có cardinality/kiểu không phù hợp có thể tốn tài nguyên hoặc trả lỗi.

Dùng enum như newest, price_asc, price_desc và ánh xạ từng enum sang field đã kiểm tra.

## 6. Match query, simple_query_string và query_string

Ba cách tìm kiếm này có mức kiểm soát khác nhau.

| Query | Cách hoạt động | Khuyến nghị |
| --- | --- | --- |
| match | Phân tích text thành terms và tìm kiếm theo analyzer | Lựa chọn mặc định cho search box đơn giản |
| simple_query_string | Hỗ trợ cú pháp giới hạn, bỏ qua phần syntax sai | Dùng khi muốn hỗ trợ cú pháp người dùng có kiểm soát |
| query_string | Parser cú pháp phong phú, nghiêm ngặt và trả lỗi khi syntax sai | Tránh dùng trực tiếp cho search box công khai |

### 6.1. Match query

```http
POST /products-read/_search
{
  "query": {
    "match": {
      "name": {
        "query": "wireless keyboard",
        "operator": "and"
      }
    }
  }
}
```

Client chỉ gửi chuỗi keyword. Backend quyết định field, operator và các tùy chọn khác.

### 6.2. Simple query string

Nếu sản phẩm cần hỗ trợ cụm từ trong dấu ngoặc kép hoặc một số toán tử, simple_query_string có parser fault-tolerant hơn query_string:

```http
POST /products-read/_search
{
  "query": {
    "simple_query_string": {
      "query": "wireless keyboard",
      "fields": [
        "name^3",
        "description"
      ],
      "default_operator": "and",
      "flags": "OR|AND|PHRASE"
    }
  }
}
```

Flags chỉ cho phép một tập toán tử. Ví dụ trên không bật prefix, fuzzy hay NOT. Tùy chọn flags cần được kiểm tra theo cú pháp phiên bản đang chạy.

simple_query_string bỏ qua phần syntax không hợp lệ thay vì trả lỗi parse. Điều đó không đồng nghĩa mọi input đều rẻ hoặc an toàn: nếu bật wildcard, prefix hoặc fuzzy thì query vẫn có thể tốn tài nguyên.

### 6.3. Vì sao tránh query_string trong search box?

query_string hỗ trợ cú pháp phong phú như field selection, boolean operators, wildcard và range. Một cú pháp sai có thể khiến request thất bại. Elastic không khuyến nghị query này cho search box thông thường.

Nếu không cần cú pháp query, dùng match hoặc multi_match. Nếu cần cú pháp người dùng, ưu tiên simple_query_string và giới hạn flags, fields, độ dài input.

### 6.4. Không dùng q parameter cùng body query một cách mơ hồ

Search API hỗ trợ query string parameter q và request body query. Nếu gửi cả hai, q được ưu tiên. API backend nên chọn một cách truyền query thống nhất, thông thường dùng body Query DSL để kiểm soát cấu trúc.

## 7. Bảo vệ wildcard và prefix query

Wildcard query hỗ trợ hai ký tự đặc biệt:

- `*`: khớp không hoặc nhiều ký tự.
- `?`: khớp một ký tự.

Các pattern bắt đầu bằng wildcard như `*phone` có thể phải xét nhiều term và thường tốn kém hơn prefix query có prefix cố định.

Ví dụ pattern rủi ro:

```json
{
  "query": {
    "wildcard": {
      "sku": {
        "value": "*123*"
      }
    }
  }
}
```

### 7.1. Hướng xử lý

- Không cho client gửi wildcard pattern tự do nếu không có use case.
- Nếu chỉ cần tìm theo tiền tố, dùng prefix có giới hạn độ dài prefix.
- Với search-as-you-type, thiết kế mapping phù hợp như search_as_you_type hoặc index_prefixes.
- Với substring search, cân nhắc n-gram hoặc wildcard field theo workload thay vì quét term tùy tiện.
- Đặt giới hạn độ dài pattern và số wildcard operator.

### 7.2. Không nhầm wildcard field với wildcard query

Field type wildcard được thiết kế cho một số pattern wildcard và regexp. Nó có thể giúp các query đó hiệu quả hơn so với field type khác, nhưng không biến mọi pattern thành chi phí bằng không. Vẫn cần kiểm tra pattern, kích thước dữ liệu và latency.

## 8. Bảo vệ regexp và fuzzy query

Regexp query dùng biểu thức Lucene regular expression. Một pattern có nhiều nhánh, wildcard hoặc cấu trúc phức tạp có thể làm tăng chi phí tìm kiếm.

Ví dụ:

```json
{
  "query": {
    "regexp": {
      "product_code": {
        "value": ".*(abc|def|ghi).*"
      }
    }
  }
}
```

Không nhận regexp tùy ý từ client. Nếu sản phẩm thực sự cần pattern matching, thiết kế cú pháp nhỏ hơn, kiểm tra pattern, giới hạn độ dài và chỉ cho phép field đã định.

### 8.1. Fuzzy query

Fuzzy query tìm các term gần giống theo edit distance. Mức fuzziness và số term expansion càng lớn thì chi phí càng tăng.

Nếu bật fuzzy qua simple_query_string, giới hạn fuzzy_max_expansions, prefix length và edit distance theo yêu cầu. Không cho client tự chọn số expansion không giới hạn.

### 8.2. Regex trong Painless khác regexp query

Painless có cơ chế giới hạn riêng cho regular expression trong script. Không nhầm giới hạn regex script với regexp query trên term dictionary. Hai cơ chế có mục tiêu và setting khác nhau.

## 9. Chặn expensive queries ở cấp cluster

Elasticsearch có setting `search.allow_expensive_queries`.

Khi đặt `false`, Elasticsearch chặn một số query được phân loại là expensive. Danh sách hiện hành bao gồm:

- Script query.
- Fuzzy query.
- Regexp query.
- Prefix query trong các trường hợp không có tối ưu phù hợp.
- Wildcard query trong các trường hợp không dùng wildcard field.
- Range query trên text và keyword.
- Joining queries.
- Query trên runtime fields.
- Một số query có chi phí cao theo từng document như script_score và percolate.

Danh sách ngoại lệ phụ thuộc field type và cấu hình mapping; hãy đối chiếu tài liệu phiên bản hiện tại.

### 9.1. Cấu hình dynamic

Trên deployment Elasticsearch Stack hỗ trợ setting này:

```http
PUT /_cluster/settings
{
  "persistent": {
    "search.allow_expensive_queries": false
  }
}
```

Setting có thể cập nhật động, không cần restart. Cần cluster privilege manage để thay đổi.

### 9.2. Kiểm tra giá trị

```http
GET /_cluster/settings?include_defaults=true&flat_settings=true
```

Tìm search.allow_expensive_queries trong persistent, transient hoặc defaults.

### 9.3. Không phải deployment nào cũng cho cấu hình

Elastic Cloud Serverless không cho cấu hình search.allow_expensive_queries. Nếu chạy Serverless, phải bảo vệ bằng query allowlist, quyền truy cập, giới hạn input và thiết kế index phù hợp.

### 9.4. Test trước khi bật

Một số use case có thể đang phụ thuộc vào fuzzy, wildcard, script hoặc join query. Hãy inventory query, kiểm thử trên môi trường staging và xử lý các API cần thiết trước khi áp dụng setting cho production.

## 10. Script query và script_score

Script query cho phép chạy script để quyết định document có match hay không. Script có thể phải chạy trên nhiều document và gây chi phí lớn.

Ví dụ:

```json
{
  "query": {
    "script": {
      "script": {
        "source": "doc['price'].value < params.max_price",
        "params": {
          "max_price": 100
        }
      }
    }
  }
}
```

Nếu có thể, dùng range query trên field đã index:

```json
{
  "query": {
    "range": {
      "price": {
        "lt": 100
      }
    }
  }
}
```

### 10.1. Không nhận script source từ client

Client chỉ được truyền giá trị param. Script source phải do backend quản lý, review và deploy. Stored script giúp quản lý source tập trung nhưng không làm một script đắt tiền trở nên miễn phí.

### 10.2. Dùng params thay vì nối chuỗi

Truyền giá trị biến qua params. Điều này giúp tránh tạo source khác nhau cho từng giá trị và có thể cải thiện cache script compilation.

### 10.3. Ưu tiên mapping và query chuyên dụng

Nếu điều kiện có thể biểu diễn bằng term, range, exists hoặc bool filter trên field đã index, hãy ưu tiên query chuyên dụng thay cho script. Runtime field và script_score cũng cần được xem xét trong ngân sách latency.

## 11. Giới hạn số kết quả và pagination

Search API mặc định trả 10 hits. Index setting `index.max_result_window` mặc định thường là 10.000.

`from` và `size` rất tiện cho pagination nhỏ:

```http
POST /products-read/_search
{
  "from": 0,
  "size": 20,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

Nhưng khi page sâu, mỗi shard cần giữ các hit cần thiết cho trang hiện tại và những trang trước đó để phối hợp kết quả. Điều này có thể làm tăng memory và CPU.

### 11.1. Đặt page size tối đa

Ví dụ API chỉ cho phép pageSize từ 1 đến 50 và page tối đa 10. Các giá trị cụ thể cần dựa vào UX và benchmark.

Không tăng index.max_result_window lên hàng trăm nghìn chỉ để hỗ trợ pagination sâu. Điều đó có thể làm request tốn nhiều tài nguyên.

### 11.2. Dùng search_after cho pagination sâu

search_after dùng sort values của hit cuối trang trước để lấy trang tiếp theo. Query và sort phải giữ nguyên.

Ví dụ trang đầu:

```http
POST /products-read/_search
{
  "size": 50,
  "query": {
    "match": {
      "name": "keyboard"
    }
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ]
}
```

Response của mỗi hit có mảng sort. Lấy mảng của hit cuối cùng để gửi cho request kế tiếp:

```json
{
  "search_after": [
    "2026-11-29T10:00:00Z",
    "product-0099"
  ]
}
```

Sort cần có tie-breaker ổn định và duy nhất. Không dựa vào Lucene internal doc ID vì thứ tự này có thể khác giữa replicas.

### 11.3. Kết hợp Point in Time

Nếu index thay đổi trong lúc người dùng chuyển trang, kết quả có thể trùng hoặc thiếu. Point in Time (PIT) giữ một snapshot nhất quán trong khoảng thời gian ngắn.

Luồng tổng quát:

1. Mở PIT cho index/alias đã được backend chọn.
2. Search trang đầu bằng PIT và sort.
3. Lấy sort values của hit cuối.
4. Gọi search tiếp theo với cùng query, sort, PIT và search_after.
5. Gia hạn keep_alive trong lúc sử dụng.
6. Đóng PIT khi hoàn tất hoặc hết phiên.

Không cho client tự chọn index path hoặc giữ PIT vô thời hạn. Giới hạn số PIT đồng thời và keep_alive.

## 12. Giới hạn số aggregation buckets

Aggregation có thể tạo nhiều buckets, đặc biệt với terms aggregation trên field cardinality cao hoặc aggregation lồng nhau.

Setting `search.max_buckets` giới hạn số bucket trong một response. Giá trị mặc định hiện hành là 65.536.

Ví dụ giới hạn thấp hơn theo cluster:

```http
PUT /_cluster/settings
{
  "persistent": {
    "search.max_buckets": 20000
  }
}
```

Chọn ngưỡng dựa trên memory, số shard, aggregation shape và SLA. Setting này là giới hạn bảo vệ; nó không thay thế thiết kế aggregation tốt.

### 12.1. Giới hạn terms size

Không cho client gửi terms.size hàng chục nghìn nếu endpoint chỉ cần top 10 hoặc top 20.

```json
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "category.keyword",
        "size": 20
      }
    }
  }
}
```

### 12.2. Dùng composite aggregation khi cần duyệt nhiều bucket

Nếu nghiệp vụ cần đọc hết các bucket, composite aggregation cho phép phân trang bằng after_key thay vì yêu cầu một response khổng lồ.

### 12.3. Hạn chế nested aggregation

Mỗi cấp aggregation có thể nhân số bucket. Ví dụ 100 category × 100 brand × 100 region có thể tạo đến một triệu bucket tiềm năng trước khi tính các metric lồng nhau.

Thiết kế endpoint chỉ trả chiều phân tích cần thiết. Nếu người dùng cần drill-down, thực hiện nhiều request có giới hạn thay vì tạo cây aggregation rất lớn.

### 12.4. Giới hạn top_hits và cardinality

Giới hạn top_hits.size, số field trả về và số metric trong mỗi bucket. Cardinality aggregation có thể cần nhiều memory; không mở tùy chọn precision threshold không giới hạn cho client.

## 13. Giới hạn terms và regex input

Một số giới hạn index-level hữu ích:

| Setting | Ý nghĩa | Giá trị mặc định thường gặp |
| --- | --- | ---: |
| index.max_terms_count | Số term tối đa trong terms query | 65.536 |
| index.max_regex_length | Độ dài regex/prefix ở các vị trí được hỗ trợ | 1.000 |
| index.max_result_window | Giới hạn from + size | 10.000 |
| index.max_inner_result_window | Giới hạn kết quả inner hits/top hits ở các ngữ cảnh áp dụng | 100 |

Các giá trị là default của tài liệu hiện hành, có thể khác theo phiên bản và index setting thực tế. Ứng dụng nên đặt giới hạn thấp hơn phù hợp endpoint.

### 13.1. Terms query không phải danh sách vô hạn

Nếu client gửi danh sách hàng chục nghìn ID, request body lớn và query expansion có thể làm tăng chi phí. Giới hạn số ID ở API và cân nhắc thiết kế bulk lookup hoặc ingest model phù hợp.

### 13.2. Không dùng regex length làm biện pháp duy nhất

Một pattern ngắn vẫn có thể phức tạp. Giới hạn độ dài chỉ là một lớp; cần giới hạn query type, pattern shape, field và thời gian.

## 14. Timeout và partial results

Search API có tham số timeout. Ví dụ:

```http
POST /products-read/_search?timeout=250ms
{
  "size": 20,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

Timeout của search được áp dụng theo shard trong query phase. Nó không phải deadline end-to-end cho toàn bộ API gateway, application và response serialization.

Nếu shard không hoàn tất trong thời gian cho phép, response có thể trả partial results với:

```json
{
  "timed_out": true,
  "_shards": {
    "total": 5,
    "successful": 4,
    "skipped": 0,
    "failed": 0
  }
}
```

### 14.1. Xử lý timed_out

Backend phải kiểm tra timed_out và shard status. Nếu API nghiệp vụ yêu cầu kết quả đầy đủ, không được âm thầm trả partial results như thể đã hoàn tất.

Có thể đặt allow_partial_search_results=false cho request để trả lỗi khi shard timeout hoặc failure thay vì chấp nhận kết quả không đầy đủ.

### 14.2. Cluster default timeout

Stack deployment có thể cấu hình search.default_search_timeout làm fallback timeout. Đây là default cho search request mới; timeout riêng của request có thể được thiết lập theo endpoint.

```http
PUT /_cluster/settings
{
  "persistent": {
    "search.default_search_timeout": "1s"
  }
}
```

Không chọn một timeout quá thấp chỉ để giảm latency. Timeout thấp có thể làm nhiều request thất bại trong lúc cluster đang bận.

### 14.3. Timeout ở application và gateway

Đặt deadline theo tầng:

- Gateway timeout lớn hơn hoặc bằng application budget.
- Application budget phải dành thời gian validate, gọi Elasticsearch và serialize response.
- Elasticsearch shard timeout nhỏ hơn tổng application budget.
- Retry phải nằm trong deadline tổng, không được kéo dài request vô hạn.

## 15. terminate_after không phải timeout

`terminate_after` giới hạn số document được collect trên mỗi shard trước khi dừng sớm.

Ví dụ:

```http
POST /products-read/_search
{
  "size": 20,
  "terminate_after": 1000,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Setting này không đặt giới hạn thời gian. Nó cũng được áp dụng theo từng shard và Elasticsearch thu thập document trước bước sort.

Nếu request cần kết quả top-N được sắp xếp chính xác, terminate_after có thể làm thay đổi kết quả vì việc dừng sớm xảy ra trước khi sort toàn bộ tập kết quả. Dùng thận trọng và không thay timeout bằng terminate_after.

## 16. Giảm chi phí search request

Một số lựa chọn Search API giúp giới hạn chi phí:

| Tham số | Mục đích | Lưu ý |
| --- | --- | --- |
| size | Số hit trả về | Giới hạn theo endpoint |
| track_total_hits | Có cần đếm chính xác toàn bộ hit không | Dùng false hoặc ngưỡng số khi không cần total exact |
| timeout | Giới hạn thời gian query phase theo shard | Có thể trả partial result |
| max_concurrent_shard_requests | Giới hạn số shard request đồng thời trên mỗi node cho một search | Không phải rate limit tổng API |
| batched_reduce_size | Giới hạn số shard result reduce mỗi batch ở coordinating node | Hữu ích khi search mở rộng tới nhiều shard |
| allow_partial_search_results | Cho phép hoặc từ chối kết quả partial | Chọn theo semantics endpoint |

### 16.1. Không cần total hits chính xác thì đừng đếm

```http
POST /products-read/_search
{
  "size": 20,
  "track_total_hits": false,
  "query": {
    "match": {
      "name": "keyboard"
    }
  }
}
```

Nếu UI chỉ cần nút next/previous, tổng hit chính xác có thể không cần thiết. Nếu cần số đếm chính xác, cân nhắc ngưỡng hữu hạn hoặc một endpoint count riêng có quota.

### 16.2. Giới hạn shard concurrency

Tham số max_concurrent_shard_requests giới hạn số shard request mà một search chạy đồng thời trên mỗi node. Giá trị mặc định hiện hành thường là 5.

```http
POST /products-read/_search?max_concurrent_shard_requests=3
{
  "size": 20,
  "query": {
    "term": {
      "status": "active"
    }
  }
}
```

Tham số này giảm mức ảnh hưởng của một request fan-out lớn, nhưng không giới hạn tổng số request mà nhiều client có thể gửi đồng thời.

### 16.3. Giới hạn shard fan-out

Một search nhắm tới quá nhiều index hoặc shard có thể tiêu thụ CPU và memory dù mỗi shard query đơn giản. Dùng alias cụ thể, date range, routing phù hợp và setting `action.search.shard_count.limit` nếu deployment hỗ trợ. Setting này giới hạn số shard mà một search request có thể chạm tới và từ chối request vượt giới hạn.

Không để client tìm kiếm trên dấu sao hoặc mọi index.

## 17. Circuit breakers bảo vệ memory

Elasticsearch có nhiều circuit breaker để ngăn một operation sử dụng quá nhiều memory. Khi breaker chạm giới hạn, Elasticsearch từ chối operation thay vì tiếp tục cấp phát memory.

| Breaker | Mục đích |
| --- | --- |
| Parent breaker | Theo dõi tổng memory được tính trên các breaker con |
| Request breaker | Giới hạn cấu trúc dữ liệu theo request, ví dụ memory cho aggregation |
| In-flight requests breaker | Giới hạn memory ước tính của các request đang nhận qua HTTP/transport |
| Fielddata breaker | Ngăn fielddata load vượt giới hạn |
| Script compilation breaker | Giới hạn tần suất compile inline scripts |

Circuit breakers không theo dõi toàn bộ memory của Elasticsearch. Chúng là lớp bảo vệ, không phải cam kết rằng node không bao giờ gặp OutOfMemoryError.

### 17.1. Parent breaker

Setting chính:

- indices.breaker.total.use_real_memory
- indices.breaker.total.limit

Trong cấu hình mặc định hiện hành, parent breaker thường dùng real memory và có ngưỡng mặc định 95% JVM heap. Nếu tắt real memory, default limit thường là 70% heap. Không thay đổi breaker limit nếu chưa hiểu memory profile và các breaker con.

### 17.2. Request breaker

Request breaker theo dõi memory ước tính của cấu trúc dữ liệu riêng cho request, ví dụ aggregation.

indices.breaker.request.limit có default thường là 60% JVM heap. Khi vượt ngưỡng, request bị từ chối với circuit breaking exception.

Giảm aggregation bucket, số shard fan-out và kích thước response thường hiệu quả hơn việc tăng breaker limit.

### 17.3. In-flight request breaker

Breaker này ước tính memory của request đang được nhận ở HTTP hoặc transport layer dựa trên content length và overhead.

network.breaker.inflight_requests.limit mặc định thường bị giới hạn bởi parent breaker. Request body rất lớn có thể bị từ chối trước khi query chạy.

### 17.4. Fielddata breaker

Fielddata có thể tiêu thụ heap lớn khi sort hoặc aggregation trên text field không phù hợp. Dùng keyword field có doc values cho aggregation/sort thay vì bật fielddata trên text field trừ khi có lý do và benchmark rõ ràng.

### 17.5. Script compilation breaker

Không tạo source string khác nhau cho mỗi giá trị request. Đặt tham số động trong params, tái sử dụng script source và cân nhắc stored scripts. Điều này giúp giảm compilation churn.

## 18. Theo dõi circuit breaker và JVM pressure

Đọc breaker stats:

```http
GET /_nodes/stats/breaker
```

Theo dõi JVM:

```http
GET /_nodes/stats/jvm
```

Theo dõi search thread pool và rejected tasks:

```http
GET /_nodes/stats/thread_pool
```

Theo dõi search slow logs ở index khi cần xác định query chậm. Kết hợp latency, took, timeout, rejected count và memory pressure để tìm endpoint gây tải.

### 18.1. Không chỉ nhìn heap usage tức thời

JVM heap percent có thể dao động theo garbage collection. Theo dõi JVM memory pressure, old generation usage và GC overhead theo thời gian.

Elastic khuyến nghị điều tra khi JVM memory usage thường xuyên vượt 85%. Đây là tín hiệu cần tìm nguyên nhân, không phải ngưỡng breaker hay hard limit.

### 18.2. Phân loại lỗi

| Lỗi | Ý nghĩa | Hành động |
| --- | --- | --- |
| circuit_breaking_exception | Memory estimate vượt breaker | Giảm request/aggregation hoặc tải đồng thời |
| search_phase_execution_exception | Lỗi trong query phase | Kiểm tra query, shard failure và nested cause |
| timed_out: true | Query phase shard hết thời gian | Kiểm tra latency, shard fan-out, query shape |
| HTTP 429/rejected | Hệ thống từ chối do overload ở tầng xử lý | Giảm concurrency, retry có backoff |
| HTTP 400 | Input/query không hợp lệ hoặc setting chặn query | Sửa DTO/query builder |
| HTTP 403 | Thiếu quyền index/cluster | Kiểm tra role và privilege |

Không biến mọi lỗi thành HTTP 500 chung chung. Backend nên ghi log có correlation ID và trả status phù hợp với client.

## 19. Rate limiting và concurrency ở tầng ứng dụng

Search API không nên dựa vào Elasticsearch để làm bộ giới hạn QPS cho từng người dùng. Hãy giới hạn request trước khi chúng đến cluster.

Các cơ chế thường dùng:

- Token bucket hoặc leaky bucket ở API gateway.
- Quota theo API key, user hoặc tenant.
- Semaphore giới hạn số search request đồng thời trong application.
- Queue có capacity hữu hạn cho tác vụ tìm kiếm nặng.
- Circuit breaker ở service để tạm ngừng gửi request khi Elasticsearch liên tục lỗi.
- Bulkhead tách traffic search tương tác khỏi report/export.

### 19.1. Rate limit theo tenant

Ví dụ chính sách:

| Nhóm | Giới hạn minh họa |
| --- | --- |
| Anonymous search | 10 request/giây/IP |
| User đăng nhập | 20 request/giây/user |
| Tenant thông thường | 100 request/giây/tenant |
| Export/report | 2 tác vụ đồng thời/tenant |

Các con số chỉ là ví dụ để thiết kế benchmark. Hãy xác định quota từ capacity test và SLA thực tế.

### 19.2. Concurrency limit khác rate limit

Rate limit kiểm soát số request trong một khoảng thời gian. Concurrency limit kiểm soát số request đang chạy đồng thời.

Một request search chậm 2 giây có thể tạo áp lực lớn dù QPS thấp. Vì vậy nên dùng cả hai cơ chế.

### 19.3. Retry có backoff

Khi nhận lỗi overload hoặc 429 từ tầng gateway/service, client có thể retry với exponential backoff và jitter nếu operation có semantics an toàn. Không retry mọi HTTP 400, 403 hoặc query bị search.allow_expensive_queries chặn.

Giới hạn tổng retry và deadline để tránh khuếch đại tải.

## 20. Cô lập dữ liệu theo tenant

Không tin tenant_id do client tự gửi trong query. Tenant phải được xác định từ authentication context đã xác minh.

Ví dụ query builder luôn thêm filter tenant:

```http
POST /products-read/_search
{
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-from-auth-context"
          }
        },
        {
          "term": {
            "status": "active"
          }
        }
      ],
      "must": [
        {
          "match": {
            "name": "keyboard"
          }
        }
      ]
    }
  }
}
```

Chuỗi tenant-from-auth-context là giá trị backend lấy từ principal/token đã xác thực. Client không được ghi đè filter này.

### 20.1. Index privileges

Service account chỉ nên có quyền read trên các alias/index cần tìm kiếm. Không cấp all hoặc manage cho search service chỉ vì code cần thực hiện _search.

### 20.2. Document-level security

Document-level security (DLS) có thể gắn query giới hạn document mà role được đọc. Đây là lớp phòng thủ bổ sung khi mô hình multi-tenant cần bảo vệ ở tầng Elasticsearch.

DLS/FLS được thiết kế cho tài khoản có quyền đọc; tài liệu Elastic lưu ý không thực hiện write operations trên index/data stream được bảo vệ bằng DLS/FLS. Hãy kiểm tra semantics role, alias và cross-cluster search theo phiên bản triển khai.

### 20.3. Field-level security

Field-level security (FLS) giới hạn field mà user có thể đọc. Ví dụ role support có thể đọc tên sản phẩm và trạng thái nhưng không đọc trường giá vốn nội bộ.

DLS/FLS không thay thế kiểm tra tenant trong application. API vẫn cần xác thực, phân quyền và kiểm thử truy cập chéo tenant.

### 20.4. Không để client chọn index tùy ý

Backend ánh xạ tenant sang alias hoặc data scope đã cấu hình. Không nối trực tiếp tenant_id hoặc index_name từ request vào URL Elasticsearch.

## 21. Bảo vệ aggregation và export endpoint

Aggregation và export thường có workload khác search tương tác.

Thiết kế endpoint riêng với:

- Quyền riêng và quota riêng.
- Giới hạn khoảng thời gian.
- Giới hạn số bucket và top_hits.
- Timeout dài hơn nhưng concurrency thấp.
- Async job cho export lớn.
- PIT/search_after hoặc scroll theo đúng use case.
- Giới hạn kích thước file và thời gian lưu kết quả.

Không cho phép client gọi aggregation DSL tùy ý qua một endpoint search công khai.

### 21.1. Export lớn nên chạy bất đồng bộ

1. Xác thực quyền export.
2. Validate filter và time range.
3. Tạo job với quota tenant.
4. Worker đọc dữ liệu theo batch.
5. Ghi file vào storage phù hợp.
6. Cập nhật trạng thái và thời hạn tải.
7. Giới hạn số job và dung lượng export đồng thời.

## 22. Xây dựng Search API bằng Java API Client

Ví dụ sau minh họa backend tạo query từ input đã validate. Các field và index được cố định trong service; tenant ID đến từ security principal.

```java
public record ProductSearchRequest(
    @Size(max = 128) String keyword,
    String category,
    @Min(1) @Max(50) int pageSize,
    ProductSort sort
) {}

public enum ProductSort {
    NEWEST,
    PRICE_ASC,
    PRICE_DESC,
    RELEVANCE
}
```

Query builder:

```java
public SearchResponse<Product> searchProducts(
        String authenticatedTenantId,
        ProductSearchRequest request) {

    int size = Math.min(Math.max(request.pageSize(), 1), 50);

    Query query = Query.of(q -> q.bool(b -> {
        b.filter(f -> f.term(t -> t
            .field("tenant_id")
            .value(FieldValue.of(authenticatedTenantId))));

        b.filter(f -> f.term(t -> t
            .field("status")
            .value(FieldValue.of("active"))));

        if (request.category() != null) {
            b.filter(f -> f.term(t -> t
                .field("category")
                .value(FieldValue.of(request.category()))));
        }

        if (request.keyword() != null
                && !request.keyword().isBlank()) {
            b.must(m -> m.multiMatch(mm -> mm
                .query(request.keyword())
                .fields("name^3", "description")));
        }

        return b;
    }));

    SearchRequest searchRequest = SearchRequest.of(s -> s
        .index("products-read")
        .size(size)
        .trackTotalHits(t -> t.enabled(false))
        .timeout("250ms")
        .maxConcurrentShardRequests(3)
        .query(query));

    return client.search(searchRequest, Product.class);
}
```

Đây là ví dụ minh họa cho Elasticsearch Java API Client; import, kiểu generic và builder có thể cần điều chỉnh theo phiên bản dependency đang dùng.

### 22.1. Sort theo enum

Ánh xạ sort từ enum:

```java
switch (request.sort()) {
    case NEWEST -> sortBy("created_at", SortOrder.Desc);
    case PRICE_ASC -> sortBy("price", SortOrder.Asc);
    case PRICE_DESC -> sortBy("price", SortOrder.Desc);
    case RELEVANCE -> sortByScore();
}
```

Đây là đoạn minh họa; `sortBy` và `sortByScore` là helper nội bộ trả về cấu hình sort đã định nghĩa. Không truyền trực tiếp tên field hoặc script sort từ client.

### 22.2. Bắt lỗi đúng loại

Backend nên phân biệt:

- Validation error: HTTP 400.
- Authentication/authorization error: HTTP 401/403.
- Search timeout: trả trạng thái phù hợp và thể hiện kết quả có thể chưa đầy đủ.
- Circuit breaker hoặc overload: có thể trả HTTP 503/429 tùy semantics API.
- Mapping/query error do bug backend: log đầy đủ và xử lý như lỗi server.

Không trả stack trace hoặc chi tiết cluster nội bộ cho người dùng.

## 23. Lab: xây dựng search endpoint có giới hạn

Lab tạo endpoint sản phẩm chỉ hỗ trợ keyword, category, price range và sort option cố định.

### Bài A — Xác định API contract

Request hợp lệ:

```json
{
  "keyword": "wireless keyboard",
  "category": "accessories",
  "minPrice": 20,
  "maxPrice": 150,
  "sort": "newest",
  "page": 0,
  "pageSize": 20
}
```

Quy tắc:

- Keyword tối đa 128 ký tự.
- Category thuộc allowlist.
- Price không âm và minPrice không lớn hơn maxPrice.
- Sort chỉ nhận newest, price_asc, price_desc hoặc relevance.
- Page size tối đa 50.
- Page offset không vượt giới hạn đã chọn.

### Bài B — Tạo query DSL cố định

```http
POST /products-read/_search?max_concurrent_shard_requests=3
{
  "size": 20,
  "track_total_hits": false,
  "timeout": "250ms",
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "tenant_id": "tenant-a"
          }
        },
        {
          "term": {
            "category": "accessories"
          }
        },
        {
          "range": {
            "price": {
              "gte": 20,
              "lte": 150
            }
          }
        }
      ],
      "must": [
        {
          "match": {
            "name": {
              "query": "wireless keyboard",
              "operator": "and"
            }
          }
        }
      ]
    }
  },
  "sort": [
    {
      "created_at": "desc"
    },
    {
      "product_id": "asc"
    }
  ]
}
```

Trong ứng dụng thật, tenant-a phải lấy từ security context, không nhận từ body.

### Bài C — Thử input không hợp lệ

Kiểm tra các trường hợp:

- Keyword dài hơn giới hạn.
- Sort field lạ.
- Page size bằng 100000.
- Min price lớn hơn max price.
- Date range vượt giới hạn.
- Danh sách category có hàng nghìn giá trị.
- Index name có wildcard.
- Raw Query DSL được gửi thay vì DTO.

API phải từ chối trước khi gọi Elasticsearch.

### Bài D — Thử query tốn tài nguyên

Trong môi trường lab, thử wildcard, regexp, fuzzy và script query. Nếu cluster Stack đã cấu hình search.allow_expensive_queries=false, các query thuộc nhóm bị chặn sẽ trả lỗi thay vì chạy.

Không thực hiện bài kiểm thử này trên cluster production hoặc index lớn nếu chưa có phê duyệt và giới hạn tải.

### Bài E — Thử pagination

- Gửi page đầu bằng from/size.
- Thử page vượt index.max_result_window.
- Chuyển sang search_after với sort ổn định.
- Mở PIT để kiểm tra kết quả nhất quán khi index có refresh.
- Đóng PIT khi hoàn tất.

### Bài F — Thử aggregation

Tạo terms aggregation với size nhỏ, sau đó thử size lớn và aggregation lồng nhau. Quan sát search.max_buckets và request breaker.

### Bài G — Thử overload có kiểm soát

Gửi request đồng thời ở staging với concurrency tăng dần. Ghi:

- Request per second.
- Concurrent requests.
- p50/p95/p99 latency.
- Timeout và rejected request.
- Circuit breaker trips.
- JVM memory pressure.
- Search thread pool queue/rejected.

Dừng test khi vượt ngưỡng bảo vệ đã đặt. Không tiếp tục tăng tải chỉ để tạo lỗi.

### Bài H — Ghi kết quả

| Kiểm thử | Kết quả cần ghi |
| --- | --- |
| Keyword quá dài | HTTP status và validation message |
| Sort field không hợp lệ | HTTP status |
| Tenant khác | Không đọc được document ngoài tenant |
| Wildcard/regexp | Được phép hay bị chặn |
| Page sâu | Kết quả hoặc lỗi giới hạn |
| Aggregation lớn | Bucket limit/breaker response |
| Timeout | timed_out và partial result semantics |
| Concurrency cao | Rate limit, queue và rejection |
| Circuit breaker | Breaker name và request shape |
| Sau khi giảm tải | Recovery time và latency |

## 24. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nhận raw Query DSL từ client | Client tự chọn query type, field và index | Dùng DTO và allowlist |
| Dùng query_string cho search box | Cú pháp sai gây lỗi và hỗ trợ quá nhiều toán tử | Dùng match hoặc simple_query_string giới hạn |
| Mở wildcard/regexp tự do | Tăng chi phí term expansion | Hạn chế query type và pattern |
| Cho phép script source từ client | Mất kiểm soát logic và chi phí | Script do backend quản lý, input qua params |
| Tìm trên mọi field | Query mở rộng ngoài dự kiến | Khai báo fields rõ ràng |
| Cho page size quá lớn | Tăng memory và network | Giới hạn size |
| Tăng max_result_window để pagination sâu | Tăng memory/CPU mỗi shard | Dùng search_after và PIT |
| Đếm total hits chính xác mọi request | Tăng chi phí khi không cần thiết | track_total_hits false hoặc bounded |
| Aggregation bucket không giới hạn | Request breaker và heap pressure | search.max_buckets và aggregation design |
| Coi timeout là deadline toàn request | Request có thể vẫn tiêu tốn thời gian ở tầng khác | Deadline ở gateway/application |
| Dùng terminate_after thay timeout | Kết quả có thể không còn top-N chính xác | Dùng timeout và hiểu early termination |
| Chỉ dùng circuit breaker | Không chặn QPS hoặc tenant abuse | Rate limit và concurrency limit |
| Tin tenant_id từ client | Truy cập chéo tenant | Tenant từ principal và DLS bổ sung |
| Retry mọi lỗi 429/400/403 | Khuếch đại tải hoặc lặp lỗi vĩnh viễn | Phân loại lỗi, backoff và deadline |
| Dùng text field cho sort/aggregation | Fielddata có thể tốn heap | Dùng keyword/doc values phù hợp |
| Cho client chọn index wildcard | Search fan-out và lộ dữ liệu | Alias/index scope cố định phía server |

## 25. Checklist trước khi đưa search API vào production

- [ ] API yêu cầu authentication và authorization.
- [ ] Search service chỉ có index read privilege cần thiết.
- [ ] Client gửi DTO, không gửi raw Query DSL.
- [ ] Keyword và request body có giới hạn kích thước.
- [ ] Field, query type, sort và aggregation được allowlist.
- [ ] Tenant được xác định từ security context.
- [ ] Tenant filter được thêm ở backend cho mọi query liên quan.
- [ ] DLS/FLS được xem xét nếu cần lớp cô lập bổ sung.
- [ ] Không nhận script source từ client.
- [ ] query_string không được dùng trực tiếp cho search box công khai.
- [ ] simple_query_string chỉ bật operator cần thiết.
- [ ] Wildcard, prefix, fuzzy và regexp có giới hạn.
- [ ] search.allow_expensive_queries được đánh giá theo deployment.
- [ ] Page size và result window được giới hạn.
- [ ] Pagination sâu dùng search_after/PIT.
- [ ] Aggregation size và bucket count có giới hạn.
- [ ] Timeout và partial-result semantics được định nghĩa.
- [ ] track_total_hits chỉ bật khi thực sự cần.
- [ ] max_concurrent_shard_requests và shard fan-out được đánh giá.
- [ ] Gateway có rate limit theo user/tenant.
- [ ] Application có concurrency limit và queue hữu hạn.
- [ ] Retry có backoff, jitter và deadline.
- [ ] Circuit breaker stats, JVM pressure và search slow logs được theo dõi.
- [ ] Load test xác định quota và ngưỡng vận hành.
- [ ] Không trả stack trace hoặc cluster internals cho client.

## 26. Câu hỏi tự kiểm tra

1. Vì sao không nên nhận raw Query DSL từ client?
2. Allowlist khác denylist thế nào?
3. Vì sao field name và sort option phải được kiểm soát?
4. Match query phù hợp với search box đơn giản ra sao?
5. query_string khác simple_query_string thế nào?
6. Vì sao simple_query_string vẫn cần giới hạn flags?
7. Wildcard bắt đầu bằng dấu sao có rủi ro gì?
8. Fuzzy và regexp query có thể tốn tài nguyên ra sao?
9. search.allow_expensive_queries chặn những loại query nào?
10. Vì sao Serverless cần cách bảo vệ khác cho expensive query setting?
11. Tại sao không nên nhận script source từ client?
12. index.max_result_window bảo vệ điều gì?
13. Vì sao from/size sâu tiêu tốn memory?
14. search_after và PIT giải quyết vấn đề gì?
15. search.max_buckets giới hạn điều gì?
16. Composite aggregation phù hợp khi nào?
17. Search timeout áp dụng ở phạm vi nào?
18. timed_out và partial results cần được xử lý thế nào?
19. terminate_after khác timeout ra sao?
20. track_total_hits false giúp gì?
21. max_concurrent_shard_requests giới hạn điều gì?
22. Request breaker và in-flight breaker khác nhau thế nào?
23. Circuit breaker có bảo vệ toàn bộ memory không?
24. Vì sao cần rate limit và concurrency limit cùng lúc?
25. Làm thế nào để ngăn tenant truy cập dữ liệu của tenant khác?
26. DLS/FLS có thay thế authorization ở application không?
27. Khi nào nên chuyển export lớn sang async job?
28. Những metric nào cần theo dõi khi search API quá tải?

**Ghi nhớ:** Hãy để backend kiểm soát cấu trúc Query DSL, field, sort, index và tenant scope. Giới hạn input, query type, page size, aggregation buckets và concurrency trước khi request đến cluster. Dùng search.allow_expensive_queries, timeout, circuit breakers và search shard limits như các lớp bảo vệ bổ sung. Pagination sâu dùng search_after cùng PIT; rate limit theo user/tenant đặt ở gateway hoặc application. Luôn kiểm tra partial results, overload và quyền truy cập trong các bài kiểm thử trước production.

## Tài liệu tham khảo

- [Query DSL reference — Limit expensive queries](https://www.elastic.co/docs/reference/query-languages/querydsl)
- [Simple query string query — Elasticsearch Reference](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-simple-query-string-query)
- [Query string query — Elasticsearch Reference](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-query-string-query)
- [Search API — Elasticsearch API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search)
- [Paginate search results — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/paginate-search-results)
- [Search settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/search-settings)
- [Circuit breaker settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/circuit-breaker-settings)
- [High JVM memory pressure — Elastic Troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/high-jvm-memory-pressure)
- [Search shard routing and concurrency — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-shard-routing)
- [Document and field level security — Elastic Docs](https://www.elastic.co/docs/deploy-manage/users-roles/cluster-or-deployment-auth/controlling-access-at-document-field-level)
- [Elasticsearch privileges — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/security-privileges)
- [General index settings — Elasticsearch Reference](https://www.elastic.co/docs/reference/elasticsearch/index-settings/index-modules)

Default values, available settings and query restrictions can differ by Elasticsearch version and deployment type. Verify the actual cluster configuration before applying limits in production.
