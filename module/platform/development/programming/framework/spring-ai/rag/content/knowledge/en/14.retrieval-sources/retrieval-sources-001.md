# Hợp đồng DocumentRetriever và thiết kế retriever tùy chỉnh

Trong ứng dụng Spring AI RAG, retriever chịu trách nhiệm chuyển một truy vấn thành danh sách tài liệu có thể dùng làm bằng chứng. Nguồn dữ liệu có thể là vector store, cơ sở dữ liệu quan hệ, công cụ tìm kiếm toàn văn, kho tri thức dạng đồ thị hoặc một dịch vụ tìm kiếm nội bộ. Khi nguồn dữ liệu không chỉ là vector store, hoặc cần kết hợp nhiều cách tìm kiếm và chính sách truy cập riêng, ứng dụng có thể triển khai `DocumentRetriever` tùy chỉnh.

`DocumentRetriever` tạo ra một ranh giới rõ ràng giữa giai đoạn truy xuất và phần còn lại của RAG. Thành phần nhận `Query`, tìm các `Document` phù hợp rồi trả danh sách kết quả. Nó không chịu trách nhiệm tạo câu trả lời, dựng prompt hay nạp dữ liệu vào kho. Giữ đúng ranh giới này giúp retriever có thể được kiểm thử độc lập, thay nguồn dữ liệu mà không viết lại luồng generation và tái sử dụng với `RetrievalAugmentationAdvisor`.

## 1. Hợp đồng của DocumentRetriever

Trong Spring AI 2.1.0, `DocumentRetriever` thuộc package `org.springframework.ai.rag.retrieval.search` và có dạng:

```java
public interface DocumentRetriever
        extends Function<Query, List<Document>> {

    List<Document> retrieve(Query query);

    // apply(Query) được cung cấp dưới dạng default method.
}
```

Hợp đồng có hai thành phần chính:

| Thành phần | Vai trò |
|---|---|
| `Query` | Đầu vào mô tả yêu cầu truy xuất, gồm text, lịch sử hội thoại và context |
| `List<Document>` | Đầu ra gồm các tài liệu được xem là liên quan đến truy vấn |
| `retrieve(Query)` | Phương thức retriever triển khai để thực hiện tìm kiếm |
| `apply(Query)` | Phương thức mặc định kế thừa từ `Function`, ủy quyền cho `retrieve` |

Vì `DocumentRetriever` tương thích với `Function<Query, List<Document>>`, nó có thể được dùng trong các API nhận function. Tuy nhiên, khi viết mã ứng dụng, gọi `retrieve(query)` thường diễn đạt rõ mục đích hơn.

`DocumentRetriever` không áp đặt thuật toán tìm kiếm cụ thể. Nó cũng không định nghĩa một thang điểm relevance dùng chung, thứ tự tie-break, chính sách retry, quy tắc phân quyền hoặc cách xử lý lỗi. Các quyết định đó thuộc implementation và hợp đồng nghiệp vụ của ứng dụng. Một retriever tùy chỉnh cần quy định rõ những hành vi này để các thành phần gọi nó có thể dự đoán kết quả.

## 2. Query mang thông tin gì?

`Query` của Spring AI là một record trong package `org.springframework.ai.rag`, có ba thành phần:

| Thành phần | Kiểu dữ liệu | Ý nghĩa |
|---|---|---|
| `text` | `String` | Nội dung cần tìm kiếm |
| `history` | `List<Message>` | Các message hội thoại liên quan đến truy vấn |
| `context` | `Map<String, Object>` | Thông tin bổ sung phục vụ các mô đun RAG |

Ví dụ tạo truy vấn đơn giản:

```java
Query query = new Query(
    "Điều kiện nào cần đạt trước khi triển khai ứng dụng?"
);

List<Document> documents = documentRetriever.retrieve(query);
```

Khi cần truyền lịch sử và context:

```java
Query query = Query.builder()
    .text("Còn giới hạn của nó là bao nhiêu?")
    .history(
        new UserMessage("Embedding model trong Spring AI là gì?"),
        new AssistantMessage("Embedding model chuyển văn bản thành vector.")
    )
    .context(Map.of("locale", "vi", "product", "customer-portal"))
    .build();
```

