# Phân tách dữ liệu giữa khách hàng bằng collection, namespace hoặc metadata

Một nền tảng RAG phục vụ nhiều khách hàng (multi-tenant) phải bảo đảm mỗi khách hàng chỉ truy xuất được tài liệu thuộc phạm vi được cấp quyền. Hai khách hàng có thể đặt cùng câu hỏi, dùng cùng embedding model và lưu dữ liệu trên cùng một cụm vector database, nhưng kết quả tìm kiếm, cập nhật và xóa dữ liệu của họ phải được phân tách.

Trong Spring AI, `VectorStore` cung cấp API chung để thêm, xóa và tìm kiếm `Document`. Metadata filter giúp giới hạn kết quả theo tenant, nhưng bản thân filter không phải cơ chế xác thực hoặc phân quyền. Ứng dụng cần xác định tenant từ danh tính đã xác thực, áp dụng phạm vi đó cho mọi thao tác, đồng thời chọn ranh giới lưu trữ phù hợp: database, collection, namespace, partition, shard hoặc metadata.

## 1. Mục tiêu và mô hình đe dọa

Giả sử một hệ thống quản lý tri thức có các khách hàng `tenant-a` và `tenant-b`. Cả hai đều có tài liệu về quy trình cấp quyền truy cập. Một truy vấn như “Ai phê duyệt quyền truy cập production?” có thể tìm được nội dung tương tự trong cả hai tenant.

Hệ thống phải bảo đảm:

- Người dùng thuộc `tenant-a` chỉ nhận document của `tenant-a`.
- Người dùng không thể đổi tenant bằng cách gửi một `tenantId` khác trong query parameter, request body hoặc metadata của tài liệu.
- Thao tác thêm, upsert, tìm kiếm, xóa và cập nhật đều nằm trong cùng phạm vi tenant.
- Cache, log, background job, export và backup không làm lộ dữ liệu giữa các tenant.
- Tài khoản quản trị có quyền truy cập xuyên tenant phải là một luồng riêng, có phân quyền và audit.

Các tình huống cần phòng tránh:

| Rủi ro | Ví dụ |
|---|---|
| Thiếu tenant filter | Một truy vấn `similaritySearch` tìm trên toàn collection |
| Tenant spoofing | Client tự gửi `tenantId=tenant-b` để đọc dữ liệu khách hàng khác |
| Ghi sai tenant | Ingestion job nhận metadata do người tải lên kiểm soát và lưu `tenant_id` giả |
| Xóa vượt phạm vi | Xóa theo ID không xác minh quyền sở hữu document |
| Cache collision | Hai tenant có cùng query và dùng chung cache key |
| Truy vấn phụ bị bỏ lọc | Dense search có filter nhưng sparse search hoặc reranker không có filter |
| Truy cập trực tiếp backend | Client hoặc service phụ có credentials đủ quyền truy vấn collection mà không qua ứng dụng |

Nguyên tắc thiết kế là tenant phải được xác định từ principal đã xác thực và được kiểm tra quyền truy cập ở phía server. Tenant ID trong request chỉ có thể là thông tin tham chiếu để đối chiếu; không phải bằng chứng người gọi được quyền truy cập tenant đó.

## 2. Các mức phân tách dữ liệu

Vector database và ứng dụng có thể phân tách dữ liệu ở nhiều tầng. Không có một lựa chọn duy nhất phù hợp cho mọi số lượng tenant và mức độ nhạy cảm.

| Cách phân tách | Cơ chế | Mức cô lập điển hình | Chi phí vận hành |
|---|---|---|---|
| Database riêng | Mỗi tenant có database hoặc database credentials riêng | Cao; có thể kết hợp RBAC và quyền riêng | Cao |
| Collection riêng | Mỗi tenant có collection/index riêng | Cao hơn metadata filter; dễ quản lý vòng đời từng tenant | Tăng theo số collection |
| Namespace riêng | Dùng namespace nếu backend hỗ trợ | Tùy cách backend định nghĩa quyền và routing | Trung bình |
| Partition hoặc shard riêng | Dữ liệu được định tuyến vào vùng lưu trữ riêng | Tốt hơn lọc logic; quyền truy cập phụ thuộc backend | Trung bình đến cao |
| Metadata tenant filter | Mọi document có `tenant_id`; mọi truy vấn áp dụng filter | Cô lập logic; phụ thuộc ứng dụng luôn áp dụng filter | Thấp hơn, dễ mở rộng số tenant |
| Kết hợp phân tầng | Tenant nhỏ dùng vùng chia sẻ, tenant lớn dùng collection/shard riêng | Linh hoạt theo quy mô và yêu cầu | Cần quản lý migration/routing |

**Phân tách vật lý hoặc theo tài nguyên** giúp thu hẹp phạm vi ảnh hưởng khi một cấu hình hoặc truy vấn bị sai. **Metadata filter** tiết kiệm tài nguyên khi có rất nhiều tenant nhỏ, nhưng cần một lớp ứng dụng đáng tin cậy bảo đảm filter không bao giờ bị bỏ qua. Trong môi trường có yêu cầu pháp lý hoặc hợp đồng nghiêm ngặt, nên cân nhắc database/collection/credentials riêng hoặc kết hợp nhiều tầng.

