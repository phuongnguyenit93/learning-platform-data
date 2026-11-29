# DocumentPostProcessor và vị trí hậu xử lý truy xuất

Trong một ứng dụng Retrieval-Augmented Generation (RAG), vector store thường trả về một tập tài liệu ứng viên dựa trên độ tương đồng giữa embedding của câu hỏi và embedding của các chunk. Tập kết quả này là đầu vào cho bước xây dựng context, nhưng chưa chắc đã là tập tốt nhất để gửi đến mô hình ngôn ngữ. Kết quả có thể chứa chunk trùng lặp, tài liệu hết hiệu lực, đoạn ít liên quan hoặc nhiều đoạn gần như nói cùng một ý.

Spring AI cung cấp `DocumentPostProcessor` để xử lý danh sách `Document` sau bước retrieval. Thành phần này cho phép lọc, sắp xếp, loại trùng, tinh lọc hoặc xếp hạng lại candidate trước khi chúng trở thành context cho chat model. Khi đặt đúng vị trí, post-processing giúp giảm nhiễu và sử dụng ngân sách context hiệu quả hơn; khi đặt sai hoặc lọc quá mạnh, nó có thể loại mất bằng chứng cần thiết.

Bài học thuộc chương **Xếp hạng và tinh lọc** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Xác định vị trí của `DocumentPostProcessor` trong pipeline RAG.
- Phân biệt retrieval, filtering, deduplication, reranking và context selection.
- Viết một `DocumentPostProcessor` tùy chỉnh trong Spring AI.
- Kết hợp nhiều bước hậu xử lý theo thứ tự rõ ràng.
- Bảo toàn ID, metadata, phiên bản và vị trí nguồn của `Document`.
- Đánh giá tác động của hậu xử lý đến Recall@k, Precision@k, citation và chi phí.

## 1. Vị trí của DocumentPostProcessor trong pipeline

Retrieval và post-processing giải quyết hai nhiệm vụ khác nhau. Retrieval tìm một tập candidate có khả năng liên quan. Post-processing xem xét tập candidate đó để quyết định tài liệu nào nên tiếp tục, thứ tự nào phù hợp và bao nhiêu nội dung nên được đưa vào context.

Luồng RAG khái quát:

```mermaid
flowchart TD
    Q[Câu hỏi người dùng] --> T[Query transformation nếu cần]
    T --> R[DocumentRetriever]
    V[(VectorStore / Search index)] <--> R
    R --> C[Candidate Documents]
    C --> J[Hợp nhất kết quả nếu có nhiều truy vấn]
    J --> P[DocumentPostProcessor]
    P --> S[Documents đã tinh lọc và xếp hạng]
    S --> A[Prompt / Context augmentation]
    A --> L[Chat model]
    L --> O[Câu trả lời]
```

Trong luồng một truy vấn, `DocumentPostProcessor` nhận danh sách document do retriever trả về. Trong luồng multi-query, các danh sách có thể được hợp nhất trước để post-processor nhìn thấy toàn bộ candidate và loại trùng trên phạm vi chung. Vị trí chính xác của bước hợp nhất phụ thuộc cấu hình advisor và phiên bản Spring AI, nhưng nguyên tắc là post-processing cần chạy sau khi có candidate và trước khi nội dung được đưa vào prompt.

Ví dụ, vector store trả về 10 chunk. Trong đó có ba chunk cùng trích một điều khoản, hai chunk thuộc phiên bản chính sách cũ, một chunk có điểm liên quan thấp và bốn chunk hỗ trợ các phần khác nhau của câu hỏi. Post-processor có thể loại chunk cũ, gộp bản trùng theo ID, xếp hạng lại phần còn lại rồi chọn các đoạn phù hợp nhất cho context.

## 2. DocumentPostProcessor làm gì?

`DocumentPostProcessor` là abstraction hậu xử lý danh sách `Document` trong RAG module của Spring AI. Về mặt sử dụng, processor nhận `Query` cùng danh sách tài liệu được truy xuất và trả về danh sách đã xử lý. API thường có dạng:

```java
List<Document> process(Query query, List<Document> documents);
```

`Query` cung cấp câu truy vấn để processor hiểu tiêu chí liên quan; danh sách `Document` là tập candidate cần xử lý. Processor có thể trả về danh sách rỗng nếu không có tài liệu nào đáp ứng điều kiện, hoặc danh sách mới có thứ tự và số lượng khác với đầu vào.

