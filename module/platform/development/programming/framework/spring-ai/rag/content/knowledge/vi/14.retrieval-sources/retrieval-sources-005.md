# Truy xuất lai theo khả năng backend và adapter tùy chỉnh

Một câu hỏi RAG có thể cần cả khả năng hiểu ý nghĩa lẫn khả năng tìm khớp chính xác. Người dùng hỏi “Lỗi E-104 khi đồng bộ là gì?”, trong khi tài liệu ghi “E104 – synchronization timeout”. Vector search có thể hiểu hai cách diễn đạt gần nghĩa; lexical search có thể tìm chính xác mã lỗi. Nếu chỉ dùng một chiến lược, hệ thống có thể bỏ sót bằng chứng quan trọng.

Hybrid retrieval kết hợp ít nhất hai chiến lược tìm kiếm, thường là lexical search và vector search. Lexical search tìm từ, cụm từ, mã hoặc trường chính xác; vector search tìm nội dung gần về ngữ nghĩa. Kết quả được hợp nhất và xếp hạng lại bằng cơ chế như Reciprocal Rank Fusion (RRF) hoặc trọng số đã hiệu chỉnh.

Spring AI cung cấp abstraction VectorStore và các thành phần RAG mô đun, nhưng khả năng hybrid search cụ thể phụ thuộc backend. Một số hệ thống có thể chạy truy vấn từ khóa và vector trong cùng một request; một số chỉ cung cấp vector similarity qua adapter chuẩn; một số cần adapter tùy chỉnh hoặc orchestration ở tầng ứng dụng. Bài học này giúp lựa chọn cách triển khai phù hợp, đưa kết quả về Document của Spring AI và giữ nhất quán metadata, quyền truy cập, citation, độ trễ và chi phí trong SPRING_AI_RAG.

## 1. Vì sao chỉ vector search hoặc chỉ lexical search có thể chưa đủ?

Hai chiến lược tìm kiếm có ưu điểm khác nhau.

**Lexical search** tìm dựa trên từ và cấu trúc văn bản. Các hệ thống thường dùng inverted index, phân tích từ, field boost và thuật toán xếp hạng như BM25. Nó hữu ích khi truy vấn chứa:

- Mã lỗi, mã sản phẩm, số điều khoản hoặc tên API.
- Tên riêng, số phiên bản và chuỗi định danh.
- Cụm từ bắt buộc phải xuất hiện trong tài liệu.
- Từ khóa nghiệp vụ có ý nghĩa chính xác.

**Vector search** chuyển câu hỏi và nội dung tài liệu thành embedding rồi tìm các vector gần nhau. Nó hữu ích khi:

- Người dùng diễn đạt khác với câu chữ trong tài liệu.
- Câu hỏi dùng từ đồng nghĩa hoặc ngôn ngữ tự nhiên.
- Nội dung liên quan về ý nghĩa dù không trùng từ.
- Người dùng mô tả vấn đề bằng triệu chứng thay vì tên thuật ngữ.

Ví dụ, người dùng hỏi “Tôi không đăng nhập được sau khi đổi điện thoại”. Tài liệu có thể dùng cụm “thiết lập lại xác thực đa yếu tố trên thiết bị mới”. Vector search có thể nhận ra quan hệ ngữ nghĩa. Nhưng nếu người dùng hỏi “Mã lỗi AUTH-042 nghĩa là gì?”, lexical search thường có lợi thế khi tìm đúng mã.

| Truy vấn | Lexical search | Vector search |
|---|---|---|
| Mã lỗi AUTH-042 | Mạnh khi mã được lập chỉ mục chính xác | Có thể bỏ sót nếu embedding không giữ tốt mã |
| “Không đăng nhập được sau khi đổi điện thoại” | Có thể thiếu từ khóa chính xác | Tốt khi tài liệu dùng thuật ngữ khác |
| Tên API cụ thể | Tìm khớp chính xác | Có thể trả đoạn cùng chủ đề nhưng sai API |
| Câu hỏi diễn đạt tự nhiên | Phụ thuộc từ vựng và analyzer | Thường hiểu ý nghĩa tốt hơn |
| Câu hỏi chứa cả mã và mô tả | Tìm được mã, có thể thiếu ngữ cảnh | Tìm được ngữ cảnh, có thể bỏ mã |

Hybrid retrieval kết hợp hai nguồn bằng chứng để tận dụng ưu điểm của cả hai. Tuy nhiên, nó không tự bảo đảm kết quả tốt hơn. Nếu analyzer sai, embedding model không phù hợp, filter không nhất quán hoặc cách hợp nhất xếp hạng kém, hybrid search có thể thêm nhiễu và tăng chi phí.

## 2. Luồng hybrid retrieval

Một pipeline hybrid điển hình chạy lexical và vector retrieval trên cùng một câu hỏi, sau đó hợp nhất kết quả:

~~~mermaid
flowchart TD
    A["Câu hỏi người dùng"] --> B["Query preparation"]
    B --> C["Retrieval scope / ACL"]
    C --> D1["Lexical search"]
    C --> D2["Vector search"]
    D1 --> E["Rank fusion"]
    D2 --> E
    E --> F["Deduplicate theo chunk ID"]
    F --> G["Rerank / post-process"]
    G --> H["Context builder"]
    H --> I["ChatModel"]
    I --> J["Câu trả lời và citation"]