Retriever có thể dùng `query.text()` làm chuỗi tìm kiếm. Nếu cần diễn giải câu hỏi tiếp nối, bước `QueryTransformer` nên làm rõ truy vấn trước đó hoặc retriever có thể dùng `history()` theo một chính sách cụ thể. `context()` có thể mang các tham số truy xuất đã được ứng dụng xác thực, chẳng hạn bộ lọc hoặc phạm vi nghiệp vụ.

Không coi `Query.context()` là nguồn xác thực. Client có thể gửi dữ liệu không đáng tin cậy; tenant, nhóm quyền và phạm vi được phép phải lấy từ security context phía máy chủ. Context chỉ nên chứa giá trị đã được xác minh hoặc những gợi ý nghiệp vụ mà ứng dụng cho phép.

## 3. Document cần giữ thông tin nào?

Kết quả trả về là `Document` của Spring AI. Ngoài nội dung, mỗi tài liệu nên giữ metadata đủ để các bước sau có thể kiểm tra nguồn, quyền và phiên bản.

Các trường thường cần thiết:

| Metadata | Mục đích |
|---|---|
| `source_id` | Định danh ổn định của tài liệu nguồn |
| `source_version` | Phiên bản nội dung được truy xuất |
| `chunk_id` hoặc `Document.id` | Định danh đoạn nội dung |
| `source_uri` | Đường dẫn đến tài liệu gốc nếu người dùng được phép mở |
| `section_id`, `page_number` hoặc `start_line` | Vị trí của bằng chứng trong nguồn |
| `tenant_id`, `access_groups` | Phạm vi sở hữu và quyền đọc |
| `retrieval_source` | Nguồn tìm kiếm tạo ra kết quả, ví dụ `vector`, `keyword` hoặc `catalog-db` |

Không phải mọi retriever đều có đủ tất cả metadata. Nếu nguồn không cung cấp số trang, đừng tự tạo giá trị giả. Hãy giữ những trường có thật và ghi rõ loại định vị mà hệ thống hỗ trợ. Metadata cần được giữ nguyên qua bước join, post-processing và citation builder.

Một retriever có thể trả về cùng một `Document` đã được lưu trong vector store hoặc chuyển bản ghi từ hệ thống khác thành `Document`. Khi chuyển đổi, nên dùng ID ổn định để có thể khử trùng lặp và truy nguyên. Nội dung trả về phải đủ ngữ cảnh để mô hình hiểu, nhưng không nên nhồi toàn bộ tài liệu nguồn vào một `Document` quá lớn.

## 4. Retriever tích hợp cho vector store

Nếu ứng dụng chỉ cần tìm kiếm ngữ nghĩa trong vector store, `VectorStoreDocumentRetriever` thường là lựa chọn phù hợp. Nó triển khai `DocumentRetriever` và hỗ trợ `topK`, similarity threshold cùng metadata filter.

```java
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .similarityThreshold(0.73)
    .topK(5)
    .filterExpression(new FilterExpressionBuilder()
        .eq("document_type", "runbook")
        .build())
    .build();

List<Document> documents = retriever.retrieve(
    new Query("Cách xử lý lỗi khi triển khai dịch vụ là gì?")
);
```

Filter có thể được cấu hình tĩnh hoặc cung cấp động bằng `Supplier<Filter.Expression>`. Cách động hữu ích khi điều kiện phụ thuộc tenant hoặc danh tính hiện tại:

```java
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(5)
    .filterExpression(() -> new FilterExpressionBuilder()
        .eq("tenant_id", tenantContext.currentTenantId())
        .build())
    .build();
```

`tenantContext` ở ví dụ là thành phần phía máy chủ lấy tenant từ principal đã xác thực. Không dùng tenant do client tùy ý truyền vào query. Nếu cần filter riêng cho từng request, Spring AI cũng cho phép truyền `VectorStoreDocumentRetriever.FILTER_EXPRESSION` qua `Query.context()`. Khi dùng cách này, ứng dụng phải tạo biểu thức từ chính sách đã xác thực; không chuyển nguyên chuỗi filter do client gửi vào truy vấn.