Các nhiệm vụ thường gặp:

| Nhiệm vụ | Mục đích | Ví dụ |
|---|---|---|
| Filtering | Loại tài liệu không đáp ứng điều kiện | Bỏ tài liệu đã hết hiệu lực |
| Deduplication | Loại các bản ghi trùng | Giữ một chunk cho mỗi `chunkId` |
| Score filtering | Loại candidate dưới ngưỡng | Bỏ kết quả có điểm rerank quá thấp |
| Reranking | Tính lại mức liên quan theo query và nội dung | Dùng cross-encoder xếp hạng lại top 20 |
| Diversity selection | Giảm các đoạn lặp ý, tăng độ bao phủ | Chọn các đoạn từ nhiều mục khác nhau |
| Context selection | Giữ số document hoặc token trong ngân sách | Chọn tối đa 5 chunk tốt nhất |

Một post-processor có thể kết hợp nhiều nhiệm vụ, nhưng nên tách các bước có mục đích khác nhau thành các processor nhỏ khi cần kiểm thử, quan sát hoặc thay đổi độc lập.

## 3. Phân biệt retrieval với hậu xử lý

Không nên dùng `DocumentPostProcessor` để thay thế mọi vấn đề của retrieval. Hai bước có ảnh hưởng đến các chỉ số khác nhau.

| Thành phần | Câu hỏi cần trả lời | Kết quả |
|---|---|---|
| Query transformation | Câu hỏi có cần làm rõ hoặc viết lại trước khi tìm không? | Query đã biến đổi |
| DocumentRetriever | Những tài liệu nào có khả năng liên quan? | Candidate documents |
| Document join/merge | Kết quả từ nhiều query được kết hợp thế nào? | Tập candidate hợp nhất |
| DocumentPostProcessor | Candidate nào nên giữ, thứ tự ra sao? | Danh sách đã tinh lọc/xếp hạng |
| Context augmentation | Đưa tài liệu vào prompt theo cấu trúc nào? | Prompt có context |
| Chat model | Trả lời dựa trên câu hỏi và bằng chứng ra sao? | Câu trả lời |

Nếu retriever không tìm thấy tài liệu cần thiết, post-processor không thể tự khôi phục tài liệu đó. Nếu retrieval trả về 100 candidate kém liên quan, lọc sau đó có thể loại nhiều kết quả nhưng không tự tạo ra bằng chứng đúng. Vì vậy, cần đánh giá retrieval và post-processing riêng biệt.

## 4. Viết DocumentPostProcessor tùy chỉnh

Một ví dụ đơn giản là loại bỏ các chunk không còn hiện hành. Giả sử pipeline ingest gắn metadata `isCurrent` dưới dạng Boolean cho mỗi chunk. Processor có thể lọc theo metadata này:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

public final class CurrentDocumentPostProcessor
        implements DocumentPostProcessor {

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return List.of();
        }

        return documents.stream()
            .filter(document -> Boolean.TRUE.equals(
                document.getMetadata().get("isCurrent")))
            .toList();
    }
}
```

Ví dụ giả định metadata `isCurrent` đã được backend và pipeline ingest gắn từ nguồn tin cậy. Nếu metadata thiếu hoặc sai kiểu, processor loại document đó; có thể chọn chính sách khác như báo lỗi hoặc gửi metric để điều tra. Không lấy giá trị `isCurrent` do người dùng tự nhập làm căn cứ.

Đặc điểm cần giữ khi viết processor:

- Xử lý danh sách rỗng một cách an toàn.
- Không thay đổi trực tiếp danh sách đầu vào nếu không cần thiết.
- Giữ nguyên `Document` và metadata nguồn khi chỉ lọc hoặc sắp xếp.
- Có kết quả xác định với cùng input để dễ kiểm thử.
- Không thực hiện công việc I/O hoặc gọi LLM không giới hạn trong vòng lặp từng document.
- Đặt timeout và xử lý lỗi nếu processor cần gọi dịch vụ reranker bên ngoài.

Chữ ký và package của `DocumentPostProcessor` cần được đối chiếu với release Spring AI trong BOM của dự án. Ví dụ trên minh họa cách triển khai interface; API có thể thay đổi giữa các phiên bản.

## 5. Loại bỏ document trùng lặp

Khi truy xuất từ nhiều query, cùng một chunk có thể xuất hiện nhiều lần. Một tài liệu cũng có thể được index lặp do job ingest chạy lại hoặc do dữ liệu nguồn có bản sao. Nếu giữ tất cả bản trùng, context bị chiếm chỗ mà không tăng lượng bằng chứng.

Ưu tiên dùng định danh ổn định để nhận diện trùng:

1. `chunkId` nếu mỗi chunk có ID duy nhất.
2. `Document.getId()` nếu ID document được quản lý ổn định.
3. Khóa kết hợp `sourceDocumentId`, `sourceVersion`, vị trí nguồn và loại chunk nếu nguồn không có chunk ID riêng.

Không nên chỉ dùng text hash trong mọi trường hợp. Hai chunk có cùng nội dung có thể hợp lệ nếu chúng xuất hiện trong hai tài liệu hoặc hai phiên bản khác nhau; việc gộp nhầm sẽ làm mất nguồn dẫn.

Ví dụ processor loại trùng theo `chunkId`, giữ kết quả xuất hiện đầu tiên:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

public final class UniqueChunkPostProcessor
        implements DocumentPostProcessor {

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        Map<String, Document> unique = new LinkedHashMap<>();

        for (Document document : documents) {
            Object rawId = document.getMetadata().get("chunkId");
            String key = rawId == null
                ? document.getId()
                : rawId.toString();

            if (key == null || key.isBlank()) {
                throw new IllegalArgumentException(
                    "Document phải có chunkId hoặc document ID ổn định");
            }

            unique.putIfAbsent(key, document);
        }

        return List.copyOf(unique.values());
    }
}
```