~~~

Các bước chính:

1. Chuẩn hóa hoặc viết lại câu hỏi nếu cần, đồng thời giữ câu hỏi gốc.
2. Xác định retrieval scope từ danh tính đã xác thực.
3. Chạy lexical search và vector search, có thể song song.
4. Hợp nhất thứ hạng từ hai danh sách.
5. Khử trùng lặp bằng định danh chunk ổn định.
6. Lọc phiên bản và áp dụng post-processing/reranking.
7. Tạo context theo token budget và giữ metadata nguồn.
8. Sinh câu trả lời, sau đó kiểm tra citation nếu nghiệp vụ yêu cầu.

Cần phân biệt hybrid retrieval với query expansion. Query expansion tạo nhiều cách diễn đạt cho cùng một truy vấn; hybrid retrieval dùng nhiều cơ chế tìm kiếm khác nhau. Có thể kết hợp cả hai, nhưng số lượng truy vấn và candidate sẽ tăng nhanh, nên cần giới hạn và đo chi phí.

## 3. Chọn chiến lược theo khả năng backend

Không có một cách triển khai duy nhất phù hợp mọi vector database. Trước khi viết adapter, hãy kiểm tra backend đang hỗ trợ gì ở phiên bản và gói dịch vụ cụ thể.

| Khả năng backend | Cách triển khai | Khi phù hợp |
|---|---|---|
| Native hybrid query | Gửi keyword query và vector query trong cùng request; backend tự hợp nhất | Backend có lexical index, vector index và rank fusion tích hợp |
| Native vector + native full-text tách API | Gọi hai API của cùng backend rồi hợp nhất ở ứng dụng | Backend có cả hai chức năng nhưng không có một request hybrid phù hợp |
| VectorStore + search engine riêng | Gọi Spring AI VectorStore và một lexical search service, sau đó fusion | Hai hệ thống đã tồn tại hoặc có yêu cầu tìm kiếm riêng |
| Custom DocumentRetriever | Bao bọc native hybrid API hoặc nhiều retriever trong một adapter Spring AI | Muốn dùng hybrid retrieval trong RetrievalAugmentationAdvisor |
| Vector-only backend | Kết hợp thêm lexical engine hoặc thay đổi backend | Backend không có full-text search phù hợp |

Một quyết định quan trọng là nơi thực hiện rank fusion:

- **Fusion ở backend:** backend nhận cả hai truy vấn, áp dụng filter và xếp hạng trong một request. Ứng dụng nhận một danh sách đã hợp nhất.
- **Fusion ở ứng dụng:** mỗi retriever trả một danh sách riêng; ứng dụng chuẩn hóa định danh, hợp nhất và xếp hạng lại.
- **Fusion trong adapter:** custom DocumentRetriever gọi nhiều nguồn và trả về một danh sách Document thống nhất cho tầng RAG.

Ưu tiên native hybrid khi backend hỗ trợ đầy đủ các yêu cầu về filter, quyền, ranking và quan sát. Dùng orchestration ở ứng dụng khi cần phối hợp nhiều nguồn hoặc backend không cung cấp chiến lược mong muốn.

## 4. Ranh giới của VectorStore trong Spring AI

Spring AI có abstraction VectorStore để thêm Document và thực hiện similarity search. API này giúp ứng dụng thay đổi vector store mà không phải viết lại toàn bộ phần lưu trữ và truy xuất vector.

Ví dụ:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Lỗi AUTH-042 khi đăng nhập")
    .topK(10)
    .similarityThreshold(0.70)
    .build();

List<Document> vectorResults =
    vectorStore.similaritySearch(request);
~~~

Lệnh trên thực hiện vector similarity search theo khả năng của VectorStore. API chuẩn này không phải một hợp đồng portable cho mọi loại lexical search, BM25 hoặc native hybrid query. Không nên giả định mọi implementation VectorStore đều có cùng khả năng keyword search hoặc cùng cơ chế fusion.

Một backend có thể hỗ trợ hybrid search ở native API nhưng adapter VectorStore của Spring AI chỉ phơi bày một phần chức năng đó qua interface chung. Khi cần tính năng riêng của backend, có thể:

- Truy cập native client nếu implementation cung cấp phương thức đó.
- Dùng SDK/client của backend trong một adapter do ứng dụng quản lý.
- Viết một DocumentRetriever thực hiện native hybrid query.
- Dùng một lexical retriever riêng rồi hợp nhất với VectorStore.

Spring AI 2.1.0 có các implementation vector store cung cấp native client để truy cập tính năng backend-specific. Ví dụ, tài liệu AzureVectorStore mô tả getNativeClient() trả về SearchClient; tài liệu ElasticsearchVectorStore mô tả native Elasticsearch client. Việc có native client và các thao tác được hỗ trợ cần xác minh trên implementation cụ thể.

## 5. Native hybrid search: để backend xử lý cả hai nhánh

Native hybrid search phù hợp khi một backend quản lý cả nội dung có thể tìm kiếm bằng từ khóa và trường vector. Ứng dụng gửi câu hỏi văn bản cùng vector truy vấn; backend chạy hai nhánh và hợp nhất kết quả.

### Azure AI Search

Azure AI Search hỗ trợ truy vấn hybrid trong cùng một search request: trường search thực hiện full-text search, còn vectorQueries thực hiện vector search. Hai nhánh chạy song song và kết quả được hợp nhất bằng Reciprocal Rank Fusion (RRF).

