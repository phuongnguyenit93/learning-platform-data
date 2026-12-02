# Bọc VectorStore để áp dụng chính sách lọc, ghi nhận hoặc bộ nhớ đệm

Trong ứng dụng Spring AI, service nghiệp vụ thường gọi trực tiếp VectorStore để ghi Document hoặc tìm kiếm nội dung tương tự. Khi ứng dụng phát triển, nhiều service bắt đầu cần cùng một nhóm chính sách: giới hạn dữ liệu theo tenant, ghi nhận thời gian và lỗi, cache kết quả truy vấn, vô hiệu cache sau khi ghi/xóa, hoặc chặn thao tác vượt quyền. Nếu mỗi service tự triển khai các chính sách này, hành vi sẽ không đồng nhất và rất dễ có một đường truy vấn quên áp dụng filter.

Decorator là cách bọc một VectorStore bằng một đối tượng khác vẫn triển khai interface VectorStore. Service tiếp tục sử dụng API quen thuộc, còn wrapper thực hiện chính sách trước hoặc sau khi chuyển lời gọi đến backend. Có thể dùng một wrapper cho một chính sách hoặc kết hợp nhiều wrapper theo thứ tự rõ ràng.

Trong Spring AI 2.1, VectorStore có cả thao tác ghi, xóa và truy xuất; VectorStoreRetriever chỉ cung cấp bề mặt đọc. Khi viết decorator, cần chuyển tiếp đầy đủ các method mà backend hỗ trợ, kể cả các default method mới như upsert và tìm kiếm bằng query embedding. Một wrapper chỉ bọc similaritySearch(SearchRequest) có thể vô tình làm hỏng các overload khác hoặc bỏ qua chính sách ở một đường gọi.

Sau bài học, bạn có thể:

- Giải thích decorator pattern và lý do bọc VectorStore ở tầng ứng dụng.
- Tách policy, logging, cache và backend thành các trách nhiệm độc lập.
- Áp dụng filter tenant bắt buộc cho mọi truy vấn tìm kiếm.
- Gắn tenant metadata khi add hoặc upsert Document.
- Giới hạn delete theo ID bằng cách xác minh quyền sở hữu.
- Ghi nhận latency, số kết quả, cache hit và lỗi mà không làm lộ nội dung.
- Thiết kế cache key có tenant, filter, topK, threshold và phiên bản dữ liệu.
- Vô hiệu cache sau thao tác ghi hoặc xóa, kể cả khi batch có thể đã ghi một phần.
- Chuyển tiếp đúng toàn bộ API VectorStore của Spring AI 2.1.
- Cấu hình wrapper thành Spring bean mà không tạo vòng lặp dependency.
- Kiểm thử tenant isolation, cache invalidation và các method opt-in.

## 1. Vì sao cần bọc VectorStore?

Giả sử một ứng dụng RAG phục vụ nhiều khách hàng trên cùng một vector index. Mỗi Document có metadata tenant_id. Khi người dùng của tenant A đặt câu hỏi, mọi truy vấn phải giới hạn trong dữ liệu của tenant A. Cùng lúc, hệ thống muốn cache truy vấn phổ biến, ghi nhận latency và đếm số kết quả để theo dõi chất lượng.

Nếu từng service tự thêm filter, một service mới có thể quên tenant_id. Nếu từng service tự ghi log, có service sẽ log query hoặc Document chứa dữ liệu nhạy cảm. Nếu mỗi nơi tự cache, cache key có thể thiếu filter hoặc tenant và vô tình trả dữ liệu của khách hàng khác.

Decorator gom các chính sách dùng chung vào một điểm kiểm soát:

~~~mermaid
flowchart LR
    A[RAG service] --> B[VectorStore decorator]
    B --> C[Policy filter]
    C --> D[Cache]
    D --> E[Audit / metrics]
    E --> F[Spring AI VectorStore backend]
    F --> G[PGvector, Redis, Qdrant, ...]
~~~

Các chính sách phổ biến:

| Chính sách | Thời điểm thực hiện | Mục tiêu |
|---|---|---|
| Tenant filter | Trước similarity search và delete-by-filter | Cô lập dữ liệu theo tenant |
| Metadata enrichment | Trước add hoặc upsert | Gắn source, tenant, classification hoặc version |
| Authorization | Trước truy vấn, xóa hoặc ghi | Chặn thao tác ngoài phạm vi quyền |
| Audit | Trước và sau lời gọi backend | Ghi actor, operation, kết quả và lỗi |
| Metrics | Sau hoặc quanh lời gọi | Đo latency, số kết quả và lỗi |
| Cache | Trước search; invalidate sau mutation | Giảm latency và tải backend |
| Retry / timeout | Quanh lời gọi backend | Kiểm soát lỗi mạng và thời gian chờ |

Không phải mọi policy đều nên nằm trong cùng một class. Tách trách nhiệm giúp thay cache provider mà không phải thay logic tenant, hoặc thay cách audit mà không ảnh hưởng cách tạo filter.

## 2. Decorator giữ nguyên hợp đồng VectorStore

Decorator triển khai cùng interface với đối tượng được bọc. Vì vậy, service có thể nhận một VectorStore mà không cần biết bên dưới có bao nhiêu lớp policy.

Ví dụ khái niệm:

~~~java
public final class LoggingVectorStore implements VectorStore {

    private final VectorStore delegate;

    public LoggingVectorStore(VectorStore delegate) {
        this.delegate = delegate;
    }

    @Override
    public void add(List<Document> documents) {
        long started = System.nanoTime();
        try {
            delegate.add(documents);
        }
        finally {
            long elapsed = System.nanoTime() - started;
            // Ghi operation và duration; không ghi document content.
        }
    }

    // Các method còn lại cũng phải được chuyển tiếp hoặc áp policy.
}
~~~

