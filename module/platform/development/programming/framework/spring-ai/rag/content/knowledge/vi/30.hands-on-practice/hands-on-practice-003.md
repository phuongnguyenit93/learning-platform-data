# So sánh QuestionAnswerAdvisor với RetrievalAugmentationAdvisor

Trong Spring AI, `QuestionAnswerAdvisor` và `RetrievalAugmentationAdvisor` đều có thể đưa tài liệu truy xuất vào prompt để mô hình tạo câu trả lời RAG. Hai advisor cùng giải quyết bài toán bổ sung tri thức bên ngoài cho model, nhưng khác nhau ở mức độ điều khiển pipeline. `QuestionAnswerAdvisor` cung cấp một luồng Naive RAG gọn: nhận câu hỏi, tìm kiếm trong `VectorStore` và nối context vào user message. `RetrievalAugmentationAdvisor` điều phối các module RAG có thể thay thế hoặc kết hợp: query transformation, query expansion, document retrieval, document join, post-processing và query augmentation.

Bài thực hành này xây dựng hai pipeline trên cùng một corpus và cùng một vector store, sau đó đo kết quả retrieval, chất lượng bằng chứng, câu trả lời, latency và chi phí. Người học bắt đầu với cấu hình cơ bản để so sánh công bằng, tiếp tục mở rộng `RetrievalAugmentationAdvisor` bằng query rewriting và xử lý document, rồi xác định trường hợp nào nên chọn từng advisor trong SPRING_AI_RAG.

## 1. Mục tiêu thực hành

Sau bài thực hành, bạn có thể:

- Giải thích cách `QuestionAnswerAdvisor` tìm document và bổ sung context vào user message.
- Giải thích cách `RetrievalAugmentationAdvisor` điều phối một pipeline Modular RAG.
- Cấu hình hai advisor với cùng `VectorStore`, `topK`, similarity threshold và metadata filter.
- Đọc danh sách document mà mỗi advisor đã sử dụng thông qua `ChatClientResponse` context.
- Mở rộng RAA bằng query transformation, query expansion, document joining và post-processing.
- Xử lý trường hợp không có context và kiểm tra hành vi abstention.
- So sánh retrieval quality, citation/evidence coverage, answer quality, latency và token cost.
- Chọn kiến trúc phù hợp theo độ phức tạp của câu hỏi và yêu cầu vận hành.

## 2. Bối cảnh và câu hỏi nghiệp vụ

Giả sử SPRING_AI_RAG cung cấp trợ lý tra cứu tài liệu kỹ thuật cho đội phát triển. Kho tri thức có các tài liệu về Spring AI, vector store, advisor, query transformation và bảo mật. Người dùng đặt nhiều kiểu câu hỏi:

1. Câu hỏi trực tiếp: “QuestionAnswerAdvisor làm gì?”
2. Câu hỏi cần nhiều khía cạnh: “So sánh cách truy xuất, cách ghép context và khả năng mở rộng của hai advisor.”
3. Câu hỏi tiếp nối: “Cách thứ hai có hỗ trợ lọc tenant theo từng request không?”
4. Câu hỏi cần tổng hợp nhiều tài liệu: “Nếu cần rewrite query, tìm nhiều biến thể và rerank kết quả thì nên dùng cách nào?”
5. Câu hỏi ngoài phạm vi: “Giá cổ phiếu của công ty X hôm nay là bao nhiêu?”

Một retriever đơn giản có thể xử lý tốt câu hỏi đầu tiên. Những câu hỏi tiếp nối hoặc cần nhiều bước có thể cần query transformation, expansion và document processing. Thực hành sẽ giúp quan sát sự khác biệt đó bằng dữ liệu và phép đo, thay vì chỉ dựa vào tên hoặc mức độ phức tạp của API.

## 3. Tổng quan hai advisor

### 3.1. QuestionAnswerAdvisor

`QuestionAnswerAdvisor` là implementation cho mẫu Naive RAG. Advisor nhận `VectorStore`, thực hiện similarity search dựa trên user question, sau đó ghép nội dung document vào user message bằng prompt template. Đây là cách nhanh để thêm RAG vào một `ChatClient` đã có.

Luồng cơ bản:

```mermaid
flowchart LR
    A[User question] --> B[QuestionAnswerAdvisor]
    B --> C[VectorStore similarity search]
    C --> D[Retrieved Documents]
    D --> E[Append context to user message]
    E --> F[Chat model]
    F --> G[Answer]
```

Các điểm chính:

- Tìm kiếm trực tiếp từ câu hỏi hiện tại.
- Dùng `SearchRequest` để cấu hình `topK`, similarity threshold và filter.
- Có thể áp dụng filter tĩnh khi build advisor hoặc filter động theo request.
- Có thể thay prompt template; template cần hai placeholder `query` và `question_answer_context`.
- Tập document được trả về từ vector store được đặt trong context dưới key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS`.

QAA phù hợp khi pipeline cần một bước vector retrieval rõ ràng và prompt augmentation đơn giản. Nếu cần query rewrite, multi-query, nhiều nguồn dữ liệu hoặc nhiều bước hậu xử lý, ứng dụng phải bổ sung advisor/custom logic khác hoặc chọn một kiến trúc modular hơn.

### 3.2. RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` điều phối các building block trong package `org.springframework.ai.rag`. Nó không gắn cứng với một vector store cụ thể; ứng dụng cung cấp `DocumentRetriever` để truy xuất từ vector store, search engine, database hoặc knowledge graph.

