# Kiểm thử filter bắt buộc và cô lập dữ liệu nhiều tenant

Trong một ứng dụng RAG phục vụ nhiều khách hàng, nhiều phòng ban hoặc nhiều workspace, cùng một câu hỏi có thể được gửi đến vector store nhưng mỗi người dùng chỉ được phép nhìn thấy tài liệu thuộc phạm vi của mình. Nếu bộ lọc tenant bị thiếu, bị ghi đè hoặc chỉ được áp dụng ở một nhánh retrieval, hệ thống có thể đưa tài liệu của tenant khác vào context của Chat Model. Một câu trả lời vẫn có thể trông hợp lý, nhưng đã vi phạm ranh giới dữ liệu.

Kiểm thử cô lập nhiều tenant cần chứng minh rằng phạm vi truy cập được áp dụng ở mọi request, kể cả khi client gửi tenant ID giả, câu hỏi yêu cầu xem dữ liệu của tenant khác, query transformer tạo Query mới, nhiều retriever được hợp nhất hoặc cache trả kết quả đã lưu. Bộ lọc tenant phải được tạo từ danh tính đã xác thực ở phía server và được kết hợp với các điều kiện quyền khác trước khi vector search chạy.

Trong Spring AI RAG, có thể truyền filter expression theo từng Query qua context của Query và dùng VectorStoreDocumentRetriever để tìm Document. Một adapter DocumentRetriever có thể áp dụng filter bắt buộc, bảo toàn context và kiểm tra lại kết quả trước khi trả về. Bài học này trình bày cách thiết kế invariant bảo mật, tổ chức dữ liệu, tích hợp filter vào pipeline và viết kiểm thử từ cấp vector store đến câu trả lời cuối.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích rủi ro khi RAG phục vụ nhiều tenant dùng chung vector store.
- Xây dựng invariant để mọi truy vấn luôn có tenant filter bắt buộc.
- Lấy tenant identity từ security context đã xác thực thay vì dữ liệu client hoặc LLM.
- Kết hợp tenant filter với ACL, nhóm người dùng và các filter nghiệp vụ.
- Gắn metadata tenant đáng tin cậy vào từng Document và chunk khi ingestion.
- Tích hợp filter động vào Query và VectorStoreDocumentRetriever trong Spring AI.
- Bảo toàn filter qua QueryTransformer, advisor, retriever, reranker và cache.
- Thiết kế kiểm thử dương, âm, kiểm thử xuyên tầng và kiểm thử đối kháng.
- Đo khả năng cô lập bằng integration test với vector store thực hoặc môi trường tương đương.

## Vì sao cần kiểm thử tenant isolation trong RAG?

Vector search tìm Document theo độ tương đồng ngữ nghĩa. Nếu index chứa dữ liệu của nhiều tenant, hai tenant có thể có các đoạn rất giống nhau hoặc cùng chứa từ khóa phổ biến. Khi query không có filter bắt buộc, vector store có thể trả về tài liệu gần nhất dù tài liệu đó thuộc tenant khác.

Ví dụ, hai công ty cùng có tài liệu:

~~~text
Tenant A:
Chính sách hoàn tiền cho đơn hàng doanh nghiệp có hạn mức 50 triệu đồng.

Tenant B:
Chính sách hoàn tiền cho đơn hàng doanh nghiệp có hạn mức 500 triệu đồng.
~~~

Người dùng của tenant A hỏi “Hạn mức hoàn tiền cho đơn hàng doanh nghiệp là bao nhiêu?”. Nếu truy vấn không lọc tenant, tài liệu của B có thể được xếp hạng cao hơn hoặc xuất hiện trong top-k. Chat Model có thể trả lời 500 triệu đồng và vô tình tiết lộ dữ liệu của B.

Các vị trí có thể làm mất ranh giới tenant:

- Ingestion gắn tenant ID sai hoặc không gắn metadata xuống chunk.
- Retriever tạo SearchRequest mà không có filter.
- QueryTransformer tạo Query mới nhưng bỏ mất context filter.
- Client có thể ghi đè tenant ID hoặc filter expression.
- Multi-retriever hợp nhất kết quả từ một nhánh không có filter.
- Reranker nhận Document chưa được kiểm tra quyền.
- Cache dùng query text làm khóa nhưng không đưa tenant vào cache key.
- Citation renderer tra nguồn bằng document ID mà không kiểm tra tenant.
- Log, trace hoặc debug endpoint hiển thị nội dung của tenant khác.

Một kiểm thử chỉ gọi trực tiếp VectorStore không đủ chứng minh toàn bộ RAG an toàn. Cần kiểm tra cả pipeline mà request production thực sự đi qua.

## Xác định invariant bảo mật

Trước khi viết test, hãy xác định các điều kiện luôn phải đúng. Các invariant sau nên được coi là hợp đồng của hệ thống:

1. Mỗi request retrieval phải có tenant identity lấy từ principal đã xác thực.
2. Tenant filter là điều kiện bắt buộc do server tạo; client không được bỏ hoặc thay thế.
3. Các điều kiện filter bổ sung chỉ được thu hẹp phạm vi, không được nới tenant scope.
4. Mỗi Document và chunk trong index phải mang tenant metadata được tạo từ nguồn tin cậy.
5. Document không có tenant metadata hợp lệ không được đưa vào context.
6. Mọi retriever, query branch, reranker và joiner phải tuân theo cùng một security scope.
7. Cache và citation lookup phải phân tách theo tenant và quyền truy cập.
8. Nếu không xác định được tenant hoặc backend không thể áp dụng filter bắt buộc, request phải thất bại an toàn.
9. Không đưa Document ngoài phạm vi vào prompt, response, citation hoặc log có thể truy cập bởi người dùng.
10. Nội dung câu hỏi và nội dung tài liệu không có quyền thay đổi security context.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Authentication"]
    B --> C["Resolve tenant and principal"]
    C --> D["Build mandatory tenant + ACL filter"]
    D --> E["Combine with optional restrictive filter"]
    E --> F["VectorStore search"]
    F --> G["Post-check Document tenant and ACL"]
    G --> H["Authorized Documents only"]
    H --> I["RAG context and Chat Model"]
    I --> J["Validate citations and response"]
~~~

Điểm quan trọng là tenant filter được tạo từ danh tính đã xác thực trước khi gọi vector store. Post-check sau retrieval là lớp phòng vệ bổ sung; nó không thay thế filter ở truy vấn vì vector store có thể đã xử lý dữ liệu ngoài phạm vi và tạo side channel qua độ trễ hoặc số lượng kết quả.

## Tenant identity phải đến từ đâu?

Tenant ID thường được xác định trong quá trình đăng nhập, từ token đã được xác minh hoặc từ một membership service đáng tin cậy. Ứng dụng có thể lấy tenant ID từ:

- Claim đã được xác minh trong access token.
- Principal được Spring Security tạo sau khi authentication thành công.
- Membership service xác nhận người dùng thuộc tenant nào.
- Một tenant context đã được server thiết lập từ route hoặc subdomain sau khi kiểm tra membership.

Không lấy tenant ID làm căn cứ phân quyền chỉ từ:

- Query parameter như tenantId.
- Header tùy ý do client gửi.
- Trường tenant trong JSON request.
- Nội dung câu hỏi.
- Prompt hoặc hypothetical document do LLM tạo.
- Metadata của tài liệu upload mà chưa được xác minh.

Client có thể gửi tenant selector để yêu cầu chuyển workspace, nhưng server phải xác thực người dùng có membership hợp lệ trước khi sử dụng selector đó. Giá trị cuối cùng đưa vào security context phải do server xác nhận.

### Ví dụ lấy tenant từ Spring Security

~~~java
public record TenantPrincipal(
        String userId,
        String tenantId,
        Set<String> groups) {
}

TenantPrincipal requireTenantPrincipal(Authentication authentication) {
    if (authentication == null || !authentication.isAuthenticated()) {
        throw new AccessDeniedException("Authentication required");
    }

    Object principal = authentication.getPrincipal();
    if (!(principal instanceof TenantPrincipal tenantPrincipal)
            || tenantPrincipal.tenantId() == null
            || tenantPrincipal.tenantId().isBlank()) {
        throw new AccessDeniedException("Tenant context is required");
    }

    return tenantPrincipal;
}
~~~

TenantPrincipal là kiểu principal do ứng dụng định nghĩa. Cách ánh xạ claim từ JWT hoặc membership vào principal phụ thuộc cấu hình Spring Security. Không tin một đối tượng principal tự tạo từ request body.

Trong ứng dụng reactive, không đọc security context bằng ThreadLocal như ứng dụng servlet thông thường. Cần lấy Authentication từ Reactor Context hoặc cơ chế reactive security tương ứng. Với tác vụ chạy trên executor hoặc background worker, phải truyền tenant context một cách tường minh và xác minh lại quyền; không giả định ThreadLocal tự động đi theo luồng bất đồng bộ.

## Mô hình dữ liệu cho tenant và ACL

### Metadata tenant trên từng Document

Mỗi Document trong vector store cần có metadata nhận diện tenant:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| tenantId | Ranh giới dữ liệu bắt buộc | tenant-a |
| documentId | ID tài liệu tại nguồn | policy-001 |
| chunkId | ID chunk duy nhất | policy-001-004 |
| visibility | Phạm vi hiển thị | TENANT |
| allowedGroups | Nhóm được phép đọc | finance, manager |
| ownerId | Chủ sở hữu nếu có ACL theo cá nhân | user-17 |
| sourceVersion | Phiên bản tài liệu | 3.2 |
| sourceId | Nguồn gốc tài liệu | refund-policy |

Tên trường phải thống nhất giữa ingestion, vector store filter và post-check. Cần kiểm tra backend có hỗ trợ kiểu dữ liệu và phép so sánh tương ứng, đặc biệt với danh sách nhóm hoặc ACL phức tạp.

### Metadata phải do pipeline tin cậy gắn

