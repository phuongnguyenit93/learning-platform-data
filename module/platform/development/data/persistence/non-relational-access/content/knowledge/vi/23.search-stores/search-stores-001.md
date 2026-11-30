# Elasticsearch hoặc OpenSearch trong vai trò chỉ mục tìm kiếm

Một nền tảng học tập Java lưu thông tin khóa học trong MongoDB hoặc Cassandra, nhưng màn hình khám phá khóa học cần tìm **“java bảo mật”**, xếp hạng kết quả liên quan nhất, lọc theo tổ chức, trạng thái xuất bản, nhãn và khoảng ngày. Nếu chỉ đọc theo ID hoặc lọc trên khóa phân vùng, ứng dụng khó thực hiện tìm kiếm toàn văn, gợi ý từ và thống kê facet với chi phí hợp lý. **Elasticsearch** hoặc **OpenSearch** có thể nhận một **bản sao được tối ưu cho tìm kiếm** của dữ liệu để phục vụ loại truy vấn này.

**Chỉ mục tìm kiếm (search index) thường là một read model tạo từ nguồn dữ liệu chính**, không phải cơ sở dữ liệu mặc định thay thế mọi giao dịch nghiệp vụ. Khi một khóa học đổi tiêu đề, ứng dụng cần lưu thay đổi ở nguồn có thẩm quyền, đồng bộ sang search index, rồi chấp nhận rằng kết quả tìm kiếm có thể **trễ**. Khi xóa khóa học hoặc thu hồi quyền, hệ thống phải xử lý sự kiện xóa và tránh trả dữ liệu không còn được phép.

Bài thuộc chương **Kho tìm kiếm** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong lộ trình khảo sát cách ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j, bài này bổ sung vai trò của Elasticsearch/OpenSearch như **chỉ mục phục vụ tìm kiếm**. Trọng tâm là thiết kế đọc/ghi, driver/API, mapping, analyzer, index, nhất quán, mở rộng, lỗi đồng bộ và kiểm thử.

Sau bài học, bạn có thể:

- Phân biệt **source of truth**, **search document**, **index**, **alias**, **inverted index** và **search projection**.
- Chọn Elasticsearch/OpenSearch cho full-text search, lọc, ranking và faceting, nhưng biết lúc nào cần hỏi nguồn dữ liệu chính.
- Thiết kế **mapping** với **text**, **keyword**, số, ngày và các trường cần sắp xếp/tổng hợp; hiểu giới hạn dynamic mapping.
- Hiểu **analyzer**, tokenization, normalization, tìm kiếm tiếng Việt có dấu/không dấu, **match** so với **term**.
- Viết Query DSL có **bool.must/filter**, **multi_match**, **sort**, giới hạn trang và tenant scope.
- Gọi API tìm kiếm qua Java, truyền giá trị như dữ liệu JSON thay vì cho client viết truy vấn tùy ý.
- Thiết kế đồng bộ từ MongoDB/Cassandra/DynamoDB/Neo4j qua **outbox/CDC**, bulk indexing, retry, idempotency và xử lý xóa.
- Tổ chức **reindex/alias swap**, theo dõi lag đồng bộ và thử nghiệm trên dữ liệu gần production.

## 1. Tại sao cần kho tìm kiếm riêng?

Một datastore nghiệp vụ thường tối ưu cho một kiểu truy cập nhất định:

| Nguồn lưu trữ | Điểm mạnh điển hình | Truy vấn tìm kiếm có thể khó |
| --- | --- | --- |
| **MongoDB** | Document, đọc/ghi theo ID và filter/index đã thiết kế | Ranking ngôn ngữ, gợi ý, faceting phức tạp tùy tính năng/index |
| **Redis** | Đọc nhanh theo key, cache, cấu trúc dữ liệu nhỏ | Tìm kiếm toàn văn ngoài key không có sẵn trong Redis lõi |
| **Cassandra** | Đọc/ghi mở rộng theo partition/clustering key | Truy vấn tùy ý theo field không thuộc khóa |
| **Neo4j** | Quan hệ và graph traversal | Full-text ranking kết hợp faceting cần index/mô hình riêng |
| **DynamoDB** | GetItem/Query theo partition/sort key | Query ngoài khóa thường cần GSI/projection; full-text search không phải mục tiêu chính |
| **Elasticsearch/OpenSearch** | Full-text query, relevance score, filter, aggregation | Không tự thay thế mọi invariant giao dịch, join hay workflow |

Các cơ sở dữ liệu chính có thể có tính năng search riêng tùy phiên bản/dịch vụ. Bảng này mô tả **vai trò kiến trúc**, không tuyên bố rằng chúng hoàn toàn không thể tìm kiếm văn bản.

Ví dụ:

~~~text
GET /catalog/search?q=java%20bao%20mat
    &level=INTERMEDIATE
    &language=vi
    &sort=relevance
    &pageSize=20
~~~

API cần tách câu thành tokens và so khớp với **title/description/tags**; ưu tiên title; chỉ hiển thị khóa học PUBLISHED thuộc tenant được phép; lọc theo level/language; trả một trang có facet nếu cần. Elasticsearch/OpenSearch nhận bản sao đã chuẩn bị để chạy những truy vấn này. Các giao dịch quan trọng như ghi danh, trừ tiền, thu hồi quyền, thay trạng thái thanh toán vẫn cần **write model** và workflow có bảo đảm rõ ràng.

### 1.1. Search index không cần chứa mọi field nguồn

~~~text
Source of truth: Course aggregate
  courseId, tenantId, title, description, tags, status,
  publishedAt, priceCents, auditLog, draftNotes, teacherEmail,
  paymentRules, visibilityPermissions, revision, ...

Search document: CourseSearchDocument
  tenantId, courseId, title, publicDescription, tags,
  level, language, status, publishedAt, popularity, revision
~~~

Chỉ project những field cần cho tìm kiếm/hiển thị để giảm rủi ro rò thông tin qua **_source**, logging hoặc snapshot. Tuy nhiên, search index vẫn chứa dữ liệu thật, cần phân quyền, mã hóa, lưu trữ và xóa theo chính sách.

## 2. Kiến trúc: đường ghi và đường đọc nên khác nhau

~~~mermaid
flowchart TD
    A["Java API: tạo/sửa/xóa khóa học"] --> B["Primary datastore"]
    B --> C["Outbox / CDC / change event"]
    C --> D["Indexer worker"]
    D --> E["Elasticsearch hoặc OpenSearch"]
    F["Search API"] --> G["Validate query + tenant, quyền truy cập"]
    G --> E
    E --> H["Search hits: IDs + các trường công khai"]
    H --> I{"Cần quyền/trạng thái hiện hành?"}
    I -- "Có" --> J["Kiểm tra nguồn chính/authorization"]
    I -- "Không, theo contract" --> K["Trả kết quả"]
    J --> K
~~~

Một request ghi thường **không nên phụ thuộc cứng vào việc search index phải cập nhật xong** trước khi HTTP trả thành công, trừ khi sản phẩm đã chấp nhận rõ sự phụ thuộc và có xử lý lỗi hai chiều. Nếu nguồn chính ghi thành công nhưng index thất bại, cần **phát lại/đối soát**, không giả vờ nghiệp vụ đã rollback.

| Vai trò | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Source of truth** | Bảo vệ dữ liệu, tính đúng và vòng đời nghiệp vụ | MongoDB collection courses |
| **Change capture** | Ghi nhận thay đổi có thể phát lại | Transactional outbox, change stream, CDC |
| **Indexer** | Chuyển đổi, version, bulk, retry, delete | Java worker |
| **Search store** | Inverted index, ranking, facets | Elasticsearch/OpenSearch |
| **Search API** | Xây query được phép, giới hạn tài nguyên | Java REST service |
| **Reconciler** | Phát hiện thiếu/stale documents và sửa | Background job |

Nguồn chính có thể là Cassandra, DynamoDB, Neo4j hoặc hệ khác. Khi dùng outbox/CDC, phải kiểm tra **khả năng transactional, thứ tự event, retention và resume semantics** của từng engine, không mặc định chúng giống nhau.

**Những bảo đảm không được suy diễn sai:**

- Primary DB commit thành công không đồng nghĩa index đã thấy dữ liệu mới.
- Index operation được xác nhận chưa chắc document lập tức **searchable** do refresh.
- Search trả một hit không chứng minh user còn quyền hoặc khóa học còn PUBLISHED.
- Tìm kiếm không phải transaction snapshot đồng nhất với primary DB.
- Xóa search document không tự xóa primary record, cache hoặc snapshot/backup.

## 3. Thành phần lõi của Elasticsearch và OpenSearch

| Khái niệm | Ý nghĩa |
| --- | --- |
| **Cluster** | Các node cung cấp dịch vụ index/search |
| **Index** | Không gian chứa documents, mappings và settings |
| **Document** | Bản ghi JSON có _id, _source và các trường index |
| **Field mapping** | Kiểu field, cách index, search/sort/aggregate |
| **Analyzer** | Chuyển văn bản thành tokens |
| **Inverted index** | Token → danh sách document/vị trí liên quan |
| **Primary shard** | Phân chia index thành phần lưu trữ/tìm kiếm |
| **Replica shard** | Bản sao giúp chịu lỗi và có thể phục vụ đọc |
| **Refresh** | Làm dữ liệu mới có thể được tìm qua search |
| **Alias** | Tên logic trỏ tới index vật lý |
| **Bulk API** | Gửi nhiều index/update/delete trong một batch |

Document tìm kiếm thường là **snapshot denormalized** phục vụ truy vấn. Search engine không tự join mọi bảng nguồn chính hoặc bảo vệ các quan hệ nghiệp vụ.

### 3.1. Inverted index hoạt động ra sao?

~~~text
doc A: "Java và bảo mật"
doc B: "Cassandra cho Java"
doc C: "Bảo mật hệ thống"

Tokens GIẢ ĐỊNH:
"java"      -> A, B
"bảo"       -> A, C
"mật"       -> A, C
"cassandra" -> B
"hệ"        -> C
"thống"     -> C
~~~

Đây chỉ là minh họa, **không phải kết quả analyzer tiếng Việt thực tế**. Việc tách cụm “bảo mật”, folding dấu, stop words và dấu câu tùy analyzer/plugin. Inverted index hỗ trợ tìm theo tokens; relevance scoring dùng các tín hiệu như độ hiếm của token và độ dài field (ví dụ thuật toán BM25 khi cấu hình phù hợp).

### 3.2. Near-real-time nghĩa là gì?

~~~text
T0  Primary DB commit.
T1  Indexer nhận event.
T2  Search engine xác nhận index operation.
T3  Refresh làm document có thể được search.
T4  Search API trả hit mới.
~~~

**T2 không nhất thiết bằng T3**. Một khóa học vừa xuất bản có thể chưa xuất hiện trong search ngay lập tức. Không chữa bằng **refresh toàn index sau mỗi write** vô điều kiện vì refresh/segment/merge có chi phí. Khi thật sự cần tìm ngay sau một ghi ở workflow hẹp, đánh giá **refresh=wait_for** nếu được hỗ trợ và hiểu timeout/chi phí; với quyền hoặc payment, ưu tiên nguồn chính.

## 4. Thiết kế search document từ câu hỏi UI

