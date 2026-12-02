# So sánh Elasticsearch với cơ sở dữ liệu quan hệ và công cụ tìm kiếm khác

## Mục tiêu bài học

Trong module `DATABASE_ENGINE_SEARCH_ELASTICSEARCH`, Elasticsearch được nghiên cứu như một hệ thống **lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document**. Để lựa chọn kiến trúc đúng, trước tiên cần phân biệt vai trò của Elasticsearch với cơ sở dữ liệu quan hệ (RDBMS) và những hệ thống tìm kiếm khác.

Sau bài học, người học có thể:

- Giải thích sự khác nhau giữa **lưu trữ giao dịch** và **lập chỉ mục phục vụ tìm kiếm**.
- So sánh cấu trúc dữ liệu, truy vấn, độ nhất quán, khả năng mở rộng và vận hành của Elasticsearch với PostgreSQL/MySQL.
- Phân biệt Elasticsearch với OpenSearch, Apache Solr, PostgreSQL Full Text Search, Meilisearch, Typesense, Algolia và các hệ thống tìm kiếm vector.
- Chọn giải pháp theo yêu cầu thực tế và thiết kế luồng đồng bộ dữ liệu từ ứng dụng Java/Spring Boot đến Elasticsearch.

> **Nguyên tắc chọn công cụ:** Hãy bắt đầu từ loại truy vấn, ràng buộc nhất quán, quy mô, độ phức tạp vận hành và năng lực đội ngũ. Không có hệ thống nào mặc nhiên nhanh hơn hoặc tốt hơn trong mọi tình huống.

## 1. Vì sao Elasticsearch và RDBMS thường cùng xuất hiện?

Xét một ứng dụng thương mại điện tử có bảng sản phẩm, thương hiệu, danh mục, kho hàng và đơn hàng. Người dùng thực hiện hai loại thao tác rất khác nhau:

1. **Giao dịch:** Đặt mua hai sản phẩm, trừ tồn kho, ghi thanh toán và tạo đơn hàng. Các thay đổi liên quan cần thỏa mãn ràng buộc dữ liệu và có thể rollback khi thất bại.
2. **Khám phá:** Tìm “tai nghe bluetooth chống ồn”, chấp nhận biến thể cách viết, ưu tiên kết quả phù hợp, lọc mức giá, lọc thương hiệu, hiển thị số lượng sản phẩm theo từng nhóm.

PostgreSQL hoặc MySQL (với bộ máy lưu trữ giao dịch như InnoDB) phù hợp để quản lý đơn hàng, tồn kho và các ràng buộc ACID. Elasticsearch đặc biệt hữu ích khi ứng dụng cần kết hợp **full-text search + relevance ranking + bộ lọc + aggregation** trên lượng document lớn.

Điều này không có nghĩa cơ sở dữ liệu quan hệ không thể tìm kiếm văn bản: PostgreSQL có `tsvector`, `tsquery`, chỉ mục GIN, `pg_trgm` và cả phần mở rộng vector. Quyết định đưa thêm Elasticsearch cần dựa trên nhu cầu đo được, thay vì chỉ vì có ô tìm kiếm trong giao diện.

### Dữ liệu quan hệ và document phục vụ tìm kiếm

Trong RDBMS, một sản phẩm có thể liên kết đến `products`, `brands`, `categories` và `inventories`. Khi tìm kiếm, hệ thống cần nối hoặc tra cứu các bảng đó.

Trong Elasticsearch, một document có thể chứa các trường đã được gom sẵn để phục vụ màn hình tìm kiếm:

```json
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây phù hợp khi di chuyển",
  "brand_id": "brand-a",
  "category_id": "audio",
  "price": 1590000,
  "in_stock": true,
  "tags": ["bluetooth", "chong-on"],
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Document này là một **hình chiếu dữ liệu (read model)** được tối ưu cho tìm kiếm. Dữ liệu gốc vẫn có thể nằm trong RDBMS. Khi tên thương hiệu, giá hoặc tồn kho thay đổi, hệ thống phải cập nhật document tương ứng; đây là chi phí của việc phi chuẩn hóa.

## 2. Khác biệt cốt lõi trong cách lưu và truy vấn

### 2.1. Chỉ mục đảo và tìm kiếm theo độ liên quan

B-tree index trong RDBMS thường rất phù hợp với phép so sánh chính xác, khoảng giá trị và sắp xếp theo khóa. Elasticsearch xây dựng trên **Apache Lucene**, trong đó *inverted index* ánh xạ các term đã phân tích đến những document chứa term đó.

Ví dụ giản lược:

| Term sau phân tích | Document phù hợp |
|---|---|
| `tai` | P001, P003 |
| `nghe` | P001, P003 |
| `bluetooth` | P001, P002 |
| `chong`, `on` | P001 |

Khi người dùng tìm “tai nghe bluetooth”, Elasticsearch có thể tìm các document liên quan rồi xếp hạng kết quả bằng **BM25** (mặc định trong nhiều trường hợp tìm kiếm văn bản), dựa trên các tín hiệu như tần suất term, độ dài field và mức độ phổ biến của term trong tập document. Điểm `_score` dùng để **xếp hạng cho một truy vấn**, không phải xác suất sản phẩm đúng hay thước đo tuyệt đối để so sánh giữa các truy vấn khác nhau.

Một truy vấn Elasticsearch thường có hai phần:

- **Query theo độ liên quan** như `match` hoặc `multi_match`: phân tích văn bản và tính điểm phù hợp.
- **Filter chính xác** như `term` và `range`: giới hạn danh sách document mà thông thường không tính thêm điểm liên quan.

### 2.2. Mapping, analyzer và kiểu dữ liệu

Elasticsearch lưu document dưới dạng JSON, nhưng vẫn cần **mapping** để chỉ rõ cách mỗi field được lập chỉ mục:

| Kiểu field | Công dụng điển hình | Lưu ý |
|---|---|---|
| `text` | Tên, mô tả, nội dung tài liệu | Được analyzer tách thành term; phù hợp `match`, `multi_match` |
| `keyword` | Mã định danh, trạng thái, thương hiệu | Giữ giá trị để lọc chính xác, nhóm và sắp xếp |
| `long`, `double`, `scaled_float` | Số lượng, giá, điểm đo | Chọn kiểu phù hợp độ chính xác; giá nguyên đồng có thể lưu `long` |
| `date` | Thời điểm cập nhật, xuất bản | Hỗ trợ lọc theo khoảng thời gian |
| `nested` | Mảng object cần giữ quan hệ giữa các field trong từng phần tử | Đúng ngữ nghĩa nhưng tốn tài nguyên hơn mảng object thường |
| `dense_vector` | Embedding cho tìm kiếm ngữ nghĩa | Cần đánh giá chiều vector, mô hình embedding, bộ nhớ và chất lượng truy hồi |

Ví dụ: `name` là `text` để tìm kiếm nội dung nhưng `name.raw` có thể là `keyword` để sắp xếp chính xác. Phân tích văn bản ở **thời điểm lập chỉ mục** và **thời điểm truy vấn** phải tương thích; thay analyzer trên dữ liệu đã lập chỉ mục thường đòi hỏi tạo index mới và reindex.

Với tiếng Việt, `lowercase` và `asciifolding` giúp chuẩn hóa chữ hoa và dấu trong các trường hợp đơn giản, nhưng **không tự giải quyết đầy đủ bài toán tách từ tiếng Việt**, từ đồng nghĩa, lỗi gõ và ngữ cảnh ngữ nghĩa. Cần kiểm thử bằng tập truy vấn tiếng Việt thực tế và cân nhắc analyzer/tokenizer chuyên dụng khi cần.

### 2.3. Tính nhất quán và giao dịch

RDBMS giao dịch hỗ trợ các yêu cầu như:

- Trừ tồn kho và tạo đơn hàng trong một transaction.
- Khóa, ràng buộc khóa ngoại, tính duy nhất và rollback.
- Truy vấn dữ liệu cần phản ánh đúng trạng thái giao dịch đã cam kết, tùy mức isolation.

Elasticsearch hỗ trợ cập nhật document, điều khiển phiên bản và xử lý cạnh tranh, nhưng **không cung cấp transaction ACID đa document và khóa ngoại như RDBMS**. Một document có thể được thay thế/cập nhật nguyên tử, còn nhiều document liên quan không tạo thành một transaction quan hệ chung.

Elasticsearch cũng có tính chất **near real-time** cho tìm kiếm: thao tác ghi có thể đã thành công nhưng document mới chỉ xuất hiện trong kết quả `_search` sau một lần `refresh`. API `GET` theo ID và hành vi `_search` có ngữ nghĩa hiển thị khác nhau. Tùy nhu cầu, có thể dùng cơ chế `refresh=wait_for`, nhưng không nên ép refresh liên tục trên từng lần ghi vì chi phí hiệu năng.

**Hệ quả thực tế:** Kiểm tra tồn kho tại thời điểm chốt đơn hoặc thực hiện chuyển tiền phải dựa vào nguồn dữ liệu giao dịch có cơ chế bảo vệ tính đúng đắn, không chỉ dựa vào một kết quả tìm kiếm Elasticsearch có thể trễ.

## 3. Bảng so sánh Elasticsearch với RDBMS

| Tiêu chí | PostgreSQL / MySQL | Elasticsearch |
|---|---|---|
| Vai trò thường gặp | Lưu trữ giao dịch, dữ liệu nghiệp vụ có ràng buộc | Lập chỉ mục và truy hồi document, tìm kiếm và phân tích |
| Mô hình dữ liệu | Bảng, hàng, quan hệ; chuẩn hóa | JSON document; thường phi chuẩn hóa theo nhu cầu đọc |
| Truy vấn chủ đạo | SQL: `SELECT`, `JOIN`, `GROUP BY`, transaction | Query DSL, full-text queries, filter, sorting, aggregation |
| Khóa ngoại và quan hệ | Hỗ trợ rõ ràng trong hệ quản trị phù hợp | Có `nested`, `join`/parent-child trong phạm vi đặc thù; không thay cho JOIN tổng quát |
| Giao dịch nhiều bản ghi | Mạnh với RDBMS giao dịch | Không có transaction ACID đa document tương đương |
| Toàn văn và xếp hạng | Có thể làm tốt với Full Text Search và extension phù hợp | Là năng lực trung tâm; analyzer, BM25, highlighting, synonyms, rescoring |
| Phân tích/aggregation | SQL aggregation linh hoạt, đặc biệt khi có JOIN | Aggregation trực tiếp trên tập document tìm kiếm, phù hợp facet và analytics truy vấn |
| Độ tươi dữ liệu tìm kiếm | Theo transaction/isolation của hệ DB | Near real-time, phụ thuộc refresh và luồng đồng bộ |
| Mở rộng | Có replication, partitioning, sharding tùy sản phẩm và kiến trúc | Shard và replica là cơ chế nền tảng của cụm phân tán |
| Vector search | Có extension/sản phẩm hỗ trợ, chẳng hạn `pgvector` | Hỗ trợ vector indexing, kNN và kết hợp tìm kiếm văn bản |
| Độ phức tạp vận hành | Tối ưu transaction, index, vacuum/backup, HA | Quản lý shard, replica, heap, disk, mapping, reindex, snapshot và độ trễ indexing |

Các giá trị trong bảng là **định hướng kiến trúc**, không phải phép so sánh tốc độ tuyệt đối. Một truy vấn `SELECT ... WHERE id = ?` có thể phù hợp và nhanh hơn nhiều nếu chạy ngay trên RDBMS. Ngược lại, tìm hàng triệu document theo nhiều từ khóa, chấm điểm liên quan và tính các facet động có thể phù hợp hơn với Elasticsearch. Mọi quyết định hiệu năng cần dựa vào benchmark cùng dữ liệu, phần cứng và truy vấn thực tế.

## 4. Thực hành: cùng một yêu cầu trên SQL và Elasticsearch

**Yêu cầu:** Tìm sản phẩm thuộc danh mục `audio`, còn hàng, giá không quá 2 triệu đồng, có nội dung liên quan đến “tai nghe không dây”; ưu tiên sản phẩm khớp từ khóa và trả về thống kê số lượng theo thương hiệu.

### 4.1. Cách tiếp cận SQL ban đầu

Ví dụ với PostgreSQL:

```sql
SELECT p.id, p.name, p.price, p.brand_id
FROM products AS p
WHERE p.category_id = 'audio'
  AND p.in_stock = TRUE
  AND p.price <= 2000000
  AND (
    p.name ILIKE '%tai nghe%'
    OR p.description ILIKE '%tai nghe%'
  )