Một request khái niệm có dạng:

~~~json
{
  "search": "Lỗi AUTH-042 khi đăng nhập",
  "vectorQueries": [
    {
      "kind": "vector",
      "vector": [0.12, -0.04, 0.31],
      "fields": "contentVector",
      "k": 20
    }
  ],
  "filter": "tenantId eq 'tenant-a'",
  "top": 10
}
~~~

Đây là JSON minh họa cấu trúc request; ba phần tử vector chỉ minh họa kiểu số, không phải embedding dùng được cho index thực tế. Trường vector phải chứa đủ số thực theo dimensions đã khai báo; filter phải theo schema và cú pháp OData của index. Tenant phải lấy từ danh tính đã xác thực ở server.

AzureVectorStore trong Spring AI cung cấp VectorStore API và có thể truy cập native SearchClient qua getNativeClient(). Nếu cần gọi hybrid request có cả search và vectorQueries, adapter có thể dùng native client thay vì chỉ gọi similaritySearch. Schema index cần có trường văn bản được đánh dấu searchable, trường vector có dimensions/algorithm phù hợp và các trường metadata được cấu hình filterable.

### Elasticsearch

Elasticsearch hỗ trợ kết hợp full-text/BM25 và dense vector kNN. Native retriever API có thể kết hợp nhiều nhánh bằng Reciprocal Rank Fusion hoặc chiến lược ranking được backend hỗ trợ.

Spring AI ElasticsearchVectorStore cung cấp vector similarity search và native Elasticsearch client qua getNativeClient(). Khi cần truy vấn hybrid với BM25 cùng kNN, ứng dụng có thể dùng native Elasticsearch client trong adapter riêng rồi ánh xạ kết quả thành Document.

Cần lưu ý cấu hình index: trường văn bản phải được phân tích theo analyzer phù hợp; trường dense_vector phải có đúng dimensions và similarity; metadata filter cần áp dụng nhất quán cho lexical và vector retriever.

### Khi dùng native hybrid

Ưu điểm:

- Một backend quản lý schema, quyền và dữ liệu.
- Hai nhánh có thể chạy trong cùng request.
- Backend có thể tối ưu candidate generation và fusion.
- Dễ giữ filter đồng nhất giữa lexical và vector search.
- Ứng dụng nhận một danh sách đã xếp hạng.

Điểm cần kiểm tra:

- Native hybrid có được hỗ trợ ở phiên bản backend và gói dịch vụ đang dùng không?
- Có hỗ trợ filter trước hoặc trong candidate generation không?
- Có điều chỉnh được số candidate lexical và vector không?
- Backend dùng RRF, weighted fusion hay thuật toán khác?
- Có semantic reranking hoặc reranking riêng không?
- Score trả về là score vector, lexical hay fused score?
- Có thể truy vết score và thứ hạng của từng nhánh không?

Không lấy threshold của vector search áp trực tiếp lên fused score. Điểm sau RRF có thang đo khác điểm cosine hoặc BM25.

## 6. Orchestration ở ứng dụng: phối hợp nhiều retriever

Khi backend không có native hybrid hoặc ứng dụng cần kết hợp các hệ thống khác nhau, có thể chạy hai retriever độc lập:

- Vector retriever dùng Spring AI VectorStore.
- Lexical retriever dùng search engine, SQL full-text hoặc một dịch vụ tìm kiếm khác.

Mỗi nhánh trả về danh sách Document đã được xếp hạng. Ứng dụng hợp nhất theo chunk ID hoặc document ID và dùng RRF để tạo thứ hạng chung.

~~~mermaid
flowchart LR
    A["Query"] --> B["Retrieval coordinator"]
    B --> C["VectorStoreDocumentRetriever"]
    B --> D["LexicalSearchService"]
    C --> E["Ranked vector list"]
    D --> F["Ranked lexical list"]
    E --> G["RRF fusion"]
    F --> G
    G --> H["Unique Documents"]
~~~

Ví dụ orchestration trong service:

~~~java
public List<Document> retrieveHybrid(
        String question,
        RetrievalScope scope) {

    List<Document> vectorResults =
        vectorRetriever.search(question, scope, 20);

    List<Document> lexicalResults =
        lexicalRetriever.search(question, scope, 20);

    return rrfFusion.fuse(
        List.of(vectorResults, lexicalResults),
        60,
        10
    );
}
~~~

Trong ví dụ, vectorRetriever, lexicalRetriever, RetrievalScope và rrfFusion là thành phần do ứng dụng định nghĩa. Chúng không phải các class có sẵn của Spring AI. Mỗi retriever cần trả Document có ID ổn định và metadata nguồn.

Orchestration cho phép kết hợp nhiều backend và thay đổi chiến lược từng nhánh. Đổi lại, ứng dụng phải tự quản lý concurrency, timeout, lỗi từng nhánh, filter, rank fusion, deduplication và telemetry.

## 7. Hợp nhất thứ hạng bằng Reciprocal Rank Fusion

Lexical score và vector score thường không cùng thang đo. BM25 có thể lớn hơn 10; cosine có thể nằm trong một vùng hẹp; một backend khác có thể trả distance càng thấp càng tốt. Cộng trực tiếp raw score dễ khiến một nhánh lấn át nhánh còn lại.