| Access pattern | Field | Mapping phù hợp |
| --- | --- | --- |
| Tìm tiêu đề/mô tả | title, description | **text**, analyzer |
| Lọc tenant | tenantId | **keyword** |
| Lọc status | status | **keyword** |
| Lọc level/language/tags | level, language, tags | **keyword** |
| Sắp theo ngày | publishedAt | **date** |
| Sắp độ phổ biến | popularity | **long/integer** |
| Đọc theo business ID | tenantId + courseId | **keyword** hoặc deterministic _id |

Một document:

~~~json
{
  "tenantId": "org-42",
  "courseId": "course-100",
  "title": "Lập trình Java và bảo mật ứng dụng",
  "description": "Học kiến trúc bảo mật, xác thực và kiểm thử",
  "status": "PUBLISHED",
  "level": "INTERMEDIATE",
  "language": "vi",
  "tags": ["java", "security"],
  "publishedAt": "2026-11-29T09:00:00Z",
  "popularity": 150,
  "revision": 17
}
~~~

Document ID nên ổn định theo khóa nghiệp vụ, tạo từ **tenantId và courseId** với encoding không nhập nhằng. Nếu chọn _id chỉ bằng courseId trong khi ID chỉ duy nhất theo tenant, hai tổ chức có thể ghi đè cùng search document. Đưa logic tạo ID vào adapter và test va chạm; tránh email/PII trực tiếp trong ID.

### 4.1. Mapping: text khác keyword

Ví dụ REST request tạo index (cần đối chiếu phiên bản Elasticsearch/OpenSearch, plugin và settings trước production):

~~~http
PUT /courses_v1
Content-Type: application/json
~~~

~~~json
{
  "settings": {
    "analysis": {
      "analyzer": {
        "folded_text": {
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
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 },
          "folded": { "type": "text", "analyzer": "folded_text" }
        }
      },
      "description": { "type": "text" },
      "status": { "type": "keyword" },
      "level": { "type": "keyword" },
      "language": { "type": "keyword" },
      "tags": { "type": "keyword" },
      "publishedAt": { "type": "date" },
      "popularity": { "type": "long" },
      "revision": { "type": "long" }
    }
  }
}
~~~

**Đây là một HTTP request với body JSON**, không phải hai lệnh độc lập. Ví dụ sử dụng **dynamic=strict** để từ chối field lạ. Nếu pipeline cần metadata linh hoạt, thiết kế riêng vùng cho metadata và giới hạn số tên field để tránh mapping explosion.

| Field | Lý do |
| --- | --- |
| **title: text** | Full-text match theo tokens/relevance |
| **title.raw: keyword** | Sort/aggregate theo exact value |
| **title.folded: text** | Hỗ trợ biến thể hoa/thường và dấu ở mức analyzer có thể xử lý |
| **tenantId/status/level/language/tags: keyword** | Exact term filter, terms aggregation |
| **publishedAt: date** | Range/sort theo thời gian |
| **popularity/revision: long** | Sắp xếp, lưu version |

**text không phải keyword.** Term query trên text không có semantics tìm kiếm tự nhiên như match; sort/terms aggregation thường dùng keyword, numeric hoặc date có doc values. Không bật fielddata trên text tùy tiện để sửa lỗi sort vì có thể gây tốn heap.

### 4.2. Dynamic mapping và mapping explosion

Nếu ứng dụng nhận mọi tên field do người dùng nhập, có thể xuất hiện hàng nghìn trường khác nhau:

~~~text
customField_user_00001
customField_user_00002
customField_user_00003
...
~~~

Hậu quả là metadata/mapping lớn, áp lực heap/cluster state và truy vấn khó dự đoán. Không đưa tên field tùy ý từ HTTP trực tiếp thành mapping field. Cân nhắc mô hình metadata có giới hạn, dạng key-value, kiểu flattened phù hợp phiên bản hoặc index riêng tùy access pattern.

### 4.3. Object và nested không đồng nghĩa

~~~json
{
  "instructors": [
    { "id": "I1", "role": "PRIMARY" },
    { "id": "I2", "role": "ASSISTANT" }
  ]
}
~~~

Với **object** thông thường, array of objects có thể bị làm phẳng về các tập giá trị theo field. Query đồng thời id=I1 và role=ASSISTANT có thể khớp từ **hai object khác nhau**. Nếu cần bảo đảm điều kiện thuộc **cùng một instructor**, cân nhắc **nested mapping + nested query**, với chi phí index/ghi tương ứng. Nếu cần query theo instructor thường xuyên, có thể cần projection khác. Đừng lạm dụng nested cho mảng không giới hạn.

## 5. Analyzer và tìm kiếm tiếng Việt

~~~text
Người dùng gõ: "lap trinh java"
Document title: "Lập trình Java"
~~~

**Standard analyzer** có tokenization/lowercasing theo engine, nhưng việc có dấu/không dấu, tách từ ghép tiếng Việt, synonyms cần kiểm chứng. **asciifolding** có thể giúp bỏ một số dấu; nó **không phải bộ tách từ tiếng Việt** và không giải quyết toàn bộ ngữ nghĩa.

~~~mermaid
flowchart LR
    A["Title: Lập trình Java"] --> B["Index analyzer"]
    B --> C["Tokens trong inverted index"]
    D["Query: lap trinh java"] --> E["Search analyzer"]
    E --> F["Tokens truy vấn"]
    C --> G["Matching + scoring"]
    F --> G
~~~

Khi thay analyzer index-time, dữ liệu đã index **không tự có tokens mới**. Thông thường cần reindex vào index version khác và chuyển alias.

### 5.1. Kiểm tra bằng endpoint _analyze

~~~http
POST /courses_v1/_analyze
Content-Type: application/json
~~~

~~~json
{
  "analyzer": "folded_text",
  "text": [
    "Lập trình Java",
    "lap trinh java"
  ]
}
~~~

Hãy quan sát token/position thật, không đoán từ tên analyzer. Bộ test nên có **dấu/không dấu, viết hoa, Unicode combining characters, tên riêng, lỗi gõ, từ ghép**. Nếu cần tokenizer chuyên biệt, đánh giá plugin tương thích phiên bản và chiến lược rollout.

### 5.2. Synonyms, fuzziness và autocomplete

- **Synonyms:** có thể liên kết “CNTT” với “công nghệ thông tin”, nhưng có thể làm tăng false positives; đo trên bộ truy vấn gán nhãn.
- **Fuzziness:** hỗ trợ lỗi gõ ở mức nhất định nhưng chi phí/query expansion có thể lớn, đặc biệt với từ ngắn.
- **Stemming/stop words:** không mặc định bộ tiếng Anh phù hợp tiếng Việt.
- **Autocomplete:** đánh giá edge n-gram, search_as_you_type hoặc completion suggester tùy phiên bản và yêu cầu. Tránh wildcard leading mặc định cho mọi query.
- **Semantic/vector search:** có thể dùng sau khi có mô hình embedding và truy vấn phù hợp, nhưng không thay exact tenant/status filters, cần index/model/version và ngân sách riêng.

Đánh giá chất lượng bằng tập truy vấn thực và chỉ số như **precision@k, recall@k, nDCG hoặc click relevance**, không chỉ vài ví dụ tình cờ tìm đúng.

## 6. Query DSL: text trong must, điều kiện exact trong filter

Một API cần tìm **“java bao mat”** trong các khóa học PUBLISHED của org-42, level INTERMEDIATE:

~~~http
POST /courses_read/_search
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
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } },
        { "term": { "level": "INTERMEDIATE" } }
      ],
      "must": [
        {
          "multi_match": {
            "query": "java bao mat",
            "fields": [
              "title^4", "title.folded^2", "description"
            ],
            "type": "best_fields"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "publishedAt": { "order": "desc", "missing": "_last" } },
    { "courseId": { "order": "asc" } }
  ]
}
~~~

**Alias courses_read phải tồn tại và trỏ tới index với mapping thích hợp.** Các tên field được viết cố định theo contract, không phải chuỗi do client tự tạo.

- **bool.filter** chứa tenantId, status và level: lọc exact, không cần đóng góp relevance score.
- **bool.must** chứa full-text query; **multi_match** tìm trên nhiều trường, tăng trọng số title bằng cú pháp boost.
- **size=20** giới hạn số hit trả về, không phải giới hạn mọi công việc nội bộ ở 20 documents.
- **_source** giới hạn các trường trả qua API; nó không thay thế index-level hoặc application-level authorization.
- **sort** tạo thứ tự ổn định hơn nhờ khóa courseId; khi không có search text, có thể dùng match_all cùng sort theo ngày.
- **track_total_hits=false** tránh tính tổng chính xác khi UI không cần; tùy phiên bản/cấu hình phải hiểu semantics response.

### 6.1. term, match, terms, range và exists

| Mục tiêu | Query thường chọn | Vì sao |
| --- | --- | --- |
| Tenant ID chính xác | **term** trên keyword | Exact equality |
| Một trong các trạng thái | **terms** trên keyword | Membership |
| Tên khóa học có từ liên quan | **match** trên text | Phân tích tokens |
| Nhiều field full-text | **multi_match** | Relevance trên title/description |
| Khoảng thời gian | **range** trên date | So sánh thời gian |
| Phần tử thuộc tags | **term/terms** trên keyword array | Mỗi tag là giá trị exact |
| Trường hiện diện | **exists** khi cần | Không thay schema/authorization |

Ví dụ range filter tháng 11 theo UTC:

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

Đây là **một clause** được thêm vào bool.filter của query phù hợp, không phải một request body hoàn chỉnh. Điều kiện theo tenant phải được áp ở mọi đường search, kể cả suggest, facets, tương tự, export và truy vấn vector.

### 6.2. Facets, aggregation và highlight

UI thường cần biết số khóa học theo level hoặc tag bên cạnh kết quả search. **terms aggregation trên keyword** hỗ trợ trường hợp này:

~~~json
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  },
  "aggs": {
    "by_level": {
      "terms": { "field": "level", "size": 10 }
    }
  }
}
~~~

Đây là **body riêng của một _search request**. Các facet cần dùng cùng tenant/status/access filters với hits. Giới hạn số buckets và cardinality; aggregation trên text không đúng mapping có thể lỗi hoặc tốn bộ nhớ.

**Highlight** trả đoạn text liên quan để tô sáng trên UI, nhưng frontend vẫn phải xử lý escaping/sanitization HTML. Không giả định snippet đến từ search engine là HTML an toàn khi render vào DOM.

### 6.3. Tìm kiếm không tự bảo đảm business visibility

Một hit có status=PUBLISHED trong search index có thể đã bị chuyển sang PRIVATE tại nguồn chính mà event chưa cập nhật xong. Đối với thao tác **mở nội dung trả phí hoặc tải tài liệu**, bắt buộc kiểm tra quyền/trạng thái hiện hành ở lớp nghiệp vụ. Nếu search results chứa title công khai nhưng quá hạn đồng bộ có nguy cơ lộ thông tin nhạy cảm, cần chính sách fail-closed, giới hạn độ trễ tối đa hoặc kiểm chứng lại visibility ở nguồn.

## 7. Elasticsearch và OpenSearch: tương đồng không phải tương thích tuyệt đối

Hai hệ có khái niệm tương tự: index, document, mapping, analyzer, Query DSL, REST endpoints, shards/replicas, bulk và aliases. Tuy nhiên, sản phẩm đã phát triển độc lập ở phiên bản, SDK, plugin, security, vector search và những API riêng.

