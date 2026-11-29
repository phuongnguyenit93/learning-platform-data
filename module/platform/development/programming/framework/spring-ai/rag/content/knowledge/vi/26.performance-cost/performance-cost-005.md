# Cache embedding, kết quả truy xuất và câu trả lời đúng phạm vi

Một ứng dụng Retrieval-Augmented Generation (RAG) thường lặp lại nhiều thao tác tốn thời gian hoặc chi phí: tạo embedding cho cùng một đoạn văn, tìm kiếm cùng một câu hỏi, rerank cùng một tập kết quả hoặc gọi LLM để trả lời một yêu cầu đã được xử lý trước đó. Cache có thể giảm độ trễ và chi phí, nhưng cache sai phạm vi có thể trả dữ liệu của tenant khác, dùng kết quả từ phiên bản tài liệu cũ hoặc hiển thị câu trả lời không còn đúng với bằng chứng hiện tại.

Trong RAG, không có một cache key chung cho toàn bộ pipeline. Embedding phụ thuộc vào nội dung và cấu hình embedding model; kết quả retrieval phụ thuộc vào query, index, filter quyền và cấu hình tìm kiếm; câu trả lời phụ thuộc vào câu hỏi, hội thoại, bằng chứng, prompt, model và chính sách. Mỗi tầng cần key, TTL, quy tắc invalidation và kiểm tra quyền riêng.

Bài học này trình bày cache-aside cho ba tầng embedding, retrieval và answer; thiết kế key có tenant/access scope; xử lý cập nhật tài liệu và thu hồi quyền; tích hợp với các abstraction Spring AI; đồng thời đo hit rate, token tiết kiệm và chi phí vận hành để xác định cache có thực sự đem lại lợi ích hay không.

## 1. Cache nằm ở đâu trong pipeline RAG?

Một pipeline phổ biến có thể được biểu diễn như sau:

```mermaid
flowchart TD
    A[Request và danh tính đã xác thực] --> B[Chuẩn hóa / Query transformation]
    B --> C{Embedding cache}
    C -->|Hit| D[Vector truy vấn đã lưu]
    C -->|Miss| E[EmbeddingModel]
    E --> F[Lưu embedding]
    F --> D
    D --> G{Retrieval cache}
    G -->|Hit| H[Chunk references]
    G -->|Miss| I[VectorStore / Search]
    I --> J[Lưu references và scores]
    J --> H
    H --> K[Rehydrate và kiểm tra quyền hiện tại]
    K --> L[Post-processing / Context augmentation]
    L --> M{Answer cache}
    M -->|Hit hợp lệ| N[Response đã lưu]
    M -->|Miss| O[Chat model]
    O --> P[Lưu response và citations]
    P --> N
```

Ba tầng cache giải quyết các chi phí khác nhau:

| Tầng | Giá trị lưu | Tác vụ được tránh hoặc giảm | Phụ thuộc quan trọng |
|---|---|---|---|
| Embedding cache | Vector embedding | Gọi embedding model hoặc tính vector lại | Text chuẩn hóa, model/revision, dimensions, preprocessing |
| Retrieval cache | Danh sách chunk/document reference và điểm xếp hạng | Truy vấn vector store/search engine, có thể cả reranker nếu cache sau rerank | Query, tenant/ACL, filter, index generation, topK, threshold, reranker |
| Answer cache | Response, structured claims và citation references | Gọi chat model để sinh câu trả lời | Query, topic/history, evidence, prompt, model, generation options, policy |

Cache cần được đặt tại ranh giới của tác vụ mà nó muốn tránh. Ví dụ, cache embedding đặt quanh `EmbeddingModel`; cache retrieval đặt quanh `DocumentRetriever` hoặc search service; cache câu trả lời đặt ở application service điều phối `ChatClient`. Cache ở một tầng không tự động thay thế cache ở tầng khác.

## 2. Cache-aside và các chính sách cơ bản

Cache-aside là mẫu phổ biến: ứng dụng kiểm tra cache trước; nếu không có dữ liệu, gọi nguồn chính, sau đó lưu kết quả vào cache.

```text
value = cache.get(key)
if value exists and is valid:
    return value

value = loadFromSourceOfTruth()
cache.put(key, value, ttl)
return value
```

Các lựa chọn thường gặp:

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Cache-aside | Ứng dụng tự đọc cache, miss thì đọc nguồn và ghi cache | Phần lớn truy vấn RAG, dễ kiểm soát key và quyền |
| Write-through | Khi ghi dữ liệu nguồn, cập nhật cache đồng thời | Dữ liệu cần cache nhất quán ngay sau write và có thể quản lý transaction |
| Write-behind | Ghi cache trước, đồng bộ nguồn sau | Một số hệ thống throughput cao; cần xử lý rủi ro mất dữ liệu và thứ tự |
| Refresh-ahead | Làm mới cache trước khi hết hạn | Kết quả phổ biến, chi phí tính lại cao và có thể dự đoán nhu cầu |
| Stale-while-revalidate | Trả dữ liệu cũ trong lúc làm mới nền | Chỉ dùng khi dữ liệu cũ vẫn an toàn và chấp nhận được |

Với RAG có phân quyền, cache-aside thường dễ kiểm soát hơn. Stale-while-revalidate không được phép trả tài liệu đã bị thu hồi quyền hoặc câu trả lời dựa trên chính sách đã thay đổi. Một số dữ liệu có thể chấp nhận stale trong vài phút; trạng thái ACL, tenant và classification thường cần kiểm tra theo policy mới nhất.

## 3. Thiết kế cache key: nguyên tắc chung

Cache key phải chứa mọi yếu tố có thể làm thay đổi kết quả. Nếu thiếu một yếu tố, hai request khác nhau có thể dùng chung entry dù kết quả đúng phải khác nhau.

Một key an toàn nên có:

- **Namespace và schema version:** phân biệt loại cache và phiên bản cấu trúc key.
- **Tenant/access scope:** tenant và phạm vi quyền hiệu lực do server xác định.
- **Input fingerprint:** hash của nội dung/query đã chuẩn hóa.
- **Model/index/config version:** phiên bản thành phần tạo ra kết quả.
- **Policy version:** phiên bản quy tắc quyền, filter hoặc prompt.
- **Request options:** các tham số ảnh hưởng kết quả như topK, threshold, locale hoặc response format.

Không nên dùng nguyên câu hỏi hoặc nội dung tài liệu làm key hiển thị trong Redis/Memcached. Hãy tạo fingerprint bằng hash ổn định. Hash không phải mã hóa; nếu nội dung có entropy thấp, hash có thể bị dò. Với dữ liệu nhạy cảm, dùng HMAC với secret quản lý ở server hoặc partition cache phù hợp.

Một cách biểu diễn tổng quát:

```text
cache-key = namespace + schema-version + hash(canonical-input-and-scope)
```

Chuẩn hóa key phải ổn định. Nếu normalize query thay đổi cách viết nhưng không giữ ý nghĩa, hai request khác nhau có thể va vào cùng entry. Nếu không normalize, các biến thể khoảng trắng hoặc Unicode có thể làm giảm hit rate. Hãy định nghĩa canonicalization theo từng tầng và version hóa nó.

## 4. Cache embedding

Embedding của một chuỗi được xác định bởi nội dung đầu vào và cấu hình model. Cùng một text nhưng dùng model khác, model revision khác, dimensions khác hoặc preprocessing khác có thể tạo vector khác. Vì vậy, chỉ dùng `hash(text)` làm cache key là chưa đủ.

### 4.1. Thành phần của embedding cache key

Key nên bao gồm:

| Thành phần | Lý do |
|---|---|
| `tenantNamespace` hoặc data scope | Ngăn cache chia sẻ ngoài phạm vi được cho phép; giảm khả năng suy luận sự tồn tại của dữ liệu tenant khác |
| `embeddingProvider` và `modelId` | Hai model có không gian vector khác nhau |
| `modelRevision` hoặc deployment version | Cùng tên model nhưng deployment có thể được cập nhật |
| `dimensions` | Vector có số chiều khác nhau không tương thích |
| `preprocessingVersion` | Chuẩn hóa, loại boilerplate hoặc prefix có thể thay đổi embedding |
| `textHash` | Xác định nội dung thực tế được embed |
| `normalizationVersion` | Bảo đảm cách chuẩn hóa text nhất quán |

Nếu embedding được dùng cho chunk trong index, có thể thêm `chunkingVersion` hoặc `documentContentVersion` để dễ invalidation và truy vết. Về mặt toán học, embedding phụ thuộc vào text gửi model; chunking version không bắt buộc nếu text hash đã thay đổi theo chunk, nhưng nó hữu ích cho quản trị dữ liệu và điều tra.

### 4.2. Cache-aside quanh EmbeddingModel

Spring AI cung cấp `EmbeddingModel` để tạo vector. Có thể bọc lời gọi bằng một service cache-aside. Ví dụ dùng Spring Cache abstraction:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.cache.Cache;