Reciprocal Rank Fusion (RRF) hợp nhất dựa trên thứ hạng thay vì cộng trực tiếp raw score:

\[
RRF(d)=\sum_{i=1}^{m}\frac{1}{k+r_i(d)}
\]

Trong đó:

- d là Document.
- m là số danh sách kết quả.
- r_i(d) là thứ hạng của Document trong danh sách thứ i, tính từ 1.
- k là hằng số điều chỉnh mức đóng góp của thứ hạng.

Ví dụ, một chunk đứng hạng 2 trong vector search và hạng 1 trong lexical search sẽ nhận điểm:

\[
\frac{1}{60+2}+\frac{1}{60+1}
\]

Nếu chunk khác chỉ xuất hiện ở hạng 1 của vector search, điểm của nó là:

\[
\frac{1}{60+1}
\]

Chunk xuất hiện cao ở nhiều nhánh thường được ưu tiên hơn. Giá trị 60 là một hằng số thường dùng trong ví dụ RRF, không phải top-k và không phải ngưỡng similarity. Cần đánh giá giá trị phù hợp với số candidate và đặc điểm dữ liệu.

### Ví dụ hợp nhất

| Chunk | Hạng vector | Hạng lexical | Nhận xét |
|---|---:|---:|---|
| C01 | 1 | 8 | Khớp ngữ nghĩa mạnh |
| C02 | 4 | 1 | Khớp chính xác thuật ngữ/mã |
| C03 | 2 | 2 | Được cả hai nhánh xếp hạng cao |
| C04 | Không có | 3 | Chỉ được lexical search tìm thấy |
| C05 | 3 | Không có | Chỉ được vector search tìm thấy |

RRF có thể đưa C03 lên cao vì cả hai nhánh đều đánh giá tốt. C01 và C02 vẫn giữ giá trị vì mỗi nhánh có thể tìm ra bằng chứng mà nhánh kia bỏ sót.

### Weighted score có thể dùng khi nào?

Weighted fusion có dạng khái quát:

\[
S(d)=\alpha S_{vector}(d)+\beta S_{lexical}(d)
\]

Cách này phù hợp khi hai score đã được chuẩn hóa hoặc hiệu chỉnh trên dữ liệu validation. Nếu raw score không cùng phân phối, trọng số alpha/beta không giải quyết được khác biệt thang đo.

RRF thường là điểm khởi đầu an toàn hơn khi score không tương thích. Weighted fusion có thể hữu ích khi backend cung cấp score đã chuẩn hóa hoặc nhóm phát triển có dữ liệu gán nhãn đủ để hiệu chỉnh.

## 8. Deduplicate và giữ provenance

Một chunk có thể xuất hiện ở cả lexical và vector result. Khi hợp nhất, không nên đưa cùng nội dung vào context hai lần.

Dùng chunk ID ổn định làm khóa dedupe. Không chỉ so sánh nội dung văn bản vì hai chunk giống câu chữ nhưng thuộc tenant, tài liệu hoặc phiên bản khác nhau có thể cần giữ riêng.

Nên giữ các metadata:

| Metadata | Mục đích |
|---|---|
| chunkId | Định danh đoạn tài liệu |
| docId | Định danh tài liệu gốc |
| source | Nguồn tài liệu |
| version | Phiên bản tài liệu |
| retrievalSources | Các nhánh đã tìm thấy chunk |
| vectorRank | Hạng trong vector retrieval |
| lexicalRank | Hạng trong lexical retrieval |
| vectorScore | Raw score của vector backend nếu có |
| lexicalScore | Raw score của lexical backend nếu có |
| fusedScore | Điểm hợp nhất nếu ứng dụng tính |
| retrievalStrategy | Native hybrid hoặc application fusion |

Không ghi đè raw score bằng fused score. Giữ riêng các trường để có thể điều tra vì sao một Document đứng ở vị trí cụ thể. Nếu một nhánh không tìm thấy chunk, rank của nhánh đó nên được xem là không có thay vì gán một giá trị tùy tiện.

## 9. Tạo custom DocumentRetriever cho Spring AI

Spring AI định nghĩa DocumentRetriever để lấy Document từ một nguồn dữ liệu dựa trên Query. Interface này là điểm mở rộng phù hợp khi muốn tích hợp native hybrid API hoặc phối hợp nhiều retriever.

Một adapter có thể nhận Query, gọi gateway của backend và chuyển kết quả thành Document:

~~~java
public interface HybridSearchGateway {
    List<HybridSearchHit> search(
        String queryText,
        RetrievalScope scope,
        int limit
    );
}

public record HybridSearchHit(
    String id,
    String content,
    Map<String, Object> metadata,
    double fusedScore,
    int rank
) {}

public final class BackendHybridDocumentRetriever
        implements DocumentRetriever {

    private final HybridSearchGateway gateway;
    private final RetrievalScopeProvider scopeProvider;
    private final int limit;

    public BackendHybridDocumentRetriever(
            HybridSearchGateway gateway,
            RetrievalScopeProvider scopeProvider,
            int limit) {
        this.gateway = gateway;
        this.scopeProvider = scopeProvider;
        this.limit = limit;
    }

    @Override
    public List<Document> retrieve(Query query) {
        RetrievalScope scope = scopeProvider.currentScope();

        return gateway.search(query.text(), scope, limit)
            .stream()
            .map(hit -> {
                Map<String, Object> metadata =
                    new HashMap<>(hit.metadata());

                metadata.put("retrievalStrategy", "native-hybrid");
                metadata.put("fusedScore", hit.fusedScore());
                metadata.put("retrievalRank", hit.rank());

                return new Document(
                    hit.id(),
                    hit.content(),
                    metadata
                );
            })
            .toList();
    }
}
~~~