| Điều phải xác minh | Câu hỏi |
| --- | --- |
| Phiên bản server/client | Java client có hỗ trợ đúng server đang chạy không? |
| REST / Query DSL | Cú pháp mapping/query của tính năng đang dùng có tương thích? |
| Analyzer/plugins | ICU, Vietnamese tokenizer, synonyms có được cài và tương thích? |
| Security | TLS, credential, quyền index/document/field, audit ra sao? |
| Deployment | Self-managed/managed service có giới hạn endpoint nào? |
| Reindex/alias | Alias swap, template và khả năng rollback tương thích? |
| PIT/search_after/vector | Feature, cú pháp và mức hỗ trợ của phiên bản/edition? |
| Chi phí/hỗ trợ | License, vận hành, nâng cấp, storage có phù hợp không? |

**Không nên kết luận “chỉ đổi URL là chuyển được”** khi ứng dụng dùng Java SDK hoặc tính năng đặc thù. Lớp domain nên phụ thuộc một interface tìm kiếm có ý nghĩa nghiệp vụ, còn adapter Elasticsearch/OpenSearch xử lý khác biệt transport/API, client và mapping.

### 7.1. Hợp đồng search ở tầng Java

~~~java
import java.time.Instant;
import java.util.List;

public record CourseSearchRequest(
    String authorizedTenantId,
    String text,
    String level,
    int pageSize,
    String continuationToken
) {}

public record CourseSearchHit(
    String tenantId,
    String courseId,
    String title,
    Instant publishedAt,
    double score
) {}

public record CourseSearchPage(
    List<CourseSearchHit> items,
    String nextToken
) {}

public interface CourseSearchPort {
    CourseSearchPage search(CourseSearchRequest request);
}
~~~

**authorizedTenantId** là hợp đồng của service đã qua authorization, không phải bằng chứng mà bản thân kiểu String cung cấp. Trong production cần tích hợp lớp kiểm tra quyền ở entrypoint, validate pageSize, từ khóa, continuationToken và xử lý null trước khi query.

### 7.2. Official Java clients và JSON REST

Với **Elasticsearch**, thường dùng **Elasticsearch Java API Client** của dòng phiên bản tương thích server. Với **OpenSearch**, chọn **OpenSearch Java Client** tương thích OpenSearch cụ thể. Cả hai có builder/query models riêng; namespace và method không mặc định hoán đổi được.

REST API qua HTTP là một mẫu minh họa chung giúp thấy rõ wire format và tránh phụ thuộc vào SDK version trong bài căn bản. Nhưng HTTP client production vẫn cần:

- TLS, xác thực, certificate verification và credentials từ secret manager.
- Endpoint/index alias từ cấu hình đã duyệt, không nhận URL do request cung cấp.
- Connection pooling, connection/request timeout và overall deadline.
- Phân loại lỗi 400/401/403/404/409/429/5xx và unknown write outcome.
- Retry có giới hạn, backoff/jitter, rate limiting và circuit breaker nếu phù hợp.
- Metrics theo query shape, không log raw nội dung nhạy cảm.

### 7.3. Không để user gửi trực tiếp query DSL

API có thể nhận:

~~~text
q=java
level=INTERMEDIATE
sort=RELEVANCE
pageSize=20
~~~

Không nhận tùy ý:

~~~text
query={...toàn bộ Query DSL do người dùng tự tạo...}
script=...
wildcard=...
indexName=...
~~~

Người dùng có thể yêu cầu query rất đắt hoặc truy cập field không được phép dù JSON hợp lệ. Dùng **DTO, enum allowlist, giá trị có giới hạn và query templates**; Java adapter tự tạo JSON/DSL bằng builder hoặc JSON tree. Nếu có DSL quản trị riêng, phải giới hạn quyền, quota, thời gian, field và audit.

## 8. Java: xây JSON Query DSL an toàn với Jackson

Ví dụ dưới đây dùng **Jackson ObjectMapper** để tạo body JSON thay vì nối raw user input vào một đoạn JSON string. Đây là phần query builder độc lập; transport HTTP sẽ được minh họa sau.

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;

public final class CourseSearchQueryFactory {
    private final ObjectMapper mapper;

    public CourseSearchQueryFactory(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public ObjectNode build(
            String tenantId, String text,
            String level, int size) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("Thiếu tenantId");
        }
        if (text == null || text.isBlank()
                || text.length() > 200) {
            throw new IllegalArgumentException("Từ khóa không hợp lệ");
        }
        if (size < 1 || size > 50) {
            throw new IllegalArgumentException("pageSize không hợp lệ");
        }
        if (level != null
                && !level.equals("BEGINNER")
                && !level.equals("INTERMEDIATE")
                && !level.equals("ADVANCED")) {
            throw new IllegalArgumentException("level không hỗ trợ");
        }

        ObjectNode body = mapper.createObjectNode();
        body.put("size", size);
        body.put("track_total_hits", false);

        ArrayNode sourceFields = body.putArray("_source");
        sourceFields.add("tenantId");
        sourceFields.add("courseId");
        sourceFields.add("title");
        sourceFields.add("publishedAt");

        ObjectNode bool =
            body.putObject("query").putObject("bool");
        ArrayNode filters = bool.putArray("filter");
        filters.addObject()
            .putObject("term").put("tenantId", tenantId);
        filters.addObject()
            .putObject("term").put("status", "PUBLISHED");

        if (level != null) {
            filters.addObject()
                .putObject("term").put("level", level);
        }

        ObjectNode multi = bool.putArray("must")
            .addObject().putObject("multi_match");
        multi.put("query", text);
        ArrayNode fields = multi.putArray("fields");
        fields.add("title^4");
        fields.add("title.folded^2");
        fields.add("description");

        ArrayNode sorts = body.putArray("sort");
        sorts.addObject().putObject("_score")
            .put("order", "desc");
        sorts.addObject().putObject("publishedAt")
            .put("order", "desc")
            .put("missing", "_last");
        sorts.addObject().putObject("courseId")
            .put("order", "asc");

        return body;
    }
}
~~~

**Mọi field truy vấn đều do code quyết định**. TenantId, text và level được Jackson encode thành JSON values, nên một từ khóa chứa dấu nháy hoặc dấu ngoặc không tự chèn thêm một query clause. Điều này vẫn **không thay thế validation tài nguyên**: từ khóa 200 ký tự với những kiểu truy vấn nâng cao có thể gây tải khác nhau; ở đây chỉ cho phép multi_match đã định.

### 8.1. HTTP POST tới index alias được cấu hình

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

public final class SearchHttpGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI searchEndpoint;

    public SearchHttpGateway(
            HttpClient http,
            ObjectMapper mapper,
            URI searchEndpoint) {
        this.http = http;
        this.mapper = mapper;
        // Endpoint lấy từ cấu hình server tin cậy,
        // ví dụ https://search.example/_search alias cụ thể.
        this.searchEndpoint = searchEndpoint;
    }

    public String searchJson(ObjectNode body)
            throws IOException, InterruptedException {

        String json = mapper.writeValueAsString(body);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(searchEndpoint)
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(4))
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8));

        int code = response.statusCode();
        if (code == 429 || code >= 500) {
            throw new IllegalStateException(
                "Search backend tạm không sẵn sàng: " + code);
        }
        if (code < 200 || code >= 300) {
            throw new IllegalArgumentException(
                "Search request bị từ chối: " + code);
        }
        return response.body();
    }
}
~~~

**Đây là minh họa HTTP transport, chưa phải client production.** SearchEndpoint phải là URL tuyệt đối từ cấu hình chứa đúng index alias, ví dụ **https://search.example/courses_read/_search**. Không cho caller đổi host hoặc index alias tùy ý; nếu không, có rủi ro SSRF/truy cập sai index. Mã không thể kết nối tới một cluster yêu cầu xác thực cho tới khi thêm cơ chế auth/TLS tương ứng. Không log response body lỗi nguyên văn vì có thể chứa dữ liệu nhạy cảm.

Trong code production, tạo **exception có phân loại** thay vì dùng IllegalStateException/IllegalArgumentException chung, dùng asynchronous client hoặc official SDK khi phù hợp, đặt connect timeout, auth provider và tổng deadline. Nếu dùng endpoint AWS managed có SigV4, phải dùng credential/signing adapter đúng môi trường; ví dụ HttpClient này không tự ký SigV4.

### 8.2. Đọc SearchResponse và map về DTO

Ví dụ mapping độc lập từ JSON response:

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

public final class SearchHitMapper {
    private final ObjectMapper mapper;

    public SearchHitMapper(ObjectMapper mapper) {
        this.mapper = mapper;
    }

    public List<CourseSearchHit> map(
            String responseJson, String expectedTenantId)
            throws java.io.IOException {

        JsonNode root = mapper.readTree(responseJson);
        JsonNode hits = root.path("hits").path("hits");
        if (!hits.isArray()) {
            throw new IllegalStateException("Search response sai kiểu");
        }

        List<CourseSearchHit> result = new ArrayList<>();
        for (JsonNode hit : hits) {
            JsonNode source = hit.path("_source");
            String tenant = source.path("tenantId").asText();
            if (!expectedTenantId.equals(tenant)) {
                throw new IllegalStateException(
                    "Search hit sai phạm vi tenant");
            }

            JsonNode scoreValue = hit.path("_score");
            double score = scoreValue.isNumber()
                ? scoreValue.asDouble()
                : 0.0;

            result.add(new CourseSearchHit(
                tenant,
                source.path("courseId").asText(),
                source.path("title").asText(),
                Instant.parse(
                    source.path("publishedAt").asText()),
                score
            ));
        }
        return List.copyOf(result);
    }
}
~~~

Mapper là ví dụ để thấy boundary Java ↔ JSON: thực tế cần phân biệt field bị thiếu, null, invalid date, source bị tắt, score null, và mapping/tenant violation. Không âm thầm coi tất cả lỗi decode là “không tìm thấy”. Việc check tenant ở response giúp phát hiện sai contract, nhưng **không thay authorization và filter trước query**.

### 8.3. Dùng official SDK khi cần type safety và tính năng nâng cao

Mẫu Java Elasticsearch API Client (khái niệm, kiểm tra API theo version):

~~~java
// Phác thảo cho client Elasticsearch Java API tương thích:
// ElasticsearchClient client = ...;
//
// SearchResponse<CourseSearchDocument> result =
//     client.search(s -> s
//         .index("courses_read")
//         .size(20)
//         .query(q -> q.bool(b -> b
//             .filter(f -> f.term(t -> t
//                 .field("tenantId").value(tenantId)))
//             .filter(f -> f.term(t -> t
//                 .field("status").value("PUBLISHED")))
//             .must(m -> m.match(mm -> mm
//                 .field("title").query(text))))),
//         CourseSearchDocument.class);
~~~

Với OpenSearch, dùng **OpenSearch Java Client** tương thích version và mapping tương ứng thay vì chỉ thay tên class trong đoạn code. **Code block trên là phác thảo API** chứ không phải chương trình có thể biên dịch độc lập; phần trước bằng Java HttpClient là ví dụ cụ thể về việc xây và gửi JSON. Khi triển khai thật, compile và integration test theo dependency đã khóa version trong dự án.

## 9. Phân trang, sort và tính ổn định của kết quả

Một API tìm kiếm có thể cần trang 1, 2, 3. Có hai chiến lược phổ biến:

| Chiến lược | Cách hoạt động | Giới hạn |
| --- | --- | --- |
| **from + size** | Bỏ qua N hit đầu rồi lấy trang | Deep pagination tốn chi phí, chịu giới hạn cửa sổ kết quả cấu hình |
| **search_after** | Tiếp tục sau các giá trị sort của hit cuối | Cần sort ổn định, giữ điều kiện query, token đúng |
| **PIT + search_after** khi version hỗ trợ | Tìm theo một point-in-time view | PIT có vòng đời, tiêu thụ tài nguyên và cần cleanup/expiry |
| **scroll/batch extraction** ở trường hợp phù hợp | Duyệt dữ liệu lớn cho job | Không phải lựa chọn mặc định cho UI tương tác |

Nếu UI có hai hits cùng publishedAt, dùng **courseId** hoặc một khóa keyword định danh làm tie-breaker. Không sort trực tiếp trên field không có mapping phù hợp; cũng không dựa vào **_id** làm sort key mặc định khi engine/version không hỗ trợ hiệu quả. Khóa courseId chỉ duy nhất trong tenant, nên query đã phải được scoped tenant.

Ví dụ continuation:

~~~json
{
  "size": 20,
  "sort": [
    { "publishedAt": "desc" },
    { "courseId": "asc" }
  ],
  "search_after": [
    "2026-11-20T09:00:00.000Z",
    "course-098"
  ],
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId": "org-42" } },
        { "term": { "status": "PUBLISHED" } }
      ]
    }
  }
}
~~~

**Các giá trị search_after phải lấy từ mảng sort của hit cuối do server trả về**, đúng kiểu/đơn vị và cùng thứ tự sort. Đừng tự dựng timestamp text đoán định từ _source nếu response sort dùng dạng number/epoch hoặc format khác. Ví dụ này minh họa trường hợp hai sort values được trả dưới dạng chuỗi tương ứng. Nếu ranking theo _score, token cần bao gồm _score và những sort fields tiếp theo theo đúng response.

### 9.1. Token phân trang cần được kiểm soát

Một continuation token của HTTP API nên gắn với:

- Tenant đã được ủy quyền; trạng thái/level/filter và query text normalized.
- Index alias/version hoặc PIT identifier nếu dùng PIT.
- Sort spec, pageSize và các giá trị search_after.
- Hạn sử dụng/token signature hoặc dữ liệu lưu server-side.

Không cho client sửa token để tìm sang tenant khác, đổi index hoặc lấy size rất lớn. PIT không tồn tại vĩnh viễn và index/alias có thể thay trong reindex; quy định behavior khi token cũ không còn hợp lệ. Ngay cả với search_after, nếu không có PIT và dữ liệu liên tục thay đổi, các hit có thể trùng/thiếu giữa trang; không tuyên bố exactly-once.

## 10. Kiểm soát chi phí truy vấn tìm kiếm

Parameterization/JSON builders giúp tránh lỗi cú pháp và giới hạn quyền điều khiển query, nhưng **một query hợp lệ vẫn có thể rất đắt**.

Các rủi ro:

- Truy vấn wildcard/regex với độ phức tạp cao hoặc leading wildcard trên lượng dữ liệu lớn.
- **fuzziness** quá rộng, số token và số field tăng không giới hạn.
- **nested queries** rất sâu, bucket aggregation cardinality cao.
- **from + size** vượt cửa sổ kết quả, sorting field thiếu doc values.
- **script queries** hay runtime field tính toán theo từng document.
- Quá nhiều clauses hoặc một terms list hàng trăm nghìn giá trị.
- Nhiều tenant nóng chia chung shard/cluster, gây cạnh tranh tài nguyên.

Đặt chính sách:

~~~text
text length       <= 200 ký tự
page size         1..50
sort              RELEVANCE | NEWEST | POPULAR
filters           tenantId, status, level, language, tags
terms list        <= giới hạn do sản phẩm định
aggregation types chỉ bộ đã duyệt
request deadline  có hạn và deadline end-to-end
max concurrency   có trần theo hệ thống/tenant
~~~

Các số trên là **ví dụ chính sách của ứng dụng**, không phải giới hạn cố định của Elasticsearch/OpenSearch. Cần chỉnh theo workload và SLO thực tế. Đừng cho user chuyển query request thành raw wildcard/regex/script/query_string/procedure tùy ý; nếu sản phẩm cung cấp advanced search, cần một DSL giới hạn, allowlist field/operator và budget theo quyền.

## 11. Đường ghi đúng: primary database → outbox/CDC → indexer

Giả sử một service cập nhật khóa học:

~~~text
1. UPDATE Course ở MongoDB: title đổi, revision=18.
2. INSERT/ghi outbox event nếu giao dịch nguồn hỗ trợ.
3. API trả kết quả ghi nghiệp vụ.
4. Worker lấy event và dựng CourseSearchDocument v18.
5. Worker index document vào Elasticsearch/OpenSearch.
6. Search API nhìn thấy dữ liệu sau refresh.
~~~

Điểm quan trọng nhất không nằm ở lệnh index, mà là **không để sự kiện thay đổi bị mất** nếu worker/cluster tìm kiếm tạm thời không sẵn sàng.

### 11.1. Tại sao không dual-write trực tiếp và coi là transaction?

~~~mermaid
flowchart TD
    A["HTTP sửa khóa học"] --> B["MongoDB cập nhật thành công"]
    B --> C["Java gọi search index"]
    C --> D{"Index operation thành công?"}
    D -- "Có" --> E["Trông như đã đồng bộ"]
    D -- "Timeout / service ngừng" --> F["Primary đã đổi, search còn dữ liệu cũ"]
    F --> G["Cần retry/repair/replay"]
~~~

Hai hệ khác nhau **không tự chia sẻ một transaction** chỉ vì code Java gọi chúng trong cùng một method. Nếu worker crash sau khi primary DB commit nhưng trước index write, không có bản ghi thay đổi có thể phát lại thì index có thể stale vô hạn.

Các cách tổ chức phổ biến:

| Cách | Ưu điểm | Điều cần kiểm soát |
| --- | --- | --- |
| **Transactional outbox** | Sự kiện được ghi cùng thay đổi nguồn trong khả năng transaction của nguồn | Publisher, event retention, checkpoint, duplicate |
| **CDC/change stream** | Không phải tự chèn mỗi outbox record cho mọi thay đổi | Resume token, retention, sự kiện xóa, bootstrap, schema |
| **Event-driven projection từ log nghiệp vụ** | Dễ thêm consumer/index khác khi event đủ thông tin | Ordering, replay, version, quyền và dữ liệu thiếu |
| **Periodic scan/reconciliation** | Có thể sửa drift, bootstrap index | Rất đắt nếu quét mọi item thường xuyên |
| **Dual-write đồng bộ** | Cài đặt ban đầu đơn giản | Không có atomicity xuyên hai hệ; phải có repair |

Không có một phương án outbox/CDC áp dụng y hệt cho MongoDB, Cassandra, DynamoDB và Neo4j. Chọn theo transaction/change capture thực tế của source, độ trễ cho phép và yêu cầu audit.

### 11.2. Event contract cần identity, revision và operation

Ví dụ một event:

~~~json
{
  "eventId": "evt-9901",
  "aggregateType": "COURSE",
  "tenantId": "org-42",
  "aggregateId": "course-100",
  "revision": 18,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T09:15:00Z"
}
~~~

Một event xóa hoặc thu hồi quyền:

~~~json
{
  "eventId": "evt-9902",
  "aggregateType": "COURSE",
  "tenantId": "org-42",
  "aggregateId": "course-100",
  "revision": 19,
  "operation": "REMOVE_FROM_SEARCH",
  "occurredAt": "2026-11-29T09:16:00Z"
}
~~~

**eventId** phục vụ nhận diện event; **aggregateId + tenantId** xác định document; **revision** là version tăng đơn điệu cho cùng aggregate; **operation** quyết định index/update/delete. Không dùng thời gian xử lý worker làm revision nếu nhiều worker có clock khác nhau và event có thể tới sai thứ tự.

**Payload của event** nên được thiết kế theo quyền/retention. Có thể chứa toàn bộ dữ liệu đã được sanitize, hoặc chỉ chứa ID và revision để indexer **hydrate lại từ source**. Nếu hydrate từ trạng thái nguồn mới hơn, cần nhận thức rằng snapshot được dựng có thể thuộc revision mới hơn event hiện tại; pipeline phải thống nhất version được ghi.

### 11.3. Các bước indexer nên có

~~~mermaid
flowchart TD
    A["Nhận event"] --> B["Validate identity, revision, operation"]
    B --> C{"UPSERT hay REMOVE?"}
    C -- "UPSERT" --> D["Đọc source/cấu trúc sanitized projection"]
    D --> E{"Còn public và được index?"}
    E -- "Có" --> F["Index document theo deterministic ID/version"]
    E -- "Không" --> G["Delete/tombstone theo version"]
    C -- "REMOVE" --> G
    F --> H["Ghi nhận success/checkpoint"]
    G --> H
    F -- "Lỗi tạm thời" --> I["Retry có giới hạn"]
    G -- "Lỗi tạm thời" --> I
    I --> J{"Đã quá giới hạn?"}
    J -- "Có" --> K["DLQ + alert + repair"]
    J -- "Không" --> C
~~~

**Checkpoint chỉ được tiến sau khi thao tác đã được xác nhận theo contract**, không phải ngay khi gửi request hoặc chỉ thấy HTTP 200 của một bulk request mà chưa kiểm tra kết quả từng item. Nếu connector/broker có at-least-once delivery, một event có thể xuất hiện nhiều lần; phải thiết kế idempotency.

## 12. Event đến sai thứ tự: cùng _id chưa đủ để tránh stale write

Giả sử:

~~~text
T1: Course v18 title = "Java nâng cao".
T2: Course v19 title = "Java bảo mật".

Worker B xử lý v19 nhanh, ghi search index.
Worker A xử lý v18 chậm, ghi đè sau.

Kết quả: Search document quay về v18 (stale).
~~~

Nếu chỉ dùng cùng **_id**, thao tác index lần sau có thể thay document theo thứ tự xử lý, không phải theo revision nghiệp vụ. Cần một giao thức **version-aware**.

### 12.1. Chiến lược kiểm soát version

- Định nghĩa **revision nguyên tăng** tại write model cho mỗi (tenantId, aggregateId).
- Khi cập nhật search index, có thể dùng **external versioning** hoặc cơ chế compare-and-set tương thích phiên bản Elasticsearch/OpenSearch. Phải hiểu rõ API/index version behavior và trường hợp version conflict.
- Với event duplicate, nhận diện **cùng eventId/revision** và kiểm tra payload/operation có nhất quán; không tự gán revision mới khi retry.
- Với external versioning kiểu **external**, thao tác có version nhỏ hơn hoặc bằng version hiện tại bị từ chối theo semantics API. Nếu dùng chế độ cho phép version bằng nhau như **external_gte** ở phiên bản tương thích, phải bảo đảm cùng revision có **payload giống hệt**, nếu không duplicate có thể ghi đè bất ngờ.
- Nếu indexer hydrate current state từ primary, có thể áp một quy tắc “ghi snapshot mới nhất” và dùng revision của snapshot, thay vì revision cũ của event kích hoạt.
- Reconciliation định kỳ cần phát hiện document stale hoặc thiếu bằng revision/source IDs.

### 12.2. Xóa cũng phải bảo vệ khỏi sự kiện cũ

Một bug đặc biệt nguy hiểm:

~~~text
v18: PUBLISHED
v19: PRIVATE -> delete khỏi search
Worker xử lý v19 trước -> document bị xóa.
Worker xử lý v18 sau -> document bị tạo lại.
~~~