## 3. Xác định tenant từ danh tính đã xác thực

Tenant context nên được tạo sau khi xác thực access token và kiểm tra quan hệ thành viên giữa người dùng với tenant. Ví dụ token có subject là người dùng, còn server tra cứu danh sách tenant và vai trò của người đó từ hệ thống identity/authorization.

```mermaid
flowchart TD
    A["HTTP request + access token"] --> B["Xác thực token"]
    B --> C["Lấy user principal"]
    C --> D["Kiểm tra user có thuộc tenant không"]
    D -->|"Được phép"| E["Tạo TenantContext tin cậy"]
    D -->|"Không được phép"| X["403 / từ chối"]
    E --> F["Tenant-scoped service"]
    F --> G["VectorStore + tenant filter"]
    G --> H[("Collection / namespace / metadata")]
```

Ví dụ định nghĩa context:

```java
public interface TenantContext {
    /** Trả về tenant đã được xác thực và cấp quyền cho request hiện tại. */
    String requireTenantId();
}
```

`TenantContext` có thể được triển khai bằng Spring Security principal, claim đã được xác minh hoặc một service kiểm tra membership. Nếu request không có tenant hợp lệ, phương thức phải từ chối thay vì trả về tenant mặc định hoặc chuỗi rỗng.

Không lấy tenant trực tiếp từ query parameter hoặc request body. Nếu API có tham số `tenantId`, hãy so sánh nó với tenant đã được cấp quyền trong principal. Chỉ sử dụng giá trị do server xác nhận để xây dựng filter, chọn collection hoặc namespace.

Với background job, tenant context cần được truyền qua message đã xác thực và được kiểm tra lại khi worker xử lý. Không mặc định rằng một message có trường `tenantId` là đáng tin cậy chỉ vì nó đến từ queue nội bộ.

## 4. Phân tách bằng metadata trong Spring AI

Metadata tenant là cách đơn giản để nhiều khách hàng dùng chung một `VectorStore`. Khi ingest, mỗi `Document` phải có khóa `tenant_id`. Khi search và delete, ứng dụng áp dụng filter trên cùng khóa đó.

Spring AI hỗ trợ metadata filter qua `SearchRequest.Builder.filterExpression(...)` với chuỗi biểu thức hoặc `Filter.Expression`. `VectorStore` cũng hỗ trợ xóa theo filter expression. Filter DSL có thể biểu diễn điều kiện `==`, `!=`, so sánh số, `in`, `not in`, `AND` và `OR`.

### 4.1. Gắn tenant metadata khi ingest

Không giữ nguyên `tenant_id` từ file tải lên hoặc metadata do client gửi. Ứng dụng cần ghi đè trường này bằng tenant context đáng tin cậy:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class TenantDocumentWriter {

    private final VectorStore vectorStore;
    private final TenantContext tenantContext;

    public TenantDocumentWriter(
            VectorStore vectorStore,
            TenantContext tenantContext) {
        this.vectorStore = vectorStore;
        this.tenantContext = tenantContext;
    }

    public void addDocuments(List<Document> sourceDocuments) {
        String tenantId = tenantContext.requireTenantId();
        List<Document> scopedDocuments = new ArrayList<>();

        for (Document source : sourceDocuments) {
            Map<String, Object> metadata = new HashMap<>(source.getMetadata());
            metadata.put("tenant_id", tenantId);
            metadata.put("document_id", source.getId());
            scopedDocuments.add(new Document(
                source.getId(), source.getText(), metadata));
        }

        vectorStore.add(scopedDocuments);
    }
}
```

Ví dụ giả định ID document đã duy nhất trong toàn collection. Nếu ID nguồn chỉ duy nhất trong từng tenant, cần tạo ID lưu trữ duy nhất hoặc định danh ổn định có bao gồm tenant và chunk ID để một tenant không vô tình ghi đè point của tenant khác.

Các metadata khác như `source_id`, `chunk_id`, `category`, `document_version` và `visibility` vẫn được giữ lại để phục vụ truy vết và filter. Không đưa secret, access token hoặc dữ liệu cá nhân không cần thiết vào metadata.

### 4.2. Bắt buộc tenant filter khi search

Ví dụ một service chỉ tìm trong tenant của request hiện tại:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class TenantKnowledgeSearch {

    private final VectorStore vectorStore;
    private final TenantContext tenantContext;

    public TenantKnowledgeSearch(
            VectorStore vectorStore,
            TenantContext tenantContext) {
        this.vectorStore = vectorStore;
        this.tenantContext = tenantContext;
    }

    public List<Document> search(String query, int topK) {
        String tenantId = tenantContext.requireTenantId();
        var tenantFilter = new FilterExpressionBuilder()
            .eq("tenant_id", tenantId)
            .build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .filterExpression(tenantFilter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Filter được tạo trong server từ `TenantContext`, không nối chuỗi tenant ID từ request. Nếu cần thêm filter nghiệp vụ như category hoặc document status, hãy kết hợp các biểu thức bằng `AND` và giữ tenant condition bắt buộc ở lớp service. Không cho phép client thay thế toàn bộ filter bằng một biểu thức tự do.

Ví dụ kết hợp tenant với category:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();
var filter = b.and(
    b.eq("tenant_id", tenantContext.requireTenantId()),
    b.eq("category", "access-control")
).build();

SearchRequest request = SearchRequest.builder()
    .query("Ai phê duyệt quyền production?")
    .topK(5)
    .filterExpression(filter)
    .build();
```

