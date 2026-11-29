# Xếp hạng lại kết quả (reranking) và phân biệt với tạo embeddings

Trong RAG, vector search thường tìm được những đoạn văn nói về cùng chủ đề với câu hỏi, nhưng thứ tự theo khoảng cách embedding chưa chắc phản ánh đoạn nào trả lời câu hỏi tốt nhất. Một đoạn có thể chứa nhiều từ và khái niệm tương tự nhưng thiếu bằng chứng cần thiết; một đoạn khác dùng cách diễn đạt khác nhưng lại nêu đúng điều kiện hoặc câu trả lời.

Reranking giải quyết bước xếp hạng sau retrieval: nhận câu hỏi cùng danh sách document candidates, đánh giá mức liên quan của từng candidate với câu hỏi rồi sắp xếp lại trước khi đưa context vào LLM. Embeddings và reranking có nhiệm vụ khác nhau. Embedding model tạo vector để tìm ứng viên trên tập dữ liệu lớn; reranker đánh giá sâu hơn các ứng viên đã tìm được và quyết định thứ tự cuối cùng.

Với `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, hai bước này tạo thành một pipeline retrieval hai tầng: vector store ưu tiên độ phủ và tốc độ, reranker ưu tiên độ phù hợp với câu hỏi. Reranking không tạo embedding mới, không thay đổi vector đã lưu và không thể tìm lại một tài liệu mà bước retrieval đầu tiên đã bỏ sót.

## 1. Vì sao cần reranking sau vector search?

Giả sử người dùng hỏi: “Điều kiện nào để khách hàng được hoàn tiền sau khi thanh toán bằng ví điện tử?”. Vector search có thể trả về:

| Candidate | Nội dung tóm tắt | Mức gần về chủ đề |
|---|---|---|
| A | Hướng dẫn thanh toán bằng ví điện tử | Cao |
| B | Chính sách hoàn tiền trong vòng 30 ngày và các điều kiện áp dụng | Khá cao |
| C | Cách liên kết ví điện tử với tài khoản ngân hàng | Cao |
| D | Quy trình tra soát giao dịch bị trừ tiền hai lần | Trung bình |

Nếu chỉ xếp hạng theo embedding similarity, A hoặc C có thể đứng trước B vì chúng chứa nhiều từ gần với “thanh toán”, “ví điện tử”. Nhưng B mới có thể chứa bằng chứng trực tiếp để trả lời câu hỏi. Reranker xem xét quan hệ giữa toàn bộ câu hỏi và từng đoạn, sau đó đưa B lên đầu.

Reranking đặc biệt hữu ích khi:

- Query dài hoặc chứa nhiều điều kiện; document chỉ đề cập một phần chủ đề.
- Nhiều tài liệu có từ vựng tương tự nhưng khác mục đích hoặc khác điều kiện áp dụng.
- Cần ưu tiên đoạn có bằng chứng trực tiếp thay vì đoạn chỉ nói về cùng lĩnh vực.
- Retrieval kết hợp vector, full-text hoặc nhiều nguồn và cần một thứ tự cuối cùng thống nhất.
- Context window của LLM có giới hạn, nên chỉ một số ít đoạn tốt nhất được đưa vào prompt.

Reranking không phải bước bắt buộc cho mọi truy vấn. Nếu vector search đã đạt chất lượng và latency yêu cầu, thêm reranker có thể chỉ làm tăng chi phí và thời gian phản hồi.

## 2. Phân biệt EmbeddingModel và reranker

Hai thành phần cùng xử lý văn bản nhưng có đầu vào, đầu ra và mục tiêu khác nhau.

| Tiêu chí | Embedding model | Reranker |
|---|---|---|
| Mục tiêu | Biểu diễn văn bản thành vector trong một không gian embedding | Đánh giá độ phù hợp của một document với một query cụ thể |
| Đầu vào khi lập chỉ mục | Nội dung document | Không bắt buộc chạy khi ingest |
| Đầu vào khi truy vấn | Query text để tạo query vector | Query và từng candidate document |
| Đầu ra | Vector số có số chiều xác định | Điểm liên quan, nhãn quyết định hoặc thứ hạng |
| Thời điểm dùng | Ingestion và bước tìm ứng viên | Sau retrieval, trước khi tạo context |
| Dữ liệu phải lưu lâu dài | Document embedding trong vector store | Thường không cần lưu vector reranking; có thể lưu score để quan sát |
| Chi phí chính | Tạo vector cho tài liệu và query | Chấm điểm từng candidate, thường tốn nhiều tính toán hơn một phép so sánh vector |

### 2.1. Embedding là biểu diễn, similarity là phép tìm ứng viên

Embedding model mã hóa văn bản thành vector. Document embedding thường được tạo một lần khi ingest; query embedding được tạo khi người dùng tìm kiếm. Vector store so sánh query vector với document vectors bằng cosine, dot product hoặc metric được cấu hình để tìm top K ứng viên.

```text
Document text ──EmbeddingModel──> document vector ──> vector index
Query text    ──EmbeddingModel──> query vector
query vector + vector index ──similarity search──> candidate documents
```

Embedding model không trực tiếp trả lời câu hỏi “đoạn này có cung cấp đủ bằng chứng để trả lời query không?”. Nó tạo biểu diễn để so sánh ngữ nghĩa ở quy mô lớn. Khoảng cách vector là tín hiệu retrieval hữu ích, nhưng không phải phán quyết cuối cùng về mức độ trả lời.

### 2.2. Reranker đánh giá cặp query-document

Reranker nhận query cùng nội dung candidate và tạo điểm hoặc quyết định liên quan. Một kiến trúc phổ biến là cross-encoder: query và passage được đưa vào model cùng lúc để model nhìn thấy tương tác giữa hai phần văn bản. Cách này thường đánh giá quan hệ query-document sâu hơn bi-encoder, nhưng phải chạy inference cho từng candidate nên tốn chi phí hơn.

Spring AI 2.1.0 có `DecisionDocumentReranker`, sử dụng `DecisionModel` để hỏi một câu yes/no cho từng document: passage có thể trả lời query hay không. Đây là reranker dựa trên decision model; không nên nhầm nó với một `EmbeddingModel` hoặc cho rằng mọi reranker đều là cross-encoder cùng một kiến trúc.

```text
Query + Candidate A ──Reranker──> relevance score A
Query + Candidate B ──Reranker──> relevance score B
Query + Candidate C ──Reranker──> relevance score C
                                      │
                                      ▼
                              sort by relevance
                                      │
                                      ▼
                                final top K