Đây vừa là lỗi consistency vừa có thể là lỗi **rò dữ liệu**. Cần định nghĩa **tombstone/revision watermark** hoặc cơ chế versioning cho delete, để v18 không hồi sinh document sau v19.

**Đừng chỉ dựa vào tombstone version nội bộ của search engine như một ledger vĩnh viễn.** Các phiên bản engine có khoảng thời gian giữ metadata delete/version riêng; sau cleanup hoặc reindex, lịch sử đó có thể không còn. Nếu cần chống stale re-create lâu dài, lưu **revision và trạng thái đã xóa ở nguồn sự thật hoặc projection state bền vững**, hoặc luôn hydrate current source và từ chối event không còn hợp lệ. Đặc biệt với quyền/private, đường cấp quyền vẫn phải đọc trạng thái hiện hành.

### 12.3. Idempotency không chỉ là “index lại một lần nữa”

Một event duplicate có thể an toàn khi cùng deterministic _id, cùng revision và cùng payload, nhưng những thứ sau vẫn gây vấn đề:

- Một retry tạo **random document ID** mới.
- Một pipeline tính popularity hoặc thời gian index theo mỗi attempt.
- Một event cũ ghi đè document mới hơn.
- Một delete bị đảo ngược bởi delayed upsert.
- Một listener gửi email/notification từ mỗi attempt.

Quy tắc: **eventId ổn định, aggregate key ổn định, revision có contract, operation xác định, side effects được tách, retry theo lỗi và DLQ có cơ chế replay**.

## 13. Bulk API: nhanh hơn nhưng phải kiểm tra từng operation

Khi index hàng nghìn khóa học, gửi từng request đơn lẻ có thể tốn round trip. Bulk API nhận **NDJSON**: mỗi action metadata và phần source (nếu có) nằm trên những dòng riêng; payload thường phải có **newline cuối**.

~~~http
POST /_bulk
Content-Type: application/x-ndjson
~~~

~~~text
{"index":{"_index":"courses_write","_id":"org-42:course-100"}}
{"tenantId":"org-42","courseId":"course-100","title":"Java bảo mật","status":"PUBLISHED","level":"INTERMEDIATE","language":"vi","tags":["java","security"],"publishedAt":"2026-11-29T09:00:00Z","popularity":150,"revision":18}
{"delete":{"_index":"courses_write","_id":"org-42:course-101"}}
~~~

**Ví dụ trên chỉ minh họa định dạng NDJSON**, chưa cung cấp external version hay đầy đủ dữ liệu mapping strict cho mọi document. Để gửi thật, phải đảm bảo alias write hợp lệ, document có field/schema contract, ID được encode chuẩn, phiên bản phù hợp và một newline kết thúc body.

### 13.1. HTTP 200 không có nghĩa mọi item thành công

Bulk response có thể báo:

~~~json
{
  "took": 12,
  "errors": true,
  "items": [
    {
      "index": {
        "_id": "org-42:course-100",
        "status": 201
      }
    },
    {
      "delete": {
        "_id": "org-42:course-101",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "example transient rejection"
        }
      }
    }
  ]
}
~~~

Đây là **response rút gọn minh họa**, không nhất thiết chứa mọi field mà engine trả. Worker phải kiểm tra **errors** và từng item status/error; operation thành công được checkpoint, operation thất bại được phân loại và xử lý riêng.

| Trạng thái item | Hướng xử lý |
| --- | --- |
| Thành công theo action | Xác nhận operation; ghi nhận revision |
| **429** hoặc lỗi tạm thời phù hợp | Retry phần thất bại với backoff/jitter, giảm concurrency/batch size |
| **400 mapping_error** | Lỗi schema/dữ liệu, không retry cùng payload vô hạn |
| **409 version conflict** | Có thể là stale/duplicate event theo hợp đồng version; kiểm chứng trước khi bỏ qua |
| **401/403** | Lỗi credential/quyền, không biến thành cache miss |
| **404 alias/index không tồn tại** | Điều tra deploy/alias và chỉ mục bị xóa nhầm |
| Timeout sau bulk | Kết quả không rõ; replay phải idempotent/version-aware |

### 13.2. Batch sizing và backpressure

Không gộp một triệu documents thành một bulk request. Theo dõi:

- Kích thước **bytes** mỗi batch và số item.
- Latency, tỷ lệ lỗi/429, thời gian chờ queue.
- CPU/heap, ingest thread pressure, disk I/O và merge pressure.
- Số worker song song, độ lệch dữ liệu theo tenant/index.
- Lag giữa event source và revision cuối đã index thành công.

Chọn batch size bằng benchmark; không có một “1000 docs/batch luôn tối ưu” cho mọi workload. Tách **lỗi tạm thời** khỏi **poison document** và có dead-letter queue cho lỗi cần can thiệp, với payload được bảo vệ khỏi lộ dữ liệu cá nhân.

### 13.3. Tách bulk worker khỏi HTTP request

Khi người dùng publish khóa học, API nên xác nhận thao tác tại **source of truth** theo hợp đồng. Worker index chạy độc lập với queue/outbox. Nếu sản phẩm muốn hiển thị ngay một khóa học vừa sửa, trả representation trực tiếp từ nguồn ở màn hình chi tiết hoặc hiển thị trạng thái “đang đồng bộ tìm kiếm”, không bắt request tìm kiếm chung phải refresh mọi shard.

## 14. Reindex và alias: thay schema/analyzer không cần downtime dài

Giả sử index **courses_v1** dùng standard analyzer, phiên bản mới muốn thêm field **title.folded** và thay chiến lược tìm kiếm tiếng Việt. Thay đổi analyzer index-time của field đang tồn tại thường **không thể chỉ sửa mapping rồi tự có token mới**. Cần xây một index mới.

Một workflow:

1. Tạo **courses_v2** với mapping/analyzer đã review.
2. Backfill từ **source of truth** hoặc nguồn snapshot được bảo đảm phù hợp. Không mặc định index cũ luôn là bản sao hoàn chỉnh, sạch và mới nhất.
3. Ghi nhận điểm bắt đầu/offset của event stream; xử lý các thay đổi đến trong thời gian backfill.
4. Dùng revision/watermark để tránh việc backfill cũ ghi đè event mới.
5. Đối soát số lượng, sample IDs, freshness, mapping exceptions, relevance và query latency.
6. Chuyển alias đọc/ghi theo kế hoạch, với thao tác alias update phù hợp và khả năng rollback.
7. Theo dõi sau chuyển, giữ index cũ có thời hạn cần thiết rồi dọn bằng quy trình có kiểm soát.

### 14.1. Alias đọc và alias ghi

~~~text
courses_read  -> courses_v1
courses_write -> courses_v1 (một write target được định nghĩa)

Backfill:
courses_v2   -> index vật lý mới

Sau cutover:
courses_read  -> courses_v2
courses_write -> courses_v2
~~~

Cần bảo đảm **write alias chỉ có một write index hợp lệ** hoặc cấu hình is_write_index đúng nếu alias trỏ nhiều index theo tính năng/phiên bản. Không để search API query cả v1/v2 và trả duplicate không mong muốn trong lúc chuyển đổi.

Ví dụ một thao tác cập nhật alias:

~~~http
POST /_aliases
Content-Type: application/json
~~~

~~~json
{
  "actions": [
    {
      "remove": {
        "index": "courses_v1",
        "alias": "courses_read"
      }
    },
    {
      "add": {
        "index": "courses_v2",
        "alias": "courses_read"
      }
    }
  ]
}
~~~

Đây là **ví dụ chỉ đổi alias đọc**. Write alias cần được chuyển bằng một kế hoạch đồng bộ với producer/indexer; nếu ngừng worker hoặc cutover không đúng lúc, có thể mất một khoảng event. Khả năng atomicity của thao tác alias và những check/exception cần được xác minh trên server version. Trước khi cho phép đọc v2, phải có quy trình bắt kịp event mới và kiểm tra index readiness.

### 14.2. Reindex không phải chỉ là copy document cũ

Với thay đổi mapping/analyzer, có thể sử dụng API reindex của engine khi thích hợp, nhưng **copy từ index cũ** cũng có thể copy dữ liệu stale, PII hoặc bug projection cũ. Một rebuild từ source-of-truth đã sanitize, có checkpoint và replay event có thể đáng tin hơn.

Nếu một khóa học đổi status sang PRIVATE trong lúc backfill, cần quyết định revision thắng và bảo vệ xóa. **Reindex mà không xử lý concurrent deletes** là một cách hồi sinh tài liệu đã bị thu hồi quyền.

## 15. Search indexing và vòng đời dữ liệu

Với khóa học đã xóa hoặc bị ẩn, luồng chuẩn không chỉ là sửa text:

~~~text
Primary:
  Course status -> PRIVATE (revision 20)
     hoặc DELETE Course (revision 21)

Change event:
  REMOVE_FROM_SEARCH(tenantId, courseId, revision)

Indexer:
  Gỡ document khỏi courses_write
  hoặc cập nhật visibility nếu chính sách cho phép

Search:
  Sau refresh không còn trả hit đó theo query công khai
~~~

Chọn **delete khỏi index** hay giữ document PRIVATE được filter tùy mô hình quyền, nhưng với dữ liệu nhạy cảm, **đừng chỉ tin filter status sẽ bảo vệ nếu có nhiều API dùng trực tiếp cùng index**. Có thể thiết kế **public index** chỉ chứa nội dung công khai và một index nội bộ có quyền riêng.

TTL/retention ở primary DB không tự chạy delete document trong search index. Worker/reconciler phải xử lý TTL và deletions nếu cần. Elasticsearch/OpenSearch có cơ chế lifecycle quản lý index/retention tùy sản phẩm/phiên bản, nhưng **xóa một index theo tuổi không thay chính sách xóa từng course** trong index đang hoạt động.

### 15.1. Right to erasure và snapshot

Xóa search document là một bước trong quy trình xóa dữ liệu. Nếu có snapshots/backups, replicas, logs hoặc hệ downstream khác, phải có chính sách retention/xóa theo yêu cầu pháp lý/nghiệp vụ thực tế. Không khẳng định “HTTP DELETE trả 200” nghĩa là mọi byte đã biến mất khỏi mọi bản sao.

### 15.2. Search availability không quyết định availability nghiệp vụ

Nếu index/search cluster gặp sự cố:

- API mở một khóa học theo ID có thể tiếp tục đọc từ source-of-truth.
- API search có thể trả lỗi phụ thuộc, dữ liệu cache công khai được phép hoặc giao diện degraded; không giả bộ trả trang rỗng như thể không có khóa học.
- Không cho phép mua/ghi danh dựa chỉ trên search hit stale mà bỏ qua validation nghiệp vụ.
- Indexer cần queue/backoff, không đẩy primary DB vào tình trạng overload khi phục hồi hàng triệu event tồn đọng.

Lựa chọn degraded mode cần công bố rõ cho sản phẩm và theo dõi số liệu, không che một outage bằng kết quả rỗng.

## 16. Java: minh họa ghi document với version từ nguồn chính

Một adapter indexing có thể dùng **Elasticsearch Java API Client**, **OpenSearch Java Client** hoặc REST API. Để thấy chính xác cơ chế **deterministic ID + external revision**, ví dụ dưới dùng Java HttpClient với REST endpoint; cú pháp external versioning cần đối chiếu tính tương thích của engine/version được triển khai.

### 16.1. Document ID không nhập nhằng

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Objects;