public final class CachedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final Cache cache;
    private final String provider;
    private final String modelId;
    private final String modelRevision;
    private final int dimensions;
    private final String preprocessingVersion;

    public CachedEmbeddingService(
        EmbeddingModel embeddingModel,
        Cache cache,
        String provider,
        String modelId,
        String modelRevision,
        int dimensions,
        String preprocessingVersion
    ) {
        this.embeddingModel = embeddingModel;
        this.cache = cache;
        this.provider = provider;
        this.modelId = modelId;
        this.modelRevision = modelRevision;
        this.dimensions = dimensions;
        this.preprocessingVersion = preprocessingVersion;
    }

    public float[] embed(String tenantNamespace, String normalizedText) {
        String key = key(tenantNamespace, normalizedText);
        float[] cached = cache.get(key, float[].class);
        if (cached != null) {
            return cached.clone();
        }

        float[] vector = embeddingModel.embed(normalizedText);
        if (vector.length != dimensions) {
            throw new IllegalStateException("Unexpected embedding dimensions");
        }

        cache.put(key, vector.clone());
        return vector;
    }

    private String key(String tenantNamespace, String text) {
        String canonical = String.join("\n",
            "embedding:v1",
            tenantNamespace,
            provider,
            modelId,
            modelRevision,
            Integer.toString(dimensions),
            preprocessingVersion,
            sha256(text)
        );
        return "rag:embedding:v1:" + sha256(canonical);
    }

    private static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }
}
```

Ví dụ giả định `normalizedText` đã được chuẩn hóa bằng pipeline có version rõ ràng và `tenantNamespace` được lấy từ server. `Cache` là `org.springframework.cache.Cache`; cấu hình cache backend, TTL và serialization nằm ở tầng cấu hình ứng dụng. `float[]` được clone để caller không thể sửa trực tiếp vector đã lưu trong cache.

`EmbeddingModel.embed(String)` là API tiện ích cho một chuỗi. Với batch embedding, cần xây key riêng cho từng input hoặc một batch key có thứ tự và cấu hình batch; không dùng một key chung cho batch khác thứ tự. Nếu provider tính embedding cục bộ, cache vẫn có thể giảm CPU/latency nhưng lợi ích tiền tệ khác với API embedding tính phí theo request/token.

### 4.3. Khi nào embedding cache có hiệu quả?

Embedding cache thường hiệu quả khi:

- Nhiều request lặp lại cùng nội dung hoặc cùng chunk.
- Ingestion có retry và có thể gửi lại các chunk chưa thay đổi.
- Cùng một câu hỏi hoặc query rewrite thường được embed lặp lại.
- Embedding provider có chi phí hoặc độ trễ đáng kể.

Ít hiệu quả khi nội dung gần như luôn mới, preprocessing thay đổi liên tục hoặc cache bị phân mảnh thành quá nhiều namespace nhỏ. Đo tỷ lệ hit theo nguồn: ingestion, query embedding và batch re-index có thể có đặc điểm khác nhau.

### 4.4. Embedding cache và dữ liệu nhạy cảm

Embedding là dữ liệu dẫn xuất từ nội dung. Không nên coi vector là vô hại hoặc không thể tiết lộ thông tin. Cần kiểm soát quyền đọc cache, mã hóa khi lưu trữ và truyền tải, giới hạn log, retention và xóa theo policy nguồn. Không chia sẻ cache cross-tenant chỉ vì hai chuỗi text giống nhau, trừ khi có thiết kế dedup được phê duyệt và chứng minh không tạo side channel hoặc rò rỉ dữ liệu.

## 5. Cache kết quả truy xuất

Retrieval cache lưu danh sách kết quả của một lần tìm kiếm. Tùy vị trí cache, kết quả có thể là:

- Danh sách `chunkId`/`documentId` cùng score và rank.
- Danh sách `Document` đã được hydrate.
- Kết quả sau rerank hoặc hybrid fusion.

Lưu reference và score thường an toàn hơn lưu toàn bộ nội dung tài liệu. Khi cache hit, ứng dụng tải lại nội dung theo ID và kiểm tra quyền hiện tại. Cách này cũng giúp cập nhật metadata hiển thị hoặc thu hồi tài liệu mà không phải chờ hết TTL của bản cache chứa text cũ.

### 5.1. Thành phần của retrieval cache key

| Thành phần | Lý do |
|---|---|
| Query fingerprint | Câu hỏi hoặc query đã rewrite quyết định kết quả |
| `tenantId` và access-scope fingerprint | Hai người dùng cùng câu hỏi có thể có tập tài liệu được phép khác nhau |
| ACL/policy version | Thay đổi quyền có thể làm thay đổi kết quả hợp lệ |
| Dynamic filter fingerprint | Loại tài liệu, project, ngày hoặc điều kiện khác thu hẹp kết quả |
| Vector index generation | Ingestion/update/delete có thể thay đổi ranking |
| Retriever configuration version | topK, similarity threshold, metric và search mode ảnh hưởng kết quả |
| Hybrid weights/fusion version | BM25/vector fusion có thể đổi thứ hạng |
| Reranker model/version | Cache sau rerank phụ thuộc model và cấu hình rerank |
| Query transformer version | Query rewrite hoặc decomposition thay đổi đầu vào retrieval |

Không bỏ filter chỉ vì đã cache query. Key phải đại diện cho **effective scope** thực tế được server áp dụng, không phải chuỗi filter do client gửi. Nếu query context chứa dynamic filter đã được allowlist, canonicalize object criteria rồi hash; không dùng raw filter string làm nguồn phân quyền.

### 5.2. Cache trước hay sau reranking?

| Vị trí cache | Lợi ích | Đánh đổi |
|---|---|---|
| Sau retrieval, trước rerank | Có thể tái sử dụng ứng viên cho nhiều cấu hình reranker | Vẫn tốn chi phí rerank khi cache hit |
| Sau rerank/fusion | Tránh cả search và rerank | Key phải bao gồm reranker/fusion version và mọi tham số liên quan |
| Sau post-processing cuối | Dễ dùng lại danh sách Document cuối | Nhạy với mọi thay đổi của processor và context policy |

Hãy cache ở điểm có thể tái sử dụng mà không làm mất khả năng chẩn đoán. Nếu đang thử nghiệm reranker, cache trước rerank giúp so sánh các phiên bản trên cùng candidate set. Khi production đã ổn định và rerank có chi phí cao, cache sau rerank có thể tiết kiệm thêm.

### 5.3. Cache references và re-check authorization

Một giá trị cache retrieval có thể có dạng:

```java
import java.time.Instant;
import java.util.List;

public record RetrievedChunkRef(
    String chunkId,
    String sourceId,
    String sourceVersion,
    double score,
    int rank
) {}

