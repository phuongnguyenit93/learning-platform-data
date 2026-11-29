# Khóa cache gắn với quyền, nguồn dữ liệu và phiên bản pipeline

Cache giúp RAG giảm độ trễ, số lần gọi embedding/model và chi phí truy xuất. Nhưng một cache key chỉ dựa trên câu hỏi thường không đủ an toàn. Hai người dùng có thể gửi cùng một câu hỏi nhưng có quyền đọc khác nhau; cùng một tài liệu có thể đã được cập nhật; hoặc pipeline đã đổi embedding model, chunker, filter hay reranker. Nếu cache trả lại kết quả cũ mà không xét các thay đổi này, ứng dụng có thể tiết lộ dữ liệu ngoài quyền, dùng bằng chứng lỗi thời hoặc trả kết quả không còn tương thích với pipeline hiện tại.

Trong Spring AI RAG, cache cần gắn với **ngữ cảnh bảo mật**, **danh tính và phiên bản nguồn**, cùng **dấu vân tay cấu hình pipeline**. Mỗi loại cache có dữ liệu và điều kiện hợp lệ riêng: embedding cache lưu vector theo nội dung và model; retrieval cache lưu các nguồn/chunk đã xếp hạng theo query và quyền; answer cache lưu nội dung sinh theo context và model. Không nên dùng chung một key hoặc một chính sách TTL cho tất cả.

## 1. Vì sao cache key chỉ có query là không đủ?

Giả sử hai người dùng hỏi “Chính sách triển khai hiện tại là gì?”. Người A thuộc nhóm vận hành và được đọc runbook nội bộ; người B chỉ được đọc tài liệu công khai. Nếu cache dùng key hash của query, request của B có thể nhận lại danh sách tài liệu hoặc câu trả lời đã tạo cho A.

Ngay cả khi hai người có quyền giống nhau, nội dung có thể thay đổi. Tài liệu deployment-guide phiên bản v4 được cập nhật lên v5; cache vẫn giữ chunk của v4. Tương tự, việc đổi embedding model, chunk size, metadata filter hoặc reranker có thể làm thay đổi tập kết quả. Cache cũ không còn đại diện cho kết quả của pipeline mới.

| Điều kiện thay đổi | Nếu key không phản ánh thay đổi | Hậu quả |
|---|---|---|
| Tenant hoặc quyền người dùng | Dùng chung cache giữa các phạm vi truy cập | Rò rỉ dữ liệu chéo người dùng/tenant |
| ACL hoặc policy version | Quyền vừa bị thu hồi nhưng cache vẫn hit | Người dùng tiếp tục nhận dữ liệu đã mất quyền |
| Source version/corpus snapshot | Tài liệu được cập nhật hoặc thu hồi | Bằng chứng cũ hoặc nguồn không còn hợp lệ |
| Query transformation | Cùng câu gốc nhưng rewrite khác | Dùng nhầm kết quả retrieval |
| Embedding model/version | Vector query hoặc vector tài liệu thay đổi | So khớp không nhất quán |
| Chunker/parser/index schema | Nội dung chunk và metadata thay đổi | Cache tham chiếu chunk cũ hoặc sai vị trí |
| Retriever/reranker/filter/topK | Thứ hạng hoặc tập tài liệu thay đổi | Kết quả cache không tương ứng cấu hình mới |
| Prompt/model/generation policy | Cách sinh câu trả lời thay đổi | Trả câu trả lời cũ dù policy hoặc model đã đổi |

Cache hit chỉ có nghĩa là tìm thấy một entry theo key. Nó không chứng minh rằng principal hiện tại còn quyền đọc, nguồn vẫn hiện hành hoặc nội dung vẫn phù hợp với pipeline.

## 2. Phân biệt các lớp cache trong RAG

Trước khi thiết kế key, cần xác định cache đang lưu gì và ở bước nào.

| Loại cache | Giá trị lưu | Thành phần key quan trọng |
|---|---|---|
| Embedding cache | Vector của một đoạn text | Content fingerprint, embedding model/version, dimensions, preprocessing |
| Query transformation cache | Query đã rewrite hoặc expand | Query gốc, history/context cần thiết, transformer/prompt version, locale |
| Retrieval cache | Danh sách source/chunk reference cùng thứ hạng | Effective query, tenant, quyền/ACL revision, index generation, filter, retriever/reranker version, topK |
| Context cache | Các tài liệu đã chọn và format cho một request | Retrieval result fingerprint, source versions/locations, formatter/template version, token budget |
| Answer cache | Câu trả lời đã sinh | Security scope, evidence fingerprint, history fingerprint, prompt/model/generation/safety version |

Các lớp cache không thể thay thế nhau. Embedding cache không cần biết câu trả lời cuối cùng; retrieval cache không nên chứa một câu trả lời đã sinh; answer cache phải kiểm soát cả context và lịch sử hội thoại. Với dữ liệu nhạy cảm, có thể chỉ cache các reference đã xác minh rồi nạp nội dung từ nguồn có kiểm tra quyền ở mỗi request.