Trong ví dụ:

- DocumentRetriever, Query và Document là abstraction của Spring AI.
- HybridSearchGateway, HybridSearchHit, RetrievalScope và RetrievalScopeProvider là kiểu do ứng dụng định nghĩa.
- Gateway gọi native API của Azure AI Search, Elasticsearch hoặc backend khác.
- Scope được lấy từ ngữ cảnh xác thực phía server.
- Adapter chuyển kết quả về Document để phần RAG phía sau không phụ thuộc trực tiếp vào SDK của backend.

Gateway có thể thực hiện native hybrid query trong một request hoặc gọi hai nhánh rồi fusion ở ứng dụng. Cần bảo đảm ID, content và metadata được ánh xạ nhất quán; không bỏ source, page, version hoặc quyền truy cập khi tạo Document.

### Gắn adapter vào RetrievalAugmentationAdvisor

Sau khi có DocumentRetriever, có thể dùng nó trong RetrievalAugmentationAdvisor:

~~~java
DocumentRetriever hybridRetriever =
    new BackendHybridDocumentRetriever(
        hybridSearchGateway,
        retrievalScopeProvider,
        20
    );

Advisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(hybridRetriever)
        .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user("Lỗi AUTH-042 khi đăng nhập là gì?")
    .call()
    .content();
~~~

RetrievalAugmentationAdvisor điều phối việc lấy Document và bổ sung context cho ChatModel. Adapter có thể ẩn chi tiết backend, còn ChatClient và tầng generation tiếp tục làm việc với các Document chuẩn.

Cần thêm dependency RAG phù hợp của Spring AI và kiểm tra API theo BOM đang sử dụng. Ví dụ dựa trên hợp đồng DocumentRetriever và Query của Spring AI 2.1.x; kiểu cấu hình gateway và SDK native là phần triển khai của ứng dụng.

## 10. Kết hợp VectorStore và lexical retriever bằng adapter

Nếu không có native hybrid API, custom DocumentRetriever có thể gọi hai dịch vụ riêng:

~~~java
public final class CompositeHybridDocumentRetriever
        implements DocumentRetriever {

    private final VectorSearchService vectorRetriever;
    private final LexicalDocumentSearch lexicalRetriever;
    private final RetrievalScopeProvider scopeProvider;
    private final ReciprocalRankFusion fusion;

    @Override
    public List<Document> retrieve(Query query) {
        RetrievalScope scope = scopeProvider.currentScope();

        List<Document> vectorDocs =
            vectorRetriever.search(query.text(), scope);

        List<Document> lexicalDocs =
            lexicalRetriever.search(query.text(), scope);

        return fusion.merge(
            List.of(vectorDocs, lexicalDocs),
            60,
            10
        );
    }
}
~~~

Đây là skeleton minh họa. VectorSearchService và LexicalDocumentSearch là wrapper do ứng dụng định nghĩa. Có thể triển khai VectorSearchService bằng cách gọi VectorStoreDocumentRetriever của Spring AI hoặc VectorStore.similaritySearch; LexicalDocumentSearch có thể dùng SDK search engine.

Một số lưu ý:

- Cả hai nhánh phải dùng cùng retrieval scope.
- Chạy song song có giới hạn nếu backend cho phép.
- Dùng cùng chunk ID và cùng phiên bản corpus.
- Lưu rank/score gốc của từng nhánh.
- Dedupe sau khi fusion.
- Xử lý trường hợp một nhánh timeout hoặc trả lỗi.
- Không để lỗi của lexical search khiến ứng dụng âm thầm coi kết quả vector-only là hybrid thành công.

Nếu chỉ một nhánh hoạt động, có thể fallback theo chính sách đã định, nhưng phải gắn trạng thái fallback vào trace và không so sánh kết quả đó như một lần hybrid đầy đủ.

## 11. DocumentJoiner và giới hạn của phép nối danh sách

Spring AI có DocumentJoiner để hợp nhất các Document được truy xuất từ nhiều truy vấn hoặc nguồn. ConcatenationDocumentJoiner nối danh sách, loại bản sao theo ID, giữ score của Document và sắp kết quả theo score giảm dần.

ConcatenationDocumentJoiner phù hợp khi cần hợp nhất kết quả đơn giản và score có cùng ngữ nghĩa. Nó không tự động biến raw BM25 score và cosine similarity thành một thang điểm thống nhất. Nếu cần rank fusion có kiểm soát, hãy dùng:

- Native backend RRF nếu backend cung cấp.
- Một custom DocumentJoiner thực hiện RRF.
- Một composite DocumentRetriever đã hợp nhất trước khi trả kết quả.

Nếu dùng DocumentJoiner tùy chỉnh, cần giữ map từ Query đến các danh sách Document và lưu rank theo từng nhánh. Với một hybrid adapter đã trả danh sách cuối cùng, không cần thêm một joiner chỉ để nối lại cùng danh sách.