public record RetrievalCacheEntry(
    String indexGeneration,
    String policyVersion,
    List<RetrievedChunkRef> results,
    Instant createdAt
) {}
```

Khi cache hit:

1. Kiểm tra tenant/access-scope fingerprint của key khớp request hiện tại.
2. Tải lại chunk theo ID và version.
3. Kiểm tra trạng thái nguồn, ACL và quyền đọc hiện tại.
4. Loại entry đã bị xóa, thu hồi hoặc thay version.
5. Nếu thiếu kết quả vì tài liệu không còn hợp lệ, invalidate entry và chạy retrieval mới để lấp đầy topK.

Không trả trực tiếp `Document` cũ từ cache mà bỏ qua kiểm tra quyền. TTL ngắn không đủ bảo vệ khi một tài liệu bị thu hồi ngay sau khi cache được tạo.

## 6. Cache câu trả lời

Answer cache lưu response cuối cùng hoặc structured result gồm claims, citations và trạng thái chưa trả lời. Đây là tầng có thể tiết kiệm chi phí chat model lớn nhất, nhưng cũng có rủi ro stale hoặc rò rỉ dữ liệu cao nhất.

### 6.1. Thành phần của answer cache key

Một key cần phản ánh mọi đầu vào có thể làm thay đổi câu trả lời:

- Câu hỏi đã chuẩn hóa và ngôn ngữ phản hồi.
- Conversation/topic state version hoặc history fingerprint nếu câu hỏi phụ thuộc hội thoại.
- Tenant và access-scope fingerprint.
- ACL/policy version.
- Fingerprint của evidence: source ID, source version, chunk ID và content hash.
- System prompt, prompt template và response schema version.
- Chat model/provider/deployment version.
- Temperature, topP, max tokens, tool configuration và các generation options liên quan.
- Phiên bản query transformer, retriever/reranker nếu cache key không chứa evidence fingerprint.
- Thời điểm hoặc dữ liệu động như ngày hiện tại nếu câu trả lời phụ thuộc thời gian.

Không chỉ hash câu hỏi. Cùng câu hỏi “Thời hạn phê duyệt là bao lâu?” có thể có câu trả lời khác theo tenant, chính sách, ngày hiệu lực hoặc nguồn bằng chứng.

### 6.2. Hai vị trí answer cache

**Query-bound cache trước retrieval:** key dựa trên query, topic, scope, policy và index generation. Cache hit có thể bỏ qua cả retrieval lẫn generation. Cách này nhanh hơn nhưng cần invalidation nghiêm ngặt khi index hoặc ACL thay đổi.

**Evidence-bound cache sau retrieval:** chạy retrieval và xác minh evidence trước, sau đó tạo key từ fingerprint của bằng chứng. Cache hit chỉ bỏ qua generation. Cách này vẫn tốn chi phí search, nhưng dễ bảo đảm câu trả lời gắn với đúng phiên bản nguồn và quyền hiện tại.

| Chiến lược | Tiết kiệm | Độ tin cậy khi dữ liệu thay đổi |
|---|---|---|
| Query-bound | Retrieval + generation | Phụ thuộc mạnh vào index/policy version và invalidation |
| Evidence-bound | Generation | Dễ xác minh evidence fingerprint hơn |

Với câu trả lời về chính sách, tài chính, bảo mật hoặc nội dung thay đổi thường xuyên, evidence-bound cache thường dễ kiểm soát hơn. Query-bound cache chỉ nên dùng khi index generation và policy version được quản lý chặt, TTL phù hợp và có thể invalidation ngay khi dữ liệu hoặc quyền thay đổi.

### 6.3. Caching response có citations

Không lưu URL tạm thời hoặc signed URL như một phần bất biến của câu trả lời. Hãy lưu evidence references đã xác minh, sau đó resolve title/URL/locator theo catalog và kiểm tra quyền tại thời điểm hiển thị. Nếu citation source bị thu hồi, response cache cần bị invalidated hoặc citation phải được đánh dấu không còn khả dụng theo policy.

Nếu response chứa `E1`, `E2` là evidence ID theo request, không tái sử dụng các ID này giữa các request. Khi lưu answer cache, hãy lưu mapping từ claim tới `sourceId`, `sourceVersion`, `chunkId` và locator. Khi trả cache hit, tạo evidence ID hoặc citation DTO mới cho response hiện tại.

## 7. Semantic cache: không đồng nghĩa exact cache

Exact cache chỉ hit khi canonical key giống nhau. Semantic cache dùng embedding hoặc similarity để xem hai query gần nghĩa có thể dùng chung response hay không.

Ví dụ hai câu hỏi:

- “Thời hạn phê duyệt yêu cầu cấp quyền là bao lâu?”
- “Yêu cầu cấp quyền phải được duyệt trong thời gian nào?”

Hai query có thể gần nghĩa, nhưng câu trả lời vẫn có thể khác nếu chúng nói về tenant, loại quyền, hệ thống hoặc phiên bản chính sách khác nhau. Semantic similarity không chứng minh ngữ cảnh nghiệp vụ giống nhau.

Chỉ dùng semantic answer cache khi:

- Có bộ query evaluation để hiệu chỉnh threshold và false-hit rate.
- Scope, tenant, ACL, topic, locale và policy đã khớp trước khi so similarity.
- Evidence fingerprint hoặc index generation còn tương thích.
- Câu hỏi thuộc nhóm ít rủi ro và câu trả lời không phụ thuộc dữ liệu cá nhân/dữ liệu thời gian thực.
- Có thể kiểm tra claim/citation trước khi trả response cache.

Không dùng semantic cache để thay thế retrieval cho câu hỏi có số liệu, mã định danh, điều khoản, thời hạn, quyền truy cập hoặc dữ liệu cập nhật nhanh nếu chưa có guardrail. Một false hit có thể nghiêm trọng hơn cache miss nhiều lần.

## 8. TTL, invalidation và versioning

TTL giới hạn thời gian một entry tồn tại; invalidation loại entry ngay khi biết dữ liệu phụ thuộc đã thay đổi. TTL và invalidation bổ sung cho nhau.

| Tầng cache | Trigger invalidation quan trọng | TTL gợi ý để bắt đầu thử nghiệm |
|---|---|---|
| Embedding | Text/chunk thay đổi, model revision, dimensions, preprocessing version | Dài hoặc theo retention; key version hóa giúp entry cũ không được dùng |
| Retrieval | Index update/delete, metadata/filter change, ACL change, reranker/query transformer change | Ngắn đến trung bình tùy độ biến động nguồn |
| Answer | Evidence/source version change, ACL/policy change, prompt/model/schema change, topic state change | Ngắn hơn retrieval với dữ liệu biến động; có thể dài hơn cho nội dung bất biến |

Các khoảng thời gian cụ thể phụ thuộc tần suất cập nhật, yêu cầu nhất quán và chi phí. Không có một TTL chuẩn áp dụng cho mọi hệ thống.

### 8.1. Versioned keys

Thay vì quét xóa mọi key khi một cấu hình thay đổi, có thể đưa generation/version vào key:

```text
rag:retrieval:v4:{tenantScope}:{indexGeneration}:{queryHash}:{filterHash}
rag:answer:v3:{tenantScope}:{policyVersion}:{promptVersion}:{evidenceHash}
```

Khi index generation tăng, request mới dùng namespace mới và không đọc entry cũ. Entry cũ có thể được eviction theo TTL. Cách này đơn giản hóa invalidation cho thay đổi toàn cục, nhưng không thay thế việc xử lý thu hồi quyền tức thời nếu policy version chưa được cập nhật kịp.

### 8.2. Event-driven invalidation

Khi tài liệu thay đổi, ingestion service có thể phát event:

```json
{
  "eventType": "DOCUMENT_VERSION_PUBLISHED",
  "tenantId": "tenant-a",
  "sourceId": "POL-ACCESS",
  "oldVersion": "2026-04",
  "newVersion": "2026-10",
  "indexGeneration": "idx-1042"
}
```

Consumer dùng event để invalidation hoặc tăng generation của cache retrieval/answer liên quan. Cần thiết kế idempotent vì event có thể được gửi lại. Với ACL revoke, không chờ batch refresh: tăng policy version hoặc vô hiệu hóa các cache namespace liên quan ngay theo yêu cầu bảo mật.

### 8.3. Không dùng TTL thay thế thu hồi quyền

Nếu một user mất quyền đọc tài liệu, cache retrieval hoặc answer có thể vẫn chứa nội dung đó cho đến khi hết TTL. Do đó:

- Kiểm tra quyền hiện tại trước khi trả cache hit.
- Đưa ACL/policy version hoặc scope fingerprint vào key.
- Invalidate entry khi có sự kiện revoke.
- Với yêu cầu bảo mật cao, lưu reference thay vì nội dung và hydrate lại sau authorization.
- Không trả stale response nếu không thể xác minh quyền hiện tại.

## 9. Chống cache stampede và kiểm soát concurrency

Cache stampede xảy ra khi một key phổ biến hết hạn và nhiều request cùng lúc đều gọi backend để tính lại. Ví dụ 100 request cùng hỏi một câu hỏi sau khi answer cache hết TTL có thể tạo 100 lần gọi LLM.

Các kỹ thuật thường dùng:

- **Single-flight/request coalescing:** chỉ một request thực hiện load cho mỗi key; các request khác chờ cùng kết quả.
- **Distributed lock:** dùng khi nhiều instance cần phối hợp và cache backend hỗ trợ lock có lease.
- **TTL jitter:** cộng/trừ ngẫu nhiên nhỏ để nhiều key không hết hạn cùng lúc.
- **Refresh-ahead:** làm mới key nóng trước khi hết hạn.
- **Bounded concurrency:** giới hạn số miss được phép gọi embedding/search/LLM đồng thời.
- **Backoff và circuit breaker:** tránh retry dồn dập khi backend đang lỗi.

Lock cần có timeout/lease và cơ chế xử lý worker chết; không giữ lock vô hạn. Không để một request chờ cache miss quá lâu mà không có timeout. Với dữ liệu nhạy cảm, lock key và cache key phải chứa scope phù hợp để không làm request của tenant này chờ hoặc nhận kết quả của tenant khác.

## 10. Cache failure và fallback

Cache là lớp tối ưu, không phải nguồn dữ liệu có thẩm quyền. Nếu cache backend lỗi:

- Có thể bypass cache và gọi nguồn chính nếu backend còn khỏe, đồng thời áp dụng rate limit/concurrency để tránh quá tải.
- Không được bỏ qua authorization, filter hoặc kiểm tra evidence để duy trì tốc độ.
- Nếu nguồn chính cũng lỗi, trả lỗi dịch vụ phù hợp; không trả dữ liệu stale nếu policy không cho phép.
- Không ghi cache entry một phần hoặc entry không xác định được version.
- Ghi nhận cache backend error riêng với cache miss.

Phân biệt `MISS` (key không có), `ERROR` (không đọc được cache), `STALE` (entry hết hạn/không còn version hợp lệ) và `DENIED` (scope hiện tại không được phép dùng entry). Gộp tất cả thành cache miss sẽ làm mất khả năng quan sát sự cố.

## 11. Tích hợp cache với Spring AI

Spring AI cung cấp abstraction cho `EmbeddingModel`, `VectorStore`, `DocumentRetriever`, `SearchRequest` và `ChatClient`. Các abstraction này tạo điểm tích hợp rõ ràng cho cache. Không nên giả định mọi vector store hoặc model provider tự bật một cache chung cho cả pipeline; cần xác định rõ cache nằm ở adapter, service hay application layer.

### 11.1. EmbeddingModel

Đặt cache-aside trong service bao quanh `EmbeddingModel` hoặc triển khai decorator tương thích. Key cần chứa model fingerprint, dimensions và preprocessing version. Khi thay model hoặc cấu hình embedding, version mới sẽ tạo namespace mới.

Nếu Spring AI có nhiều nơi gọi embedding (ingestion và query), hãy dùng cùng một component cache có key schema thống nhất. Tuy nhiên, vẫn cần tách namespace hoặc policy nếu dữ liệu ở hai luồng có phạm vi bảo mật khác nhau.

### 11.2. DocumentRetriever và VectorStore

Đặt retrieval cache quanh `DocumentRetriever.retrieve(Query)` để key bao gồm query đã transform và scope/filter hiệu lực. Nếu cache ở sâu bên trong `VectorStore`, có thể thiếu thông tin topic, query transformer hoặc ACL context ở tầng trên.

Khi dùng `VectorStore.similaritySearch(SearchRequest)`, key cần bao gồm text/query vector fingerprint, filter expression canonical, topK, similarity threshold và index generation. Với hybrid retrieval, thêm cấu hình lexical retriever, vector retriever, fusion và reranker.

Không để filter trong `Query.context` hoặc dynamic filter do client gửi trở thành nguồn key phân quyền. Hãy dùng `AccessScope` từ server và filter đã được allowlist. Khi cache hit, rehydrate và xác minh quyền như phần retrieval cache đã trình bày.

### 11.3. ChatClient và answer service

Đặt answer cache trong service điều phối request, sau khi đã xác định scope và evidence. `ChatClient` chịu trách nhiệm gọi model; application service chịu trách nhiệm tạo key đầy đủ và kiểm tra citations trước khi trả response.

Ví dụ pseudo-code cache-aside evidence-bound:

```java
public AnswerResponse answer(QuestionRequest request, UserPrincipal user) {
    AccessScope scope = accessScopeProvider.forUser(user);

    Query query = queryFactory.create(request, scope);
    List<Document> evidence = documentRetriever.retrieve(query);
    evidence = evidencePostProcessor.process(query, evidence);
    authorizationService.assertAllReadable(user, evidence);

    String evidenceHash = evidenceFingerprint(evidence);
    String key = answerKey(
        scope,
        request,
        evidenceHash,
        promptVersion,
        modelVersion,
        responseSchemaVersion
    );

    AnswerResponse cached = answerCache.get(key);
    if (cached != null && citationService.canResolveAll(user, cached.citations())) {
        return citationService.refreshLinks(user, cached);
    }

    AnswerResponse generated = generationService.generate(request, evidence);
    AnswerResponse validated = answerValidator.validate(generated, evidence);
    answerCache.put(key, validated, answerTtl);
    return citationService.refreshLinks(user, validated);
}
```

Các service trong ví dụ là abstraction của ứng dụng. Luồng này vẫn chạy retrieval trước khi đọc answer cache, nên chỉ tiết kiệm generation. Đổi lại, nó xác nhận evidence hiện tại và quyền truy cập trước khi tái sử dụng response.

Nếu muốn query-bound cache trước retrieval, phải đưa index generation, policy version, topic state và mọi filter vào key; đồng thời có invalidation tức thời khi tài liệu hoặc quyền thay đổi. Không lấy pseudo-code evidence-bound rồi bỏ retrieval mà vẫn giữ nguyên bảo đảm nhất quán.

## 12. Lưu cache trong Caffeine hoặc Redis

Lựa chọn backend phụ thuộc phạm vi triển khai:

| Backend | Ưu điểm | Giới hạn cần cân nhắc |
|---|---|---|
| Caffeine | Nhanh, in-process, eviction và TTL linh hoạt | Cache riêng từng instance; restart mất cache; khó đồng bộ invalidation giữa node |
| Redis | Dùng chung nhiều instance, TTL, atomic operations và khả năng phối hợp | Thêm network latency, chi phí vận hành, serialization và bảo mật Redis |
| Managed distributed cache | Giảm công vận hành hạ tầng | Chi phí, giới hạn nhà cung cấp và yêu cầu data residency |

Caffeine phù hợp với cache ngắn hạn hoặc dữ liệu không cần chia sẻ giữa instance. Redis phù hợp khi nhiều application instance cần dùng chung cache hoặc cần event/lock coordination. Có thể kết hợp L1 Caffeine và L2 Redis, nhưng phải định nghĩa invalidation và consistency giữa hai lớp.

Ví dụ cấu hình Spring Cache với Caffeine:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;

import com.github.benmanes.caffeine.cache.Caffeine;

import java.time.Duration;

@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    CacheManager cacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "ragEmbeddings",
            "ragRetrieval",
            "ragAnswers"
        );
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(50_000)
            .expireAfterWrite(Duration.ofMinutes(15))
            .recordStats());
        return manager;
    }
}
```