Đây là skeleton minh họa. Một decorator dùng trong ứng dụng phải xử lý đầy đủ các method của interface, kể cả method default có hành vi riêng.

### 2.1. Các method cần chú ý trong Spring AI 2.1

VectorStore kế thừa DocumentWriter và VectorStoreRetriever. Bề mặt API gồm:

| Method | Vai trò | Lưu ý khi bọc |
|---|---|---|
| add(List<Document>) | Ghi Document; store tạo embedding bằng model đã cấu hình | Áp metadata policy và invalidate cache |
| upsert(List<EmbeddedDocument>) | Ghi Document cùng embedding do ứng dụng cung cấp | Là default method opt-in; phải delegate để giữ support của backend |
| delete(List<String>) | Xóa theo ID | Xác minh ownership nếu dùng chung index nhiều tenant |
| delete(Filter.Expression) | Xóa theo metadata filter | Ghép filter bắt buộc của policy |
| delete(String) | Default method nhận filter dạng chuỗi | Mặc định parse thành Expression rồi gọi delete(Expression) |
| similaritySearch(SearchRequest) | Tìm kiếm với query, topK, threshold và filter | Áp policy filter trước khi gọi backend |
| similaritySearch(String) | Default method tạo SearchRequest từ query text | Sẽ đi qua method SearchRequest nếu wrapper không thay đổi dispatch |
| similaritySearch(float[], SearchRequest) | Tìm kiếm bằng query vector đã có | Default method opt-in; wrapper phải delegate tường minh |
| getName() | Tên VectorStore | Có thể trả tên wrapper hoặc tên backend |
| getNativeClient() | Trả native client nếu implementation cung cấp | Có thể làm lộ đường bypass policy |
| write(List<Document>) / accept(List<Document>) | API ghi kế thừa | Chuyển về add để vẫn áp policy |

Hai default method cần đặc biệt chú ý:

- upsert(List<EmbeddedDocument>) mặc định ném UnsupportedOperationException. Backend nào hỗ trợ sẽ override method này. Decorator không override thì người dùng gọi vào default method của decorator và nhận lỗi, dù backend bên dưới có hỗ trợ.
- similaritySearch(float[], SearchRequest) cũng là capability opt-in. Decorator cần override và chuyển tiếp method này để backend có thể sử dụng query embedding do ứng dụng cung cấp.

Ngược lại, similaritySearch(String) mặc định tạo SearchRequest rồi gọi similaritySearch(SearchRequest) trên chính đối tượng hiện tại. delete(String) mặc định parse biểu thức rồi gọi delete(Filter.Expression). Vì vậy, nếu wrapper đã override hai method đích này, các đường gọi mặc định vẫn đi qua policy.

### 2.2. Chuyển tiếp đầy đủ trước khi thêm policy

Khi tạo wrapper, hãy lập bảng method của interface theo phiên bản Spring AI đang dùng. Không dựa vào việc code compile để kết luận wrapper đã giữ toàn bộ capability: một default method có thể compile nhưng ném UnsupportedOperationException khi chạy.

Đặc biệt, không thay upsert bằng add. add tạo embedding từ nội dung bằng EmbeddingModel của store, còn upsert ghi vector đã tính sẵn và có semantics replace-by-ID ở các backend hỗ trợ. Hai thao tác không tương đương.

## 3. Chọn vị trí đặt policy

Có thể bọc VectorStore ở ba mức:

1. **Adapter theo nghiệp vụ**: một service cụ thể gọi wrapper có policy riêng, chẳng hạn chỉ cho phép tìm kiếm tài liệu đã publish.
2. **Decorator dùng chung**: mọi service nhận cùng wrapper đã gắn tenant, audit hoặc cache.
3. **Nhiều lớp decorator**: mỗi lớp chỉ giải quyết một trách nhiệm, ví dụ tenant policy → cache → backend.

Nếu policy là ranh giới bảo mật như tenant isolation, phải đặt ở lớp ngoài cùng mà mọi đường truy cập bắt buộc đi qua. Không để một service khác inject trực tiếp backend và bỏ qua policy.

Thứ tự điển hình:

~~~text
RAG service
  -> TenantPolicyVectorStore
      -> SearchCache
          -> Audit / application metrics
              -> Backend VectorStore
~~~

Policy tenant chạy trước cache để cache hit cũng không thể bỏ qua kiểm tra tenant. Cache key phải chứa tenant và filter policy. Audit có thể đặt ngoài cache nếu muốn ghi nhận cả cache hit; quan sát của backend chỉ đo các lần thực sự gọi database.

Một decorator có thể kết hợp nhiều chính sách, nhưng hãy giữ helper riêng cho việc tạo filter, cache key, audit event và kiểm tra quyền. Nếu class trở nên khó kiểm thử, tách thành các decorator độc lập.

## 4. Áp dụng filter bắt buộc theo tenant

Một vector index có thể chứa dữ liệu của nhiều tenant. Mỗi Document cần được gắn metadata tenant_id khi ghi. Mỗi truy vấn cần kết hợp filter của ứng dụng với filter bắt buộc do server tạo.

Ví dụ filter người dùng yêu cầu:

~~~text
status == 'published' AND category == 'security'
~~~

Filter bắt buộc của server:

~~~text
tenant_id == 'tenant-42'
~~~

Filter cuối cùng phải là:

~~~text
tenant_id == 'tenant-42'
AND status == 'published'
AND category == 'security'
~~~

Không được để filter do người dùng gửi thay thế filter tenant. Cũng không nên nối chuỗi query bằng cách ghép tenant ID vào chuỗi filter; dùng FilterExpressionBuilder để tạo expression có kiểu dữ liệu.

### 4.1. Ghép Filter.Expression

Spring AI cung cấp FilterExpressionBuilder:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