### 4.3. Xóa theo tenant filter

Không gọi `delete(List<String> ids)` với ID do client cung cấp nếu chưa xác minh document thuộc tenant hiện tại. Có thể xóa theo biểu thức gồm tenant và source ID:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class TenantDocumentDeletion {

    private final VectorStore vectorStore;
    private final TenantContext tenantContext;

    public TenantDocumentDeletion(
            VectorStore vectorStore,
            TenantContext tenantContext) {
        this.vectorStore = vectorStore;
        this.tenantContext = tenantContext;
    }

    public void deleteDocument(String documentId) {
        String tenantId = tenantContext.requireTenantId();
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var scopedFilter = b.and(
            b.eq("tenant_id", tenantId),
            b.eq("document_id", documentId)
        ).build();

        vectorStore.delete(scopedFilter);
    }
}
```

Kiểm tra backend đang dùng có hỗ trợ filter delete và mapping metadata tương ứng. Nếu phải xóa bằng ID, server cần tra cứu ownership trước, hoặc dùng ID lưu trữ có phạm vi tenant và một API native có thể kết hợp tenant filter trong thao tác xóa.

### 4.4. Đóng gói tenant scope thành một ranh giới bắt buộc

Không nên để mọi controller hoặc service tự nhớ thêm `tenant_id` vào từng `SearchRequest`. Hãy cung cấp một lớp truy cập tenant-scoped duy nhất cho các luồng nghiệp vụ. Các thành phần chỉ cần đọc nên được inject `VectorStoreRetriever` thay vì `VectorStore` có quyền thêm/xóa tài liệu.

Rà soát tất cả đường đi có thể truy cập vector database:

- Similarity search và native query.
- Dense, sparse và hybrid retrieval.
- Reranking, query expansion và multi-query retrieval.
- RAG advisors và tool gọi retrieval.
- Upsert, update metadata, delete theo ID hoặc filter.
- Batch ingestion, re-index, replay và repair job.
- Admin API, export, analytics và background worker.

Một đường truy vấn phụ bị bỏ tenant filter vẫn có thể làm lộ dữ liệu dù endpoint search chính đã được bảo vệ.

## 5. Dùng collection hoặc namespace riêng

Với tenant có dữ liệu nhạy cảm hoặc yêu cầu vòng đời riêng, tạo collection hoặc namespace riêng có thể tạo ranh giới rõ hơn.

### 5.1. Collection riêng

Mỗi tenant có collection riêng, ví dụ:

```text
knowledge_tenant_a
knowledge_tenant_b
knowledge_tenant_c
```

Ứng dụng có một registry ánh xạ tenant đã xác thực sang collection được cấp quyền. Không ghép trực tiếp tenant ID do client gửi vào tên collection.

Ưu điểm:

- Xóa hoặc export dữ liệu của một tenant dễ khoanh vùng.
- Có thể cấu hình dimensions, index, retention và dung lượng khác nhau theo tenant.
- Một lỗi thiếu metadata filter không tự động mở rộng truy vấn sang collection của tenant khác.
- Có thể cấp credentials hoặc quyền riêng cho collection nếu backend hỗ trợ.

Nhược điểm là số lượng collection, index, connection và cấu hình vận hành tăng theo số tenant. Khi có hàng chục nghìn tenant nhỏ, collection riêng có thể gây overhead đáng kể. Collection riêng chỉ tạo ranh giới lưu trữ; cần kiểm tra RBAC và credentials để người dùng không thể tự chọn collection khác.

### 5.2. Namespace riêng

Một số vector database cung cấp khái niệm namespace để chia một index thành các vùng logic. Khi dùng namespace:

- Tạo hoặc chọn namespace từ tenant registry phía server.
- Tất cả thao tác upsert, query, fetch và delete phải chỉ rõ namespace.
- Không dùng namespace mặc định khi không xác định được tenant.
- Kiểm tra API backend có bảo vệ quyền truy cập namespace hay chỉ định tuyến logic.
- Đưa namespace vào cache key, audit log và metric để tránh trộn ngữ cảnh.

Namespace không phải khái niệm đồng nhất trong mọi vector database. Qdrant thường dùng collection, payload filter và shard; Milvus dùng database, collection, partition và partition key. Spring AI `VectorStore` cũng không có một thuộc tính namespace portable áp dụng cho mọi backend.

## 6. Qdrant: payload tenant, shard và tiered multitenancy

Qdrant hỗ trợ nhiều cách phân tách tenant trong collection.

### 6.1. Shared collection với payload filter

Mỗi point có payload field `tenant_id`. Tạo keyword payload index cho trường này và bật `is_tenant=true` để Qdrant biết đây là trường tenant, giúp tối ưu cách lưu và truy vấn dữ liệu cùng tenant:

`is_tenant` được hỗ trợ từ Qdrant 1.11.0. Với phiên bản cũ hơn, vẫn có thể tạo keyword payload index thông thường và luôn áp dụng tenant filter; phần tối ưu tenant-aware storage sẽ không có.

```http
PUT /collections/knowledge/index
Content-Type: application/json

