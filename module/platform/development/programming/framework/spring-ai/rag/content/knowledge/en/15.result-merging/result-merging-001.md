# Vai trò của DocumentJoiner sau nhiều truy vấn hoặc nhiều nguồn

Trong ứng dụng **SPRING_AI_RAG**, một câu hỏi có thể tạo ra nhiều truy vấn mở rộng, hoặc hệ thống có thể tìm kiếm đồng thời trên nhiều nguồn dữ liệu như vector store, search engine và catalog nghiệp vụ. Mỗi nhánh retrieval trả về một danh sách `Document` có thứ tự riêng. Trước khi đưa bằng chứng vào context của mô hình, ứng dụng cần hợp nhất các danh sách này, xử lý tài liệu trùng lặp và tạo một tập kết quả thống nhất.

Spring AI cung cấp interface `DocumentJoiner` cho bước đó. Nó nhận kết quả theo từng query và từng nguồn, sau đó trả về một danh sách `Document`. `ConcatenationDocumentJoiner` là implementation có sẵn, thực hiện nối danh sách, loại trùng theo ID và sắp xếp theo score. Khi cần hợp nhất thứ hạng từ nhiều danh sách theo Reciprocal Rank Fusion (RRF), ứng dụng có thể triển khai `DocumentJoiner` tùy chỉnh.

## 1. Vì sao cần ghép kết quả retrieval?

Một lần tìm kiếm vector thường bắt đầu từ một query và một nguồn dữ liệu. Nhưng một pipeline RAG thực tế có thể mở rộng câu hỏi thành nhiều query hoặc lấy bằng chứng từ nhiều hệ thống:

- `MultiQueryExpander` tạo nhiều cách diễn đạt để tăng khả năng tìm thấy tài liệu.
- Một câu hỏi có thể được truy vấn trên nhiều vector store hoặc nhiều collection.
- Hệ thống có thể kết hợp vector search với full-text search, SQL, knowledge graph hoặc API nghiệp vụ.
- Một nguồn có thể chứa tài liệu chính sách, nguồn khác chứa runbook, FAQ hoặc hồ sơ sản phẩm.

Ví dụ người dùng hỏi “Làm thế nào xử lý lỗi 429 khi tạo embedding?”. Pipeline có thể chạy ba nhánh:

1. Vector search với câu hỏi gốc tìm được hướng dẫn retry.
2. Vector search với query mở rộng “embedding API rate limit và backoff” tìm được runbook xử lý throttling.
3. Full-text search tìm được trang có tên lỗi `Too Many Requests` và cấu hình giới hạn request.

Mỗi nhánh có thứ tự và score riêng. Nếu gửi cả ba danh sách nguyên trạng vào prompt, một đoạn có thể xuất hiện nhiều lần, các tài liệu có cùng nội dung có thể chiếm hết context, hoặc thứ tự kết quả phụ thuộc thứ tự gọi nguồn. `DocumentJoiner` gom các danh sách về một tập để những bước sau có thể lọc, rerank, giới hạn token và tạo câu trả lời.

```mermaid
flowchart TD
    Q[Câu hỏi người dùng] --> E[Query expansion]
    E --> Q1[Query gốc]
    E --> Q2[Query biến thể 1]
    E --> Q3[Query biến thể 2]
    Q1 --> R1[Vector store]
    Q2 --> R2[Vector store]
    Q3 --> R3[Full-text search]
    R1 --> L1[Danh sách Document 1]
    R2 --> L2[Danh sách Document 2]
    R3 --> L3[Danh sách Document 3]
    L1 --> J[DocumentJoiner]
    L2 --> J
    L3 --> J
    J --> P[Post-processing / rerank]
    P --> C[Context selection]
    C --> G[Chat model]
```

## 2. DocumentJoiner nằm ở đâu trong pipeline RAG?

`DocumentJoiner` thuộc giai đoạn Retrieval của Modular RAG. Nó chạy sau khi các `DocumentRetriever` trả kết quả và trước các `DocumentPostProcessor` xử lý tập tài liệu đã hợp nhất.

