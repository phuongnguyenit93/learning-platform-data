# Ghi tài liệu, thay thế, cập nhật và xóa bằng Java client phù hợp

## 1. Vấn đề: ghi vào kho tìm kiếm không giống lưu một hàng trong database nguồn

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java làm việc với MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph), đồng thời cần hiểu khi nào bổ sung **kho tìm kiếm** như Elasticsearch, OpenSearch hoặc Apache Solr. Các search stores được tối ưu cho **lập chỉ mục, truy vấn văn bản, lọc, tổng hợp và xếp hạng kết quả**; việc ghi tài liệu vào chỉ mục có những quy tắc khác với thao tác tạo/sửa bản ghi trong cơ sở dữ liệu giao dịch.

Giả sử hệ thương mại điện tử có một sản phẩm:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "title": "Bàn phím cơ không dây",
  "categoryId": "keyboards",
  "priceMinor": 1299000,
  "updatedAt": "2026-11-29T09:30:00Z",
  "deleted": false
}
```

MongoDB có thể giữ bản ghi sản phẩm có thẩm quyền; Elasticsearch hoặc OpenSearch giữ **search document** để khách hàng tìm kiếm theo tiêu đề, danh mục và giá. Khi giá đổi từ 1.299.000 xuống 1.199.000 đơn vị tiền nhỏ nhất, ứng dụng có thể:

1. **Index** toàn bộ tài liệu mới, thay thế nội dung tài liệu có cùng ID.
2. **Update** một phần, chỉ sửa `priceMinor` và `updatedAt`.
3. **Upsert** nếu chưa có tài liệu, tùy chính sách đồng bộ.
4. **Delete** tài liệu khỏi chỉ mục khi sản phẩm bị xóa hoặc không được phép xuất hiện.

Các thao tác có vẻ đơn giản, nhưng phát sinh những câu hỏi quan trọng:

- ID nào giúp retry không tạo bản ghi trùng?
- Nếu hai sự kiện cập nhật đến **sai thứ tự**, giá mới có bị bản cũ ghi đè không?
- Index API trả thành công nghĩa là Search API đã thấy tài liệu ngay chưa?
- Partial update có giữ những field cũ **đáng lẽ phải bị xóa** không?
- Một tài liệu xóa rồi có thể bị sự kiện cũ **tái tạo** không?
- Khi Bulk API trả HTTP thành công nhưng một item lỗi, Java phải xử lý thế nào?
- Nếu alias trỏ tới index được rollover, create/update/delete nên gửi tới đâu?

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **index, document, document ID, mapping, ingest pipeline, alias** và mô hình near-real-time search.
2. Chọn **client Java tương thích đúng sản phẩm và phiên bản** thay vì giả định Elasticsearch/OpenSearch/Solr có cùng API.
3. Viết lệnh **create, replace/index, partial update, upsert và delete** có ID ổn định.
4. Đọc và kiểm tra **write response**; phân biệt acknowledge, refresh, search visibility và replica durability.
5. Phòng **lost update**, duplicate event và out-of-order event bằng versioning/sequence/conditional writes thích hợp.
6. Sử dụng **Bulk API** để nạp dữ liệu lớn, thu thập lỗi từng item, retry có kiểm soát và backpressure.
7. Thiết kế đồng bộ **database nguồn → outbox/CDC → search projection**, có khả năng rebuild/reindex.
8. Quản lý mapping/analyzer, schema evolution, alias migration, bảo mật đa tenant và kiểm thử thực tế.

### 1.2. Phạm vi kỹ thuật

Ví dụ Java chính dùng **Elasticsearch Java API Client 8.x** (`co.elastic.clients.elasticsearch.ElasticsearchClient`) với API client được sử dụng cùng server Elasticsearch tương thích. Đây là **một lựa chọn cụ thể để học semantics**; bài có bảng đối chiếu cho OpenSearch Java Client và SolrJ. Không nhập package của Elasticsearch vào một OpenSearch project rồi mặc định tương thích; các client, server versions và tính năng cần được kiểm tra riêng.

Một số cú pháp write API, optimistic concurrency, Bulk/Update/Pipeline và refresh tương tự ở nhiều search engines, nhưng **các ngoại lệ, tên type, analyzer và chi tiết consistency có thể khác**. Những đoạn ví dụ minh họa cần được kiểm thử trên đúng bộ SDK/server, TLS/auth và cluster thực tế trước khi triển khai.

## 2. Search document, index và identity

### 2.1. Search index không phải bảng giao dịch quan hệ

Ở Elasticsearch/OpenSearch, một **index** chứa documents và mapping quy định cách các fields được biểu diễn trong hệ tìm kiếm. Document có một ID tại metadata (thường là `_id`) và một nội dung JSON (`_source` nếu được bật).

```text
Index: products-v1
  _id = t-7:p-42
    _source:
      tenantId = t-7
      productId = p-42
      title = "Bàn phím cơ không dây"
      categoryId = "keyboards"
      priceMinor = 1299000
      ...
```

**Indexing** thường xây dựng cấu trúc inverted index và các dữ liệu hỗ trợ truy vấn; công cụ tìm kiếm còn duy trì translog, segments, caches và các cơ chế nội bộ tùy server. Một write có thể được xác nhận **trước khi một search request mới nhìn thấy** tài liệu đó, bởi công cụ tìm kiếm thường có semantics **near real time**.

**Không đồng nhất “index” và “index database”**: trong MongoDB, index thường là cấu trúc phụ của collection; trong Elasticsearch, index là logical container có shards, mappings, settings và documents.

### 2.2. ID phải ổn định qua retries và rebuild

Phản mẫu:

```text
POST /products/_doc
  body = product p-42

Timeout -> POST lại không chỉ định ID
  => có thể sinh một ID mới, tạo hai search documents cho cùng product.
```

Đúng hơn:

```text
PUT /products-write/_doc/t-7%3Ap-42
  body = product p-42

Retry cùng logical command
  => vẫn nhắm tới cùng _id.
```

Tên alias/index trong ví dụ là minh họa. Với multi-tenant, ID nên được tính từ **business identity có hợp đồng rõ**, chẳng hạn `(tenantId, productId)`, và được chuẩn hóa ở Java. Nếu `productId` đã global-unique, có thể dùng nó, nhưng vẫn phải kiểm tra authorization theo tenant.

**Đừng dùng ID do search engine tự sinh** cho một projection cần rebuild từ MongoDB/Cassandra. ID nội bộ của bản ghi nguồn cũng chỉ nên được dùng nếu nó là khóa được hệ thống cam kết ổn định và được truyền nhất quán cho mọi consumer.

### 2.3. Định danh nằm cả ở metadata và trong nội dung

Một document có:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "title": "Bàn phím cơ không dây"
}
```

Document `_id` nên được tính từ hai trường identity, nhưng **search engine không tự chứng minh** rằng nội dung `tenantId/productId` khớp `_id`. Java writer phải validate trước khi ghi, và query đọc phải giữ tenant filter theo security policy.

Nếu một service tin vào một `_id` từ người dùng chưa xác thực, nó có thể update/delete document của tenant khác. Sử dụng access control ở application và cluster role/index permissions phù hợp, không trông chờ vào định dạng ID.

## 3. Chọn Java client đúng sản phẩm và phiên bản

### 3.1. Ba hệ có chức năng gần nhau nhưng không dùng chung SDK tùy tiện

| Search engine | Client Java thường gặp | Lưu ý |
|---|---|---|
| **Elasticsearch** | `co.elastic.clients.elasticsearch.ElasticsearchClient` (Java API Client) | Gắn với version/server tương thích; không nhầm với REST High Level Client đời cũ |
| **OpenSearch** | `org.opensearch.client.opensearch.OpenSearchClient` (OpenSearch Java Client) | Dùng dependency/transport do OpenSearch phát hành; không tự thay bằng Elastic client |
| **Apache Solr** | **SolrJ**, ví dụ HTTP Solr clients theo version | Mô hình collection, uniqueKey, add/atomic update/delete và commit/softCommit khác |

Các system có CRUD trên document nhưng **không phải cùng JSON schema/endpoints, query DSL hoặc transaction model**. Một plugin Spring Data cho Elasticsearch hoặc OpenSearch có thể cung cấp repository abstraction; muốn kiểm soát Bulk, versioning, refresh và lỗi item chi tiết vẫn cần hiểu API client tương ứng.

### 3.2. Không chọn client dựa vào package import nhìn giống nhau

Ví dụ dùng:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
```

thì dependency phải là **Elasticsearch Java API Client** được kiểm tra tương thích. Với OpenSearch:

```java
import org.opensearch.client.opensearch.OpenSearchClient;
```

cần đúng **OpenSearch Java Client** và các transport/API phù hợp. Hai import không thể thay cho nhau chỉ bằng sửa dòng import; models, overload, exception và behaviors phải được kiểm tra.

### 3.3. Chọn API theo mục tiêu

| Yêu cầu | Hướng xử lý |
|---|---|
| Ghi một tài liệu mới và không cho overwrite | **Create** với operation create/optimistic guard |
| Đồng bộ bản snapshot đầy đủ của một Product | **Index** theo _id, ghi toàn document |
| Sửa một field trên document đã tồn tại | **Update API** với partial doc hoặc script có chủ đích |
| Sửa nếu có; tạo nếu chưa có | **Upsert** khi semantics cho phép |
| Xóa một document theo business key | **Delete** theo _id, có routing nếu cần |
| Import 100.000 items | **Bulk** có phân lô, kiểm tra từng item, bounded concurrency |
| Rebuild index khi đổi analyzer/mapping | **Create new index → reindex → switch alias** |
| Đảm bảo source đã commit và eventual search có dữ liệu | **Outbox/CDC + idempotent projector** |

Với hệ dùng MongoDB, Redis, Cassandra và Neo4j, **search index thường là read projection**: source-of-truth nằm ở một kho có transaction/business rules phù hợp; search engine cung cấp trải nghiệm truy vấn. Có ngoại lệ khi search store là nguồn dữ liệu chính, nhưng khi đó phải thiết kế durability, backup/restore, delete, audit và consistency theo năng lực thật của engine.

## 4. Mapping trước khi ghi: quyết định search semantics

Nếu đẩy JSON tùy ý vào index có **dynamic mapping**, một field bị ghi nhầm type từ item đầu tiên có thể làm các items tiếp theo thất bại hoặc tạo mappings không mong muốn. Nên khai báo schema cho những thuộc tính quan trọng trước khi bắt đầu ingest.

### 4.1. Ví dụ mapping Elasticsearch

```json
{
  "settings": {
    "index": {
      "refresh_interval": "1s",
      "number_of_shards": 2
    }
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "tenantId": { "type": "keyword" },
      "productId": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "categoryId": { "type": "keyword" },
      "priceMinor": { "type": "long" },
      "updatedAt": { "type": "date" },
      "revision": { "type": "long" },
      "deleted": { "type": "boolean" }
    }
  }
}
```

Đây là **body minh họa tạo index** như `products-v1` qua cơ chế quản trị/migration của Elasticsearch. Các giá trị shards/refresh chỉ là điểm bắt đầu demo, **không phải cấu hình production mặc định**; số primary shards ảnh hưởng routing, phân bố tải, fan-out query, cost và khả năng mở rộng sau này.

### 4.2. Vì sao chọn field type đúng?

| Field | Ví dụ | Mapping thường phù hợp | Lý do |
|---|---|---|---|
| `tenantId` | `t-7` | `keyword` | Lọc exact, phân quyền tenant |
| `productId` | `p-42` | `keyword` | Lookup exact và dedup |
| `title` | “Bàn phím cơ không dây” | `text` với analyzer | Tìm theo token/ngôn ngữ, scoring |
| `title.raw` | toàn bộ tiêu đề | `keyword` subfield | Sort/aggregation chính xác khi cần |
| `categoryId` | `keyboards` | `keyword` | Filter/aggregation exact |
| `priceMinor` | `1299000` | `long` | Range/sort theo giá trị số nguyên |
| `updatedAt` | ISO instant | `date` | Lọc/sort thời gian |
| `deleted` | `false` | `boolean` | Lọc kết quả bị soft-delete |

**Đừng tự đổi `text` thành `keyword`** nếu sản phẩm vẫn cần full-text search. Với tiếng Việt, lựa chọn analyzer/tokenization, chuẩn dấu, synonym, n-gram và cách ranking cần được thiết kế/đo riêng. Một analyzer có thể không phân đoạn từ tiếng Việt theo kỳ vọng nếu chỉ dùng standard tokenizer; cần chọn plugin/analyzer thực tế của môi trường, không bịa cấu hình có sẵn.

### 4.3. Dynamic mapping và field explosion

Nếu cho phép mỗi seller gửi 10.000 thuộc tính khác tên nhau, index có thể tạo hàng nghìn fields, tiêu tốn cluster state/memory và làm mapping khó kiểm soát. Một số hướng:

- Schema chuẩn cho thuộc tính cần filter/sort.
- `flattened` hoặc cấu trúc tương đương khi phù hợp truy vấn và engine.
- Opaque JSON trong source nhưng **không lập chỉ mục mọi key**.
- Index riêng cho nhóm sản phẩm có schema rất khác, nếu thực sự cần.

Phải giới hạn kích thước document, số fields, nested objects và payload trước khi write. Không coi search store là nơi chứa mọi dữ liệu thô dài hạn nếu chỉ cần vài fields để tìm kiếm.

### 4.4. Analyzer và mapping change thường cần reindex

Đổi analyzer của một field đã được index hoặc đổi type từ `text` sang `keyword` thường **không thể áp dụng trực tiếp cho documents cũ như một sửa schema SQL đơn giản**. Cách an toàn:

1. Tạo `products-v2` với mapping/settings mới.
2. Backfill/reindex dữ liệu từ nguồn có thẩm quyền hoặc index cũ khi phù hợp.
3. Bắt kịp thay đổi phát sinh trong lúc backfill.
4. Xác minh count/checksum, query correctness, latency và mapping.
5. Đổi read alias và write alias một cách có kiểm soát.
6. Có rollback/retention plan cho index cũ.

**Ghi thành công vào v2 không chứng minh search relevance đã tương đương v1.** Cần test analyzer, relevance, filter, sorting và consumer contracts.

## 5. Java Elasticsearch API Client: kết nối và vòng đời

### 5.1. Khởi tạo client tương thích server

Ví dụ thiết lập **Elasticsearch Java API Client 8.x** cho môi trường thực hành:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.jackson.JacksonJsonpMapper;
import co.elastic.clients.transport.ElasticsearchTransport;
import co.elastic.clients.transport.rest_client.RestClientTransport;
import org.apache.http.HttpHost;
import org.elasticsearch.client.RestClient;

// Endpoint lấy từ cấu hình tin cậy, ví dụ http://localhost:9200
// cho một môi trường thử nghiệm cô lập.
String endpoint = config.getSearchEndpoint();

RestClient restClient = RestClient.builder(
    HttpHost.create(endpoint)
).build();

ElasticsearchTransport transport = new RestClientTransport(
    restClient, new JacksonJsonpMapper());
ElasticsearchClient client = new ElasticsearchClient(transport);

// Client được tái sử dụng cho các nghiệp vụ; khi ứng dụng shutdown:
transport.close();
```