## 12. Metadata filter và authorization phải áp dụng cho mọi nhánh

Hybrid retrieval làm tăng bề mặt truy xuất. Nếu vector branch lọc tenant nhưng lexical branch không lọc, dữ liệu ngoài quyền vẫn có thể lọt vào context.

Các nguyên tắc:

1. Xác thực người dùng trước retrieval.
2. Tạo RetrievalScope ở server từ tenant, role và quyền thực tế.
3. Truyền cùng scope đến lexical và vector branch.
4. Áp dụng filter trong truy vấn backend khi có thể, trước khi tạo candidate set.
5. Kiểm tra quyền lần nữa trước khi fusion/context nếu có nguồn dữ liệu khác nhau.
6. Không nhận tenantId hoặc accessGroup từ nội dung câu hỏi.
7. Cache key phải chứa retrieval scope và phiên bản corpus.
8. Citation/link nguồn chỉ được trả về khi người dùng có quyền truy cập.

Filter portable của Spring AI giúp mô tả metadata condition theo cú pháp chung cho nhiều VectorStore. Nhưng filter lexical native có thể dùng cú pháp riêng. Adapter phải chuyển cùng một chính sách quyền sang cả hai nhánh và kiểm tra kết quả chuyển đổi. Nếu retrieval chạy bất đồng bộ, cần capture retrieval scope đã xác thực và truyền nó an toàn vào task; không giả định ThreadLocal hoặc SecurityContext tự xuất hiện ở mọi executor.

Không nên truy xuất tất cả tài liệu rồi mới lọc quyền ở cuối. Việc đó có thể làm nội dung trái quyền xuất hiện trong log, reranker, cache hoặc prompt trung gian.

## 13. Thiết kế index để hỗ trợ hybrid search

Hybrid retrieval chỉ hiệu quả nếu index có dữ liệu phù hợp cho cả lexical và vector search.

### Trường nội dung

Trường văn bản cần được lập chỉ mục để lexical engine phân tích từ, token, cụm từ và trường dữ liệu. Tùy miền, có thể cần analyzer cho tiếng Việt, xử lý dấu, từ ghép, mã định danh hoặc synonym.

Không nên dùng một analyzer duy nhất cho mọi trường. Ví dụ:

- Trường content dùng analyzer phù hợp ngôn ngữ.
- Trường code hoặc productId giữ nguyên token để tìm exact match.
- Trường title có thể được boost cao hơn.
- Trường source/version/tenant phục vụ filter, không nhất thiết tham gia scoring.

### Trường vector

Embedding vector phải có đúng dimensions và được tạo từ embedding model/revision tương thích. Query vector phải nằm trong cùng embedding space với document vector. Nếu model thay đổi, cần quản lý index version và re-embedding theo kế hoạch.

### ID và metadata

Lexical index và vector index cần ánh xạ cùng một chunk ID. Nếu mỗi backend tạo ID riêng, ứng dụng phải có registry ánh xạ để fusion không tạo bản sao.

Các metadata quan trọng:

| Trường | Dùng cho |
|---|---|
| chunkId | Dedupe và trích dẫn |
| docId | Truy vết tài liệu |
| source | Hiển thị nguồn |
| version | Chọn bản có hiệu lực |
| tenantId | Phân vùng dữ liệu |
| accessGroup | Kiểm soát quyền |
| title/section | Context và citation |
| page | Truy vết tài liệu phân trang |
| language | Lọc hoặc chọn analyzer |
| effectiveFrom/effectiveTo | Hiệu lực nội dung |

## 14. Query preparation và exact-match protection

Query preparation có thể giúp hai nhánh nhận truy vấn phù hợp hơn:

- Giữ nguyên câu hỏi gốc để không mất mã hoặc điều kiện.
- Tách mã định danh, số điều khoản và chuỗi exact match thành các trường phụ.
- Chuẩn hóa khoảng trắng hoặc ký tự mà không thay đổi nội dung mã.
- Viết lại câu hỏi hội thoại thành truy vấn độc lập nếu thiếu chủ thể.
- Mở rộng từ đồng nghĩa khi cần tăng lexical recall.

Không để query rewriting thay đổi mã, số tiền, ngày tháng, phủ định hoặc tên sản phẩm. Có thể dùng một cấu trúc query plan:

~~~json
{
  "originalQuery": "Lỗi AUTH-042 khi đăng nhập là gì?",
  "semanticQuery": "Nguyên nhân và cách xử lý lỗi xác thực khi đăng nhập",
  "exactTerms": ["AUTH-042"],
  "filters": {
    "tenantId": "tenant-a",
    "language": "vi"
  }
}
~~~

Đây là cấu trúc minh họa do ứng dụng định nghĩa. Exact terms nên được đưa vào lexical query hoặc trường keyword phù hợp; semanticQuery dùng cho vector branch. Các filter nhạy cảm phải được tạo từ server-side context.

## 15. Chọn chiến lược fusion và reranking

Sau khi nhận hai danh sách kết quả, cần chọn cách hợp nhất phù hợp.