`VectorStoreDocumentRetriever` là implementation có sẵn cho vector search. Chỉ nên viết retriever riêng khi cần truy vấn nguồn khác, kết hợp nhiều nguồn, áp dụng logic đặc thù hoặc chuyển đổi dữ liệu theo một hợp đồng riêng.

## 5. Khi nào nên thiết kế retriever tùy chỉnh?

Một retriever riêng hữu ích khi truy xuất vượt ra ngoài similarity search đơn thuần.

| Nhu cầu | Thiết kế phù hợp |
|---|---|
| Tìm nội dung trong bảng nghiệp vụ có khóa và điều kiện chính xác | Retriever dùng JDBC hoặc repository để truy vấn SQL |
| Tìm theo tên, mã lỗi, tên class hoặc cụm từ chính xác | Retriever dùng full-text search hoặc search engine |
| Tìm quan hệ giữa thực thể và tài liệu | Retriever truy vấn knowledge graph hoặc graph database |
| Kết hợp tìm kiếm từ khóa và vector | Hybrid retriever hợp nhất hai danh sách ứng viên |
| Tìm từ nhiều kho tri thức | Retriever điều phối nhiều adapter và hợp nhất kết quả |
| Chỉ trả tài liệu theo quyền hoặc phạm vi đặc thù | Retriever áp dụng policy và filter phía máy chủ |
| Gọi dịch vụ tìm kiếm nội bộ | Adapter chuyển request/response của dịch vụ thành `Document` |

Nếu chỉ cần thay đổi thứ tự hoặc lọc các tài liệu đã được lấy về, hãy cân nhắc `DocumentPostProcessor`. Nếu cần kết hợp kết quả từ nhiều query hoặc nhiều nguồn, `DocumentJoiner` có thể phù hợp hơn. `DocumentRetriever` tập trung vào việc tìm và trả các tài liệu ứng viên từ một nguồn hoặc một chiến lược truy xuất.

## 6. Thiết kế một custom retriever theo hợp đồng rõ ràng

Ví dụ dưới đây minh họa retriever truy vấn một catalog tài liệu nội bộ bằng repository. Repository trả về các đoạn đã được chọn theo câu hỏi và phạm vi truy cập.

```java
public record RetrievalScope(
    String tenantId,
    Set<String> allowedGroups,
    String locale
) {}

public record CatalogChunk(
    String id,
    String text,
    String sourceId,
    String sourceVersion,
    String sourceUri,
    String sectionId,
    String tenantId
) {}

public interface CatalogSearchPort {
    List<CatalogChunk> search(
        String queryText,
        RetrievalScope scope,
        int limit
    );
}

public interface RetrievalScopeProvider {
    RetrievalScope currentScope();
}
```

Implementation:

```java
public final class CatalogDocumentRetriever implements DocumentRetriever {

    private final CatalogSearchPort searchPort;
    private final RetrievalScopeProvider scopeProvider;
    private final int maxResults;

    public CatalogDocumentRetriever(
            CatalogSearchPort searchPort,
            RetrievalScopeProvider scopeProvider,
            int maxResults) {
        this.searchPort = searchPort;
        this.scopeProvider = scopeProvider;
        this.maxResults = maxResults;
    }

    @Override
    public List<Document> retrieve(Query query) {
        if (query.text() == null || query.text().isBlank()) {
            return List.of();
        }

        RetrievalScope scope = scopeProvider.currentScope();
        List<CatalogChunk> chunks = searchPort.search(
            query.text(), scope, maxResults
        );

        return chunks.stream()
            .map(chunk -> new Document(
                chunk.id(),
                chunk.text(),
                Map.of(
                    "source_id", chunk.sourceId(),
                    "source_version", chunk.sourceVersion(),
                    "source_uri", chunk.sourceUri(),
                    "section_id", chunk.sectionId(),
                    "tenant_id", chunk.tenantId(),
                    "retrieval_source", "catalog-db"
                )
            ))
            .toList();
    }
}
```

Các record và port là hợp đồng do ứng dụng định nghĩa. Ví dụ giả định những trường metadata được đưa vào `Map.of` đều có giá trị khác `null`; nếu nguồn cho phép thiếu URI hoặc section ID, hãy xây metadata có điều kiện thay vì truyền `null`. `CatalogSearchPort` phải thực hiện tenant và group filter trong truy vấn dữ liệu hoặc trong lớp bảo mật tương đương, không chỉ lọc sau khi đã trả dữ liệu nhạy cảm về ứng dụng.