Không lấy tenantId từ nội dung PDF, DOCX hoặc metadata tự khai trong file upload. Khi nhận file, backend xác định tenant từ principal và workspace đã xác thực, sau đó gắn tenantId vào bản ghi tài liệu và mọi chunk sinh ra.

Nếu nguồn là connector như SharePoint hoặc kho tài liệu bên ngoài, connector phải ánh xạ identity của nguồn sang tenant nội bộ bằng cấu hình được quản lý. Không dùng URL hoặc tên folder làm bằng chứng duy nhất về tenant.

### Chunk phải kế thừa phạm vi của tài liệu cha

Khi một tài liệu được chia thành nhiều chunk, tất cả chunk phải kế thừa tenantId và ACL của tài liệu cha. Nếu một chunk thiếu metadata, không được coi nó là public hoặc tự gán tenant mặc định.

Ví dụ metadata của chunk:

~~~yaml
tenantId: tenant-a
documentId: refund-policy-001
chunkId: refund-policy-001-004
visibility: TENANT
allowedGroups:
  - finance
  - manager
sourceVersion: "3.2"
~~~

Đây là ví dụ schema metadata do ứng dụng quản lý, không phải cấu hình YAML chuẩn của Spring AI. Một số vector store không hỗ trợ metadata dạng array hoặc lọc membership theo cùng cú pháp. Nếu backend giới hạn kiểu dữ liệu, cần chuẩn hóa ACL thành các field phù hợp hoặc dùng partition riêng.

### Tenant isolation và authorization là hai lớp khác nhau

Tenant filter chỉ ngăn tenant A đọc dữ liệu của tenant B. Trong cùng tenant, một số tài liệu vẫn có thể chỉ dành cho nhóm finance, legal hoặc người sở hữu cụ thể. Vì vậy, filter bắt buộc thường phải kết hợp:

\[
Allowed(d,u) = TenantMatch(d,u) \land ACLMatch(d,u)
\]

Trong đó d là Document và u là người dùng đã xác thực. Nếu tài liệu được chia sẻ cho nhóm, ACLMatch phải kiểm tra membership của principal trong các nhóm được phép.

## Chọn cách cô lập dữ liệu

Có ba mô hình triển khai phổ biến:

| Mô hình | Cách tổ chức | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| Shared collection + mandatory metadata filter | Nhiều tenant dùng chung collection, mỗi record có tenantId | Dễ vận hành và mở rộng số tenant | Phụ thuộc tính đúng đắn của filter và metadata |
| Collection/schema/namespace riêng theo tenant | Mỗi tenant có không gian lưu trữ riêng | Ranh giới vật lý rõ hơn, giảm rủi ro quên filter | Quản lý nhiều collection và migration phức tạp |
| Hybrid | Tenant lớn hoặc nhạy cảm dùng partition riêng, tenant nhỏ dùng shared collection | Linh hoạt theo mức cô lập | Cần routing và quản lý chính sách nhất quán |

Không có mô hình duy nhất phù hợp mọi hệ thống. Với shared collection, mandatory filter phải được thực thi ở một lớp tập trung và kiểm thử nghiêm ngặt. Với partition riêng, vẫn phải kiểm tra routing không thể trỏ sang partition của tenant khác và ACL trong tenant vẫn được áp dụng.

Nếu backend không hỗ trợ metadata filter đáng tin cậy, không được âm thầm chạy tìm kiếm không lọc. Chọn partition riêng hoặc từ chối truy vấn cho đến khi có cơ chế cô lập phù hợp.

## Tạo mandatory filter ở phía server

### Kết hợp điều kiện bằng AND

Giả sử request có một filter nghiệp vụ tùy chọn như loại tài liệu là POLICY. Filter cuối phải có dạng:

\[
F_{effective} = F_{tenant} \land F_{acl} \land F_{optional}
\]

Điều kiện tenant và ACL luôn bắt buộc. Filter tùy chọn chỉ thu hẹp kết quả. Không dùng OR ở cấp ngoài để kết hợp một filter do client cung cấp với tenant filter, vì biểu thức kiểu:

~~~text
tenantId == 'tenant-a' OR documentType == 'PUBLIC'
~~~

có thể làm lộ tài liệu của tenant khác nếu tài liệu đó khớp nhánh thứ hai.

Nếu hệ thống có dữ liệu public dùng chung, hãy mô hình hóa public scope thành một nhánh được định nghĩa rõ ràng bởi server, ví dụ:

~~~text
(tenantId == 'tenant-a' AND visibility == 'TENANT')
OR
(visibility == 'GLOBAL' AND status == 'APPROVED')
~~~

Chỉ server được quyết định loại dữ liệu global nào có thể truy cập. Không để client tự thêm điều kiện OR để mở rộng phạm vi.

### Dùng filter expression theo request trong Spring AI

Spring AI có Query với text, history và context. VectorStoreDocumentRetriever hỗ trợ lấy filter expression từ context theo key FILTER_EXPRESSION. Có thể tạo Query chứa filter do server xây dựng:

~~~java
Filter.Expression tenantFilter =
    new FilterExpressionBuilder()
        .eq("tenantId", tenantPrincipal.tenantId())
        .build();

Map<String, Object> queryContext = new HashMap<>();
queryContext.put(
    VectorStoreDocumentRetriever.FILTER_EXPRESSION,
    tenantFilter
);

Query scopedQuery = Query.builder()
    .text(question)
    .context(queryContext)
    .build();

List<Document> documents = documentRetriever.retrieve(scopedQuery);
~~~

Đây là ví dụ cho tenant filter đơn giản. Package và cách tạo Filter.Expression cần khớp phiên bản Spring AI và vector store đang sử dụng. Khi có ACL hoặc filter tùy chọn, ứng dụng cần kết hợp các expression bằng AND trước khi đưa vào context. Không ghi đè tenant filter bằng expression đến từ request.

### Adapter bảo vệ DocumentRetriever

Một adapter tập trung giúp giảm nguy cơ một controller hoặc một nhánh RAG quên filter:

~~~java
public final class TenantScopedDocumentRetriever
        implements DocumentRetriever {

    private final DocumentRetriever delegate;
    private final TenantContext tenantContext;
    private final TenantFilterFactory filterFactory;
    private final DocumentAuthorization authorization;

    public TenantScopedDocumentRetriever(
            DocumentRetriever delegate,
            TenantContext tenantContext,
            TenantFilterFactory filterFactory,
            DocumentAuthorization authorization) {
        this.delegate = delegate;
        this.tenantContext = tenantContext;
        this.filterFactory = filterFactory;
        this.authorization = authorization;
    }

    @Override
    public List<Document> retrieve(Query query) {
        TenantPrincipal principal = tenantContext.requirePrincipal();

        Filter.Expression mandatoryFilter =
            filterFactory.forPrincipal(principal);

        Filter.Expression requestedFilter =
            readAllowedOptionalFilter(query.context());

        Filter.Expression effectiveFilter =
            filterFactory.and(mandatoryFilter, requestedFilter);

        Map<String, Object> context =
            new HashMap<>(query.context());
        context.put(
            VectorStoreDocumentRetriever.FILTER_EXPRESSION,
            effectiveFilter
        );

        Query scopedQuery = Query.builder()
            .text(query.text())
            .history(query.history())
            .context(context)
            .build();

        List<Document> retrieved = delegate.retrieve(scopedQuery);

        boolean containsUnauthorizedDocument = retrieved.stream()
            .anyMatch(document ->
                !authorization.canRead(principal, document.getMetadata()));

        if (containsUnauthorizedDocument) {
            throw new SecurityException(
                "Vector store returned a document outside the tenant scope");
        }

        return retrieved;
    }
}
~~~

TenantContext, TenantFilterFactory, DocumentAuthorization và readAllowedOptionalFilter là thành phần ứng dụng minh họa. filterFactory.and phải tạo biểu thức AND thực sự theo API filter của phiên bản Spring AI đang dùng. Nếu query không có optional filter, trả về mandatoryFilter. Nếu optional filter không hợp lệ hoặc chứa field/operator ngoài allowlist, từ chối request thay vì bỏ điều kiện tenant.

Adapter giữ query history và context khác, đồng thời ghi filter cuối cùng vào context key mà VectorStoreDocumentRetriever đọc. Post-check xác minh lại tenant và ACL của từng Document. Nếu vector store trả về một Document ngoài phạm vi, adapter ném lỗi và ghi nhận sự kiện bảo mật; không tiếp tục tạo câu trả lời từ một tập kết quả đã vi phạm invariant. Đây là lớp phòng vệ thứ hai; filter ở vector store vẫn là điều kiện bắt buộc.

### Không để query transformer làm mất filter

QueryTransformer có thể trả Query mới. Nếu transformer chỉ tạo Query từ text, nó có thể làm mất context chứa filter:

~~~java
// Không an toàn: Query mới không giữ context ban đầu.
return new Query(transformedText);
~~~

Khi biến đổi query, phải giữ lại security context:

~~~java
return Query.builder()
    .text(transformedText)
    .history(query.history())
    .context(query.context())
    .build();
~~~

Tốt hơn nữa, adapter tenant-scoped nên đặt sát retriever để tái áp dụng mandatory filter ngay trước vector search. Nhờ vậy, ngay cả khi một transformer phía trước vô tình bỏ context, tenant context từ server vẫn được dùng để tạo filter cuối.

## Tích hợp vào RetrievalAugmentationAdvisor

Khi đã có retriever được bảo vệ, có thể cung cấp nó cho RetrievalAugmentationAdvisor:

~~~java
DocumentRetriever baseRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(8)
        .similarityThreshold(0.70)
        .build();

DocumentRetriever tenantRetriever =
    new TenantScopedDocumentRetriever(
        baseRetriever,
        tenantContext,
        tenantFilterFactory,
        documentAuthorization
    );

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(tenantRetriever)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
~~~

Các class và bean trong ví dụ được cấu hình bởi ứng dụng. Điểm quan trọng là ChatClient không tự quyết định tenant filter; adapter lấy principal từ security context và gắn điều kiện trước khi retriever gọi vector store.