| Chiến lược | Cách làm | Ưu điểm | Rủi ro |
|---|---|---|---|
| RRF | Cộng điểm nghịch đảo theo rank | Không cần score cùng thang đo | Không dùng trực tiếp độ lớn raw score |
| Weighted score | Chuẩn hóa rồi cộng điểm có trọng số | Điều chỉnh được ưu tiên từng nhánh | Cần hiệu chỉnh và theo dõi drift |
| Rank interleaving | Xen kẽ kết quả từ từng nhánh | Đơn giản, có thể bảo đảm đa dạng | Thứ hạng cuối có thể không phản ánh relevance |
| Native fusion | Để backend thực hiện | Ít round trip, tận dụng tối ưu backend | Phụ thuộc backend và phiên bản |

Reranker có thể chạy sau fusion để đánh giá lại cặp câu hỏi–Document. Candidate set thường nên lớn hơn context cuối cùng nhưng phải có giới hạn để kiểm soát chi phí.

Không nên rerank tất cả kết quả nếu retrieval đã có chất lượng tốt. Đo uplift về nDCG, citation support và answer correctness so với chi phí cùng latency phát sinh.

## 16. Xử lý lỗi, timeout và partial results

Khi có hai nhánh, một nhánh có thể lỗi trong khi nhánh còn lại hoạt động. Cần xác định hành vi rõ ràng:

- Nếu native hybrid query lỗi toàn bộ, trả lỗi hoặc fallback theo chính sách.
- Nếu orchestration có một nhánh timeout, có thể dùng nhánh còn lại nếu nghiệp vụ cho phép.
- Gắn trạng thái partial-result vào trace.
- Không đánh dấu retrieval là hybrid success nếu chỉ có một nhánh.
- Dùng timeout riêng cho từng backend.
- Retry có giới hạn cho lỗi tạm thời, không retry vô hạn lỗi cấu hình.
- Giới hạn concurrency để tránh làm cạn connection pool.
- Theo dõi tỷ lệ lỗi theo nhánh.

Nếu câu hỏi cần mã chính xác nhưng lexical branch lỗi, vector-only fallback có thể không tìm đúng mã. Có thể phân loại truy vấn có exact identifier và áp dụng chính sách fail-closed hoặc thông báo giới hạn thay vì âm thầm trả kết quả thiếu.

## 17. Quan sát và đánh giá hybrid retrieval

Cần đánh giá hybrid so với hai baseline: lexical-only và vector-only. Giữ corpus, chunking, embedding model, filter và bộ câu hỏi cố định.

### Tập truy vấn kiểm chứng

Bao gồm ít nhất:

1. Câu hỏi ngữ nghĩa không có từ khóa trùng.
2. Câu hỏi có mã lỗi hoặc mã sản phẩm.
3. Câu hỏi chứa cả mã chính xác và mô tả tự nhiên.
4. Câu hỏi có từ viết tắt hoặc synonym.
5. Câu hỏi cần nhiều đoạn bằng chứng.
6. Câu hỏi không có đáp án trong corpus.
7. Câu hỏi với hai tenant có quyền khác nhau.
8. Câu hỏi liên quan đến phiên bản tài liệu đã hết hiệu lực.

### Chỉ số nên đo

| Chỉ số | Mục tiêu |
|---|---|
| Recall@k | Tìm được bằng chứng liên quan |
| Precision@k | Giảm candidate không liên quan |
| MRR/nDCG | Đưa bằng chứng quan trọng lên đầu |
| Exact-match recall | Tìm đúng mã và chuỗi định danh |
| Citation accuracy | Nguồn dẫn trỏ đúng chunk |
| Unique-source ratio | Giảm việc top-k bị chiếm bởi bản sao |
| p50/p95 latency | Kiểm soát thời gian truy xuất |
| Error/partial rate | Theo dõi lỗi từng nhánh |
| Cost/query | Đo embedding, search và reranker |
| Unauthorized retrieval count | Phải bằng 0 |

Không chỉ so sánh fused score trung bình. Score của BM25, cosine và RRF có thang đo khác nhau. Hãy so sánh thứ hạng và các metric retrieval trên tập câu hỏi có nhãn.

### Trace cần lưu

- requestId và query gốc.
- Query đã chuẩn hóa hoặc exact terms.
- retrieval scope đã áp dụng, không lưu secret.
- Backend, metric và phiên bản index.
- Candidate list của từng nhánh.
- Raw score, rank và thời gian của từng nhánh.
- Chiến lược fusion và fused rank.
- Số Document sau dedupe và reranking.
- Context cuối cùng, token count và citation ID.
- Trạng thái fallback/partial cùng nguyên nhân.

Log và trace phải tuân thủ chính sách dữ liệu. Có thể lưu ID, hash và metadata tối thiểu thay cho toàn bộ nội dung nhạy cảm.

## 18. Lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| Hybrid trả nhiều kết quả nhưng chất lượng giảm | Fusion chưa phù hợp hoặc candidate quá rộng | Đánh giá từng nhánh và điều chỉnh candidate/fusion |
| Exact code không đứng đầu | Analyzer tách hoặc biến đổi mã | Dùng trường keyword/exact và kiểm tra analyzer |
| Vector branch tốt nhưng lexical branch nhiễu | Analyzer, synonym hoặc field boost sai | Hiệu chỉnh schema và query field |
| Một nhánh chiếm toàn bộ kết quả | Cộng raw score không cùng thang đo | Dùng RRF hoặc chuẩn hóa có kiểm chứng |
| Cùng chunk xuất hiện hai lần | Dedupe theo text thay vì chunk ID | Dùng ID ổn định và giữ provenance |
| Score sau fusion thấp hơn vector score | RRF có thang điểm khác | Không dùng threshold vector cho fused score |
| Kết quả sai tenant | Một nhánh không áp dụng ACL | Tạo retrieval scope chung phía server |
| Latency tăng mạnh | Hai nhánh chạy tuần tự hoặc concurrency quá cao | Chạy song song có giới hạn, đo từng stage |
| Vector và lexical index lệch dữ liệu | Ingestion không đồng bộ | Dùng chung chunk ID/version và kiểm tra index lag |
| Không thể điều tra kết quả | Chỉ log fused score | Lưu raw rank/score từng nhánh và fusion metadata |