var tenantFilter = b.eq("tenant_id", "tenant-42");
var statusFilter = b.eq("status", "published");
var finalFilter = b.and(tenantFilter, statusFilter).build();

SearchRequest request = SearchRequest.builder()
    .query("Cách bảo vệ vector database")
    .topK(8)
    .filterExpression(finalFilter)
    .build();
~~~

Khi nhận một SearchRequest có sẵn, có thể copy request bằng SearchRequest.from(request), sau đó thay filter bằng expression đã ghép:

~~~java
private SearchRequest applyTenantFilter(
        SearchRequest request,
        String tenantId) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();
    var mandatory = b.eq("tenant_id", tenantId);
    var callerFilter = request.getFilterExpression();

    var combined = callerFilter == null
        ? mandatory.build()
        : b.and(
            mandatory,
            new FilterExpressionBuilder.Op(callerFilter)
        ).build();

    return SearchRequest.from(request)
        .filterExpression(combined)
        .build();
}
~~~

FilterExpressionBuilder.Op có thể bọc một Filter.Expression hiện có. Nhờ đó, wrapper giữ nguyên điều kiện caller gửi và thêm điều kiện tenant bằng phép AND.

### 4.2. Filter phải đến từ security context

Tenant ID phải được lấy từ principal đã xác thực hoặc TenantContext ở server. Không tin tenant ID trong query parameter, request body hoặc metadata do frontend tự gửi.

Khi ghi Document, wrapper cũng phải kiểm tra tenant metadata:

- Nếu Document chưa có tenant_id, thêm tenant hiện tại.
- Nếu Document có tenant_id trùng tenant hiện tại, cho phép tiếp tục.
- Nếu Document có tenant_id khác, từ chối thao tác.

Ví dụ:

~~~java
private Document attachTenant(Document document, String tenantId) {
    Object existing = document.getMetadata().get("tenant_id");

    if (existing != null && !tenantId.equals(existing)) {
        throw new TenantBoundaryViolationException(
            "Document belongs to another tenant"
        );
    }

    return document.mutate()
        .metadata("tenant_id", tenantId)
        .build();
}
~~~

Document.mutate() tạo builder mới từ nội dung, media, metadata và các field hiện tại. Cách này giữ nguyên ID và nội dung, đồng thời bổ sung metadata tenant mà không sửa đối tượng đầu vào.

### 4.3. Filter portable vẫn cần kiểm thử theo backend

Filter.Expression là cú pháp chung, nhưng từng vector store chuyển nó sang query riêng. Toán tử, kiểu dữ liệu, null semantics và thứ tự thực hiện filter có thể khác nhau.

Với tenant isolation:

- Kiểm tra backend có đẩy filter xuống server trước khi xếp hạng hay không.
- Kiểm tra filter field đã được khai báo/index theo yêu cầu của backend.
- Kiểm thử tenant A không thể lấy kết quả của tenant B bằng mọi overload.
- Nếu backend không thể đảm bảo lọc trước truy xuất hoặc không có cơ chế cô lập đủ mạnh, dùng collection/index/database riêng cho từng tenant có yêu cầu cao.

Không dựa vào việc lấy topK lớn rồi lọc kết quả ở Java để bảo vệ tenant. Dữ liệu ngoài tenant đã được đọc vào tiến trình và có thể xuất hiện trong log, trace hoặc cache.

## 5. Bảo vệ thao tác delete

Tìm kiếm có filter tenant nhưng delete theo ID lại nhận danh sách ID thuần. VectorStore không tự biết ID đó thuộc tenant nào. Nếu wrapper chỉ gọi delegate.delete(ids), người gọi có thể thử xóa ID của tenant khác.

Với shared index, cần một trong các cơ chế:

- Tra cứu manifest/ownership repository để xác nhận mọi ID đều thuộc tenant hiện tại.
- Dùng ID có cấu trúc tenant-scoped và xác minh chữ ký/ownership trước khi xóa.
- Tách store hoặc collection theo tenant.
- Không expose thao tác delete cho service không có quyền quản trị dữ liệu.

Ví dụ dùng ownership repository:

~~~java
public void delete(List<String> ids) {
    String tenantId = tenantContext.requireTenant();

    ownershipRepository.assertAllOwnedByTenant(tenantId, ids);

    try {
        delegate.delete(ids);
    }
    finally {
        cache.evictTenant(tenantId);
    }
}
~~~

Nếu không thể xác minh ownership, phải từ chối delete theo ID trong wrapper tenant-scoped. Không suy luận quyền sở hữu từ việc ID khó đoán.

Với delete theo filter, wrapper ghép tenant filter vào expression trước khi gọi backend. Chính sách xóa có thể khác chính sách truy xuất; không tái sử dụng một filter hiển thị tài liệu cho thao tác xóa nếu filter đó không biểu diễn đúng quyền quản trị.

## 6. Ghi nhận hoạt động mà không làm lộ dữ liệu

Decorator logging hữu ích để ghi:

- Operation: add, upsert, delete hoặc query.
- Backend name.
- Tenant đã được giả danh hóa hoặc mã định danh nội bộ phù hợp.
- Thời gian bắt đầu, duration và kết quả.
- Số Document ghi/xóa hoặc số kết quả truy xuất.
- Cache hit/miss.
- Loại exception khi thất bại.
- Correlation ID hoặc trace ID.

Không mặc định log:

- Nội dung query.
- Văn bản Document.
- Embedding vector.
- Toàn bộ metadata.
- API key, authorization header hoặc connection string.
- Filter chứa email, tên khách hàng hoặc dữ liệu cá nhân.

### 6.1. Ví dụ audit quanh truy vấn