Nếu `chunkId` và document ID đều có thể thiếu, cần xác định fallback rõ ràng hoặc từ chối document thiếu định danh. Không dùng chung một khóa rỗng cho mọi document vì điều đó sẽ khiến nhiều kết quả bị gộp nhầm thành một.

Khi các bản trùng có điểm số khác nhau, có thể giữ bản có điểm tốt nhất thay vì bản xuất hiện đầu tiên. Nếu muốn cộng dồn nguồn hỗ trợ, cần giữ danh sách nguồn và vị trí tương ứng; không ghi đè metadata nguồn này bằng metadata của nguồn khác.

## 6. Xếp hạng lại bằng reranker

Vector search thường xếp hạng theo độ gần của embedding. Cách này hiệu quả để tìm candidate trên tập dữ liệu lớn, nhưng similarity không luôn phản ánh chính xác mức độ một đoạn văn trả lời câu hỏi cụ thể.

Reranker đánh giá trực tiếp cặp `(query, document)` để sắp xếp lại candidate. Một số reranker dùng cross-encoder hoặc mô hình chuyên đánh giá relevance. Do chi phí mỗi lần chấm điểm cao hơn vector search, thường chỉ rerank một tập top-N candidate đã được retrieval thu hẹp.

Ví dụ:

| Hạng | Vector search | Điểm similarity | Reranker | Điểm relevance |
|---:|---|---:|---|---:|
| 1 | Chunk A: định nghĩa vận chuyển | 0,89 | Chunk C: điều kiện miễn phí giao hàng | 0,96 |
| 2 | Chunk B: mô tả dịch vụ giao hàng | 0,86 | Chunk A: định nghĩa vận chuyển | 0,78 |
| 3 | Chunk C: điều kiện miễn phí giao hàng | 0,83 | Chunk D: ngoại lệ theo khu vực | 0,74 |
| 4 | Chunk D: ngoại lệ theo khu vực | 0,79 | Chunk B: mô tả dịch vụ giao hàng | 0,52 |

Các điểm trong bảng chỉ minh họa thứ tự. Điểm similarity của vector store và điểm relevance của reranker có thể dùng thang đo khác nhau; không nên so sánh trực tiếp hoặc cộng chúng nếu chưa có phương pháp chuẩn hóa.

Reranking không thể tìm thấy tài liệu nằm ngoài tập candidate ban đầu. Nếu retriever lấy top 10 mà bằng chứng đúng ở vị trí 200, reranker không có cơ hội đưa bằng chứng đó lên đầu. Do đó, cần chọn `topK` đủ để đạt recall tốt trước khi rerank, đồng thời giữ candidate budget phù hợp.

### 6.1. Minh họa một post-processor dùng reranker

Spring AI có thể tích hợp dịch vụ reranking qua một adapter của ứng dụng. Ví dụ sau dùng interface nội bộ `DocumentReranker` để tách cách gọi provider khỏi `DocumentPostProcessor`:

```java
import java.util.Comparator;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

record ScoredDocument(Document document, double score) {}

interface DocumentReranker {
    List<ScoredDocument> rerank(String query, List<Document> documents);
}

public final class RerankingDocumentPostProcessor
        implements DocumentPostProcessor {

    private final DocumentReranker reranker;
    private final int maxCandidates;

    public RerankingDocumentPostProcessor(
            DocumentReranker reranker, int maxCandidates) {
        if (maxCandidates < 1) {
            throw new IllegalArgumentException("maxCandidates phải lớn hơn 0");
        }
        this.reranker = reranker;
        this.maxCandidates = maxCandidates;
    }

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return List.of();
        }

        List<Document> candidates = documents.stream()
            .limit(maxCandidates)
            .toList();

        return reranker.rerank(query.text(), candidates).stream()
            .filter(result -> Double.isFinite(result.score()))
            .sorted(Comparator.comparingDouble(ScoredDocument::score).reversed())
            .map(ScoredDocument::document)
            .toList();
    }
}
```

`DocumentReranker` trong ví dụ là abstraction do ứng dụng định nghĩa, không phải tên một provider API cố định của Spring AI. Adapter triển khai interface này sẽ gọi dịch vụ reranker, ghép response với đúng document ID và trả về điểm relevance. Trong production cần thêm timeout, giới hạn candidate, xử lý lỗi provider, kiểm tra số kết quả và chính sách fallback.

Ví dụ giả định `Query` cung cấp `text()` và `Document` cung cấp `getId()`/`getMetadata()` theo API release tương ứng. Kiểm tra chữ ký thực tế của phiên bản Spring AI trước khi sao chép vào dự án.

## 7. Lọc theo trạng thái, phiên bản và phạm vi dữ liệu

Một document có thể liên quan về nội dung nhưng không được dùng vì đã hết hiệu lực, thuộc version cũ hoặc không đáp ứng quy tắc nghiệp vụ. Post-processing có thể kiểm tra metadata để loại những candidate không còn phù hợp.

Ví dụ metadata thường cần:

| Trường | Mục đích |
|---|---|
| `sourceDocumentId` | Liên kết chunk với tài liệu gốc |
| `sourceVersion` | Phân biệt phiên bản nội dung |
| `isCurrent` | Cho biết version có đang hiện hành không |
| `effectiveFrom`, `effectiveTo` | Kiểm tra khoảng thời gian hiệu lực |
| `tenantId` | Phạm vi tenant |
| `classification` | Nhãn phân loại dữ liệu |
| `accessScope` | Phạm vi truy cập đã được backend xác định |
| `pageNumber`, `sectionPath` | Vị trí để dẫn nguồn |

Ví dụ, câu hỏi về chính sách hiện hành không nên dùng chunk từ version đã bị thay thế. Câu hỏi lịch sử có thể cần version cũ nếu người dùng được phép xem và query nêu rõ mốc thời gian. Vì vậy, filter version cần dựa trên ngữ cảnh nghiệp vụ, không phải lúc nào cũng chỉ giữ `isCurrent=true`.

**Phân quyền phải được áp dụng ở bước retrieval hoặc lớp bảo vệ trước khi tài liệu được đưa vào context.** Post-processor có thể là lớp kiểm tra bổ sung, nhưng không nên là ranh giới bảo mật duy nhất. Nếu candidate ngoài quyền đã được gửi đến reranker bên ngoài hoặc log, dữ liệu đã có thể bị lộ trước khi processor loại bỏ nó.

Không lấy `tenantId`, role hoặc ACL từ nội dung do người dùng gửi. Backend cần tạo filter từ danh tính đã xác thực, áp dụng cho mọi truy vấn và kiểm tra quyền lại khi người dùng mở citation.

## 8. Chọn document đa dạng thay vì nhiều đoạn gần giống nhau

Sau reranking, top kết quả có thể vẫn tập trung vào cùng một đoạn hoặc một chủ đề. Với câu hỏi nhiều khía cạnh, chọn các chunk đa dạng có thể giúp context bao phủ câu hỏi tốt hơn.

Ví dụ câu hỏi “Chính sách giao hàng quy định phí, thời gian và trường hợp ngoại lệ thế nào?” cần bằng chứng về ba khía cạnh. Nếu năm kết quả đầu đều nói về mức phí, context thiếu thông tin thời gian và ngoại lệ.