`retrieve` trả `List.of()` khi query rỗng theo chính sách ví dụ. Với lỗi kết nối hoặc lỗi truy vấn, implementation nên phát sinh exception có ý nghĩa để tầng điều phối ghi nhận và xử lý. Không bắt mọi exception rồi trả danh sách rỗng, vì như vậy một sự cố database có thể bị hiểu nhầm thành “không có tài liệu phù hợp”.

## 7. Hợp nhất nhiều nguồn trong một retriever

Một custom retriever có thể kết hợp các adapter khác nhau, ví dụ full-text search và vector search. Cả hai nguồn cần dùng cùng phạm vi quyền, tenant, phiên bản và giới hạn dữ liệu.

```mermaid
flowchart TD
    A[Query] --> B[Kiểm tra query và retrieval scope]
    B --> C[Keyword Search]
    B --> D[Vector Search]
    C --> E[Chuẩn hóa Document]
    D --> E
    E --> F[Khử trùng lặp]
    F --> G[Hợp nhất thứ hạng]
    G --> H[Giới hạn kết quả]
    H --> I[List Document]
```

Một skeleton có thể triển khai như sau:

```java
public final class HybridDocumentRetriever implements DocumentRetriever {

    private final KeywordSearchPort keywordSearch;
    private final SemanticSearchPort semanticSearch;
    private final RetrievalScopeProvider scopeProvider;
    private final int candidateLimit;
    private final int resultLimit;

    @Override
    public List<Document> retrieve(Query query) {
        if (query.text() == null || query.text().isBlank()) {
            return List.of();
        }

        RetrievalScope scope = scopeProvider.currentScope();
        List<Document> keywordResults = keywordSearch.search(
            query.text(), scope, candidateLimit
        );
        List<Document> semanticResults = semanticSearch.search(
            query.text(), scope, candidateLimit
        );

        return mergeRankedResults(
            keywordResults,
            semanticResults,
            resultLimit
        );
    }
}
```

`KeywordSearchPort`, `SemanticSearchPort` và `mergeRankedResults` là các thành phần ứng dụng cần triển khai. Khi hợp nhất, không nên so sánh trực tiếp điểm BM25 với cosine similarity nếu hai nguồn dùng thang điểm khác nhau. Có thể dùng Reciprocal Rank Fusion (RRF), chuẩn hóa điểm trên tập đánh giá hoặc một reranker chung. RRF kết hợp vị trí xếp hạng thay vì giả định điểm thô giữa các nguồn có thể so sánh.

Khử trùng lặp bằng khóa ổn định như `source_id + source_version + chunk_id`. Nếu hai nguồn trả cùng một chunk, chọn bản có metadata đầy đủ hơn hoặc giữ nguồn xuất hiện ở thứ hạng tốt hơn theo chính sách đã định. Không gộp hai đoạn chỉ vì nội dung giống nhau nếu chúng thuộc phiên bản hoặc phạm vi quyền khác nhau.

## 8. Định nghĩa thứ tự, giới hạn và điểm relevance

Hợp đồng `DocumentRetriever` chỉ trả danh sách tài liệu; nó không quy định cách xếp hạng. Custom retriever nên công bố rõ:

- **Giới hạn kết quả:** số tài liệu tối đa, giới hạn ứng viên từng nguồn và giới hạn context sau đó.
- **Thứ tự:** giảm dần theo relevance, theo thứ hạng đã hợp nhất hoặc theo một quy tắc xác định khác.
- **Tie-break:** quy tắc ổn định khi hai tài liệu có mức relevance tương đương, ví dụ source ID rồi chunk ID.
- **Khử trùng lặp:** khóa nào xác định hai kết quả là cùng một chunk.
- **Metadata điểm:** tên field và ý nghĩa của điểm nếu implementation lưu score vào metadata.
- **Không có kết quả:** trả danh sách rỗng và để tầng query augmenter xử lý chính sách thiếu context.

