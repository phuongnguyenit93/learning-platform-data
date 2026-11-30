# Truy vấn toàn văn, bộ lọc chính xác và sắp xếp

Một người học nhập **“java bao mat”** vào ô tìm kiếm, chọn **trình độ trung cấp**, chỉ muốn nhìn những khóa học **đã xuất bản** của tổ chức được phép truy cập, và ưu tiên kết quả **phù hợp nhất**. Người khác dùng đúng bộ lọc ấy nhưng muốn **khóa học mới xuất bản trước**. Hai yêu cầu tưởng đơn giản này cần ba cơ chế có ngữ nghĩa khác nhau:

1. **Truy vấn toàn văn (full-text search)**: phân tích văn bản thành token, so khớp và xếp hạng mức độ liên quan.
2. **Bộ lọc chính xác (exact filtering)**: chọn document có tenant, trạng thái, nhãn, thời gian hoặc giá trị bắt buộc; không cần đóng góp điểm liên quan.
3. **Sắp xếp (sorting)**: quyết định thứ tự kết quả theo điểm relevance, ngày, giá, mức phổ biến hoặc tổ hợp nhiều khóa, có xử lý giá trị trùng và phân trang.

Trong **Elasticsearch/OpenSearch**, cấu trúc phổ biến là **bool query** kết hợp **must** cho tìm kiếm toàn văn và **filter** cho điều kiện bắt buộc, rồi áp **sort**. Nhưng dùng đúng tên API chưa đủ: mapping sai, analyzer không phù hợp tiếng Việt, sort thiếu tie-breaker hoặc phân trang sai có thể tạo kết quả thiếu, không ổn định hay tốn tài nguyên.

Bài thuộc chương **Kho tìm kiếm** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j, đồng thời xem xét index, nhất quán, giao dịch, mở rộng và xử lý lỗi. Elasticsearch/OpenSearch được sử dụng ở đây chủ yếu như **chỉ mục tìm kiếm** được tạo từ nguồn dữ liệu có thẩm quyền, không mặc nhiên thay thế nơi quyết định giao dịch hoặc quyền truy cập hiện hành.

Sau bài này, bạn có thể:

- Chọn đúng **text/keyword/date/numeric** mapping cho full-text, exact filter và sort.
- Giải thích analyzer, tokenization, lowercase, folding dấu và sự khác nhau giữa **match**, **match_phrase**, **multi_match** và **term**.
- Viết **bool.must/filter/should/must_not**, biết thành phần nào ảnh hưởng **_score** và ý nghĩa **minimum_should_match**.
- Kết hợp tenant/status/level/tags/time range với tìm kiếm nhiều trường và sort phù hợp.
- Xử lý **missing**, cùng sort key, giá trị nhiều phần tử, score và thứ tự ổn định.
- Phân biệt **from/size** với **search_after** và lúc nào cân nhắc **point in time (PIT)**.
- Dùng Java tạo Query DSL từ DTO/enum được phép, không nhận raw DSL hoặc sort expression không kiểm soát.
- Kiểm tra tính đúng, relevance và hiệu năng bằng dữ liệu tiếng Việt, nhiều tenant và integration test.

## 1. Ba câu hỏi trong một search request

Giả sử API catalogue:

~~~text
GET /courses/search
  ?q=java%20bao%20mat
  &level=INTERMEDIATE
  &language=vi
  &sort=RELEVANCE
  &size=20
~~~

Ứng dụng phải trả lời:

| Câu hỏi | Cơ chế | Ví dụ |
| --- | --- | --- |
| **Văn bản nào liên quan đến “java bao mat”?** | Full-text query trên text fields | title, description |
| **Document nào được phép xuất hiện?** | Exact filters trên keyword/date/numeric | tenantId, status, level, language |
| **Document nào đứng trước?** | Relevance score hoặc field sort | _score DESC, publishedAt DESC, courseId ASC |

~~~mermaid
flowchart LR
    A["Search request"] --> B["Authorization + validate DTO"]
    B --> C["Full-text query"]
    B --> D["Exact filters"]
    C --> E["Tập ứng viên + điểm liên quan"]
    D --> E
    E --> F["Sắp xếp"]
    F --> G["Phân trang + field projection"]
~~~

Sơ đồ mô tả **ngữ nghĩa API**, không phải bảo đảm engine thực thi từng bước theo đúng thứ tự này. Bộ lập kế hoạch có thể dùng các cấu trúc index và tối ưu khác nhau.

### 1.1. Search hit không phải bản ghi nguồn luôn mới nhất

Khóa học có thể được sửa ở MongoDB/Cassandra, rồi đồng bộ sang search index qua event/outbox/CDC. **Search document có thể trễ**. Một hit không đủ làm bằng chứng cấp quyền tải video, ghi danh hoặc thanh toán. Với hành động nhạy cảm, application phải kiểm tra quyền và trạng thái hiện tại tại hệ có thẩm quyền.

## 2. Mapping: chọn kiểu field trước khi truy vấn

Một document tìm kiếm:

~~~json
{
  "tenantId": "org-42",
  "courseId": "course-100",
  "title": "Java và bảo mật ứng dụng",
  "description": "Tìm hiểu xác thực, phân quyền và kiểm thử Java",
  "tags": ["java", "security"],
  "status": "PUBLISHED",
  "level": "INTERMEDIATE",
  "language": "vi",
  "publishedAt": "2026-11-29T09:00:00Z",
  "priceCents": 250000,
  "popularity": 89,
  "revision": 12
}
~~~

Document tìm kiếm chỉ nên chứa dữ liệu cần search/hiển thị, không tự sao chép email học viên, ghi chú nội bộ hoặc dữ liệu thanh toán. ID search document nên ổn định theo **tenantId + courseId**, không chỉ courseId khi courseId có thể trùng giữa hai tenant.

| Field | Kiểu mapping | Truy vấn phù hợp |
| --- | --- | --- |
| tenantId, courseId | keyword | Exact filter, lookup, tie-breaker |
| title, description | text | Full-text match, relevance |
| title.raw | keyword | Alphabetical sort/aggregation |
| tags | keyword | term/terms filter, facets |
| status, level, language | keyword | Exact filter |
| publishedAt | date | Range, chronological sort |
| priceCents, popularity | long | Numeric range/sort |
| revision | long | Đồng bộ và đối soát |

### 2.1. Tạo index có analyzer và mapping

~~~http
PUT /courses_v1
Content-Type: application/json
~~~

~~~json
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
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "courseId": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "vi_folded",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "description": { "type": "text", "analyzer": "vi_folded" },
      "tags": { "type": "keyword" },
      "status": { "type": "keyword" },
      "level": { "type": "keyword" },
      "language": { "type": "keyword" },
      "publishedAt": { "type": "date" },
      "priceCents": { "type": "long" },
      "popularity": { "type": "long" },
      "revision": { "type": "long" }
    }
  }
}
~~~

**Hai khối trên là một HTTP request với JSON body.** Kiểm tra tính tương thích với đúng phiên bản Elasticsearch/OpenSearch trước khi dùng production. **dynamic=strict** từ chối field lạ thay vì tạo mapping tùy ý. Khi cần metadata linh hoạt, phải thiết kế schema/giới hạn riêng.

Analyzer ví dụ dùng standard tokenizer, lowercase và asciifolding. Nó hỗ trợ một phần search không dấu, **không phải tokenizer tiếng Việt chuyên biệt**. Các trường hợp từ ghép, chữ **đ**, Unicode và lỗi gõ phải được đo bằng **_analyze** trên server thật.

### 2.2. Mapping sai gây hậu quả gì?

- **status:text** thay vì keyword làm exact term filter có thể không khớp theo ý định.
- **publishedAt:keyword** có thể sắp chuỗi thay vì sắp thời gian; sai khi format không nhất quán.
- **priceCents:keyword** sắp từ điển, không phải thứ tự số học.
- **title chỉ có text** không thích hợp sort exact trực tiếp; dùng **title.raw** khi cần.
- **description:keyword** không mang lại tìm kiếm toàn văn có ích cho cả đoạn mô tả.

Đổi analyzer/kiểu field đã tồn tại thường cần **index version mới và reindex**, không chỉ sửa query.

## 3. Full-text search: analyzer, tokens, relevance

Khi ghi document, **index analyzer** chuyển title/description thành tokens và xây inverted index. Khi tìm kiếm, **search analyzer** xử lý query text để so khớp tokens. Cấu hình hai phía cần tương thích.

~~~mermaid
flowchart LR
    A["Title: Java và bảo mật"] --> B["Index analyzer"]
    B --> C["Indexed tokens"]
    D["Query: java bao mat"] --> E["Search analyzer"]
    E --> F["Query tokens"]
    C --> G["Matching + relevance"]
    F --> G
~~~

### 3.1. Quan sát token bằng _analyze

~~~http
POST /courses_v1/_analyze
Content-Type: application/json
~~~

~~~json
{
  "analyzer": "vi_folded",
  "text": [
    "Java và bảo mật ứng dụng",
    "java bao mat ung dung",
    "Đào tạo"
  ]
}
~~~

Kiểm tra danh sách **token và position** thật trong response. Không đoán rằng asciifolding xử lý mọi ký tự tiếng Việt như mong muốn. Bộ test cần có dấu/không dấu, Unicode combining marks, chữ **đ**, tên riêng và từ ghép.

### 3.2. match: full-text trên một field

~~~json
{
  "query": {
    "match": {
      "title": {
        "query": "java bao mat",
        "operator": "and"
      }
    }
  }
}
~~~