| Giai đoạn | Thành phần | Trách nhiệm |
| --- | --- | --- |
| Pre-retrieval | `QueryTransformer`, `QueryExpander` | Chuẩn hóa hoặc tạo nhiều query |
| Retrieval | `DocumentRetriever` | Truy vấn một nguồn và trả danh sách Document |
| Retrieval | `DocumentJoiner` | Hợp nhất các danh sách theo query/nguồn, xử lý trùng và xếp hạng kết quả hợp nhất |
| Post-retrieval | `DocumentPostProcessor` | Rerank, lọc, loại nội dung dư thừa hoặc nén tài liệu |
| Generation | `QueryAugmenter` | Bổ sung các Document đã chọn vào query gửi đến chat model |

Trong `RetrievalAugmentationAdvisor`, khi có `QueryExpander`, advisor chạy retrieval cho các query trên `TaskExecutor`, sau đó chuyển các kết quả cho joiner. Nếu không có query expander, advisor chỉ thực hiện một query. Joiner mặc định là `ConcatenationDocumentJoiner`. Có thể thay implementation bằng `.documentJoiner(...)` trong builder. [Spring AI Reference — Retrieval Augmentation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

Joiner không thay thế retriever và cũng không tạo embedding. Nó nhận những Document đã được tìm thấy, chuẩn hóa thành một danh sách để pipeline tiếp tục xử lý. “Nối” ở đây là nối các danh sách kết quả; joiner không ghép văn bản của nhiều Document thành một đoạn nội dung mới.

## 3. Hợp đồng DocumentJoiner và cấu trúc dữ liệu đầu vào

Interface Spring AI `DocumentJoiner` có dạng tổng quát:

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;

public interface DocumentJoiner
        extends Function<Map<Query, List<List<Document>>>, List<Document>> {

    List<Document> join(Map<Query, List<List<Document>>> documentsForQuery);

    @Override
    default List<Document> apply(Map<Query, List<List<Document>>> documentsForQuery) {
        return join(documentsForQuery);
    }
}
```

Phương thức `apply(...)` được cung cấp thông qua `Function` và ủy quyền cho `join(...)`. Cấu trúc `Map<Query, List<List<Document>>>` biểu diễn:

- **Key `Query`**: query đã được dùng cho một nhánh retrieval.
- **List bên trong**: các danh sách kết quả tương ứng với những nguồn/retriever được gọi cho query đó.
- **Document trong mỗi danh sách**: tài liệu đã được retrieval trả về, thường đã có ID, metadata và có thể có relevance score.
- **Giá trị trả về**: một danh sách Document đã hợp nhất.

Ví dụ minh họa dữ liệu đầu vào:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.join.DocumentJoiner;

Query originalQuery = new Query("Xử lý HTTP 429 khi gọi embedding API");
Query expandedQuery = new Query("Embedding provider rate limit và retry backoff");

Map<Query, List<List<Document>>> results = Map.of(
        originalQuery, List.of(
                vectorStoreResultsForOriginal,
                fullTextResultsForOriginal
        ),
        expandedQuery, List.of(
                vectorStoreResultsForExpanded,
                runbookResultsForExpanded
        )
);

DocumentJoiner joiner = new ConcatenationDocumentJoiner();
List<Document> merged = joiner.join(results);
```

Trong ví dụ, mỗi query có hai danh sách kết quả từ hai nguồn. Trên thực tế, `RetrievalAugmentationAdvisor` và các module retrieval chịu trách nhiệm xây dựng cấu trúc đầu vào này. Khi gọi joiner trực tiếp, ứng dụng phải giữ được quan hệ query–nguồn để có thể truy vết kết quả và kiểm thử từng nhánh.

Xem [DocumentJoiner API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/DocumentJoiner.html) để biết chữ ký và package chính xác.

## 4. ConcatenationDocumentJoiner hoạt động như thế nào?

`ConcatenationDocumentJoiner` là implementation dựng sẵn của Spring AI. Nó nối các danh sách Document thành một tập kết quả, loại tài liệu trùng theo `Document.id`, giữ lần xuất hiện đầu tiên, giữ score của lần xuất hiện đó và sắp xếp các Document duy nhất theo score giảm dần.

Các quy tắc cần nhớ:

1. **Dedupe theo ID**: hai Document có cùng ID được xem là cùng một tài liệu.
2. **Giữ lần xuất hiện đầu tiên**: khi trùng ID, occurrence đầu tiên được giữ lại.
3. **Giữ score gốc**: joiner không cộng hoặc trung bình score của các occurrence.
4. **Sắp xếp giảm dần**: kết quả duy nhất được sắp xếp theo score. `Document.getScore()` có thể trả `null` nếu nguồn không gán score; hãy chuẩn hóa hoặc xử lý trường hợp này theo adapter và phiên bản đang triển khai trước khi phụ thuộc vào thứ tự kết quả.

Ví dụ:

| Nguồn kết quả | Thứ tự | Document ID | Score |
| --- | ---: | --- | ---: |
| Query gốc / Vector | 1 | `policy-429` | 0.91 |
| Query gốc / Vector | 2 | `runbook-rate-limit` | 0.84 |
| Query mở rộng / Vector | 1 | `runbook-rate-limit` | 0.88 |
| Query mở rộng / Vector | 2 | `faq-embedding` | 0.81 |
| Query gốc / Full-text | 1 | `faq-embedding` | Không có score |

Sau khi ghép, `policy-429` giữ score `0.91`; `runbook-rate-limit` giữ occurrence đầu tiên với score `0.84`; `faq-embedding` giữ occurrence đầu tiên với score `0.81`. Các occurrence còn lại bị loại. Joiner không thay score `0.84` thành `0.88` dù occurrence sau có score cao hơn.

Điểm này có ý nghĩa khi nhiều retriever trả score trên các thang đo khác nhau. `ConcatenationDocumentJoiner` không chuẩn hóa score và cũng không tính điểm tổng hợp. “Lần xuất hiện đầu tiên” phụ thuộc thứ tự duyệt các danh sách đầu vào; nếu ứng dụng cần kết quả lặp lại, hãy cung cấp cấu trúc đầu vào có thứ tự xác định và không dựa vào thứ tự ngẫu nhiên của một `Map`. Hành vi được mô tả trong [ConcatenationDocumentJoiner API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/ConcatenationDocumentJoiner.html).

## 5. Dedupe theo Document ID: điều kiện để ghép đúng

Vì joiner nhận diện trùng lặp bằng `Document.id`, ID phải đại diện ổn định cho cùng một đơn vị nội dung trên mọi nhánh retrieval. Nếu cùng một chunk được tìm thấy từ vector store và full-text search nhưng hai adapter tạo ID khác nhau, joiner sẽ xem chúng là hai tài liệu khác nhau dù nội dung giống hệt.

Ngược lại, nếu hai tài liệu độc lập tình cờ dùng cùng ID, joiner có thể loại nhầm một tài liệu. Điều này dễ xảy ra khi nhiều nguồn tự tạo ID dạng `1`, `doc-001` hoặc dùng khóa cục bộ chỉ duy nhất trong một collection.

Nên xác định ID có namespace theo nguồn hoặc ID canonical trong catalog:

```text
tenant_id : source_system : source_document_id : document_version : chunk_id
```

Nếu cùng một chunk được đồng bộ sang nhiều nguồn và cần được dedupe, các nguồn phải ánh xạ về cùng canonical ID. Nếu hai bản ghi cùng nội dung nhưng khác ý nghĩa nguồn, hãy giữ ID riêng và dùng metadata để chỉ ra quan hệ tương đồng.

Không nên dedupe chỉ bằng cách so sánh text thuần. Hai đoạn có nội dung giống nhau có thể khác phiên bản, tenant, quyền truy cập hoặc vị trí nguồn. Trước khi gộp, cần kiểm tra các thuộc tính định danh và provenance. Với tài liệu có phiên bản, nên đưa `document_version` hoặc revision vào ID để không gộp nhầm bản cũ với bản mới.

## 6. Join nhiều query và join nhiều nguồn

Hai tình huống có thể xuất hiện riêng hoặc cùng lúc:

### Nhiều query, một nguồn

`MultiQueryExpander` tạo các biến thể của câu hỏi. Mỗi query được gửi đến cùng một vector store. Một chunk có thể xuất hiện trong nhiều danh sách vì các query cùng tìm được nó. Joiner cần loại occurrence trùng để không chiếm context nhiều lần.

### Một query, nhiều nguồn

Một query được gửi đến vector store, full-text search và một catalog. Mỗi nguồn có cách xếp hạng riêng. Joiner gom kết quả để bước sau có thể đánh giá trên cùng một tập tài liệu.

### Nhiều query, nhiều nguồn

Mỗi query có thể được gửi đến nhiều retriever. Đây là cấu trúc tổng quát mà `Map<Query, List<List<Document>>>` biểu diễn. Số danh sách đầu vào có thể tăng theo số query nhân số nguồn; cần theo dõi tải và giới hạn số ứng viên trước khi tạo context.

```mermaid
flowchart TD
    Q[Query đầu vào] --> E[QueryExpander]
    E --> Q1[Query A]
    E --> Q2[Query B]
    Q1 --> V1[Vector Store]
    Q1 --> F1[Full-text Search]
    Q2 --> V2[Vector Store]
    Q2 --> F2[Full-text Search]
    V1 --> J[DocumentJoiner]
    F1 --> J
    V2 --> J
    F2 --> J
    J --> D[Danh sách Document duy nhất]
```

## 7. Ví dụ cấu hình joiner trong RetrievalAugmentationAdvisor

Trong Spring AI, có thể cấu hình `ConcatenationDocumentJoiner` rõ ràng trong `RetrievalAugmentationAdvisor`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RagJoinConfiguration {

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            ChatModel queryExpansionChatModel,
            VectorStore vectorStore) {

        var queryExpander = MultiQueryExpander.builder()
                .chatClientBuilder(ChatClient.builder(queryExpansionChatModel))
                .numberOfQueries(2)
                .includeOriginal(true)
                .build();

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(5)
                .similarityThreshold(0.60)
                .build();

        return RetrievalAugmentationAdvisor.builder()
                .queryExpander(queryExpander)
                .documentRetriever(retriever)
                .documentJoiner(new ConcatenationDocumentJoiner())
                .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatClient.Builder chatClientBuilder,
            RetrievalAugmentationAdvisor retrievalAugmentationAdvisor) {
        return chatClientBuilder
                .defaultAdvisors(retrievalAugmentationAdvisor)
                .build();
    }
}
```

Với `numberOfQueries(2)` và `includeOriginal(true)`, expander tạo hai biến thể và giữ query gốc, tức có ba nhánh retrieval. `topK(5)` giới hạn tối đa năm Document cho mỗi nhánh. Trước khi join, có thể có tối đa 15 occurrence; sau join số Document duy nhất thường thấp hơn vì nhiều query tìm được cùng chunk.

Trong cấu hình này, nếu không chỉ định joiner, `RetrievalAugmentationAdvisor` mặc định dùng `ConcatenationDocumentJoiner`. Việc khai báo rõ giúp người đọc nhận ra vị trí hợp nhất và dễ thay bằng chiến lược khác khi cần. [Spring AI Reference — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

## 8. Khi nào ConcatenationDocumentJoiner là đủ?

Concatenation thường phù hợp khi:

- Các danh sách đến từ cùng một vector store và cùng một cách tính similarity score.
- Các nguồn có score cùng thang đo và có ý nghĩa tương tự.
- Mục tiêu chính là gộp kết quả, loại ID trùng và giữ score hiện có.
- Sau join vẫn có bước rerank hoặc post-processing để quyết định thứ tự cuối.

Ví dụ, nhiều query mở rộng đều được tìm trên cùng embedding model, cùng vector store và cùng metric. Score của các nhánh tương đối đồng nhất nên việc giữ score đầu tiên có thể đáp ứng được nhu cầu đơn giản.

Tuy nhiên, khi danh sách đến từ nhiều công cụ khác nhau, score có thể không so sánh trực tiếp được. Một vector store có score cosine gần 1 là tốt, trong khi một search engine có `_score` không bị giới hạn trong cùng khoảng. Nếu chỉ sắp xếp số học các score đó, nguồn có thang điểm lớn hơn có thể chiếm đầu danh sách dù mức liên quan thực tế không cao hơn.

Trong trường hợp này, hãy dùng rank fusion, chuẩn hóa score theo từng nguồn hoặc rerank tập hợp nhất bằng một mô hình chung. Không nên cộng trực tiếp score thô của các backend khi chưa chứng minh chúng cùng ý nghĩa.

## 9. Reciprocal Rank Fusion khi score giữa các nguồn không tương thích

Reciprocal Rank Fusion (RRF) kết hợp thứ hạng thay vì cộng score gốc. Một tài liệu được xếp hạng cao trong nhiều danh sách sẽ có điểm hợp nhất cao hơn. Công thức phổ biến:

\[
RRF(d) = \sum_{r \in R} \frac{1}{k + rank_r(d)}
\]

Trong đó:

- `d` là một Document.
- `R` là tập các danh sách kết quả (mỗi query hoặc mỗi nguồn tạo một ranking list).
- `rank_r(d)` là thứ hạng bắt đầu từ 1 của Document trong danh sách `r`.
- `k` là hằng số làm giảm ảnh hưởng của chênh lệch giữa các vị trí đầu; một giá trị thường dùng trong RRF là 60.
- Nếu Document không xuất hiện trong một danh sách, danh sách đó không đóng góp điểm cho Document.

Ví dụ với `k = 60`:

| Document | Rank trong vector | Rank trong full-text | Điểm RRF gần đúng |
| --- | ---: | ---: | ---: |
| `policy-429` | 1 | 4 | `1/61 + 1/64 = 0.0320` |
| `runbook-429` | 2 | 1 | `1/62 + 1/61 = 0.0325` |
| `faq-embedding` | 3 | Không có | `1/63 = 0.0159` |

`runbook-429` xếp thứ hai trong vector search nhưng đứng đầu full-text search, nên tổng điểm RRF nhỉnh hơn `policy-429`. Điều này giúp tài liệu có thứ hạng tốt ổn định trên nhiều nguồn được ưu tiên, dù raw score của các nguồn không cùng thang đo.

Trong Spring AI 2.1.0, `DocumentJoiner` là extension point để triển khai cách ghép và xếp hạng như RRF. API public liệt kê `ConcatenationDocumentJoiner` là implementation dựng sẵn; không nên giả định có sẵn một `ReciprocalRankFusionDocumentJoiner` trong dependency chuẩn. Nếu cần RRF, hãy viết implementation riêng hoặc dùng thư viện đã được dự án lựa chọn và kiểm chứng. [DocumentJoiner API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/DocumentJoiner.html)

## 10. Ví dụ triển khai RRF bằng DocumentJoiner tùy chỉnh

Ví dụ dưới đây minh họa một implementation tối giản. Nó dùng ID để gom Document trùng, cộng đóng góp theo thứ hạng của từng danh sách và gán điểm RRF vào score của Document đầu tiên đại diện cho ID đó.

```java
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.join.DocumentJoiner;