Một thiết kế thường an toàn hơn là cache retrieval references (source_id, source_version, chunk_id, rank/score) thay vì lưu toàn bộ nội dung chunk. Khi cache hit, ứng dụng kiểm tra quyền và hydrate nội dung từ kho nguồn hoặc vector store. Nếu cần cache text để giảm I/O, phải áp cùng phân vùng quyền, TTL, encryption, invalidation và kiểm tra ACL.

## 3. Xây dựng security scope từ danh tính đã xác thực

Cache key cần phản ánh phạm vi dữ liệu mà request được phép truy cập. Phạm vi này phải được tính ở server từ principal đã xác thực, group membership, tenant, ACL và policy. Không lấy tenant_id, role hoặc access group do client gửi trong query/body làm căn cứ phân quyền.

Một snapshot bảo mật có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| tenantId | Tenant hiện tại đã xác thực |
| scopeFingerprint | Fingerprint của tập quyền hiệu lực hoặc nhóm quyền tương đương |
| aclRevision | Revision của ACL/group membership dùng để kiểm tra |
| policyVersion | Phiên bản policy lọc tài liệu và truy cập |
| principalVersion | Revision danh tính/quyền nếu hệ thống có quản lý |

Không nhất thiết đưa raw user ID hoặc danh sách group nhạy cảm vào cache key. Có thể tạo fingerprint bằng HMAC trên biểu diễn canonical của phạm vi quyền. Ví dụ, scopeFingerprint = HMAC(key, tenant + sortedEffectivePermissions + policyVersion). HMAC giúp giảm nguy cơ suy ra group hoặc query từ key nếu cache key bị lộ. Cần có version cho HMAC key để hỗ trợ luân chuyển khóa.

scopeFingerprint cho phép các principal có cùng quyền hiệu lực dùng chung cache nếu policy cho phép. Nếu ứng dụng cần cách ly nghiêm ngặt theo từng người dùng, đưa thêm một principal fingerprint vào key. Quyết định chia sẻ cache là quyết định bảo mật và hiệu năng, cần được ghi rõ trong thiết kế.

## 4. Gắn source identity và version vào cache entry

Một tài liệu logic có thể thay đổi nội dung theo thời gian. Cache cần xác định chính xác phiên bản đã dùng.

Một source reference có thể gồm:

```java
record CachedSourceRef(
    String tenantId,
    String sourceId,
    String sourceVersion,
    String chunkId,
    String sectionId,
    Integer pageNumber,
    int rank,
    double score
) {}
```

sourceVersion nên là revision bất biến từ hệ thống nguồn, content version hoặc ingestion generation. Không dùng alias mutable như latest làm version vì cùng một alias có thể trỏ đến nội dung khác sau khi tài liệu cập nhật.

Retrieval cache cần có cách phát hiện corpus/index đã thay đổi. Có thể dùng:

- indexGeneration theo tenant hoặc collection, tăng khi ingest/update/delete nguồn.
- corpusSnapshotId bất biến cho một snapshot đã publish.
- Tag invalidation theo sourceId + sourceVersion để xóa entry chứa nguồn đã cập nhật/thu hồi.

Nếu dùng generation toàn collection, một thay đổi nhỏ có thể làm nhiều cache miss nhưng dễ bảo đảm nhất quán. Nếu dùng invalidation theo nguồn, tiết kiệm cache hơn nhưng cần duy trì chỉ mục ngược từ source đến cache entries. Có thể kết hợp generation theo collection với TTL ngắn hoặc event invalidation theo source.

Cache entry nên lưu sourceVersion và chunkId để khi hit có thể kiểm tra version vẫn tồn tại, chunk chưa bị thu hồi và ACL hiện tại vẫn cho phép đọc.

## 5. Tạo pipeline fingerprint

Pipeline fingerprint nhận diện cấu hình có ảnh hưởng đến kết quả. Khi một thành phần thay đổi, fingerprint thay đổi và cache cũ không còn được dùng nhầm.

Với retrieval cache, các thành phần thường cần đưa vào fingerprint:

- Query transformer ID/version và prompt template version.
- Embedding model/provider/version, vector dimensions và preprocessing.
- Corpus/index generation, chunker/parser/index schema version.
- Retriever type, similarity metric, threshold và candidate topK.
- Metadata filter, tenant scope và policy version.
- Hybrid fusion algorithm/weights và candidate depth.
- Reranker model/version và số lượng candidate đầu vào.
- Deduplication, source diversity và context selection policy nếu cache lưu kết quả sau các bước này.

Không cần đưa mọi cấu hình của ứng dụng vào key. Chỉ đưa các tham số có thể làm thay đổi giá trị cache. Ví dụ, đổi giao diện chat không nhất thiết làm retrieval cache mất hiệu lực; đổi filter ACL thì có.