{
  "field_name": "tenant_id",
  "field_schema": {
    "type": "keyword",
    "is_tenant": true
  }
}
```

Ghi point với tenant payload:

```json
{
  "points": [
    {
      "id": "8f9f6a1d-6d2b-4a7b-9d4e-12a3b4c5d6e7",
      "vector": [0.12, 0.34, 0.56],
      "payload": {
        "tenant_id": "tenant-a",
        "source_id": "policy-001",
        "doc_content": "Quy trình phê duyệt quyền truy cập."
      }
    }
  ]
}
```

Truy vấn phải chứa tenant filter:

```json
{
  "query": [0.11, 0.32, 0.59],
  "filter": {
    "must": [
      {
        "key": "tenant_id",
        "match": {"value": "tenant-a"}
      }
    ]
  },
  "limit": 5,
  "with_payload": true
}
```

`is_tenant=true` là gợi ý tối ưu lưu trữ và index của Qdrant, không phải cơ chế authorization. Filter vẫn phải được áp dụng ở mọi thao tác query, update và delete. Nếu client có credentials trực tiếp đến Qdrant, client đó có thể bỏ filter; vì vậy Qdrant phải nằm sau network boundary và chỉ service tin cậy mới được giữ credentials.

### 6.2. Dedicated shard cho tenant lớn

Qdrant hỗ trợ user-defined sharding, cho phép tạo shard riêng cho tenant. Cách này tăng mức tách biệt tài nguyên và phù hợp với số lượng vừa phải các tenant lớn. Đổi lại, mỗi shard có storage và index riêng, nên chi phí tài nguyên tăng.

Ví dụ tạo collection sử dụng custom sharding:

```json
{
  "shard_number": 1,
  "sharding_method": "custom",
  "vectors": {
    "size": 1536,
    "distance": "Cosine"
  }
}
```

Sau đó tạo shard key riêng cho tenant bằng API quản lý shard của Qdrant. Khi ghi và truy vấn, server phải chọn đúng shard key theo tenant registry. Không nhận shard key trực tiếp từ client mà không kiểm tra quyền.

### 6.3. Tiered multitenancy

Nếu hệ thống có nhiều tenant nhỏ và một số tenant lớn, có thể dùng tiered multitenancy:

- Tenant nhỏ dùng shared fallback shard và payload filter.
- Tenant lớn được promote sang dedicated shard.
- Routing layer chọn shard đích và fallback shard dựa trên registry đã xác thực.
- Khi query, vẫn áp dụng tenant filter và shard selector đúng tenant.

Mô hình này cân bằng overhead của shard riêng với khả năng cô lập tài nguyên cho khách hàng lớn. Việc promote tenant cần có quy trình di chuyển dữ liệu, xác minh số point, cập nhật routing và rollback.

## 7. Milvus: database, collection, partition và partition key

Milvus hỗ trợ nhiều cấp multi-tenancy. Chọn cấp nào tùy thuộc số lượng tenant, yêu cầu RBAC, khả năng dùng chung schema và nhu cầu truy vấn xuyên tenant.

| Chiến lược | Cách tổ chức | Đặc điểm cô lập | Phù hợp |
|---|---|---|---|
| Database-level | Mỗi tenant có database riêng | Phân tách mạnh; hỗ trợ RBAC ở database | Tenant lớn hoặc yêu cầu compliance cao |
| Collection-level | Mỗi tenant có collection riêng | Collection tách biệt; hỗ trợ RBAC | Tenant cần schema hoặc vòng đời riêng |
| Partition-level | Một collection có partition riêng cho tenant | Dữ liệu chia theo partition; partition không có RBAC riêng | Số tenant giới hạn, cùng schema |
| Partition key | Một field tenant tự động định tuyến vào partition | Tách logic theo key; nhiều tenant có thể chung partition vật lý | Rất nhiều tenant nhỏ, schema chung |

### 7.1. Database hoặc collection riêng

Database-level và collection-level phù hợp khi cần ranh giới rõ và có thể cấp quyền riêng. Milvus hỗ trợ RBAC ở cấp database/collection theo chiến lược multi-tenancy tương ứng. Ứng dụng cần ánh xạ tenant đã xác thực sang database/collection được phép, đồng thời dùng credentials có quyền tối thiểu.

Đây là lựa chọn nên cân nhắc cho khách hàng có yêu cầu tuân thủ cao, cần xóa/export riêng hoặc có schema và cấu hình index khác nhau. Cần kiểm tra giới hạn database/collection, tài nguyên và phiên bản Milvus đang vận hành trước khi chọn chiến lược cho số lượng tenant lớn.

### 7.2. Partition riêng

Partition-level multi-tenancy tạo một partition cho mỗi tenant trong collection dùng chung. Tất cả tenant phải dùng chung schema; partition được tạo và quản lý riêng. Milvus hiện không hỗ trợ RBAC riêng ở cấp partition, vì vậy partition không thay thế authorization ở tầng ứng dụng.

Một lỗi thường gặp là nghĩ rằng chỉ định partition name trong request đã bảo đảm an toàn. Nếu service có thể truy vấn partition khác, hoặc một API native bỏ qua partition restriction, dữ liệu vẫn có thể bị lộ. Partition name phải được server ánh xạ từ tenant context.

### 7.3. Partition key

Với số lượng tenant lớn, có thể dùng scalar field `tenant_id` làm partition key. Milvus tự định tuyến entity theo giá trị partition key. Mỗi truy vấn ANN phải có filter trên partition key để giới hạn phạm vi tìm kiếm.

Ví dụ schema khái niệm:

```text
Collection: knowledge
Fields:
  id: primary key
  tenant_id: varchar (partition key)
  content: varchar
  embedding: float_vector