**match** phân tích query thành tokens; **operator=and** yêu cầu các tokens sau phân tích thỏa semantics AND, **không** yêu cầu chúng đứng cạnh nhau. **operator=or** thường cho nhiều kết quả hơn; lựa chọn cần đánh giá precision/recall theo nhu cầu thật.

### 3.3. match_phrase: quan tâm thứ tự và khoảng cách

~~~json
{
  "query": {
    "match_phrase": {
      "title": {
        "query": "bảo mật ứng dụng",
        "slop": 0
      }
    }
  }
}
~~~

**match_phrase** dùng vị trí/thứ tự các tokens đã phân tích; **không phải so khớp raw byte string**. **slop** quy định mức chênh lệch vị trí được phép theo semantics query. Nếu người dùng gõ từ khóa tự do, dùng phrase cứng cho mọi trường hợp có thể làm mất nhiều kết quả đúng.

### 3.4. multi_match: nhiều field, nhiều trọng số

~~~json
{
  "query": {
    "multi_match": {
      "query": "java bao mat",
      "fields": ["title^4", "description"],
      "type": "best_fields",
      "operator": "or"
    }
  }
}
~~~

**title^4** tăng trọng số tiêu đề trong cơ chế relevance; **description** thường đóng góp ít hơn. Không cho client tự gửi tên field hay mức boost bất kỳ; code Java nên chọn các fields đã được duyệt. Các kiểu **best_fields, most_fields, cross_fields, phrase** có semantics khác nhau, không chỉ là các cách viết để “thêm điểm” giống nhau.

### 3.5. _score không phải xác suất

Engine có thể dùng thuật toán như **BM25**. Điểm **_score=7.8 không có nghĩa 78% liên quan**; nó phụ thuộc query, field, thống kê token và cấu hình index. Không so sánh score từ các query khác nhau như đại lượng cố định, cũng không chọn một ngưỡng score cho mọi request khi chưa đo. Nếu hai documents cùng score, cần tie-breaker khi phân trang.

## 4. Exact filter: term, terms, range và exists

Full-text match xác định document liên quan đến câu hỏi, còn **tenant, trạng thái xuất bản và các lựa chọn bắt buộc** phải được thể hiện dưới dạng bộ lọc chính xác. **bool.filter** không đóng góp relevance score, phù hợp với điều kiện “phải đúng, không cần tăng điểm”.

| Điều kiện | Query phù hợp | Ví dụ |
| --- | --- | --- |
| Tenant đã được cấp quyền | term trên keyword | tenantId=org-42 |
| Chỉ khóa học đã công bố | term trên keyword | status=PUBLISHED |
| Một trong nhiều trình độ | terms trên keyword | BEGINNER hoặc INTERMEDIATE |
| Tag cụ thể | term trên keyword array | tags=java |
| Khoảng giá | range trên long | priceCents từ 100000 tới 300000 |
| Khoảng ngày | range trên date | publishedAt trong tháng 11 |
| Có ngày công bố | exists | publishedAt |

### 4.1. term và terms: không giống match

~~~json
{
  "term": {
    "status": "PUBLISHED"
  }
}
~~~

~~~json
{
  "terms": {
    "level": ["BEGINNER", "INTERMEDIATE"]
  }
}
~~~

**term** tìm giá trị chính xác theo semantics đã index, thường dùng cho keyword, numeric hoặc boolean. **terms** diễn tả một trong nhiều giá trị; backend phải kiểm tra danh sách có số lượng và nội dung cho phép. Không dùng term trên **title:text** rồi kỳ vọng nó tự tokenize giống match. Với keyword thường **phân biệt hoa/thường** nếu không có normalizer hoặc cơ chế chuẩn hóa phù hợp; hãy thống nhất enum code ở writer/query.

### 4.2. range: ngày và số có quy tắc

~~~json
{
  "range": {
    "publishedAt": {
      "gte": "2026-11-01T00:00:00Z",
      "lt": "2026-12-01T00:00:00Z"
    }
  }
}
~~~

**gte** là cận dưới gồm điểm đầu, **lt** là cận trên không gồm điểm cuối, phù hợp biểu diễn **[start, end)** qua ranh giới ngày/tháng. Nếu UI nhập ngày theo **Asia/Ho_Chi_Minh**, service cần tính đầu ngày và đầu ngày kế tiếp trong timezone đó rồi chuyển thành Instant để query; không biến một date địa phương thành timestamp UTC cùng số giờ mà không chuyển timezone.

~~~json
{
  "range": {
    "priceCents": {
      "gte": 100000,
      "lte": 300000
    }
  }
}
~~~

Với giá tiền, lưu ở đơn vị nhỏ nguyên, ví dụ **priceCents**, để tránh sort/lọc bằng chuỗi hoặc floating-point khi nghiệp vụ cần độ chính xác. Giá trong search index chỉ là bản sao phục vụ UI; tại bước thanh toán phải kiểm tra nguồn có thẩm quyền.

### 4.3. exists, null và missing

~~~json
{
  "exists": {
    "field": "publishedAt"
  }
}
~~~

**exists** trả document có giá trị đã được index theo mapping/semantics của engine, không nhất thiết đồng nghĩa source JSON có chứa một key. Null, chuỗi bị ignore_above, ignore_malformed, index:false hoặc cấu hình riêng có thể ảnh hưởng. Không suy rằng exists tự xác định “đã xuất bản”; **status=PUBLISHED** và các điều kiện quyền vẫn bắt buộc.

### 4.4. Filter context có luôn nhanh hơn query context?

Điều kiện trong **filter context** không tính relevance và có thể được engine tối ưu/caching trong một số tình huống. Tuy nhiên, nó không bảo đảm mọi filter được cache hoặc luôn rẻ. Một filter **terms** khổng lồ hay **range** ít chọn lọc vẫn có thể đắt. Chọn filter trước hết vì **ngữ nghĩa bắt buộc không tính điểm**, rồi kiểm chứng bằng profiling và load tests.

## 5. Bool query: ghép full-text và exact filters đúng cách

Đây là cấu trúc trung tâm cho một API search nhiều tiêu chí:

~~~http
POST /courses_v1/_search
Content-Type: application/json
~~~