public final class SearchDocumentIds {
    private static String part(String input) {
        Objects.requireNonNull(input);
        if (input.isBlank()) {
            throw new IllegalArgumentException("ID rỗng");
        }
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(input.getBytes(StandardCharsets.UTF_8));
    }

    public static String course(
            String tenantId, String courseId) {
        return part(tenantId) + "." + part(courseId);
    }
}
~~~

Base64 URL-safe không chứa dấu chấm phân cách hai thành phần, nên ID không nhập nhằng. Nó **không phải mã hóa bảo mật**: người khác có thể giải ngược tenantId/courseId. Vì vậy không dùng email hoặc token bí mật làm document ID. TenantId/courseId phải được chuẩn hóa theo business contract trước khi tính ID.

### 16.2. Ghi document bằng HTTP PUT có external revision

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

import com.fasterxml.jackson.databind.ObjectMapper;

public record CourseSearchDocument(
    String tenantId,
    String courseId,
    String title,
    String description,
    String status,
    String level,
    String language,
    java.util.List<String> tags,
    java.time.Instant publishedAt,
    long popularity,
    long revision
) {}

public final class CourseIndexHttpWriter {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI baseUri; // Trusted server configuration.

    public CourseIndexHttpWriter(
            HttpClient http, ObjectMapper mapper,
            URI baseUri) {
        this.http = http;
        this.mapper = mapper;
        this.baseUri = baseUri;
    }

    public void indexPublished(CourseSearchDocument doc)
            throws IOException, InterruptedException {
        if (doc.revision() <= 0
                || !"PUBLISHED".equals(doc.status())) {
            throw new IllegalArgumentException(
                "Không được index revision/status này");
        }

        String id = SearchDocumentIds.course(
            doc.tenantId(), doc.courseId());
        String path = "/courses_write/_doc/" + id
            + "?version=" + doc.revision()
            + "&version_type=external";

        String json = mapper.writeValueAsString(doc);
        HttpRequest request = HttpRequest.newBuilder()
            .uri(baseUri.resolve(path))
            .header("Content-Type", "application/json")
            .timeout(Duration.ofSeconds(5))
            .PUT(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 409) {
            throw new IllegalStateException(
                "Revision conflict: cần phân loại stale/duplicate");
        }
        if (response.statusCode() < 200
                || response.statusCode() >= 300) {
            throw new IllegalStateException(
                "Index operation failed: HTTP "
                + response.statusCode());
        }
    }
}
~~~

**Ví dụ có chủ đích giới hạn phạm vi**: không có auth/TLS provider, retry/backoff, kiểm tra kích thước body, mapper cho JavaTimeModule hoặc phân loại exception production. Một ObjectMapper thực tế cần cấu hình serializing **Instant** thành ISO-8601 tương thích mapping date. **baseUri** phải đến từ cấu hình tin cậy và trỏ đúng host. Nếu backend managed yêu cầu SigV4 hay xác thực khác, HttpClient thường không tự xử lý.

**External version** trong mẫu có nghĩa version của document tăng theo revision nguồn. Một operation với revision nhỏ hơn/không hợp lệ sẽ bị conflict theo semantics engine. **409 không phải luôn là lỗi cần retry**: đôi khi đó là một event stale hoặc duplicate. Đọc revision nguồn/index và kiểm tra hợp đồng trước khi đánh dấu đã xử lý.

### 16.3. Xóa theo revision và xử lý tombstone

REST:

~~~http
DELETE /courses_write/_doc/<encoded-id>?version=19&version_type=external
~~~

Ở đây **encoded-id** là ID sinh bởi SearchDocumentIds, không phải raw user input. Nếu delete thất bại do version conflict, không retry vô điều kiện. Nếu document không tồn tại hoặc đã bị xóa, cần phân biệt **not found, duplicate/stale delete, revision mới hơn** theo contract. Đối với một event v18 tới sau delete v19, adapter phải bảo đảm nó không được phép hồi sinh dữ liệu.

**Cảnh báo:** metadata delete/version do search engine giữ có thời hạn theo cấu hình/engine. Muốn chống replay cũ sau thời gian dài hay sau reindex, cần **revision watermark/tombstone từ nguồn hoặc projection state bền vững**, không chỉ tin một DELETE đã nhận HTTP 2xx.

### 16.4. Thêm cấu hình auth và driver theo môi trường

Ví dụ HTTP trên giúp đọc hiểu wire contract, nhưng trong hệ thống thật:

- Dùng dependency Elasticsearch Java Client hoặc OpenSearch Java Client **khóa phiên bản tương thích server**, hoặc một HTTP adapter được duy trì đầy đủ.
- Cấu hình TLS, certificate verification, quyền index/write alias, secret rotation và retry policy.
- Không chấp nhận baseUri, alias, index name, script, REST path từ request người dùng.
- Tách client đọc (search) và client ghi (indexer) theo quyền ít nhất nếu cần.
- Đặt connection limits, deadline, structured metrics và tracing với query shape/operationId.
- Kiểm thử API version, mapping, external version, bulk result và alias trên môi trường đúng phiên bản engine.

## 17. Scale và độ tin cậy: shards, replicas, refresh và lưu trữ

Search engine phục vụ nhiều truy vấn đồng thời nhưng không có nghĩa một index có thể tăng vô hạn mà không cần vận hành.

### 17.1. Quyết định về shard

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Mỗi index có bao nhiêu primary shards? | Ảnh hưởng phân phối dữ liệu và chi phí shard metadata |
| Số lượng replica? | Chịu lỗi, khả năng phục vụ đọc và chi phí storage/ghi |
| Kích thước shard, segment count? | Ảnh hưởng recovery, merge, heap và tail latency |
| Có hot tenant/hot field hay không? | Tài nguyên phân phối không đều |
| Refresh interval được đặt thế nào? | Độ trễ search visibility so với indexing throughput |
| Storage retention và snapshots? | Khôi phục index và chi phí dài hạn |
| Nhiều index nhỏ mỗi tenant hay một index chung? | Tradeoff isolation, shard overhead, quản lý schema |

Không có một số shard cố định “đúng cho mọi index”. Sizing phải dựa trên kích thước dữ liệu, tần suất update, số replicas, lưu lượng search, latency mục tiêu, bộ nhớ và thử nghiệm. Quá nhiều shard nhỏ làm tăng overhead; quá ít shard lớn có thể hạn chế song song hóa/recovery tùy tình huống. Một số thay đổi shard topology cần split/shrink/reindex theo khả năng phiên bản, nên phải lập kế hoạch trước.

### 17.2. Refresh, flush, merge và durability là những việc khác nhau

- **Refresh:** làm document mới/đã sửa có thể được search theo NRT semantics.
- **Replica và ghi nhận operation:** ảnh hưởng khả năng chịu lỗi, nhưng phụ thuộc replication/write acknowledgement và trạng thái cluster.
- **Flush/translog và segment merge:** phục vụ quản lý lưu trữ/phục hồi/hiệu năng theo engine; không đồng nghĩa một document xuất hiện trong search.
- **Snapshot/restore:** phương án khôi phục cluster/index, không thay thế source-of-truth nếu index bị drift.
- **Reindex:** tái tạo search projection từ dữ liệu nguồn/schema mới, khác restore snapshot ở mục đích và tính mới.

Khi bài toán cần durability nghiệp vụ mạnh, không tự suy rằng “search document đã searchable” tương đương bản ghi chính đã commit theo điều kiện transaction. Tương tự, một primary DB ổn định không thay thế việc backup/giám sát search cluster nếu thời gian rebuild dài ảnh hưởng SLO.

### 17.3. Tài nguyên và chi phí

Cần theo dõi:

- Query/search latency p50/p95/p99, số request, queue/rejection.
- Indexing throughput, bulk latency, số 429 và failed operations.
- Heap/GC, CPU, memory/circuit breaker, disk utilization và I/O.
- Segment count, shard count/size, replica availability và cluster health.
- Refresh/merge pressure và số concurrent heavy aggregations.
- Event backlog, end-to-end indexing lag và tuổi event cũ nhất chưa index.
- Tỷ lệ documents sai revision, thiếu dữ liệu, không khớp tenant/status hoặc lỗi mapping.

**Không dùng một index lớn chung rồi tin tenantId filter tự cô lập tài nguyên.** Nếu một tenant chiếm phần lớn truy vấn, quota, rate limit, routing hoặc kiến trúc tách biệt cần được đánh giá; routing theo tenant có thể tối ưu trong một số tình huống nhưng cũng gây hot shards, và mọi đường ghi/đọc phải thống nhất routing key nếu dùng.

## 18. Multi-tenancy và bảo vệ dữ liệu trong search index

Với một cluster chứa nhiều tổ chức:

~~~text
HTTP user -> authentication
          -> authorization được quyền tenant org-42
          -> search DTO đã validate
          -> bool.filter term tenantId=org-42
          -> Elasticsearch/OpenSearch
          -> DTO chỉ chứa field công khai
          -> với nội dung nhạy cảm: kiểm tra source-of-truth
~~~

Không cho client gửi raw tenantId rồi truy vấn theo đó mà không kiểm tra membership. **term filter tenantId không phải một cơ chế xác thực người dùng**; với một credential có quyền truy cập toàn index, mã query bị bỏ sót filter có thể lộ dữ liệu chéo tenant.

Các biện pháp:

1. **API authorization:** xác định tenant hợp lệ từ security context và kiểm tra quyền hành động.
2. **Query builder tập trung:** luôn thêm tenant/status/visibility filters cho mọi đường search/suggest/aggregation.
3. **Field projection:** không index dữ liệu nhạy cảm không phục vụ search; tránh trả raw _source ra client.
4. **Cluster credentials:** phân quyền đọc/ghi/schema/alias theo chức năng; không dùng admin credential cho mọi HTTP request.
5. **Index-level hoặc document-level security** nếu phiên bản/edition/dịch vụ hỗ trợ và yêu cầu; không mặc định tính năng này có sẵn hay thay thế API checks.
6. **Audit/retention:** log query shape, latency và lỗi; che PII, bảo vệ snapshots và DLQ.
7. **Fail-closed cho hành động nhạy cảm:** đọc source/authorization mới nhất trước download, purchase, publish hoặc sửa.

### 18.1. Một nguy cơ đặc biệt: stale quyền truy cập

Giả sử một course chuyển từ PUBLIC sang PRIVATE. Source commit ngay, nhưng index nhận event muộn 10 giây. Nếu một API download dùng search hit làm bằng chứng quyền truy cập, người không còn quyền có thể lấy nội dung. Do đó **search result là candidate/reference**, còn endpoint phát nội dung/side effect phải thực thi access check theo dữ liệu có thẩm quyền.

### 18.2. Truy vấn full-text cũng có rủi ro lộ dữ liệu

Ngay cả khi API không trả nội dung field, việc một tài liệu bí mật **xuất hiện trong count/facet/autocomplete** vẫn có thể tiết lộ sự tồn tại của nó. Vì vậy **facet/suggest/total hits** phải áp cùng visibility constraints, hoặc dùng public search index không chứa các document bí mật.

### 18.3. Không tin highlight HTML và raw search input

Từ khóa và nội dung do người dùng tạo có thể chứa HTML/script-like text. Khi render snippet, frontend phải escape/sanitize theo ngữ cảnh. Parameterizing JSON tránh việc người dùng chèn Query DSL tùy ý, nhưng không tự chống XSS ở browser. Đồng thời cần giới hạn regex/wildcard, số từ, kích thước query và time budget để giảm rủi ro resource exhaustion.