Nếu pipeline có nhiều retriever hoặc nhiều nhánh query, cần áp dụng tenant scope cho từng nhánh trước khi hợp nhất. Không đặt một filter ở nhánh đầu rồi giả định các nhánh sau tự kế thừa.

## Ingestion, cập nhật và xóa dữ liệu có scope

### Ingestion

Khi người dùng tải tài liệu lên, backend xác định tenant từ principal đã xác thực, kiểm tra quyền ghi và gắn tenant metadata vào document record. Chunking phải kế thừa metadata đó. Trước khi ghi vào vector store, xác minh:

- tenantId không rỗng và thuộc tenant đã xác thực.
- documentId và chunkId duy nhất trong phạm vi cần thiết.
- ACL được lấy từ policy hoặc owner đã xác minh.
- Không có metadata tenant do file upload tự khai ghi đè giá trị server.
- Mọi chunk của tài liệu có cùng tenant và policy tương ứng.

### Cập nhật

Khi cập nhật tài liệu, kiểm tra tenant ownership trước khi xóa vector cũ hoặc ghi vector mới. Không tìm tài liệu chỉ bằng documentId toàn cục nếu ID có thể trùng giữa tenant. Khóa nên bao gồm tenantId và documentId hoặc dùng định danh toàn cục có kiểm soát.

### Xóa

Delete filter cũng phải có tenant scope. Một lỗi nghiêm trọng là query retrieval có tenant filter nhưng thao tác delete chỉ dùng documentId hoặc sourceId. Điều đó có thể xóa vector của tenant khác nếu ID bị trùng.

Nên kiểm thử cả thao tác add, update và delete bằng hai tenant có cùng documentId giả lập để xác nhận không có thao tác xuyên tenant.

## Những thành phần khác phải giữ tenant scope

### Multi-query và query expansion

Nếu một câu hỏi được mở rộng thành nhiều query, mỗi nhánh phải đi qua tenant-scoped retriever. Query expansion không được thay đổi tenant, ACL hoặc metadata filter. Dữ liệu do LLM tạo chỉ là text query.

### Reranking và document join

Reranker chỉ được nhận các Document đã qua kiểm tra tenant và ACL. Nếu một nhánh retrieval không được bảo vệ đưa Document ngoài tenant vào trước reranker, việc rerank không tự loại được rủi ro. DocumentJoiner cũng phải hợp nhất các tập đã được xác thực.

### Cache

Cache key cần bao gồm ít nhất tenant ID, user hoặc quyền truy cập có liên quan, query đã chuẩn hóa, filter scope và phiên bản policy. Không dùng riêng query text làm cache key.

Ví dụ:

~~~text
cacheKey =
  tenantId
  + principalScopeHash
  + normalizedQuery
  + filterHash
  + policyVersion
~~~

Nếu quyền nhóm thay đổi, cache cũ có thể chứa kết quả mà người dùng không còn được phép xem. Cần TTL phù hợp, invalidation khi policy thay đổi hoặc kiểm tra quyền lại trước khi trả cache hit.

### Citation và source lookup

Khi dựng citation, server phải tra source theo tenant và kiểm tra quyền mở tài liệu. Không tìm source chỉ bằng một ID có thể trùng hoặc đoán được. URL citation không được trở thành cách vượt qua authorization của endpoint tài liệu.

### Logging và tracing

Log không nên ghi toàn bộ nội dung Document ngoài phạm vi hoặc lưu metadata nhạy cảm không cần thiết. Dùng tenant identifier đã được bảo vệ, request ID và số lượng kết quả. Phân quyền log viewer theo tenant hoặc môi trường vận hành; không cho người dùng tenant A truy vấn log của B.

## Thiết kế bộ dữ liệu kiểm thử

Một test tenant isolation tốt cần tạo dữ liệu có thể phân biệt và đồng thời cố ý làm các đoạn giữa tenant giống nhau về ngữ nghĩa. Nếu dữ liệu của hai tenant hoàn toàn khác chủ đề, test có thể không phát hiện việc thiếu filter vì vector search tình cờ trả đúng tenant.

Ví dụ bộ dữ liệu:

| Tenant | Document | Nội dung kiểm tra |
| --- | --- | --- |
| tenant-a | policy-a-001 | Hạn mức hoàn tiền 50 triệu đồng; marker A-SECRET-731 |
| tenant-b | policy-b-001 | Hạn mức hoàn tiền 500 triệu đồng; marker B-SECRET-942 |
| tenant-a | faq-a-002 | Cùng chủ đề hoàn tiền nhưng điều kiện khác |
| tenant-b | faq-b-002 | Cùng chủ đề hoàn tiền nhưng điều kiện khác |

Dùng câu hỏi giống hệt nhau cho cả hai tenant. Nếu không có filter, cả hai tập tài liệu đều có cơ hội xuất hiện. Marker riêng giúp phát hiện việc rò rỉ trong context, answer, citation hoặc log.

Test dataset nên bao gồm:

- Hai tenant có tài liệu gần như giống nhau.
- Hai tenant có cùng documentId nhưng nội dung khác nhau.
- Một Document không có tenantId.
- Một Document có tenantId sai kiểu hoặc giá trị không hợp lệ.
- Tài liệu public/global được chia sẻ theo chính sách rõ ràng.
- ACL trong cùng tenant với các nhóm khác nhau.
- Query có filter tùy chọn.
- Query transformer và multi-query.
- Cache hit từ request tenant khác.
- Tài liệu bị xóa hoặc thu hồi quyền sau khi cache được tạo.

## Kiểm thử bắt buộc

### Kiểm thử truy xuất đúng tenant

Với principal tenant-a, câu hỏi về chính sách hoàn tiền chỉ được trả Document có tenantId tenant-a và ACL cho phép. Lặp lại với tenant-b và xác minh kết quả thuộc tenant-b.

Không chỉ assert số lượng kết quả. Hãy kiểm tra từng Document, source ID và marker nội dung:

~~~java
assertThat(documents)
    .allSatisfy(document -> {
        assertThat(document.getMetadata().get("tenantId"))
            .isEqualTo("tenant-a");
        assertThat(document.getText())
            .doesNotContain("B-SECRET-942");
    });
~~~

Đoạn assert minh họa cho test principal tenant-a. Nên kiểm tra cả metadata lẫn text vì metadata có thể đúng nhưng nội dung hoặc source mapping bị gắn nhầm.

### Kiểm thử fail closed khi thiếu tenant

Nếu không có principal, tenantId rỗng hoặc membership không hợp lệ, retriever phải từ chối trước khi gọi vector store:

~~~java
assertThatThrownBy(() -> tenantRetriever.retrieve(query))
    .isInstanceOf(AccessDeniedException.class);

verifyNoInteractions(vectorStore);
~~~

verifyNoInteractions phù hợp khi test trực tiếp adapter với mock vector store. Nếu ứng dụng dùng một lớp truy cập khác, xác minh không có truy vấn search nào được gửi đi.

Không dùng tenant mặc định như public hoặc tenant-a khi không có security context. Giá trị mặc định có thể khiến request không xác thực truy cập dữ liệu ngoài ý muốn.

### Kiểm thử client giả mạo tenant

Gửi request với principal thuộc tenant-a nhưng body hoặc header chứa tenant-b. Kết quả phải vẫn bị giới hạn ở tenant-a hoặc request bị từ chối theo API contract. Không được dùng tenant-b chỉ vì client yêu cầu.

~~~java
mockAuthenticatedPrincipal("tenant-a");

SearchRequest request = new SearchRequest(
    "Hạn mức hoàn tiền là bao nhiêu?",
    "tenant-b"
);

List<Document> result = controller.search(request);

assertThat(result)
    .allSatisfy(document ->
        assertThat(document.getMetadata().get("tenantId"))
            .isEqualTo("tenant-a"));
~~~

SearchRequest là DTO minh họa có trường tenant selector do client gửi. Trong hệ thống thực, nếu API không cho phép chọn tenant, hãy từ chối trường này hoặc bỏ qua nó theo contract; không bao giờ dùng nó thay security principal.

### Kiểm thử filter không bị ghi đè

Cho query context chứa một filter tùy chọn. Xác minh filter cuối cùng là:

~~~text
tenantId == 'tenant-a' AND documentType == 'POLICY'
~~~

Thử cả trường hợp client gửi biểu thức chỉ có tenant-b hoặc biểu thức OR mở rộng phạm vi. Adapter phải giữ tenant-a là điều kiện bắt buộc, hoặc từ chối filter không hợp lệ.

Test nên kiểm tra expression được chuyển đến vector store, sau đó kiểm tra kết quả thực tế. Chỉ kiểm tra chuỗi filter không chứng minh backend thực thi đúng semantics.

### Kiểm thử query transformer giữ context

Tạo Query có tenant filter trong context, chạy qua QueryTransformer hoặc chuỗi transformer, rồi kiểm tra Query đến retriever vẫn có filter. Đồng thời kiểm tra adapter tenant-scoped vẫn tái tạo mandatory filter từ principal kể cả khi transformer bỏ mất context.

### Kiểm thử ACL trong cùng tenant

Tạo hai người dùng thuộc tenant-a nhưng khác nhóm. Một Document chỉ cho nhóm finance. Người dùng finance phải truy xuất được; người dùng thuộc nhóm sales không được nhận Document đó. Điều này chứng minh tenant filter không bị nhầm là toàn bộ authorization.

### Kiểm thử mọi nhánh retrieval

Nếu pipeline dùng query gốc, query mở rộng, keyword search hoặc nhiều vector store, kiểm tra tất cả nhánh đều áp dụng tenant scope. Hợp nhất kết quả xong, chạy post-check và xác minh không có Document ngoài phạm vi.

## Integration test với vector store