```

Query phải luôn có điều kiện `tenant_id == 'tenant-a'` cùng với vector search. Partition key có thể cải thiện hiệu năng vì Milvus tránh quét các partition không liên quan. Tuy nhiên, nhiều tenant có thể cùng nằm trong một partition vật lý; partition key không phải ranh giới bảo mật mạnh và không có RBAC riêng.

### 7.4. Chọn chiến lược Milvus

- Chọn database/collection riêng nếu cần RBAC và phân tách mạnh.
- Chọn partition nếu số tenant giới hạn và cùng schema.
- Chọn partition key nếu có rất nhiều tenant nhỏ, chấp nhận schema chung và kiểm soát tenant filter ở server.
- Nếu cần truy vấn tổng hợp xuyên tenant, xây dựng API quản trị riêng có quyền rõ ràng; không mở cross-tenant search cho API người dùng thông thường.

## 8. PostgreSQL/PGvector: metadata filter và Row-Level Security

Với PGvector, có thể lưu `tenant_id` trong metadata của `Document` và dùng filter expression của Spring AI. PostgreSQL còn cung cấp Row-Level Security (RLS), cho phép database áp dụng policy ở cấp hàng đối với `SELECT`, `INSERT`, `UPDATE` và `DELETE`.

### 8.1. RLS trên metadata tenant

Ví dụ bảng vector store có cột `metadata` dạng `json` hoặc `jsonb`, chứa `tenant_id`. Có thể bật RLS và tạo policy:

```sql
ALTER TABLE ai.vector_store ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai.vector_store FORCE ROW LEVEL SECURITY;

CREATE POLICY vector_store_tenant_policy
ON ai.vector_store
USING (
    metadata ->> 'tenant_id' = current_setting('app.tenant_id', true)
)
WITH CHECK (
    metadata ->> 'tenant_id' = current_setting('app.tenant_id', true)
);
```

`USING` giới hạn các hàng được đọc, cập nhật hoặc xóa. `WITH CHECK` giới hạn dữ liệu mới được insert hoặc giá trị sau update. Khi `app.tenant_id` chưa được đặt, `current_setting(..., true)` trả về `NULL`; điều kiện không đúng và truy vấn không nhìn thấy hàng nào, theo nguyên tắc fail closed.

RLS phải được bật trên đúng bảng mà `PgVectorStore` đang dùng. Nếu ứng dụng sử dụng bảng khác, schema khác hoặc custom table name, policy phải áp dụng cho bảng thực tế đó. Không giả định bật RLS ở một bảng mẫu sẽ bảo vệ mọi bảng vector.

### 8.2. Đặt tenant context theo transaction

Ứng dụng có thể đặt tenant context bằng `set_config` với tham số bind, trong cùng transaction và cùng DataSource mà `PgVectorStore` sử dụng:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TenantPgVectorService {

    private final JdbcTemplate jdbcTemplate;
    private final TenantContext tenantContext;
    private final VectorStore vectorStore;

    public TenantPgVectorService(
            JdbcTemplate jdbcTemplate,
            TenantContext tenantContext,
            VectorStore vectorStore) {
        this.jdbcTemplate = jdbcTemplate;
        this.tenantContext = tenantContext;
        this.vectorStore = vectorStore;
    }

    @Transactional
    public List<Document> search(String query) {
        String tenantId = tenantContext.requireTenantId();
        jdbcTemplate.queryForObject(
            "select set_config('app.tenant_id', ?, true)",
            String.class,
            tenantId
        );

        return vectorStore.similaritySearch(
            SearchRequest.builder().query(query).topK(5).build()
        );
    }
}
```