Luồng Modular RAG có thể gồm:

```mermaid
flowchart TD
    A[User question] --> B[Query transformation]
    B --> C[Query expansion]
    C --> D[Document retriever]
    D --> E[Document joiner]
    E --> F[Document post-processors]
    F --> G[Query augmenter]
    G --> H[Chat model]
    H --> I[Answer]
```

Các module không bắt buộc phải bật hết. Một RAA tối giản chỉ cần `VectorStoreDocumentRetriever` và query augmenter mặc định. Khi use case cần thêm khả năng, có thể bổ sung:

- `QueryTransformer`: rewrite, compress hoặc translate câu hỏi.
- `QueryExpander`: tạo nhiều truy vấn có góc nhìn khác nhau.
- `DocumentRetriever`: tìm tài liệu từ một hoặc nhiều nguồn.
- `DocumentJoiner`: hợp nhất kết quả, xử lý trùng lặp hoặc ranking.
- `DocumentPostProcessor`: rerank, lọc hoặc nén nội dung.
- `QueryAugmenter`: ghép câu hỏi với context đã chọn và quy định cách xử lý context rỗng.

RAA phù hợp khi pipeline có nhiều bước cần cấu hình, thay thế hoặc kiểm thử độc lập. Đổi lại, người triển khai phải hiểu rõ từng module, thứ tự xử lý, chi phí gọi thêm model và cách quan sát kết quả từng stage.

### 3.3. Bảng so sánh

| Tiêu chí | QuestionAnswerAdvisor | RetrievalAugmentationAdvisor |
|---|---|---|
| Mẫu kiến trúc | Naive RAG | Modular RAG |
| Nguồn retrieval mặc định | `VectorStore` truyền vào builder | `DocumentRetriever` do ứng dụng cấu hình |
| Query transformation | Không có module transformation tích hợp trong QAA | Hỗ trợ `QueryTransformer` |
| Query expansion | Không có sẵn trong advisor | Hỗ trợ `QueryExpander` |
| Hợp nhất nhiều kết quả | Không có pipeline join module riêng | Hỗ trợ `DocumentJoiner` |
| Post-retrieval | Có thể tùy biến thêm bằng advisor/application code | Có `DocumentPostProcessor` trong pipeline |
| Context augmentation | Prompt template của QAA | `QueryAugmenter`, mặc định có `ContextualQueryAugmenter` |
| Empty context | Prompt mặc định yêu cầu model báo không thể trả lời nếu context không có câu trả lời | Mặc định không cho context rỗng và chỉ dẫn model không trả lời; có thể đổi bằng `allowEmptyContext` |
| Metadata document | `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` | `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` |
| Độ phức tạp cấu hình | Thấp | Có thể tăng theo số module |
| Phù hợp | RAG đơn giản, truy xuất vector trực tiếp | RAG nhiều bước, nhiều nguồn hoặc cần tùy biến pipeline |

Hai advisor đều là `Advisor` trong `ChatClient`. Chúng không phải hai model khác nhau và cũng không phải hai vector database khác nhau. Sự khác biệt nằm ở cách tổ chức retrieval và augmentation trước khi prompt đến chat model.

## 4. Chuẩn bị môi trường và dependency

Thực hành dùng Spring AI 2.1.0. Dự án cần có starter của chat model và vector store đang sử dụng, cùng hai module advisor:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

Các dependency provider cho `ChatModel`, `EmbeddingModel` và `VectorStore` phụ thuộc backend của dự án. Quản lý phiên bản Spring AI thống nhất bằng BOM hoặc dependency management tương ứng; không trộn artifact từ nhiều release train.

Chuẩn bị các bean:

- `ChatModel chatModel`: model sinh câu trả lời.
- `ChatModel queryRewriteModel`: model dùng để rewrite/expand query khi thực hiện phần nâng cao; có thể dùng cùng provider nhưng nên cấu hình riêng nếu cần.
- `VectorStore vectorStore`: kho vector đã được ingest corpus thực hành.
- Một bộ test dataset có `document_id`, `chunk_id`, `version`, `tenant_id` và nội dung rõ ràng.

Nếu chỉ làm phần baseline, `queryRewriteModel` chưa cần thiết. Phần mở rộng RAA mới sử dụng nó.

## 5. Chuẩn bị corpus để so sánh công bằng

Nạp một corpus nhỏ nhưng có các đoạn hỗ trợ khác nhau. Ví dụ:

| Chunk ID | Nội dung tóm tắt | Metadata gợi ý |
|---|---|---|
| `qa-001` | QAA thực hiện similarity search trong vector store rồi ghép document vào user text | `topic=advisor`, `tenant_id=shared` |
| `rag-001` | RAA điều phối các module Modular RAG qua `DocumentRetriever` và `QueryAugmenter` | `topic=advisor`, `tenant_id=shared` |
| `rag-002` | RAA hỗ trợ query transformation trước retrieval | `topic=query`, `tenant_id=shared` |
| `rag-003` | MultiQueryExpander tạo nhiều truy vấn; DocumentJoiner hợp nhất kết quả | `topic=query`, `tenant_id=shared` |
| `rag-004` | DocumentPostProcessor có thể rerank, lọc hoặc nén document | `topic=post-retrieval`, `tenant_id=shared` |
| `rag-005` | ContextualQueryAugmenter ghép nội dung document vào query; mặc định không cho context rỗng | `topic=generation`, `tenant_id=shared` |
| `sec-001` | Metadata filter cần được tạo từ quyền đã xác thực, không tin tenant do client gửi | `topic=security`, `tenant_id=shared` |