Điểm similarity của vector store có thể mang ý nghĩa khác nhau theo metric và provider. Điểm full-text, điểm vector và điểm reranker không nên trộn trực tiếp nếu chưa chuẩn hóa. Nếu cần giữ score gốc, lưu kèm `retrieval_source` và tên metric để người đọc hiểu đúng.

Không dùng thứ hạng truy xuất làm bằng chứng rằng tài liệu chắc chắn trả lời câu hỏi. Một đoạn có thể cùng chủ đề nhưng không chứa câu trả lời. Các bước post-retrieval có thể lọc, rerank hoặc nén tài liệu trước khi dựng context.

## 9. Bảo mật và quyền truy cập trong custom retriever

Retriever là một ranh giới bảo mật vì nó quyết định nội dung nào được đưa vào context của mô hình. Việc kiểm soát quyền cần được áp dụng trước khi trả `Document`.

1. Lấy tenant, user ID và access group từ principal đã xác thực ở phía máy chủ.
2. Chuyển phạm vi đó thành điều kiện truy vấn của từng nguồn dữ liệu.
3. Chỉ trả các chunk đã qua filter quyền; không trả metadata nhạy cảm của bản ghi bị từ chối.
4. Giữ `tenant_id`, `access_groups` và source version trong metadata của kết quả để các bước sau có thể kiểm tra.
5. Kiểm tra lại quyền trước khi tạo citation hoặc tạo liên kết mở tài liệu nguồn.
6. Không ghi toàn bộ query hoặc nội dung tài liệu nhạy cảm vào log nếu không có chính sách cho phép.

`Query.context()` có thể chứa filter động, nhưng không được xem giá trị do client tự gửi là quyền truy cập. Với `VectorStoreDocumentRetriever`, Spring AI hỗ trợ filter theo request qua context key `FILTER_EXPRESSION`; custom retriever có thể định nghĩa context key riêng cho tham số nghiệp vụ đã được xác thực. Dù dùng cách nào, server phải kiểm tra giá trị trước khi áp dụng.

Nếu một nguồn không hỗ trợ lọc quyền hiệu quả, hãy cân nhắc tách collection/schema theo tenant, dùng view hoặc repository có row-level security, hoặc thêm lớp kiểm tra quyền ở adapter. Chỉ lọc sau khi đã tải toàn bộ dữ liệu nhạy cảm về ứng dụng có thể tạo rủi ro rò rỉ qua log, cache và lỗi xử lý.

## 10. Timeout, retry và lỗi từng nguồn

Custom retriever có thể gọi nhiều dịch vụ mạng. Cần đặt timeout cho từng adapter và cho toàn bộ thao tác retrieval. Nếu gọi tuần tự, tổng thời gian có thể là tổng timeout của các nguồn; nếu gọi song song, cần giới hạn concurrency và quản lý việc hủy các tác vụ đã quá hạn.

| Tình huống | Hành vi cần định nghĩa |
|---|---|
| Query rỗng | Trả danh sách rỗng hoặc từ chối theo hợp đồng |
| Không có tài liệu phù hợp | Trả danh sách rỗng, không tự tạo nội dung |
| Một nguồn trong hybrid timeout | Trả kết quả nguồn còn lại nếu policy cho phép, đồng thời ghi nhận partial failure |
| Tất cả nguồn lỗi | Phát sinh lỗi truy xuất rõ ràng để tầng trên không nhầm với no-result |
| Rate limit | Retry có giới hạn, backoff và jitter nếu thao tác an toàn |
| Lỗi xác thực hoặc filter sai | Không retry vô hạn; báo lỗi cấu hình hoặc quyền |
| Kết quả quá lớn | Giới hạn candidate và trả số lượng theo hợp đồng |

Chính sách trả kết quả một phần cần được quyết định theo độ quan trọng của từng nguồn. Nếu nguồn bắt buộc về chính sách bảo mật không truy cập được, không được âm thầm bỏ qua nguồn đó rồi trả kết quả từ nguồn khác như thể retrieval hoàn chỉnh. Có thể dùng trạng thái lỗi hoặc trạng thái partial được tầng điều phối hiểu rõ.

## 11. Kết nối custom retriever với RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` nhận `DocumentRetriever` qua builder. Nhờ vậy, custom retriever có thể thay thế `VectorStoreDocumentRetriever` trong cùng một luồng RAG:

```java
DocumentRetriever documentRetriever = new CatalogDocumentRetriever(
    catalogSearchPort,
    retrievalScopeProvider,
    8
);

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(documentRetriever)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("Quy trình phê duyệt thay đổi cấu hình là gì?")
    .call()
    .content();
```

Advisor điều phối truy xuất và bổ sung context theo pipeline RAG. Custom retriever chỉ cung cấp danh sách `Document`; nó không cần biết prompt cuối được tạo như thế nào hoặc chat model nào sẽ sinh câu trả lời.

Mặc định, `RetrievalAugmentationAdvisor` không cho phép context rỗng. Khi không tìm thấy tài liệu, query augmenter mặc định hướng mô hình không trả lời câu hỏi. Nếu bật `allowEmptyContext(true)`, ứng dụng phải có chính sách khác để tránh mô hình trả lời chỉ dựa trên kiến thức sẵn có khi yêu cầu bắt buộc phải dựa vào tài liệu. Quyết định này thuộc chính sách generation, không phải trách nhiệm của retriever.

## 12. Kiểm thử custom retriever

Nên kiểm tra retriever ở nhiều lớp. Unit test dùng fake port để xác minh quy tắc; contract test kiểm tra adapter với nguồn dữ liệu; integration test xác nhận hành vi filter và truy vấn trên hạ tầng thật.

| Nhóm kiểm thử | Ca cần xác minh |
|---|---|
| Đầu vào | Query rỗng, query có history/context, ký tự Unicode và truy vấn dài |
| Kết quả | Trả `Document` đúng nội dung, ID và metadata nguồn |
| Giới hạn | Không vượt `maxResults` hoặc giới hạn được cấu hình |
| Thứ tự | Kết quả được xếp theo quy tắc và tie-break ổn định |
| Khử trùng lặp | Cùng chunk từ nhiều nguồn chỉ xuất hiện một lần theo khóa đã chọn |
| Quyền | Tenant và nhóm quyền khác nhau không nhận dữ liệu chéo |
| Phiên bản | Không trả bản draft hoặc retired trong truy vấn thông thường |
| Lỗi | Timeout, rate limit, lỗi xác thực và partial failure được xử lý đúng |
| Tính nhất quán | Metadata cần cho citation không bị mất khi chuyển thành `Document` |

Ví dụ unit test với fake search port:

```java
@Test
void retrieverUsesTrustedScopeAndMapsSourceMetadata() {
    RetrievalScope scope = new RetrievalScope(
        "tenant-a",
        Set.of("support"),
        "vi"
    );
    when(scopeProvider.currentScope()).thenReturn(scope);
    when(searchPort.search("quy trình triển khai", scope, 5))
        .thenReturn(List.of(new CatalogChunk(
            "chunk-01",
            "Kiểm tra readiness trước khi nhận traffic.",
            "deployment-guide",
            "v4",
            "https://kb.example.test/deployment-guide",
            "readiness",
            "tenant-a"
        )));

    List<Document> documents = retriever.retrieve(
        new Query("quy trình triển khai")
    );

    assertThat(documents).hasSize(1);
    assertThat(documents.get(0).getMetadata())
        .containsEntry("source_id", "deployment-guide")
        .containsEntry("source_version", "v4")
        .containsEntry("tenant_id", "tenant-a");
    verify(searchPort).search("quy trình triển khai", scope, 5);
}
```

Test này minh họa kiểm tra mapping và việc dùng scope lấy từ provider. Trong dự án thực, cấu hình mock và constructor theo lớp cụ thể. Bổ sung test âm tính để xác nhận principal tenant B không thể truy xuất chunk tenant A.

Với hybrid retriever, kiểm tra trường hợp một nguồn timeout, hai nguồn trả cùng chunk, score không cùng thang và kết quả cuối vẫn tuân thủ quyền. Không chỉ kiểm tra số lượng kết quả; hãy xác minh ID, nguồn, version, metadata quyền và thứ tự.

## 13. Đo lường và quan sát retriever

Retriever nên phát ra số liệu giúp trả lời được truy vấn đã đi qua nguồn nào và vì sao kết quả được chọn. Các metric hữu ích gồm:

- Số request, số query rỗng và số lần không có kết quả.
- Số candidate từng nguồn và số tài liệu sau khi hợp nhất/khử trùng lặp.
- Độ trễ từng adapter và tổng độ trễ retrieval.
- Tỷ lệ timeout, retry, rate limit và partial failure.
- Tỷ lệ kết quả bị loại bởi filter quyền hoặc phiên bản.
- Phân bố `topK`, độ dài context và số token được đưa sang generation.
- Evidence Recall@k, Precision@k hoặc metric khác trên bộ câu hỏi có nhãn.

Log có thể ghi correlation ID, source name, số lượng kết quả, thời gian và trạng thái. Tránh ghi API key, nội dung tài liệu nhạy cảm hoặc toàn bộ lịch sử hội thoại. Nếu cần debug một query cụ thể, dùng chế độ lấy mẫu có kiểm soát và che dữ liệu theo chính sách.

Khi có nhiều nguồn, hãy quan sát riêng từng nguồn. Một nguồn có thể luôn timeout nhưng nguồn khác vẫn trả kết quả, khiến người dùng chỉ thấy câu trả lời thiếu. Metric partial failure giúp phát hiện tình huống này trước khi chất lượng retrieval suy giảm kéo dài.

## 14. Tiêu chí chọn built-in hay custom retriever

| Tiêu chí | Dùng `VectorStoreDocumentRetriever` | Dùng custom `DocumentRetriever` |
|---|---|---|
| Nguồn chính là vector store | Phù hợp | Chỉ cần nếu có logic bổ sung đáng kể |
| Cần `topK`, threshold và metadata filter | Có sẵn | Tự triển khai hoặc ủy quyền adapter |
| Nguồn là SQL, full-text hoặc knowledge graph | Cần adapter khác | Phù hợp |
| Kết hợp nhiều nguồn | Có thể phối hợp qua mô đun join | Có thể viết hybrid retriever nếu cần một chính sách hợp nhất riêng |
| Quyền truy cập đặc thù | Dùng filter động nếu đáp ứng | Phù hợp khi policy phức tạp hoặc nguồn khác nhau |
| Muốn giảm mã tùy chỉnh | Phù hợp | Tăng trách nhiệm bảo trì và kiểm thử |

Hãy ưu tiên implementation có sẵn khi nó đáp ứng hợp đồng retrieval. Khi tự triển khai, chỉ đưa vào retriever những trách nhiệm thuộc truy xuất: chọn nguồn, áp dụng filter, lấy ứng viên, chuẩn hóa `Document`, hợp nhất và trả danh sách. Việc xếp hạng nâng cao, nén context và tạo câu trả lời có thể đặt ở mô đun post-retrieval hoặc generation phù hợp.

## 15. Quy trình thiết kế và đưa vào sử dụng

1. Xác định nguồn dữ liệu và yêu cầu truy xuất: ngữ nghĩa, từ khóa, SQL, đồ thị hay kết hợp.
2. Định nghĩa schema metadata cho source ID, version, vị trí, tenant và quyền.
3. Quy định hành vi của retriever: empty result, topK, thứ tự, dedup, lỗi và partial failure.
4. Tạo adapter cho từng nguồn và kiểm thử hợp đồng của adapter.
5. Triển khai `DocumentRetriever.retrieve(Query)` để điều phối và trả `Document` đã chuẩn hóa.
6. Gắn retriever vào `RetrievalAugmentationAdvisor` và kiểm tra context được đưa đến generation.
7. Đánh giá bằng bộ câu hỏi có evidence span, theo dõi latency, chi phí và tỷ lệ lỗi.
8. Kiểm tra quyền truy cập, citation và hành vi khi nguồn không khả dụng trước khi triển khai.

Một `DocumentRetriever` tốt có hợp đồng dễ hiểu: nhận một `Query`, trả các `Document` liên quan, đúng phạm vi và có thể truy nguyên. Khi custom retriever tuân thủ hợp đồng đó, Spring AI RAG có thể kết nối nhiều loại nguồn tri thức mà vẫn giữ nguyên cách tổ chức các bước truy xuất, bổ sung ngữ cảnh và sinh câu trả lời.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — DocumentRetriever API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html)
- [Spring AI 2.1.0 — Query API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI — VectorStoreRetriever and VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