Đây là cấu hình minh họa cho một TTL dùng chung. Trong production, embedding, retrieval và answer thường cần TTL, maximum size và eviction policy khác nhau; có thể khai báo cache manager riêng hoặc cấu hình cache theo tên. Caffeine là local cache, nên invalidation từ một node không tự động xóa entry ở node khác.

Với Redis, hãy cấu hình TLS, authentication, network isolation, ACL keyspace và serialization an toàn. Không bật Redis public hoặc dùng chung credential không giới hạn giữa môi trường. Key không nên chứa nội dung tài liệu thô hoặc thông tin cá nhân.

## 13. Chi phí: cache có thực sự tiết kiệm không?

Hit rate cao chưa chắc đồng nghĩa chi phí giảm đáng kể. Cache có thể chứa các request rẻ, trong khi những request tốn kém vẫn luôn miss. Cần đo theo từng tầng.

Một mô hình đơn giản cho một tầng cache:

\[
Savings = N \times H \times (C_{load} - C_{hit}) - C_{cache}
\]

Trong đó:

- `N` là tổng số request.
- `H` là hit rate (tỷ lệ từ 0 đến 1).
- `C_load` là chi phí trung bình khi phải tính/tải từ nguồn chính.
- `C_hit` là chi phí đọc và xử lý cache hit.
- `C_cache` là chi phí hạ tầng, lưu trữ, vận hành và invalidation trong kỳ đo.