```

### 2.3. Reranking không thay thế embedding

Nếu bỏ embedding retrieval và chạy reranker trên toàn bộ kho tài liệu, ứng dụng phải đánh giá từng document cho mỗi query. Chi phí tăng theo số document và thường không phù hợp với kho dữ liệu lớn.

Nếu bỏ reranking, ứng dụng vẫn có thể tìm kiếm bằng embedding, nhưng thứ tự top K chỉ phản ánh metric similarity của vector store. Mô hình hai tầng kết hợp ưu điểm của cả hai:

- Embedding retrieval quét tập lớn để tạo candidate set có recall đủ tốt.
- Reranking xếp lại candidate set theo mức độ trả lời câu hỏi.
- Ứng dụng chỉ đưa một số đoạn cuối cùng vào context của LLM.

## 3. Pipeline hai tầng: retrieve nhiều, rerank ít, generate gọn

Một cấu hình phổ biến là lấy nhiều ứng viên ở tầng đầu, sau đó dùng reranker giữ lại ít document hơn:

```mermaid
flowchart TD
    A[User query] --> B[EmbeddingModel tạo query vector]
    B --> C[VectorStore similarity search]
    C --> D[Candidate set: top 30]
    D --> E[DecisionModel / reranker]
    E --> F[Chấm điểm query-document]
    F --> G[Sắp xếp và giữ top 5]
    G --> H[ContextualQueryAugmenter]
    H --> I[ChatModel tạo câu trả lời]