## 19. Error handling: kết quả rỗng không đồng nghĩa index lỗi

| Tình huống | Phân loại | Đường xử lý |
| --- | --- | --- |
| Search hợp lệ trả 0 hits | Kết quả nghiệp vụ | Trả danh sách rỗng, có thể gợi ý sửa từ khóa |
| Query body sai mapping/type | Validation/mapping bug | Sửa query/index, metrics, không retry vô hạn |
| Alias/index không tồn tại | Lỗi deploy/cấu hình | Trả dependency error, alert, kiểm tra alias |
| Không đủ quyền 401/403 | Security/config | Không tự fallback sang credential admin |
| Search 429 hoặc overload | Quá tải tạm thời | Backoff/jitter/circuit breaker, kiểm soát retry storm |
| Search timeout/5xx | Lỗi phụ thuộc | Bounded retry nếu thao tác cho phép; degraded mode có contract |
| Search trả stale hit | Indexing lag/refresh | Với nghiệp vụ nhạy cảm, xác nhận từ source |
| Bulk trả errors=true | Partial failure | Kiểm tra từng item; retry subset, DLQ mapping errors |
| Index version conflict | Stale/duplicate event hoặc race | Phân loại theo revision, không retry cùng event vô hạn |
| Reindex thiếu event/xóa | Drift/migration bug | Reconcile, catch-up stream, rollback alias nếu cần |
| Search hit không parse được | Schema contract | Metrics, repair/reindex; không che thành không tìm thấy |

### 19.1. Retry cần gắn với deadline và idempotency

Một HTTP search READ có thể được retry có giới hạn khi backend transient, nhưng kết quả có thể đổi vì index đang được cập nhật; không hứa snapshot cố định. Một INDEX/DELETE/BULK write sau timeout có thể đã xảy ra; retry phải dựa trên **deterministic ID + revision**, và DLQ/reconciler giải quyết những trường hợp không rõ kết quả.

Nếu nhiều tầng SDK, service, gateway và queue đều retry, số request có thể nhân rất lớn. Thiết kế retry budget end-to-end, backoff/jitter và chính sách reject/recovery để không làm cluster tệ hơn trong outage.

### 19.2. Quan sát độ trễ đồng bộ

Đặt mục tiêu ví dụ:

~~~text
Search lag p95 sau source commit <= 10 giây
Stale public visibility incident = 0
Bulk failures chưa xử lý quá 5 phút = 0
DLQ backlog > 0 -> alert điều tra
~~~

Đây là **SLO minh họa**, phải chọn theo yêu cầu thực tế. Lag nên đo từ **thời điểm source commit/event hợp lệ tới lúc document ở revision đó searchable**, không chỉ đo thời gian HTTP indexing. Nếu chỉ ghi nhận “worker gửi thành công”, bạn có thể bỏ sót queue delay hoặc refresh delay.

Đo cả **oldest unprocessed event age**, revision gap theo mẫu và tác động của refresh/query. Không dùng raw tenantId/courseId/PII làm metric labels high-cardinality; dùng trace IDs, query shape và cơ chế audit quyền hạn phù hợp.

## 20. Kiểm thử: query đúng chưa đủ, phải đo sự nhất quán

Unit test một Java query builder là cần thiết nhưng **không chứng minh analyzer, index, scorer hoặc alias chạy đúng**. Cần test nhiều tầng:

| Tầng test | Ví dụ | Mục tiêu |
| --- | --- | --- |
| **Unit test** | Query factory, ID factory, event mapping | Bảo vệ contract Java và allowlist |
| **Contract test** | Mapping JSON, REST/client version | Phát hiện API/schema không tương thích |
| **Integration test** | Elasticsearch/OpenSearch thật trong test | Tokenization, Query DSL, alias, bulk, refresh |
| **Pipeline test** | Source → outbox/CDC → indexer | Ordering, replay, duplicate, delete, checkpoint |
| **Load/relevance test** | Hàng trăm nghìn docs và tập query thật | p95/p99, shard, scoring, facets, Vietnamese matching |
| **Security test** | Tenant A/B, PRIVATE → PUBLIC → PRIVATE | Chống rò quyền qua hits/facets/suggest |
| **Recovery test** | Index outage, alias swap, reindex, DLQ | Khôi phục không mất event hoặc hồi sinh doc đã xóa |

### 20.1. Unit test query builder không chèn raw DSL

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class CourseSearchQueryFactoryTest {
    private final CourseSearchQueryFactory factory =
        new CourseSearchQueryFactory(new ObjectMapper());

    @Test
    void tenantAndStatusAlwaysInFilters() {
        JsonNode query = factory.build(
            "org-42", "java", "INTERMEDIATE", 20);
        JsonNode filters =
            query.path("query").path("bool").path("filter");

        assertEquals(
            "org-42",
            filters.get(0).path("term").path("tenantId").asText());
        assertEquals(
            "PUBLISHED",
            filters.get(1).path("term").path("status").asText());
        assertEquals(20, query.path("size").asInt());
    }

    @Test
    void apostrophesRemainQueryData() {
        String rawText = "O'Reilly { } [ ]";
        JsonNode query = factory.build(
            "org-42", rawText, null, 10);

        String boundText = query.path("query")
            .path("bool").path("must").get(0)
            .path("multi_match").path("query").asText();

        assertEquals(rawText, boundText);
        assertTrue(query.path("query").path("bool")
            .path("filter").isArray());
    }

    @Test
    void rejectsUnboundedPagesAndUnknownLevels() {
        assertThrows(
            IllegalArgumentException.class,
            () -> factory.build("org-42", "java", null, 10000));
        assertThrows(
            IllegalArgumentException.class,
            () -> factory.build("org-42", "java", "INTERNAL", 20));
    }
}
~~~

Test này không gửi request tới search engine. Nó chỉ xác minh **Java không mất tenant/status filters và không chèn text thành cấu trúc JSON**. Phải thêm integration test với server thật để kiểm chứng Query DSL và mapping.

### 20.2. Integration test mapping/analyzer

Một test tốt:

1. Khởi tạo Elasticsearch/OpenSearch test instance có **phiên bản/plugin phù hợp** môi trường triển khai.
2. Tạo index vật lý với mapping ở mục 4, tạo alias courses_read/courses_write.
3. Index một khóa học PUBLISHED tên **“Lập trình Java”** của org-A và một khóa học PRIVATE của org-A; thêm khóa học tương tự của org-B.
4. Chờ refresh có kiểm soát cho test; không dùng sleep cố định dài.
5. Query **“lap trinh java”**, kiểm tra kết quả tiếng Việt theo analyzer đã cấu hình và relevance mong muốn.
6. Query tenant org-A, khẳng định không có hit org-B, PRIVATE không hiện kể cả ở facets.
7. Dùng term trên status/tenant và match trên title, kiểm tra đúng tính chất exact/text.
8. Chạy _analyze để kiểm tra tokens có dấu/không dấu.
9. Tạo hai hits có cùng publishedAt, kiểm tra sort tie-breaker và continuation.
10. Thử field unknown với dynamic=strict; ghi nhận lỗi mapping đúng contract.

### 20.3. Test out-of-order, duplicate và delete

Tình huống bắt buộc:

~~~text
Source revision 18 = PUBLISHED.
Source revision 19 = PRIVATE.

Indexer nhận v19, xóa document.
Indexer nhận v18 muộn.

Kỳ vọng cuối:
  course không xuất hiện trong public index;
  v18 không được hồi sinh dữ liệu;
  revision/tombstone source vẫn đủ để replay an toàn.
~~~

Ngoài ra:

- **Duplicate v18:** không tạo hai search documents.
- **Timeout sau index v18:** retry có cùng ID/revision không làm sai dữ liệu.
- **Mapping error:** event vào DLQ/repair, không bị ack như thành công.
- **Bulk 200/errors=true:** chỉ các item thành công được xác nhận.
- **Backfill v15 sau update v18:** v15 không ghi đè snapshot mới.
- **Reindex trong lúc delete:** doc PRIVATE không xuất hiện ở v2 sau alias swap.
- **Indexer dừng và chạy lại:** tiếp tục từ checkpoint đúng, không bỏ event.

**Không thể tuyên bố exactly-once delivery chỉ vì mỗi document có cùng _id.** Bảo đảm có ý nghĩa là **kết quả cuối đúng** nhờ idempotent/version-aware processing, checkpoint/replay và reconcile.

### 20.4. Test tài nguyên và relevance

Tạo dữ liệu test có:

- Nhiều tenant, phân phối kích thước không đều.
- Tiêu đề/mô tả dài, tag nhiều giá trị, một số document thiếu field optional.
- Từ khóa tiếng Việt có dấu, không dấu, từ ghép, tên riêng, lỗi gõ và synonym.
- Nhiều document trùng sort key, update liên tục trong lúc pagination.
- Facets trên fields có cardinality thấp/cao, nested arrays khi cần.

Đo p50/p95/p99, heap, shards, bulk/indexing latency, QPS và relevance metrics. Một index có 20 documents trong local test không chứng minh cluster đáp ứng SLO khi có hàng triệu documents và nhiều query đồng thời.

## 21. Elasticsearch/OpenSearch so với index của những NoSQL khác

| Cần làm | Search index Elasticsearch/OpenSearch | Các nguồn chính trong module |
| --- | --- | --- |
| Tìm ID chính xác | Có thể qua _id/term, nhưng có thể cần tra nguồn | MongoDB _id, Redis key, Cassandra PK, Neo4j business key |
| Full-text relevancy | Chuyên biệt, có analyzer/scoring | Tùy tính năng/index của từng engine |
| Faceting/aggregation | Mạnh cho search catalog khi mapping tốt | Tùy engine và kiểu truy vấn |
| Truy vấn quan hệ nhiều bước | Không phải graph traversal tổng quát | Neo4j thường phù hợp hơn |
| Đọc/ghi theo partition dưới tải lớn | Không thay Cassandra/DynamoDB khi access pattern chính theo key | Cassandra/DynamoDB được thiết kế riêng cho đường key |
| Cache object/session TTL | Không phải vai trò chính | Redis thường phù hợp |
| Transaction nghiệp vụ | Không tự thay transaction/invariant ở nguồn | Chọn engine có bảo đảm và workflow cần thiết |
| Read-after-write search | Near-real-time + refresh/indexing lag | Đọc theo key nguồn chính có thể có semantics khác |
| Đổi analyzer/schema | Thường tạo index mới và reindex | Migration theo semantics của nguồn tương ứng |
| Quyền hiện hành | Phải áp authorization, có thể kiểm tra nguồn | Nguồn quyền/business policy thường là authority |

**Không phải “NoSQL nào tốt nhất?” mà là “đường truy cập nào cần được tối ưu và engine nào giữ tính đúng?”** Một hệ thống có thể kết hợp Cassandra để lưu events theo khóa, Neo4j cho quan hệ, Redis cho cache, MongoDB cho aggregate và Elasticsearch/OpenSearch cho tìm kiếm; nhưng mỗi bản sao thêm một bài toán đồng bộ, quyền và vận hành.

## 22. Checklist trước khi sử dụng search store