Đây là **mẫu khởi tạo lifecycle**, không phải một đoạn thực thi liền mạch (không gọi `transport.close()` ngay trước khi sử dụng client). Với Spring Boot, nên cấu hình client/transport một lần dưới dạng bean và đóng ở shutdown, không tạo RestClient mới cho mỗi HTTP request.

**Production** cần kết nối HTTPS/TLS với xác minh certificate/CA, authentication phù hợp (API key, IAM signing khi dịch vụ tương ứng yêu cầu, hoặc credential provider), quyền tối thiểu và secret rotation. Không hardcode user/password, API key hoặc tắt xác minh TLS để “sửa” lỗi certificate.

### 5.2. Dependency và tính tương thích

Một dependency Maven minh họa (cần thay bằng **version được chốt theo stack**):

```xml
<dependency>
    <groupId>co.elastic.clients</groupId>
    <artifactId>elasticsearch-java</artifactId>
    <version>PINNED_COMPATIBLE_VERSION</version>
</dependency>
```

Không trộn tùy tiện Elasticsearch Java API Client với các `RestHighLevelClient` snippets đời trước. Nếu sản phẩm thực tế là **OpenSearch**, hãy chọn đúng `opensearch-java` và transport được hỗ trợ ở version đang dùng; không chỉ đổi artifact ID rồi copy nguyên types/imports của Elasticsearch.

### 5.3. Connection pooling, timeout và backpressure

Client HTTP cần được cấu hình:

- Connection timeout, request timeout và socket timeout phù hợp SLA.
- Connection pooling và giới hạn số request đồng thời.
- Retry policy có ngân sách, phân loại lỗi.
- Authentication/TLS, DNS/load balancer và cluster endpoints đúng.
- Metrics latency/error by operation, không log document chứa PII.

Không dùng một vòng lặp Java tạo **một client cho mỗi index document**. Cũng không gửi vô hạn futures cho hàng triệu documents mà không có bounded queue; bulk ingest cần điều tiết theo CPU, heap, network và năng lực cluster.

### 5.4. Record Java ánh xạ source document

```java
public record ProductSearchDocument(
    String tenantId,
    String productId,
    String title,
    String categoryId,
    long priceMinor,
    String updatedAt,
    long revision,
    boolean deleted
) {}
```

Đây là **search projection**, không nhất thiết trùng DTO của API hay entity MongoDB. `updatedAt` được biểu diễn dưới dạng ISO-8601 String trong ví dụ để tránh cần cấu hình serializer thời gian phức tạp; nếu dùng `Instant`, cấu hình JSON mapper hỗ trợ Java Time và kiểm tra định dạng date của mapping. `revision` là số phiên bản do nguồn cấp; mapping ví dụ đã khai báo field này. Dù vậy, chỉ lưu revision trong document **chưa đủ** chống event cũ nếu mọi write không sử dụng version guard.

### 5.5. Tạo document ID ổn định và không nhập nhằng

Nếu `productId` chỉ unique trong tenant, ID nên bao gồm tenant. Không nối bừa `tenantId + ":" + productId` nếu cả hai giá trị có thể chứa dấu `:` mà không có quy tắc escaping.

Một hàm ID với **length-prefix** và Base64 URL-safe:

```java
import java.nio.charset.StandardCharsets;
import java.util.Base64;

final class SearchIdentity {
    static String productId(String tenantId, String productId) {
        if (tenantId == null || tenantId.isBlank()
                || productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Missing identity");
        }
        String raw = tenantId.length() + ":" + tenantId + productId;
        return Base64.getUrlEncoder().withoutPadding().encodeToString(
            raw.getBytes(StandardCharsets.UTF_8));
    }
}
```

Ví dụ này chỉ minh họa **encoding ổn định cho cặp strings**. Trong hệ thật cần ràng buộc độ dài, encoding thống nhất và giới hạn ID theo server (ví dụ giới hạn kích thước `_id` trong một số APIs), cũng như chính sách thay đổi business key. Nếu ID quá dài, có thể dùng SHA-256 trên một representation canonical, lưu hai trường business ID trong `_source` và đánh giá chính sách collision/migration.

**Không gọi UUID.randomUUID() mỗi lần retry** để tạo ID cho cùng Product. Khi xây index từ nguồn nhiều lần, mọi attempt cùng tenant/product phải định tuyến về cùng document ID.

## 6. Create: chỉ tạo khi document chưa có

### 6.1. Index API với op_type=create

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.OpType;
import co.elastic.clients.elasticsearch.core.IndexResponse;

final class ProductCreator {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductCreator(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    IndexResponse create(ProductSearchDocument doc) throws Exception {
        String id = SearchIdentity.productId(
            doc.tenantId(), doc.productId());
        return client.index(i -> i
            .index(writeAlias)
            .id(id)
            .opType(OpType.Create)
            .document(doc)
        );
    }
}
```

Lệnh này yêu cầu **chỉ tạo nếu chưa tồn tại document ID đó**. Nếu ID đã tồn tại, server trả conflict (thường HTTP 409), không thay thế nội dung cũ. Cần phân biệt:

- **Create thành công:** một document mới được ghi theo quy tắc index.
- **Conflict 409:** document ID đã có; có thể là request trùng hoặc collision của business key.
- **Timeout/connection reset:** client **chưa biết outcome**; tài liệu có thể đã được tạo trước khi response mất.

Đừng xử lý mọi 409 thành “đã thành công” khi không so sánh identity/payload. Nếu một request cũ và mới cùng ID nhưng khác nội dung, cần kiểm tra revision hoặc trạng thái nguồn để biết có xung đột.

### 6.2. Create không phải một global unique constraint trên field

Nếu hai document có hai `_id` khác nhau nhưng cùng `productId` trong `_source`, search engine vẫn có thể lưu cả hai. `opType(Create)` chỉ bảo vệ **uniqueness theo target index + _id**, không tự tạo SQL-like unique constraint trên mọi field.

Nếu uniqueness của business key quan trọng, bảo vệ nó **ở database nguồn** và dùng một deterministic `_id` duy nhất trong projection.

### 6.3. Create với alias

Một write alias như `products-write` nên trỏ đến một target index ghi hợp lệ. Khi alias được cấu hình trỏ nhiều indices, cần có **is_write_index** thích hợp và hành vi được xác định. Nếu writer ghi nhầm `products-v1` trực tiếp trong khi reader đã chuyển sang `products-v2`, search results sẽ thiếu dữ liệu dù write trả thành công.

Khi dùng rollover/data stream, semantics create/append khác index chứa mutable product. Chọn **kiến trúc alias/index dành cho tài liệu cập nhật** trước khi viết CRUD, không mặc định mọi target đều hỗ trợ overwrite/delete bằng cùng cách.

## 7. Index/replace: ghi toàn bộ document theo ID

### 7.1. Replace bằng Index API

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.IndexResponse;

final class ProductIndexer {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductIndexer(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    IndexResponse replace(ProductSearchDocument doc) throws Exception {
        String id = SearchIdentity.productId(
            doc.tenantId(), doc.productId());
        return client.index(i -> i
            .index(writeAlias)
            .id(id)
            .document(doc)
        );
    }
}
```

Nếu document ID chưa có, Index API có thể **tạo mới**; nếu đã tồn tại, nó **ghi _source mới**, thay thế tài liệu logic theo ID. Đây không phải field-level merge:

```text
Old _source:
  title = "Bàn phím"
  priceMinor = 1299000
  tags = ["wireless", "keyboard"]

New _source:
  title = "Bàn phím cơ"
  priceMinor = 1199000

After replacement:
  tags không còn trong new source
  (nếu không được tạo lại bởi pipeline hay logic khác).
```

**Cẩn thận:** Một projection từ HTTP PATCH chỉ có hai field **không đủ** để thay thế document đầy đủ. Nếu sử dụng Index API với partial DTO, các field khác có thể mất. Khi muốn thay thế, hãy dựng **snapshot đầy đủ và nhất quán** từ nguồn có thẩm quyền.

### 7.2. Replace có thể làm mất cập nhật mới hơn

Hai sự kiện:

```text
Event E21: Product priceMinor=1199000, revision=21
Event E20: Product priceMinor=1299000, revision=20

Delivery order: E21 -> E20
Blind index() calls:
  price 1199000 -> price 1299000 (stale overwrite)
```

Index API đơn thuần **không tự biết business revision nào mới hơn**. Cần version control hoặc một projector đọc snapshot mới nhất. Đừng dùng timestamp của thời điểm consumer xử lý như revision nguồn; event cũ đến muộn có thể nhận timestamp lớn hơn event mới.

### 7.3. Replace với source snapshot nên có version

Một search document có thể bổ sung:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "title": "Bàn phím cơ không dây",
  "categoryId": "keyboards",
  "priceMinor": 1199000,
  "updatedAt": "2026-11-29T10:00:00Z",
  "revision": 21,
  "deleted": false
}
```

Nếu sử dụng revision ở `_source`, cần mapping `revision` là số và có chiến lược so sánh/guard thích hợp; **chỉ thêm field revision mà vẫn gọi blind index() không ngăn E20 ghi đè E21**. Xem optimistic concurrency/external versioning ở phần sau.

### 7.4. Put/Index có thể chỉ là một bước của ingestion pipeline

Server có thể áp **ingest pipeline** để chuẩn hóa giá trị, trích xuất fields hoặc tạo derived fields trước khi index. Điều này có nghĩa document thực sự lưu có thể **khác object Java gửi đi**. Với các trường identity, tenant, revision hoặc giá, không để pipeline âm thầm tạo ID sai hoặc chuyển type không tương thích. Cần version pipeline cùng mapping và tests.

## 8. Update: cập nhật một phần không phải thay thế toàn bộ

### 8.1. Dùng Update API với partial document

Nếu chỉ sửa giá và thời gian đồng bộ, có thể gọi Update API:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.UpdateResponse;
import java.util.LinkedHashMap;
import java.util.Map;

final class ProductPriceUpdater {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductPriceUpdater(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    UpdateResponse<ProductSearchDocument> changePrice(
            String tenantId, String productId,
            long newPriceMinor, String updatedAt) throws Exception {
        if (newPriceMinor < 0) {
            throw new IllegalArgumentException("Invalid price");
        }
        String id = SearchIdentity.productId(tenantId, productId);
        Map<String, Object> patch = new LinkedHashMap<>();
        patch.put("priceMinor", newPriceMinor);
        patch.put("updatedAt", updatedAt);

        return client.update(u -> u
            .index(writeAlias)
            .id(id)
            .doc(patch),
            ProductSearchDocument.class);
    }
}
```

**Khác biệt căn bản:**

- `Index/replace`: cung cấp toàn bộ tài liệu mới theo ID; những fields không gửi có thể biến mất.
- `Update(doc)`: merge các fields được cung cấp vào `_source` hiện có theo semantics của Update API; fields không đề cập thường được giữ lại.
- `Update` trên document không tồn tại thường báo **not found** nếu không có upsert option.
- Update có thể trả kết quả **noop** nếu không phát hiện thay đổi, tùy request/server behavior.
- Một partial update **không phải RFC JSON Patch** với các lệnh `add/remove/move/test` đầy đủ.

Nếu `priceMinor` đang được hai writer sửa đồng thời, đoạn code trên **chưa bảo vệ business revision**; giá trị cuối có thể phụ thuộc thứ tự update thực sự tới shard, không phải thứ tự sự kiện phát sinh.

### 8.2. Cập nhật object lồng nhau và array phải có chủ đích

Giả sử document chứa:

```json
{
  "attributes": {
    "color": "black",
    "layout": "US"
  },
  "tags": ["keyboard", "wireless"]
}
```

Một partial doc:

```json
{
  "attributes": {
    "color": "white"
  },
  "tags": ["compact"]
}
```

có thể cập nhật `attributes.color` theo cơ chế merge của API, trong khi **array `tags` được thay** như một giá trị mới. Không mặc định mọi nested collection sẽ “thêm phần tử” hoặc “merge từng phần tử theo ID”. Với data shape quan trọng, chạy integration test trên engine/version thực tế.

Nếu cần loại bỏ field khỏi `_source`, **không coi việc bỏ field khỏi partial doc là xóa**. Dùng full replacement với snapshot chuẩn hoặc update script có thao tác remove rõ ràng, và cân nhắc race/permission.

### 8.3. Xóa một field bằng script có điều kiện

Trong Elasticsearch, Painless script có thể thao tác `ctx._source` của document tại Update API. Ví dụ request REST khái niệm:

```json
{
  "script": {
    "lang": "painless",
    "source": "ctx._source.remove('legacyCategory')"
  }
}
```

Java API Client có thể xây tương ứng qua `UpdateRequest.Builder.script(...)`, với loại `Script` theo version. **Không nhận script source tùy ý từ HTTP client**: script phải là một mẫu được kiểm soát, bind parameters tách biệt, giới hạn thời gian/tải và kiểm thử mapping.

Đừng chọn script chỉ để tránh tạo một snapshot mới nếu bài toán cần **schema migration hàng triệu documents**. Khi đó dùng reindex/alias migration và quan sát tiến độ/lỗi thường dễ quản trị hơn.

### 8.4. Update với script tính toán

Ví dụ cộng số view:

```json
{
  "script": {
    "source": "ctx._source.viewCount += params.delta",
    "params": {
      "delta": 1
    }
  }
}
```

Operation tăng một giá trị có thể được thực hiện tại shard nhưng **không idempotent ở tầng nghiệp vụ**: nếu update đã commit mà Java timeout, gửi lại script có thể cộng hai lần. Cần operation/event ID, receipt hoặc nguồn lưu event để dedup; không tuyên bố “server atomic update” đồng nghĩa exactly-once end-to-end.