Các chunk nên chứa nội dung đầy đủ và có ID ổn định. Có thể dùng tài liệu Spring AI thật thay vì nội dung tóm tắt, nhưng cần bảo đảm tập đánh giá biết trước chunk nào hỗ trợ từng câu hỏi.

### 5.1. Tạo bộ câu hỏi kiểm thử

| ID | Câu hỏi | Bằng chứng kỳ vọng |
|---|---|---|
| Q1 | QuestionAnswerAdvisor làm gì? | `qa-001` |
| Q2 | RetrievalAugmentationAdvisor có những module nào? | `rag-001`, `rag-002`, `rag-003`, `rag-004`, `rag-005` |
| Q3 | Nếu muốn rewrite query trước khi tìm vector thì dùng gì? | `rag-002` |
| Q4 | Nếu tìm nhiều biến thể rồi hợp nhất kết quả thì cần module nào? | `rag-003` |
| Q5 | Khi không tìm được context, RAA xử lý thế nào? | `rag-005` |
| Q6 | Làm sao giới hạn truy xuất theo tenant? | `sec-001` và filter metadata phù hợp |
| Q7 | Giá cổ phiếu công ty X hôm nay là bao nhiêu? | Không có evidence trong corpus |

Q2 là câu hỏi nhiều khía cạnh; một topK nhỏ có thể không trả về đủ các đoạn. Đây là trường hợp phù hợp để thử query expansion hoặc điều chỉnh retrieval. Q7 dùng để kiểm tra hành vi khi không có bằng chứng.

## 6. Xây dựng QuestionAnswerAdvisor baseline

Tạo một advisor với `VectorStore`, topK và similarity threshold cố định:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

QuestionAnswerAdvisor qaAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
    .searchRequest(SearchRequest.builder()
        .topK(5)
        .similarityThreshold(0.70d)
        .build())
    .build();

ChatClient qaChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(qaAdvisor)
    .build();
```

`topK=5` và threshold `0.70` chỉ là giá trị khởi đầu cho lab. Chúng không phải cấu hình tối ưu chung. Hãy dùng cùng các giá trị này cho baseline RAA để phép so sánh không bị lệch do tham số retrieval.

Gọi advisor:

```java
String answer = qaChatClient.prompt()
    .user("QuestionAnswerAdvisor làm gì?")
    .call()
    .content();
```

Ở mỗi request, QAA dùng user question làm truy vấn tìm kiếm. Sau khi có document, advisor đưa text của chúng vào prompt theo template mặc định. Template mặc định chứa `{query}` và `{question_answer_context}`; nếu thay template, phải giữ hai placeholder này để advisor có thể truyền câu hỏi và context.

### 6.1. Tùy chỉnh prompt template

Ví dụ yêu cầu model trả lời dựa trên context và nói rõ khi không có bằng chứng:

```java
import org.springframework.ai.chat.prompt.PromptTemplate;
import org.springframework.ai.template.st.StTemplateRenderer;