```

Các con số 30 và 5 chỉ là ví dụ. Cần chọn candidate count và final top K theo kích thước chunk, latency, chi phí reranker, context window và chất lượng retrieval của dữ liệu thực tế.

| Tham số | Vai trò | Ví dụ khởi đầu để benchmark |
|---|---|---:|
| Candidate `topK` | Số document đưa vào reranker | 20–50 |
| Similarity threshold | Loại ứng viên quá xa ở tầng retrieval | Theo phân bố score của model và metric |
| Reranker `topK` | Số document giữ lại sau xếp hạng | 3–8 |
| Reranker concurrency | Số đánh giá đồng thời | Bắt đầu từ 4 nếu dùng `DecisionDocumentReranker` |
| Reranker timeout | Thời gian tối đa chờ đánh giá | Theo SLA của truy vấn |

Không đặt candidate `topK` quá thấp chỉ để giảm chi phí reranking. Nếu tài liệu chứa câu trả lời không xuất hiện trong candidate set, reranker không thể phục hồi nó. Trước tiên phải bảo đảm tầng retrieval có Recall@K đủ tốt.

## 4. Reranking trong Spring AI 2.1.0

Spring AI đặt reranking ở giai đoạn post-retrieval thông qua interface `DocumentPostProcessor`. Interface này nhận `Query` và danh sách `Document`, sau đó trả lại danh sách đã được xử lý. Nó là điểm mở rộng để xếp hạng, lọc hoặc nén document trước khi đưa vào LLM.

Spring AI 2.1.0 GA có `DecisionDocumentReranker`, dùng `DecisionModel` để đánh giá từng candidate. Ba provider DecisionModel được Spring AI 2.1.0 hỗ trợ gồm:

- `OpenAiDecisionModel`, dùng OpenAI Decisions API.
- `OllamaDecisionModel`, dùng endpoint System One của Ollama; model mặc định là `d1-omni:600m`.
- `SystemOneDecisionModel`, dùng dịch vụ tương thích giao thức System One.

Spring AI 2.1.0 cũng có tích hợp Qxotic jinfer cung cấp `JinferDocumentPostProcessor` cho reranking bằng model chạy local. Đây là tích hợp riêng của jinfer; hãy kiểm tra phiên bản và điều kiện hỗ trợ của module đó khi chọn giải pháp.

### 4.1. Thêm dependency

Ví dụ dùng Ollama DecisionModel và Modular RAG:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

Quản lý version bằng Spring AI BOM 2.1.0 và Spring Boot 4.2 tương ứng. Ollama phải chạy phiên bản hỗ trợ Decision API/System One; có thể tải model mặc định:

```bash
ollama pull d1-omni:600m
```

### 4.2. Cấu hình DecisionModel

Ví dụ `application.yml` cho Ollama chạy local:

```yaml
spring:
  ai:
    model:
      decision: ollama
    ollama:
      base-url: http://localhost:11434
      decision:
        model: d1-omni:600m
```

Nếu dùng OpenAI DecisionModel, cấu hình provider tương ứng qua `spring.ai.model.decision=openai` và `spring.ai.openai.decision.api-key`. Decision API là API riêng với chat completion; đừng nhầm `DecisionModel` với `ChatModel` hoặc `EmbeddingModel`.

### 4.3. Cấu hình DecisionDocumentReranker trong RAG Advisor

Ví dụ lấy 30 ứng viên từ vector store rồi rerank và giữ lại 5 document:

```java
import java.time.Duration;