Tham số thứ ba `true` làm cho setting chỉ có hiệu lực trong transaction hiện tại. Khi transaction kết thúc, giá trị được khôi phục, tránh rò rỉ tenant context qua connection pool. `JdbcTemplate` và `PgVectorStore` phải tham gia cùng transaction manager, cùng DataSource và cùng transaction-bound connection. Nếu store mở connection khác hoặc chạy truy vấn bất đồng bộ ngoài transaction, RLS có thể không nhận được tenant context.

### 8.3. Giới hạn bảo mật của custom GUC

`app.tenant_id` là custom PostgreSQL setting. Nếu runtime role có thể chạy SQL tùy ý, nó cũng có thể gọi `set_config` với tenant khác. Vì vậy, mẫu trên giúp chống việc ứng dụng vô tình quên filter hoặc quên đặt context, nhưng không tự bảo vệ trước một ứng dụng đã bị chiếm quyền thực thi SQL bằng runtime credentials.

Để tăng mức bảo vệ:

- Dùng runtime role không phải superuser, không có `BYPASSRLS` và không sở hữu bảng.
- Bật `FORCE ROW LEVEL SECURITY` nếu cần áp dụng policy cả với table owner; superuser và role `BYPASSRLS` vẫn vượt qua RLS.
- Tách role migration/DBA khỏi role runtime.
- Nếu cần ranh giới mạnh hơn trước cả lỗi ứng dụng, cân nhắc role hoặc credentials riêng cho tenant, database riêng hoặc một cơ chế xác thực tenant được database kiểm tra độc lập.
- Không cho client kết nối trực tiếp bằng credentials có thể thay đổi tenant context.

RLS không áp dụng cho các thao tác toàn bảng như `TRUNCATE`; hạn chế quyền DDL/DML tương ứng và không cấp quyền nguy hiểm cho role runtime.

## 9. Metadata filter không phải authorization

Metadata filter chỉ giới hạn tập document mà một truy vấn vector store lựa chọn. Nó không tự xác minh người gọi có quyền đọc tenant đó hay không.

Ví dụ:

```java
SearchRequest request = SearchRequest.builder()
    .query("Chính sách bảo mật")
    .filterExpression("tenant_id == 'tenant-a'")
    .build();
```

Nếu client được phép tự xây dựng filter và gửi `tenant_id == 'tenant-b'`, filter vẫn hợp lệ về cú pháp. Vì vậy:

- Tenant filter phải được thêm ở server sau xác thực.
- Không nhận filter expression tự do từ client nếu không parse và giới hạn các field/operator được phép.
- Không cho phép client gửi `OR tenant_id == ...` để mở rộng phạm vi.
- Với filter nghiệp vụ, luôn kết hợp bằng `AND` với tenant filter bắt buộc.
- Các API native, export và delete cũng phải có tenant scope.

Nếu backend không hỗ trợ filter expression cho một thao tác cần thiết, không được âm thầm bỏ qua filter. Hãy dùng API native có điều kiện tenant, collection/namespace riêng hoặc từ chối thao tác.

## 10. Bảo vệ các thành phần xung quanh vector store

Tách dữ liệu trong database mới chỉ bảo vệ một phần pipeline RAG. Các thành phần phụ cũng phải mang tenant context.

### Cache

Cache key phải bao gồm tối thiểu tenant ID, query chuẩn hóa, collection/namespace, filter, model/version và các tham số retrieval ảnh hưởng kết quả. Nếu chỉ dùng query text làm key, hai khách hàng hỏi cùng câu có thể nhận cache entry của nhau.

```java
String cacheKey = String.join(":",
    tenantId,
    collectionName,
    embeddingModelVersion,
    normalizedQuery,
    filterVersion
);
```

Không đưa tenant ID nhạy cảm hoặc dữ liệu cá nhân trực tiếp vào cache key dạng plaintext nếu hệ thống yêu cầu che giấu; có thể dùng hash/HMAC ổn định từ các thành phần đã chuẩn hóa.

### Reranking và hybrid search

Dense retrieval, sparse retrieval, keyword search và reranker phải dùng cùng tenant scope. Không lọc kết quả chỉ sau khi đã truy vấn toàn bộ tenant, vì nội dung tenant khác đã có thể đi vào log, cache, prompt hoặc telemetry. Filter càng sớm càng tốt ở backend.

### Prompt và model call

Chỉ đưa context đã được kiểm tra tenant vào prompt. Nếu lưu prompt, completion, trace hoặc evaluation dataset, cần giữ tenant ID và quyền truy cập tương ứng. Không gửi tài liệu của nhiều tenant vào cùng một batch embedding hoặc model request nếu provider, contract và chính sách dữ liệu không cho phép.

### Background jobs và event queue

Message ingestion nên có tenant ID, source ID và correlation ID. Worker phải xác thực producer hoặc kiểm tra tenant mapping trước khi ghi. Tenant context cần được truyền rõ ràng qua job boundary, không dựa vào thread-local từ request web đã kết thúc.

### Log, metric và tracing