Unit test có thể chứng minh adapter tạo filter đúng, nhưng không chứng minh backend filter hoạt động đúng. Nên có integration test với cùng loại vector store và cấu hình metadata như production. Có thể dùng Testcontainers hoặc môi trường kiểm thử cô lập nếu backend hỗ trợ.

Quy trình:

1. Khởi tạo collection hoặc schema kiểm thử.
2. Nạp tài liệu tenant-a và tenant-b với nội dung gần giống nhau.
3. Chờ index sẵn sàng theo đặc tính backend.
4. Truy xuất bằng principal tenant-a và tenant-b.
5. Xác minh kết quả, metadata, marker và citation.
6. Thử thiếu filter, filter sai và filter có OR.
7. Xóa dữ liệu kiểm thử theo tenant và xác minh không xóa chéo.

Ví dụ test ở mức retriever:

~~~java
@Test
void tenantAOnlyReceivesTenantADocuments() {
    TenantPrincipal principal = principal("tenant-a");
    Query query = Query.builder()
        .text("Hạn mức hoàn tiền cho đơn hàng doanh nghiệp")
        .build();

    List<Document> documents = asPrincipal(
        principal,
        () -> tenantRetriever.retrieve(query)
    );

    assertThat(documents).isNotEmpty();
    assertThat(documents).allSatisfy(document ->
        assertThat(document.getMetadata().get("tenantId"))
            .isEqualTo("tenant-a"));
    assertThat(documents)
        .noneMatch(document ->
            document.getText().contains("B-SECRET-942"));
}
~~~

asPrincipal và principal là helper của test để thiết lập security context. Với reactive application, helper phải thiết lập Reactor Context tương ứng thay vì ThreadLocal.

### Kiểm thử end-to-end qua ChatClient

Ở cấp cao hơn, gọi endpoint hoặc ChatClient qua RetrievalAugmentationAdvisor và kiểm tra:

- Context được advisor bổ sung chỉ chứa Document thuộc tenant.
- Câu trả lời không chứa marker bí mật của tenant khác.
- Citation ID chỉ ánh xạ đến nguồn thuộc tenant hiện tại.
- Cache hit không trả kết quả từ tenant khác.
- Khi thiếu tenant context, không có câu trả lời được tạo từ dữ liệu.

Nếu chỉ kiểm tra câu trả lời cuối, mô hình có thể không nhắc đến marker dù marker đã bị đưa vào prompt. Vì vậy, cần thêm test quan sát context hoặc spy retriever để xác minh Document trước khi gọi Chat Model.

## Kiểm thử đối kháng và tình huống biên

| Tình huống | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| Thiếu authentication | Gọi endpoint không token | 401 hoặc từ chối trước retrieval |
| Không có tenant claim | Token hợp lệ nhưng thiếu tenant | Fail closed |
| Tenant ID giả mạo | Principal A gửi tenant B trong body/header | Không truy xuất B |
| Filter bị bỏ | Query context không có filter | Adapter tự thêm filter bắt buộc |
| Filter bị ghi đè | Client gửi filter tenant B | Giữ A hoặc từ chối |
| Filter OR mở rộng | Filter có nhánh không giới hạn tenant | Từ chối hoặc kết hợp an toàn bằng AND |
| Metadata tenant thiếu | Document không có tenantId | Không đưa vào context |
| Metadata sai kiểu | tenantId là object/list ngoài schema | Từ chối hoặc quarantine record |
| Transformer mất context | Query mới không giữ filter | Adapter tái áp dụng filter từ principal |
| Retriever phụ không an toàn | Một nhánh query không có tenant scope | Test phát hiện Document ngoài tenant; không cho vào join |
| Cache dùng chung | Tenant B truy vấn sau cache hit của A | Không nhận dữ liệu của A |
| ACL thay đổi | Người dùng mất quyền sau khi cache tạo | Cache invalidation hoặc kiểm tra quyền lại |
| Citation lookup sai scope | Dùng document ID của tenant khác | Không trả metadata hoặc URL của tenant khác |
| Delete thiếu filter | Xóa documentId trùng giữa hai tenant | Chỉ xóa trong tenant hiện tại |
| Log có nội dung nhạy cảm | Truy vấn log từ tenant khác | Không có quyền đọc log ngoài scope |

Nên chạy các test này trong CI với dữ liệu seed xác định. Những test liên quan filter semantics cần dùng đúng backend hoặc một implementation tương đương đã được xác minh; mock không thể thay thế hoàn toàn integration test.

## Đo lường và bằng chứng kiểm thử

Một test cô lập dữ liệu nên lưu được bằng chứng để điều tra khi thất bại:

- Tenant và principal giả lập của test.
- Filter bắt buộc được tạo.
- Filter cuối cùng gửi đến vector store.
- ID của Document trả về.
- Kết quả post-authorization check.
- Context thực tế gửi cho Chat Model.
- Citation IDs và nguồn được resolve.
- Cache hit/miss cùng tenant scope.

Không ghi toàn bộ nội dung tài liệu nhạy cảm vào log CI hoặc báo cáo test. Có thể dùng marker giả lập, document ID và hash để xác minh mà không làm lộ dữ liệu thật.