import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.decision.DecisionModel;
import org.springframework.ai.decision.question.YesNoQuestion;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.postretrieval.document.DecisionDocumentReranker;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RerankingConfiguration {

    @Bean
    Advisor retrievalAdvisor(
        VectorStore vectorStore,
        DecisionModel decisionModel
    ) {
        var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(30)
            .similarityThreshold(0.45)
            .build();

        DocumentPostProcessor reranker = DecisionDocumentReranker
            .builder(decisionModel)
            .question(YesNoQuestion.builder()
                .text("Does the `passage` contain direct evidence that answers the `query`?")
                .whenYes("The passage provides information that directly answers the query")
                .whenNo("The passage is only topically related or does not answer the query")
                .build())
            .topK(5)
            .minimumScore(0.0)
            .concurrency(4)
            .timeout(Duration.ofSeconds(30))
            .build();

        return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(retriever)
            .documentPostProcessors(reranker)
            .build();
    }
}
```

`similarityThreshold(0.45)` chỉ là giá trị minh họa. Cần hiệu chỉnh theo model embedding, metric và tập dữ liệu. `minimumScore(0.0)` giữ vai trò xếp hạng; khi đặt ngưỡng lớn hơn, reranker có thể loại các document có điểm thấp. Không dùng một ngưỡng mặc định cho mọi lĩnh vực mà chưa đánh giá.

Khi gọi `ChatClient`, gắn advisor như các flow RAG thông thường:

```java
String answer = chatClient.prompt()
    .user("Điều kiện nào để khách hàng được hoàn tiền?")
    .advisors(retrievalAdvisor)
    .call()
    .content();
```

Trong pipeline này, `VectorStoreDocumentRetriever` tìm candidate; `DecisionDocumentReranker` sắp xếp candidate; `ContextualQueryAugmenter` nhận danh sách sau post-processing để tạo context cho chat model.

### 4.4. Dùng reranker trực tiếp ngoài Advisor

Nếu ứng dụng đã có danh sách candidate từ một nguồn khác, có thể gọi `DocumentPostProcessor.process(...)` trực tiếp:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

public class ManualRerankingService {

    private final DocumentPostProcessor reranker;

    public ManualRerankingService(DocumentPostProcessor reranker) {
        this.reranker = reranker;
    }

    public List<Document> rerank(String question, List<Document> candidates) {
        return reranker.process(new Query(question), candidates);
    }
}
```

Đoạn code này không thực hiện retrieval. `candidates` phải được lấy từ vector store, full-text search, database hoặc một nguồn truy xuất khác trước khi gọi reranker.

## 5. DecisionDocumentReranker chấm điểm như thế nào?

`DecisionDocumentReranker` đặt câu hỏi yes/no cho từng document với hai trường đầu vào `query` và `passage`. DecisionModel trả lời mức độ nghiêng về “có” hoặc “không”; reranker dùng kết quả để sắp xếp danh sách.

Ví dụ câu hỏi mặc định tương đương: “Passage này có thể trả lời query không?”. Với nghiệp vụ cụ thể, nên viết câu hỏi hẹp và có tiêu chí rõ:

```java
YesNoQuestion question = YesNoQuestion.builder()
    .text("Does the `passage` state the eligibility conditions required by the `query`?")
    .whenYes("The passage explicitly states the eligibility conditions")
    .whenNo("The passage discusses the topic but does not state the required conditions")
    .build();
```

Ví dụ trên phù hợp với truy vấn cần điều kiện đủ để được hưởng quyền lợi. Với truy vấn kỹ thuật, có thể hỏi passage có chứa nguyên nhân và cách khắc phục lỗi đang được hỏi hay không. Tránh câu hỏi mơ hồ như “Passage này có liên quan không?” nếu mục tiêu thực sự là tìm bằng chứng trả lời.

### Các builder option đáng chú ý

| Option | Mặc định | Tác dụng |
|---|---:|---|
| `question(...)` | Câu hỏi đánh giá relevance mặc định | Thay tiêu chí đánh giá cho domain |
| `options(...)` | Model options mặc định | Cấu hình riêng cho từng decision call |
| `topK(...)` | Giữ tất cả | Số document tối đa sau reranking |
| `minimumScore(...)` | `0.0` | Loại document có điểm thấp hơn ngưỡng |
| `timeout(...)` | 60 giây | Giới hạn thời gian chờ xử lý danh sách |
| `concurrency(...)` | 4 | Số document được đánh giá đồng thời qua instance này |
| `virtualThreads(...)` | `false` | Dùng virtual threads khi chạy JDK 21+ |
| `executor(...)` | Pool theo concurrency | Dùng executor riêng; khi đặt riêng, giới hạn concurrency của builder không còn áp dụng |