- Có bảng **access patterns** cụ thể: query text, filter, sort, facets, page size, freshness?
- Có xác định **source of truth** và ai có quyền ghi search projection?
- Search document chỉ chứa **field được phép** và có schema version/revision?
- **_id** ổn định theo tenantId + business ID, không va chạm và không chứa PII nhạy cảm?
- Mapping **text/keyword/date/number/nested** phù hợp với query thực?
- Analyzer tiếng Việt đã được kiểm tra bằng _analyze và tập truy vấn gán nhãn?
- Query builder có tự thêm tenant/status/visibility filters, không nhận raw DSL?
- Query có size/depth/regex/fuzzy/aggregation budget phù hợp?
- Có constraint/ownership ở nguồn để tạo revision tăng đơn điệu?
- Có outbox/CDC/replay bảo đảm event không mất giữa source commit và indexing?
- Event duplicate hoặc tới sai thứ tự có được xử lý theo revision?
- Delete/PRIVATE có chống stale event hồi sinh document sau thời gian dài?
- Bulk worker có kiểm tra **errors và từng item status** trước checkpoint?
- Có DLQ, retries có giới hạn, metrics indexing lag và reconciler?
- Có alias đọc/ghi, reindex plan, catch-up events và rollback?
- Có test permission cho hits, facets, suggest, download và pagination token?
- Có giám sát shard/replica/refresh/heap/queue/throttling?
- Có phân biệt search outage với danh sách kết quả rỗng?
- Có kiểm tra compatibility client/server và features Elasticsearch/OpenSearch phiên bản triển khai?
- Có integration/load/relevance/security tests thay vì chỉ mock Java?

## 23. Những hiểu lầm thường gặp

**“Đã index thành công thì tìm kiếm sẽ thấy ngay.”** Không chắc. NRT refresh và pipeline lag ảnh hưởng search visibility.

**“Search index là bản sao luôn đúng của source.”** Không. Có thể trễ, thiếu event, sai revision hoặc mapping; cần đối soát.

**“Đã có _id ổn định nên xử lý event sai thứ tự không thể gây lỗi.”** Sai. Writer cũ có thể ghi đè mới nếu thiếu versioning.

**“Xóa khỏi search một lần là event cũ không thể hồi sinh document.”** Sai nếu tombstone/version chỉ được giữ có thời hạn hoặc reindex/replication có bug.

**“Text và keyword là cùng một kiểu lưu chuỗi.”** Sai về semantics analysis/query/sort/aggregation.

**“Đặt analyzer mới là dữ liệu cũ tự được đánh lại index.”** Không. Thường phải reindex.

**“Filter tenant ở Java sau khi search trả kết quả là đủ.”** Không. Có thể lộ dữ liệu, sai facets/total, tốn tài nguyên; filter phải nằm trong query, kèm authorization.

**“Query DSL là JSON nên nhận nguyên từ client luôn an toàn.”** Sai. Có thể chứa query tốn kém, field không được phép hoặc script.

**“Một HTTP 200 từ _bulk nghĩa là toàn bộ documents đã index.”** Sai. Phải kiểm tra errors và từng item.

**“Alias swap sửa luôn thiếu dữ liệu trong index mới.”** Không. Alias chỉ định tuyến; cần backfill, catch-up và verify.

**“LIMIT size=20 có nghĩa truy vấn chỉ xử lý 20 documents.”** Không. Search engine có thể xét rất nhiều dữ liệu nội bộ.

**“Có 2 replicas thì mỗi document có 2 bản sao lưu vĩnh viễn.”** Replica không phải snapshot/backup và cần hiểu cấu hình replica count, trạng thái node.

**“Mọi Elasticsearch Java Client sẽ hoạt động với mọi OpenSearch version.”** Không. Phải kiểm tra compatibility và tính năng thực tế.

**“Một hit PUBLISHED đủ quyền cho download.”** Sai. Quyền và trạng thái có thể đã đổi ở nguồn chính.

**“Tất cả lỗi search đều trả danh sách rỗng để UI không bị hỏng.”** Sai. Cần phân biệt 0 hits với dependency outage hoặc mapping error.

## 24. Bài tập tình huống

**Câu 1 — Chọn vai trò.** Hệ thống dùng Cassandra lưu khóa học theo tenant+courseId, nhưng UI cần tìm “java bảo mật” trên tiêu đề và mô tả. Search store nên giữ vai trò gì?

**Câu 2 — Text hay keyword.** Team map title và status đều thành text, sau đó dùng term query với status=PUBLISHED và sort theo title. Những vấn đề gì có thể xảy ra?

**Câu 3 — Tiếng Việt.** Title là “Lập trình Java”, user gõ “lap trinh java” nhưng không thấy kết quả. Phải kiểm tra gì trước khi thay đổi query?

**Câu 4 — Tenant.** Search request nhận tenantId từ URL mà không kiểm tra quyền. Query có term filter tenantId đúng giá trị người dùng gửi. Có an toàn không?

**Câu 5 — Near-real-time.** Một course vừa publish vào primary DB, index operation đã thành công nhưng search không thấy ngay. Vì sao và nên xử lý UI ra sao?

**Câu 6 — Facet leak.** API search trả đúng khóa học của tenant A, nhưng facets tính trên toàn index. Vì sao đây là lỗi quyền?

**Câu 7 — Object vs nested.** Document instructors có cặp (I1,PRIMARY) và (I2,ASSISTANT), query cần cặp (I1,ASSISTANT). Vì sao object array có thể gây false positive?

**Câu 8 — Bulk.** HTTP _bulk trả 200, response.errors=true và một item status 429. Worker có được ack cả batch không?

**Câu 9 — Revision.** Event v19 được index trước v18, nhưng worker v18 chạy sau. Cách bảo vệ cuối cùng phải dựa trên điều gì?

**Câu 10 — Delete.** Course chuyển PRIVATE ở revision 20, nhưng sau đó reindex từ snapshot v18 làm course xuất hiện lại. Làm sao chặn?

**Câu 11 — Alias.** Team thêm field title.folded cho dữ liệu cũ và sửa mapping trong index đang hoạt động. Vì sao tìm kiếm không dấu vẫn có thể sai?

**Câu 12 — Pagination.** UI muốn truy cập từ trang 1 tới trang 3000 bằng from+size. Rủi ro và phương án thay thế?

**Câu 13 — Snapshot.** Team dùng search_after không có PIT trong khi dữ liệu liên tục được sửa. Có thể tuyên bố mọi hit được trả đúng một lần không?

**Câu 14 — Search DSL injection.** Client được quyền gửi raw query DSL và chọn wildcard/regex/script trên mọi field. Parameterization JSON có bảo vệ đủ chưa?

**Câu 15 — Indexer outage.** Primary DB ghi thành công nhưng search cluster down trong một giờ. Điều gì phải tồn tại để dữ liệu được tìm lại khi cluster lên?

**Câu 16 — Search availability.** Search cluster lỗi và adapter trả [] thay vì dependency error. Hậu quả vận hành/UX?

**Câu 17 — Client compatibility.** Nhóm đổi Elasticsearch server thành OpenSearch nhưng giữ nguyên Java client/version cũ. Cần kiểm tra gì?

**Câu 18 — Scoring.** Team muốn tăng trọng số title và cho điểm tìm không dấu. Nên thiết kế mapping/query/analyzer và test thế nào?

**Câu 19 — Shards.** Một index nhỏ được chia thành rất nhiều shards, làm heap/metadata overhead cao. Cần làm gì?

**Câu 20 — Security.** Một hit còn status=PUBLISHED trong search nhưng nguồn đã chuyển PRIVATE. Người dùng muốn tải video trả phí. Nguồn nào quyết định quyền cuối cùng?

### Gợi ý trả lời

1. Elasticsearch/OpenSearch là **search read model/projection** từ Cassandra; Cassandra tiếp tục giữ dữ liệu và invariant nghiệp vụ.
2. Status nên là **keyword** để exact filter; title nên là **text** cho full-text, thêm subfield keyword khi cần sort/aggregation exact.
3. Kiểm tra mapping, index analyzer, search analyzer, tokens qua _analyze, Unicode/dấu, data version và nhu cầu folding/word segmentation.
4. Chưa. Authorization phải xác nhận caller thuộc tenant; query filter chỉ giới hạn theo giá trị đã được cấp quyền.
5. Event pipeline có lag và index cần refresh để searchable. UI có thể hiển thị trạng thái đang đồng bộ hoặc đọc course chi tiết từ nguồn.
6. Facets/counts có thể tiết lộ sự tồn tại hoặc phân bố dữ liệu tenant khác. Phải áp cùng tenant/visibility filters cho aggregation.
7. Object array có thể flatten field values, ghép điều kiện từ hai object khác nhau. Dùng nested mapping/query khi yêu cầu điều kiện cùng phần tử.
8. Không. Phải kiểm tra item-level status, retry subset lỗi tạm thời và ack các operation theo contract.
9. Revision tăng đơn điệu tại source, external version/CAS phù hợp, deterministic ID và xử lý event duplicate/stale.
10. Dùng current source state và revision/tombstone watermark, replay deletes sau backfill, kiểm tra alias cutover không cho stale snapshot thắng.
11. Index-time analyzer không tự được áp lại cho những document cũ. Tạo index v2, reindex và alias swap khi đã bắt kịp event.
12. Deep pagination tốn chi phí và có giới hạn kết quả; dùng search_after với sort ổn định, PIT khi cần/được hỗ trợ, token có giới hạn.
13. Không. Dữ liệu có thể thêm/sửa/xóa giữa trang, tạo trùng/thiếu. PIT hoặc một snapshot/checkpoint workflow có ranh giới rõ là cần thiết.
14. Chưa. Dù JSON được parse hợp lệ, query có thể rất đắt hoặc vượt quyền. Dùng DTO/allowlist/query templates, giới hạn field/operator/size/deadline.
15. Outbox/CDC/broker event có retention, checkpoint, retry/backoff và worker có thể replay; reconciler để sửa thiếu/sai dữ liệu.
16. Mất khả năng phân biệt “không có kết quả” với outage, che alert và khiến user nghĩ không có khóa học. Trả lỗi phụ thuộc hoặc degraded mode được công bố.
17. Kiểm tra phiên bản Java client/server, REST mappings, analyzers/plugins, security, aliases, vector/PIT/features và integration tests.
18. Mapping text + title.folded có analyzer phù hợp, multi_match boost các field, test dấu/không dấu và đo precision/nDCG trên tập query đại diện.
19. Đánh giá shard sizing theo workload, cân nhắc reindex/split/shrink theo khả năng server; đo heap, segment, latency và recovery trước thay đổi.
20. **Source of truth và hệ thống authorization** quyết định. Search hit chỉ là gợi ý/candidate, không phải token cấp quyền.

## Ghi nhớ

**Elasticsearch hoặc OpenSearch nên được xem là chỉ mục tìm kiếm được xây dựng từ một nguồn dữ liệu có thẩm quyền**, không phải phép thay thế tự động giao dịch nghiệp vụ. Cách thiết kế đúng bắt đầu từ access patterns: chọn fields/mapping **text, keyword, date, number**, kiểm tra analyzer tiếng Việt, xây Query DSL có tenant/visibility filters, relevance và giới hạn tài nguyên. Ở đường ghi, dùng **outbox/CDC, deterministic document ID, revision, bulk item-level checks, replay và reconcile** để tránh index stale hoặc xóa rồi bị hồi sinh. Với thay đổi mapping/analyzer, dùng **index version mới, backfill, catch-up và alias cutover**. Cuối cùng, luôn phân biệt NRT search với quyền/trạng thái hiện hành, giám sát indexing lag/shards/latency và kiểm thử trên cả Java adapter lẫn Elasticsearch/OpenSearch thực tế.