public final class ReciprocalRankFusionDocumentJoiner implements DocumentJoiner {

    private final int rankConstant;

    public ReciprocalRankFusionDocumentJoiner(int rankConstant) {
        if (rankConstant <= 0) {
            throw new IllegalArgumentException("rankConstant must be positive");
        }
        this.rankConstant = rankConstant;
    }

    @Override
    public List<Document> join(Map<Query, List<List<Document>>> documentsForQuery) {
        Map<String, Candidate> candidates = new HashMap<>();

        for (List<List<Document>> sourceResults : documentsForQuery.values()) {
            for (List<Document> rankedDocuments : sourceResults) {
                Set<String> seenInThisList = new HashSet<>();

                for (int index = 0; index < rankedDocuments.size(); index++) {
                    Document document = rankedDocuments.get(index);

                    // Một ID chỉ đóng góp một lần trong cùng một ranking list.
                    if (!seenInThisList.add(document.getId())) {
                        continue;
                    }

                    Candidate candidate = candidates.computeIfAbsent(
                            document.getId(),
                            ignored -> new Candidate(document));

                    int rank = index + 1; // RRF dùng rank bắt đầu từ 1.
                    candidate.addScore(1.0 / (this.rankConstant + rank));
                }
            }
        }

        return candidates.values().stream()
                .sorted(Comparator
                        .comparingDouble(Candidate::score)
                        .reversed()
                        .thenComparing(candidate -> candidate.document().getId()))
                .map(candidate -> candidate.document()
                        .mutate()
                        .score(candidate.score())
                        .build())
                .toList();
    }