## 19. Bài thực hành: tạo hybrid retriever cho mã lỗi

Dùng corpus giả lập có các tài liệu:

- AUTH-042: lỗi xác thực khi token hết hạn.
- AUTH-057: lỗi xác thực đa yếu tố trên thiết bị mới.
- SYNC-104: lỗi timeout khi đồng bộ.
- GUIDE-LOGIN: hướng dẫn đăng nhập và khôi phục tài khoản.

Thực hiện:

1. Nạp cùng tập chunk vào vector store và lexical index, giữ chunkId và version giống nhau.
2. Tạo bộ câu hỏi gồm “AUTH-042 là gì?”, “Tôi không đăng nhập được sau khi đổi điện thoại?” và “Lỗi đồng bộ bị timeout xử lý thế nào?”.
3. Chạy vector-only retrieval và lưu top-k.
4. Chạy lexical-only retrieval và lưu top-k.
5. Chạy native hybrid nếu backend hỗ trợ; nếu không, tạo hai nhánh ở ứng dụng.
6. Hợp nhất kết quả bằng RRF và dedupe theo chunkId.
7. So sánh thứ hạng của AUTH-042, AUTH-057 và SYNC-104 trong từng chiến lược.
8. Tạo custom DocumentRetriever trả kết quả hybrid về Document của Spring AI.
9. Gắn adapter vào RetrievalAugmentationAdvisor và kiểm tra context.
10. Thử filter tenant; xác nhận không có Document trái quyền ở cả hai nhánh.
11. Tạo một lỗi giả lập ở lexical branch và kiểm tra fallback/partial-result.
12. So sánh Recall@k, MRR, citation accuracy, p95 latency và cost/query.

Bài thực hành đạt khi người học giải thích được tại sao lexical search tìm đúng mã, vector search tìm được cách diễn đạt tương đương, hybrid fusion xếp hạng ra sao và adapter bảo toàn metadata cùng quyền truy cập như thế nào.

## 20. Checklist trước khi phát hành hybrid retrieval

- [ ] Đã đo baseline lexical-only và vector-only.
- [ ] Đã xác minh backend hỗ trợ native hybrid hay cần adapter.
- [ ] Đã xác định nơi thực hiện rank fusion.
- [ ] Schema có trường searchable, vector và metadata filter phù hợp.
- [ ] Chunk ID và version nhất quán giữa các index.
- [ ] Query exact terms được giữ nguyên.
- [ ] Raw score và rank của từng nhánh được giữ riêng.
- [ ] Fusion dùng RRF hoặc weighted score đã hiệu chỉnh.
- [ ] Không áp dụng threshold vector trực tiếp lên fused score.
- [ ] Dedupe theo ID ổn định và giữ provenance.
- [ ] Cùng retrieval scope/ACL được áp dụng cho mọi nhánh.
- [ ] Có timeout, retry giới hạn và chính sách partial/fallback.
- [ ] Có trace theo từng nhánh và bước fusion.
- [ ] Đã đánh giá Recall@k, Precision@k, MRR/nDCG, citation và latency.
- [ ] Đã kiểm tra tenant isolation và câu hỏi ngoài phạm vi.
- [ ] Đã đo chi phí truy vấn, embedding và reranking.

Hybrid retrieval giúp SPRING_AI_RAG kết hợp khả năng tìm đúng thuật ngữ của lexical search với khả năng hiểu ý nghĩa của vector search. Hãy tận dụng native hybrid khi backend hỗ trợ tốt; khi cần phối hợp nhiều nguồn hoặc kiểm soát logic riêng, xây dựng adapter theo hợp đồng DocumentRetriever của Spring AI. Trong cả hai cách, chất lượng đến từ schema phù hợp, filter nhất quán, fusion có cơ sở và đánh giá bằng tập truy vấn thực tế.

## 21. Tài liệu tham khảo

- Spring AI Reference 2.1.0 — Vector Stores: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI Reference 2.1.0 — Retrieval Augmented Generation: https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI API — DocumentRetriever: https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/DocumentRetriever.html
- Spring AI Reference — Azure AI Search Vector Store: https://docs.spring.io/spring-ai/reference/api/vectordbs/azure.html
- Spring AI Reference — Elasticsearch Vector Store: https://docs.spring.io/spring-ai/reference/api/vectordbs/elasticsearch.html
- Microsoft Learn — Hybrid search in Azure AI Search: https://learn.microsoft.com/en-us/azure/search/hybrid-search-how-to-query
- Microsoft Learn — Hybrid search ranking with RRF: https://learn.microsoft.com/en-us/azure/search/hybrid-search-ranking
- Elastic Documentation — Hybrid search: https://www.elastic.co/docs/solutions/search/hybrid-search