Một fingerprint nên được tạo từ biểu diễn canonical, có version schema:

```java
record RetrievalPipelineConfig(
    String queryTransformerVersion,
    String embeddingModelVersion,
    int embeddingDimensions,
    String chunkerVersion,
    String indexSchemaVersion,
    String retrieverVersion,
    String filterPolicyVersion,
    String rerankerVersion,
    int candidateTopK,
    int finalTopK,
    String fusionVersion
) {}
```

Canonicalization phải sắp xếp key trong map, chuẩn hóa số và biểu diễn null/default rõ ràng. Nếu serialize object tùy tiện, thứ tự map hoặc khác biệt format có thể tạo fingerprint khác dù cấu hình tương đương, hoặc ngược lại làm mất một trường quan trọng. Tạo pipelineFingerprint bằng hash/HMAC trên canonical config cùng schema version.

## 6. Thiết kế key cho retrieval cache

Một retrieval key có thể có dạng:

```java
record RetrievalCacheKey(
    String tenantId,
    String scopeFingerprint,
    long aclRevision,
    String policyVersion,
    String queryFingerprint,
    String queryTransformerVersion,
    String indexGeneration,
    String pipelineFingerprint,
    int topK
) {}
```

Trong đó:

- queryFingerprint là HMAC của query hiệu lực sau query transformation và normalization.
- scopeFingerprint, aclRevision và policyVersion phân biệt các phạm vi quyền.
- indexGeneration xác định snapshot dữ liệu đang truy xuất.
- pipelineFingerprint xác định cấu hình retrieval.
- topK cần có nếu cache lưu danh sách đã cắt theo số lượng kết quả.

Nếu cache lưu candidate pool rộng hơn rồi áp dụng rerank/topK ở bước sau, key và entry phải phản ánh đúng ranh giới cache. Ví dụ, cache candidate top 100 không cần key finalTopK=5 nếu bước rerank sau đó có thể chọn các cutoff khác; nhưng key vẫn cần candidate depth và retriever config.

Query fingerprint không nên là SHA-256 thuần của câu hỏi nhạy cảm nếu cache key có thể bị đọc. Một người có thể thử dictionary attack với các câu hỏi phổ biến. Dùng HMAC với secret được quản lý, không log key nguyên bản và luân chuyển khóa có version. HMAC không thay thế mã hóa cache value hoặc kiểm soát truy cập kho cache.

## 7. Query transformation phải nằm trước hoặc được phản ánh trong key

Một câu hỏi gốc có thể được rewrite khác nhau tùy history hoặc phiên bản transformer. Ví dụ:

- Câu gốc: “Nếu nó thất bại thì sao?”
- Query hiệu lực: “Cần xử lý thế nào khi readiness probe thất bại?”

Nếu retrieval cache chỉ dùng câu gốc, hai conversation có thể vô tình chia sẻ kết quả dù đại từ nó trỏ đến hai chủ thể khác nhau. Có hai cách:

1. Tạo cache key từ query hiệu lực sau transformation, cộng transformer version.
2. Nếu cache kết quả transformation, key của cache đó phải gồm query gốc, history/context fingerprint, locale, transformer model/prompt version và các tham số liên quan.

Không đưa toàn bộ history thô vào cache key. Có thể tạo history fingerprint từ phần message cần thiết đã canonicalize và HMAC. Với hội thoại có dữ liệu nhạy cảm, chỉ cache query transformation khi có chính sách rõ ràng về retention và isolation.

## 8. Kiểm tra quyền lại khi cache hit

Cache key chứa ACL revision giúp tránh dùng entry được tạo dưới revision quyền cũ. Tuy nhiên, vẫn cần kiểm tra quyền khi lấy kết quả vì event invalidation có thể đến trễ, cache replica có thể chưa đồng bộ hoặc ACL có thay đổi ngoài luồng.

Quy trình retrieval cache hit:

1. Xác thực principal và lấy security snapshot hiện tại từ server.
2. Tạo key theo tenant, scope fingerprint, ACL revision và policy version hiện tại.
3. Đọc cache entry.
4. Xác minh entry thuộc index generation và pipeline fingerprint hiện hành.
5. Kiểm tra từng source reference còn tồn tại, đúng version và người dùng hiện tại được quyền đọc.
6. Nếu một reference không hợp lệ, loại bỏ entry hoặc chạy lại retrieval trong scope hiện tại; không trả phần kết quả đã cache một cách mù quáng.
7. Hydrate nội dung từ nguồn đã xác minh và mới đưa vào context.

Nếu ACL service không thể xác minh quyền, không nên coi cache hit là bằng chứng cho phép truy cập. Với dữ liệu nhạy cảm, fail closed hoặc trả lỗi tạm thời theo policy. TTL ngắn không thay thế kiểm tra quyền tại thời điểm sử dụng.

### Ví dụ luồng cache an toàn