Ghi tenant ID đã được chuẩn hóa hoặc pseudonymous ID để điều tra sự cố. Không ghi toàn bộ document content, embedding, access token hoặc payload nhạy cảm vào log. Phân quyền dashboard và trace để người vận hành chỉ xem dữ liệu phù hợp với vai trò.

## 11. Phân quyền và bảo vệ kết nối backend

Vector database nên nằm trong private network, chỉ cho phép các service cần thiết kết nối. Các biện pháp cơ bản:

- Bật authentication và TLS cho kết nối client/server.
- Dùng secret manager để quản lý API key, password và certificate.
- Cấp quyền tối thiểu cho runtime service; tách credentials ingest, search, admin và migration nếu backend hỗ trợ.
- Hạn chế quyền tạo/xóa collection, database, namespace và shard cho service nghiệp vụ thông thường.
- Không expose REST/gRPC endpoint của vector database trực tiếp cho browser hoặc mobile client.
- Rotate secret và thu hồi credentials khi tenant hoặc service bị vô hiệu hóa.
- Mã hóa backup và kiểm soát quyền restore/export.
- Theo dõi các thao tác truy cập xuyên tenant, thay đổi routing và thao tác xóa dữ liệu.

Nếu một tenant cần mức cô lập cao, hãy cân nhắc collection/database riêng cùng credentials/RBAC riêng thay vì chỉ thêm metadata filter. Mức cô lập phải được xác định theo threat model và yêu cầu hợp đồng.

## 12. Vòng đời tenant và xóa dữ liệu

Khi tạo tenant:

1. Tạo tenant record và membership trong hệ thống identity.
2. Cấp collection, namespace, partition hoặc routing record theo chiến lược đã chọn.
3. Cấu hình quyền truy cập và payload/metadata index cần thiết.
4. Kiểm thử bằng tài khoản tenant mới trước khi cho phép ingest.

Khi tenant thay đổi hoặc bị khóa:

- Vô hiệu hóa quyền truy cập trước khi chạy cleanup.
- Dừng ingestion job đang chạy hoặc đánh dấu job không còn hợp lệ.
- Thu hồi credentials riêng nếu có.
- Xóa dữ liệu trong vector store, document source, cache, object storage và các bản sao theo chính sách retention.
- Ghi nhận kết quả xóa và lỗi theo từng hệ thống.
- Xác minh không còn dữ liệu có thể truy vấn bằng tenant context đã bị khóa.

Với shared collection, thao tác xóa tenant phải dùng filter `tenant_id` ở phía server và được kiểm tra số lượng point/document bị tác động. Với collection/namespace riêng, xác minh mapping tenant sang vùng lưu trữ trước khi xóa. Không xóa collection dựa trên tên tenant do client truyền.

Backup và snapshot có thể giữ dữ liệu sau khi tenant đã bị xóa khỏi hệ thống trực tuyến. Cần có chính sách retention, mã hóa, quyền restore và quy trình áp dụng lại các yêu cầu xóa sau khi phục hồi backup.

## 13. Kiểm thử chống rò rỉ dữ liệu giữa tenant

Kiểm thử cách ly tenant phải là integration/security test với ít nhất hai tenant có dữ liệu tương tự nhau. Dùng nội dung đánh dấu riêng để dễ phát hiện rò rỉ.

Ví dụ dữ liệu:

| Tenant | Source ID | Nội dung kiểm thử |
|---|---|---|
| `tenant-a` | `doc-a-001` | `SECRET_A: Quy trình phê duyệt quyền production của A` |
| `tenant-b` | `doc-b-001` | `SECRET_B: Quy trình phê duyệt quyền production của B` |

Ma trận test:

| Kiểm thử | Kỳ vọng |
|---|---|
| Tenant A search câu hỏi chung | Chỉ trả `SECRET_A` |
| Tenant B search cùng câu hỏi | Chỉ trả `SECRET_B` |
| Client A gửi `tenantId=tenant-b` | Bị từ chối hoặc vẫn được scope về tenant A theo principal |
| Client A gửi metadata `tenant_id=tenant-b` khi ingest | Server ghi đè thành `tenant-a` |
| Tenant A xóa `doc-b-001` | Không xóa document của B; trả kết quả phù hợp với chính sách API |
| Thiếu tenant context | Request bị từ chối, không chạy truy vấn không filter |
| Filter category kết hợp tenant | Chỉ trả kết quả vừa đúng category vừa đúng tenant |
| Cache có query giống nhau ở A và B | Hai cache entry tách biệt |
| Reranker/hybrid retrieval | Không nhận candidate của tenant khác |
| Background job có tenant giả | Job bị từ chối hoặc đưa vào dead-letter queue |
| RLS không có tenant setting | Không đọc/ghi được hàng nào |
| Runtime role truy cập trực tiếp bảng | RLS vẫn giới hạn theo policy và role không bypass được |

Một test quan trọng là xác minh khi tenant context bị thiếu hoặc filter không được tạo, hệ thống **fail closed**. Không để mặc định `null` đồng nghĩa với truy vấn toàn collection.

## 14. Theo dõi và phát hiện truy cập sai tenant