~~~java
private List<Document> recordSearch(
        String operation,
        String tenantId,
        Supplier<List<Document>> action) {

    long started = System.nanoTime();

    try {
        List<Document> documents = action.get();
        audit.success(
            operation,
            delegate.getName(),
            tenantId,
            System.nanoTime() - started,
            documents.size()
        );
        return List.copyOf(documents);
    }
    catch (RuntimeException exception) {
        audit.failure(
            operation,
            delegate.getName(),
            tenantId,
            System.nanoTime() - started,
            exception.getClass().getSimpleName()
        );
        throw exception;
    }
}
~~~

AuditSink là interface do ứng dụng định nghĩa. Ví dụ chỉ ghi loại lỗi, không ghi exception message vì message từ driver hoặc HTTP client đôi khi chứa query, URL hoặc thông tin xác thực.

### 6.2. Phân biệt audit nghiệp vụ và metrics kỹ thuật

Audit trả lời ai đã làm gì, với phạm vi nào và kết quả ra sao. Metrics dùng để đo xu hướng và hiệu năng.

Không đưa tenant ID, document ID, query text hoặc cache key vào metric label vì số lượng giá trị có thể tăng không giới hạn. Các thuộc tính nhiều giá trị nên được giới hạn ở trace hoặc audit có kiểm soát.

Spring AI đã instrument các implementation VectorStore bằng Micrometer, với operation add, upsert, delete và query. Decorator có thể bổ sung policy outcome hoặc cache hit/miss, nhưng tránh tạo một timer trùng lặp cho cùng một lần gọi backend nếu metric của Spring AI đã đáp ứng nhu cầu.

Spring AI cũng có tùy chọn ghi response của vector query. Response có thể chứa nội dung tài liệu nhạy cảm; mặc định logging response không bật. Chỉ bật khi có lý do rõ ràng, quyền truy cập log phù hợp và quy trình retention/redaction.

## 7. Cache kết quả similarity search

Cache có thể giảm số lần gọi vector database khi cùng một truy vấn được lặp lại trong một khoảng thời gian ngắn. Tuy nhiên, cache của vector search phức tạp hơn cache một hàm thuần vì kết quả phụ thuộc nhiều yếu tố:

- Tenant hoặc principal.
- Query text hoặc query embedding.
- Filter metadata.
- topK.
- similarity threshold.
- Embedding model và version.
- Index/collection generation.
- Policy version.
- Trạng thái dữ liệu và thời điểm cập nhật.

Cache key chỉ gồm query text là không an toàn. Hai tenant có thể gửi cùng câu hỏi nhưng được phép xem các tập tài liệu khác nhau.

Khi tạo filter fingerprint, hãy chuẩn hóa expression theo cấu trúc AST hoặc dùng một serializer có thứ tự ổn định rồi băm kết quả. Không dựa vào Object.toString() nếu nó không cam kết canonical form. Nếu filter chứa giá trị nhạy cảm, dùng HMAC thay vì lưu raw expression hoặc hash không khóa trong cache key.

### 7.1. Thành phần cache key

Một cache key hợp lý có thể được tạo từ:

~~~text
tenant_id
query_fingerprint
query_mode
filter_fingerprint
topK
similarity_threshold
embedding_model_version
index_generation
policy_version
~~~

Không cần lưu raw query trong key. Có thể dùng SHA-256 hoặc HMAC để tạo fingerprint. Nếu query có thông tin nhạy cảm và key được lưu trong cache phân tán, HMAC với secret quản lý riêng giúp tránh lộ nội dung qua key.

Với overload query embedding, fingerprint phải được tạo từ nội dung vector theo một quy tắc ổn định, chẳng hạn biểu diễn byte của float[] cùng model version. Không dùng Object.toString() hoặc identity hash của mảng.

### 7.2. Cache key phải dùng filter sau khi áp policy

Trình tự đúng:

1. Lấy tenant từ security context.
2. Ghép tenant filter với caller filter.
3. Tạo cache key từ request đã được scope và policy version.
4. Kiểm tra cache.
5. Nếu miss, gọi backend với chính request đã scope.

Không tra cache bằng request gốc trước khi thêm tenant filter. Một cache hit cũng phải đi qua bước xác định tenant và policy.

### 7.3. Ví dụ cache abstraction

~~~java
public interface SearchResultCache {

    List<Document> getOrLoad(
        SearchCacheKey key,
        Supplier<List<Document>> loader
    );

    void evictTenant(String tenantId);
}
~~~

SearchCacheKeyFactory có thể tách riêng:

~~~java
public interface SearchCacheKeyFactory {

    SearchCacheKey forTextQuery(
        String tenantId,
        SearchRequest scopedRequest,
        String embeddingModelVersion,
        String indexGeneration,
        String policyVersion
    );

    SearchCacheKey forVectorQuery(
        String tenantId,
        float[] queryEmbedding,
        SearchRequest scopedRequest,
        String embeddingModelVersion,
        String indexGeneration,
        String policyVersion
    );
}
~~~

Các interface trên là thành phần ứng dụng, không phải API dựng sẵn của Spring AI. Implementation có thể dùng Caffeine cho cache cục bộ hoặc Redis cho cache phân tán.

### 7.4. Bảo vệ Document được cache

List.copyOf chỉ làm danh sách không thể thêm hoặc xóa phần tử; nó không tạo bản sao sâu của từng Document. Document có thể mang ContentFormatter và metadata do ứng dụng sử dụng. Nếu caller được phép thay đổi Document sau khi nhận, hãy lưu và trả defensive copy, chẳng hạn dùng document.mutate().build() cho từng phần tử. Một lựa chọn khác là quy ước kết quả cache chỉ đọc và không cho service nghiệp vụ sửa Document.

Với cache phân tán, cân nhắc mã hóa dữ liệu cache, giới hạn quyền đọc, TTL ngắn và không lưu nội dung nếu chỉ cần cache ID hoặc reference. Cache cũng là một bản sao dữ liệu cần được bảo vệ theo cùng classification với vector store.