~~~json
{
  "size": 20,
  "track_total_hits": false,
  "_source": [
    "tenantId", "courseId", "title",
    "description", "level", "language", "publishedAt"
  ],
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "java bao mat",
            "fields": ["title^4", "description"],
            "type": "best_fields",
            "operator": "or"
          }
        }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } },
        { "term": { "level": "INTERMEDIATE" } },
        { "term": { "language": "vi" } },
        {
          "range": {
            "publishedAt": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": { "order": "desc" } },
    {
      "publishedAt": {
        "order": "desc",
        "missing": "_last"
      }
    },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Đây là một **request hoàn chỉnh**. Nếu search API sử dụng alias như **courses_read**, đổi path sang alias đã tạo và kiểm chứng nó trỏ tới đúng index mapping. Số lượng và thứ tự sort có ý nghĩa: relevance trước, ngày công bố dùng khi điểm tương đương, courseId làm tie-breaker.

**Giải nghĩa từng thành phần:**

| Thành phần | Tác dụng | Không nên hiểu thành |
| --- | --- | --- |
| **must: multi_match** | Điều kiện full-text và điểm relevance | Một so sánh chuỗi exact |
| **filter: tenantId** | Ranh giới dữ liệu đã được cấp quyền | Cơ chế xác thực người dùng |
| **filter: status** | Chỉ document PUBLISHED | Bằng chứng source vẫn PUBLISHED ngay hiện tại |
| **filter: level/language/date** | Lọc đúng facet/range | Tăng điểm relevance |
| **sort: _score DESC** | Sắp theo độ liên quan | Một phần trăm chất lượng |
| **sort: publishedAt DESC** | Ưu tiên mới hơn khi _score bằng nhau | Luôn ưu tiên mới hơn bất kể relevance |
| **sort: courseId ASC** | Tie-breaker trong một tenant | Global uniqueness không phụ thuộc tenant |
| **size: 20** | Số hit trả ở response | Giới hạn toàn bộ công việc nội bộ là 20 docs |
| **_source** | Chỉ lấy các trường hiển thị | Chính sách quyền field đầy đủ |

### 5.1. bool.must, filter, should và must_not

| Clause | Cần match? | Đóng góp score? | Trường hợp thường gặp |
| --- | --- | --- | --- |
| **must** | Có | Có trong query context | Full-text match |
| **filter** | Có | Không | Tenant/status/level/date |
| **should** | Phụ thuộc minimum_should_match | Có khi ở query context | Ưu tiên khóa học có tag khớp |
| **must_not** | Document không được match clause đó | Không | Loại bản ghi bị cấm/ẩn theo quy tắc đã duyệt |

Một chi tiết dễ sai: khi bool query **có must hoặc filter**, những **should** đơn lẻ thường có **minimum_should_match mặc định bằng 0**; nghĩa là chúng chỉ tăng điểm, không nhất thiết bắt buộc. Với bool query **chỉ có should** và không có must/filter, mặc định thường yêu cầu ít nhất một should. Nếu nghiệp vụ bắt buộc một trong hai điều kiện, hãy đặt **minimum_should_match** rõ ràng.

### 5.2. should để boost kết quả chứ không mở rộng quyền

Ví dụ ưu tiên document có tag **security**, vẫn chỉ tìm trong tenant và trạng thái công khai:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "java" } }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ],
      "should": [
        {
          "term": {
            "tags": {
              "value": "security",
              "boost": 2.0
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

**tags** là keyword array; term boost tăng điểm khi tag khớp nhưng không tự cho phép PRIVATE course xuất hiện vì hai filters vẫn bắt buộc. Không đặt tenantId vào **should** nếu tenant là ranh giới phải luôn giữ: điều đó có thể làm lộ document khác tenant khi minimum_should_match không ép đủ.

### 5.3. must_not không thay authorization

~~~json
{
  "bool": {
    "filter": [
      { "term": { "tenantId": "org-42" } },
      { "term": { "status": "PUBLISHED" } }
    ],
    "must_not": [
      { "term": { "tags": "restricted" } }
    ]
  }
}
~~~

Đây là **một object bool query** dùng trong field query, không phải request độc lập. Nếu một tag bảo mật chưa được index hoặc một event PRIVATE chưa được đồng bộ, must_not không thể bảo vệ tuyệt đối quyền nội dung. Business authorization phải được xác nhận ở entrypoint và tại nguồn có thẩm quyền cho các hành động nhạy cảm.

### 5.4. Khi query text rỗng, đừng tạo match mơ hồ

Nếu UI không gửi q hoặc q chỉ toàn khoảng trắng, adapter nên chọn query **match_all trong phạm vi filters** và sắp theo ngày hoặc cấu hình khám phá mặc định. Không nhận q rỗng rồi kỳ vọng multi_match luôn trả hành vi người dùng mong muốn.

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        { "match_all": {} }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "sort": [
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Với truy vấn không có text, xếp theo **_score** không mang nhiều ý nghĩa; thay bằng ngày/mức phổ biến theo contract của UI.

## 6. Chọn sort theo mục tiêu sản phẩm

Cùng một tập filters nhưng ba cách sort sẽ tạo trải nghiệm khác nhau:

| UI sort | DSL sort | Khi phù hợp |
| --- | --- | --- |
| **RELEVANCE** | _score DESC, publishedAt DESC, courseId ASC | Có query text thực |
| **NEWEST** | publishedAt DESC, courseId ASC | Khám phá nội dung mới |
| **PRICE_LOW_TO_HIGH** | priceCents ASC, courseId ASC | Người mua so giá |
| **POPULARITY** | popularity DESC, courseId ASC | Gợi ý phổ biến |
| **TITLE_A_TO_Z** | title.raw ASC, courseId ASC | Danh sách chữ cái theo exact keyword |

### 6.1. Sort theo relevance

~~~json
{
  "sort": [
    { "_score": { "order": "desc" } },
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Khi sort bằng _score, bạn đang chọn thứ tự theo mức liên quan của query. **_score có thể khác giữa index versions hoặc sau thay đổi analyzer**, nên không lưu nó làm một dữ liệu nghiệp vụ lâu dài. Để quan sát cải thiện relevance, nên đánh giá trên cùng bộ truy vấn và tập documents có nhãn đánh giá.

### 6.2. Sort ngày, giá và field keyword

~~~json
{
  "sort": [
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

~~~json
{
  "sort": [
    { "priceCents": { "order": "asc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

~~~json
{
  "sort": [
    { "title.raw": { "order": "asc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

**title.raw** sắp theo giá trị keyword đã index, **không mặc nhiên là thứ tự từ điển đúng ngôn ngữ Việt**. Nếu UI cần thứ tự chữ cái theo locale (dấu, hoa/thường, đ), hãy thiết kế normalization/collation riêng hoặc một sort key đã tính theo quy tắc sản phẩm, sau đó kiểm thử kỹ; không suy rằng lowercase/asciifolding trên text field thay thế collation.

### 6.3. Nếu sort theo field khác, điểm _score còn được tính không?

Khi sort chỉ theo field, engine có thể không tính/không trả _score giống khi sort relevance, tùy query và cấu hình như **track_scores**. API không nên suy rằng mọi hit đều có score số hợp lệ; **_score có thể null**. Nếu UI muốn vừa sort theo giá, vừa hiển thị điểm relevance, cần đánh giá **track_scores** và chi phí.

### 6.4. Không dùng raw sort expression từ HTTP

Một request như **sort=PRICE_LOW_TO_HIGH** nên được parse thành enum rồi chọn field/hướng sort **do backend khai báo**. Không chèn chuỗi sortField từ người dùng vào JSON DSL hay cho client tự gửi script sort. Nếu field không được index/không có doc values phù hợp, phải sửa schema/query contract, không bật fielddata hoặc runtime script không kiểm soát chỉ để tránh lỗi.

## 7. Missing fields, giá trị đa trị và thứ tự xác định

### 7.1. Missing giá trị

Một số khóa học cũ chưa có **publishedAt**. Nếu sort không định nghĩa missing, vị trí của chúng có thể gây ngạc nhiên hoặc khác với contract UI. Chọn tường minh:

~~~json
{
  "publishedAt": {
    "order": "desc",
    "missing": "_last"
  }
}
~~~

**_last** đưa giá trị thiếu về cuối theo lựa chọn trên. Nếu nghiệp vụ yêu cầu những khóa học chưa published **không bao giờ được xuất hiện**, phải dùng filter **status=PUBLISHED** và bảo đảm projection đúng, không dùng sort missing để che lỗi visibility.

### 7.2. Giá trị nhiều phần tử

Nếu document có **pricesByRegion** dạng mảng số hoặc **ratings** nhiều giá trị và bạn sort trực tiếp theo field multi-valued, engine cần một **sort mode** như min/max/avg theo kiểu field và khả năng version. Ví dụ:

~~~json
{
  "sort": [
    {
      "ratings": {
        "order": "desc",
        "mode": "max",
        "missing": "_last"
      }
    }
  ]
}
~~~

Đây là **fragment minh họa** chỉ phù hợp nếu field ratings có mapping kiểu số tương ứng; không áp cho document ví dụ đầu bài nếu nó chưa có field. **mode=max** lấy giá trị lớn nhất trong mảng cho sorting, không đồng nghĩa rating tổng hợp do domain định nghĩa. Trong một số trường hợp nên tính và index sẵn **ratingSummary** thay vì dựa vào mảng lớn và sort mode.

### 7.3. Nested sort không giống sort trên object array

Với mảng objects lồng nhau, nếu cần sort dựa trên điểm của instructor thuộc đúng role/tenant, phải xác định mapping **nested** và cấu hình nested sort/filter tương ứng; không chỉ viết **instructors.rating** như một field phẳng rồi kỳ vọng quan hệ giữa các object còn nguyên.

### 7.4. Vì sao cần tie-breaker?

Giả sử hai course đều:

~~~text
_score      = 4.87
publishedAt = 2026-11-29T09:00:00Z
~~~

Nếu chỉ sort theo hai trường trên, thứ tự giữa chúng có thể phụ thuộc shard/segment và thay đổi giữa các request. Thêm **courseId:keyword** làm khóa cuối cho thứ tự xác định trong một tenant. Nếu tìm qua nhiều tenant được cấp quyền và courseId có thể trùng, cần một **global sortable document key** riêng đã được index (ví dụ tenantCourseKey:keyword) làm tie-breaker.

**Tie-breaker không tạo snapshot bất biến.** Khi document được thêm, xóa hoặc điểm relevance thay đổi giữa các trang, kết quả vẫn có thể dịch chuyển. Pagination cần một chiến lược riêng.

## 8. Phân trang: from/size, search_after và PIT

Khi UI chỉ đọc vài trang đầu, có thể dùng **from + size**:

~~~json
{
  "from": 20,
  "size": 20,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "sort": [
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Đây là trang có offset 20, kích thước 20. Engine thường phải xử lý các kết quả trước vị trí offset, nên **deep pagination có thể tốn CPU/heap**. Elasticsearch/OpenSearch có giới hạn cửa sổ kết quả như **index.max_result_window** theo cấu hình; không mặc định UI nhảy trang thứ 1000 bằng from+size sẽ chạy nhanh hoặc được phép.

### 8.1. search_after dựa trên sort của hit cuối

Giả sử response hit cuối có:

~~~json
{
  "_id": "org-42.course-098",
  "_source": {
    "tenantId": "org-42",
    "courseId": "course-098",
    "publishedAt": "2026-11-20T09:00:00Z"
  },
  "sort": [
    1795165200000,
    "course-098"
  ]
}
~~~

**Mảng sort trong response chỉ là minh họa kiểu số và chuỗi**; mỗi server/format có thể trả giá trị sort ngày khác nhau. Không tự dựng sort array từ _source bằng cách đoán milliseconds, timezone hoặc normalizer.

Request trang sau:

~~~json
{
  "size": 20,
  "search_after": [
    1795165200000,
    "course-098"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "sort": [
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

**search_after** phải được gửi kèm cùng query/filter/sort, với đúng số phần tử, thứ tự và kiểu giá trị như response sort của hit cuối. Không cho client thay giá trị để nhảy sang tenant khác hoặc lấy tài liệu bị ẩn. Nếu request ban đầu sort theo **_score, publishedAt, courseId**, continuation cũng phải chứa **cả ba** giá trị sort do engine trả về.

### 8.2. Vì sao cần Point in Time (PIT)?

Khi index đang cập nhật liên tục, hai request search có thể quan sát những trạng thái khác nhau. Một document đổi title có thể thay score; một course mới được xuất bản có thể chen vào đầu danh sách. **Tie-breaker và search_after không tự bảo đảm snapshot**.

PIT, khi sản phẩm/phiên bản hỗ trợ, giúp các trang search tham chiếu một góc nhìn index nhất quán trong **thời hạn keep_alive**. Cách dùng khái niệm:

~~~text
1. Mở PIT cho index/alias được phép.
2. Query trang đầu với PIT + sort đã duyệt.
3. Lấy sort values từ hit cuối.
4. Query trang tiếp cùng PIT (hoặc PIT ID mới nhất nếu API trả lại).
5. Gia hạn/đóng PIT theo hợp đồng; hết hạn thì token không dùng được.
~~~

**PIT không phải transaction snapshot liên cơ sở dữ liệu** với MongoDB/Cassandra. Trong search engine, PIT tiêu thụ tài nguyên nên không giữ vô hạn. Cú pháp endpoint, PIT ID và cách dùng tie-breaker như **_shard_doc** tùy Elasticsearch/OpenSearch và phiên bản; khi dùng thật phải kiểm tra tài liệu/API tương thích. Nếu PIT không được hỗ trợ hoặc không đủ hiệu năng, cần một chiến lược consistency/pagination khác có giới hạn rõ.

### 8.3. Continuation token HTTP cần gắn với query contract

Một token cho ứng dụng thường chứa hoặc tham chiếu:

- Tenant đã qua authorization, visibility scope và user/group constraints.
- Query text đã chuẩn hóa cùng level/language/range/tags.
- **Sort mode**, pageSize và mảng sort values.
- Alias/index version và PIT identifier nếu sử dụng.
- Hạn dùng, chữ ký chống sửa hoặc state lưu server-side.

Không coi raw sort values hay PIT ID là chứng chỉ cấp quyền. Mỗi request trang tiếp vẫn phải kiểm tra user/tenant. Khi token bị thay đổi, hết hạn hoặc không khớp query, trả validation error thích hợp; không lặng lẽ bỏ token rồi trả trang đầu khiến client hiểu sai.

### 8.4. Total hits không phải lúc nào là con số chính xác

Trong response, **hits.total** có thể có trường **value** và **relation** như **eq** hoặc **gte** tùy cấu hình/phiên bản. Không hiển thị “chính xác 10.000 khóa học” nếu response biểu diễn một ngưỡng tối thiểu. Nếu UI cần tổng số chính xác, xem **track_total_hits=true** và chi phí; nếu chỉ cần biết còn trang sau thì có thể thiết kế cách trả khác phù hợp.

## 9. Facet và post_filter: cùng một query có thể có hai tập kết quả

UI vừa hiển thị danh sách sau lọc tag, vừa muốn đếm số course theo mọi tag để người dùng chuyển lựa chọn. Cần phân biệt:

- **query.filter**: những ràng buộc ảnh hưởng cả hits và aggregations, ví dụ tenant, status, text query, quyền.
- **post_filter**: lọc hits sau giai đoạn aggregations theo semantics của engine; dùng có chủ ý khi facet counts cần tính trước một lựa chọn UI cụ thể.
- **aggregation filter**: chủ động xác định tập documents được đếm cho từng facet.

### 9.1. Ví dụ facets theo level, có chọn tag cho hits

~~~json
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "java" } }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "post_filter": {
    "term": { "tags": "security" }
  },
  "aggs": {
    "levels": {
      "terms": {
        "field": "level",
        "size": 10
      }
    }
  },
  "sort": [
    { "_score": { "order": "desc" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

Trong ví dụ này, **hits** chỉ gồm tag security sau post_filter; **aggregation levels** được tính trong tập match query và tenant/status, không chỉ các hits cuối đã chọn tag. Đây có thể là điều UI cần để hiển thị các lựa chọn facet rộng hơn, nhưng nếu UI kỳ vọng counts của chính tập hits đã lọc security, phải đặt điều kiện tags vào **query.filter** hoặc aggregation tương ứng.

**Tuyệt đối không đưa tenant/visibility chỉ vào post_filter khi muốn bảo vệ aggregations.** Facets/counts có thể tiết lộ sự tồn tại dữ liệu tenant khác ngay cả khi hits đã được lọc. Quy tắc quyền phải nằm trong tập dữ liệu áp cho **toàn bộ search và mọi aggregation**.

### 9.2. Aggregation không phải một database GROUP BY không giới hạn

terms aggregation trên một field keyword cardinality cao có thể tiêu tốn memory/CPU; **size=10** giới hạn số buckets trả theo cấu hình, không biến một aggregation phức tạp thành miễn phí. Nếu muốn phân trang qua nhiều unique values, cân nhắc **composite aggregation** khi được hỗ trợ và biết continuation semantics. Với thống kê kế toán/chính xác cao từ nguồn giao dịch, index tìm kiếm không tự là authority khi có indexing lag.

### 9.3. Nested aggregation phải phản ánh mapping

Nếu một course chứa mảng objects instructor và query cần đếm instructor thuộc cùng role/tenant, dùng mapping **nested** với nested query/aggregation phù hợp. Với object array thông thường, điều kiện từ các object khác nhau có thể bị trộn; đây là lỗi semantics không thể sửa chỉ bằng thêm filter.

## 10. Điều chỉnh ranking mà không phá exact filters

Không phải mọi khóa học chứa “Java” đều hữu ích như nhau. UI có thể ưu tiên:

- Tiêu đề khớp chính xác/tốt hơn mô tả.
- Cụm từ nằm cạnh nhau (phrase).
- Khóa học mới được xuất bản.
- Khóa học có rating/popularity tốt nhưng không cho phép tín hiệu này lấn hoàn toàn relevance.

### 10.1. Boost phrase như một điều kiện should

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "java bảo mật",
            "fields": ["title^4", "description"]
          }
        }
      ],
      "should": [
        {
          "match_phrase": {
            "title": {
              "query": "java bảo mật",
              "boost": 3.0
            }
          }
        }
      ],
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  }
}
~~~

**match_phrase trong should chỉ là một tín hiệu tăng điểm** khi bool vẫn có must/filter và không ép minimum_should_match > 0. Nếu sản phẩm yêu cầu chính xác cụm từ, phải đặt điều kiện phrase trong must hoặc một query shape khác, không chỉ tăng boost.

### 10.2. Function score và tín hiệu business

Một số triển khai sử dụng **function_score**, field_value_factor, decay theo ngày hoặc boosting khác để thêm popularity/freshness. Đó là một quyết định ranking product có thể hợp lý, nhưng:

- Phải xét scale/normalization của popularity và ngày.
- Không để popularity rất lớn khiến nội dung không liên quan chiếm vị trí đầu.
- Không cho user tự nhập script hoặc hệ số vô hạn.
- **Tenant/status/visibility filters luôn bắt buộc**, dù ranking đổi.
- Kiểm thử bằng tập đánh giá relevance có nhãn; theo dõi nDCG@k, precision@k, mức đa dạng và trải nghiệm người học.

Trong hệ thống quy mô nhỏ, bắt đầu bằng **multi_match + boost title + sort** đơn giản thường dễ giải thích và điều chỉnh hơn một công thức xếp hạng phức tạp.

## 11. Hiệu năng: cần đúng mapping, query shape và dữ liệu

| Hiện tượng | Nguyên nhân cần kiểm tra |
| --- | --- |
| Query trả quá nhiều tài liệu không liên quan | operator=or, analyzer/fuzziness quá rộng, boost chưa phù hợp |
| Không tìm được câu có dấu/không dấu | Index/search analyzer, mapping, Unicode, chưa reindex |
| Sort theo title lỗi | Dùng text thay vì keyword sort field, doc values |
| Query rất chậm khi offset lớn | from/size deep pagination |
| Facet mất nhiều CPU | Cardinality cao, nhiều buckets, nested aggregation |
| Range ngày sai | Mapping date, timezone/format và ranh giới [start,end) |
| Kết quả trang trước/sau trùng | Sort thiếu tie-breaker, index thay đổi không có PIT |
| Cùng q mà ranking đổi sau deploy | Mapping/analyzer, index stats, boost/query shape thay đổi |
| Lọc tenant xong vẫn thấy dữ liệu khác | Query builder thiếu filter hoặc source/projection sai, quyền không được kiểm tra |
| API trả hit stale | CDC/outbox lag, refresh NRT, reindex chưa bắt kịp |
| Trả payload quá lớn | _source không giới hạn, description dài, pageSize lớn |

Tính năng **profile/explain** của search engine có thể giúp tìm nguyên nhân kế hoạch và điểm. Dùng trên môi trường kiểm thử hoặc với kiểm soát chặt vì profiling có chi phí. Không suy rằng một query nhanh trên index 30 documents sẽ nhanh trên hàng triệu documents và nhiều shard.

### 11.1. Không dùng wildcard/regex/fuzzy vô hạn để “tăng chất lượng”

Wildcard leading, regex phức tạp, fuzziness trên từ rất ngắn và quá nhiều must/should clauses có thể làm tăng query expansion và chi phí. Hãy có query budget: giới hạn độ dài q, số tokens, pageSize, range, loại operator và deadline. Nếu cần autocomplete, cân nhắc schema dành cho search-as-you-type/edge n-gram/suggester tương thích server, không bật wildcard cho mọi request.

### 11.2. Filter có làm kết quả luôn chính xác theo source?

**Không.** Exact filter trên index chỉ chính xác **đối với trạng thái tài liệu đã được index**. Nếu khóa học vừa chuyển từ PUBLISHED sang PRIVATE ở source nhưng event chưa đến search index, bool.filter status=PUBLISHED vẫn có thể trả hit cũ. Tại API cấp quyền truy cập nội dung, phải kiểm tra source hiện hành; với catalogue công khai cần đánh giá SLO indexing lag, projection scope và chính sách fail-closed cho dữ liệu nhạy cảm.

## 12. Java: xây Query DSL từ DTO và enum an toàn

Một API Java không nên nhận nguyên **Query DSL**, **tên index**, **field sort**, **script**, **query_string expression** hoặc một danh sách clauses tùy ý từ HTTP user. Thay vào đó, khai báo hợp đồng:

~~~text
GET /courses/search?q=java&level=INTERMEDIATE&sort=RELEVANCE&size=20

User identity:
  -> kiểm tra quyền
  -> authorizedTenantId = "org-42"

Allowed sort:
  RELEVANCE | NEWEST | PRICE_ASC | POPULAR | TITLE_ASC
Allowed level:
  BEGINNER | INTERMEDIATE | ADVANCED
Allowed language:
  vi | en
Required filter:
  tenantId đã được cấp quyền
  status = PUBLISHED
~~~

### 12.1. Jackson builder: field và cấu trúc do server kiểm soát

Ví dụ Java 17+ dùng Jackson để tạo JSON AST, không nối raw text của người dùng vào chuỗi Query DSL:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.time.Instant;

public final class CourseSearchQueryBuilder {
    public enum Sort {
        RELEVANCE, NEWEST, PRICE_ASC, POPULAR, TITLE_ASC
    }

    public enum Level {
        BEGINNER, INTERMEDIATE, ADVANCED
    }

    public record Input(
        String queryText,
        Level level,
        String language,
        Instant publishedFrom,
        Instant publishedTo,
        Sort sort,
        int pageSize
    ) {}

    private final ObjectMapper mapper;

    public CourseSearchQueryBuilder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public ObjectNode firstPage(
            String authorizedTenantId, Input input) {

        if (authorizedTenantId == null
                || authorizedTenantId.isBlank()
                || input == null || input.sort() == null) {
            throw new IllegalArgumentException(
                "Thiếu tenant hoặc query contract");
        }
        if (input.pageSize() < 1 || input.pageSize() > 50) {
            throw new IllegalArgumentException("pageSize 1..50");
        }

        String text = input.queryText() == null
            ? ""
            : input.queryText().trim();
        if (text.length() > 200) {
            throw new IllegalArgumentException("Query quá dài");
        }
        if (input.sort() == Sort.RELEVANCE
                && text.isBlank()) {
            throw new IllegalArgumentException(
                "Sort relevance cần từ khóa");
        }

        if (input.language() != null
                && !input.language().equals("vi")
                && !input.language().equals("en")) {
            throw new IllegalArgumentException(
                "Ngôn ngữ không hỗ trợ");
        }

        Instant from = input.publishedFrom();
        Instant to = input.publishedTo();
        if (from != null && to != null
                && !from.isBefore(to)) {
            throw new IllegalArgumentException(
                "Khoảng thời gian không hợp lệ");
        }

        ObjectNode root = mapper.createObjectNode();
        root.put("size", input.pageSize());
        root.put("track_total_hits", false);

        ArrayNode source = root.putArray("_source");
        source.add("tenantId");
        source.add("courseId");
        source.add("title");
        source.add("publishedAt");
        source.add("priceCents");

        ObjectNode bool =
            root.putObject("query").putObject("bool");
        ArrayNode filters = bool.putArray("filter");

        filters.addObject().putObject("term")
            .put("tenantId", authorizedTenantId);
        filters.addObject().putObject("term")
            .put("status", "PUBLISHED");

        if (input.level() != null) {
            filters.addObject().putObject("term")
                .put("level", input.level().name());
        }
        if (input.language() != null) {
            filters.addObject().putObject("term")
                .put("language", input.language());
        }
        if (from != null || to != null) {
            ObjectNode range = filters.addObject()
                .putObject("range")
                .putObject("publishedAt");
            if (from != null) {
                range.put("gte", from.toString());
            }
            if (to != null) {
                range.put("lt", to.toString());
            }
        }

        if (!text.isBlank()) {
            ObjectNode multi = bool.putArray("must")
                .addObject().putObject("multi_match");
            multi.put("query", text);
            multi.put("type", "best_fields");
            ArrayNode fields = multi.putArray("fields");
            fields.add("title^4");
            fields.add("description");
        }

        ArrayNode sorts = root.putArray("sort");
        switch (input.sort()) {
            case RELEVANCE -> {
                sorts.addObject().putObject("_score")
                    .put("order", "desc");
                fieldSort(sorts, "publishedAt", "desc");
            }
            case NEWEST -> fieldSort(
                sorts, "publishedAt", "desc");
            case PRICE_ASC -> fieldSort(
                sorts, "priceCents", "asc");
            case POPULAR -> fieldSort(
                sorts, "popularity", "desc");
            case TITLE_ASC -> fieldSort(
                sorts, "title.raw", "asc");
        }
        fieldSort(sorts, "courseId", "asc");
        return root;
    }

    private static void fieldSort(
            ArrayNode sorts, String field, String direction) {
        sorts.addObject().putObject(field)
            .put("order", direction)
            .put("missing", "_last");
    }
}
~~~

**Đây là một class minh họa có thể đặt vào adapter Java**, với Jackson đã có trong dependencies. Những gì nó bảo vệ:

- **tenantId** lấy từ tham số có hợp đồng **authorizedTenantId** và luôn được thêm vào bool.filter; entrypoint phải thực hiện authorization thực tế.
- **status=PUBLISHED** luôn có trong query; không cho HTTP client sửa.
- **level** là enum; **language** bị giới hạn; **pageSize** từ 1 đến 50; **q** có trần độ dài.
- **publishedFrom/To** là Instant; kiểm tra ranh giới hợp lệ.
- Chỉ **năm sort shapes** do backend định nghĩa; không có raw sort field.
- **Query text** được Jackson encode thành JSON value, không thể tự tạo field DSL mới.
- Với query text rỗng, query chỉ có filters và phải chọn sort khác RELEVANCE.

**Những gì nó chưa làm:** không xác thực quyền tenant (caller có thể giả truyền một tenant khác nếu không có lớp security), không áp rate limit/timeout, không hỗ trợ continuation, không map response, không dự đoán ranking, không bảo đảm server/client/API tương thích. Ngoài ra, số ký tự **200** không bằng số token hay độ phức tạp query; hệ thống lớn có thể cần giới hạn thêm lượng tokens/clauses.

### 12.2. Ví dụ gọi builder

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;

var builder = new CourseSearchQueryBuilder(
    new ObjectMapper());

var request = new CourseSearchQueryBuilder.Input(
    "java bảo mật",
    CourseSearchQueryBuilder.Level.INTERMEDIATE,
    "vi",
    Instant.parse("2026-11-01T00:00:00Z"),
    Instant.parse("2026-12-01T00:00:00Z"),
    CourseSearchQueryBuilder.Sort.RELEVANCE,
    20
);

var body = builder.firstPage("org-42", request);
System.out.println(body.toPrettyString());
~~~

Đây là fragment đặt trong ứng dụng/test có dependencies Java/Jackson. **“org-42”** là giá trị ví dụ; trong API thật phải được cấp quyền trước khi builder nhận. Với người dùng chọn NEWEST, cùng filters và q có thể giữ nguyên nhưng sort không còn phụ thuộc score.

### 12.3. HTTP request tới index alias

JSON từ builder được gửi qua official **Elasticsearch Java API Client**, **OpenSearch Java Client** tương thích version, hoặc một HTTP adapter có TLS/auth/timeout. Wire request:

~~~http
POST /courses_read/_search
Content-Type: application/json
~~~

Body là JSON từ **builder.firstPage**. Alias **courses_read** phải do deployment/configuration xác định và chỉ vào index có mapping phù hợp. Không nhận host, index name hay raw URL từ query parameter người dùng; nếu làm vậy có thể gây truy cập sai index, sai quyền hoặc SSRF.

**Client Elasticsearch và client OpenSearch không phải lúc nào hoán đổi được**. Cần pin versions, kiểm tra DSL features (PIT, analyzers, query options), TLS/auth và integration test với server phiên bản đang triển khai. Ví dụ ở đây dùng Jackson để phơi bày DSL độc lập SDK.

### 12.4. Ví dụ HTTP transport Java ở mức minh họa

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public final class SearchGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI endpoint;

    public SearchGateway(
            HttpClient http, ObjectMapper mapper,
            URI trustedSearchEndpoint) {
        this.http = http;
        this.mapper = mapper;
        // Ví dụ: https://search.example/courses_read/_search
        this.endpoint = trustedSearchEndpoint;
    }

    public String execute(ObjectNode queryBody)
            throws IOException, InterruptedException {
        String body = mapper.writeValueAsString(queryBody);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(endpoint)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(4))
            .POST(HttpRequest.BodyPublishers.ofString(
                body, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

        int status = response.statusCode();
        if (status == 429 || status >= 500) {
            throw new IllegalStateException(
                "Search backend unavailable: HTTP " + status);
        }
        if (status < 200 || status >= 300) {
            throw new IllegalArgumentException(
                "Search rejected: HTTP " + status);
        }
        return response.body();
    }
}
~~~

**Đây chưa phải production-grade transport**: chưa có auth (basic/API key/OIDC/SigV4 tùy môi trường), bảo đảm TLS certificate, connect timeout, pool/retry budget, typed errors, response size limit, async control, logging scrub và circuit breaker. URL phải đến từ cấu hình tin cậy, không nhận input HTTP tùy ý. Đối với managed service yêu cầu AWS SigV4, HttpClient bình thường **không tự ký request**.

**Không bắt tất cả exception rồi trả danh sách rỗng**: response hợp lệ 0 hits là kết quả nghiệp vụ; timeout/429/503/403/mapping error là những trạng thái khác nhau cần phân loại.

## 13. Map response và lưu sort continuation chính xác

Một search hit có thể có:

~~~json
{
  "_index": "courses_v1",
  "_id": "org-42.course-100",
  "_score": 5.21,
  "_source": {
    "tenantId": "org-42",
    "courseId": "course-100",
    "title": "Java và bảo mật ứng dụng",
    "publishedAt": "2026-11-29T09:00:00Z",
    "priceCents": 250000
  },
  "sort": [
    5.21,
    1795942800000,
    "course-100"
  ]
}
~~~

Đây là **response hit minh họa**, trong đó sort fields có ba giá trị. Không tự suy rằng ngày luôn được trả dưới dạng epoch millis, hoặc _score luôn có số khi sort theo một field khác.

Một DTO Java phù hợp:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public record CourseHit(
    String courseId,
    String title,
    Instant publishedAt,
    Double score
) {}

public record CourseHitsPage(
    List<CourseHit> items,
    JsonNode lastSort
) {}

public final class CourseHitDecoder {
    private final ObjectMapper mapper;

    public CourseHitDecoder(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public CourseHitsPage decode(
            String json, String authorizedTenant)
            throws IOException {
        JsonNode root = mapper.readTree(json);
        JsonNode hits = root.path("hits").path("hits");
        if (!hits.isArray()) {
            throw new IllegalStateException(
                "Invalid search response");
        }

        List<CourseHit> results = new ArrayList<>();
        JsonNode lastSort = null;
        for (JsonNode hit : hits) {
            JsonNode source = hit.path("_source");
            if (!authorizedTenant.equals(
                    source.path("tenantId").asText())) {
                throw new IllegalStateException(
                    "Cross-tenant search contract violated");
            }
            JsonNode score = hit.path("_score");
            Double scoreValue = score.isNumber()
                ? score.asDouble()
                : null;

            JsonNode dateNode = source.path("publishedAt");
            Instant date = dateNode.isTextual()
                ? Instant.parse(dateNode.asText())
                : null;

            results.add(new CourseHit(
                source.path("courseId").asText(),
                source.path("title").asText(),
                date,
                scoreValue
            ));

            JsonNode sort = hit.path("sort");
            lastSort = sort.isArray()
                ? sort.deepCopy()
                : null;
        }
        return new CourseHitsPage(
            List.copyOf(results), lastSort);
    }
}
~~~

**Điểm quan trọng:** decoder giữ nguyên **JsonNode sort values** từ response, không tự chuyển chúng thành timestamp text hoặc một giá trị double đã làm tròn. Cấu trúc response và mapping phải được validate theo contract; ví dụ này còn đơn giản hóa cách xử lý thiếu title/courseId và chưa thiết kế cursor mã hóa/ký.

Trong API hoàn chỉnh, chỉ trả continuation token nếu còn khả năng trang sau theo hợp đồng; một mảng sort của hit cuối chưa tự chứng minh chắc chắn còn kết quả. Có thể lấy **pageSize+1** hits rồi chỉ trả pageSize, hoặc thiết kế phương án next-page đúng với search_after/PIT và giới hạn cửa sổ.

**Decoder check tenant là hàng rào phát hiện sai contract**, không phải thay thế authorization và query filter. Một server thiếu filter có thể đã thực hiện search ngoài phạm vi trước khi decoder phát hiện.

## 14. Tenant, quyền truy cập và dữ liệu nhạy cảm

Một ứng dụng đa tổ chức lưu courses của nhiều tenant trong cùng search index. Bộ lọc **tenantId** là bắt buộc, nhưng không tự biết user HTTP thuộc tổ chức nào.

~~~text
Request: /orgs/org-B/courses/search?q=java
Authenticated user: thành viên org-A

SAI:
  tenantId = route org-B
  -> query filter tenantId=org-B
  -> search trả dữ liệu org-B.

ĐÚNG:
  authenticate user
  -> authorize quyền xem catalogue org-B
  -> khi có quyền mới build query tenantId=org-B
  -> thêm status/visibility filters
  -> search + map DTO.
~~~

Không chỉ kết quả chính cần ràng buộc tenant: **autocomplete, suggest, related courses, facets, total hits, aggregations, export, multi-search, pagination token, PIT và vector/hybrid search** cũng cần đúng phạm vi. Nếu tenant chỉ nằm trong **post_filter**, hits có thể đã lọc nhưng **aggregations vẫn tính trên dữ liệu khác tenant**.

### 14.1. Đừng gửi raw document khi không cần

Giới hạn danh sách fields trong **_source** là cần thiết cho payload, nhưng nó **không tự tạo quyền truy cập** nếu credential có thể đọc index chứa dữ liệu nhạy cảm. Search projection nên tránh lưu PII không cần thiết. Với field/document-level security, kiểm tra tính năng, license/edition và version của Elasticsearch/OpenSearch thực tế; không mặc định chúng luôn có sẵn.

### 14.2. Indexing lag và quyền hiện hành

Khóa học chuyển từ PUBLISHED sang PRIVATE tại nguồn lúc 10:00; event tới index muộn. Vào 10:00:02, filter status=PUBLISHED vẫn có thể thấy hit cũ. Vì thế:

1. Search API chỉ trả metadata phù hợp với quyền/visibility policy.
2. Endpoint tải video, ghi danh hoặc thanh toán phải kiểm tra **source-of-truth và authorization hiện hành**.
3. Indexer xử lý delete/private events, revision, event đến sai thứ tự để không hồi sinh tài liệu đã ẩn.
4. Với metadata nhạy cảm, cân nhắc public index chỉ có document công khai và fail-closed khi cần freshness mạnh.

**Exact filter đúng về cú pháp không giải quyết indexing lag.** Tính nhất quán và quyền là hai yêu cầu độc lập.

## 15. Phân loại lỗi và tối ưu vận hành

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| “bao mat” không thấy “bảo mật” | Index/search analyzer khác nhau | Kiểm tra _analyze, reindex nếu mapping đổi |
| Term title không khớp | title là text đã analyze | Dùng match hoặc keyword subfield |
| Filter status sai case | keyword thiếu chuẩn hóa | Chuẩn hóa enum ở writer/query |
| Sort theo title lỗi | Sort text không có mapping phù hợp | Dùng title.raw hoặc sort key riêng |
| Giá sắp sai | Trường giá là keyword | Map thành numeric |
| PRIVATE còn trong results | Event lag hoặc thiếu filter | Kiểm tra quyền/source, pipeline |
| Hits trùng giữa các trang | Sort thiếu tie-breaker/dữ liệu thay | Sort ổn định, search_after/PIT |
| publishedAt null bị xếp đầu | Chưa có missing policy | missing=_last, backfill khi cần |
| Facets lộ dữ liệu tenant khác | Tenant chỉ ở post_filter/agg sai | Áp tenant filter vào phạm vi aggregations |
| Score null khi sort theo giá | Không tính score trong field sorting | Xử lý null, cân nhắc track_scores |
| Search rất chậm | Wildcard/fuzziness, deep offset, facets rộng | Giới hạn query budget, benchmark |
| Query q rỗng gây lỗi | Query builder thiếu browse mode | Filter-only và sort NEWEST |
| Dữ liệu cũ tìm không dấu sai | Đổi analyzer nhưng chưa reindex | Index v2, backfill, alias swap |

### 15.1. Không coi mọi lỗi search là 0 hits

| Kết quả/lỗi | Đường xử lý |
| --- | --- |
| **0 hits với response hợp lệ** | Danh sách rỗng theo hợp đồng |
| **400 query DSL/mapping** | Sửa code/validation/index, không retry vô hạn |
| **401/403** | Điều tra credential/authorization, không fallback admin |
| **404 index/alias** | Lỗi deploy hoặc cấu hình |
| **429/503 tạm thời** | Retry có giới hạn, backoff/jitter và giới hạn concurrency |
| **Timeout** | Retry đọc nếu phù hợp budget; không che lỗi |
| **Response mapping error** | Báo schema contract drift; không giả là 0 hits |
| **Indexing lag** | Freshness SLO/đối soát nguồn, không tự khẳng định quyền |

Nếu SDK, service và gateway cùng tự retry, số attempts có thể nhân lên khi search cluster bị overload. Cần **deadline tổng, retry budget, backpressure** và circuit breaker khi phù hợp. Không log nguyên raw query hoặc response chứa email/PII; dùng query-shape ID, duration, status và traceId phù hợp.

## 16. Kiểm thử từng semantics trên search server thật

Mock Java chỉ chứng minh code xây JSON mong đợi, **không chứng minh analyzer, scoring, sort/doc values, PIT hoặc nested mapping hoạt động đúng**. Cần integration test Elasticsearch/OpenSearch đúng phiên bản sản phẩm và cấu hình cần dùng.

### 16.1. Bộ dữ liệu thử có chủ đích

| ID | Tenant | Title | Status | Level | Date | Price |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | org-A | Java và bảo mật ứng dụng | PUBLISHED | INTERMEDIATE | 29/11/2026 | 250000 |
| C2 | org-A | Kỹ thuật Java căn bản | PUBLISHED | BEGINNER | 28/11/2026 | 100000 |
| C3 | org-A | Bảo mật hạ tầng | PRIVATE | INTERMEDIATE | 27/11/2026 | 200000 |
| C4 | org-B | Java và bảo mật chuyên sâu | PUBLISHED | INTERMEDIATE | 29/11/2026 | 90000 |
| C5 | org-A | Thiết kế hệ thống Java | PUBLISHED | INTERMEDIATE | *missing* | 300000 |
| C6 | org-A | Java và bảo mật ứng dụng | PUBLISHED | INTERMEDIATE | 29/11/2026 | 180000 |

Các ngày trên là ký hiệu để đọc bảng; khi tạo document phải lưu đúng timestamp ISO với mapping date. **C1/C6** gần như cùng score và ngày, vì vậy kiểm tra tie-breaker courseId. **C4** phải bị loại nếu user chỉ được vào org-A; **C3** không được xuất hiện trong kết quả public dù khớp text.

### 16.2. Test matrix

| Kiểm thử | Kỳ vọng |
| --- | --- |
| q=java, tenant=org-A | Không có C4/C3 |
| q=bao mat | Match theo analyzer thực; kiểm tra dấu/không dấu |
| level=INTERMEDIATE | Loại C2 |
| NEWEST | Sort date DESC, courseId phá hòa; missing cuối |
| PRICE_ASC | Sort số, không sort lexical |
| RELEVANCE | Score trước, tie-breaker sau |
| q rỗng + NEWEST | Browse mode hợp lệ |
| q rỗng + RELEVANCE | Builder từ chối theo contract |
| sort field lạ | Từ chối ở enum/DTO trước DB |
| HTTP tenant khác quyền | Authorization từ chối trước query |
| title dài vượt ignore_above | title.raw có thể thiếu |
| publishedAt null | Sort missing theo contract |
| term trên title:text | Không giống match đã analyze |
| term trên status:keyword | Exact theo case/normalization |
| Facet level với post_filter tags | Counts đúng scope, không lộ tenant |
| Nhiều trang search_after | Không trùng/thiếu khi dataset tĩnh |
| PIT hết hạn | Token bị từ chối hoặc restart theo hợp đồng |
| Backend 503 | Không trả 200 + [] |

### 16.3. Unit test Java builder

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CourseSearchQueryBuilderTest {
    private final CourseSearchQueryBuilder builder =
        new CourseSearchQueryBuilder(new ObjectMapper());

    @Test
    void alwaysScopesTenantAndStatus() {
        var input = new CourseSearchQueryBuilder.Input(
            "java bảo mật",
            CourseSearchQueryBuilder.Level.INTERMEDIATE,
            "vi", null, null,
            CourseSearchQueryBuilder.Sort.RELEVANCE, 20);

        JsonNode root = builder.firstPage("org-A", input);
        JsonNode filters = root.path("query")
            .path("bool").path("filter");
        assertEquals("org-A", filters.get(0)
            .path("term").path("tenantId").asText());
        assertEquals("PUBLISHED", filters.get(1)
            .path("term").path("status").asText());
        assertEquals(20, root.path("size").asInt());
    }

    @Test
    void inputWithQuotesRemainsQueryData() {
        String text = "O'Reilly { \"term\": \"PRIVATE\" }";
        var input = new CourseSearchQueryBuilder.Input(
            text, null, null, null, null,
            CourseSearchQueryBuilder.Sort.RELEVANCE, 10);
        JsonNode q = builder.firstPage("org-A", input);
        assertEquals(text, q.path("query")
            .path("bool").path("must").get(0)
            .path("multi_match").path("query").asText());
        assertTrue(q.path("query")
            .path("bool").path("filter").isArray());
    }

    @Test
    void badPageSizeAndEmptyRelevanceAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> builder.firstPage("org-A",
                new CourseSearchQueryBuilder.Input(
                    "java", null, null, null, null,
                    CourseSearchQueryBuilder.Sort.NEWEST, 1000)));
        assertThrows(IllegalArgumentException.class,
            () -> builder.firstPage("org-A",
                new CourseSearchQueryBuilder.Input(
                    "", null, null, null, null,
                    CourseSearchQueryBuilder.Sort.RELEVANCE, 20)));
    }

    @Test
    void newestUsesTieBreaker() {
        JsonNode root = builder.firstPage("org-A",
            new CourseSearchQueryBuilder.Input(
                "", null, null, null, null,
                CourseSearchQueryBuilder.Sort.NEWEST, 10));
        JsonNode sorts = root.path("sort");
        assertEquals("desc", sorts.get(0)
            .path("publishedAt").path("order").asText());
        assertEquals("asc", sorts.get(1)
            .path("courseId").path("order").asText());
    }
}
~~~

Các unit tests chỉ kiểm tra JSON/validation. Để test thật, tạo index với đúng mapping, ghi dữ liệu, **chờ refresh có giới hạn** hoặc dùng refresh phù hợp, query trực tiếp, kiểm tra analyzer, filters, sort values và response. Không dùng sleep vô hạn. Thử PIT/search_after theo API version hiện có. Không dùng tài khoản admin trên cluster production để chạy fault/load test.

## 17. Đo relevance thay vì tối ưu bằng cảm giác

Query có thể **hợp lệ về cú pháp** mà chất lượng rất thấp:

- Người dùng nhập “bảo mật Java” nhưng kết quả không liên quan đứng đầu vì popularity quá cao.
- Query không dấu tìm thiếu khóa học dùng dấu.
- Title khớp tốt hơn nhưng description khớp nhiều token lặp nên được điểm cao hơn.
- Match OR quá rộng trả nhiều tài liệu không liên quan; match AND quá chặt làm bỏ lỡ tài liệu hữu ích.
- Boost phrase quá mạnh làm một cụm từ ngắn lấn át ý nghĩa tổng thể.

Để đánh giá:

1. Lấy mẫu truy vấn thực tế đã **ẩn danh**, có phân loại độ dài/ngôn ngữ/nhóm người dùng.
2. Chuẩn bị corpus có nhãn mức độ liên quan do người hiểu nghiệp vụ đánh giá.
3. Đo **precision@k**, **recall@k**, **nDCG@k**, search-success rate hoặc click satisfaction theo mục tiêu.
4. So sánh các query variants trên **cùng tập documents và index version** để tránh nhầm biến động dữ liệu với cải thiện thuật toán.
5. Đánh giá riêng search tiếng Việt có dấu/không dấu, từ ghép, tên riêng, mã khóa học.
6. Đo latency, CPU/heap và chi phí của fuzziness/boost/aggregation đi kèm.
7. Khi thay analyzer, xây index version mới, reindex và kiểm tra rollback/alias cutover phù hợp.

**_score chỉ là một tín hiệu kỹ thuật**, không thay đánh giá kết quả của người học. Một câu truy vấn thử cho ra kết quả mong đợi cũng không chứng minh ranking tốt trên mọi tenant và hàng triệu documents.

## 18. Checklist cho một endpoint search

- Có xác định rõ **source-of-truth**, projection và freshness SLO?
- Mapping **text/keyword/date/numeric** đúng theo access patterns?
- Analyzer tiếng Việt đã test bằng _analyze cho dấu/không dấu và Unicode?
- Chỉ fields/boosts do server cho phép tham gia full-text?
- **tenantId** đã được authorize và luôn ở **query.filter**?
- **status/visibility** ở filters bắt buộc, không chỉ là sort hoặc post_filter?
- Bộ lọc exact dùng **term/terms/range** trên đúng mapping?
- Range ngày dùng timezone và khoảng **[start,end)** rõ?
- Query rỗng/không có q được chuyển thành browse mode hợp lệ?
- Sort mode được parse từ enum, không nhận raw field/direction/script?
- Sort có một **tie-breaker ổn định và unique trong phạm vi query**?
- Missing fields, keyword ignore_above, score null và multi-valued sort có contract?
- Page size và from/size có trần; search_after dùng đúng sort response?
- PIT nếu dùng có TTL, token validation, giới hạn tài nguyên và server compatibility?
- Facets, suggest, total hits và post_filter có bảo vệ cùng quyền truy cập?
- _source chỉ trả những field cần thiết; không nhầm projection với authorization?
- Search backend 0 hits được phân biệt với lỗi 400/403/429/5xx?
- Có timeout, bounded retry, rate limit và metrics theo query shape?
- Có unit test Java query builder và integration test trên server đúng phiên bản?
- Có relevance benchmark/load test trước khi thay analyzer/ranking?

## 19. Những hiểu lầm thường gặp

**“Full-text match và exact term là cùng một phép so sánh String.”** Không. Match phân tích tokens, còn term tìm giá trị đã index theo semantics field; mapping quyết định kết quả.

**“Cho title kiểu keyword là đủ để tìm toàn văn.”** Không. Keyword phục vụ giá trị exact; title dạng text với analyzer phù hợp phục vụ full-text.

**“Term filter status luôn không phân biệt hoa/thường.”** Không. Keyword thường phân biệt case nếu không có normalizer/chuẩn hóa cụ thể.

**“Match với operator=and là tìm cụm từ chính xác.”** Không. AND yêu cầu tokens thỏa query, không ràng buộc đứng cạnh nhau như match_phrase.

**“bool.should luôn là điều kiện bắt buộc.”** Không. Khi bool có must/filter, should thường có minimum_should_match mặc định 0.

**“Đưa tenantId vào should là đủ bảo vệ tenant.”** Sai. Tenant là ranh giới bắt buộc phải áp bằng filter/authorization.

**“Chỉ cần sort theo _score là đủ phân trang ổn định.”** Sai. Hai hits có thể cùng score; thêm tie-breaker và xét snapshot/PIT.

**“Sort theo publishedAt bảo đảm kết quả không lặp khi dữ liệu thay đổi.”** Không. Sort ổn định khác với snapshot nhất quán.

**“title.raw sắp đúng quy tắc từ điển tiếng Việt.”** Không mặc định. Keyword sort theo giá trị đã index; locale-aware sorting cần chiến lược riêng.

**“Giá/điểm popularity lưu String vẫn có thể sort như số.”** Không. Mapping numeric cần cho numeric ordering.

**“Giới hạn size=20 khiến engine chỉ phải xét 20 documents.”** Không. Matching/sorting/aggregations có thể xét nhiều dữ liệu.

**“_source filtering làm field khác không thể bị truy cập.”** Không. Nó chỉ giới hạn payload trả trong query đó, không thay thế quyền trên index.

**“Facets không cần tenant filter vì hits đã có.”** Sai. Aggregations có thể rò thông tin ngoài phạm vi.

**“Search hit status=PUBLISHED chứng minh khóa học vẫn công khai ở nguồn.”** Sai khi pipeline indexing chưa bắt kịp.

**“Dùng Jackson JSON builder thì mọi truy vấn đều an toàn.”** Không đủ. Builder còn cần field/operator allowlist, authorization và resource budget.

**“Một backend 503 cũng nên trả danh sách rỗng để giao diện không lỗi.”** Sai. Cần phân biệt outage với kết quả rỗng hợp lệ.

## 20. Bài tập tình huống

**Câu 1 — Mapping.** Màn hình cần search title theo từ khóa và sort title A-Z. Chỉ nên có title:text hay title:keyword? Đề xuất mapping.

**Câu 2 — Match vs term.** Người dùng nhập “bảo mật”, code tạo term query trên title:text. Vì sao kết quả có thể khác mong đợi?

**Câu 3 — AND vs phrase.** Query title với operator=and cho “java bảo mật” khớp document có hai từ xa nhau. Vì sao? Thay bằng gì nếu cần đứng cạnh nhau?

**Câu 4 — Analyzer tiếng Việt.** Index chứa “Lập trình Java”, q="lap trinh java" không match. Cần kiểm tra gì trước khi đổi query?

**Câu 5 — Exact state.** Field status được map text nhưng team dùng term status=PUBLISHED. Hãy mô tả lỗi và cách sửa.

**Câu 6 — Tenant.** API lấy tenantId từ route mà không kiểm tra quyền, vẫn đưa vào bool.filter. Đã an toàn chưa?

**Câu 7 — Should.** Bool query có must match title và should term tag=security. Có phải mọi hit đều có tag security không?

**Câu 8 — Must_not.** Document PRIVATE không có tag restricted nhưng must_not chỉ loại restricted. Làm sao bảo đảm private không xuất hiện?

**Câu 9 — Ranking.** Hai course có cùng _score, cùng publishedAt. Nếu sort chỉ theo hai field, điều gì xảy ra khi đọc nhiều trang?

**Câu 10 — Keyword sort.** Sắp title.raw theo ASC có bảo đảm đúng thứ tự chữ cái tiếng Việt có dấu và chữ đ không? Cần làm gì nếu sản phẩm yêu cầu?

**Câu 11 — Date range.** UI yêu cầu mọi khóa học xuất bản ngày 29/11 theo Asia/Ho_Chi_Minh. Có thể dùng khoảng 2026-11-29T00:00Z đến 2026-11-30T00:00Z luôn không?

**Câu 12 — Missing.** Một course thiếu publishedAt được hiển thị đầu danh sách mới nhất. Query nên quy định gì?

**Câu 13 — Numeric sort.** Giá 100, 20, 3 được lưu keyword. Vì sao kết quả có thể không theo thứ tự 3, 20, 100?

**Câu 14 — Deep pagination.** Frontend muốn đọc trang 1200 bằng from/size. Rủi ro và giải pháp?

**Câu 15 — search_after.** Client tự tạo sort values từ _source thay vì dùng hit.sort. Có thể lỗi gì?

**Câu 16 — PIT.** Search_after có tie-breaker nhưng dữ liệu index được sửa liên tục. Có thể bảo đảm không trùng/thiếu nếu không có snapshot không?

**Câu 17 — Facets.** Hệ chỉ lọc tenantId trong post_filter nhưng hiển thị terms aggregation theo level. Có thể lộ dữ liệu gì?

**Câu 18 — Query q rỗng.** Java builder vẫn chọn sort RELEVANCE và tạo multi_match với text rỗng. Hướng xử lý?

**Câu 19 — Stale visibility.** Khóa học đã chuyển PRIVATE ở primary DB nhưng index chưa nhận event. Dùng hit để cấp quyền xem video có đúng không?

**Câu 20 — Java DTO.** Client được phép gửi trực tiếp sortField, sortDirection và raw Query DSL vào backend. Những kiểm soát nào còn thiếu?

**Câu 21 — Lỗi backend.** Search server trả 503. Adapter bắt exception rồi trả []. Vấn đề vận hành và UX nào xuất hiện?

**Câu 22 — Quality.** Team tăng boost title từ 4 lên 100 vì một câu query trúng kết quả hơn. Cần đo và kiểm thử gì trước deploy?

### Gợi ý trả lời

1. Dùng **title:text** cho full-text và **title.raw:keyword** cho sort exact, hoặc sort key có collation đã thiết kế nếu cần locale.
2. **term** không phân tích query như **match**; field text đã được token hóa/folded, nên term trên raw phrase không có semantics tìm từ tự nhiên.
3. AND chỉ yêu cầu tokens phù hợp; dùng **match_phrase** và cấu hình slop khi cần vị trí/thứ tự.
4. Kiểm tra mapping, index/search analyzer, tokens bằng **_analyze**, Unicode, folding, từ ghép và tình trạng reindex.
5. Status nên **keyword**; chuẩn hóa PUBLISHED theo enum, reindex/migrate mapping nếu cần.
6. Chưa. Phải xác thực user và authorize quyền vào tenant trước khi bind tenantId; filter không cấp quyền.
7. Không nhất thiết. Khi có must/filter, should có thể chỉ boost; muốn bắt buộc đặt minimum_should_match phù hợp.
8. Đặt **filter status=PUBLISHED** rõ ràng, kèm tenant/visibility và authorization; không dựa vào mỗi must_not tag.
9. Thứ tự giữa hai hits có thể không xác định/khác giữa requests, gây lặp/thiếu; thêm courseId hoặc global stable tie-breaker.
10. Không mặc định. Keyword ordering chưa chắc là locale collation; cần normalization/collation key theo quy tắc sản phẩm và test.
11. Không. Chuyển **đầu ngày địa phương** và **đầu ngày kế tiếp** sang UTC Instant chính xác, dùng [start,end).
12. Dùng **missing=_last** hoặc lọc exists theo contract; đồng thời sửa dữ liệu projection nếu thiếu bất thường.
13. Keyword sort dùng thứ tự chuỗi, không phải số học; map **priceCents:long**.
14. Deep from/size có chi phí lớn và giới hạn cửa sổ; dùng **search_after** với sort ổn định và PIT khi cần/được hỗ trợ.
15. Kiểu và format sort có thể khác _source (date epoch, numeric mode, score), dẫn đến sai vị trí hoặc bị từ chối; dùng chính xác hit.sort.
16. Không. Dữ liệu/score có thể thay giữa trang; cân nhắc PIT hoặc workflow snapshot/checkpoint có giới hạn.
17. Aggregations có thể tính dữ liệu nhiều tenant dù hits đã lọc, rò counts. Tenant filter phải ở query context chung cho aggregation.
18. Chọn browse mode **filter-only + NEWEST** hoặc trả validation error khi sort relevance yêu cầu text; thống nhất hợp đồng.
19. Không. Source-of-truth/authorization hiện hành mới quyết định quyền nội dung; search hit chỉ là dữ liệu tham khảo.
20. Cần enum/allowlist field+sort, validation size/query, auth tenant, query templates, loại bỏ raw DSL/script và deadline/rate limit.
21. Che outage thành “không có khóa học”, làm sai quyết định và mất alert; trả dependency error/degraded mode đúng contract.
22. Đánh giá trên tập queries gán nhãn (precision/nDCG/recall), nhiều ngôn ngữ/tenant, theo dõi latency/cost và thử A/B hoặc canary có rollback.

## Ghi nhớ

**Truy vấn toàn văn, bộ lọc chính xác và sắp xếp là ba quyết định khác nhau cần phối hợp trong cùng search API.** Với Elasticsearch/OpenSearch, dùng **text + match/multi_match** cho nội dung, **keyword/date/numeric + bool.filter** cho điều kiện bắt buộc và **sort trên _score hoặc field phù hợp** để định nghĩa thứ tự. Mapping, analyzer tiếng Việt, boost, missing values và tie-breaker quyết định chất lượng/độ ổn định của kết quả. Với nhiều trang, dùng **search_after** (và PIT khi cần/được hỗ trợ) theo đúng sort values thay vì nhảy offset sâu vô hạn. Ở Java, xây Query DSL từ **DTO/enum đã validate**, luôn kiểm tra **tenant/visibility**, đặt ngân sách tài nguyên và phân biệt 0 hits với lỗi backend. Cuối cùng, xác minh bằng integration test, relevance benchmark và kiểm tra source-of-truth trước các hành động cần quyền hay trạng thái hiện hành.