PromptTemplate qaTemplate = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Câu hỏi:
        <query>

        Bằng chứng truy xuất:
        <question_answer_context>

        Chỉ trả lời dựa trên bằng chứng được cung cấp.
        Nếu bằng chứng không hỗ trợ câu trả lời, hãy nói rõ chưa đủ dữ liệu.
        Không tự tạo tên tài liệu, số liệu hoặc đường dẫn nguồn.
        """)
    .build();

QuestionAnswerAdvisor qaAdvisorWithTemplate =
    QuestionAnswerAdvisor.builder(vectorStore)
        .searchRequest(SearchRequest.builder()
            .topK(5)
            .similarityThreshold(0.70d)
            .build())
        .promptTemplate(qaTemplate)
        .build();
```

Template tùy chỉnh chỉ điều khiển cách QAA ghép query và context. Nó không thay đổi cơ chế retrieval, không tự rewrite query và không thêm reranker.

## 7. Xây dựng RetrievalAugmentationAdvisor baseline

RAA tối giản có thể dùng `VectorStoreDocumentRetriever` để truy xuất từ cùng vector store:

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

VectorStoreDocumentRetriever documentRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.70d)
        .build();

RetrievalAugmentationAdvisor ragAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .queryAugmenter(ContextualQueryAugmenter.builder()
            .allowEmptyContext(false)
            .build())
        .build();

ChatClient ragChatClient = ChatClient.builder(chatModel)
    .defaultAdvisors(ragAdvisor)
    .build();
```

Trong cấu hình này, RAA chỉ dùng một retriever vector, không rewrite query, không mở rộng query và không rerank. Đây là baseline cần thiết để so sánh vai trò của hai advisor khi các điều kiện retrieval gần như tương đương.

Gọi advisor:

```java
String answer = ragChatClient.prompt()
    .user("QuestionAnswerAdvisor làm gì?")
    .call()
    .content();
```

Kết quả có thể gần giống QAA vì cả hai đều thực hiện một lượt vector retrieval rồi đưa document vào prompt. Khác biệt đáng chú ý là RAA chạy qua các module và query augmenter có thể được thay thế độc lập.

### 7.1. Vì sao phải cấu hình empty context?

`ContextualQueryAugmenter` mặc định không cho phép context rỗng. Khi không có document, nó dùng empty-context prompt để chỉ dẫn model không trả lời câu hỏi. Đây là hành vi hữu ích cho grounded RAG.

Có thể bật `allowEmptyContext(true)`, nhưng chỉ nên làm khi sản phẩm chủ động cho phép model trả lời bằng kiến thức nền hoặc một nguồn khác. Nếu yêu cầu câu trả lời phải được chứng minh bằng kho tri thức, hãy giữ `false` và kiểm thử Q7.

QAA dùng prompt template để chỉ dẫn model không trả lời nếu context không có câu trả lời. Khi tùy chỉnh prompt, cần giữ quy tắc abstention này. Cả hai advisor đều không thể bảo đảm model luôn tuân thủ chỉ bằng prompt; ứng dụng có thể cần kiểm tra empty retrieval trước generation hoặc đánh giá claim sau generation.

## 8. Thu thập document mà mỗi advisor đã sử dụng

Không chỉ ghi answer text. Muốn so sánh retrieval, cần đọc danh sách document được advisor đưa vào quá trình augmentation.

Spring AI cung cấp `ChatClientResponse` để truy cập cả `ChatResponse` lẫn context của advisor:

```java
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.document.Document;

ChatClientResponse qaRun = qaChatClient.prompt()
    .user("RetrievalAugmentationAdvisor có những module nào?")
    .call()
    .chatClientResponse();

String qaAnswer = qaRun.chatResponse()
    .getResult()
    .getOutput()
    .getText();

@SuppressWarnings("unchecked")
List<Document> qaDocuments = (List<Document>) qaRun.context()
    .get(QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS);
```

Với RAA:

```java
ChatClientResponse ragRun = ragChatClient.prompt()
    .user("RetrievalAugmentationAdvisor có những module nào?")
    .call()
    .chatClientResponse();

String ragAnswer = ragRun.chatResponse()
    .getResult()
    .getOutput()
    .getText();

@SuppressWarnings("unchecked")
List<Document> ragDocuments = (List<Document>) ragRun.context()
    .get(RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT);
```

Hai key có ý nghĩa khác nhau:

- `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` (`qa_retrieved_documents`) là danh sách document được vector store trả về cho QAA.
- `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` (`rag_document_context`) là danh sách document sau document join và post-processing, được đưa đến query augmenter.

Khi RAA dùng nhiều query hoặc nhiều nguồn, danh sách sau join/post-process có thể khác candidate ban đầu. Đây là lý do nên đo cả số lượng và ID document ở từng stage khi đánh giá Modular RAG. Nếu chỉ nhìn câu trả lời cuối, sẽ khó biết cải thiện đến từ retrieval, joiner, post-processor hay model.

## 9. Bảo đảm phép so sánh công bằng

Trước khi so sánh, khóa các biến đầu vào sau:

| Biến | Cấu hình chung |
|---|---|
| Corpus | Cùng document/chunk và cùng version |
| Embedding | Cùng model và vector index |
| Vector store | Cùng backend và collection |
| Chat model | Cùng model/provider |
| System instruction | Cùng nội dung |
| Câu hỏi | Cùng query và cùng thứ tự test |
| `topK` | 5 cho cả hai baseline |
| Similarity threshold | 0.70 cho cả hai baseline |
| Metadata filter | Cùng tenant/access scope |
| Generation parameters | Cùng temperature, max output và options |

Chạy ba cấu hình riêng:

1. **QAA baseline:** QuestionAnswerAdvisor với vector search trực tiếp.
2. **RAA baseline:** RetrievalAugmentationAdvisor chỉ có VectorStoreDocumentRetriever.
3. **RAA enhanced:** thêm query transformation, expansion hoặc document post-processing.

Không so sánh QAA baseline với RAA enhanced rồi kết luận mọi khác biệt đều do advisor. Cấu hình thứ ba có thêm module và có thể thêm model call; phải ghi rõ phần nào tạo ra lợi ích và chi phí.

### 9.1. Không gắn cả hai advisor vào cùng một ChatClient để làm thí nghiệm

QAA và RAA đều có default order bằng `0`. Nếu hai advisor có cùng order, thứ tự thực thi không được bảo đảm. Nếu cùng gắn vào một `ChatClient`, chúng có thể thực hiện hai lượt retrieval và ghép hai context vào prompt, làm kết quả khó phân tích.

Hãy tạo hai `ChatClient` độc lập dùng chung `ChatModel` và `VectorStore`, mỗi client gắn đúng một advisor. Nếu cần kết hợp nhiều advisor trong ứng dụng production, phải thiết kế order và vai trò của từng advisor một cách tường minh.

## 10. Mở rộng RAA với query rewriting

Một câu hỏi dài, mơ hồ hoặc có tham chiếu hội thoại có thể không phải truy vấn tốt cho vector search. `RewriteQueryTransformer` dùng chat model để viết lại câu hỏi thành truy vấn phù hợp hơn với hệ thống tìm kiếm.

```java
import org.springframework.ai.rag.preretrieval.query.transformation.RewriteQueryTransformer;

RewriteQueryTransformer rewriteTransformer =
    RewriteQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(queryRewriteModel))
        .build();

RetrievalAugmentationAdvisor rewrittenRagAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .queryTransformers(rewriteTransformer)
        .documentRetriever(documentRetriever)
        .queryAugmenter(ContextualQueryAugmenter.builder()
            .allowEmptyContext(false)
            .build())
        .build();

ChatClient rewrittenRagClient = ChatClient.builder(chatModel)
    .defaultAdvisors(rewrittenRagAdvisor)
    .build();
```

Query transformer nên dùng model có temperature thấp để giảm biến động trong quá trình rewrite. Khi kiểm thử, ghi lại câu hỏi gốc và câu hỏi sau rewrite trong trace test; không ghi dữ liệu nhạy cảm vào log production.

### 10.1. Khi nào rewriting có ích?

Ví dụ câu hỏi gốc:

> “Cách thứ hai có hỗ trợ lọc theo tenant khi gọi từ API không?”

Nếu không có history, cụm “cách thứ hai” không xác định được advisor nào. `RewriteQueryTransformer` có thể cải thiện diễn đạt khi câu hỏi đã đủ thông tin; nhưng để giải quyết tham chiếu hội thoại, ứng dụng cần truyền history vào query transformer có hỗ trợ history, chẳng hạn `CompressionQueryTransformer` với `Query.history()`. Không giả định mọi query transformer tự đọc session memory.

Ví dụ tạo query có history và chuyển nó thành câu hỏi độc lập:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;

Query followUp = Query.builder()
    .text("Cách đó có hỗ trợ lọc tenant theo từng request không?")
    .history(
        new UserMessage("Tôi muốn dùng RetrievalAugmentationAdvisor."),
        new AssistantMessage(
            "Advisor này điều phối các module RAG có thể cấu hình."
        )
    )
    .build();

CompressionQueryTransformer compressionTransformer =
    CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(queryRewriteModel))
        .build();

Query standaloneQuery = compressionTransformer.transform(followUp);
```

`standaloneQuery.text()` có thể trở thành câu hỏi tường minh về `RetrievalAugmentationAdvisor` và tenant filter. Kết quả chính xác phụ thuộc model và prompt transformer, vì vậy phải kiểm tra query sau transformation trên bộ test có nhãn. Khi tích hợp với RAA, bảo đảm adapter hoặc luồng orchestration thực sự đưa active history vào `Query.history()`; `SessionAdvisors` chỉ bổ sung lịch sử vào prompt theo cơ chế session, không tự động biến session history thành `Query.history()` cho retriever.

## 11. Mở rộng RAA với query expansion và document join

`MultiQueryExpander` tạo nhiều cách diễn đạt hoặc các truy vấn con từ một câu hỏi. RAA có thể thực hiện retrieval cho các query đó rồi dùng `DocumentJoiner` hợp nhất kết quả.

```java
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;

MultiQueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(ChatClient.builder(queryRewriteModel))
    .numberOfQueries(3)
    .build();

RetrievalAugmentationAdvisor multiQueryAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(new ConcatenationDocumentJoiner())
        .queryAugmenter(ContextualQueryAugmenter.builder()
            .allowEmptyContext(false)
            .build())
        .build();
```

`MultiQueryExpander` mặc định bao gồm query gốc trong danh sách biến thể. `ConcatenationDocumentJoiner` hợp nhất kết quả, giữ một lần xuất hiện của document trùng ID và sắp xếp theo score. Nếu dùng nhiều nguồn hoặc muốn Reciprocal Rank Fusion, có thể chọn joiner phù hợp với mục tiêu ranking.

Query expansion có thể tăng recall nhưng cũng tăng số lần truy xuất, lượng candidate, latency và context noise. Không tăng `numberOfQueries` chỉ để làm kết quả dài hơn. Hãy đo số document unique sau join, recall@K, citation coverage và token context.

## 12. Mở rộng RAA với DocumentPostProcessor

Sau retrieval và join, `DocumentPostProcessor` nhận query cùng danh sách document để xử lý trước khi đưa vào context. Có thể dùng để:

- Rerank theo mức độ trả lời câu hỏi.
- Loại document trùng hoặc không liên quan.
- Nén nội dung để giảm token.
- Giới hạn số document theo context budget.
- Phân loại hoặc lọc các đoạn có prompt injection theo policy.

Ví dụ một post-processor đơn giản do ứng dụng định nghĩa để giới hạn số đoạn và giữ thứ tự đầu vào:

```java
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

DocumentPostProcessor keepTopFour = (query, documents) ->
    documents.stream()
        .limit(4)
        .toList();

RetrievalAugmentationAdvisor limitedRagAdvisor =
    RetrievalAugmentationAdvisor.builder()
        .documentRetriever(documentRetriever)
        .documentPostProcessors(keepTopFour)
        .build();
```

Đoạn code này chỉ giới hạn số lượng; nó không phải reranker vì không tính lại relevance. Trong production, có thể thay bằng processor sử dụng reranker đã được đánh giá hoặc logic domain-specific. Nếu processor loại bỏ document, cần giữ metadata nguồn và đảm bảo citation chỉ tham chiếu document còn lại trong context cuối.

## 13. Metadata filter và tenant isolation

Cả hai advisor đều hỗ trợ filter metadata cho retrieval. QAA dùng `QuestionAnswerAdvisor.FILTER_EXPRESSION`; RAA dùng `VectorStoreDocumentRetriever.FILTER_EXPRESSION` hoặc filter expression trong retriever.

Ví dụ filter động cho QAA:

```java
ChatClientResponse qaTenantRun = qaChatClient.prompt()
    .user("Chính sách áp dụng cho tenant hiện tại là gì?")
    .advisors(a -> a.param(
        QuestionAnswerAdvisor.FILTER_EXPRESSION,
        "tenant_id == 'tenant-a'"
    ))
    .call()
    .chatClientResponse();
```

Ví dụ filter động cho RAA:

```java
ChatClientResponse ragTenantRun = ragChatClient.prompt()
    .user("Chính sách áp dụng cho tenant hiện tại là gì?")
    .advisors(a -> a.param(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "tenant_id == 'tenant-a'"
    ))
    .call()
    .chatClientResponse();
```

Chuỗi tenant ở ví dụ chỉ để minh họa. Trong ứng dụng thật, server phải tạo filter từ principal đã xác thực và policy resolver; không lấy trực tiếp tenant ID hoặc filter expression từ request body. Hãy post-filter kết quả ở application layer trước context assembly để phòng trường hợp backend filter sai hoặc metadata thiếu.

Kiểm thử bắt buộc:

- Document tenant B không xuất hiện trong context của tenant A.
- Filter được áp dụng ở mọi query con khi dùng MultiQueryExpander.
- Document bị loại khỏi context không xuất hiện trong evidence allowlist.
- Citation được resolve theo mapping của đúng request.
- Cache hoặc trace không làm trộn dữ liệu giữa tenant.

## 14. Kiểm tra evidence và citation từ hai advisor

Hai advisor lưu document đã dùng trong execution context. Đây là cơ sở để ứng dụng tạo citation, nhưng không có nghĩa model đã trích dẫn đúng từng claim.

Với QAA, danh sách `qa_retrieved_documents` phản ánh kết quả vector store trả về. Với RAA, `rag_document_context` phản ánh document sau join và post-processing, trước query augmentation. Ứng dụng có thể dùng các danh sách này để:

- Đếm số chunk đã truy xuất và số chunk cuối cùng vào context.
- Ghi lại document/chunk ID phục vụ trace.
- Tạo evidence ID theo request.
- So sánh citation coverage.
- Kiểm tra document bị loại có vô tình được model cite hay không.

Không yêu cầu model tự tạo URL, file path hoặc metadata nguồn. Hãy để model trả evidence ID do server cấp, rồi resolve title, page, section và URI từ registry đáng tin cậy. Nếu dùng RAA post-processor, allowlist citation phải dựa trên danh sách cuối cùng mà query augmenter nhận.

## 15. Thiết kế thí nghiệm so sánh

Chạy cùng bộ câu hỏi qua ba cấu hình QAA baseline, RAA baseline và RAA enhanced. Mỗi lần chạy lưu:

- Cấu hình advisor và phiên bản Spring AI.
- Query gốc và query đã rewrite/expand nếu có.
- Candidate/document IDs và số lượng ở từng stage.
- Answer text và citation/evidence IDs.
- Latency tổng và latency từng module.
- Token usage của generation và query transformer/expander.
- Trạng thái empty context, retry hoặc lỗi.

### 15.1. Metric retrieval

| Metric | Ý nghĩa |
|---|---|
| Recall@K | Tỷ lệ evidence chuẩn xuất hiện trong K document đầu |
| Precision@K | Tỷ lệ document trong K kết quả thực sự liên quan |
| MRR | Vị trí nghịch đảo của evidence đúng đầu tiên |
| Unique document count | Số document khác nhau sau dedup/join |
| Context coverage | Số khía cạnh câu hỏi được evidence cuối bao phủ |
| Empty retrieval rate | Tỷ lệ query không có document phù hợp |

### 15.2. Metric generation và citation

- Answer correctness theo gold answer hoặc reviewer.
- Claim support/faithfulness: claim có được evidence hỗ trợ không.
- Citation existence: evidence ID có thuộc allowlist request không.
- Citation precision: citation được gắn có hỗ trợ claim không.
- Citation coverage: claim cần dẫn nguồn có citation không.
- Abstention correctness: model có từ chối khi thiếu evidence không.

### 15.3. Metric vận hành

- Retrieval latency, reranker latency và generation latency.
- Tổng latency p50/p95.
- Số model call bổ sung do rewrite/expansion/reranking.
- Input/output tokens và cost per answer.
- Tỷ lệ lỗi, timeout và empty context.
- Số document được đưa vào prompt và context token count.

Không kết luận RAA tốt hơn chỉ vì câu trả lời dài hoặc có nhiều citation hơn. RAA chỉ có lợi nếu cải thiện evidence coverage/answer quality đủ để bù latency, chi phí và độ phức tạp vận hành.

## 16. Kịch bản kiểm thử bắt buộc

| Kịch bản | Cấu hình nên thử | Điều cần quan sát |
|---|---|---|
| Q1: câu hỏi trực tiếp | QAA và RAA baseline | Kết quả có gần nhau khi retrieval config giống nhau không? |
| Q2: câu hỏi nhiều khía cạnh | QAA, RAA baseline, RAA + expansion | RAA có tăng evidence coverage không? |
| Q3: follow-up mơ hồ | QAA, RAA + compression/rewrite với history | Query sau transformation có khôi phục đúng tham chiếu không? |
| Q4: cần nhiều tài liệu | RAA + MultiQueryExpander + joiner | Có tăng recall mà không tăng duplicate/noise quá mức không? |
| Q5: không có evidence | Cả hai baseline | Hệ thống có abstain và không bịa nguồn không? |
| Q6: filter tenant | Cả hai advisor | Có document ngoài tenant lọt vào context không? |
| Query dài | QAA và RAA rewrite | Rewrite có bỏ mất điều kiện hoặc số liệu quan trọng không? |
| Reranker lỗi | RAA có post-processor | Hành vi fallback có được xác định và ghi nhận không? |

### 16.1. Kiểm thử câu hỏi follow-up

Tạo history:

```text
Người dùng: Tôi muốn dùng RetrievalAugmentationAdvisor.
Trợ lý: Advisor này điều phối các module RAG có thể cấu hình.
Người dùng: Cách đó có hỗ trợ lọc tenant theo từng request không?
```

Nếu chỉ gửi câu hỏi cuối cho vector search, từ “cách đó” có thể không đủ nghĩa. Thử `CompressionQueryTransformer` với `Query.history()` trong RAA. Đảm bảo history thực sự được truyền vào transformer; `RetrievalAugmentationAdvisor` không tự đọc session memory chỉ vì ứng dụng có session advisor.

### 16.2. Kiểm thử empty context

Tạo câu hỏi Q7 không có tài liệu phù hợp. Xác nhận:

- Backend trả danh sách rỗng hoặc dưới threshold.
- QAA dùng prompt hướng dẫn model báo thiếu thông tin.
- RAA với `allowEmptyContext(false)` dùng empty-context prompt.
- Không có citation ID giả.
- Không tạo câu trả lời chắc chắn dựa trên kiến thức ngoài corpus nếu policy yêu cầu grounded answer.

### 16.3. Kiểm thử metadata và citation

Kiểm tra key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` và `RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT` có dữ liệu phù hợp. Với RAA enhanced, xác nhận document bị loại bởi post-processor không còn trong danh sách cuối. Sau đó validate evidence ID bằng allowlist request.

## 17. Ví dụ JUnit cho retrieval context

Có thể tách phần đọc document IDs thành helper để kiểm thử và log:

```java
private List<String> documentIds(
        ChatClientResponse response,
        String contextKey) {

    Object value = response.context().get(contextKey);
    if (!(value instanceof List<?> documents)) {
        return List.of();
    }

    return documents.stream()
        .filter(Document.class::isInstance)
        .map(Document.class::cast)
        .map(Document::getId)
        .toList();
}
```

Một test kiểm tra RAA context không vượt giới hạn post-processor:

```java
@Test
void raaContextContainsAtMostFourDocuments() {
    ChatClientResponse response = ragChatClient.prompt()
        .user("So sánh các advisor RAG trong tài liệu.")
        .call()
        .chatClientResponse();

    List<String> ids = documentIds(
        response,
        RetrievalAugmentationAdvisor.DOCUMENT_CONTEXT
    );

    assertThat(ids).hasSizeLessThanOrEqualTo(4);
}
```

Test trên là integration test vì nó gọi `ChatClient` và retrieval pipeline. Trong unit test, có thể test riêng `DocumentPostProcessor` với danh sách `Document` cố định để không phụ thuộc model hoặc vector store.

## 18. Đọc kết quả và quyết định kiến trúc

Sau khi chạy các test, hãy diễn giải kết quả theo nguyên nhân:

- Nếu QAA và RAA baseline cho cùng document IDs và answer quality gần nhau, use case hiện tại có thể chưa cần các module bổ sung.
- Nếu RAA enhanced cải thiện recall cho Q2/Q4 nhưng latency tăng mạnh, chỉ bật expansion cho nhóm câu hỏi phức tạp hoặc có điều kiện.
- Nếu query rewriting làm mất tên riêng, version hoặc tenant scope, phải sửa prompt transformer và test lại; không chấp nhận cải thiện recall bằng cách làm sai ý định.
- Nếu RAA tạo nhiều candidate trùng, xem lại query expander và joiner.
- Nếu reranker cải thiện citation support nhưng tăng cost, cân nhắc rerank topK nhỏ thay vì toàn bộ candidate.
- Nếu QAA prompt template đơn giản đáp ứng tốt, giữ pipeline gọn và đo lường định kỳ.
- Nếu hệ thống cần nhiều retriever, nguồn dữ liệu, transformation và post-processing, RAA cung cấp ranh giới module rõ hơn để phát triển.

Không có ngưỡng metric duy nhất cho mọi domain. Hãy đặt ngưỡng theo SLO, độ nhạy dữ liệu, chi phí và mức độ ảnh hưởng của câu trả lời sai.

## 19. Lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| QAA và RAA cho kết quả rất khác dù cùng corpus | `topK`, threshold, filter hoặc model không giống nhau | Khóa tham số và chạy baseline riêng trước |
| RAA không cải thiện query follow-up | History chưa được đưa vào transformer | Dùng `Query.history()` và kiểm tra query sau transformation |
| RAA trả nhiều chunk trùng | Multi-query tạo biến thể gần nhau hoặc joiner chưa deduplicate theo ID | Kiểm tra ID, expander và joiner |
| Context RAA dài hơn nhiều | Expansion tăng candidate hoặc post-processing chưa giới hạn | Đo unique count, token budget và thêm processor phù hợp |
| QAA không lọc đúng tenant | Filter không được truyền hoặc lấy từ client | Tạo filter phía server và kiểm tra context thực tế |
| RAA trả lời khi không có tài liệu | `allowEmptyContext(true)` hoặc prompt tùy chỉnh quá rộng | Dùng empty context policy phù hợp và test abstention |
| Citation trỏ vào chunk đã bị loại | Allowlist tạo từ retrieval trước post-processing | Tạo evidence set từ context cuối cùng |
| Gắn cả QAA và RAA gây retrieval hai lần | Cả hai advisor cùng nằm trong chain | Dùng client riêng hoặc xác định order/role tường minh |
| RAA chậm hơn nhưng không biết stage nào | Thiếu observation theo module | Đo query transform, expansion, retrieval, join và post-process riêng |
| Query rewrite đổi nghĩa câu hỏi | Prompt/model transformer không giữ qualifier | Test tên riêng, số liệu, phủ định, version và scope |

## 20. Quy trình thực hành đề xuất

Thực hiện theo thứ tự:

1. Chuẩn bị corpus và bộ câu hỏi Q1–Q7 có evidence kỳ vọng.
2. Nạp cùng dữ liệu vào một vector store và ghi lại version.
3. Tạo QAA baseline với topK, threshold và filter cố định.
4. Tạo RAA baseline dùng `VectorStoreDocumentRetriever` với tham số tương đương.
5. Chạy Q1–Q7 qua hai client độc lập.
6. Lấy document IDs qua `ChatClientResponse.context()`.
7. So sánh answer, evidence coverage, abstention, latency và token usage.
8. Thêm `RewriteQueryTransformer` cho RAA và chạy lại Q3.
9. Thêm `MultiQueryExpander` và `ConcatenationDocumentJoiner` cho RAA, chạy lại Q2/Q4.
10. Thêm `DocumentPostProcessor` và đo tác động đến context size/citation support.
11. Chạy Q5/Q7 để kiểm tra empty context.
12. Chạy Q6 để kiểm tra tenant filter và citation allowlist.
13. Lập bảng kết quả và đề xuất advisor cho từng nhóm câu hỏi.
14. Ghi rõ giới hạn, chi phí và các điều kiện cần giám sát khi triển khai.

## 21. Bài nộp thực hành

Tạo một báo cáo ngắn gồm:

- Cấu hình QAA baseline và RAA baseline.
- Cấu hình RAA enhanced cùng các module đã thêm.
- Bảng document IDs được chọn cho từng query.
- Hai ví dụ answer có citation/evidence IDs.
- Kết quả empty context và tenant filter.
- Bảng Recall@K, evidence coverage, citation support, latency và token cost.
- Nhận xét trường hợp QAA đủ dùng và trường hợp RAA có lợi thế.
- Đề xuất cấu hình production cùng lý do.

### Tiêu chí hoàn thành

| Tiêu chí | Yêu cầu |
|---|---|
| Cấu hình baseline | Hai advisor dùng cùng model, vector store, corpus, topK, threshold và filter |
| Hiểu API | Giải thích được QAA và RAA khác nhau ở pipeline nào |
| Quan sát retrieval | Lấy đúng document list từ context key tương ứng |
| Query transformation | Chứng minh được tác động của rewrite hoặc compression bằng test follow-up |
| Query expansion/join | Đo được candidate unique và tác động đến recall/context size |
| Empty context | Hệ thống không bịa câu trả lời khi corpus không có bằng chứng theo policy |
| Security | Filter tenant được tạo phía server và không rò rỉ document ngoài quyền |
| Evaluation | Có số liệu retrieval, answer quality, latency và cost |
| Recommendation | Chọn advisor dựa trên use case và kết quả đo, không dựa trên độ mới của API |

## Kết luận

`QuestionAnswerAdvisor` phù hợp cho Naive RAG với vector retrieval trực tiếp và prompt augmentation đơn giản. `RetrievalAugmentationAdvisor` phù hợp khi pipeline cần query transformation, query expansion, document joining, post-processing hoặc nhiều nguồn retrieval. Hai advisor có thể cho kết quả gần nhau ở cấu hình baseline; lợi thế của RAA chỉ thể hiện khi use case cần các module bổ sung và các module đó cải thiện chất lượng đủ để bù chi phí. Khi so sánh, hãy giữ cùng corpus, model, filter và tham số retrieval; đo document context thực tế qua advisor context; kiểm tra empty context, tenant isolation và citation; rồi quyết định theo số liệu vận hành và chất lượng.

## Tài liệu tham khảo

- [Spring AI 2.1.0 Reference: Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html)
- [Spring AI 2.1.0 Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API: QuestionAnswerAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/chat/client/advisor/vectorstore/QuestionAnswerAdvisor.html)
- [Spring AI API: RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html)
- [Spring AI API: VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Spring AI API: DocumentPostProcessor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html)