Mỗi candidate tạo một decision call riêng. Nếu rerank 20 document với concurrency mặc định 4, tối đa 4 lần đánh giá chạy đồng thời và tổng cộng có thể có 20 call. Đây là lý do cần giới hạn candidate count và đo chi phí trước khi mở rộng sang nhiều query.

### Điểm rerank nằm ở metadata

Document đã được chấm điểm mang score trong metadata key `decision.rerank.score`, tương ứng hằng `DecisionDocumentReranker.SCORE_METADATA_KEY`:

```java
for (Document document : rerankedDocuments) {
    Object score = document.getMetadata().get(
        DecisionDocumentReranker.SCORE_METADATA_KEY
    );

    System.out.printf("%s  %s%n", score, document.getId());
}
```

Document không được đánh giá thành công do timeout, provider error hoặc refusal sẽ được giữ lại nhưng không có score. Các document chưa chấm điểm được đặt sau những document đã chấm điểm; như vậy một candidate chưa được đánh giá không đẩy candidate có điểm tốt ra khỏi top K. Ứng dụng có thể phân biệt “được chấm và điểm thấp” với “chưa có kết quả đánh giá”.

## 6. Reranking khác gì với filtering, query expansion và hybrid search?

Các kỹ thuật này giải quyết các vấn đề khác nhau và có thể kết hợp:

| Kỹ thuật | Thời điểm | Câu hỏi cần trả lời | Kết quả |
|---|---|---|---|
| Query transformation/expansion | Trước retrieval | Cần viết lại hoặc mở rộng query thế nào để tìm đủ ứng viên? | Một hoặc nhiều query mới |
| Embedding similarity search | Retrieval | Document nào gần query trong embedding space? | Candidate list có score similarity |
| Hybrid search | Retrieval | Kết hợp lexical và vector signals thế nào để tìm ứng viên? | Candidate list từ nhiều tín hiệu |
| Metadata filter | Trong retrieval | Document nào được phép nằm trong phạm vi tìm kiếm? | Tập ứng viên bị giới hạn theo thuộc tính |
| Reranking | Sau retrieval | Trong các ứng viên đã có, đoạn nào trả lời query tốt nhất? | Danh sách được sắp xếp lại và có thể rút gọn |
| Filtering/post-retrieval screening | Sau retrieval | Document nào phải loại vì không liên quan, mâu thuẫn hoặc chứa prompt injection? | Danh sách được giữ hoặc loại theo policy |
| Context compression | Sau retrieval | Có thể rút gọn nội dung nào mà vẫn giữ bằng chứng cần thiết? | Context ngắn hơn |

Reranking không tự sửa query và không tự tìm thêm document. Hybrid search không phải reranking: nó hợp nhất tín hiệu trong giai đoạn tìm ứng viên. Metadata filter không phải relevance scoring: nó xác định phạm vi dữ liệu đủ điều kiện. Filtering có thể loại document; reranking chủ yếu thay đổi thứ tự, dù `minimumScore` và `topK` cũng có thể làm danh sách ngắn đi.

## 7. Nên lọc trước rồi mới rerank

Spring AI 2.1.0 có `DecisionDocumentFilter` để sàng lọc candidate trước khi gửi sang reranker. Filter có thể kiểm tra prompt injection, mâu thuẫn với tiền đề query, mức liên quan và bằng chứng trả lời. Sau khi bỏ các candidate không nên đưa vào prompt, reranker mới xếp hạng phần còn lại.

```java
var documentFilter = DecisionDocumentFilter.builder(decisionModel)
    .concurrency(4)
    .build();

var documentReranker = DecisionDocumentReranker.builder(decisionModel)
    .topK(5)
    .concurrency(4)
    .build();

Advisor advisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(retriever)
    .documentPostProcessors(documentFilter, documentReranker)
    .build();
```