ORDER BY p.price ASC
LIMIT 20;
```

Đây là lọc chuỗi tương đối đơn giản; `ILIKE` không mặc nhiên đem lại xếp hạng theo độ liên quan, hiểu từ đồng nghĩa hay chịu lỗi gõ. PostgreSQL có thể nâng cấp bằng `tsvector`/`tsquery`, `ts_rank`, chỉ mục GIN, `pg_trgm` và `unaccent` (khi có cấu hình thích hợp). Với sản phẩm nhỏ hoặc yêu cầu đơn giản, những tính năng này có thể đáp ứng tốt mà không phải vận hành thêm search cluster.

### 4.2. Tạo index Elasticsearch có mapping chủ động

Ví dụ sau dùng HTTP API của Elasticsearch; những lệnh bắt đầu bằng `PUT` hoặc `GET` có thể chạy trong Kibana Dev Tools hay công cụ HTTP tương thích.

```http
PUT /products_search_v1
{
  "settings": {
    "analysis": {
      "analyzer": {
        "vi_basic": {
          "type": "custom",
          "tokenizer": "standard",
          "filter": ["lowercase", "asciifolding"]
        }
      }
    }
  },
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "name": {
        "type": "text",
        "analyzer": "vi_basic",
        "fields": { "raw": { "type": "keyword" } }
      },
      "description": { "type": "text", "analyzer": "vi_basic" },
      "brand_id": { "type": "keyword" },
      "category_id": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Vì ví dụ tính giá theo đơn vị **đồng**, dùng `long` để tránh sai số của số thực trong thao tác giá cơ bản. Với hệ thống có tiền tệ và đơn vị nhỏ nhất khác, cần thiết kế lại mô hình tiền tệ phù hợp.

Thêm một document mẫu:

```http
PUT /products_search_v1/_doc/P001
{
  "product_id": "P001",
  "name": "Tai nghe Bluetooth chống ồn",
  "description": "Tai nghe không dây phù hợp khi di chuyển",
  "brand_id": "brand-a",
  "category_id": "audio",
  "price": 1590000,
  "in_stock": true,
  "updated_at": "2026-11-29T09:00:00Z"
}
```

Thực hiện tìm kiếm kết hợp full-text, filter và aggregation:

```http
GET /products_search_v1/_search
{
  "size": 20,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe khong day",
            "fields": ["name^3", "description"]
          }
        }
      ],
      "filter": [
        { "term": { "category_id": "audio" } },
        { "term": { "in_stock": true } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "price": "asc" }
  ],
  "aggs": {
    "brands": {
      "terms": { "field": "brand_id", "size": 10 }
    }
  }
}
```

Giải thích các thành phần:

- `multi_match` dùng analyzer trên `name` và `description` để tìm văn bản. `name^3` tăng trọng số khớp trong tên sản phẩm so với mô tả.
- Các điều kiện `term`/`range` đặt trong `filter` chỉ giới hạn tập kết quả. `term` phù hợp với `keyword`, không dùng như phép tìm từ khóa tự nhiên trên `text`.
- `_score` xếp hạng độ liên quan; `price` dùng để sắp xếp phụ khi cần.
- `aggs.brands` tính số document khớp truy vấn theo `brand_id`; không chỉ tính trên 20 hit được trả về. Số bucket hiển thị bị giới hạn bởi `size: 10`.
- Chỉ có một document mẫu nên kết quả chỉ có ý nghĩa minh họa. Muốn đánh giá chất lượng tìm kiếm phải nạp bộ dữ liệu đủ đa dạng và kiểm tra nhiều câu truy vấn.

**Chú ý:** Trong ví dụ, `vi_basic` có thể giúp truy vấn không dấu khớp nội dung có dấu nhờ `asciifolding`, nhưng đây chưa phải bộ phân tích tiếng Việt đầy đủ. Nếu bài toán yêu cầu tách từ, phát hiện sai chính tả, synonym và autocomplete, phải bổ sung thiết kế analyzer, cấu trúc field và kiểm thử chuyên biệt.

## 5. Elasticsearch so với các công cụ tìm kiếm khác

Elasticsearch là một trong nhiều lựa chọn. Sự khác biệt chính thường nằm ở trọng tâm sản phẩm, độ phức tạp triển khai, bộ tính năng và khả năng vận hành.

| Công cụ | Điểm mạnh / hướng sử dụng điển hình | Điều cần cân nhắc |
|---|---|---|
| **Elasticsearch** | Full-text nâng cao, Query DSL, relevance, aggregation, vector/hybrid search, quản lý cụm phân tán | Cần hiểu shard, mapping, refresh, tài nguyên, bảo mật và vận hành; điều kiện giấy phép/sản phẩm phụ thuộc phiên bản, cách triển khai |
| **OpenSearch** | Hệ thống tìm kiếm và phân tích phân tán dựa trên Lucene, có gốc tách từ Elasticsearch | Là sản phẩm phát triển độc lập; API, plugin và tính năng không luôn tương thích giữa mọi phiên bản |
| **Apache Solr / SolrCloud** | Nền tảng tìm kiếm trưởng thành dựa trên Lucene, nhiều cơ chế facet, phân tích và điều chỉnh truy vấn | Cần học cách cấu hình, triển khai và quản trị SolrCloud; so sánh dựa vào workload cụ thể |
| **PostgreSQL Full Text Search + `pg_trgm`** | Tận dụng dữ liệu và transaction sẵn có; lập chỉ mục tìm kiếm ngay trong một hệ DB | Độ linh hoạt truy vấn, relevance và mở rộng có thể đòi hỏi thiết kế/tuning thêm khi bài toán tìm kiếm phức tạp |
| **Meilisearch** | Tập trung trải nghiệm tìm kiếm ứng dụng, triển khai đơn giản, typo tolerance và tìm kiếm tức thời | Cần đối chiếu khả năng truy vấn/aggregation, mở rộng, backup, tính năng và phiên bản với yêu cầu thực tế |
| **Typesense** | Tìm kiếm sản phẩm/ứng dụng có độ trễ thấp, hỗ trợ typo tolerance, facet và autocomplete | Đánh giá mức linh hoạt của truy vấn, ranking và vận hành khi workload phức tạp |
| **Algolia** | Dịch vụ search được quản lý, tích hợp và tinh chỉnh trải nghiệm tìm kiếm nhanh | Chi phí theo sử dụng, quyền kiểm soát hệ thống, di chuyển nhà cung cấp và yêu cầu về dữ liệu |
| **Vespa** | Phục vụ truy vấn và ranking phức tạp, có thể kết hợp lexical, vector và học máy | Đường cong học tập và thiết kế/vận hành có thể cao hơn cho bài toán nhỏ |
| **Vector database** (ví dụ Qdrant, Milvus, Weaviate) | Tập trung truy hồi embedding/k-nearest neighbors, filtering và các khả năng vector khác tùy sản phẩm | Không nên suy ra mọi sản phẩm đều có full-text, transaction hay aggregation tương đương Elasticsearch; cần benchmark chức năng và chất lượng |

**Lucene khác Elasticsearch:** Apache Lucene là **thư viện lập chỉ mục và tìm kiếm**, còn Elasticsearch, Solr và OpenSearch cung cấp thêm lớp máy chủ, API, phân phối dữ liệu và vận hành. Nếu ứng dụng tự nhúng Lucene, đội phát triển phải tự giải quyết nhiều phần việc mà search server đã đóng gói.

### 5.1. Elasticsearch và OpenSearch

Cả hai đều thuộc nhóm công cụ tìm kiếm/phân tích phân tán trên Lucene và có nhiều khái niệm tương đồng: index, mapping, shard, replica, Query DSL và aggregation. Tuy nhiên, hai dự án đã phát triển riêng; cú pháp, tính năng, client và cách quản lý cụm có thể khác nhau.

Khi so sánh hoặc di chuyển, cần **khóa phiên bản cụ thể** rồi kiểm tra sự tương thích của API, mapping, vector, bảo mật, snapshot, client Java, plugin và điều khoản sử dụng. Không nên giả định có thể thay endpoint là mọi mã nguồn sẽ hoạt động tương đương.

### 5.2. Elasticsearch và PostgreSQL Full Text Search

PostgreSQL là lựa chọn khởi đầu có giá trị khi dữ liệu đã nằm trong PostgreSQL, đội ngũ quen SQL và nhu cầu tìm kiếm nằm trong phạm vi có thể kiểm soát bằng index. Một hệ thống nhỏ cần tìm bài viết theo tiêu đề, nhãn và ngày tạo chưa chắc cần Elasticsearch.

Elasticsearch đáng cân nhắc hơn khi có yêu cầu phối hợp analyzer tùy biến, xếp hạng phức tạp, tìm kiếm trên nhiều loại tài liệu, facet/aggregation động hoặc mở rộng độc lập cho luồng truy vấn tìm kiếm. Đổi lại là độ trễ đồng bộ và một hệ thống riêng phải vận hành.

### 5.3. Elasticsearch và công cụ tìm kiếm tức thời

Meilisearch, Typesense và dịch vụ như Algolia thường hấp dẫn khi mục tiêu là cung cấp trải nghiệm “gõ đến đâu, thấy kết quả đến đó” nhanh cho một ứng dụng. Nếu sản phẩm yêu cầu Query DSL phức tạp, pipeline xử lý dữ liệu linh hoạt, custom scoring hay phân tích dữ liệu kết hợp, cần so sánh trực tiếp với Elasticsearch.

Không lựa chọn theo tên gọi “nhanh” hoặc “nhẹ”: phải kiểm thử độ trễ P95/P99, tỷ lệ tìm đúng, tải ghi, cập nhật chỉ mục, dữ liệu tiếng Việt và khả năng khôi phục.

### 5.4. Elasticsearch và vector database

Vector search trả lời câu hỏi “document nào có biểu diễn ngữ nghĩa gần câu hỏi?” dựa trên embedding; full-text truyền thống trả lời theo từ/ngữ và thống kê term. Trong tìm kiếm tài liệu và RAG, hai cách thường được **kết hợp**: lexical retrieval, kNN retrieval rồi hợp nhất hoặc rerank.

Elasticsearch có năng lực vector search và có thể xây dựng tìm kiếm hybrid. Vector database chuyên dụng có thể phù hợp nếu truy hồi vector là workload trung tâm hoặc có yêu cầu rất riêng về embedding, ANN index hay vận hành. Ngược lại, nếu ứng dụng cần đồng thời lọc theo thuộc tính, full-text và aggregation, Elasticsearch hoặc PostgreSQL + `pgvector` cũng là ứng viên đáng thử nghiệm.

## 6. Kiến trúc kết hợp RDBMS và Elasticsearch trong Spring Boot

Một thiết kế thông dụng sử dụng RDBMS làm **nguồn dữ liệu có thẩm quyền** và Elasticsearch làm **chỉ mục đọc để tìm kiếm**:

```mermaid
flowchart LR
    UI[Ứng dụng Web / Mobile] --> API[Spring Boot API]
    API -->|Ghi nghiệp vụ và transaction| DB[(PostgreSQL)]
    DB -->|Outbox / CDC| EVT[Luồng sự kiện]
    EVT --> IDX[Indexer worker]
    IDX -->|Upsert / Delete document| ES[(Elasticsearch)]
    API -->|Tìm kiếm Query DSL| ES
    ES -->|Document ID, score, facet| API
```

Trình tự quan trọng:

1. API kiểm tra và ghi dữ liệu nghiệp vụ trong transaction của PostgreSQL.
2. Một sự kiện thay đổi được lưu bằng **transactional outbox** hoặc phát qua cơ chế CDC thích hợp.
3. Worker lấy sự kiện, biến đổi dữ liệu quan hệ thành document và gửi thao tác lập chỉ mục vào Elasticsearch.
4. API dùng Elasticsearch cho màn hình tìm kiếm; khi cần xác nhận dữ liệu nhạy với thời điểm (giá cuối cùng, tồn kho, quyền thao tác), API đối chiếu nguồn dữ liệu có thẩm quyền.

**Vì sao dùng outbox/CDC?** Nếu ứng dụng ghi PostgreSQL thành công nhưng ghi Elasticsearch thất bại, hai hệ thống tạm thời lệch nhau. Outbox đảm bảo sự kiện được lưu cùng transaction nghiệp vụ; worker có thể thử lại để đưa search index về trạng thái đúng.

Các yêu cầu cần xử lý rõ:

- **Định danh và idempotency:** Dùng mã nghiệp vụ ổn định làm `_id`. Thiết kế thao tác upsert/delete an toàn khi sự kiện được gửi lại; xử lý sự kiện đến sai thứ tự bằng version hoặc quy tắc cập nhật có thứ tự.
- **Độ trễ đồng bộ:** Theo dõi từ lúc commit trong DB đến lúc document có thể tìm được. Nêu rõ cho người dùng nếu hệ thống cho phép dữ liệu tìm kiếm trễ vài giây.
- **Xóa dữ liệu:** Sự kiện xóa cũng phải xóa document tìm kiếm; đừng chỉ xử lý create/update.
- **Sự cố:** Có retry, giới hạn số lần thử, dead-letter queue hoặc cơ chế lưu sự kiện lỗi và công cụ replay.
- **Thay đổi mapping:** Tạo index phiên bản mới (`products_search_v2`), reindex và chuyển alias khi đã kiểm tra, thay vì thay mapping không tương thích trực tiếp trên index đang phục vụ.
- **Java/Spring Data Elasticsearch:** Tách lớp persistence của RDBMS với model tìm kiếm; có thể dùng Elasticsearch Java API Client hoặc Spring Data Elasticsearch tùy yêu cầu. Hai model khác nhau giúp tránh ràng buộc cấu trúc bảng vào search index.

Nếu hệ thống yêu cầu “ghi xong phải tìm thấy ngay”, cần thiết kế rõ chính sách read-after-write; tham số refresh hoặc đọc dữ liệu mới từ DB chỉ xử lý một phần yêu cầu và có chi phí riêng. Không nên hứa độ nhất quán mạnh toàn hệ thống chỉ nhờ `refresh=wait_for`.

## 7. Cách ra quyết định theo tình huống

| Tình huống | Điểm xuất phát hợp lý | Vì sao |
|---|---|---|
| Chuyển tiền, ghi sổ, quản lý tồn kho cần invariant chặt | RDBMS giao dịch | Transaction, ràng buộc và kiểm soát ghi quan trọng nhất |
| Website nhỏ cần tìm bài viết theo tiêu đề/nội dung | PostgreSQL Full Text Search hoặc công cụ tìm kiếm ứng dụng gọn | Tránh thêm cụm tìm kiếm khi nhu cầu có thể giải quyết trong hệ hiện tại |
| Sàn thương mại điện tử nhiều điều kiện lọc, xếp hạng và facet | RDBMS cho giao dịch + Elasticsearch/OpenSearch/Solr cho tìm kiếm | Tách yêu cầu ghi đúng khỏi yêu cầu tìm kiếm và khám phá |
| Ứng dụng cần autocomplete, typo tolerance và triển khai nhanh | Đánh giá Typesense, Meilisearch, Algolia cùng Elasticsearch | Chú trọng trải nghiệm gõ tìm kiếm, chi phí tích hợp và vận hành |
| Kho tài liệu cần keyword search, semantic search và lọc metadata | Thử Elasticsearch hybrid, PostgreSQL + `pgvector` hoặc vector DB phù hợp | Chất lượng retrieval và chi phí cần được đo trên tập câu hỏi thực |
| Log hoặc dữ liệu sự kiện cần tìm và tổng hợp linh hoạt | Elasticsearch/OpenSearch và các nền tảng phân tích chuyên dụng | Full-text, time filter, aggregation, lifecycle và phân tích vận hành |

Trước khi lựa chọn, trả lời năm câu hỏi: **(1)** Dữ liệu nào là nguồn chân lý? **(2)** Truy vấn quan trọng nhất là gì? **(3)** Chấp nhận độ trễ dữ liệu bao lâu? **(4)** Mục tiêu về chất lượng tìm kiếm và P95/P99 là gì? **(5)** Nhóm có thể vận hành, sao lưu, bảo mật và nâng cấp hệ thống tới đâu?

## 8. Những sai lầm thường gặp và cách kiểm chứng

| Sai lầm | Hệ quả | Hướng xử lý |
|---|---|---|
| Dùng Elasticsearch thay transaction database cho mọi nghiệp vụ | Khó giữ nhất quán liên document, khó thực hiện ràng buộc quan hệ | Giữ logic giao dịch trong RDBMS; định nghĩa rõ search index là read model |
| Áp `term` lên field `text` để tìm nguyên câu | Kết quả thiếu hoặc bất ngờ vì văn bản đã bị analyzer tách | Dùng `match`/`multi_match` cho toàn văn, `keyword` + `term` cho lọc chính xác |
| Chọn analyzer tiếng Anh mặc định cho mọi dữ liệu tiếng Việt | Chất lượng khớp từ, dấu, đồng nghĩa và gõ sai kém | Kiểm thử analyzer bằng `_analyze` và bộ truy vấn tiếng Việt thực tế |
| Tạo quá nhiều shard nhỏ | Tốn bộ nhớ, metadata và chi phí điều phối | Chọn shard theo kích thước dữ liệu, tốc độ ghi, nhu cầu phục hồi và benchmark |
| Bỏ qua thay đổi/xóa dữ liệu từ hệ gốc | Search trả về tài liệu cũ hoặc đã bị xóa | Có CDC/outbox, retry, xử lý delete và đo replication lag |
| Đánh giá chỉ qua tốc độ truy vấn trung bình | Bỏ sót trường hợp chậm và giảm chất lượng tìm kiếm | Đo P50/P95/P99, throughput, indexing lag, precision/recall và độ ổn định |
| Cho truy cập search cluster trực tiếp từ Internet không kiểm soát | Lộ dữ liệu, rủi ro truy vấn tốn tài nguyên và lạm dụng | Dùng TLS, xác thực, quyền tối thiểu, mạng riêng và giới hạn API phù hợp |
| Không có chiến lược sao lưu và phục hồi | Có thể phải index lại toàn bộ khi sự cố | Sử dụng snapshot/restore phù hợp và định kỳ thử khôi phục; bản sao replica không thay cho backup |

### Bộ tiêu chí benchmark tối thiểu

Để so sánh công bằng giữa PostgreSQL Full Text Search, Elasticsearch và một công cụ khác:

1. Dùng **cùng tập dữ liệu**, cùng số trường và tập truy vấn thật (từ khóa có dấu, không dấu, gõ sai, nhiều bộ lọc).
2. Đo **chất lượng**: các kết quả top-k có đúng ý người dùng không? Có thể dùng `Precision@k`, `Recall@k`, `nDCG@k` nếu có bộ nhãn đánh giá.
3. Đo **hiệu năng**: P50/P95/P99, throughput, mức sử dụng CPU/RAM/đĩa, dung lượng index và thời gian nhập/cập nhật dữ liệu.
4. Kiểm tra **độ tươi và lỗi**: sau khi đổi giá hoặc xóa document, bao lâu kết quả tìm kiếm phản ánh thay đổi? Điều gì xảy ra khi một node hay worker lỗi?
5. Ước tính **chi phí vòng đời**: chi phí dịch vụ, hạ tầng, kỹ năng vận hành, nâng cấp phiên bản, giám sát, bảo mật và phục hồi.

## 9. Bài tập thực hành

**Bài 1 — Thiết kế dữ liệu.** Với hệ thống quản lý khóa học, phác thảo ba bảng `courses`, `instructors`, `categories` và một document `course_search`. Nêu rõ trường nào được lặp lại để tìm kiếm nhanh và sự kiện nào phải kích hoạt cập nhật index.

**Bài 2 — So sánh truy vấn.** Viết một truy vấn PostgreSQL lọc khóa học theo học phí và danh mục, sau đó viết Query DSL có thêm tìm kiếm “Java Spring Boot”, boost tiêu đề và aggregation theo cấp độ. Giải thích vì sao `match` và `term` có vai trò khác nhau.

**Bài 3 — Kiểm tra analyzer.** Dùng `_analyze` thử các chuỗi “tai nghe chống ồn” và “tai nghe chong on” với analyzer mặc định, rồi với `vi_basic`. Ghi nhận token tạo ra và nêu giới hạn của cách xử lý dấu tiếng Việt.

**Bài 4 — Kiểm tra đồng bộ.** Giả lập cập nhật giá trong PostgreSQL rồi trì hoãn consumer cập nhật Elasticsearch. Thiết kế cách hiển thị kết quả tìm kiếm và cách xác nhận giá tại bước chốt đơn, đồng thời mô tả retry và xử lý sự kiện đến sai thứ tự.

**Bài 5 — Chọn công nghệ.** Với ba phương án `PostgreSQL FTS`, `Elasticsearch` và `Typesense`, chọn công cụ cho một website có 20.000 bài viết và công cụ cho một sàn có nhiều triệu sản phẩm. Nêu giả định về traffic, chất lượng tìm kiếm, nhân lực vận hành và cách benchmark. Không chấm chọn chỉ dựa trên số lượng bản ghi.

### Tự kiểm tra

- Tôi có phân biệt **dữ liệu gốc có transaction** với **search index có thể tái tạo** không?
- Tôi có giải thích được vì sao `text`, `keyword`, analyzer và BM25 ảnh hưởng trực tiếp đến kết quả tìm kiếm không?
- Tôi có hiểu rủi ro khi một thay đổi ở RDBMS chưa được phản ánh trong Elasticsearch không?
- Tôi có thể nêu tiêu chí chọn giữa Elasticsearch, các search server khác, RDBMS Full Text Search và vector database không?

**Kết luận:** Elasticsearch có giá trị nổi bật khi ứng dụng cần truy hồi document theo độ liên quan, lọc nhiều chiều và phân tích ngay trên kết quả tìm kiếm. RDBMS vẫn là lựa chọn cốt lõi cho giao dịch và quan hệ dữ liệu; những công cụ tìm kiếm khác có thể phù hợp hơn tùy phạm vi và chi phí. Thiết kế tốt bắt đầu từ workload và các yêu cầu đúng đắn của dữ liệu, rồi mới chọn cách lập chỉ mục và công nghệ triển khai.