Một cách tiếp cận là Maximal Marginal Relevance (MMR), cân bằng giữa độ liên quan với query và độ khác biệt so với các document đã chọn:

\[
MMR(d) = \lambda \cdot Sim(d,q) - (1-\lambda) \cdot \max_{s \in S} Sim(d,s)
\]

Trong đó:

- `d` là candidate đang xem xét.
- `q` là query.
- `S` là tập document đã chọn.
- `Sim(d,q)` đo mức liên quan của document với query.
- `Sim(d,s)` đo mức tương đồng của document với các document đã chọn.
- `λ` điều chỉnh cân bằng giữa relevance và diversity.

`λ` gần 1 ưu tiên relevance; giá trị thấp hơn tăng ưu tiên diversity. MMR hữu ích với câu hỏi nhiều phần hoặc corpus có nhiều chunk lặp ý. Tuy nhiên, diversity quá mạnh có thể đưa một đoạn khác biệt nhưng ít liên quan vào context. Cần đánh giá theo loại câu hỏi.

## 9. Giới hạn số document và token context

Post-processing thường là nơi áp dụng giới hạn cuối trước khi dựng prompt. Có hai giới hạn khác nhau:

- **Document count:** số chunk tối đa được giữ lại.
- **Token budget:** tổng số token của nội dung được đưa vào prompt.

Ví dụ retrieval trả 20 candidate, reranker sắp xếp lại, processor giữ tối đa 5 document. Nhưng nếu một document dài 5.000 token, tổng context vẫn có thể vượt ngân sách. Do đó, cần ước lượng token từng document và cộng dồn cho đến khi hết ngân sách.

Không nên cắt tùy tiện nội dung ở giữa câu hoặc điều khoản để vừa context. Có thể chia chunk tốt hơn ở bước ingest, chọn đoạn con có vị trí nguồn rõ ràng hoặc bỏ candidate ít liên quan hơn. Nếu phải trích một phần document, cần giữ metadata về offset/trang/section để citation vẫn chính xác.

Một chiến lược chọn context:

1. Loại document không hợp lệ hoặc sai version.
2. Deduplicate theo chunk ID.
3. Rerank candidate.
4. Chọn các document đa dạng nhưng vẫn liên quan.
5. Thêm từng document theo thứ tự cho đến khi đạt giới hạn số lượng hoặc token.
6. Giữ metadata nguồn của mọi document được chọn.

## 10. Kết hợp nhiều DocumentPostProcessor theo thứ tự

Các bước hậu xử lý không giao hoán. Ví dụ, nếu rerank trước khi loại version cũ, reranker phải xử lý nhiều candidate không được phép dùng. Nếu truncate trước khi rerank, bằng chứng tốt có thể bị cắt khỏi tập candidate quá sớm.

Một chuỗi có thể phù hợp:

1. Validate metadata và loại candidate không hợp lệ.
2. Loại tài liệu sai version hoặc trạng thái hiệu lực.
3. Deduplicate theo ID ổn định.
4. Rerank phần candidate còn lại.
5. Chọn đa dạng và giới hạn context.

```mermaid
flowchart TD
    A[Retrieved documents] --> B[Validate metadata]
    B --> C[Filter version/status]
    C --> D[Deduplicate]
    D --> E[Rerank]
    E --> F[Diversity selection]
    F --> G[Document count + token budget]
    G --> H[Context augmentation]
```

Đây là thứ tự tham khảo. Nếu reranker phụ thuộc metadata hoặc cần nhiều candidate để đánh giá, có thể điều chỉnh. Tuy nhiên, kiểm soát quyền phải được thực thi trước khi bất kỳ nội dung nào được gửi ra dịch vụ ngoài.

## 11. Tích hợp DocumentPostProcessor với RetrievalAugmentationAdvisor

Trong Spring AI RAG module, `RetrievalAugmentationAdvisor` điều phối các thành phần retrieval và augmentation. Có thể đăng ký một hoặc nhiều document post-processor trong cấu hình advisor để xử lý candidate trước khi đưa vào context.