### 7.5. Invalidate sau mutation

Sau add, upsert hoặc delete, kết quả search có thể đã lỗi thời. Có thể:

- Xóa toàn bộ cache của tenant.
- Xóa theo source/document tag nếu cache hỗ trợ tag invalidation.
- Tăng index generation hoặc tenant data version để cache key mới không dùng lại kết quả cũ.
- Phát sự kiện invalidation qua message broker để các instance cùng xóa cache.

Với batch write/delete, backend có thể đã xử lý một phần trước khi ném exception. Vì vậy, ví dụ wrapper nên invalidate trong finally sau khi đã gửi mutation, kể cả khi lời gọi thất bại. Cách này tránh giữ cache cũ khi trạng thái backend không chắc chắn.

Cache cục bộ trên mỗi instance không thể tự biết instance khác đã ghi dữ liệu. Dùng invalidation broadcast, version namespace hoặc TTL phù hợp nếu ứng dụng chạy nhiều replica.

### 7.6. TTL và tính nhất quán

TTL ngắn giúp giảm thời gian dữ liệu cũ được phục vụ nhưng không thay thế invalidation. Chọn TTL theo yêu cầu freshness:

| Loại dữ liệu | Chiến lược gợi ý |
|---|---|
| Tài liệu công khai ít thay đổi | TTL dài hơn, invalidate khi publish |
| Tài liệu nội bộ cập nhật thường xuyên | TTL ngắn và invalidate theo source |
| Quyền truy cập vừa bị thu hồi | Không chờ TTL; invalidate ngay và kiểm tra authorization trước cache |
| Kết quả có threshold/topK khác nhau | Dùng key riêng theo tham số |
| Truy vấn có filter động | Bao gồm filter fingerprint trong key |

Không cache dữ liệu nếu chính sách yêu cầu kết quả mới nhất tuyệt đối mà không có cơ chế invalidation đáng tin cậy.

## 8. Ví dụ decorator tổng hợp theo tenant

Ví dụ sau kết hợp tenant filter, metadata enrichment, delete ownership, cache và audit. Các interface TenantContext, DocumentOwnershipRepository, SearchResultCache, SearchCacheKeyFactory và VectorStoreAudit là thành phần ứng dụng tự định nghĩa.

~~~java
import java.util.List;
import java.util.Optional;
import java.util.function.Supplier;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class TenantPolicyVectorStore implements VectorStore {

    private static final String TENANT_KEY = "tenant_id";

    private final VectorStore delegate;
    private final TenantContext tenantContext;
    private final DocumentOwnershipRepository ownershipRepository;
    private final SearchResultCache cache;
    private final SearchCacheKeyFactory cacheKeys;
    private final VectorStoreAudit audit;
    private final String embeddingModelVersion;
    private final String indexGeneration;
    private final String policyVersion;

    public TenantPolicyVectorStore(
            VectorStore delegate,
            TenantContext tenantContext,
            DocumentOwnershipRepository ownershipRepository,
            SearchResultCache cache,
            SearchCacheKeyFactory cacheKeys,
            VectorStoreAudit audit,
            String embeddingModelVersion,
            String indexGeneration,
            String policyVersion) {
        this.delegate = delegate;
        this.tenantContext = tenantContext;
        this.ownershipRepository = ownershipRepository;
        this.cache = cache;
        this.cacheKeys = cacheKeys;
        this.audit = audit;
        this.embeddingModelVersion = embeddingModelVersion;
        this.indexGeneration = indexGeneration;
        this.policyVersion = policyVersion;
    }

    @Override
    public String getName() {
        return "tenant-policy(" + delegate.getName() + ")";
    }

    @Override
    public void add(List<Document> documents) {
        String tenantId = tenantContext.requireTenant();
        List<Document> scoped = documents.stream()
            .map(document -> attachTenant(document, tenantId))
            .toList();

        try {
            delegate.add(scoped);
        }
        finally {
            cache.evictTenant(tenantId);
        }
    }

    @Override
    public void upsert(List<EmbeddedDocument> entries) {
        String tenantId = tenantContext.requireTenant();
        List<EmbeddedDocument> scoped = entries.stream()
            .map(entry -> new EmbeddedDocument(
                attachTenant(entry.document(), tenantId),
                entry.embedding()
            ))
            .toList();

        try {
            delegate.upsert(scoped);
        }
        finally {
            cache.evictTenant(tenantId);
        }
    }

    @Override
    public void delete(List<String> ids) {
        String tenantId = tenantContext.requireTenant();
        ownershipRepository.assertAllOwnedByTenant(tenantId, ids);

        try {
            delegate.delete(ids);
        }
        finally {
            cache.evictTenant(tenantId);
        }
    }

    @Override
    public void delete(Filter.Expression filterExpression) {
        String tenantId = tenantContext.requireTenant();
        Filter.Expression scoped = applyTenantFilter(
            filterExpression,
            tenantId
        );

        try {
            delegate.delete(scoped);
        }
        finally {
            cache.evictTenant(tenantId);
        }
    }

    @Override
    public List<Document> similaritySearch(SearchRequest request) {
        String tenantId = tenantContext.requireTenant();
        SearchRequest scoped = applyTenantFilter(request, tenantId);
        SearchCacheKey key = cacheKeys.forTextQuery(
            tenantId,
            scoped,
            embeddingModelVersion,
            indexGeneration,
            policyVersion
        );

        return recordSearch(
            "query",
            tenantId,
            () -> cache.getOrLoad(
                key,
                () -> copyDocuments(delegate.similaritySearch(scoped))
            )
        );
    }

    @Override
    public List<Document> similaritySearch(
            float[] queryEmbedding,
            SearchRequest request) {
        String tenantId = tenantContext.requireTenant();
        SearchRequest scoped = applyTenantFilter(request, tenantId);
        SearchCacheKey key = cacheKeys.forVectorQuery(
            tenantId,
            queryEmbedding,
            scoped,
            embeddingModelVersion,
            indexGeneration,
            policyVersion
        );

        return recordSearch(
            "query_embedding",
            tenantId,
            () -> cache.getOrLoad(
                key,
                () -> copyDocuments(
                    delegate.similaritySearch(queryEmbedding, scoped)
                )
            )
        );
    }

    @Override
    public void accept(List<Document> documents) {
        add(documents);
    }

    @Override
    public void write(List<Document> documents) {
        add(documents);
    }

    @Override
    public <T> Optional<T> getNativeClient() {
        // Không expose client gốc qua wrapper tenant-scoped.
        return Optional.empty();
    }

    private Document attachTenant(Document document, String tenantId) {
        Object existing = document.getMetadata().get(TENANT_KEY);

        if (existing != null && !tenantId.equals(existing)) {
            throw new TenantBoundaryViolationException(
                "Document belongs to another tenant"
            );
        }

        return document.mutate()
            .metadata(TENANT_KEY, tenantId)
            .build();
    }

    private SearchRequest applyTenantFilter(
            SearchRequest request,
            String tenantId) {
        return SearchRequest.from(request)
            .filterExpression(
                applyTenantFilter(request.getFilterExpression(), tenantId)
            )
            .build();
    }

    private Filter.Expression applyTenantFilter(
            Filter.Expression callerFilter,
            String tenantId) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var mandatory = b.eq(TENANT_KEY, tenantId);

        if (callerFilter == null) {
            return mandatory.build();
        }

        return b.and(
            mandatory,
            new FilterExpressionBuilder.Op(callerFilter)
        ).build();
    }

    private List<Document> recordSearch(
            String operation,
            String tenantId,
            Supplier<List<Document>> action) {
        long started = System.nanoTime();

        try {
            List<Document> documents = action.get();
            audit.success(
                operation,
                delegate.getName(),
                tenantId,
                System.nanoTime() - started,
                documents.size()
            );
            return copyDocuments(documents);
        }
        catch (RuntimeException exception) {
            audit.failure(
                operation,
                delegate.getName(),
                tenantId,
                System.nanoTime() - started,
                exception.getClass().getSimpleName()
            );
            throw exception;
        }
    }

    private List<Document> copyDocuments(List<Document> documents) {
        return documents.stream()
            .map(document -> document.mutate().build())
            .toList();
    }
}
~~~