```mermaid
flowchart TD
    A[Request] --> B[Xác thực principal]
    B --> C[Lấy security snapshot]
    C --> D[Tạo cache key]
    D --> E{Cache hit?}
    E -->|Không| F[Retrieval có filter server-side]
    E -->|Có| G[Kiểm tra index generation và pipeline]
    G --> H[Re-authorize source references]
    H --> I{Tất cả còn hợp lệ?}
    I -->|Không| F
    I -->|Có| J[Hydrate đúng source version]
    F --> K[Lưu source references]
    K --> J
    J --> L[Context augmentation]
```

## 9. Ví dụ service cache retrieval trong ứng dụng Spring AI

Spring AI cung cấp DocumentRetriever/VectorStore để truy xuất tài liệu, nhưng không nên giả định mọi vector store cache tự động hiểu tenant, ACL và pipeline version của ứng dụng. Có thể đặt một lớp cache ở quanh retriever và để authorization/hydration do ứng dụng kiểm soát.

Ví dụ dưới đây thể hiện hợp đồng ứng dụng. SecurityContextProvider, AuthorizedSourceLoader và CacheStore là abstraction do dự án định nghĩa; chúng không phải API built-in của Spring AI.

```java
record SecuritySnapshot(
    String tenantId,
    String scopeFingerprint,
    long aclRevision,
    String policyVersion
) {}

interface SecurityContextProvider {
    SecuritySnapshot currentSnapshot(AuthenticatedPrincipal principal);
    boolean canRead(
        AuthenticatedPrincipal principal,
        CachedSourceRef source
    );
}

interface CacheStore<K, V> {
    Optional<V> get(K key);
    void put(K key, V value);
    void evict(K key);
}

interface AuthorizedSourceLoader {
    List<Document> loadExactVersions(
        AuthenticatedPrincipal principal,
        List<CachedSourceRef> references
    );
}
```

Service orchestration:

```java
public List<Document> retrieve(
        AuthenticatedPrincipal principal,
        String effectiveQuery) {

    SecuritySnapshot security = securityContext.currentSnapshot(principal);
    RetrievalCacheKey key = keyFactory.create(
        security,
        effectiveQuery,
        pipelineFingerprint,
        indexGeneration,
        finalTopK
    );

    List<CachedSourceRef> references = cache.get(key)
        .orElseGet(() -> {
            List<Document> documents = securedRetriever.retrieve(
                effectiveQuery,
                security
            );
            List<CachedSourceRef> refs = referencesFrom(documents);
            cache.put(key, refs);
            return refs;
        });

    boolean allStillAuthorized = references.stream()
        .allMatch(ref -> securityContext.canRead(principal, ref));

    if (!allStillAuthorized) {
        cache.evict(key);
        SecuritySnapshot refreshed = securityContext.currentSnapshot(principal);
        return retrieveAfterCacheInvalidation(
            principal, effectiveQuery, refreshed
        );
    }

    return sourceLoader.loadExactVersions(principal, references);
}
```

Đây là pseudocode để mô tả thứ tự kiểm soát; cần bổ sung xử lý lỗi, concurrency và giới hạn retry phù hợp. securedRetriever phải áp filter từ security snapshot vào truy vấn vector/keyword ở server. referencesFrom chỉ lưu nguồn và chunk đã được xác minh. loadExactVersions phải kiểm tra quyền trước khi trả nội dung. Khi quyền thay đổi, không được retry vô hạn; hãy giới hạn một lần refresh hoặc trả lỗi nếu policy snapshot tiếp tục thay đổi.

Một chi tiết quan trọng: khi cache entry chứa top-k references mà một nguồn bị thu hồi, chỉ lọc bỏ nguồn đó có thể làm danh sách còn ít hơn top-k và bỏ lỡ kết quả hợp lệ tiếp theo. Vì vậy, trong nhiều trường hợp cần bỏ entry và chạy lại retrieval với quyền hiện tại thay vì chỉ xóa một item khỏi list.

## 10. Cache embedding theo nội dung và model version

Embedding cache có thể giảm chi phí khi cùng nội dung được xử lý nhiều lần. Key cần phân biệt nội dung và embedding model:

```java
record EmbeddingCacheKey(
    String tenantId,
    String contentFingerprint,
    String embeddingModelId,
    String embeddingModelVersion,
    int dimensions,
    String preprocessingVersion
) {}
```

contentFingerprint nên được tạo từ canonical text sau preprocessing và có thể dùng HMAC để tránh lộ hash dễ đoán. Nếu cùng nội dung được embed bởi hai model hoặc hai version khác nhau, phải tạo entry khác. Dimension, normalization và preprocessing cũng có thể ảnh hưởng vector.

Có thể chia sẻ embedding giữa tenant nếu tổ chức đã đánh giá quyền riêng tư, khả năng suy luận nội dung và rủi ro timing/deduplication. Mặc định an toàn hơn là phân vùng cache theo tenant. Không dùng việc hai tài liệu có cùng hash làm căn cứ để cho phép người dùng tenant này đọc tài liệu của tenant khác.