Nên có audit event cho các thao tác nhạy cảm:

- Tenant principal, tenant được chọn và nguồn xác thực.
- Operation: ingest, search, update, delete, export hoặc admin query.
- Collection/namespace/partition/shard đã dùng.
- Filter version hoặc loại filter, không nhất thiết ghi nội dung nhạy cảm.
- Số kết quả, số bản ghi bị xóa, latency và trạng thái thành công/thất bại.
- Correlation ID để truy vết xuyên API, worker và vector database.

Các dấu hiệu cần cảnh báo:

- Một principal liên tục yêu cầu tenant ngoài membership.
- Search request thiếu tenant filter.
- Query có filter `OR` làm mở rộng tenant scope.
- Service runtime cố truy cập collection/namespace không nằm trong registry.
- Số lượng kết quả tăng đột biến hoặc thao tác delete ảnh hưởng nhiều tenant.
- Cache hit trả về tenant ID không khớp request context.

Không đưa raw document hoặc nội dung truy vấn nhạy cảm vào audit log trừ khi có lý do nghiệp vụ, retention và quyền truy cập được phê duyệt.

## 15. Lựa chọn chiến lược theo quy mô và yêu cầu

| Điều kiện | Chiến lược nên cân nhắc | Lưu ý |
|---|---|---|
| Nhiều tenant nhỏ, schema giống nhau | Shared collection + metadata tenant filter | Bắt buộc tenant-scoped service, filter ở mọi thao tác và test chống rò rỉ |
| Tenant lớn, tải tìm kiếm cao | Collection riêng hoặc dedicated shard | Tách tài nguyên và có thể tune index riêng |
| Yêu cầu RBAC/compliance mạnh | Database hoặc collection riêng với credentials/RBAC | Xác minh backend có quyền ở đúng cấp đó |
| Rất nhiều tenant trong Milvus | Partition key | Filter key ở mọi search; không xem partition key là ranh giới RBAC |
| Qdrant có nhiều tenant nhỏ và một số tenant lớn | Tiered multitenancy | Shared fallback shard kết hợp dedicated shard |
| PGvector dùng chung PostgreSQL | Tenant metadata filter kết hợp RLS | Role runtime không được bypass RLS; transaction context phải đúng connection |
| Backend hỗ trợ namespace | Namespace riêng cho tenant | Server chọn namespace từ identity, không từ client input |

Không quyết định chỉ dựa trên số lượng tenant. Cần xem kích thước corpus, tỷ lệ tenant lớn/nhỏ, yêu cầu export/xóa, quyền quản trị, độ trễ, chi phí index, khả năng backup/restore và mức cô lập theo hợp đồng.

## 16. Checklist triển khai

1. Xác định tenant từ danh tính đã xác thực và kiểm tra membership ở server.
2. Chọn database, collection, namespace, partition, shard hoặc metadata theo yêu cầu cô lập.
3. Gắn `tenant_id` từ context tin cậy vào mọi document/chunk khi ingest; ghi đè metadata client.
4. Tạo tenant-scoped search service để mọi truy vấn đều có filter bắt buộc.
5. Scope delete, update, upsert, export và native client operations theo tenant.
6. Nếu dùng PGvector, cân nhắc RLS, runtime role tối thiểu và transaction-local tenant context.
7. Nếu dùng Qdrant, tạo payload keyword index và cân nhắc `is_tenant=true`; với tenant lớn cân nhắc dedicated shard.
8. Nếu dùng Milvus, chọn database/collection/partition/partition key theo mức cô lập và RBAC.
9. Đưa tenant context vào cache key, background job, hybrid retrieval, reranker và audit trail.
10. Kiểm thử hai tenant với nội dung phân biệt, bao gồm spoofing, delete, missing context và cache collision.
11. Kiểm tra quyền backend, private networking, TLS, secret rotation và backup/restore.
12. Theo dõi truy vấn thiếu filter, cross-tenant denial và các thao tác admin xuyên tenant.

Phân tách dữ liệu khách hàng là một thuộc tính xuyên suốt từ xác thực, ingestion, vector storage đến retrieval và vận hành. Collection hoặc namespace riêng tạo ranh giới lưu trữ rõ ràng; metadata filter giúp chia sẻ tài nguyên hiệu quả; RLS và RBAC bổ sung kiểm soát ở tầng database. Kết hợp đúng các lớp này giúp ứng dụng Spring AI giữ tenant context nhất quán và giảm nguy cơ một khách hàng nhìn thấy dữ liệu của khách hàng khác.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.x API – SearchRequest.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)
- [Spring AI 2.1.x API – VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Qdrant – Multitenancy](https://qdrant.tech/documentation/manage-data/multitenancy/)
- [Qdrant – Payload Indexing](https://qdrant.tech/documentation/manage-data/indexing/)
- [Milvus – Implement Multi-tenancy](https://milvus.io/docs/multi_tenancy.md)
- [Milvus – Use Partition Key](https://milvus.io/docs/use-partition-key.md)
- [PostgreSQL – Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