Đây là ví dụ kiến trúc để minh họa cách bọc API. Các interface và kiểu sau do ứng dụng định nghĩa: TenantContext, DocumentOwnershipRepository, SearchResultCache, SearchCacheKeyFactory, SearchCacheKey, VectorStoreAudit và TenantBoundaryViolationException. Cần triển khai chúng theo security framework, cache provider và audit system của dự án.

Một số điểm quan trọng trong ví dụ:

- add và upsert gắn tenant metadata trước khi ghi.
- delete theo ID xác minh mọi ID thuộc tenant hiện tại.
- delete theo filter luôn ghép tenant filter.
- Cả hai đường tìm kiếm đều ghép filter trước khi tạo cache key.
- Query embedding có cache key riêng, không dùng query text làm fingerprint.
- Cache bị invalidate trong finally vì batch mutation có thể đã thành công một phần trước khi ném lỗi.
- getNativeClient trả Optional.empty để caller không thể lấy client gốc và bỏ qua tenant policy.
- accept và write chuyển về add để không tạo đường ghi vòng ngoài policy.

### 8.1. Vì sao wrapper không trả native client?

Native client cho phép gọi API riêng của backend, có thể bỏ qua tenant filter, audit hoặc cache invalidation. Nếu wrapper tenant-scoped trả lại client gốc, caller có thể gọi trực tiếp query hoặc delete mà không qua policy.

Nếu một tác vụ quản trị thực sự cần native client, hãy inject bean backend riêng vào service quản trị có quyền hạn phù hợp. Không dùng tenant-scoped wrapper làm nơi cấp native client cho code không tin cậy.

## 9. Tạo read-only retriever cho service truy xuất

Không phải service nào cũng cần quyền ghi hoặc xóa. Có thể expose VectorStoreRetriever thay vì VectorStore:

~~~java
@Bean
VectorStoreRetriever knowledgeRetriever(
        TenantPolicyVectorStore vectorStore) {

    return new VectorStoreRetriever() {
        @Override
        public List<Document> similaritySearch(SearchRequest request) {
            return vectorStore.similaritySearch(request);
        }

        @Override
        public List<Document> similaritySearch(
                float[] queryEmbedding,
                SearchRequest request) {
            return vectorStore.similaritySearch(
                queryEmbedding,
                request
            );
        }
    };
}
~~~

VectorStoreRetriever chỉ expose thao tác truy xuất, không expose add hoặc delete. Cách này thực hiện least privilege ở cấp dependency injection. Overload query embedding được override để tiếp tục đi qua wrapper thay vì dùng default method có thể ném UnsupportedOperationException.

## 10. Cấu hình decorator trong Spring

Khi có nhiều bean cùng kiểu VectorStore, hãy đặt tên backend bean và inject rõ ràng bằng qualifier. Không inject VectorStore không định danh vào factory của wrapper nếu wrapper cũng được đánh dấu primary; có thể tạo vòng lặp hoặc vô tình inject chính nó.

Ví dụ:

~~~java
@Configuration
class VectorStoreConfiguration {

    @Bean("backendVectorStore")
    VectorStore backendVectorStore(
            PgVectorStore pgVectorStore) {
        return pgVectorStore;
    }