Embedding cũng có thể tiết lộ thông tin về nội dung hoặc được xem là dữ liệu nhạy cảm theo chính sách. Cache value cần kiểm soát truy cập, mã hóa khi lưu/truyền, retention và xóa tương ứng khi nguồn bị thu hồi.

## 11. Cache answer cần key chặt hơn retrieval cache

Answer cache chứa văn bản do mô hình sinh, có thể bao gồm dữ liệu cá nhân, thông tin nội bộ hoặc citation. Key chỉ dựa trên query và retrieval references là chưa đủ.

Một answer cache key có thể cần:

- Tenant và security scope fingerprint, ACL revision, policy version.
- Query fingerprint và conversation/history fingerprint nếu câu trả lời phụ thuộc lịch sử.
- Evidence fingerprint gồm source ID, version, chunk/location và thứ tự context.
- Context formatter/template version và system prompt version.
- Chat model/provider/version, generation parameters và safety policy version.
- Citation registry version và output schema version.

Nếu câu trả lời được cache, mỗi hit vẫn phải re-authorize evidence references, xác minh source version và kiểm tra citation mapping của response. Không dùng citation ID [S1] của một response cũ làm định danh toàn cục; phải giữ response_id + citation_id.

Với nội dung nhạy cảm, câu hỏi cá nhân hóa hoặc hội thoại có history phức tạp, lựa chọn an toàn có thể là không cache answer. Có thể cache retrieval references hoặc embedding để tiết kiệm chi phí mà vẫn sinh câu trả lời mới trong security scope hiện tại.

## 12. TTL, invalidation và thu hồi quyền

TTL xác định entry tồn tại tối đa bao lâu. Nó hữu ích để giới hạn dữ liệu cũ nhưng không bảo đảm quyền bị thu hồi được áp dụng ngay.

| Sự kiện | Cách invalidation nên thực hiện |
|---|---|
| ACL/group membership thay đổi | Tăng aclRevision, đổi scope fingerprint hoặc evict theo principal/group |
| Policy truy cập thay đổi | Tăng policyVersion để cache key mới không dùng entry cũ |
| Tài liệu cập nhật | Tăng source version/index generation; evict entry có source cũ |
| Tài liệu bị thu hồi/xóa | Evict references và answer cache phụ thuộc; re-authorize khi hit |
| Reindex hoặc đổi chunker | Tăng index generation/chunking version |
| Đổi embedding model | Namespace/key mới cho embedding và index; re-embed theo kế hoạch |
| Đổi query transformer/reranker | Pipeline fingerprint mới |
| Đổi prompt/model/safety policy | Answer cache namespace mới |
| Thay đổi quyền theo thời gian | Kiểm tra quyền tại thời điểm dùng, không chỉ tại thời điểm cache được tạo |

Nên kết hợp:

- **Versioned key:** entry cũ không còn được tìm thấy sau khi revision đổi.
- **Event invalidation:** xóa sớm entry bị ảnh hưởng.
- **TTL:** giới hạn thời gian sống của entry còn sót hoặc event bị bỏ lỡ.
- **Authorization on hit:** xác minh quyền thực tế trước khi trả nội dung.

Đối với tài liệu bị thu hồi hoặc quyền bị rút, không dùng stale-while-revalidate để tiếp tục phục vụ nội dung nhạy cảm. Cơ chế phục vụ stale có thể phù hợp với dữ liệu công khai ít thay đổi, nhưng không nên vượt qua policy thu hồi hoặc ACL.

## 13. Tránh cache poisoning

Cache poisoning xảy ra khi dữ liệu sai hoặc không đáng tin được ghi vào cache rồi được tái sử dụng cho nhiều request. Trong RAG, nguồn gây poisoning có thể là query do người dùng điều khiển, metadata giả, retriever trả kết quả sai hoặc lỗi phân vùng key.

Biện pháp:

- Chỉ ghi cache sau khi retrieval hoàn tất và kết quả đã qua kiểm tra quyền/provenance.
- Không nhận tenant, ACL scope, source version hoặc pipeline version từ payload không tin cậy.
- Dùng canonicalization để tránh key collision do format không thống nhất.
- Không cho client tự chỉ định cache key hoặc cache namespace.
- Kiểm tra source references có thuộc đúng tenant/index generation.
- Giới hạn kích thước entry và số key theo principal/tenant.
- Không cache lỗi tạm thời như kết quả rỗng vĩnh viễn; negative cache cần TTL ngắn.
- Có version và audit event cho cache write/invalidation.

Nếu dùng LLM để rewrite query, kết quả rewrite cũng là dữ liệu đầu vào có thể bị ảnh hưởng bởi history hoặc injection. Không để query transformer tự thay đổi security filter. Chỉ query text được cache; quyền vẫn phải do server xây dựng độc lập.

## 14. Cache stampede và tính nhất quán phân tán