### 8.5. Update không phải công cụ tốt để đồng bộ mọi event nguồn

Nếu nguồn phát ra **snapshot đầy đủ** mỗi revision, Index/replace với version guard thường dễ xác minh hơn nhiều partial updates đến sai thứ tự. Partial updates phù hợp khi các sự kiện thực sự là **field-level deltas** có thứ tự/semantics rõ và application biết cách xử lý missing document.

Ví dụ từ event:

```text
ProductNameChanged(revision=20)
ProductPriceChanged(revision=21)
ProductCategoryChanged(revision=22)
```

Nếu consumer nhận revision 22 trước revision 20, việc blindly patch chỉ một field không bảo đảm toàn document trở thành snapshot revision 22. Cần per-entity ordering, snapshot fetch từ source hoặc cơ chế chống gap/out-of-order. **Không chỉ đặt updatedAt = now() trên consumer rồi coi là phiên bản mới nhất.**

## 9. Upsert: tạo nếu thiếu, nhưng phải giữ đủ trường bắt buộc

### 9.1. Hai cách upsert thường gặp

| Cách | Khi tồn tại | Khi không tồn tại |
|---|---|---|
| `Index` theo ID | Replace toàn document | Create toàn document |
| `Update` với `upsert`/`doc_as_upsert` | Update theo doc/script | Create theo tài liệu upsert được cung cấp |

Nếu document projection có nhiều fields bắt buộc theo mapping, dùng `doc_as_upsert` với chỉ:

```json
{
  "priceMinor": 1199000
}
```

có thể tạo document **thiếu tenantId/productId/title/categoryId** nếu không có dữ liệu ban đầu. Đây là lỗi nghiêm trọng khi API tìm kiếm hoặc authorization dựa trên các fields đó.

### 9.2. Upsert bằng Index nếu đã có snapshot đầy đủ

```java
// product là ProductSearchDocument đầy đủ, hợp lệ.
client.index(i -> i
    .index("products-write")
    .id(SearchIdentity.productId(
        product.tenantId(), product.productId()))
    .document(product));
```

Với idempotent rebuild/CDC có full snapshot, mô hình này đơn giản và dễ hiểu. Tuy nhiên vẫn phải bảo vệ revision/out-of-order; “cùng _id” chỉ giải quyết trùng document, không đảm bảo dữ liệu **mới nhất**.

### 9.3. Upsert phải định nghĩa semantics khi thiếu document

Giả sử nhận `PriceChanged(p-42, 1199000)` nhưng Product chưa được index:

1. **Reject/defer:** đưa event vào retry queue và chờ `ProductCreated`/snapshot.
2. **Fetch full snapshot:** đọc từ MongoDB/source-of-truth rồi Index toàn document.
3. **Upsert full document:** chỉ nếu event chứa toàn bộ thuộc tính cần cho tài liệu mới.
4. **Partial placeholder:** chỉ khi schema/queries chấp nhận một document chưa hoàn chỉnh, có trạng thái `PENDING` và chính sách cleanup rõ ràng.

Không tự tạo Product với title rỗng chỉ để “Update không còn 404”. Làm vậy có thể trả sản phẩm sai trong search results và phá hợp đồng dữ liệu.

### 9.4. Upsert không tự giải quyết lost update

Hai Upsert events có revision 20 và 21 nhưng tới theo thứ tự 21 rồi 20 vẫn có thể đưa index về state cũ nếu không có guard. Tính “create-if-missing” khác tính **“only apply-if-newer”**. Cần xem phần versioning.

## 10. Delete: hard delete, soft delete và xóa có điều kiện

### 10.1. Xóa theo _id bằng Java

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.DeleteResponse;

final class ProductDeleter {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductDeleter(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    DeleteResponse delete(
            String tenantId, String productId) throws Exception {
        String id = SearchIdentity.productId(tenantId, productId);
        return client.delete(d -> d
            .index(writeAlias)
            .id(id));
    }
}
```

**Đừng chỉ xét việc Java method không ném exception.** Cần phân biệt response `deleted` và `not_found` (hoặc HTTP error behavior tương ứng), write alias/target, routing và yêu cầu nghiệp vụ.

### 10.2. Delete không đồng nghĩa xóa ngay khỏi mọi kết quả Search

Nếu Delete API được ACK trước refresh, một search request khác **có thể vẫn thấy** tài liệu một thời gian theo near-real-time semantics. Ngược lại, real-time GET theo ID và search qua inverted index có thể có độ mới khác nhau.

Khi yêu cầu “sản phẩm bị chặn phải ẩn khỏi người dùng ngay”, cần:

- Thực hiện authorization/visibility check ở nguồn có thẩm quyền.
- Cân nhắc `refresh=wait_for` cho một số flow khi chấp nhận latency trade-off.
- Không dựa hoàn toàn vào search index để quyết định quyền thanh toán, truy cập dữ liệu nhạy cảm hay thu hồi quyền.

Delete thành công cũng không chứng minh data bị xóa khỏi backups/snapshots/replicas theo chính sách lưu trữ. Tuân thủ privacy retention cần quy trình riêng.

### 10.3. Soft delete bằng tombstone trạng thái

Một lựa chọn:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "deleted": true,
  "revision": 22,
  "updatedAt": "2026-11-29T10:05:00Z"
}
```

Query của ứng dụng phải loại documents có `deleted=true`. Lợi ích:

- Giữ **revision/tombstone** để ngăn event cũ không hợp lệ phục hồi tài liệu.
- Có thể hỗ trợ auditing/khôi phục trạng thái.

Đánh đổi:

- Document còn lưu trong index, có storage và query filter.
- Nội dung nhạy cảm trong source có thể vẫn tồn tại nếu không được loại bỏ.
- Cần retention/cleanup có kế hoạch, không dùng soft-delete để trì hoãn yêu cầu xóa bắt buộc.

Một tombstone **chỉ ở search index** không thay source-of-truth tombstone. Khi rebuild từ source, phải biết sản phẩm thực sự đã bị xóa và revision mới nhất của thao tác xóa.

### 10.4. Delete rồi late event có thể “hồi sinh” tài liệu

```text
T1  Source: ProductUpdated revision=21
T2  Source: ProductDeleted revision=22
T3  Consumer áp dụng delete revision=22
T4  Event revision=21 đến muộn
T5  Blind index() -> product xuất hiện lại trong search
```

**Giữ `_id` ổn định chưa đủ** để ngăn T5. Cần so sánh revision, giữ tombstone/ledger ở nguồn hoặc dùng write versioning phù hợp. Nếu chỉ dùng external versioning của search engine, cần hiểu vòng đời của deletion tombstones và giới hạn GC; một event cực cũ đến sau một khoảng dài có thể cần đối chiếu nguồn có thẩm quyền.

### 10.5. Delete theo query là thao tác khác

`DeleteByQuery` tìm nhiều documents rồi xóa theo query, có thể có version conflicts, partial failures, batch/scroll và thời gian thực thi đáng kể. Nó **không** là một transaction atomic “xóa mọi item tenant trong một bước”. Nếu xóa một document có identity rõ, ưu tiên Delete API theo ID. Nếu xóa hàng triệu documents, nên có runbook theo job, checkpoint, permissions và verification.

**Không dùng DeleteByQuery với filter tenant thiếu/sai**: có nguy cơ xóa dữ liệu tenant khác. Trên index phục vụ nhiều tenant, lệnh xóa diện rộng cần review, dry-run count và quyền hạn giới hạn.

## 11. Optimistic concurrency: phân biệt sequence number với business revision

### 11.1. Hai loại số phiên bản khác nhau

| Cơ chế | Ý nghĩa | Phù hợp với |
|---|---|---|
| `_seq_no` + `_primary_term` | Token concurrency từ shard cho một trạng thái document | Read–modify–write cùng index, ngăn overwrite khi trạng thái đã đổi |
| `_version` nội bộ | Thông tin version của document trong engine | Quan sát/kiểm soát theo API được hỗ trợ, không tự là revision nghiệp vụ |
| **External version** | Số version do hệ ngoài cấp, có thể dùng kiểm soát thứ tự trong index/delete | Projection snapshot có revision tăng đơn điệu |
| `revision` trong `_source` | Thuộc tính dữ liệu ứng dụng | Chỉ có tác dụng chống stale overwrite khi được so sánh/guard |
| Offset của Kafka/CDC | Tiến trình stream theo partition/order | Chỉ có ý nghĩa ordering theo phạm vi nguồn tương ứng |

Không gán bừa `updatedAt.toEpochMilli()` làm revision nếu hệ nguồn có clock skew hoặc các thay đổi có cùng timestamp. Khi một entity cần thứ tự tuyệt đối giữa các updates, hãy có **sequence tăng đơn điệu theo entity** hoặc một cơ chế source version được xác định rõ.

### 11.2. CAS bằng if_seq_no và if_primary_term

Một writer có thể đọc document và dùng metadata được trả về để yêu cầu “chỉ ghi nếu document không đổi kể từ lần đọc”:

```java
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.elasticsearch.core.IndexResponse;

String id = SearchIdentity.productId("t-7", "p-42");
String concreteIndexOrSingleTargetAlias = "products-write";

GetResponse<ProductSearchDocument> current = client.get(g -> g
    .index(concreteIndexOrSingleTargetAlias)
    .id(id),
    ProductSearchDocument.class);

if (!current.found()) {
    throw new IllegalStateException("Cannot CAS absent document");
}

ProductSearchDocument newSnapshot = loadNewValidSnapshot();
IndexResponse updated = client.index(i -> i
    .index(concreteIndexOrSingleTargetAlias)
    .id(id)
    .ifSeqNo(current.seqNo())
    .ifPrimaryTerm(current.primaryTerm())
    .document(newSnapshot));
```

`loadNewValidSnapshot()` là hàm nghiệp vụ minh họa, được cung cấp bởi service; đoạn code không phải class độc lập hoàn chỉnh. Nếu trạng thái document đã thay đổi sau lần GET, server trả version conflict (thường 409) thay vì silently overwrite.

**Điều kiện quan trọng:** GET và INDEX phải nhắm **cùng concrete document/index**, cùng routing và không trải qua alias switch giữa hai operations. Nếu alias chuyển target trong lúc xử lý, metadata seqNo/primaryTerm của index cũ **không còn áp dụng** cho index mới. Với alias rotation/reindex, cần thiết kế riêng.

### 11.3. External versioning cho snapshot có revision tăng dần

Nếu MongoDB/source cấp revision `21` và mọi snapshot của Product có revision tăng đơn điệu, có thể cân nhắc indexing có external version:

```java
import co.elastic.clients.elasticsearch._types.VersionType;

long revision = 21L; // Được cấp bởi nguồn có thẩm quyền.
client.index(i -> i
    .index("products-write")
    .id(SearchIdentity.productId("t-7", "p-42"))
    .version(revision)
    .versionType(VersionType.External)
    .document(snapshot));
```

Với **external** version mode, một write với version **không lớn hơn version hiện hành** thường bị conflict, nhờ vậy event revision 20 không thể ghi đè revision 21 khi cả hai đang tham chiếu tới document/version được bảo vệ đúng.

Hạn chế:

- Server/client phải hỗ trợ API và kiểu versioning được chọn.
- Nguồn phải cung cấp version **dương, tăng đơn điệu cho mỗi document** và nằm trong giới hạn kiểu số.
- Duplicate delivery cùng revision có thể nhận conflict; consumer phải phân biệt **“đã áp dụng đúng revision”** với conflict khác bằng đọc/so sánh khi cần.
- Version phải nhất quán giữa **index/update/delete**; nếu nhiều đường ghi bỏ guard, bảo vệ bị phá.
- Khi reindex sang index mới, metadata version có thể cần preserve hoặc rebuild từ source revision; đừng giả định index mới tự có external version đúng.

Một số API có external-gte semantics, nhưng cho phép cùng version được áp dụng lại có thể làm dữ liệu khác payload ghi đè nhau. **Đừng chọn external_gte chỉ để bỏ conflict nếu không kiểm chứng payload identity**.

### 11.4. Delete cũng phải bảo vệ version

Khi dữ liệu bị xóa ở revision 22, một delete không có version guard rồi một index revision 21 có thể tạo lại document. Hãy kiểm tra liệu **Delete API của server/client đang dùng** hỗ trợ external version hoặc CAS bằng seqNo/primaryTerm theo quy tắc nào, kết hợp source tombstone/ledger lâu hơn cửa sổ dedup.

Ngay cả khi Delete có external version, engine thường chỉ giữ thông tin version của deletion trong một thời gian để xử lý race. Với event đã cũ nhiều ngày/tuần, đừng dựa riêng vào tombstone nội bộ search engine; **source-of-truth revision + durable tombstone/reconciliation** là thiết kế an toàn hơn.

### 11.5. retry_on_conflict không bảo vệ thứ tự nghiệp vụ

Một số Update APIs hỗ trợ `retry_on_conflict` để thử lại khi có optimistic concurrency conflict nội bộ. Đây là công cụ giảm lỗi tranh chấp kỹ thuật, **không biết event revision 20 hay 21 mới hơn**. Nếu script có side effect không idempotent hoặc yêu cầu business guard, retry on conflict có thể làm ứng dụng xử lý nhiều lần theo kết quả không mong muốn.

**Quy tắc:** Chọn một trong các chiến lược nhất quán trên đường ghi (CAS, external revision, per-key serialized consumer, snapshot refresh), rồi kiểm thử đồng thời và reindex. Không trộn các thao tác có guard và blind writes trên cùng document.

## 12. Near-real-time: write ACK khác search visibility

### 12.1. Refresh không phải flush và không phải snapshot backup

Elasticsearch/OpenSearch thường tổ chức tìm kiếm qua Lucene segments và refresh. Một timeline:

```text
T1  Java gọi index() cho p-42.
T2  Server trả ACK / IndexResponse.
T3  Java gọi realtime GET by ID: có thể thấy document mới.
T4  Java gọi SEARCH theo title: có thể chưa thấy p-42.
T5  Index refresh diễn ra.
T6  SEARCH theo title có thể thấy p-42.
```

Đây là mô hình khái niệm; timing tùy index settings, refresh policy, replicas và engine version. **Refresh** làm những thay đổi đủ điều kiện xuất hiện trong search snapshot mới; **flush**, **translog**, commit/checkpoint và **snapshot backup** giải quyết các khía cạnh khác của lưu trữ/độ bền. Không dùng “refresh thành công” như bằng chứng đã backup tài liệu.

### 12.2. Các lựa chọn refresh

Một số write APIs cho phép:

| Chế độ | Ý nghĩa khái niệm | Trade-off |
|---|---|---|
| Mặc định/`false` | Để cơ chế refresh định kỳ của index xử lý | Throughput tốt hơn, search có thể nhìn thấy trễ |
| `wait_for` | Chờ đến khi refresh phù hợp làm thay đổi khả kiến | Tăng latency/refresh listener pressure, không ép refresh mỗi request theo cách đơn giản |
| `true` | Yêu cầu refresh ngay các shard liên quan | Tốn tài nguyên; không đặt làm default cho mọi write |

Java minh họa trên Elasticsearch API Client:

```java
import co.elastic.clients.elasticsearch._types.Refresh;

client.index(i -> i
    .index("products-write")
    .id(documentId)
    .document(product)
    .refresh(Refresh.WaitFor));
```

Đây là lựa chọn **theo flow**, ví dụ màn hình admin “lưu rồi tìm được ngay”. Không đặt `Refresh.True` cho 50.000 writes/s chỉ vì tests thiếu bước chờ search visibility.

### 12.3. Với workflow “write rồi search” cần hợp đồng nhất quán

Các cách tùy nghiệp vụ:

1. **Đọc trực tiếp nguồn theo ID** trong trang xác nhận lưu; search listing có thể chậm một khoảng thời gian.
2. Dùng `refresh=wait_for` cho các thao tác tương tác ít tần suất khi chấp nhận latency.
3. Cho UI biểu diễn trạng thái “đang đồng bộ kết quả tìm kiếm”.
4. Dùng event receipt/sync status để biết projector đã xử lý revision.
5. Nếu bắt buộc **đọc ngay phiên bản mới nhất** để ra quyết định, dùng source-of-truth transaction/read, không coi search index là guard duy nhất.

Ngay cả `wait_for` trên write của một document **không tạo snapshot transaction xuyên nhiều indices, shards hay hệ MongoDB/Redis/Cassandra/Neo4j**.

### 12.4. Mức thành công của một request phải được mô tả rõ

Trong log/metric:

```text
SOURCE_COMMITTED
OUTBOX_EVENT_PUBLISHED
SEARCH_WRITE_ACKED
SEARCH_REFRESH_VISIBLE
READER_RECONCILED
```

Đây là **những trạng thái khác nhau**, không nên gom thành một nhãn `SUCCESS` mơ hồ. Nếu source đã commit nhưng Elasticsearch bị unavailable, user có thể tiếp tục sử dụng nguồn có thẩm quyền trong khi search projection đang lag; queue/outbox sẽ phát lại.

## 13. Routing, aliases và target index: ghi đúng nơi mới là đúng

### 13.1. Routing không chỉ là một tùy chọn tối ưu

Elasticsearch/OpenSearch thường định tuyến một document tới shard bằng hash của `_id` khi dùng default routing, hoặc giá trị `routing` được truyền nếu có. Nếu tạo:

```text
INDEX _id = t-7:p-42, routing=t-7
```

thì những thao tác GET/UPDATE/DELETE với ID này cần dùng **routing tương ứng** khi index/query yêu cầu. Nếu Java quên routing lúc xóa hoặc thay:

- Request có thể tìm nhầm shard và trả not-found.
- Một lần index với routing khác có thể tạo logical duplicate document ID trên shard khác trong các điều kiện engine cho phép.
- Search theo tenant vẫn có thể thấy bản cũ và mới, làm kết quả không nhất quán.

Đừng tự đặt routing theo tenant nếu tenant có traffic cực nóng: tập trung tất cả tenant vào một shard có thể làm vấn đề **hot partition** nghiêm trọng hơn. Cân nhắc workload, số shards, query isolation và khả năng split/routing trước khi chọn custom routing.

### 13.2. Ví dụ Java dùng routing thống nhất

```java
String routing = product.tenantId();
String id = SearchIdentity.productId(
    product.tenantId(), product.productId());

client.index(i -> i
    .index("products-write")
    .id(id)
    .routing(routing)
    .document(product));

client.delete(d -> d
    .index("products-write")
    .id(id)
    .routing(routing));
```

Hai thao tác phải dùng **cùng routing scheme**. Khi đổi routing scheme, cần migrate/reindex thay vì đổi mã tính routing tại Java rồi để dữ liệu cũ trên shards khác.

### 13.3. Read alias và write alias có nhiệm vụ khác nhau

Ví dụ:

```text
products-read  -> products-v2
products-write -> products-v2  (one write target)

Trong lúc migration:
products-read  -> products-v1
products-write -> products-v2
```

Nếu read alias vẫn ở v1 và write alias đã sang v2, Java ghi thành công nhưng người dùng tìm ở read alias có thể chưa thấy. Đây không phải lỗi refresh: **đường đọc và đường ghi đang ở hai index khác nhau** theo kế hoạch migration.

Một chiến lược switch an toàn cần xử lý:

1. Dữ liệu backfill đã được index vào v2 chưa?
2. Những updates xảy ra **trong lúc** backfill có được replay vào v2 không?
3. Có writers đang gửi tới v1 sau khi alias switch không?
4. Alias transaction/switch được thực hiện atomically theo tính năng engine không?
5. Có cần dual-write tạm thời hoặc change stream catch-up với revision guards không?
6. Đọc theo tenant/query có tương thích mapping mới không?

Alias switch có thể nhanh, nhưng **tính đúng dữ liệu của toàn quy trình không tự xuất hiện từ alias atomicity**.

### 13.4. Rollover/data streams không giống mutable product index

Search engines hỗ trợ lifecycle/index templates/data streams cho log/time-series. Một data stream chủ yếu hướng tới **append/create events**, trong khi Product thường được **update/delete theo ID**.

Không chỉ đưa `products-write` sang một data stream và giả định mọi Update/Delete by ID hoạt động y hệt index alias mutable. Với backing indices hoặc rollover, việc tìm đúng concrete target có thể phức tạp; cần chọn design theo bản chất dữ liệu:

| Dữ liệu | Mô hình đáng cân nhắc |
|---|---|
| Product catalog thay đổi title/price/status | Mutable index + read/write aliases |
| Audit/log events append theo thời gian | Data stream/time-based indices với lifecycle |
| User profile search | Mutable document keyed by global business ID |
| Event replayable read model | Rebuildable index với snapshot + change catch-up |

### 13.5. Index/alias permissions là một phần của bảo mật

Nên hạn chế writer role chỉ có quyền tạo/sửa/xóa các indices/aliases được phân công; reader role chỉ có quyền search cần thiết. Không đặt credentials superuser trong Java app chỉ vì Bulk/DeleteByQuery dễ hơn. Những admin operations như xóa index, switch alias, thay mapping phải có quy trình vận hành và audit.

## 14. Bulk API: nhiều operations nhưng kết quả phải được kiểm tra từng item

### 14.1. Bulk là tối ưu throughput, không phải transaction

Bulk API cho phép gửi một lô `index/create/update/delete` operations trong một HTTP request để giảm overhead từng request và tận dụng ingestion pipeline. Nhưng:

- **Không bảo đảm atomic all-or-nothing** cho cả lô.
- Có thể 999 operations thành công và một operation thất bại.
- Request cấp cao trả response HTTP thành công nhưng `errors=true` trong BulkResponse.
- Mỗi operation vẫn được thực hiện trên shard/index phù hợp, phát sinh indexing work.
- Một lỗi mapping trên một document không nhất thiết khiến mọi document khác bị rollback.

Ví dụ:

```text
Bulk request:
  1. INDEX Product p-1 -> status 201, created
  2. INDEX Product p-2 -> status 200, updated
  3. CREATE Product p-3 -> status 409, version_conflict
  4. INDEX Product p-4 -> status 429, rejected
  5. DELETE Product p-5 -> status 200, deleted

BulkResponse.errors = true
```

**Không được** chỉ kiểm tra HTTP 200 rồi checkpoint toàn bộ 5 logical operations là thành công.

### 14.2. Tạo BulkRequest bằng Elasticsearch Java API Client

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import java.util.List;

final class ProductBulkIndexer {
    private final ElasticsearchClient client;
    private final String writeAlias;