    @Bean
    @Primary
    TenantPolicyVectorStore tenantPolicyVectorStore(
            @Qualifier("backendVectorStore") VectorStore backend,
            TenantContext tenantContext,
            DocumentOwnershipRepository ownershipRepository,
            SearchResultCache cache,
            SearchCacheKeyFactory cacheKeys,
            VectorStoreAudit audit) {

        return new TenantPolicyVectorStore(
            backend,
            tenantContext,
            ownershipRepository,
            cache,
            cacheKeys,
            audit,
            "embedding-model-v3",
            "knowledge-index-12",
            "tenant-policy-v2"
        );
    }
}
~~~

Ví dụ giả định PgVectorStore đã được Spring Boot tạo và cấu hình. Trong ứng dụng thật, dùng qualifier phù hợp với bean backend đang có; không tạo thêm một backend bean thứ hai nếu auto-configuration đã cung cấp bean đó.

Nếu có nhiều vector store, có thể tạo từng decorator với policy riêng và tên bean riêng. Tránh để service nghiệp vụ inject trực tiếp backend bean; chỉ service quản trị được phép sử dụng bean đó.

## 11. Cache invalidation khi dữ liệu thay đổi

Cache search chỉ đúng khi có chiến lược làm mới. Các sự kiện cần invalidate:

| Thao tác | Phạm vi cache cần invalidate |
|---|---|
| add Document | Tenant chứa Document mới |
| upsert Document | Tenant của các Document được upsert |
| delete theo ID | Tenant sở hữu các ID |
| delete theo filter | Tenant và phạm vi nguồn bị xóa |
| thay đổi quyền truy cập | Tenant, principal hoặc policy scope bị ảnh hưởng |
| thay embedding model | Cache key version mới hoặc xóa cache cũ |
| thay index/collection | Index generation mới |
| cập nhật metadata dùng trong filter | Các query cache có thể phụ thuộc metadata đó |

Trong ví dụ đơn giản, evictTenant xóa toàn bộ cache tenant sau mutation. Đây là cách an toàn nhưng có thể tốn chi phí khi tenant có nhiều truy vấn. Hệ thống lớn có thể dùng tag invalidation theo source/document hoặc tăng data version để tạo namespace cache mới.

Nếu một mutation xảy ra ngoài decorator, ví dụ DBA sửa dữ liệu trực tiếp hoặc một ingestion worker khác dùng backend bean, cache wrapper không tự biết. Hãy dùng event invalidation, TTL, versioned cache key hoặc quy định mọi writer đều đi qua cùng policy layer.

## 12. Logging và quan sát cùng Spring AI

Spring AI vector store đã có observation cho các operation query, add, upsert và delete. Micrometer ghi timer và trace, với tag low-cardinality như operation và database system.

Decorator nên bổ sung thông tin thuộc policy:

- Tenant policy đã được áp dụng hay bị từ chối.
- Cache hit/miss.
- Lý do request bị chặn.
- Số lượng ID được xác minh ownership.
- Invalidation scope.
- Kết quả audit.

Không cần đo lại mọi chỉ số backend nếu Spring AI đã cung cấp. Hãy dùng metric riêng cho cache và policy, ví dụ:

| Metric gợi ý | Ý nghĩa |
|---|---|
| vector_policy_denied_total | Số request bị policy từ chối |
| vector_cache_hit_total | Số lần cache hit |
| vector_cache_miss_total | Số lần cache miss |
| vector_cache_eviction_total | Số lần invalidate |
| vector_delete_ownership_check_total | Số lần kiểm tra ownership |
| vector_policy_filter_applied_total | Số truy vấn có filter bắt buộc |

Giữ nhãn metric có cardinality thấp. Không dùng query text, Document ID hoặc tenant ID làm nhãn Prometheus. Nếu cần phân tích theo tenant, dùng hệ thống audit/analytics có kiểm soát.

## 13. Các kiểu decorator hữu ích khác

### 13.1. Read-only decorator

Nếu một thành phần chỉ cần tìm kiếm, dùng VectorStoreRetriever là đủ. Nếu buộc phải nhận VectorStore vì một API downstream, có thể tạo adapter từ VectorStoreRetriever và không expose mutation ở tầng ứng dụng.

### 13.2. Metadata enrichment decorator

Có thể gắn các metadata dùng chung trước khi ghi:

- source_system.
- ingestion_version.
- classification.
- created_by.
- retention_group.

Không ghi đè metadata đã có giá trị mâu thuẫn mà không có policy rõ ràng. Với tenant_id, phải từ chối Document thuộc tenant khác.

### 13.3. Rate limit decorator

Giới hạn số lần search hoặc số lượng Document ghi theo tenant. Rate limit có thể áp dụng trước cache hoặc chỉ áp dụng backend call tùy mục tiêu:

- Nếu giới hạn số request của người dùng, áp dụng trước cache để cache hit vẫn tính quota.
- Nếu giới hạn tải database, áp dụng sau cache để chỉ cache miss mới tiêu thụ quota backend.

Hai mục tiêu này khác nhau; không đặt một limiter duy nhất mà không xác định đang bảo vệ tài nguyên nào.

### 13.4. Timeout và retry decorator

Retry chỉ an toàn khi hiểu semantics operation:

- Search thường có thể retry khi lỗi mạng tạm thời.
- add có thể tạo duplicate nếu backend không bảo đảm ID idempotent.
- upsert replace-by-ID có thể an toàn hơn khi retry cùng stable ID, nhưng batch có thể đã ghi một phần.
- delete theo ID có thể được gửi lại, nhưng cần xác minh trạng thái cuối.

Không retry mọi exception. Phân loại lỗi transient, validation, authorization và unsupported operation. Timeout ở tầng client không chứng minh backend chưa thực hiện operation.

## 14. Kiểm thử decorator