Khi một key phổ biến hết hạn, nhiều request đồng thời có thể gọi retriever/model cùng lúc. Hiện tượng này gọi là cache stampede và có thể làm tăng tải hoặc chi phí đột biến.

Các biện pháp:

- Single-flight/in-flight deduplication để một request tính giá trị, request khác chờ kết quả.
- Lock phân tán có timeout khi chạy nhiều instance.
- TTL jitter để tránh nhiều entry hết hạn cùng thời điểm.
- Refresh trước hạn cho dữ liệu công khai hoặc không nhạy cảm.
- Giới hạn concurrency và fallback có kiểm soát.
- Negative caching ngắn cho trường hợp không có kết quả, nhưng phải phân biệt “không có kết quả” với “không có quyền”.

Trong hệ thống phân tán, invalidation event có thể đến trễ hoặc mất. Dùng revision/generation trong key giúp instance khác tự bỏ qua entry cũ ngay khi đọc được revision mới. Với dữ liệu nhạy cảm, cần đọc revision từ nguồn đủ nhất quán hoặc kiểm tra quyền độc lập; không dựa vào một local cache revision có thể stale.

## 15. Chọn TTL theo loại cache

Không có một TTL phù hợp cho mọi cache. Thời hạn cần dựa trên tốc độ thay đổi dữ liệu, mức nhạy cảm và khả năng invalidation.

| Loại cache | TTL khởi điểm minh họa | Điều kiện quan trọng |
|---|---:|---|
| Embedding theo content hash/version | Dài hoặc theo retention nguồn | Model/preprocessing version phải nằm trong key; xóa theo policy nguồn |
| Query transformation | Ngắn | History/query transformer version và security scope được phản ánh |
| Retrieval references | Ngắn đến trung bình | ACL revision, index generation và re-authorization khi hit |
| Context đã format | Ngắn | Source version, formatter version, token budget và quyền |
| Answer cache | Ngắn hoặc không bật | Re-authorize evidence, history, model/prompt/safety version |
| Negative retrieval result | Rất ngắn | Không nhầm empty result với access denied hoặc lỗi provider |

Các khoảng thời gian cụ thể phải được chọn theo SLA freshness và khả năng invalidation của hệ thống. Với ACL và tài liệu bị thu hồi, revision/event và re-authorization mới là cơ chế chính; TTL chỉ là lớp dự phòng.

## 16. Tích hợp cache với Spring Cache, Caffeine hoặc Redis

Spring Cache abstraction có thể giúp chuẩn hóa thao tác cache và cho phép thay provider, nhưng ứng dụng vẫn phải định nghĩa key đúng. @Cacheable không tự biết tenant, ACL revision, source version hoặc pipeline fingerprint.

Ví dụ dùng Caffeine làm local cache cho retrieval references:

```java
Cache<RetrievalCacheKey, List<CachedSourceRef>> retrievalCache =
    Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(3))
        .recordStats()
        .build();
```

Khi dùng annotation:

```java
@Cacheable(
    cacheNames = "rag-retrieval",
    key = "#cacheKey",
    unless = "#result == null"
)
public List<CachedSourceRef> retrieveReferences(
        RetrievalCacheKey cacheKey,
        String effectiveQuery) {
    // Chỉ trả source references đã được retriever và policy kiểm tra.
    return securedRetrieval.execute(cacheKey, effectiveQuery);
}
```

Method này chỉ minh họa cấu trúc. Không dùng cacheKey do client truyền trực tiếp; service phải tạo key từ security snapshot đã xác thực. Cũng cần tránh self-invocation trong Spring proxy nếu trông đợi @Cacheable được áp dụng. Với key phức tạp, custom KeyGenerator hoặc service cache tường minh có thể dễ audit hơn.

Redis phù hợp khi nhiều instance cần dùng chung cache. Cần thiết kế:

- Prefix/namespace theo ứng dụng, môi trường và cache schema version.
- Key chứa security/pipeline fingerprint đã canonicalize.
- TTL được đặt ở server và có giới hạn tối đa.
- TLS, authentication, network isolation và ACL cho Redis.
- Serialization an toàn, schema version và giới hạn payload.
- Không dùng Java native deserialization với dữ liệu cache không tin cậy.
- Invalidation channel/event có retry và quan sát trạng thái.
- Encryption hoặc bảo vệ dữ liệu nhạy cảm theo yêu cầu tổ chức.

Không để Redis key/value chứa raw prompt, raw query, tên người dùng hoặc nội dung tài liệu nếu không cần. Cache là một kho dữ liệu thứ cấp và phải được bảo vệ tương đương với dữ liệu nó giữ.

## 17. Cache key builder và canonical fingerprint

Để tránh mỗi service tự ghép key theo cách khác nhau, hãy tập trung hóa logic trong một key factory có version.