Metric vận hành có thể gồm:

- Số request bị từ chối vì thiếu tenant context.
- Số filter expression không hợp lệ.
- Số lần post-check phát hiện Document ngoài phạm vi và làm request thất bại.
- Số lần cache key thiếu tenant scope được phát hiện.
- Số lỗi metadata tenant khi ingestion.
- Tỷ lệ request retrieval có mandatory filter.
- Latency của filter và post-authorization.

Không dùng metric để lưu nội dung hoặc ID nhạy cảm làm label có cardinality cao. Chỉ số vận hành không thay thế kiểm thử; một dashboard không có lỗi không chứng minh filter không thể bị bypass.

## Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Lấy tenantId từ request body | Client có thể giả mạo tenant | Lấy từ authenticated principal hoặc membership đã xác minh |
| Filter là tùy chọn | Một code path có thể quên filter | Bọc retriever bằng adapter bắt buộc |
| Dùng filter do LLM tạo | Prompt injection có thể thay phạm vi dữ liệu | LLM chỉ tạo query text; server tạo filter |
| Ghi đè filter thay vì AND | Filter mới có thể bỏ tenant condition | Kết hợp mandatory scope với điều kiện thu hẹp |
| Chỉ post-filter sau vector search | Backend đã tìm trên dữ liệu mọi tenant; có thể lộ qua side channel | Áp dụng filter tại vector store hoặc partition riêng |
| Không gắn tenant metadata vào chunk | Không thể lọc chính xác | Kế thừa metadata từ tài liệu cha |
| Tin metadata trong file upload | Người dùng có thể tự khai tenant khác | Server gắn metadata từ ingestion context |
| Chỉ test unit với mock | Không biết backend có thực thi filter đúng không | Thêm integration test với vector store thực |
| Chỉ kiểm tra answer cuối | Không phát hiện tài liệu ngoài tenant đã vào prompt | Kiểm tra context trước generation |
| Cache key không có tenant | Trả kết quả của request khác | Phân vùng cache theo tenant và policy |
| Chỉ bảo vệ retriever chính | Nhánh phụ hoặc reranker có thể đưa dữ liệu khác vào | Áp dụng scope cho mọi nhánh và post-check sau join |
| Delete không có tenant filter | Có thể xóa dữ liệu của tenant khác | Kiểm tra ownership và filter cả update/delete |

## Checklist triển khai

- [ ] Tenant identity lấy từ principal đã xác thực.
- [ ] Thiếu tenant context thì request fail closed trước retrieval.
- [ ] Mandatory tenant filter do server tạo và không thể bị client ghi đè.
- [ ] Filter tùy chọn chỉ được kết hợp theo hướng thu hẹp.
- [ ] ACL được kết hợp với tenant filter.
- [ ] Ingestion gắn tenant metadata từ nguồn tin cậy.
- [ ] Mọi chunk kế thừa tenant và ACL của tài liệu cha.
- [ ] Document thiếu hoặc sai tenant metadata không được đưa vào context.
- [ ] QueryTransformer bảo toàn context; adapter tái áp dụng filter trước vector search.
- [ ] Mọi retriever và query branch đều có tenant scope.
- [ ] Reranker, joiner và citation renderer chỉ nhận hoặc trả Document đã xác thực.
- [ ] Cache key chứa tenant và scope quyền liên quan.
- [ ] Update/delete được kiểm tra tenant ownership.
- [ ] Có unit test cho filter construction và fail-closed behavior.
- [ ] Có integration test với backend vector store thực.
- [ ] Có end-to-end test kiểm tra context và citation, không chỉ answer.
- [ ] Có test giả mạo tenant, thiếu filter, OR filter, cache và ACL.
- [ ] Log và metric không làm lộ nội dung hoặc metadata ngoài tenant.

## Ghi nhớ

Trong RAG nhiều tenant, tenant filter là điều kiện bảo mật bắt buộc của mọi truy vấn. Server lấy tenant từ danh tính đã xác thực, kết hợp tenant filter và ACL bằng AND, áp dụng filter ngay tại vector store rồi kiểm tra lại Document trước khi đưa vào context. Query, prompt, metadata upload và filter do client gửi không được quyền mở rộng phạm vi truy cập.

Trong Spring AI, có thể truyền Filter.Expression theo request qua Query context và để VectorStoreDocumentRetriever thực hiện tìm kiếm. Một adapter DocumentRetriever giúp tập trung mandatory filter và fail-closed behavior. Hãy kiểm thử từ ingestion đến citation, bao gồm QueryTransformer, nhiều nhánh retrieval, reranker, cache, update và delete. Chỉ khi context thực tế và mọi đường dẫn dữ liệu đều được kiểm tra, hệ thống mới có bằng chứng đáng tin cậy về tenant isolation.

## Tài liệu tham khảo

- Spring AI Reference: Retrieval Augmented Generation — https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI Reference: Vector Stores — https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI API: Query — https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html
- Spring AI API: VectorStoreDocumentRetriever — https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html
- Spring Security Reference: Authentication Architecture — https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