Đây là mô hình ước lượng; cần tính cả chi phí lock, network, refresh và cache miss amplification nếu đáng kể.

### Ví dụ minh họa

Giả sử trong một ngày có 100.000 query embedding. Một lần gọi embedding có chi phí quy đổi 0,0002 USD; cache hit có chi phí trung bình 0,00001 USD; hit rate là 60%; chi phí cache phân bổ trong ngày là 3 USD.

\[
100000 \times 0.6 \times (0.0002 - 0.00001) - 3 = 8.4\ USD
\]

Mức tiết kiệm ròng ước tính là 8,4 USD/ngày theo giả định trên. Đây chỉ là số liệu giả định để minh họa cách tính, không phải giá của một nhà cung cấp cụ thể. Nếu embedding model chạy nội bộ, `C_load` cần phản ánh CPU/GPU và chi phí vận hành thay vì giá API.

### So sánh theo từng tầng

| Tầng | Chi phí có thể tiết kiệm | Chi phí cache cần tính |
|---|---|---|
| Embedding | API calls, GPU/CPU, latency | RAM/Redis, serialization, key hashing, invalidation theo model/content |
| Retrieval | Vector DB queries, lexical search, reranking | Cache storage, rehydrate, ACL recheck, index invalidation |
| Answer | Input/output tokens, tool calls, latency | Response storage, evidence validation, citation refresh, policy invalidation |

Không cộng đơn giản savings của từng tầng nếu các cache hit chồng lấp. Ví dụ answer cache hit trước retrieval sẽ đồng thời tránh retrieval và generation; không được tính cùng một request là hai khoản tiết kiệm độc lập nếu mô hình chi phí đã gộp chúng.

## 14. Metrics cần theo dõi

Theo dõi riêng từng cache namespace:

| Metric | Ý nghĩa |
|---|---|
| `cache_requests_total` | Tổng số lần đọc cache theo namespace và outcome |
| `cache_hit_rate` | Tỷ lệ hit trên tổng lần đọc hợp lệ |
| `cache_miss_rate` | Tỷ lệ key không có hoặc đã hết hạn |
| `cache_error_rate` | Tỷ lệ cache backend lỗi |
| `cache_evictions_total` | Số entry bị eviction |
| `cache_stale_entry_total` | Entry bị loại do version/policy không còn hợp lệ |
| `cache_revalidation_denied_total` | Cache hit bị từ chối sau khi kiểm tra quyền |
| `cache_load_latency` | Thời gian đọc từ nguồn khi miss |
| `cache_hit_latency` | Thời gian xử lý khi hit |
| `cache_bytes` | Dung lượng đang sử dụng |
| `embedding_tokens_saved` | Token embedding tránh phải gửi lại nếu provider tính theo token |
| `llm_tokens_saved` | Token generation tránh phải gửi lại nhờ answer cache |
| `estimated_cost_saved` | Chi phí ước tính tiết kiệm theo từng tầng |
| `cache_stampede_waiters` | Số request chờ cùng một load key |

Hit rate cần được phân tích cùng latency và cost. Một cache có hit rate 90% nhưng hit latency gần bằng nguồn chính hoặc chi phí lưu trữ quá cao có thể không đáng duy trì. Theo dõi p50/p95/p99, hit rate theo tenant/query type và tỷ lệ stale/denied để phát hiện cache key quá rộng hoặc invalidation chậm.

Không gắn raw query, tenant name, user email hoặc tài liệu text vào metric label vì cardinality và rò rỉ dữ liệu. Dùng label có kiểm soát như cache namespace, model family, outcome và môi trường.

## 15. Bảo mật và quyền riêng tư trong cache

Cache là một bản sao dữ liệu, do đó cần áp dụng kiểm soát tương đương kho lưu trữ chính:

- Partition theo tenant hoặc access scope khi dữ liệu không được chia sẻ.
- Lấy tenant/user/group từ server, không lấy từ request body để tạo scope.
- Mã hóa khi truyền và khi lưu trữ nếu cache chứa dữ liệu nhạy cảm.
- Giới hạn quyền đọc/ghi theo namespace và môi trường.
- Không log raw key nếu key có thể chứa dữ liệu; ưu tiên hash hoặc opaque ID.
- Thiết lập TTL/retention phù hợp và xóa theo yêu cầu xóa dữ liệu nguồn.
- Không cache response có PII hoặc secret lâu hơn policy cho phép.
- Revalidate authorization khi trả cache hit, đặc biệt với retrieval và answer.
- Không để cache backend lỗi dẫn tới bỏ filter hoặc dùng cache khác tenant.

Nếu cache key dùng HMAC, secret phải được quản lý qua secret manager và có version để xoay khóa. Khi xoay HMAC secret, namespace key mới có thể làm cache miss hàng loạt; cần lập kế hoạch rollout và dung lượng backend.

## 16. Cache theo topic trong conversational RAG

Trong hội thoại, câu hỏi ngắn có thể phụ thuộc vào topic state hoặc các lượt trước. Cache key chỉ chứa text “còn thời hạn?” là không đủ.

Hãy đưa vào key:

- `topicId` và topic state version.
- Query sau khi rewrite cùng transformer version.
- Các constraint đang có hiệu lực.
- Locale và response style nếu ảnh hưởng output.
- Evidence fingerprint và policy scope.

Khi người dùng chuyển chủ đề, tạo topic state mới và key mới. Khi quay lại topic cũ, kiểm tra constraint còn hiệu lực và retrieval evidence cần được làm mới. Không dùng cache answer của topic cũ chỉ vì câu hỏi mới có cùng chuỗi text.

Ví dụ hai request “Còn thời hạn bao lâu?” có thể nói về thời hạn khóa tài khoản hoặc thời hạn lưu audit log. Chúng không được dùng chung answer cache nếu topic state khác nhau.

## 17. Quy trình kiểm thử cache

Cache cần unit test cho key và integration test cho hành vi với backend. Các trường hợp tối thiểu:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Cùng text, cùng embedding model/revision và scope | Embedding cache hit |
| Text thay đổi một ký tự có ý nghĩa | Embedding cache miss |
| Model revision hoặc dimensions thay đổi | Embedding cache miss |
| Cùng query nhưng tenant khác | Retrieval cache miss, không dùng entry tenant kia |
| Cùng tenant nhưng ACL/policy version đổi | Entry cũ không được trả |
| Dynamic filter/topK/threshold thay đổi | Retrieval cache miss |
| Index generation thay đổi | Query-bound retrieval/answer entry cũ không được dùng |
| Chunk bị xóa hoặc source version đổi | Rehydrate thất bại, invalidate và retrieval lại |
| User bị revoke quyền sau cache write | Cache hit bị từ chối hoặc entry bị invalidated |
| Prompt/model/response schema đổi | Answer cache miss |
| Topic state đổi | Answer cache miss |
| Nhiều request đồng thời cùng miss | Chỉ một load hoặc concurrency được giới hạn |
| Cache backend unavailable | Bypass an toàn hoặc trả lỗi; không bỏ authorization |
| Semantic cache gặp query gần nghĩa nhưng khác tenant/topic | Không trả response của scope khác |
| Citation source không còn active | Không hiển thị link stale; re-resolve hoặc invalidate |

### 17.1. Test key isolation