    private static final class Candidate {
        private final Document document;
        private double score;

        private Candidate(Document document) {
            this.document = document;
        }

        private void addScore(double contribution) {
            this.score += contribution;
        }

        private Document document() {
            return this.document;
        }

        private double score() {
            return this.score;
        }
    }
}
```

Có thể gắn joiner tùy chỉnh vào advisor:

```java
return RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(new ReciprocalRankFusionDocumentJoiner(60))
        .build();
```

Đây là ví dụ minh họa cách triển khai hợp đồng, cần được kiểm thử với phiên bản Spring AI và kiểu Document thực tế của dự án. Điểm `Document.score` sau join là điểm RRF, không còn là raw similarity score từ vector store. Nếu cần lưu điểm gốc để phân tích, hãy lưu riêng trong metadata hoặc telemetry trước khi fusion và ghi rõ loại score.

## 11. Dedupe, hợp nhất metadata và bảo toàn provenance

Joiner thường chọn một Document làm đại diện cho mỗi ID. Nhưng nhiều nguồn có thể bổ sung thông tin metadata khác nhau cho cùng một nội dung:

- Vector store có `similarity` và `embedding_model`.
- Full-text search có `highlight` hoặc `matched_fields`.
- Catalog có `canonical_url`, `document_version` và `owner`.
- Hệ thống phân quyền có nhãn classification hoặc access group.

`ConcatenationDocumentJoiner` giữ nguyên Document đầu tiên nên metadata từ các occurrence khác không tự động được hợp nhất. Nếu cần tổng hợp metadata, hãy triển khai joiner riêng hoặc dùng một bước enrichment sau join. Không ghi đè metadata nguồn tin cậy bằng dữ liệu không xác thực từ một retriever khác.

Nên tách metadata thành các nhóm:

| Nhóm metadata | Ví dụ | Xử lý khi join |
| --- | --- | --- |
| Định danh/provenance | `source_document_id`, `document_version`, `chunk_id`, `source_ref` | Phải nhất quán với canonical ID; không tùy tiện chọn nguồn khác |
| Quyền truy cập | `tenant_id`, `access_group`, `classification` | Giữ điều kiện nghiêm ngặt; xác minh trước khi đưa vào context |
| Thuộc nguồn retrieval | `retrieval_source`, `matched_query`, `raw_score`, `rank` | Có thể lưu danh sách nguồn/rank trong cấu trúc riêng để phân tích |
| Hiển thị citation | `title`, `page_number`, `section_path`, `url` | Hợp nhất theo catalog và kiểm tra quyền truy cập khi mở |

Metadata trong Spring AI `Document` thường được giới hạn ở kiểu scalar để tương thích vector database. Nếu cần lưu danh sách các nguồn đã tìm thấy một Document, có thể ghi trong telemetry hoặc catalog riêng, thay vì nhồi một mảng object phức tạp vào metadata vector store.

## 12. Score không giống nhau giữa các nguồn

Một lỗi thường gặp là coi mọi `Document.score` đều có cùng ý nghĩa. Trên thực tế:

- Một vector store có thể trả similarity score trong khoảng 0–1, tùy distance metric và adapter.
- Một search engine có thể trả relevance score không bị giới hạn trong khoảng đó.
- Một retriever SQL có thể không có score, hoặc tự gán score dựa trên quy tắc nghiệp vụ.
- Một nguồn có thể trả khoảng cách mà giá trị nhỏ hơn mới tốt hơn, trong khi nguồn khác trả similarity mà giá trị lớn hơn tốt hơn.

`ConcatenationDocumentJoiner` sắp xếp theo score giảm dần và giữ score đầu tiên. Vì vậy, trước khi dùng với nhiều backend, cần xác định:

1. Score có cùng hướng tốt/xấu không?
2. Score có cùng thang đo và được tính theo cùng một metric không?
3. Score null được xử lý thế nào?
4. Các danh sách đầu vào đã được sắp xếp tốt nhất trước chưa?
5. Có cần normalize, rank fusion hoặc rerank bằng một model chung không?

Nếu không thể chứng minh score tương thích, hãy dùng RRF dựa trên rank hoặc một reranker chung sau join. Không cộng raw score từ các nguồn khác nhau chỉ vì chúng cùng là kiểu `double`.

## 13. DocumentJoiner khác DocumentPostProcessor như thế nào?

Hai thành phần đứng gần nhau trong pipeline nhưng có mục tiêu khác:

| Thành phần | Đầu vào | Công việc | Kết quả |
| --- | --- | --- | --- |
| `DocumentJoiner` | Nhiều danh sách Document theo query/nguồn | Hợp nhất, dedupe, rank fusion | Một danh sách Document chung |
| `DocumentPostProcessor` | Query và danh sách Document đã hợp nhất | Rerank theo mức trả lời câu hỏi, lọc nội dung, nén hoặc loại nhiễu | Danh sách đã xử lý để tạo context |

Ví dụ, RRF có thể nâng một chunk lên vì nó xuất hiện ở vị trí cao trong nhiều nguồn. Sau đó một reranker có thể đánh giá trực tiếp mức độ chunk trả lời câu hỏi và sắp xếp lại. Joiner hợp nhất tín hiệu thứ hạng; post-processor đánh giá chất lượng ứng viên theo một tiêu chí tiếp theo.

Không nên dùng joiner để viết lại nội dung, cắt ngắn chunk hoặc sinh câu trả lời. Những tác vụ đó thuộc transformer, post-processor hoặc query augmenter phù hợp.

## 14. Giới hạn số kết quả sau khi join

Nếu có `Q` truy vấn, `S` nguồn trên mỗi truy vấn và mỗi nguồn trả tối đa `K` Document, số occurrence trước join có giới hạn lý thuyết:

\[
N_{raw}^{max} = Q \times S \times K
\]

Ví dụ, ba query, hai nguồn và `topK = 5` có thể tạo tối đa 30 occurrence. Số Document duy nhất sau join có thể thấp hơn nhiều nếu các nguồn cùng tìm thấy một chunk.

Không nên đưa toàn bộ danh sách đã join vào prompt ngay khi kho tri thức lớn. Hãy tiếp tục:

1. Loại tài liệu không hợp lệ hoặc không đủ quyền.
2. Rerank theo câu hỏi gốc.
3. Loại các chunk gần trùng hoặc nội dung lặp.
4. Giữ các đoạn có tính bổ sung, tránh chỉ chọn nhiều chunk cùng một nguồn.
5. Chọn context theo ngân sách token và giữ thông tin citation.

Nếu có nhiều nguồn, có thể đặt giới hạn số tài liệu tối đa cho mỗi nguồn để tránh một nguồn có số lượng kết quả lớn lấn át toàn bộ context. Đây là chính sách sau join hoặc một phần của custom joiner, tùy yêu cầu.

## 15. Bảo mật khi hợp nhất kết quả nhiều nguồn

Hợp nhất không làm mất yêu cầu kiểm soát truy cập. Mỗi nhánh retrieval phải áp dụng tenant/ACL filter phù hợp trước khi trả Document. Sau join, ứng dụng vẫn cần xác minh metadata và nguồn trước khi tạo context.

- Không cho phép một retriever bỏ qua tenant filter chỉ vì nguồn khác đã áp dụng.
- Nếu cùng nội dung xuất hiện ở nguồn có quyền khác nhau, không tự động giữ metadata quyền của occurrence đầu tiên mà chưa xác minh chính sách.
- Dedupe không được làm mất provenance cần cho audit và citation.
- Nội dung từ các nguồn đều là dữ liệu không đáng tin cậy; joiner không thể phát hiện prompt injection chỉ bằng ID hoặc score.
- Khi người dùng mở citation, API nguồn phải kiểm tra quyền truy cập lại.
- Log nguồn, rank và ID ở mức tối thiểu cần thiết; tránh ghi nội dung nhạy cảm vào telemetry.

Nếu hai nguồn có quyền truy cập khác nhau, nên lọc từng nguồn theo cùng principal trước khi join. Khi không thể xác định quyền của Document, loại khỏi context hoặc đưa vào luồng cách ly theo chính sách đã định nghĩa.

## 16. Kiểm thử DocumentJoiner

Nên có unit test cho joiner và integration test cho pipeline `RetrievalAugmentationAdvisor`.

| Ca kiểm thử | Dữ liệu | Kết quả mong đợi |
| --- | --- | --- |
| Nhiều query | Hai query có các danh sách kết quả riêng | Tất cả Document hợp lệ được ghép |
| Nhiều nguồn | Một query có nhiều danh sách từ các retriever | Kết quả từ các nguồn đều xuất hiện |
| Trùng ID | Cùng Document ID có mặt ở nhiều danh sách | Chỉ một Document được giữ |
| Trùng nội dung, khác ID | Hai ID khác nhau nhưng text giống nhau | Không tự động gộp nếu chưa có quy tắc canonical dedupe |
| Khác nội dung, trùng ID | Hai nguồn dùng nhầm cùng ID cho hai tài liệu | Phát hiện xung đột ID và sửa namespace |
| Score khác nhau | Score null, score nhỏ/lớn và score từ nguồn khác metric | Thứ tự phù hợp với chiến lược join đã chọn |
| Concatenation duplicate | Occurrence sau có score cao hơn occurrence đầu | Xác nhận occurrence đầu và score đầu được giữ |
| RRF | Document xuất hiện cao trong nhiều ranking list | Điểm fusion tăng theo tổng đóng góp rank |
| Danh sách rỗng | Một nguồn không có kết quả | Các nguồn còn lại vẫn được xử lý |
| Một nguồn lỗi | Retriever timeout hoặc lỗi kết nối | Xử lý partial failure theo policy và ghi nhận nguồn lỗi |
| Metadata/citation | Document được tìm thấy từ nhiều nguồn | Citation giữ đúng source ID, version và vị trí |
| Tenant isolation | Các nguồn chứa Document từ nhiều tenant | Không có Document ngoài phạm vi được phép đi vào context |

Với custom RRF, kiểm tra thêm:

- Rank bắt đầu từ 1.
- Một Document chỉ đóng góp một lần trong cùng ranking list.
- Document xuất hiện ở nhiều list được cộng các đóng góp tương ứng.
- Document không xuất hiện ở một list không nhận đóng góp từ list đó.
- Hằng số `k` phải dương và được cấu hình nhất quán.
- Tie-break phải xác định để kết quả lặp lại có thứ tự ổn định.
- Score sau join phải được nhận diện là điểm fusion, không bị nhầm với similarity score ban đầu.

## 17. Quan sát chất lượng ghép kết quả

Để biết joiner có cải thiện retrieval hay chỉ tăng số lượng tài liệu, nên theo dõi:

- Số query và số nguồn được gọi cho mỗi request.
- Số occurrence trước join và số Document duy nhất sau join.
- Tỷ lệ trùng lặp theo ID và tỷ lệ nội dung gần trùng.
- Tỷ lệ Document không có score hoặc metadata nguồn không đầy đủ.
- Phân phối score trước/sau join; với RRF, phân phối rank fusion score.
- Tỷ lệ mỗi nguồn đóng góp vào top context và số nguồn có bằng chứng được giữ.
- Latency join, kích thước tập ứng viên và số token context cuối.
- Recall@K, nDCG, citation correctness và groundedness sau khi thay joiner.

Nên gắn `request_id`, `query_id`, `retrieval_source` và `document_id` trong trace/log để truy vết một Document đến nhánh retrieval đã tìm thấy nó. Không dùng ID tài liệu hoặc tenant làm metric label có cardinality cao; ghi chúng trong log/tracing có kiểm soát.

## 18. Quy trình lựa chọn và triển khai

1. Xác định có bao nhiêu query và bao nhiêu nguồn retrieval trong pipeline.
2. Chuẩn hóa Document ID để cùng một đơn vị nội dung có ID nhất quán giữa các nhánh.
3. Xác định metadata nguồn, version, tenant, ACL và citation cần giữ.
4. Bắt đầu với `ConcatenationDocumentJoiner` khi các score tương thích và mục tiêu là ghép/dedupe.
5. Dùng custom joiner với RRF khi cần hợp nhất thứ hạng từ các nguồn có score không tương thích.
6. Thêm `DocumentPostProcessor` để rerank hoặc lọc theo câu hỏi sau khi join.
7. Giới hạn số ứng viên và chọn context theo ngân sách token.
8. Kiểm thử duplicate ID, score, partial failure, metadata và tenant isolation.
9. Đo chất lượng trước/sau join bằng tập câu hỏi có bằng chứng chuẩn.
10. Theo dõi latency, duplicate ratio, nguồn đóng góp và citation correctness sau triển khai.

`DocumentJoiner` giúp pipeline RAG chuyển nhiều danh sách retrieval thành một tập bằng chứng nhất quán để xử lý tiếp. Khi ID được chuẩn hóa, score được hiểu đúng và chiến lược ghép phù hợp với số nguồn, hệ thống có thể giảm trùng lặp, tận dụng kết quả từ nhiều query và giữ lại tài liệu có ích cho bước rerank và tạo câu trả lời.

## Tài liệu tham khảo

- [Spring AI 2.1.0 Reference — Document Join](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): vai trò DocumentJoiner và `ConcatenationDocumentJoiner` trong Modular RAG.
- [Spring AI API — DocumentJoiner](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/DocumentJoiner.html): interface, generic input map và phương thức `join`.
- [Spring AI API — ConcatenationDocumentJoiner](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/join/ConcatenationDocumentJoiner.html): dedupe theo ID, giữ occurrence đầu và score, sắp xếp score giảm dần.
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html): ID, metadata, relevance score và `mutate()`.
- [Spring AI API — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html): cấu hình query expander, document retriever, document joiner và task executor.