Thứ tự trong `documentPostProcessors(...)` có ý nghĩa: filter chạy trước, reranker chạy sau. Không nên gửi một passage có prompt injection vào prompt đánh giá reranking nếu đã có bước screening để loại nó.

Mặc định cả hai processor fail-open: nếu provider lỗi hoặc timeout, document chưa được đánh giá có thể vẫn đi tiếp với cảnh báo log. Với `DecisionDocumentFilter`, có thể chọn `failClosed(true)` nếu yêu cầu bảo mật bắt buộc phải loại document chưa được kiểm tra; đổi lại outage có thể làm context rỗng. Reranking không thay thế security filtering và không tự bảo đảm nội dung được phép truy cập.

## 8. Chọn candidate count và final top K

Candidate count quá thấp làm mất cơ hội tìm thấy câu trả lời; candidate count quá cao làm tăng số lần reranker gọi model, latency và chi phí. Cần đo cả recall trước rerank và chất lượng xếp hạng sau rerank.

Một quy trình tuning:

1. Chạy vector search với các candidate K khác nhau, ví dụ 10, 20, 30, 50.
2. Đo Recall@K so với bộ nhãn liên quan để biết câu trả lời có nằm trong candidate set hay không.
3. Chạy reranker trên cùng candidate set.
4. Đo MRR, nDCG@K và Precision@K sau reranking.
5. Đo P50/P95 latency, số decision calls và chi phí trên mỗi query.
6. Chọn cặp candidate K/final K đáp ứng cả chất lượng lẫn SLA.

Ví dụ:

| Candidate K | Final K | Vai trò |
|---:|---:|---|
| 10 | 5 | Ít chi phí, phù hợp khi retrieval đã chính xác |
| 30 | 5 | Cân bằng độ phủ và số document đưa vào reranker |
| 50 | 8 | Có thể tăng độ phủ cho query khó nhưng chi phí cao hơn |

Đây là các cấu hình thử nghiệm, không phải khuyến nghị cố định. Nếu Recall@K của candidate set thấp, hãy cải thiện chunking, embedding model, metadata filter hoặc hybrid retrieval trước khi tăng sức mạnh reranker.

## 9. Hiệu chỉnh ngưỡng score và tránh hiểu sai điểm số

Điểm reranker giúp xếp hạng candidate trong một query. Không nên mặc định một score có cùng ý nghĩa tuyệt đối trên mọi model, provider, loại câu hỏi hoặc lĩnh vực. Điểm cao hơn thường biểu thị candidate phù hợp hơn theo tiêu chí đã hỏi; nó không phải xác suất câu trả lời cuối cùng đúng.

Để chọn `minimumScore`:

- Lấy một tập query đại diện từ log hoặc bộ test nghiệp vụ.
- Gán nhãn document: relevant, partially relevant, irrelevant hoặc conflicting.
- Chạy reranker trên các cặp query-document đã gán nhãn.
- Xem phân bố score của nhóm relevant và irrelevant.
- Chọn ngưỡng theo trade-off precision/recall mà sản phẩm chấp nhận.
- Kiểm tra lại ngưỡng theo từng nhóm query quan trọng và sau khi đổi model.

Nếu model có score dạng xác suất yes/no, vẫn phải hiệu chỉnh trên dữ liệu thật. Không diễn giải score 0.9 là “chắc chắn đúng 90%” nếu provider không bảo đảm calibration cho bài toán đó. Với DecisionDocumentReranker, điểm phục vụ việc sắp xếp và minimum score; nó không phải một chứng nhận factual correctness.

## 10. Chi phí, latency và giới hạn vận hành

Reranker thường làm tăng chi phí query-time vì mỗi candidate cần được đánh giá. Với `DecisionDocumentReranker`, mỗi document được gửi trong một decision call riêng. Một request có 30 candidate có thể tạo 30 call; concurrency chỉ điều khiển số call chạy đồng thời, không giảm tổng số call.

Các biện pháp kiểm soát:

- Giới hạn candidate count ở tầng retrieval.
- Loại trùng và áp dụng metadata filter trước khi rerank.
- Dùng `DecisionDocumentFilter` trước reranker khi cần sàng lọc prompt injection hoặc passage không liên quan.
- Đặt `topK` cuối cùng nhỏ theo context budget.
- Đặt concurrency phù hợp với rate limit và capacity của provider.
- Đặt timeout và theo dõi số document chưa được đánh giá.
- Chỉ bật reranking cho nhóm query mà benchmark chứng minh có cải thiện.
- Cache kết quả theo query/document version khi workload cho phép và dữ liệu không thay đổi.
- Không gửi toàn bộ tài liệu dài nếu chỉ cần một chunk; xử lý chunking và giới hạn token trước.

Reranker có thể trở thành bottleneck nếu vector retrieval nhanh nhưng mỗi candidate cần một network round-trip. Hãy đo riêng retrieval latency, reranking latency và generation latency để biết bước nào chi phối thời gian phản hồi.

## 11. Đánh giá chất lượng reranking

Không đánh giá reranker chỉ bằng cách xem một vài kết quả có vẻ hợp lý. Cần bộ query có nhãn liên quan và đo trước/sau rerank trên cùng candidate set.

| Metric | Đo điều gì? | Dùng ở đâu? |
|---|---|---|
| Recall@K | Tỷ lệ tài liệu liên quan có mặt trong top K | Kiểm tra candidate generation; reranker không thể phục hồi document bị bỏ sót |
| Precision@K | Tỷ lệ document liên quan trong top K | Đánh giá độ chính xác danh sách cuối |
| MRR | Vị trí của kết quả liên quan đầu tiên | Hữu ích khi chỉ cần ít đoạn đầu có câu trả lời |
| nDCG@K | Chất lượng thứ hạng có xét mức độ liên quan và vị trí | Phù hợp khi có nhãn relevance nhiều mức |
| Answer correctness | Câu trả lời cuối có đúng và có bằng chứng không? | Đánh giá tác động cuối của RAG |
| Citation correctness | Trích dẫn có thực sự hỗ trợ phát biểu không? | Kiểm tra khả năng truy vết bằng chứng |
| P50/P95 latency | Độ trễ của retrieval, rerank và toàn pipeline | Kiểm tra SLA |
| Cost per query | Số call, token và chi phí model | Kiểm soát chi phí vận hành |

Thực hiện ablation test với cùng dataset và query:

1. Vector search only.
2. Vector search + reranking.
3. Hybrid retrieval + reranking (nếu hệ thống có hybrid search).
4. Filtering + reranking nếu có yêu cầu screening.

So sánh cả chất lượng và chi phí. Nếu nDCG tăng nhưng answer correctness không đổi, có thể context đã đủ tốt hoặc bottleneck nằm ở generation/prompt. Nếu latency tăng nhiều nhưng Precision@K chỉ cải thiện nhẹ, giảm candidate count hoặc chỉ rerank query khó.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng reranker thay cho embedding retrieval trên toàn corpus | Số lần đánh giá tăng theo quy mô toàn bộ dữ liệu | Dùng embedding hoặc lexical search để lấy candidate trước |
| Candidate `topK` quá thấp | Document chứa câu trả lời không lọt vào danh sách | Đo Recall@K và tăng candidate pool khi cần |
| Candidate `topK` quá cao | Tăng số decision calls, latency và chi phí | Giới hạn candidate count, deduplicate và screen trước |
| Nhầm reranking với tạo embeddings | Cố re-index document dù chỉ cần đổi thứ tự retrieval | Giữ embedding pipeline riêng, chạy reranker ở query time |
| Dùng score threshold cố định cho mọi model | Loại nhầm document liên quan hoặc giữ quá nhiều nhiễu | Calibrate trên tập query/document có nhãn |
| Cho rằng reranking bảo đảm câu trả lời đúng | LLM vẫn có thể suy diễn sai từ context | Đánh giá answer correctness và citation, giữ prompt grounded |
| Gửi passage có prompt injection cho reranker | Tăng nguy cơ nội dung không tin cậy tác động vào bước đánh giá | Screen document trước rerank và coi retrieved text là dữ liệu không tin cậy |
| Không kiểm soát timeout/concurrency | Provider quá tải, tail latency cao | Giới hạn concurrency, timeout và candidate count |
| Bỏ qua document chưa được chấm | Không biết kết quả nào được đánh giá và kết quả nào chỉ được giữ lại | Theo dõi metadata score và cảnh báo log failure/timeout |
| So sánh raw score giữa hai model | Diễn giải sai vì thang điểm khác nhau | So sánh rank/metric trên cùng bộ đánh giá |