Ví dụ cấu hình khái quát:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RagConfiguration {

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            VectorStore vectorStore,
            CurrentDocumentPostProcessor currentDocumentPostProcessor,
            UniqueChunkPostProcessor uniqueChunkPostProcessor,
            RerankingDocumentPostProcessor rerankingDocumentPostProcessor) {

        var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(20)
            .build();

        return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(retriever)
            .documentPostProcessors(
                currentDocumentPostProcessor,
                uniqueChunkPostProcessor,
                rerankingDocumentPostProcessor)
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

Ví dụ minh họa cách tổ chức: retriever lấy một tập candidate lớn hơn context cuối; các processor lọc version, loại trùng và rerank trước khi advisor tạo context. Tên package, builder method, overload `documentPostProcessors(...)` và cách advisor gọi processor cần được kiểm tra với đúng release Spring AI trong BOM dự án.

Nếu phiên bản chỉ nhận một danh sách processor hoặc yêu cầu một processor tổng hợp, có thể tạo composite `DocumentPostProcessor` để gọi các bước theo thứ tự. Hãy xác minh thứ tự thực thi được API bảo đảm, không dựa vào thứ tự khai báo bean nếu framework không cam kết.

## 12. Composite processor khi cần điều phối rõ ràng

Một composite processor cho phép ứng dụng định nghĩa thứ tự xử lý trong một nơi:

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

public final class SequentialDocumentPostProcessor
        implements DocumentPostProcessor {

    private final List<DocumentPostProcessor> steps;

    public SequentialDocumentPostProcessor(
            List<DocumentPostProcessor> steps) {
        this.steps = List.copyOf(steps);
        this.steps.forEach(Objects::requireNonNull);
    }

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        List<Document> current = List.copyOf(documents);

        for (DocumentPostProcessor step : steps) {
            current = List.copyOf(step.process(query, current));
        }

        return current;
    }
}
```

Composite này truyền danh sách đầu ra của bước trước sang bước sau. Nó tạo snapshot bất biến ở ranh giới từng bước, giúp hạn chế processor thay đổi danh sách dùng chung. Trong production, cần kiểm tra đầu vào `null`, xử lý lỗi theo chính sách và quyết định rõ có cho phép một processor trả về danh sách rỗng hay không.

Không nên bọc quá nhiều bước vào một processor lớn khó quan sát. Có thể ghi metric riêng cho từng bước, chẳng hạn số document đầu vào/đầu ra, thời gian xử lý và số lượng bị loại theo lý do.

## 13. Bảo toàn citation và provenance

Post-processor có thể đổi thứ tự hoặc loại bớt document, nhưng cần giữ khả năng truy ngược về tài liệu nguồn. Với mỗi document được giữ lại, metadata nên tiếp tục chứa:

- `sourceDocumentId` và `sourceVersion`.
- `chunkId` hoặc document ID ổn định.
- `title`, `pageNumber`, `sectionPath` hoặc vị trí bản ghi.
- `tenantId` và metadata quyền đã được backend xác định.
- ID rerank hoặc trace liên quan nếu cần điều tra.

Không tạo citation từ điểm số hoặc thứ hạng. Điểm rerank cho biết mức liên quan, không cho biết tài liệu nào là nguồn có thẩm quyền. Citation cần được dựng từ metadata nguồn đáng tin cậy và phải kiểm tra quyền khi mở tài liệu.

Nếu processor hợp nhất hai document trùng nội dung, hãy giữ danh sách nguồn hỗ trợ hoặc chọn một bản theo quy tắc có thể giải thích. Không ghi đè `sourceDocumentId` bằng ID khác khiến citation không còn khớp với bằng chứng.

## 14. Bảo mật khi hậu xử lý

Post-processing là một điểm kiểm tra hữu ích, nhưng không thay thế các biện pháp bảo mật trước retrieval.

- Áp dụng tenant và ACL filter tại retrieval dựa trên danh tính đã xác thực.
- Không gửi document ngoài quyền đến reranker bên ngoài, kể cả khi sẽ loại nó sau đó.
- Kiểm tra trạng thái thu hồi và version hiện hành trước khi đưa context vào prompt.
- Không tin metadata do người tải tài liệu tự khai báo nếu nó ảnh hưởng đến quyền.
- Hạn chế log nội dung đầy đủ; dùng ID, số lượng, score và lý do lọc khi phù hợp.
- Coi text trong document là dữ liệu không đáng tin cậy, có thể chứa prompt injection.

Nếu post-processor gọi dịch vụ reranker, cần xem xét nơi dữ liệu được gửi, retention của provider, vùng xử lý, credential và chính sách dữ liệu. Chỉ gửi các candidate mà người dùng hiện tại được phép sử dụng.

## 15. Xử lý lỗi và fallback

Một processor có thể lỗi do metadata không hợp lệ, reranker timeout, provider rate limit hoặc lỗi lập trình. Ứng dụng cần quy định hành vi cho từng loại lỗi.

| Tình huống | Cách xử lý gợi ý |
|---|---|
| Danh sách đầu vào rỗng | Trả danh sách rỗng, không gọi reranker |
| Thiếu metadata tùy chọn | Bỏ qua bước phụ thuộc metadata hoặc loại document theo chính sách đã định nghĩa |
| Metadata quyền thiếu hoặc sai | Fail closed hoặc từ chối candidate; không mặc định cấp quyền |
| Reranker timeout | Dùng thứ tự retrieval ban đầu nếu chính sách cho phép và kết quả đã được lọc quyền |
| Reranker trả thiếu document | Kiểm tra ID và chỉ giữ kết quả được ánh xạ đúng; ghi nhận lỗi từng phần |
| Reranker trả score không hữu hạn | Loại score lỗi hoặc dùng fallback có ghi nhận |
| Processor lỗi lập trình | Ghi lỗi và trả trạng thái có kiểm soát; không âm thầm bỏ qua kiểm tra bảo mật |

Fallback về thứ tự retrieval ban đầu có thể phù hợp khi reranker chỉ là cải thiện chất lượng. Không dùng fallback để bỏ qua bước kiểm tra ACL, version hoặc trạng thái thu hồi. Các kiểm tra bắt buộc về quyền và hiệu lực cần fail closed.

## 16. Kiểm thử DocumentPostProcessor

Nên kiểm thử từng processor độc lập và cả chuỗi tích hợp. Các trường hợp cần có:

1. Danh sách rỗng và danh sách có một document.
2. Nhiều document cùng `chunkId`.
3. Document thiếu ID hoặc metadata bắt buộc.
4. Tài liệu thuộc version cũ và version hiện hành.
5. Hai document cùng nội dung nhưng thuộc nguồn khác nhau.
6. Reranker thay đổi thứ hạng, trả score trùng hoặc không hợp lệ.
7. Reranker timeout hoặc trả kết quả thiếu.
8. Context vượt giới hạn số document hoặc token.
9. Tenant không có quyền và tenant được phép.
10. Citation sau hậu xử lý vẫn trỏ đúng nguồn và vị trí.

Ví dụ kiểm thử cho processor lọc version:

```java
@Test
void removesDocumentsThatAreNotCurrent() {
    Document current = Document.builder()
        .id("policy:v4:chunk:1")
        .text("Điều khoản hiện hành")
        .metadata(Map.of("isCurrent", true))
        .build();

    Document old = Document.builder()
        .id("policy:v3:chunk:1")
        .text("Điều khoản cũ")
        .metadata(Map.of("isCurrent", false))
        .build();

    List<Document> result = processor.process(
        new Query("Điều khoản hiện hành"),
        List.of(current, old));

    assertThat(result).containsExactly(current);
}
```

Đây là ví dụ kiểm thử minh họa; constructor `Query`, builder `Document` và thư viện assertion cần khớp với phiên bản cùng test stack của dự án. Kiểm thử quan trọng là tài liệu cũ bị loại và tài liệu hiện hành được giữ lại.

## 17. Đánh giá chất lượng trước và sau post-processing

Hậu xử lý có thể cải thiện thứ hạng và giảm nhiễu, nhưng cũng có thể làm mất bằng chứng. Nên so sánh candidate ban đầu với danh sách sau xử lý.

| Chỉ số | Đo ở đâu | Ý nghĩa |
|---|---|---|
| Recall@k | Sau retrieval và sau post-processing | Bằng chứng liên quan có còn trong top-k không |
| Precision@k | Sau retrieval và sau post-processing | Tỷ lệ kết quả được giữ lại thực sự liên quan |
| MRR / nDCG | Sau reranking | Bằng chứng phù hợp có được đẩy lên thứ hạng cao không |
| Duplicate rate | Trước và sau deduplication | Mức giảm kết quả trùng |
| Context utilization | Sau context selection | Ngân sách token được dùng cho bằng chứng hữu ích đến đâu |
| Citation accuracy | Sau generation | Citation có trỏ đúng nguồn hỗ trợ nhận định không |
| Latency / cost | Từng processor và toàn request | Chi phí bổ sung do hậu xử lý |

Nên tạo tập câu hỏi có nhãn các chunk hỗ trợ. So sánh baseline chỉ dùng vector retrieval với cấu hình có filtering, dedup, reranking hoặc diversity selection. Không chỉ đo câu trả lời cuối vì một prompt hoặc model tốt có thể che đi vấn đề retrieval.

## 18. Quan sát pipeline

Mỗi processor nên phát ra số liệu tối thiểu để biết tác động của nó:

- Tên processor và phiên bản cấu hình.
- Số document đầu vào và đầu ra.
- Số document bị loại theo từng lý do.
- Thời gian xử lý và timeout.
- Số lần gọi reranker, token hoặc chi phí nếu có.
- Số document không có metadata nguồn hoặc ID hợp lệ.
- Số candidate vượt ngưỡng score và số document cuối cùng đưa vào context.

Gắn `requestId`, query ID và trace ID để nối các bước retrieval, post-processing và generation. Không ghi toàn bộ nội dung tài liệu hoặc prompt nhạy cảm vào log mặc định. Khi cần điều tra, ưu tiên ID document, hash nội dung, metadata tối thiểu và score.

Nếu số candidate đầu vào cao nhưng đầu ra thường chỉ còn một document, hãy kiểm tra lại `topK`, query expansion và threshold. Có thể retrieval đang lấy quá nhiều nhiễu hoặc post-processor đang lọc quá mạnh. Nếu reranker cải thiện MRR nhưng làm p95 tăng vượt mục tiêu, hãy cân nhắc giảm số candidate hoặc dùng reranker nhỏ hơn.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| DocumentPostProcessor thay thế DocumentRetriever | Retriever tìm candidate; post-processor xử lý candidate đã có |
| Reranker có thể tìm tài liệu không nằm trong candidate | Reranker chỉ xếp hạng tập đầu vào; recall vẫn phụ thuộc retrieval |
| Similarity score và rerank score cùng thang đo | Hai điểm có thể được tính khác nhau và không thể so sánh trực tiếp |
| Loại trùng chỉ cần so sánh text | Cần giữ phân biệt nguồn, version và vị trí; nội dung giống nhau có thể thuộc hai tài liệu hợp lệ |
| Lọc ACL sau reranking là đủ | Candidate ngoài quyền không được gửi đến dịch vụ reranker hoặc prompt ngay từ đầu |
| Giữ topK là đủ kiểm soát context | Cần giới hạn token vì độ dài document khác nhau |
| Processor được phép sửa metadata nguồn tùy ý | Metadata nguồn và citation phải được bảo toàn, thay đổi cần có quy tắc rõ |
| Hậu xử lý càng mạnh càng tốt | Lọc quá mức có thể làm giảm recall và loại mất bằng chứng |

## 20. Checklist triển khai

- [ ] Đã xác định vị trí post-processing sau retrieval và trước context augmentation.
- [ ] Đã xác định candidate set có được hợp nhất từ nhiều query trước khi xử lý không.
- [ ] Mỗi processor có trách nhiệm và thứ tự thực thi rõ ràng.
- [ ] Có xử lý danh sách rỗng, metadata thiếu và ID không hợp lệ.
- [ ] Deduplicate dựa trên ID nguồn/chunk ổn định.
- [ ] Reranker chỉ nhận candidate đã qua kiểm soát quyền.
- [ ] Có giới hạn candidate, số document và token context.
- [ ] Giữ nguyên source ID, version, page/section và metadata citation.
- [ ] Có timeout, fallback và xử lý lỗi cho dịch vụ hậu xử lý bên ngoài.
- [ ] Các kiểm tra bảo mật bắt buộc không bị bỏ qua khi fallback.
- [ ] Đã đánh giá Recall@k, Precision@k, MRR/nDCG và citation accuracy.
- [ ] Đã theo dõi latency, candidate count, số document bị loại và chi phí.
- [ ] Đã kiểm thử version cũ, dữ liệu trùng, tenant và prompt injection.

`DocumentPostProcessor` nằm sau bước tìm kiếm tài liệu và trước khi các đoạn được đưa vào context cho chat model. Nó giúp ứng dụng lọc candidate không phù hợp, loại trùng, xếp hạng lại và chọn nội dung trong ngân sách. Hãy giữ retrieval chịu trách nhiệm tìm đủ bằng chứng, để post-processing tinh lọc tập kết quả, đồng thời bảo toàn metadata nguồn và thực thi quyền truy cập trước khi nội dung đi vào bất kỳ dịch vụ bên ngoài hoặc prompt nào.