```java
final class RetrievalCacheKeyFactory {

    private final FingerprintService fingerprints;

    RetrievalCacheKey create(
            SecuritySnapshot security,
            String effectiveQuery,
            String queryTransformerVersion,
            String indexGeneration,
            String pipelineFingerprint,
            int topK) {

        return new RetrievalCacheKey(
            security.tenantId(),
            security.scopeFingerprint(),
            security.aclRevision(),
            security.policyVersion(),
            fingerprints.hmac(effectiveQuery),
            queryTransformerVersion,
            indexGeneration,
            pipelineFingerprint,
            topK
        );
    }
}
```

FingerprintService phải dùng HMAC key được quản lý an toàn, hỗ trợ key version và constant-time handling khi so sánh nếu có phép so sánh secret. Query nên được normalize theo policy đã định nghĩa; không lowercase hoặc xóa dấu câu nếu việc đó có thể thay đổi ý nghĩa retrieval. Canonicalization của query phải giống với bước tạo query hiệu lực được đánh giá.

Key schema cần có version, ví dụ prefix rag:retrieval:v3:. Khi thay đổi cấu trúc key hoặc thuật toán fingerprint, tăng version để không diễn giải nhầm entry cũ.

## 18. Kiểm thử cache correctness và bảo mật

Test cache không chỉ xác minh hit/miss. Cần chứng minh request có quyền khác, source version khác hoặc pipeline version khác không dùng chung entry sai.

| Kịch bản | Kết quả cần xác minh |
|---|---|
| Hai tenant hỏi cùng query | Key khác nhau và không chia sẻ source references |
| Hai principal có quyền khác nhau | Scope fingerprint khác hoặc re-authorization chặn nguồn ngoài quyền |
| ACL bị thu hồi sau khi cache write | Cache hit không trả nội dung đã mất quyền |
| Source version tăng từ v4 lên v5 | Entry v4 không được dùng như kết quả hiện hành |
| Source bị xóa/quarantine | Reference bị invalidated hoặc re-authorization từ chối |
| Embedding model đổi version/dimensions | Embedding cache key khác |
| Chunker/index schema đổi | Retrieval cache miss theo index/pipeline generation mới |
| Reranker hoặc topK đổi | Cache entry phản ánh cấu hình mới |
| Query rewrite phụ thuộc history | History/effective query fingerprint phân biệt đúng |
| Cache provider restart/evict | Hệ thống chạy lại retrieval an toàn, không dùng default scope |
| ACL service unavailable | Không trả cache nhạy cảm nếu không thể xác minh quyền |
| Hai request cùng key đồng thời | Chỉ một computation hoặc concurrency được giới hạn |
| Cache entry bị sửa/serialize lỗi | Validation phát hiện schema hoặc provenance không hợp lệ |
| Negative cache | Không cache nhầm access denied hoặc provider error thành “không có tài liệu” |

### Ví dụ test thu hồi quyền

```java
@Test
void cachedReferencesAreNotReturnedAfterAccessIsRevoked() {
    AuthenticatedPrincipal principal = principalWithGroup("ops");
    String query = "Quy trình triển khai production là gì?";

    retrievalService.retrieve(principal, query); // populate cache
    accessPolicy.revoke(principal, "deployment-guide");

    List<Document> documents = retrievalService.retrieve(principal, query);

    assertThat(documents)
        .noneMatch(doc ->
            "deployment-guide".equals(
                doc.getMetadata().get("source_id")
            )
        );
}
```

accessPolicy và retrievalService là thành phần ứng dụng trong ví dụ. Test cần kiểm tra cả đường cache hit, không chỉ xóa cache thủ công trước lần gọi thứ hai. Nếu policy revision được tăng khi revoke, test nên xác nhận key mới được tạo; đồng thời test re-authorization để phát hiện lỗi event propagation.

### Ví dụ test pipeline version

```java
@Test
void changingPipelineFingerprintCausesCacheMiss() {
    RetrievalCacheKey oldKey = keyFactory.create(
        securitySnapshot, effectiveQuery, "rewrite-v2",
        "index-41", "pipeline-a", 8
    );
    RetrievalCacheKey newKey = keyFactory.create(
        securitySnapshot, effectiveQuery, "rewrite-v2",
        "index-41", "pipeline-b", 8
    );

    assertThat(oldKey).isNotEqualTo(newKey);
}
```

Test này chỉ kiểm tra tính phân biệt của key. Integration test cần chứng minh request thực sự dùng key mới khi config được rollout và không đọc entry namespace cũ.

## 19. Đo hiệu quả cache mà không hy sinh bảo mật

Cache hit rate cao không đồng nghĩa cache tốt. Một cache có thể đạt hit rate cao vì đang phục vụ dữ liệu cũ hoặc chia sẻ entry quá rộng. Cần theo dõi hiệu năng cùng guardrail bảo mật.