    ProductBulkIndexer(ElasticsearchClient client, String writeAlias) {
        this.client = client;
        this.writeAlias = writeAlias;
    }

    BulkResponse indexMany(List<ProductSearchDocument> batch)
            throws Exception {
        if (batch.isEmpty() || batch.size() > 500) {
            throw new IllegalArgumentException("Require 1..500 docs");
        }

        BulkRequest.Builder bulk = new BulkRequest.Builder();
        for (ProductSearchDocument doc : batch) {
            String id = SearchIdentity.productId(
                doc.tenantId(), doc.productId());
            bulk.operations(op -> op.index(i -> i
                .index(writeAlias)
                .id(id)
                .document(doc)));
        }

        BulkResponse response = client.bulk(bulk.build());
        if (response.errors()) {
            for (BulkResponseItem item : response.items()) {
                if (item.error() != null) {
                    // Không log full document hoặc PII.
                    recordFailure(item.id(), item.status(),
                                  item.error().reason());
                }
            }
        }
        return response;
    }

    private void recordFailure(
            String id, int status, String reason) {
        // Thực tế: lưu outcome an toàn theo operation ID.
    }
}
```

**Giới hạn 500 documents là quy tắc của ví dụ**, không phải mức chuẩn Elasticsearch. Khi xây hệ thật phải giới hạn **cả số operations lẫn tổng request bytes**, nhất là document có trường text lớn. Có thể benchmark mức 100–1.000 actions và ngân sách vài MB mỗi batch, nhưng chỉ kết luận sau khi đo workload/cluster thực tế.

### 14.3. Retry chính xác từng operation

Giả sử item `p-4` lỗi 429 do shard hoặc write thread pool bị quá tải, còn `p-3` lỗi 409 vì create conflict:

- Với **429/503 overload tạm thời**, đưa operation thất bại vào retry queue có backoff/jitter, deadline và giới hạn attempts **nếu đảm bảo idempotent/guard**.
- Với **409 conflict**, xác định liệu một revision cũ cần bỏ qua, một duplicate request đã được áp dụng, hay một concurrency conflict cần đọc lại nguồn; không retry mù.
- Với **400 mapper_parsing_exception**, sửa dữ liệu/mapping; retry nguyên payload thường vô ích.
- Với **404 update missing**, xác định cần delay event/fetch snapshot/upsert có chủ đích, không tự tạo document thiếu schema.
- Với **401/403**, sửa credential/permissions, không retry hàng nghìn lần.

Luôn liên kết BulkResponseItem với **operation source** bằng ID và vị trí. BulkResponse items thường phản ánh thứ tự operations, nhưng không nên trông vào `id` là duy nhất nếu một lô có nhiều operations trên cùng document. Với batch có nhiều updates cùng ID, có thể cần stable operation ID/sequence riêng hoặc ngăn các operations đó vào cùng lô.

### 14.4. Lỗi toàn request có outcome chưa rõ

Tình huống:

```text
Java gửi Bulk #42 gồm 200 docs.
Server xử lý 190 docs.
Connection reset trước khi Java nhận response.
Java không có BulkResponse để biết 190 docs nào đã áp dụng.
```

Kết quả **không phải chắc chắn “0 docs đã ghi”**. Để retry an toàn:

1. Giữ business IDs và document revision ổn định.
2. Dùng snapshot/full document và version guard khi có thể.
3. Đối chiếu trạng thái cụ thể khi cần, hoặc replay từ nguồn có thẩm quyền.
4. Tránh update script không idempotent như cộng counter nếu chỉ có at-least-once delivery.
5. Ghi offset/checkpoint chỉ khi các operations có recovery path bền vững.

Một Bulk write có thể được ACK ở vài shards và chưa ở shards khác; **Bulk không cung cấp transaction commit xuyên shards**.

### 14.5. BulkIngester và bounded concurrency

Elasticsearch Java API Client có các helper cho bulk ingestion ở các versions thích hợp, chẳng hạn `BulkIngester`, cung cấp cơ chế tích lũy operations, flush theo số operations/kích thước/interval và quản lý in-flight requests. Nhưng dùng helper **không miễn**:

- Thu thập lỗi từng item trong callback/listener.
- Chốt source offset sau khi có kết quả hoặc durable retry queue.
- Giới hạn memory và số lô đang chờ.
- Theo dõi retries, rejected writes, thread pool, CPU/heap và refresh/merge pressure.
- Bảo vệ đúng version/routing khi replay.

Nếu ingest thường xuyên, nên thiết kế producer như:

```mermaid
flowchart TD
    A[Outbox / CDC / event source] --> B[Validate and map search document]
    B --> C[Bounded queue]
    C --> D[Bulk batches: size and byte budget]
    D --> E[Elasticsearch / OpenSearch]
    E --> F{Per-item result}
    F -->|Success or recognized stale| G[Advance recoverable checkpoint]
    F -->|Retryable and idempotent| H[Backoff + retry queue]
    F -->|Permanent mapping/data error| I[DLQ + alert + repair]
    H --> D
```

Các lệnh create/index/delete có idempotency semantics khác nhau: **đừng dùng một retry policy chung cho tất cả**.

### 14.6. Không refresh từng lô trừ khi có yêu cầu

Một import 10 triệu documents mà sau mỗi 100 docs đều ép `refresh=true` có thể tạo nhiều segments nhỏ và tăng merge/search overhead. Với bulk/reindex job, thường để refresh policy phù hợp, có thể tạm điều chỉnh setting theo runbook và **khôi phục cấu hình ban đầu** sau import. Cân nhắc replica/durability trước khi thay bất kỳ setting production nào.

Không thay refresh interval, replica count hay merge policy trên production chỉ vì một benchmark đơn giản cho thấy tốc độ ingest cao hơn; phải có đánh giá consistency, resiliency và query latency.

## 15. Phân loại lỗi Java client và chính sách retry

### 15.1. Bảng xử lý theo tín hiệu

| Tín hiệu | Ví dụ | Hướng xử lý |
|---|---|---|
| `created/updated/deleted` | Write item thành công | Record result, cập nhật checkpoint theo quy trình |
| `noop` | Partial update không có thay đổi | Có thể coi đồng bộ xong nếu revision/payload đúng |
| `not_found`/404 | Update/delete target không tồn tại | Phân biệt delete idempotent, update cần full snapshot |
| 409 version conflict | Create trùng hoặc CAS/external revision không đạt | Xác định stale event/duplicate/race; không blind retry |
| 400 mapping/parse error | Field price là String thay vì long | Sửa producer/schema; DLQ, không retry liên tục |
| 429 rejected/throttled | Write thread pool/cluster overload | Giảm concurrency, backoff+jitter, retry có guard |
| 503 hoặc lỗi hạ tầng tạm thời | Shard unavailable/cluster stressed | Quan sát health, limited retry và recovery |
| Connection timeout/reset | Response chưa đến | **Unknown outcome**; đối chiếu/replay idempotent |
| 401/403 | Credential/permission lỗi | Sửa auth/ACL, không retry mù |
| Alias/index không tồn tại | Đích ghi sai hoặc migration chưa sẵn sàng | Sửa config/migration, không tạo index lung tung |

Các status/reason có thể khác theo engine/version; kiểm tra **exception và response error structure** do client đang dùng cung cấp. Không parse đơn thuần message text rồi suy loại lỗi.

### 15.2. Ví dụ ranh giới exception trong Java

```java
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import java.io.IOException;

try {
    client.index(i -> i
        .index(writeAlias)
        .id(documentId)
        .document(product));
} catch (ElasticsearchException serverError) {
    // Server response có status và error type/reason.
    // Phân loại conflict, bad mapping, overload, authorization.
    // Xem API lỗi của client version đã pin; không retry tất cả.
    throw serverError;
} catch (IOException transportError) {
    // Network/transport: có thể write đã được server áp dụng.
    // Chỉ replay an toàn theo business ID + revision/receipt.
    throw transportError;
}
```

Đây là khung xử lý, không phải một implementation retry hoàn chỉnh. Với client/transport version khác, các exception classes và cơ chế retry nội bộ cần được kiểm tra. Quan trọng nhất là **không đổi business identity/payload khi retry một logical operation**.

### 15.3. Exponential backoff có jitter và ngân sách

Một lịch retry minh họa:

```text
Attempt 1: ngay sau lỗi retryable
Attempt 2: random delay 0..100 ms
Attempt 3: random delay 0..200 ms
Attempt 4: random delay 0..400 ms
Attempt 5: random delay 0..800 ms
Stop nếu đã vượt deadline/attempt budget; chuyển sang durable queue.
```

Đây **không phải cấu hình khuyến nghị cho mọi cluster**. Độ trễ, số lô song song, SLA và kích thước queue cần đo. Nếu 10.000 producers cùng retry ngay sau sự cố, backoff không jitter dễ tạo **thundering herd**, trong khi retry không có giới hạn có thể khuếch đại sự cố.

### 15.4. Retry error phải giữ cả dữ liệu để sửa

Một DLQ record nên đủ để điều tra:

```json
{
  "operationId": "product-t7-p42-rev21",
  "sourceCollection": "products",
  "businessId": "t-7/p-42",
  "revision": 21,
  "operation": "INDEX",
  "attempts": 5,
  "errorClass": "MAPPING_CONFLICT",
  "firstSeenAt": "2026-11-29T11:00:00Z"
}
```

Ví dụ không cố chứa full product PII trong DLQ. Với payload cần replay, lưu reference an toàn tới nguồn/secured object hoặc encrypted payload có retention và quyền hạn phù hợp. DLQ phải có công cụ sửa rồi replay với **cùng semantic identity/revision**, không replay mù mọi lỗi permanent.

## 16. Đồng bộ database nguồn với kho tìm kiếm: đừng dual-write mù

### 16.1. Vấn đề dual-write trực tiếp

Giả sử Java service:

```java
mongoTemplate.save(product);
elasticClient.index(/* index product */);
```

Nếu MongoDB commit thành công nhưng Elasticsearch lỗi/timeout, có thể chỉ database nguồn chứa phiên bản mới. Nếu đảo hai lệnh, search có thể hiển thị sản phẩm chưa được commit ở nguồn. Một method Java chứa hai dòng gọi API **không có atomic transaction giữa MongoDB và Elasticsearch**.

Ngay cả khi MongoDB hỗ trợ transaction nội bộ và Elasticsearch xác nhận write, **không có commit coordinator chung** chỉ bởi vì cả hai được gọi trong một Spring `@Transactional`. Cần thiết kế eventual consistency và khôi phục.

### 16.2. Mô hình outbox/CDC

```mermaid
flowchart LR
    A[Product API] --> B[MongoDB transaction]
    B --> C[Product + Outbox event]
    C --> D[Relay / Change Stream / Broker]
    D --> E[Java Search Projector]
    E --> F[Validate + Stable _id + Revision guard]
    F --> G[(Search Index)]
    E --> H[Retry queue / DLQ]
```

Một quy trình:

1. API cập nhật Product trong nguồn có thẩm quyền.
2. Cùng **transaction nguồn** khi topology hỗ trợ, ghi outbox event `ProductChanged` với event ID và revision.
3. Relay đọc outbox rồi phát tới broker/queue (có thể redeliver).
4. Java projector chuyển event thành search document snapshot hoặc fetch snapshot mới nhất.
5. Index theo deterministic ID, có guard version/ordering phù hợp.
6. Chỉ checkpoint event sau khi xác nhận write hoặc đã ghi retry task bền vững.
7. DLQ + reconciliation giúp sửa lỗi mapping, index outage hoặc thiếu event.

**Outbox không bảo đảm exactly-once delivery cho mọi consumer**; nó chủ yếu giúp không mất lời hứa phát event sau transaction nguồn. Consumers vẫn phải có idempotency/revision handling.

### 16.3. Event contract tối thiểu

```json
{
  "eventId": "evt-91",
  "aggregateType": "PRODUCT",
  "tenantId": "t-7",
  "aggregateId": "p-42",
  "revision": 21,
  "operation": "UPSERT",
  "occurredAt": "2026-11-29T10:00:00Z",
  "schemaVersion": 2
}
```

Event này chỉ mô tả business identity, revision và operation. Projector có thể:

- Chứa snapshot đầy đủ trong event (tăng size, nhưng dễ replay).
- Chỉ chứa reference rồi đọc trạng thái mới nhất từ MongoDB (giảm lỗi out-of-order, nhưng tăng source reads và xử lý delete).
- Chứa delta có đủ ordering guarantees (phức tạp khi thiếu event hoặc replay).

**Đừng trộn các chiến lược tùy tiện**: nếu handler A áp delta từ event cũ, handler B fetch snapshot mới, còn handler C blind index từ cache, search state không có một quy tắc nhất quán.

### 16.4. Biểu diễn revision trong projection

Một contract gợi ý:

```text
aggregateKey = (tenantId, productId)
sourceRevision = monotonic long within aggregate
searchId = stableEncoding(aggregateKey)
payload = complete snapshot from that revision
deleteEvent = source tombstone with strictly newer revision
```

Nếu projector dùng external versioning, revision phải được sử dụng nhất quán ở **mọi đường ghi**, không chỉ với Index. Nếu chỉ có seqNo/primaryTerm trong search, projector cần read–CAS–retry/re-fetch và xử lý alias switch. Nếu sử dụng stream partition ordering, nên định tuyến messages theo **aggregate key**, nhưng một lần reprocess/rebuild vẫn cần guard vì broker order không phải contract version vĩnh viễn.

### 16.5. Sự kiện đến sai thứ tự

```text
Source:
  r20 -> title updated
  r21 -> price updated
  r22 -> product deleted

Delivery:
  r22 -> r20 -> r21
```

Kết quả mong muốn: **search không hiển thị product đã xóa**, bất kể delivery order. Một số hướng:

- Duy trì source tombstone r22 đủ lâu, dùng revision guard cho mọi event.
- Khi nhận r20/r21, fetch source current state và thấy deleted r22 → không resurrect.
- Trong quá trình reindex, read source snapshot và replay change stream từ checkpoint phù hợp.
- Với hard delete, có operation ledger/tombstone ở nguồn để bảo vệ khỏi event cực cũ sau window version GC của search store.

Chỉ dùng `_id` ổn định và `IndexResponse.result()` không đủ chứng minh tài liệu là bản mới nhất.

### 16.6. Khi search index bị mất hoặc cần xây lại

**Rebuild** nên có một nguồn có thẩm quyền và bước catch-up thay đổi:

```text
T0  Chốt schema/mapping mới cho products-v2.
T1  Ghi nhận mốc/offset thay đổi bắt đầu.
T2  Backfill snapshot có phiên bản từ nguồn.
T3  Replay những thay đổi xảy ra trong lúc backfill.
T4  Đảm bảo projector đã bắt kịp cutoff được định nghĩa.
T5  Kiểm thử query, count, visibility, deletion, tenants.
T6  Switch read/write alias theo runbook.
T7  Theo dõi lag; giữ v1 một thời gian để rollback phù hợp.
```

Nếu backfill viết snapshot mới hơn nhưng replay event cũ không có version guard, bước T3 có thể **lùi dữ liệu**. Tương tự, nếu chỉ backfill những Product hiện còn, các documents đã delete từ snapshot cũ phải được xử lý: khi tạo index v2 sạch, không được replay các Create cũ sau Delete mà không có version/ordering.

### 16.7. Search projection khác source of truth

| Nhu cầu | Nguồn đáng tin cậy |
|---|---|
| Tìm Product theo keyword, facets, ranking | Search index được đồng bộ |
| Xác nhận giá thanh toán chính thức | Product/Price service hoặc database nguồn |
| Quyết định User có quyền đọc Product nhạy cảm | Authorization source, không chỉ filter search |
| Thống kê events bền vững | Event store/Cassandra khi kiến trúc xác định |
| Cache kết quả phổ biến | Redis với invalidation/revision/TTL |
| Graph quan hệ Product–Topic–User đa hop | Neo4j projection hoặc graph source theo thiết kế |

Search có thể chậm hơn nguồn trong vài giây hoặc lâu hơn khi lỗi. **Định nghĩa lag SLA và hành vi UI** (“đang đồng bộ”, “chưa tìm thấy trong chỉ mục”) thay vì trả 404 từ search rồi xóa nhầm Product nguồn.

## 17. Reindex, alias migration và thay đổi schema an toàn

### 17.1. Mapping không giống schema migration trong RDBMS

Một field `priceMinor` đã map là `keyword` vì document đầu tiên ghi `"1299000"`; nay cần range sort số:

```text
products-v1: priceMinor keyword -> sort lexicographic sai.
products-v2: priceMinor long    -> sort/range numeric đúng.
```

Không nên chỉ đổi Java type `String` sang `long` và tiếp tục index vào v1. Hãy:

1. Tạo v2 với mapping đúng.
2. Dọn/chuẩn hóa dữ liệu nguồn; kiểm tra giá trị sai type.
3. Backfill/catch-up event revisions.
4. Chạy regression tests cho query/filter/range/sort.
5. Switch alias đúng thời điểm.

### 17.2. Alias switch không thay business correctness

Ví dụ logic:

```text
Before:
  products-read  -> products-v1
  products-write -> products-v1

During:
  backfill products-v2
  replay changes to products-v2

After:
  products-read  -> products-v2
  products-write -> products-v2
```

Operations thay đổi alias có thể được thực hiện trong một request atomic theo chức năng engine, nhưng **không tự khóa nguồn MongoDB hay broker**. Phải xem các writes đang in-flight, queues và những events xảy ra trong lúc switch.

### 17.3. Dual-write chỉ là lựa chọn, không phải mặc định

Ghi đồng thời v1 và v2 trong giai đoạn migration có thể giảm lag nhưng:

- Mỗi logical update cần được áp dụng thành công **ở hai nơi**, có khả năng một bên lỗi.
- Dễ lệch nếu hai mappings/ingest pipelines khác nhau.
- Tăng CPU, disk, write queue và chi phí.
- Có nguy cơ xử lý delete ở v1 nhưng bỏ sót v2.

Nếu áp dụng, phải có operation ID/revision chung, reconcile hai indexes và sunset policy. Thường tốt hơn khi **source events có thể replay bền vững**, thay vì service API tự quản lý dual-write với timeout không xác định.

### 17.4. Quy trình cutover có thể xác minh

Một checklist:

| Điều kiện | Bằng chứng |
|---|---|
| Mapping v2 đúng | Đối chiếu field types, analyzer, pipeline |
| Dữ liệu backfill không thiếu | Count theo tenant, sampling/checksum business keys |
| Revisions mới nhất | So sánh sample với source, lag/offset |
| Deletes được áp dụng | Test tombstone và event đến muộn |
| Query đúng | Full text, filter, sort, highlight/facets cần thiết |
| Write target một nghĩa | Write alias và index permissions đúng |
| Tài nguyên đủ | Shard size, CPU/heap, disk, queue, p95/p99 |
| Có rollback | Giữ v1/snapshot, cách replay ngược theo nguồn |

**Count bằng nhau chưa đủ**: có thể đúng số documents nhưng sai tenant, sai giá, sai analyzer hoặc documents cũ bị hồi sinh. Cần sampling/reconciliation theo business IDs và revision.

## 18. Bảo mật và giới hạn tài nguyên khi ghi/search documents

### 18.1. Bảo vệ tenant từ nguồn đến đích

Với một search index dùng chung cho nhiều tenants, mỗi document phải mang tenant ID chuẩn. Java write path phải:

1. Xác thực caller và lấy tenant từ principal đáng tin cậy.
2. Kiểm tra Product thuộc tenant đó tại nguồn/authorization layer.
3. Tính deterministic `_id` từ tenant + Product identity.
4. Ghi `tenantId` trong `_source` đồng nhất với document ID/routing policy.
5. Query search **luôn có tenant filter** và các access policies phù hợp.
6. Không cho HTTP client tự chọn index, routing, alias, script hoặc tenant khác qua input chưa kiểm soát.

Một API:

```text
DELETE /search/products/{id}?index=all-customer-data
```

không nên cho caller tùy ý chọn target index. Thay vào đó, service quyết định allowed alias theo tenant/role và kiểm tra business ownership trước khi xóa.

### 18.2. Search document chỉ chứa dữ liệu cần tìm

Không đẩy toàn bộ MongoDB Product document vào Elasticsearch chỉ vì API `index(document)` chấp nhận một object JSON. Dữ liệu không nên lập chỉ mục tràn lan:

- Password/hash, access token, session secret.
- Full customer PII nếu search không cần.
- Thông tin thanh toán, định danh nhạy cảm.
- Internal audit fields hoặc dữ liệu chưa được phép công bố.
- Các thuộc tính nested lớn không phục vụ query.

Hãy xây **projection DTO riêng** gồm những fields cần tìm, filter, sort và hiển thị. Trường nào chỉ để hiển thị nhưng không cần lập chỉ mục có thể cấu hình indexing phù hợp trong mapping, tránh tăng kích thước inverted index/doc values không cần thiết.

### 18.3. Query filter khác authorization

`tenantId` filter trong search là lớp bảo vệ cần thiết nhưng không tự chứng minh quyền của caller. Nếu một Product chuyển từ PRIVATE sang PUBLIC hoặc ngược lại, index có thể chưa kịp đồng bộ status mới. Với quyền truy cập nghiêm ngặt:

- Xác thực/ủy quyền tại source hoặc dedicated permission service.
- Nếu search chỉ làm candidate retrieval, kiểm tra lại từng kết quả nhạy cảm trước khi trả.
- Có revocation strategy, không dựa vào refresh delay như thời gian được phép lộ.
- Giới hạn logs/highlights/source fields để không lộ dữ liệu dù ID bị lọc.

### 18.4. Script là bề mặt có rủi ro

Một update script lấy từ HTTP request có thể tiêu tốn CPU hoặc thao tác field ngoài ý muốn. Tốt hơn:

```text
User request: change price to 1199000
-> Domain command validated + authorized
-> Java builds a known UpdateRequest template
-> Bind price/revision as parameters
-> Server executes controlled script or full snapshot update
```

Không thực thi Painless source do user nhập, cũng không cho phép tự chỉ định target index hay bulk operation type khi user không có quyền. Giới hạn script usage, request size và write throughput.

### 18.5. Xóa dữ liệu theo chính sách riêng tư

Hard-delete trong search index không đồng nghĩa document đã biến mất khỏi:

- MongoDB/source of truth.
- Redis cache/search-result cache.
- Cassandra audit/event store.
- Neo4j graph projection.
- Snapshots/backups, replicas và hệ thống log.

Khi có yêu cầu xóa dữ liệu, cần workflow bao trùm **nguồn, projections, caches, event retention và backups theo chính sách**. Soft delete có thể không phù hợp nếu yêu cầu xóa nội dung nhạy cảm. Phải ghi nhận việc hoàn tất theo phạm vi và điều kiện pháp lý/tuân thủ áp dụng; không hứa xóa mọi bản sao ngay lập tức chỉ vì DeleteResponse có `deleted`.

## 19. Vận hành: đo indexing throughput, lỗi và độ trễ đồng bộ

### 19.1. Các metrics cần có

| Nhóm | Metric hoặc câu hỏi |
|---|---|
| Ingest throughput | Logical documents/s theo create, replace, update, delete |
| Bulk outcomes | Successful items, failed items phân theo code/reason, batch bytes |
| Queue health | In-flight batches, pending queue, retry queue, DLQ age |
| NRT lag | Thời gian từ source commit đến search-visible |
| Source lag | Outbox/CDC offset và tuổi event chưa xử lý |
| Concurrency conflicts | 409 do create/CAS/external version; tỉ lệ stale events |
| Cluster write pressure | CPU/heap/GC, indexing latency, write thread pool rejections |
| Lucene segments/merge | Segment count, merge pressure, refresh frequency |
| Disk/storage | Index size, free disk, shard allocation và watermark health |
| Search latency | p50/p95/p99 query latency khi ingestion đồng thời |
| Data correctness | Count/checksum by tenant, missing/stale/duplicate documents |
| Security | Unauthorized write/delete attempts, schema errors, oversized payloads |

**Đừng chỉ xem index requests/s**. Một Bulk request có 500 documents khác 500 single requests; cần đo **logical documents indexed/s** và **từng operation outcome**.

### 19.2. Runbook khi indexing bị chậm hoặc 429

1. Xác định **resource** (index/alias/concrete shard/cluster), operation, thời điểm, status/reason.
2. Kiểm tra disk/cluster health, shard allocation, node CPU/heap/GC và write thread pools.
3. Phân tích batch bytes, số operations, độ lớn documents và analyzer/pipeline cost.
4. Xem refresh interval/merge pressure, số shards và indexing/search workload cạnh tranh.
5. Giảm concurrency/producer rate khi cần, áp backpressure và capped retries.
6. Phân biệt 429 với 400 mapping error hoặc 409 conflict; không retry mọi lỗi như nhau.
7. Kiểm tra pipeline/alias target có bị đổi trong rollout không.
8. Sau khi ổn định, replay DLQ và reconcile source revisions.
9. Theo dõi p99 search, nguồn lag, error rate và số documents sai trước khi tuyên bố phục hồi.

Không tăng số primary shards hoặc bật thêm heap một cách mù quáng; indexing bottleneck có thể do pipelines, analyzers, hot routing, disk I/O hoặc số shards quá nhiều.

### 19.3. Runbook khi user đã lưu nhưng search không thấy

```text
Q1: Source MongoDB đã commit chưa?
Q2: Outbox event đã được publish/processed chưa?
Q3: Search write đã ACK hay vào DLQ?
Q4: Đã refresh chưa? Search GET by ID và Search API khác gì?
Q5: Read alias và write alias cùng target không?
Q6: Query có đúng tenant/category/deleted filter không?
Q7: Document mapping có index field title đúng analyzer không?
Q8: Query search đúng index/routing/version không?
```

Đừng vội gọi `indices.refresh` trên toàn cluster. Có thể dữ liệu chưa được write hoặc write nhầm alias, refresh không giải quyết được. Cũng không backfill toàn bộ index mỗi khi một item không thấy.

### 19.4. Runbook khi Product bị xóa rồi xuất hiện lại

Hướng điều tra:

1. Tìm source revision mới nhất và delete/tombstone event.
2. So event delivery order và retry history.
3. Kiểm tra đường write nào còn gọi blind `Index` không có version guard.
4. Kiểm tra external version/tombstone window và reindex/alias cutover.
5. Kiểm tra item có ID/routing khác khiến xuất hiện duplicate không.
6. Khi sửa, reconstruct đúng snapshot/tombstone từ nguồn có thẩm quyền.
7. Viết regression test `delete rev22 → update rev21 delayed`.

Khi có nhiều Java services cùng ghi search index, **một** service quên version guard có thể phá bảo vệ của các services còn lại. Cần có **single writer/projector ownership** hoặc contract chung được kiểm chứng.

### 19.5. Capacity planning cho indexing

Ước lượng:

```text
documents/day         = 8,000,000
avg source bytes       = 1,200
source bytes/day       = 9.6 GB (chưa tính indexing overhead)
indexing burst factor  = 4x
retention              = theo business policy
```

Index size thực có thể lớn hoặc nhỏ hơn raw JSON tùy mappings, analyzers, doc values, stored fields, compression, replicas và segment merges. Không nhân raw bytes với một hệ số cố định rồi coi là bill dự toán chắc chắn.

Nếu có rebuild index v2 song song v1, cần headroom disk **cho cả hai indices**, merge/refresh workload, replicas/snapshots và traffic search. Thiếu disk trong lúc reindex có thể khiến cluster write-block hoặc health xuống cấp, không chỉ làm job chậm.

## 20. Kiểm thử: từ Java response đến document thực sự có thể tìm thấy

Test unit thuần bằng mock client có thể xác minh Java xây request đúng, nhưng **không chứng minh** analyzer, mapping, refresh, routing hay version conflict hoạt động như dự kiến. Nên có một search engine test instance tương thích với client/version của dự án.

### 20.1. Ma trận chức năng

| Trường hợp | Thiết lập | Assertion |
|---|---|---|
| Create mới | Index chưa có ID `t-7/p-42` | Document được tạo với _id ổn định |
| Create trùng | Gửi create cùng ID lần hai | Phát sinh conflict; không overwrite |
| Index replace | Document cũ có `tags`, snapshot mới bỏ `tags` | Field cũ không còn khi replace đúng semantics |
| Partial update | Chỉ sửa `priceMinor` | `title/categoryId` cũ vẫn giữ |
| Update missing | ID chưa tồn tại | Not-found trừ khi upsert được thiết kế |
| Upsert missing bằng partial doc | Chỉ có giá, không có identity/title | Test bắt lỗi data contract, không tạo sản phẩm mồ côi |
| Delete existing | Xóa theo _id | Document không còn sau điều kiện visibility thích hợp |
| Delete missing | Gửi lại delete cùng ID | API/domain xử lý not-found theo policy |
| Write then search | Ngay sau ACK, trước refresh | Không hứa search lập tức thấy write |
| Write refresh=wait_for | Thao tác ít tần suất, test phù hợp | Search quan sát được theo semantics refresh |
| Wrong routing | Index có routing nhưng get/delete thiếu routing | Test phát hiện not-found/duplicate khả dĩ |
| Source revision 21 rồi 20 | Index có version guard | Revision 20 không ghi đè revision 21 |
| Delete revision 22 rồi update 21 | Late event | Không resurrect Product |
| Two concurrent writers | Cùng _id và seqNo/term cũ | Một write CAS thành công, writer stale conflict |
| Bulk lỗi mapping | Một document sai type | Item đó lỗi, item khác có thể thành công |
| Bulk bị overload | Item có 429 | Retry đúng item có thể retry, backoff |
| Reindex v1→v2 | Có updates trong lúc backfill | v2 đúng latest revision sau catch-up |
| Multi-tenant | Cùng productId ở hai tenants | _id/authorization không trộn dữ liệu |
| Index alias sai | Read alias v1, write alias v2 | Test phát hiện nguyên nhân không thấy |

### 20.2. Một integration test khung với JUnit 5

Ví dụ dưới dùng một fixture tạo Elasticsearch test instance/index với mapping đã định nghĩa. Mục tiêu minh họa **assert cả GET lẫn search visibility**:

```java
import static org.junit.jupiter.api.Assertions.*;
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.GetResponse;
import org.junit.jupiter.api.Test;

class SearchDocumentIntegrationTest {
    private final ElasticsearchClient client;
    private final String indexName;