Nên kiểm tra key thay đổi khi từng thành phần quan trọng thay đổi:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void retrievalKeyIncludesTenantPolicyAndIndexGeneration() {
    RetrievalKey a = keyFor(
        "tenant-a", "scope-1", "policy-7", "index-100", "query-hash"
    );
    RetrievalKey otherTenant = keyFor(
        "tenant-b", "scope-1", "policy-7", "index-100", "query-hash"
    );
    RetrievalKey newPolicy = keyFor(
        "tenant-a", "scope-1", "policy-8", "index-100", "query-hash"
    );
    RetrievalKey newIndex = keyFor(
        "tenant-a", "scope-1", "policy-7", "index-101", "query-hash"
    );

    assertThat(a).isNotEqualTo(otherTenant);
    assertThat(a).isNotEqualTo(newPolicy);
    assertThat(a).isNotEqualTo(newIndex);
}
```

`RetrievalKey` và `keyFor` là kiểu/helper do ứng dụng định nghĩa. Test cần mở rộng để bao gồm filter, topK, threshold, reranker version và query transformer version. Không chỉ test rằng key có hash; cần test rằng thay đổi một điều kiện nghiệp vụ làm key thay đổi.

### 17.2. Test quyền khi cache hit

Tạo cache entry khi user có quyền đọc document A. Sau đó revoke quyền và gọi lại cùng request. Test phải xác nhận ứng dụng không trả nội dung A chỉ vì cache hit. Tùy thiết kế, kết quả là `ACCESS_DENIED`, retrieval mới không còn A hoặc fallback theo policy. Đây là test bảo mật quan trọng hơn kiểm tra hit rate.

## 18. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Embedding cache trả vector sai model | Key chỉ chứa text hash | Thêm provider/model revision/dimensions/preprocessing version |
| Hit rate embedding thấp bất thường | Canonicalization không ổn định hoặc chunk text thay đổi | Chuẩn hóa theo version và đo hash miss reason |
| Tenant A nhận kết quả tenant B | Retrieval key thiếu scope hoặc cache value chứa Document không revalidate | Đưa tenant/ACL vào key, rehydrate và kiểm tra quyền |
| Kết quả retrieval cũ sau ingest | Không version hóa index hoặc không invalidation | Tăng index generation và phát event invalidation |
| Câu trả lời cũ sau khi policy đổi | Answer key thiếu policy/evidence version | Bổ sung policy/evidence fingerprint và invalidate |
| Citation hỏng sau cache hit | Lưu URL tạm hoặc evidence ID theo request | Lưu source/version/chunk references và resolve lại |
| Nhiều request cùng miss gây quá tải | Cache stampede | Single-flight, lock lease, TTL jitter và bounded concurrency |
| Cache outage làm hệ thống quá tải | Bypass không giới hạn | Rate limit, circuit breaker và giới hạn miss concurrency |
| Memory tăng liên tục | TTL/maximum size không phù hợp hoặc key cardinality cao | Đặt quota, eviction và theo dõi size theo namespace |
| Semantic cache trả lời nhầm | Threshold similarity không đủ phân biệt intent/scope | Exact cache hoặc thêm topic/evidence/policy guardrails |
| Cache lưu dữ liệu sau khi user bị xóa | Không có deletion propagation | Event-driven invalidation và retention policy |

## 19. Quy trình triển khai đề xuất

1. Đo latency, chi phí và tần suất lặp của embedding, retrieval và generation trước khi bật cache.
2. Chọn cache backend theo yêu cầu local/distributed, dữ liệu và vận hành.
3. Thiết kế key riêng cho từng tầng, có schema version và input fingerprint.
4. Thêm model/revision/dimensions/preprocessing vào embedding key.
5. Thêm query, tenant/access scope, policy, filter, index generation và retriever config vào retrieval key.
6. Thêm topic/history, evidence, prompt, model, generation options và response schema vào answer key.
7. Ưu tiên lưu retrieval references; rehydrate và kiểm tra quyền hiện tại trước khi trả kết quả.
8. Chọn evidence-bound answer cache nếu cần xác minh bằng chứng hiện hành; chỉ dùng query-bound khi invalidation chặt.
9. Thiết lập TTL, versioned keys và event-driven invalidation cho update/delete/ACL revoke.
10. Chống stampede bằng single-flight, TTL jitter và bounded concurrency.
11. Kiểm thử tenant isolation, policy change, stale source, topic change, citation và cache outage.
12. Theo dõi hit rate, p95 latency, token/cost saved, stale/denied hits và chi phí cache.
13. Chỉ mở rộng semantic cache sau khi có benchmark false-hit trên query set thực tế.

## 20. Checklist trước khi bật cache trong production

- [ ] Có baseline latency, cost và request repetition theo từng tầng.
- [ ] Embedding key chứa model/revision/dimensions/preprocessing và scope cần thiết.
- [ ] Retrieval key chứa query, filter, tenant/ACL, policy version, index generation và topK/threshold.
- [ ] Answer key chứa topic/history, evidence, prompt/model và response schema version.
- [ ] Tenant/access scope được lấy từ server, không từ client.
- [ ] Cache hit vẫn kiểm tra quyền hiện tại và trạng thái source.
- [ ] Citation được resolve lại từ source catalog; không lưu signed URL lâu dài.
- [ ] Có invalidation khi update/delete tài liệu và thay đổi ACL.
- [ ] Có giới hạn TTL, memory/size và eviction.
- [ ] Có chống cache stampede và giới hạn concurrency khi backend lỗi.
- [ ] Có test cache isolation giữa tenant và user.
- [ ] Có test policy revoke sau khi cache entry đã được tạo.
- [ ] Có test model, index, prompt, topic và filter version thay đổi.
- [ ] Có metrics hit/miss/error/stale/denied, latency và chi phí tiết kiệm.
- [ ] Semantic cache có threshold được đánh giá và có guardrail riêng.

Cache có thể giảm đáng kể chi phí embedding, truy xuất và sinh câu trả lời, nhưng chỉ khi key đại diện đầy đủ cho nội dung, phiên bản, bằng chứng và phạm vi quyền. Spring AI cung cấp các abstraction như `EmbeddingModel`, `VectorStore`, `DocumentRetriever` và `ChatClient` để đặt cache ở đúng ranh giới; ứng dụng cần tự quản lý key, invalidation, revalidation và metrics theo từng tầng. Với RAG nhiều tenant, cache hit vẫn phải tuân thủ authorization hiện tại. Tối ưu tốt là giảm công việc lặp lại trong khi vẫn giữ đúng nguồn, đúng phiên bản và đúng người được phép xem.

## Tài liệu tham khảo

- [Spring AI Reference — Embedding Models](https://docs.spring.io/spring-ai/reference/api/embeddings.html)
- [Spring AI Reference — Vector Stores](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring Framework — Cache Abstraction](https://docs.spring.io/spring-framework/reference/integration/cache.html)
- [Caffeine — High performance caching library](https://github.com/ben-manes/caffeine)