Decorator cần được kiểm thử như một thành phần bảo mật và correctness, không chỉ kiểm tra rằng nó gọi delegate.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Tenant A search không có filter | Wrapper thêm tenant A |
| Tenant A search có filter status | Kết quả filter là tenant A AND status |
| Caller cố gửi tenant B | Không thể thay thế tenant filter |
| Tenant A add Document chưa có tenant_id | Wrapper gắn tenant A |
| Tenant A add Document có tenant B | Request bị từ chối |
| Tenant A delete ID của tenant B | Ownership check từ chối |
| Tenant A delete theo filter | Filter được ghép tenant A |
| Gọi similaritySearch(String) | Default method đi qua SearchRequest policy |
| Gọi similaritySearch(float[], request) | Wrapper delegate đúng overload |
| Gọi upsert | Backend opt-in được gọi, không rơi vào default unsupported của wrapper |
| Gọi write hoặc accept | Policy metadata vẫn được áp dụng |
| Search lần đầu | Cache miss và gọi backend |
| Search lặp lại cùng key | Cache hit, không gọi backend |
| Search cùng query nhưng tenant khác | Cache key khác |
| Search cùng tenant nhưng filter khác | Cache key khác |
| add/upsert/delete thành công | Cache tenant bị invalidate |
| Mutation ném lỗi sau khi có thể ghi một phần | Cache vẫn bị invalidate |
| Native client được yêu cầu | Wrapper tenant-scoped không expose client gốc |
| Audit lỗi | Ghi operation và loại lỗi, không ghi nội dung nhạy cảm |

Nên dùng một fake VectorStore hoặc Mockito để kiểm tra filter và method được delegate. Với mỗi backend thực tế, chạy integration test để xác nhận metadata filter được chuyển đúng và có semantics phù hợp.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ bọc similaritySearch(SearchRequest) | Overload query vector hoặc upsert bị bỏ qua | Chuyển tiếp toàn bộ method của VectorStore |
| Không thêm tenant filter khi cache hit | Có thể trả kết quả tenant khác | Áp policy trước cache và đưa tenant vào key |
| Chỉ lọc kết quả sau khi backend trả về | Dữ liệu ngoài tenant đã vào tiến trình | Đẩy filter vào request backend |
| Ghép filter bằng chuỗi | Injection hoặc lỗi escape | Dùng FilterExpressionBuilder |
| Không kiểm tra tenant metadata khi add | Document bị gắn sai tenant | Enrich hoặc reject trước khi ghi |
| Delete theo ID không kiểm tra ownership | Xóa dữ liệu tenant khác | Dùng ownership repository hoặc store riêng |
| Trả native client từ wrapper tenant-scoped | Caller bỏ qua policy | Không expose client gốc qua wrapper |
| Cache key thiếu filter/topK/threshold | Trả kết quả của request khác | Bao gồm mọi tham số ảnh hưởng kết quả |
| Cache key chứa raw query | Query nhạy cảm lộ qua cache key | Dùng fingerprint/HMAC |
| Không invalidate sau upsert/delete | Kết quả cũ vẫn được trả | Invalidate hoặc tăng data version |
| Invalidate chỉ ở một instance | Replica khác vẫn giữ cache cũ | Dùng distributed invalidation hoặc versioned key |
| Log toàn bộ Document hoặc query | Rò rỉ dữ liệu | Log metadata vận hành đã redaction |
| Metric có tenant/query label | Cardinality tăng mạnh | Giữ low-cardinality tags |
| Inject nhầm chính wrapper làm delegate | Vòng lặp gọi đệ quy | Dùng bean name và Qualifier rõ ràng |
| Retry add mà không xét duplicate semantics | Có thể tạo duplicate hoặc lỗi | Dùng stable ID và hiểu semantics backend |

## Ghi nhớ

- Decorator triển khai cùng interface VectorStore và chuyển tiếp lời gọi đến backend.
- Wrapper phải bao phủ add, upsert, delete, search theo request, search bằng query embedding, write/accept và các default method quan trọng.
- upsert và query embedding search là capability opt-in; wrapper phải delegate tường minh.
- Tenant filter được lấy từ security context, ghép bằng FilterExpressionBuilder và áp dụng trước cache.
- Metadata tenant phải được gắn khi add/upsert; delete theo ID cần kiểm tra ownership.
- Không expose native client gốc qua wrapper tenant-scoped nếu caller có thể bỏ qua policy.
- Cache key cần tenant, query fingerprint, filter, topK, threshold, model/index version và policy version.
- Invalidate cache sau mutation, kể cả khi backend có thể đã ghi một phần trước lỗi.
- Logging chỉ ghi thông tin vận hành cần thiết; tránh query, Document, vector và secret.
- Spring AI đã có Micrometer observations cho VectorStore; decorator nên bổ sung metrics policy/cache thay vì ghi trùng.
- Expose VectorStoreRetriever cho service chỉ cần đọc để giảm quyền.
- Kiểm thử mọi overload, tenant isolation, delete ownership, cache invalidation và native-client bypass.

## Tài liệu tham khảo

- [Spring AI 2.1 – VectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): interface VectorStore, các thao tác add/delete/upsert và native client.
- [Spring AI 2.1 – VectorStoreRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStoreRetriever.html): API truy xuất chỉ đọc và overload query embedding.
- [Spring AI 2.1 – SearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html): query, topK, similarity threshold và filter expression.
- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, metadata filter, delete và cách partition shared index.
- [Spring AI – Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): Micrometer observations, metrics và cảnh báo khi log query response.
- [Spring AI – FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL tạo và kết hợp filter expression.
- [Spring AI – Document](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/document/Document.html): Document metadata, mutate và builder.
- [Spring Framework – Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html): abstraction cho cache, key và eviction.
- [Caffeine Cache](https://github.com/ben-manes/caffeine/wiki): cache cục bộ có eviction và expiration.