    // Fixture/test framework sẽ tạo client, index và mapping.
    SearchDocumentIntegrationTest(
            ElasticsearchClient client, String indexName) {
        this.client = client;
        this.indexName = indexName;
    }

    @Test
    void replaceAndReadBackByStableId() throws Exception {
        String id = SearchIdentity.productId(
            "test-tenant", "p-42");
        ProductSearchDocument doc = new ProductSearchDocument(
            "test-tenant", "p-42", "Bàn phím cơ",
            "keyboards", 1199000L,
            "2026-11-29T10:00:00Z", 1L, false);

        client.index(i -> i.index(indexName).id(id).document(doc));
        GetResponse<ProductSearchDocument> stored = client.get(
            g -> g.index(indexName).id(id),
            ProductSearchDocument.class);

        assertTrue(stored.found());
        assertEquals("Bàn phím cơ", stored.source().title());
        assertEquals(1199000L, stored.source().priceMinor());
    }
}
```

Đây là **khung bài học**, không phải một JUnit test class tự chạy ngay: constructor có tham số cần fixture/JUnit extension hoặc test framework injection. Trong dự án thật có thể khởi tạo client và index qua `@BeforeEach`/`@BeforeAll` hoặc Testcontainers hỗ trợ version tương thích; test teardown phải xóa đúng **index test**, không chạm dữ liệu production.

### 20.3. Test create/replace/update/delete trong đúng thứ tự

Một test kịch bản nên:

1. Tạo Product với `op_type=create`, verify Created/GET.
2. Gửi create lần hai, verify conflict, không thay source cũ.
3. Replace bằng snapshot mới, verify fields bị bỏ trong snapshot được xử lý đúng.
4. Partial update giá, verify những fields khác còn nguyên.
5. Hard delete theo ID, verify GET not found.
6. Thử Search API sau refresh/wait-for phù hợp, không dùng sleep ngẫu nhiên để “che” eventual visibility.
7. Gửi lại Delete, xác minh domain coi not-found thành “đã đạt trạng thái đích” hay lỗi theo contract.
8. Replay một event cũ với revision thấp và verify không resurrect.

Nếu test chỉ kiểm tra `IndexResponse.result()==CREATED`, nó chưa chứng minh analyzer index đúng, field kiểu `long`, alias đúng hoặc search thấy document.

### 20.4. Test refresh có chủ đích

Để không flaky:

- Trong test có thể dùng `refresh=wait_for` trên write cần search visibility hoặc chủ động refresh test index theo một điểm đồng bộ rõ.
- Không kiểm chứng NRT bằng cách luôn `Thread.sleep(100)`: 100 ms không phải SLA.
- Test **real-time GET** và **Search API** riêng vì hai API có visibility khác.
- Không giả định mọi shard/replica/cluster state thay đổi cùng thời điểm trên môi trường phân tán.

Trong production, đừng áp thói quen test `refresh=true` lên mọi operation vì làm tăng chi phí merge/refresh.

### 20.5. Test mapping và analyzer bằng kết quả tìm kiếm

Với sản phẩm “Bàn phím cơ không dây”:

1. Index vào test index với analyzer đã chốt.
2. Search theo từ `bàn`, `phím`, cụm từ hoặc normalized variant theo yêu cầu.
3. Kiểm tra `tenantId` keyword filter và `categoryId` exact match.
4. Sắp xếp theo `priceMinor` dạng số; không nhầm thứ tự String.
5. Verify field `title.raw` cho sort exact khi mapping có.
6. Thử document có tiếng Việt dấu/không dấu theo contract; nếu yêu cầu search không dấu, cần analyzer/normalizer thích hợp thay vì giả định standard analyzer xử lý sẵn.
7. Thử update title rồi search lại sau refresh, không chỉ kiểm tra GET source.

Relevance test thường nên kiểm tra **tập kết quả và score/order trong giới hạn hợp đồng**; không hardcode toàn bộ score floating-point khi analyzer/engine version có thể thay đổi.

### 20.6. Test concurrency và lỗi mạng

```text
T1  GET p-42 seqNo=11 primaryTerm=3.
T2  GET p-42 seqNo=11 primaryTerm=3.
T3  Writer A INDEX with if_seq_no=11/if_primary_term=3.
T4  Writer B INDEX with same tokens -> conflict.
```

Test phải verify một writer stale **không silently ghi đè**. Tiếp tục:

```text
T1  Java gửi INDEX revision=22.
T2  Server có thể commit write.
T3  Proxy ngắt kết nối trước response.
T4  Consumer retry cùng _id và revision.
```

Xác minh **không tạo duplicate identity** và không cho event revision 21 ghi lùi. Khi retry cùng external revision bị conflict, logic phải biết đó có thể là **đã áp dụng** và đối chiếu dữ liệu, không lập tức tăng revision để ép thành công.

### 20.7. Benchmark Bulk có phân bố key thực

Tạo ít nhất ba workloads:

| Workload | Mô tả | Điều cần đo |
|---|---|---|
| Uniform | 1 triệu Products khác IDs, size tương đối đều | Throughput, index size, segment merge |
| Skewed | Một tenant/nhóm category nóng, nhiều updates một document | Routing, conflicts, shard hot |
| Mixed | 60% index, 25% update, 10% delete, 5% create | p99, version conflicts, tombstones, bulk item errors |

Với mỗi workload, so sánh batch sizes và concurrency theo ngân sách bytes. Đo:

- Successful logical operations/s, không chỉ HTTP requests/s.
- Bulk item error rate phân theo mapping/409/429/503.
- Indexing pressure, CPU/heap/GC, disk, segments/merges.
- Search p95/p99 khi ghi đồng thời.
- Source→search visibility lag, queue age và DLQ.
- Tính đúng sau retries/out-of-order, không chỉ tốc độ cực đại.

Đừng chạy test chaos hoặc bulk tối đa lên production không có hạn mức; dùng staging/test có dữ liệu đại diện và bảo đảm chi phí/tài nguyên được kiểm soát.

### 20.8. Mock client không đủ

Mock `ElasticsearchClient` có thể xác minh Java dựng đúng `IndexRequest`/`UpdateRequest`/`DeleteRequest`, nhưng không test:

- Mapping, analyzer, keyword/text và date parsing.
- Routing/shard behavior.
- NRT refresh/visibility.
- 409 optimistic concurrency trên server.
- Partial Bulk item failures.
- Alias cutover và reindex catch-up.

Cần ít nhất một integration test qua **search engine thật đúng version**, có schema fixture và assertions trực tiếp trên indexed documents.

## 21. OpenSearch Java Client và SolrJ: chọn công cụ tương ứng

Phần Java trước tập trung vào Elasticsearch 8.x để giải thích đủ chiều sâu. Với OpenSearch hoặc Solr, logic nghiệp vụ **stable ID, source revision, upsert policy, partial errors, retry, delete, schema migration** vẫn cần được thiết kế, nhưng **không được copy code SDK mà không kiểm chứng tính tương thích**.

### 21.1. OpenSearch Java Client

Với OpenSearch có client Java riêng theo namespace:

```java
import org.opensearch.client.opensearch.OpenSearchClient;
```

Một luồng CRUD **minh họa về ý định** trong các phiên bản OpenSearch Java Client có APIs tương ứng:

```java
// opensearch là OpenSearchClient đã cấu hình đúng transport/auth.
String id = SearchIdentity.productId(
    product.tenantId(), product.productId());

// Index/upsert một snapshot đầy đủ theo _id.
opensearch.index(i -> i
    .index("products-write")
    .id(id)
    .document(product));

// Partial update một số fields.
opensearch.update(u -> u
        .index("products-write")
        .id(id)
        .doc(Map.of("priceMinor", 1199000L)),
    ProductSearchDocument.class);

// Hard delete theo _id.
opensearch.delete(d -> d
    .index("products-write")
    .id(id));
```

Các overload, generic parameters, exceptions, versioning, refresh và transport cần đối chiếu với **OpenSearch server + opensearch-java** mà dự án đã pin. Không giả định Elasticsearch `VersionType.External`, helper `BulkIngester` hoặc transport import có tên/tính năng y hệt trong mọi OpenSearch release.

**Điểm kiểm tra bắt buộc:**

- Dùng endpoint/credentials/TLS của OpenSearch, không trộn AWS-managed service authentication với basic-auth sample.
- Kiểm tra đặc tả BulkResponse/partial errors của SDK.
- Kiểm tra optimistic concurrency APIs, external versions và update script/version semantics.
- Kiểm tra index template, dynamic mapping, analyzers, refresh và alias behavior trên đúng version.
- Test create conflict, upsert missing, delete-not-found và replay event cũ.

### 21.2. Apache Solr và SolrJ

Trong Solr, khái niệm tương ứng thường là **collection**, documents có field được cấu hình là **uniqueKey** (thường `id`), schema/managed schema, update handlers và cơ chế commit/softCommit. Một ví dụ SolrJ hiện đại ở mức high level:

```java
import org.apache.solr.client.solrj.SolrClient;
import org.apache.solr.client.solrj.impl.Http2SolrClient;
import org.apache.solr.common.SolrInputDocument;

String solrUrl = config.getSolrBaseUrl();
try (SolrClient solr =
        new Http2SolrClient.Builder(solrUrl).build()) {

    SolrInputDocument doc = new SolrInputDocument();
    doc.addField("id", "t-7:p-42");
    doc.addField("tenantId", "t-7");
    doc.addField("productId", "p-42");
    doc.addField("title", "Bàn phím cơ");
    doc.addField("priceMinor", 1199000L);

    solr.add("products", doc);
    solr.deleteById("products", "t-7:p-42");
}
```

Đây là ví dụ cú pháp khái niệm của SolrJ; collection `products` và schema fields/uniqueKey phải được tạo trước và tương thích SolrJ/server version. **Không gọi add rồi delete trong một workflow nghiệp vụ như ví dụ để mong giữ document**: hai câu lệnh chỉ minh họa API riêng biệt. Khi đưa vào production, gọi từng operation đúng use case.

Solr cũng có atomic update cơ chế riêng cho các field có schema phù hợp. Ví dụ ý tưởng “set priceMinor”:

```java
SolrInputDocument change = new SolrInputDocument();
change.addField("id", "t-7:p-42");
change.addField("priceMinor", Map.of("set", 1199000L));
// solr.add("products", change) khi schema và version cho phép atomic update.
```

**Không giả định SolrJ `atomic update` là cùng semantics với Elasticsearch Update API**: requirements về stored/docValues, versioning, updateLog, commit/softCommit và lỗi từng document cần được xác minh theo schema/version. Gọi `solr.commit()` trên từng document thường tốn tài nguyên và có thể làm ingestion chậm; cấu hình commit/visibility theo SLA thay vì commit cưỡng bức sau mỗi write.

### 21.3. Bảng tương đồng và khác biệt

| Ý định nghiệp vụ | Elasticsearch API Client | OpenSearch Java Client | SolrJ |
|---|---|---|---|
| Tạo/ghi full document | `Index`/`Create` | `Index`/`Create` theo version | `add` theo uniqueKey/schema |
| Replace cùng ID | `Index` | `Index` | `add`/full update theo Solr semantics |
| Cập nhật một số fields | `Update(doc/script)` | `Update` theo client/version | Atomic update operations theo Solr schema |
| Upsert khi thiếu | Index hoặc Update upsert | Index/Update upsert tương ứng | Add/atomic update với điều kiện phù hợp |
| Xóa theo ID | `Delete` | `Delete` | `deleteById` |
| Nạp lô | `Bulk` | `Bulk` | Add batches/updates handlers |
| Visibility sau write | Refresh/NRT | Refresh/NRT theo engine | SoftCommit/commit semantics theo Solr |
| CAS/version | `seq_no/primary_term`, external versioning | Xem APIs tương ứng version | Solr `_version_`/optimistic concurrency |
| Schema/analyzer | Mappings/settings | Mappings/settings | Schema fields/analyzers |
| Kế hoạch migration | New index + alias cutover | New index + alias cutover | New collection + alias/collection migration |

**Không lấy bảng này làm lời hứa 100% tương thích**. Với một codebase cụ thể, phải pin engine/server và client versions, đọc API tương ứng của bộ đó và chạy integration tests; SDK không giải quyết tính đúng nghiệp vụ chỉ bằng tên method giống nhau.

### 21.4. Khi nào Spring Data phù hợp?

Spring Data Elasticsearch hoặc các tích hợp tương ứng có thể cung cấp repository, mapping annotations và templates thuận tiện cho CRUD document đơn giản. Nhưng nếu yêu cầu:

- Bulk item-by-item retry.
- External versioning/seqNo/primaryTerm.
- Routing, aliases và rollout indices.
- Scripts hoặc partial update đặc thù.
- Tuning refresh, ingest pipeline, index lifecycle.

thì lập trình viên nên hiểu và sử dụng client/API thấp hơn ở điểm cần thiết. **Repository.save() không thay thế việc xác định create-vs-replace, version guard và NRT visibility.**

### 21.5. Quy tắc lựa chọn

Chọn theo **server thực tế**, không theo tài liệu sample mà bạn thấy đầu tiên:

```text
Elasticsearch cluster -> Elasticsearch Java API Client tương thích.
OpenSearch cluster    -> OpenSearch Java Client tương thích.
Solr collection       -> SolrJ tương thích.
```

Ở cả ba trường hợp, giữ **business identity bất biến, schema rõ, write order/revision, retry có giới hạn, quan sát lỗi từng operation và nguồn có thẩm quyền**.

## 22. Các sai lầm thường gặp

| Nhận định/cách làm sai | Hậu quả | Hướng sửa |
|---|---|---|
| “Không truyền ID khi POST là bình thường cho projection” | Retry tạo duplicate documents | Stable _id từ tenant + business ID |
| “Index API chỉ update fields có trong JSON” | Full replacement làm mất fields cũ | Phân biệt Index replace với Update partial |
| “Update partial tự xóa fields không nhắc đến” | Legacy fields tồn tại | Full snapshot replace hoặc script remove có chủ đích |
| “doc_as_upsert với một field luôn an toàn” | Tạo document thiếu identity/title/tenant | Upsert full snapshot hoặc defer/fetch source |
| “Nếu client timeout thì write chắc chắn không xảy ra” | Retry tạo duplicate/tăng counter nhiều lần | Unknown outcome, idempotency, reconcile |
| “409 luôn có nghĩa server hỏng” | Retry vô ích, che xung đột phiên bản | Phân biệt create/CAS/external revision conflict |
| “Có revision trong _source là đủ ngăn stale writes” | Blind Index vẫn ghi đè | CAS/external version/per-key ordering |
| “Xóa xong thì event cũ không thể tạo lại” | Deleted Product được resurrect | Source tombstone/version guard và late-event test |
| “Delete API ACK nghĩa Search API hết thấy ngay” | NRT refresh lag | Phân biệt ACK, GET và search visibility |
| “Refresh=true nên bật cho toàn bộ Bulk” | Segment/merge pressure, throughput giảm | Refresh policy theo SLA |
| “Bulk trả HTTP OK là mọi item thành công” | Bỏ sót partial errors | Kiểm tra `response.errors()` và từng item |
| “Bulk là atomic transaction xuyên shards” | Tưởng có rollback, dữ liệu partial | Durable retry, per-item outcomes |
| “429, 400 và 409 đều là lỗi retryable” | Retry storm và DLQ không sửa được | Phân loại kỹ thuật/domain/permanent |
| “Chỉ cần tăng số futures để ingest nhanh” | Queue overload, OOM, shard rejection | Bounded concurrency + byte budget |
| “Cùng _id thì routing khác cũng không sao” | Document có thể tồn tại ở shard khác, delete miss | Giữ routing scheme nhất quán |
| “Alias switch nghĩa dữ liệu hai index giống nhau” | Reader thấy stale/missing documents | Backfill + catch-up + reconcile |
| “Có mapping dynamic thì không cần schema” | Field explosion, type conflict | Explicit mapping, schema migration |
| “Field title kiểu keyword vẫn tìm được như text” | Full-text ranking/tokenization kém | Analyzer và text/keyword mapping đúng |
| “Dùng Elasticsearch SDK cho OpenSearch chỉ cần đổi URL” | API/transport/version mismatch | Dùng client đúng sản phẩm |
| “Solr commit mỗi document giúp chắc chắn nhanh hơn” | Tăng overhead và segment churn | Commit/softCommit theo SLA |
| “Search index là nguồn chuẩn cho mọi update” | Mất business invariants khi eventual consistency | Source-of-truth + outbox/CDC |
| “Filter tenant trong UI là đủ phân quyền” | Có thể lộ dữ liệu cross-tenant | Backend authorization + index/role permissions |
| “Hard delete search nghĩa xóa khỏi backups/caches” | Dữ liệu vẫn tồn tại ở hệ khác | Privacy deletion workflow toàn hệ |
| “Test với mock Java client chứng minh indexing đúng” | Không phát hiện mapping/refresh/routing bugs | Integration test engine thật |

## 23. Bài tập thực hành

### Bài tập 1 — Chọn đúng client và xây search projection

Một doanh nghiệp dùng:

```text
MongoDB: Product có thẩm quyền.
Elasticsearch: tìm sản phẩm theo text/category/price.
Redis: cache Product summary.
Kafka/outbox: phát thay đổi Product.
```

Yêu cầu:

1. Chọn Elasticsearch Java API Client cho server tương ứng; giải thích vì sao không nên dùng OpenSearch Java Client hay SolrJ tùy tiện.
2. Định nghĩa `ProductSearchDocument` gồm tenantId/productId/title/categoryId/priceMinor/updatedAt/revision/deleted.
3. Chọn field types: `keyword`, `text`, `long`, `date`, `boolean`.
4. Viết hàm deterministic `_id` từ `(tenantId, productId)`.
5. Tạo các invariants: revision dương, price không âm, tenant hợp lệ, không index secrets.
6. Phân tích cách thiết lập HTTPS/TLS/credentials từ cấu hình an toàn.

**Đầu ra mong đợi:** entity projection, mapping JSON, client factory/lifecycle và tests chứng minh cùng business ID luôn có cùng document ID qua retry.

### Bài tập 2 — Create trùng và Index replace

Ban đầu chưa có sản phẩm `p-42`. Thực hiện:

```text
1. CREATE(_id=p-42, title="A", price=100)
2. CREATE(_id=p-42, title="B", price=200)
3. INDEX (_id=p-42, title="C", price=300)
```

Hãy:

1. Dự đoán operation nào thành công/conflict.
2. Chứng minh `op_type=create` không overwrite.
3. Nếu full replacement thiếu `categoryId`, điều gì xảy ra với field cũ?
4. Nếu `p-42` thuộc nhiều tenants, ID chỉ có productId có đủ an toàn không?
5. Viết integration test xác minh nội dung cuối và alias target.
6. Thử timeout sau CREATE rồi retry với cùng ID; cần so sánh những gì khi nhận 409?

### Bài tập 3 — Partial update và remove field

Document ban đầu:

```json
{
  "tenantId": "t-7",
  "productId": "p-42",
  "title": "Bàn phím",
  "priceMinor": 1299000,
  "legacyCategory": "old",
  "tags": ["wireless", "keyboard"]
}
```

Yêu cầu:

1. Viết Java Update API chỉ đổi priceMinor, giữ title.
2. Chứng minh việc **không gửi** `legacyCategory` trong partial doc không xóa field.
3. Đề xuất full replacement hoặc script loại `legacyCategory`.
4. Thử thay `tags` bằng array khác; so sánh với thao tác “append one tag”.
5. Giải thích vì sao source `_source` cần được bật/phù hợp với Update API.
6. Đặt điều kiện mapping phù hợp nếu index chạy `dynamic: strict`.

### Bài tập 4 — Optimistic concurrency

Hai Java workers đọc cùng document:

```text
GET p-42 -> seqNo=11, primaryTerm=3
Worker A: price=100
Worker B: price=200
```

1. Tạo IndexRequest với `if_seq_no` và `if_primary_term`.
2. Chạy hai writers đồng thời.
3. Chứng minh một writer không thể silently ghi đè khi token cũ.
4. Khi nhận 409, phân biệt conflict từ create với CAS.
5. Nêu điều kiện GET/INDEX phải vào **cùng concrete index và routing**.
6. Nếu alias switch giữa GET và INDEX, tại sao tokens có thể không còn hợp lệ?

### Bài tập 5 — Revision đến sai thứ tự và delete

Outbox:

```text
r20: ProductUpdated price=1299000
r21: ProductUpdated price=1199000
r22: ProductDeleted
```

Delivery:

```text
r22 -> r20 -> r21
```

Hãy:

1. Chứng minh blind Index có thể resurrect document.
2. Chọn chiến lược external versioning, per-key serialized replay hoặc source snapshot fetch với tombstone.
3. Xác định vì sao giữ revision ở `_source` **chưa đủ**.
4. Kiểm thử duplicate r21 và r20 đến sau r22.
5. Giải thích giới hạn của deletion tombstone/version GC ở search engine.
6. Viết quy trình reconcile với MongoDB khi consumer không chắc một update đã áp dụng.

### Bài tập 6 — Bulk 2.000 documents

Giả sử 2.000 Product snapshots cần index:

1. Chia thành các lô có giới hạn **số operations và tổng bytes**.
2. Dùng BulkRequest với deterministic IDs.
3. Đọc `response.errors()` và duyệt từng BulkResponseItem.
4. Với lỗi 429, đưa đúng failed operations vào queue retry có jitter.
5. Với lỗi 400 mapping, chuyển DLQ; với 409 revision stale, đối chiếu source.
6. Khi mất toàn bộ response do network reset, xử lý unknown outcome.
7. Không checkpoint source chỉ vì `client.bulk()` không ném exception.
8. Đo logical documents/s, p95/p99, merge pressure và search lag.

**Tiêu chí:** sau lỗi/thử lại, số documents không bị duplicate identity và phiên bản cuối không đi lùi.

### Bài tập 7 — Refresh và tìm ngay sau ghi

Một admin vừa sửa tên Product:

1. Gọi Index/Update và nhận ACK.
2. Ngay lập tức thử GET by ID và Search by title.
3. Giải thích vì sao có thể nhận kết quả khác nhau.
4. Thử `refresh=wait_for` trong môi trường test.
5. So sánh latency/index throughput khi dùng default, wait_for và forced refresh.
6. Thiết kế UX thông báo “đang đồng bộ tìm kiếm” thay vì yêu cầu refresh mọi write.

### Bài tập 8 — Alias migration v1 → v2

Index v1 map `priceMinor` thành `keyword`, v2 cần `long`.

1. Tạo v2 mapping đúng; chọn read/write aliases.
2. Backfill từ MongoDB theo Product IDs.
3. Trong lúc backfill, Product p-42 đổi giá và p-51 bị xóa; đảm bảo changes được catch-up.
4. Tạo test replay r20/r21 out of order.
5. Xác minh count, sample revisions, deletes, facets và range sort.
6. Chuyển alias theo runbook, không làm mất writes in flight.
7. Chọn cách rollback khi v2 có lỗi analyzer.
8. Mô tả vì sao chỉ nhìn document count bằng nhau chưa đủ.

### Bài tập 9 — Tenant security và custom routing

Hai tenants đều có productId `p-42`:

1. Thiết kế `_id` không va chạm.
2. Nếu chọn `routing=tenantId`, đảm bảo GET/UPDATE/DELETE luôn truyền cùng routing.
3. Cố tình bỏ routing khi Delete trong test, quan sát khác biệt.
4. Nếu tenant A có 90% traffic, giải thích nguy cơ tập trung writes trên shard.
5. Không cho HTTP request chọn index alias hoặc tenant arbitrary.
6. Test query không trả documents tenant B.
7. Nếu Product chuyển PRIVATE, trình bày quyền kiểm tra ở nguồn trước khi trả kết quả.

### Bài tập 10 — Đối chiếu Elasticsearch, OpenSearch và Solr

Một nhóm muốn chạy cùng tác vụ:

```text
Create document với ID cố định.
Update priceMinor nhưng giữ title.
Delete document.
Bulk 10.000 documents.
Read-after-write với SLA hiển thị phù hợp.
```

1. Chọn một trong Elasticsearch Java API Client, OpenSearch Java Client, SolrJ **theo server**.
2. Lập bảng API method/cú pháp tương ứng.
3. Tìm chiến lược optimistic concurrency được hỗ trợ cho bộ version đã pin.
4. So sánh refresh hoặc Solr commit/softCommit.
5. Viết integration test cho hai lỗi: duplicate create và batch partial failure.
6. Đề xuất metadata/version giúp consumer bền vững khi đổi engine.

### Bài tập 11 — Kho tìm kiếm chỉ là một read projection

Một hệ dùng:

```text
MongoDB  : Product chính.
Redis    : Product summary cache.
Cassandra: Audit trail.
Neo4j    : Product-category relations.
Search   : Text search/filters.
```

Hãy:

1. Xác định nguồn có thẩm quyền của Price, Title, Delete, Visibility.
2. Vẽ outbox/CDC và các consumers.
3. Giải thích vì sao Java `@Transactional` trên một resource không commit cả năm kho.
4. Thiết kế deterministic business IDs và revision chung.
5. Nếu Search lag 30 giây, màn hình checkout lấy giá ở đâu?
6. Nếu Redis cache giữ giá cũ, invalidation dùng revision thế nào?
7. Nếu Neo4j projection bị lỗi, hệ phục hồi graph từ nguồn nào?
8. Nếu dữ liệu phải xóa theo yêu cầu riêng tư, liệt kê những kho/backup cần xét.

### Câu hỏi tự kiểm tra

1. Search document khác nguồn giao dịch sản phẩm ở điểm gì?
2. `_id` được sinh ngẫu nhiên mỗi retry gây ra rủi ro nào?
3. `Index` khác `Create` ở hành vi khi document đã có ID?
4. `Index replace` khác `Update partial` thế nào với field bị bỏ qua?
5. Tại sao `doc_as_upsert` với chỉ priceMinor có thể tạo document sai?
6. Vì sao phải khai báo mapping cho tenantId, title, priceMinor và updatedAt?
7. `text` khác `keyword` ở mục tiêu index/search nào?
8. Dynamic mapping có thể gây field explosion hoặc type conflict ra sao?
9. `IndexResponse` ACK có nghĩa Search API nhìn thấy ngay không?
10. Refresh, translog/flush và snapshot backup có cùng nhiệm vụ không?
11. Khi nào `refresh=wait_for` phù hợp hơn `refresh=true`?
12. `_seq_no` và `_primary_term` giúp kiểm soát cạnh tranh thế nào?
13. Business revision khác shard sequence number như thế nào?
14. Vì sao lưu revision trong source mà không guard vẫn bị lost update?
15. External versioning yêu cầu gì về số version của nguồn?
16. Một delete tại revision 22 có thể bị event revision 21 hồi sinh trong điều kiện nào?
17. BulkResponse.errors có thể true khi HTTP request thành công không?
18. Lỗi 400, 409, 429 và timeout khác nhau ở chiến lược retry nào?
19. Khi Bulk request mất response, có được kết luận không item nào đã ghi không?
20. Routing không đồng nhất giữa index và delete có thể gây gì?
21. Alias switch có đảm bảo source events đã catch up không?
22. Data stream append-only khác mutable Product index ở điểm nào?
23. Vì sao SolrJ/Java OpenSearch Client không phải drop-in replacement của Elasticsearch Client?
24. Khi nào nên tạo v2 index thay vì sửa dynamic mapping trên v1?
25. Vì sao index search cần DTO projection và tenant authorization riêng?
26. Tại sao một search result thiếu Product không chứng minh Product không tồn tại trong MongoDB?
27. Điều gì phải được kiểm thử ngoài mock client?
28. Vì sao một Bulk có 500 operations không phải transaction 500 documents?

## 24. Checklist triển khai và kết luận

### 24.1. Quy trình thiết kế từ source đến search

```mermaid
flowchart TD
    A[Xác định source of truth và access patterns] --> B[Định nghĩa business IDs + tenant]
    B --> C[Thiết kế projection DTO + mapping/analyzer]
    C --> D[Chọn Java client đúng server/version]
    D --> E[Chọn create / replace / update / delete semantics]
    E --> F[Version guard, routing, alias]
    F --> G[Outbox/CDC hoặc controlled write pipeline]
    G --> H[Bulk bounded queue + per-item results]
    H --> I[Retry/DLQ + reconciliation]
    I --> J[Integration tests + refresh visibility]
    J --> K[Monitoring, reindex/alias migration]
```

### 24.2. Bảng chọn thao tác cuối cùng

| Business intent | API đáng cân nhắc | Bắt buộc kiểm tra |
|---|---|---|
| Chỉ tạo document mới | Create hoặc Index với create op type | Stable ID, duplicate/409, auth |
| Ghi snapshot đầy đủ phiên bản mới | Index/replace | Full source, external revision/CAS, alias/routing |
| Đổi một thuộc tính đơn giản | Update với partial doc | Missing doc, concurrency, field merge semantics |
| Xóa field cũ | Replace snapshot hoặc script remove | Mapping, data loss, script guard |
| Ghi nếu có hoặc tạo nếu thiếu | Full snapshot Index hoặc Update upsert phù hợp | Không tạo placeholder thiếu identity |
| Xóa một document | Delete by ID | Tenant authorization, routing, delete revision, refresh |
| Soft delete/ẩn kết quả | Update deleted flag/tombstone theo revision | Search filters, retention, privacy |
| Import nhiều documents | Bulk | Byte budget, từng item outcome, backpressure |
| Đổi mapping/analyzer | New index + backfill + alias cutover | Catch-up, query regression, rollback |
| Đồng bộ từ MongoDB/Cassandra | Outbox/CDC + projector | Revision, idempotency, rebuild, lag SLA |

### 24.3. Checklist kỹ thuật trước production

1. **Đúng client:** server Elasticsearch, OpenSearch hay Solr? SDK/transport và version đã được pin/test?
2. **Đúng identity:** business ID ổn định, tenant scope và canonical encoding đã thống nhất?
3. **Đúng schema:** mapping/analyzer/field types/size limits/index aliases đã tồn tại?
4. **Đúng semantics:** create, replace, partial update, upsert, delete được chọn theo payload thật?
5. **Đúng version:** mọi writes có revision/ordering strategy, không có blind writer ngoài ý muốn?
6. **Đúng routing:** index, update, get, delete có cùng định tuyến khi cấu hình custom routing?
7. **Đúng visibility:** API/UX phân biệt write ACK với refresh-visible, không ép refresh cho mọi Bulk?
8. **Đúng lỗi:** 400/401/403/404/409/429/5xx/network timeout và Bulk item failures được phân loại riêng?
9. **Đúng retry:** giữ ID/payload/revision, bounded attempts, jitter/backpressure, DLQ và reconciliation?
10. **Đúng nguồn:** có source of truth, outbox/CDC hoặc cơ chế đồng bộ có thể phục hồi?
11. **Đúng migration:** index mới/backfill/catch-up/alias switch/test/rollback có runbook?
12. **Đúng bảo mật:** không lộ secret/PII, không cho client tự chọn alias, tenant filter và authorization đầy đủ?
13. **Đúng kiểm thử:** có engine thật đúng version, test mapping/refresh/ordering/delete/Bulk/outage?
14. **Đúng metrics:** index lag, bulk item error rate, version conflict, queue age, disk/segments/p99 được giám sát?
15. **Đúng giới hạn hệ thống:** không dùng search index để quyết định giá thanh toán, quyền nghiêm ngặt hoặc nguồn giao dịch khi nó chỉ là projection eventual.

### 24.4. Tóm tắt các nguyên tắc quan trọng

**Ghi đúng không chỉ là gọi một method Java không ném lỗi.** Một hệ tìm kiếm được vận hành tốt cần phân biệt:

- **Create:** chỉ tạo khi ID chưa có; conflict phải được hiểu theo business identity.
- **Replace/Index:** thay toàn bộ source; phải có snapshot đầy đủ và chống stale overwrite.
- **Partial Update:** giữ các fields không nhắc tới; phù hợp thao tác nhỏ nhưng cần xử lý missing document, arrays/nested fields và concurrency.
- **Upsert:** tiện cho snapshot có đầy đủ dữ liệu; nguy hiểm khi tạo placeholder từ partial event.
- **Delete:** không tự loại ngay khỏi mọi Search API, không tự ngăn late events resurrect và không thay privacy deletion workflow.
- **Bulk:** giảm overhead request nhưng có **partial success**; Java phải phân loại từng operation, retry có giới hạn và checkpoint đúng.
- **Search visibility:** ACK, refresh, source transaction, outbox delivery và query result là các mốc khác nhau.
- **Java client:** Elasticsearch Java API Client, OpenSearch Java Client và SolrJ không phải thư viện thay thế tùy ý.

**Kết luận:** Trong kiến trúc Java kết hợp MongoDB, Redis, Cassandra, Neo4j và kho tìm kiếm, hãy để kho dữ liệu có thẩm quyền bảo vệ business invariants, còn search store phục vụ full-text query và read projection theo access patterns. Dùng **business ID ổn định, mapping rõ ràng, version guard, outbox/CDC, retry idempotent, Bulk outcome theo từng item và reindex có kiểm chứng**. Khi đó các thao tác ghi, thay thế, cập nhật và xóa không chỉ chạy được, mà còn **đúng khi dữ liệu thay đổi đồng thời, refresh trễ, sự kiện đến sai thứ tự hoặc search cluster gặp sự cố**.