## 13. Checklist triển khai reranking trong Spring AI

- [ ] Embedding model và vector store vẫn chịu trách nhiệm tạo vector và tìm candidate.
- [ ] Candidate `topK` đủ để đạt Recall@K mục tiêu.
- [ ] Reranker nhận đúng query gốc và nội dung passage cần đánh giá.
- [ ] Đã chọn `DecisionDocumentReranker`, local reranker hoặc custom `DocumentPostProcessor` phù hợp.
- [ ] Nếu dùng `DecisionDocumentReranker`, đã cấu hình DecisionModel provider và kiểm tra quota/latency.
- [ ] Câu hỏi yes/no mô tả tiêu chí relevance cụ thể của nghiệp vụ.
- [ ] Đã đặt final `topK`, timeout và concurrency.
- [ ] `minimumScore` được hiệu chỉnh bằng query/document có nhãn.
- [ ] Đã hiểu hành vi fail-open và cách nhận diện document không có score.
- [ ] Đã screen prompt injection hoặc nội dung không an toàn trước khi gửi vào prompt đánh giá/generation.
- [ ] Metadata filter và authorization vẫn được áp dụng ở tầng retrieval.
- [ ] Đã đo Recall@K, Precision@K, MRR/nDCG, answer correctness, latency và cost/query.
- [ ] Đã chạy ablation test so sánh vector-only với vector + rerank.
- [ ] Đã xác định fallback khi provider timeout hoặc từ chối đánh giá.

Reranking là bước xếp hạng lại các candidate đã được retrieval tìm thấy. Embeddings tạo biểu diễn vector để tìm ứng viên trên tập dữ liệu lớn; reranker đánh giá quan hệ giữa query và từng passage để đưa bằng chứng hữu ích lên trước. Trong Spring AI 2.1.0, có thể tích hợp `DecisionDocumentReranker` như một `DocumentPostProcessor` trong `RetrievalAugmentationAdvisor`, giới hạn số candidate, đo chi phí mỗi lần đánh giá và kiểm chứng chất lượng bằng bộ query có nhãn. Giữ hai nhiệm vụ tách biệt sẽ giúp pipeline RAG vừa tìm đủ tài liệu vừa sử dụng đúng tài liệu ở bước sinh câu trả lời.

## 14. Tài liệu tham khảo

- [Spring AI 2.1.0 GA — Decision Models và RAG](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): DecisionModel và `DecisionDocumentReranker` được đưa vào Spring AI 2.1.0.
- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `RetrievalAugmentationAdvisor`, `DocumentPostProcessor`, `DecisionDocumentReranker`, builder options và thứ tự post-processors.
- [Spring AI 2.1.0 — Decision Models](https://docs.spring.io/spring-ai/reference/api/decision.html): `DecisionModel`, câu hỏi yes/no, score, provider và observability.
- [Spring AI 2.1.0 — OpenAI Decision Models](https://docs.spring.io/spring-ai/reference/api/decision/openai-decision.html): cấu hình `OpenAiDecisionModel` và Decisions API.
- [Spring AI 2.1.x — DocumentPostProcessor API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html): hợp đồng xử lý document sau retrieval.
- [Cohere — Rerank API v2](https://docs.cohere.com/v2/reference/rerank): đầu vào query + danh sách document, kết quả thứ hạng và relevance score.
- [Cohere — Reranking Best Practices](https://docs.cohere.com/v2/docs/reranking-best-practices): giới hạn token, chunking, số document và cách hiệu chỉnh score threshold.