| Metric | Ý nghĩa |
|---|---|
| cache_hit_rate theo cache type | Tỷ lệ hit của embedding/retrieval/context/answer |
| cache_miss_reason | Miss do TTL, ACL revision, source update, pipeline version hoặc key schema |
| cache_revalidation_failure | Entry bị từ chối sau khi kiểm tra quyền/nguồn |
| cache_invalidation_lag | Độ trễ từ event thay đổi đến khi entry bị loại |
| cache_stale_reference_rate | Tỷ lệ entry trỏ đến source/version không còn hiện hành |
| cache_load_latency | Thời gian đọc và hydrate từ cache |
| recompute_latency | Thời gian tính lại khi miss |
| embedding/model_calls_saved | Số lần gọi được tránh nhờ cache |
| cache_memory_bytes | Dung lượng cache theo loại |
| stampede_waiters | Số request phải chờ cùng một key |
| cross_scope_cache_denial | Lần hit bị chặn do scope/ACL không phù hợp; mục tiêu không có dữ liệu bị trả sai |

Không đưa raw query, principal ID, source title hoặc cache key đầy đủ vào metric label. Dùng label có cardinality thấp như cache_type, provider, result và reason. Chi tiết request cần điều tra nên được liên kết bằng trace ID trong audit store có quyền hạn chế.

## 20. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Key chỉ là hash(query) | Chia sẻ dữ liệu giữa tenant hoặc quyền khác nhau | Thêm tenant, scope fingerprint, ACL revision và policy version |
| Key có tenant nhưng không có ACL | Người dùng cùng tenant có thể có quyền khác nhau | Thêm effective permission fingerprint và re-authorize |
| Chỉ dùng TTL để xử lý revoke | Dữ liệu vẫn được trả trong thời gian TTL | Versioned key, event invalidation và authorization on hit |
| Cache không có source version | Dùng bằng chứng cũ sau cập nhật | Lưu source version/index generation và hydrate exact version |
| Không đưa pipeline config vào key | Dùng kết quả của retriever/reranker cũ | Pipeline fingerprint và cache schema version |
| Query gốc làm key dù rewrite phụ thuộc history | Dùng nhầm retrieval result giữa các hội thoại | Key theo effective query hoặc history fingerprint |
| Cache toàn bộ Document không re-authorize | Nội dung nhạy cảm nằm sẵn trong entry | Cache reference, kiểm tra quyền rồi hydrate |
| Dùng latest trong source reference | Citation hoặc context có thể trỏ sang version khác | Gắn immutable source version |
| Cache answer chỉ theo query | Trả câu trả lời của model/context/policy cũ | Key theo evidence, history, prompt, model và safety version |
| Invalidation event không có revision | Instance khác tiếp tục dùng entry cũ | Revision/generation trong key và reconciliation |
| Cache key do client cung cấp | Cache poisoning hoặc truy cập entry không đúng scope | Tạo key ở server từ principal và config |
| Chia sẻ embedding cache giữa tenant không đánh giá | Rủi ro liên kết hoặc suy luận dữ liệu | Phân vùng theo tenant mặc định; chỉ chia sẻ khi được phê duyệt |

## 21. Quy trình triển khai

1. Liệt kê các cache layer và xác định chính xác value được lưu.
2. Xác định principal, tenant, effective permission scope, ACL revision và policy version.
3. Xác định source version, index generation và cơ chế update/delete/quarantine.
4. Tạo pipeline fingerprint từ những cấu hình thực sự ảnh hưởng kết quả.
5. Canonicalize query/config và tạo HMAC fingerprint với key version được quản lý.
6. Tạo key riêng cho embedding, query transform, retrieval, context và answer cache.
7. Ưu tiên cache source references; re-authorize và hydrate đúng version khi hit.
8. Kết hợp versioned key, event invalidation, TTL và authorization on hit.
9. Xử lý cache stampede, negative caching và lỗi policy service.
10. Viết test cho tenant isolation, ACL revoke, source update, pipeline change và history-dependent query.
11. Theo dõi hit rate, stale reference, invalidation lag, denial và chi phí tiết kiệm.
12. Rollout theo canary; khi đổi key schema hoặc pipeline, tăng namespace version và theo dõi cache miss/recompute.

Một cache tốt giúp tiết kiệm thời gian và chi phí mà vẫn giữ nguyên các bất biến bảo mật của retrieval. Cache key cần mô tả đúng ngữ cảnh đã tạo ra kết quả: ai được phép đọc, nguồn và phiên bản nào đã được dùng, pipeline nào đã xử lý query. Khi cache hit, ứng dụng vẫn phải xác minh quyền và tính hiện hành trước khi đưa dữ liệu vào context. TTL và hit rate chỉ là công cụ vận hành; chúng không thay thế kiểm soát truy cập.

## Tài liệu tham khảo

- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html)
- [Caffeine — High performance Java caching library](https://github.com/ben-manes/caffeine)
- [Redis — Cache invalidation](https://redis.io/glossary/cache-invalidation/)
- [Redis — Client-side caching](https://redis.io/docs/latest/develop/clients/client-side-caching/)
- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
