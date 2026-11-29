# Vai trò của RetrievalAugmentationAdvisor và phụ thuộc spring-ai-rag

Trong ứng dụng **SPRING_AI_RAG**, `RetrievalAugmentationAdvisor` là thành phần điều phối luồng Retrieval-Augmented Generation (RAG) theo kiến trúc mô-đun của Spring AI. Nó kết nối các bước chuẩn bị câu hỏi, truy xuất tài liệu, hợp nhất và xử lý kết quả, bổ sung ngữ cảnh vào câu hỏi rồi chuyển yêu cầu đã hoàn thiện cho mô hình ngôn ngữ thông qua `ChatClient`.

Để sử dụng advisor này, dự án cần dependency `org.springframework.ai:spring-ai-rag`. Đây là thư viện chứa các interface và module RAG như query transformer, query expander, document retriever, document joiner, document post-processor và query augmenter. Nó không thay thế dependency của chat model, embedding model hay vector store. Ứng dụng vẫn phải cấu hình các tích hợp đó riêng.

## 1. RetrievalAugmentationAdvisor giải quyết vấn đề gì?

Một luồng RAG cơ bản thường có các bước: nhận câu hỏi, tìm chunk liên quan trong vector store, ghép chunk vào prompt rồi gọi chat model. Khi dùng một `VectorStore` trực tiếp, ứng dụng phải tự điều phối các bước đó và tự viết code cho các trường hợp mở rộng như viết lại câu hỏi, truy vấn nhiều cách diễn đạt, hợp nhất kết quả, rerank hoặc nén context.

`RetrievalAugmentationAdvisor` cung cấp một điểm tích hợp vào Advisor chain của `ChatClient` và cho phép ghép các module RAG theo nhu cầu. Với cấu hình tối thiểu, nó có thể thực hiện một lần truy xuất vector và bổ sung tài liệu vào prompt. Khi nhu cầu tăng lên, có thể thêm query transformation, query expansion, document joiner và post-processing mà không phải tự viết toàn bộ luồng điều phối.

```mermaid
flowchart TD
    U[Câu hỏi người dùng] --> A[RetrievalAugmentationAdvisor]
    A --> P[Pre-retrieval: chuẩn hóa hoặc mở rộng query]
    P --> R[Retrieval: DocumentRetriever]
    R --> J[DocumentJoiner nếu có nhiều truy vấn/nguồn]
    J --> D[Post-retrieval: lọc, rerank, nén]
    D --> G[Generation: QueryAugmenter]
    G --> C[ChatClient gọi ChatModel]
    C --> O[Câu trả lời]
```

Advisor giữ vai trò điều phối các thành phần trong pipeline. Nó không tự quyết định schema metadata, cách chia tài liệu, chính sách phân quyền hoặc chất lượng của embedding model. Những thành phần đó vẫn phải được thiết kế và cấu hình trong ứng dụng.

## 2. Phụ thuộc spring-ai-rag

Trong Spring AI 2.1.x, `RetrievalAugmentationAdvisor` thuộc module `spring-ai-rag`. Tài liệu Spring AI 2.1.0 công bố dependency như sau:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-rag</artifactId>
</dependency>
```

Nên quản lý version bằng Spring AI BOM để các module cùng release train. Ví dụ Maven:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-rag</artifactId>
    </dependency>
</dependencies>
```

Với Gradle Groovy DSL:

```groovy
dependencies {
    implementation platform('org.springframework.ai:spring-ai-bom:2.1.0')
    implementation 'org.springframework.ai:spring-ai-rag'
}
```

Với Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation(platform("org.springframework.ai:spring-ai-bom:2.1.0"))
    implementation("org.springframework.ai:spring-ai-rag")
}
```

`spring-ai-rag` không phải starter cho một model provider hay vector database. Một ứng dụng RAG vẫn cần dependency phù hợp để tạo `ChatModel`, `EmbeddingModel` và `VectorStore`, ví dụ starter model OpenAI/Ollama và starter vector store PGVector/Qdrant/Redis tùy hạ tầng. Dependency của reader như PDF hoặc HTML cũng được thêm theo định dạng nguồn cần nạp.

Spring AI 2.1.x yêu cầu Java 17 trở lên và Spring Boot 4.2.x. Hãy dùng BOM cùng nhánh Spring AI tương thích với Spring Boot của dự án; không ghép `spring-ai-rag` 2.1.x vào một ứng dụng Spring Boot thuộc release train không tương thích. Tham khảo [Spring AI Project Setup](https://docs.spring.io/spring-ai/reference/get-started/project-setup.html).

## 3. Phân biệt RetrievalAugmentationAdvisor và QuestionAnswerAdvisor

Hai advisor đều hỗ trợ RAG nhưng phục vụ mức độ tùy biến khác nhau:

| Tiêu chí | `QuestionAnswerAdvisor` | `RetrievalAugmentationAdvisor` |
| --- | --- | --- |
| Dependency | `spring-ai-vector-store-advisor` | `spring-ai-rag` |
| Luồng mặc định | Tìm tài liệu trong `VectorStore`, ghép vào câu hỏi | Điều phối pipeline RAG từ các module có thể kết hợp |
| Truy xuất | Tập trung vào vector store và `SearchRequest` | Dùng `DocumentRetriever`, có thể thay bằng nguồn truy xuất khác |
| Xử lý query | Không cung cấp pipeline query transformation/expansion mô-đun như RAG advisor | Có `QueryTransformer`, `QueryExpander` |
| Nhiều nguồn/nhiều query | Cần tự kết hợp hoặc bổ sung code | Có `DocumentJoiner` để hợp nhất kết quả |
| Hậu xử lý | Tùy biến qua code và prompt | Có `DocumentPostProcessor` để lọc, rerank hoặc nén tài liệu |
| Bổ sung context | Prompt template của advisor | `QueryAugmenter`, mặc định có `ContextualQueryAugmenter` |
| Khi phù hợp | Hỏi đáp đơn giản trên một vector store | Pipeline cần kiểm soát từng giai đoạn hoặc mở rộng nhiều chiến lược retrieval |

Nếu ứng dụng chỉ cần một similarity search và đưa kết quả vào prompt, `QuestionAnswerAdvisor` thường đủ dùng. Khi cần viết lại câu hỏi hội thoại, tìm bằng nhiều truy vấn, lấy dữ liệu từ nhiều nguồn, rerank hoặc kiểm soát empty context, `RetrievalAugmentationAdvisor` cung cấp cấu trúc phù hợp hơn. Không cần thêm cả hai advisor cho cùng một request nếu chúng thực hiện trùng một lượt truy xuất.

## 4. Các module mà advisor điều phối

`RetrievalAugmentationAdvisor` ghép các thành phần thuộc những giai đoạn khác nhau. Mỗi thành phần có một trách nhiệm cụ thể:

| Giai đoạn | Thành phần | Vai trò |
| --- | --- | --- |
| Pre-retrieval | `QueryTransformer` | Viết lại, rút gọn hoặc dịch câu hỏi để tìm kiếm tốt hơn |
| Pre-retrieval | `QueryExpander` | Tạo nhiều cách diễn đạt hoặc các truy vấn con |
| Retrieval | `DocumentRetriever` | Lấy tài liệu từ vector store, search engine, database hoặc knowledge graph |
| Retrieval | `VectorStoreDocumentRetriever` | Adapter truy xuất từ Spring AI `VectorStore`, hỗ trợ topK, threshold và metadata filter |
| Retrieval | `DocumentJoiner` | Hợp nhất kết quả từ nhiều truy vấn hoặc nhiều nguồn, xử lý trùng lặp và thứ hạng |
| Post-retrieval | `DocumentPostProcessor` | Lọc, rerank, loại trùng hoặc nén tài liệu trước khi tạo prompt |
| Generation | `QueryAugmenter` | Bổ sung nội dung tài liệu vào query để mô hình nhận được context |
| Generation | `ContextualQueryAugmenter` | Query augmenter mặc định, định dạng ngữ cảnh từ các Document truy xuất |

Các interface nằm trong các package thuộc `org.springframework.ai.rag`, ví dụ:

- `org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor`
- `org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever`
- `org.springframework.ai.rag.preretrieval.query.transformation.RewriteQueryTransformer`
- `org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander`
- `org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner`
- `org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor`
- `org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter`

Các module có thể dùng riêng ngoài advisor. Ví dụ, có thể gọi `VectorStoreDocumentRetriever.retrieve(query)` trong một service độc lập để kiểm thử retrieval trước khi tích hợp toàn bộ pipeline.

## 5. Cấu hình Naive RAG với RetrievalAugmentationAdvisor

Luồng đơn giản nhất không cần query transformer hay query expander. Advisor nhận câu hỏi, gọi `VectorStoreDocumentRetriever`, lấy các chunk phù hợp rồi dùng `ContextualQueryAugmenter` để ghép chúng vào query.

Ví dụ cấu hình bean:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RagConfiguration {

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            VectorStore vectorStore) {

        return RetrievalAugmentationAdvisor.builder()
                .documentRetriever(VectorStoreDocumentRetriever.builder()
                        .vectorStore(vectorStore)
                        .topK(6)
                        .similarityThreshold(0.65)
                        .build())
                .queryAugmenter(ContextualQueryAugmenter.builder()
                        .allowEmptyContext(false)
                        .build())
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

Sau khi cấu hình, service có thể gọi `ChatClient` như sau:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeAnswerService {

    private final ChatClient ragChatClient;

    public KnowledgeAnswerService(ChatClient ragChatClient) {
        this.ragChatClient = ragChatClient;
    }

    public String answer(String question) {
        return this.ragChatClient.prompt()
                .user(question)
                .call()
                .content();
    }
}
```

`ChatClient.Builder` được Spring Boot/Spring AI auto-configure khi ứng dụng có model starter và cấu hình provider hợp lệ. `VectorStore` cũng cần được cấu hình từ starter hoặc bean của backend đã chọn. Nếu ứng dụng có nhiều model hoặc nhiều vector store, hãy xác định rõ bean nào được dùng cho từng advisor.

`topK(6)` và `similarityThreshold(0.65)` là giá trị minh họa. Nên chọn chúng bằng bộ câu hỏi đánh giá và ngân sách context của model. Threshold phụ thuộc embedding model, distance metric và adapter; không xem `0.65` là ngưỡng chung cho mọi vector store.

## 6. Ý nghĩa của từng cấu hình trong luồng cơ bản

### documentRetriever

`documentRetriever(...)` xác định cách advisor lấy bằng chứng. `VectorStoreDocumentRetriever` dùng `VectorStore` đã cấu hình và hỗ trợ:

- `topK`: số lượng Document tối đa cần truy xuất.
- `similarityThreshold`: ngưỡng điểm tương đồng.
- `filterExpression`: điều kiện metadata để giới hạn tập tài liệu.

Có thể dùng một `DocumentRetriever` khác nếu dữ liệu nằm trong search engine, database hoặc knowledge graph. Điều này giúp tách kiến trúc RAG khỏi một nhà cung cấp vector store cụ thể.

### queryAugmenter

`ContextualQueryAugmenter` lấy nội dung các Document và bổ sung vào query trước khi advisor chuyển yêu cầu đến chat model. Nó cũng xác định cách xử lý khi không có tài liệu truy xuất.

Mặc định, `allowEmptyContext` là `false`. Khi context rỗng, augmenter thêm chỉ dẫn để mô hình không trả lời câu hỏi dựa trên tri thức ngoài context. Đây là hành vi phù hợp khi yêu cầu nghiệp vụ là mọi khẳng định phải dựa trên kho tài liệu.

Có thể bật `allowEmptyContext(true)`:

```java
ContextualQueryAugmenter augmenter = ContextualQueryAugmenter.builder()
        .allowEmptyContext(true)
        .build();
```

Khi bật tùy chọn này, mô hình vẫn có thể trả lời dù không tìm thấy tài liệu. Điều đó hữu ích nếu sản phẩm cho phép câu trả lời tổng quát, nhưng cần thể hiện rõ nguồn nào đến từ retrieval và phần nào dựa trên kiến thức mô hình. Không bật chỉ để che giấu lỗi truy xuất hoặc metadata filter sai.

### similarity threshold và filter

`VectorStoreDocumentRetriever` có thể lọc theo metadata ngay trong truy vấn. Ví dụ, cấu hình cố định cho một loại tài liệu. Đoạn mã giả định `vectorStore` là bean đã được inject từ cấu hình ứng dụng:

```java
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder filterBuilder = new FilterExpressionBuilder();
Filter.Expression filter = filterBuilder.and(
        filterBuilder.eq("document_type", "RUNBOOK"),
        filterBuilder.eq("status", "PUBLISHED")
).build();

VectorStoreDocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(8)
        .similarityThreshold(0.60)
        .filterExpression(filter)
        .build();
```

Điều kiện theo tenant hoặc ACL thường thay đổi theo request. Có thể truyền `VectorStoreDocumentRetriever.FILTER_EXPRESSION` trong advisor context khi gọi `ChatClient`; giá trị phải được tạo từ security context phía server. Không lấy tenant hoặc nhóm quyền trực tiếp từ nội dung người dùng nhập.

## 7. Truyền filter động theo request

Một advisor có thể được dùng cho nhiều request nhưng mỗi request phải truy xuất trong phạm vi dữ liệu riêng. Spring AI cho phép cung cấp filter động bằng context parameter. Đoạn mã sau nằm trong service có trường `ragChatClient` được inject:

```java
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

String answerForTenant(String question, String authenticatedTenantId) {
    FilterExpressionBuilder b = new FilterExpressionBuilder();
    var tenantFilter = b.eq("tenant_id", authenticatedTenantId).build();

    return ragChatClient.prompt()
            .user(question)
            .advisors(a -> a.param(
                    VectorStoreDocumentRetriever.FILTER_EXPRESSION,
                    tenantFilter))
            .call()
            .content();
}
```

`authenticatedTenantId` phải đến từ principal hoặc security context đã được xác thực. Nếu request có nhiều điều kiện như tenant, nhóm quyền, trạng thái và thời gian hiệu lực, hãy kết hợp chúng bằng `FilterExpressionBuilder`. Không cho phép người dùng ghi đè filter bảo mật bằng một context parameter tùy ý.

`VectorStoreDocumentRetriever` cũng hỗ trợ filter dạng `Supplier<Filter.Expression>` khi cấu hình retriever. Cách này có thể đọc tenant context ở thời điểm truy xuất. Nếu đồng thời có filter riêng của query, filter theo request được ưu tiên. Cần thống nhất một nơi chịu trách nhiệm tạo điều kiện bắt buộc để tránh vô tình ghi đè điều kiện bảo mật.

## 8. Query transformation trước khi truy xuất

Không phải câu hỏi người dùng nhập vào đã phù hợp để tìm kiếm. Một câu hỏi có thể chứa nhiều ý, đại từ phụ thuộc hội thoại trước hoặc từ ngữ không giống cách tài liệu diễn đạt. `QueryTransformer` chuyển câu hỏi đầu vào thành query thuận lợi hơn cho hệ thống retrieval.

Spring AI cung cấp một số transformer:

| Transformer | Chức năng | Khi phù hợp |
| --- | --- | --- |
| `RewriteQueryTransformer` | Viết lại câu hỏi thành dạng rõ và phù hợp với hệ thống tìm kiếm | Câu hỏi dài, mơ hồ hoặc có nhiều từ thừa |
| `CompressionQueryTransformer` | Nén lịch sử hội thoại và câu hỏi tiếp nối thành query độc lập | Người dùng hỏi tiếp bằng “nó”, “còn trường hợp kia?” |
| `TranslationQueryTransformer` | Dịch query sang ngôn ngữ embedding model xử lý tốt | Query và tài liệu dùng ngôn ngữ khác nhau |

Ví dụ thêm `RewriteQueryTransformer` vào advisor. Phương thức bean sau nằm trong một lớp `@Configuration`; `vectorStore` và `queryTransformChatClientBuilder` được Spring inject:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.transformation.RewriteQueryTransformer;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;

@Bean
RetrievalAugmentationAdvisor advancedAdvisor(
        VectorStore vectorStore,
        ChatClient.Builder queryTransformChatClientBuilder) {

    var rewriteTransformer = RewriteQueryTransformer.builder()
            .chatClientBuilder(queryTransformChatClientBuilder.build().mutate())
            .build();

    return RetrievalAugmentationAdvisor.builder()
            .queryTransformers(rewriteTransformer)
            .documentRetriever(VectorStoreDocumentRetriever.builder()
                    .vectorStore(vectorStore)
                    .topK(8)
                    .similarityThreshold(0.60)
                    .build())
            .build();
}
```

`QueryTransformer` có thể gọi thêm một chat model để viết lại câu hỏi. Vì vậy, cấu hình `ChatClient.Builder` dành cho bước này nên dùng temperature thấp, ví dụ `0.0`, để giảm biến động của query. Không nên dùng chính `ChatClient` đã gắn `RetrievalAugmentationAdvisor` làm model cho transformer nếu việc đó khiến transformer gọi lại advisor và tạo vòng lặp.

## 9. Query expansion và DocumentJoiner

`QueryExpander` tạo nhiều query từ một câu hỏi ban đầu. Ví dụ, câu hỏi “Spring AI quản lý bộ nhớ hội thoại như thế nào?” có thể được mở rộng thành các truy vấn về `ChatMemory`, session history và cách tích hợp với `ChatClient`.

`MultiQueryExpander` dùng chat model để tạo các cách diễn đạt đa dạng. Theo mặc định, danh sách mở rộng có bao gồm query gốc; có thể cấu hình số lượng query và `includeOriginal`.

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

var queryExpander = MultiQueryExpander.builder()
        .chatClientBuilder(queryTransformChatClientBuilder.build().mutate())
        .numberOfQueries(3)
        .build();

RetrievalAugmentationAdvisor multiQueryAdvisor = RetrievalAugmentationAdvisor.builder()
        .queryExpander(queryExpander)
        .documentRetriever(VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(5)
                .build())
        .documentJoiner(new ConcatenationDocumentJoiner())
        .build();
```

Khi có nhiều query, advisor có thể truy xuất các danh sách Document tương ứng rồi dùng `DocumentJoiner` hợp nhất. `ConcatenationDocumentJoiner` nối các kết quả, giữ lần xuất hiện đầu tiên của Document trùng ID và sắp xếp theo score. Với chiến lược nhiều truy vấn, việc hợp nhất giúp loại trùng và tạo một tập context thống nhất.

Query expansion có thể tăng recall nhưng cũng tăng số lần truy vấn vector store và số lượng ứng viên. Nếu có 3 query và mỗi query lấy 5 chunk, hệ thống có thể phải xử lý đến 15 ứng viên trước bước hợp nhất. Chỉ dùng khi đánh giá cho thấy các cách diễn đạt bổ sung tìm được bằng chứng mà query gốc bỏ lỡ.

## 10. Post-retrieval: lọc, rerank và nén tài liệu

Vector search xếp hạng chunk theo độ gần embedding. Một chunk có thể cùng chủ đề nhưng không chứa câu trả lời. `DocumentPostProcessor` cho phép xử lý tập tài liệu sau retrieval trước khi đưa vào prompt.

Các tác vụ thường gặp:

- Loại chunk trùng hoặc gần như trùng nhau.
- Rerank theo mức độ thực sự trả lời câu hỏi.
- Nén nội dung để giảm token nhưng vẫn giữ bằng chứng quan trọng.
- Loại tài liệu sai phiên bản hoặc không phù hợp chính sách.
- Sàng lọc nội dung không liên quan hoặc có dấu hiệu prompt injection.

Advisor hỗ trợ cấu hình nhiều post-processor theo thứ tự:

`retriever`, `documentSafetyFilter` và `documentReranker` trong ví dụ là các bean đã được cấu hình và inject vào service hoặc configuration:

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

RetrievalAugmentationAdvisor advisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .documentPostProcessors(
                documentSafetyFilter,
                documentReranker)
        .build();
```

Trong ví dụ, `documentSafetyFilter` và `documentReranker` là các bean triển khai `DocumentPostProcessor` của ứng dụng. Thứ tự có ý nghĩa: nên sàng lọc tài liệu không an toàn hoặc không liên quan trước, sau đó mới rerank những tài liệu còn lại để tránh tiêu tốn model call cho nội dung sẽ bị loại.

Post-processor dùng mô hình phụ trợ có thể tăng độ trễ và chi phí. Nếu rerank 20 chunk bằng một model call cho mỗi chunk, chi phí có thể lớn hơn nhiều so với chỉ dùng vector similarity. Có thể giảm tập ứng viên trước khi rerank, giới hạn concurrency và đặt timeout.

## 11. Bổ sung ngữ cảnh và xử lý khi không tìm thấy tài liệu

`QueryAugmenter` nhận query và danh sách Document đã xử lý, sau đó tạo query mới có chứa ngữ cảnh. `ContextualQueryAugmenter` là implementation mặc định của Spring AI.

Quyết định quan trọng là cách xử lý context rỗng:

| Cấu hình | Hành vi | Trường hợp phù hợp |
| --- | --- | --- |
| `allowEmptyContext(false)` | Hướng dẫn mô hình không trả lời nếu không có tài liệu | Hỏi đáp cần grounded hoàn toàn trong kho tri thức |
| `allowEmptyContext(true)` | Cho phép mô hình tiếp tục trả lời khi không có tài liệu | Trợ lý kết hợp tri thức nội bộ và kiến thức tổng quát, có quy tắc phân biệt nguồn |

Ví dụ tùy chỉnh prompt của augmenter. Biến `retriever` là `DocumentRetriever` đã được cấu hình ở bước retrieval:

```java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.generation.augmentation.ContextualQueryAugmenter;

ContextualQueryAugmenter queryAugmenter = ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build();

RetrievalAugmentationAdvisor advisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(retriever)
        .queryAugmenter(queryAugmenter)
        .build();
```

Không nên coi câu trả lời khi context rỗng là câu trả lời đã được RAG xác minh. Nếu sản phẩm cho phép fallback sang kiến thức mô hình, giao diện hoặc cấu trúc response cần phân biệt rõ trạng thái “có nguồn truy xuất” và “không có nguồn truy xuất”.

## 12. Lấy danh sách tài liệu để dẫn nguồn

`RetrievalAugmentationAdvisor` bổ sung nội dung các Document vào query, nhưng điều đó không tự động tạo ra citation đã được xác minh. Nếu cần dẫn nguồn, hãy giữ metadata như `source_document_id`, `document_version`, `page_number`, `section_path` và `source_ref` trong các Document từ lúc ingest.

Ứng dụng cần thiết kế prompt yêu cầu mô hình gắn mã nguồn cho các phát biểu có căn cứ, sau đó kiểm tra mã đó thuộc danh sách tài liệu thực sự được dùng trong request. Việc ánh xạ mã nguồn sang URL hoặc trang tài liệu phải thực hiện ở tầng ứng dụng và kiểm tra quyền truy cập trước khi hiển thị.

Không chỉ tin chuỗi citation do mô hình sinh ra. Mô hình có thể tạo mã nguồn không tồn tại hoặc gắn một phát biểu với đoạn văn không hỗ trợ phát biểu đó. Muốn đánh giá citation correctness, cần kiểm tra cả tính tồn tại của nguồn lẫn mức độ nguồn hỗ trợ nội dung.

## 13. Bảo mật và giới hạn của advisor

`RetrievalAugmentationAdvisor` điều phối các module RAG, không thay thế Spring Security hoặc hệ thống phân quyền tài liệu. Các điều kiện bắt buộc cần được thực thi trước khi tài liệu đi vào context:

- Lấy tenant, nhóm quyền và danh tính từ security context phía server.
- Đưa filter tenant/ACL vào `VectorStoreDocumentRetriever` hoặc nguồn retrieval tương ứng.
- Không cho người dùng tự truyền filter có thể mở rộng quyền truy cập.
- Xem nội dung truy xuất là dữ liệu không đáng tin cậy; tài liệu có thể chứa prompt injection.
- Giới hạn công cụ và quyền mà chat model được phép sử dụng; không để văn bản trong tài liệu tự cấp quyền hoặc thay đổi system instruction.
- Kiểm tra quyền lần nữa khi người dùng mở citation hoặc tài liệu gốc.

Nếu dùng query transformer hoặc reranker dựa trên LLM, dữ liệu câu hỏi và tài liệu có thể được gửi đến model provider phụ trợ. Hãy xem xét chính sách dữ liệu, vùng xử lý, logging và retention của provider đó trước khi bật trong môi trường có dữ liệu nhạy cảm.

## 14. Quan sát hiệu năng và tối ưu chi phí

Một request RAG có thể tạo nhiều thao tác hơn một lần chat thông thường. Ví dụ, rewrite query thêm một model call; multi-query tăng số lần vector search; reranker có thể gọi model cho từng chunk; context dài làm tăng token đầu vào của chat model.

Nên đo riêng từng giai đoạn:

| Giai đoạn | Thông tin cần theo dõi |
| --- | --- |
| Query transformation | Thời gian, số token và số lần gọi model phụ trợ |
| Query expansion | Số query sinh ra, thời gian tạo query và số lượt retrieval |
| Retrieval | TopK, threshold, filter, số Document trả về và latency vector store |
| Document join | Số Document trước/sau hợp nhất, số bản trùng và thứ hạng |
| Post-processing | Số chunk bị loại, số chunk rerank, timeout và chi phí model phụ trợ |
| Query augmentation | Số token context, số chunk được đưa vào prompt |
| Generation | Model, input/output token, latency, finish reason và chi phí |

Một số nguyên tắc tối ưu:

1. Bắt đầu với một query và `VectorStoreDocumentRetriever` đơn giản; chỉ thêm transformer khi query test cho thấy vấn đề.
2. Đặt topK đủ để tìm bằng chứng, sau đó giới hạn context sau rerank hoặc nén.
3. Chỉ dùng multi-query cho câu hỏi phức tạp hoặc có nhiều cách diễn đạt.
4. Giới hạn số chunk trước khi gọi reranker và đặt concurrency/timeout rõ ràng.
5. Dùng một chat model phù hợp cho query transformation, có temperature thấp và giới hạn output.
6. Ghi request ID xuyên suốt advisor pipeline để đối chiếu query, tài liệu, prompt và response.
7. Không log API key, access token hoặc toàn bộ tài liệu nhạy cảm; dùng ID và metadata tối thiểu để truy vết.

Nếu multi-query retrieval chạy song song, cấu hình `TaskExecutor` có giới hạn để tránh tạo quá nhiều tác vụ khi lưu lượng tăng. Theo dõi hàng đợi, số thread hoạt động, timeout và mức sử dụng connection pool của vector store.

## 15. Đánh giá chất lượng pipeline

Đánh giá `RetrievalAugmentationAdvisor` cần tách chất lượng từng giai đoạn thay vì chỉ xem câu trả lời cuối:

| Thành phần | Câu hỏi đánh giá | Chỉ số gợi ý |
| --- | --- | --- |
| Query transformation | Query viết lại có giữ đúng ý định và thực thể không? | Tỷ lệ query rewrite đúng qua review; retrieval recall trước/sau rewrite |
| Query expansion | Query bổ sung có tìm thêm bằng chứng hữu ích không? | Recall@K, tỷ lệ chunk mới có liên quan, số kết quả trùng |
| Retrieval | Bằng chứng chuẩn có xuất hiện trong tập ứng viên không? | Recall@K, Precision@K, MRR, nDCG |
| Join | Hợp nhất có giữ nguồn quan trọng và loại trùng đúng không? | Tỷ lệ duplicate, độ phủ nguồn, chất lượng thứ hạng |
| Post-processing | Rerank/filter có đưa bằng chứng tốt lên trước không? | nDCG sau rerank, tỷ lệ loại nhầm, citation support |
| Augmentation | Context có đủ bằng chứng và nằm trong ngân sách token không? | Context precision/recall, token count, tỷ lệ empty context |
| Generation | Câu trả lời có được hỗ trợ bởi context và citation hợp lệ không? | Faithfulness, groundedness, citation correctness, answer relevance |

Tập kiểm thử nên có câu hỏi có bằng chứng, câu hỏi thiếu bằng chứng, câu hỏi tiếp nối, câu hỏi đa ý, câu hỏi sai tiền đề và trường hợp metadata filter không trả kết quả. Chạy lại cùng tập câu hỏi khi thay topK, threshold, query transformer, query expander, joiner, post-processor hoặc model.

## 16. Lỗi thường gặp khi tích hợp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không resolve được `RetrievalAugmentationAdvisor` | Thiếu `spring-ai-rag` hoặc BOM không đồng bộ | Kiểm tra dependency tree và phiên bản Spring AI |
| Không có `VectorStore` bean | Chưa thêm starter/adapter hoặc chưa cấu hình backend | Kiểm tra vector store dependency, connection và auto-configuration |
| Không có `ChatClient.Builder` hoặc `ChatModel` | Thiếu model starter hoặc property provider | Kiểm tra starter và cấu hình credential/model |
| Truy xuất luôn rỗng | Vector store chưa có dữ liệu, threshold quá cao hoặc filter sai | Kiểm tra index, metadata filter và gọi retriever độc lập |
| Advisor trả lời không có nguồn | `allowEmptyContext(true)` hoặc prompt không quy định grounded answer | Kiểm tra context rỗng và query augmenter |
| Câu hỏi tiếp nối tìm sai tài liệu | Chưa dùng transformer để đưa lịch sử vào query | Thử `CompressionQueryTransformer` hoặc rewrite phù hợp |
| Multi-query làm latency tăng | Nhiều query và retrieval chạy đồng thời | Giảm số query, giới hạn executor và đo recall tăng thêm |
| Rerank làm chi phí tăng mạnh | Gọi model cho quá nhiều chunk | Giảm candidate set, lọc trước rerank, đặt topK và concurrency |
| Người dùng thấy tài liệu ngoài tenant | Filter không được áp dụng hoặc lấy tenant từ request không đáng tin | Kiểm tra security context và integration test tenant isolation |
| Citation không mở đúng trang | Metadata nguồn/vị trí bị mất trong ingest hoặc transformer | Kiểm tra lineage và ánh xạ source ở tầng ứng dụng |

## 17. Quy trình triển khai đề xuất

1. Thêm `spring-ai-rag` bằng Spring AI BOM cùng release train.
2. Cấu hình `ChatModel`, `EmbeddingModel` và `VectorStore` bằng các starter phù hợp.
3. Xác nhận vector store đã có Document, embedding và metadata cần thiết.
4. Tạo `VectorStoreDocumentRetriever` với topK, threshold và filter rõ ràng.
5. Tạo `RetrievalAugmentationAdvisor` với retriever và `ContextualQueryAugmenter`.
6. Gắn advisor vào `ChatClient` qua `.defaultAdvisors(...)` hoặc `.advisors(...)` theo request.
7. Kiểm thử empty context, tenant filter, citation và câu hỏi không có bằng chứng.
8. Thêm query transformer, query expander, joiner hoặc post-processor khi số liệu cho thấy cần thiết.
9. Theo dõi latency, token, chi phí, retrieval recall và citation correctness.
10. Kiểm thử lại khi thay model, vector store adapter, metadata schema hoặc phiên bản Spring AI.

`RetrievalAugmentationAdvisor` giúp chuyển RAG từ một đoạn code tìm kiếm và ghép prompt thành pipeline có các thành phần rõ trách nhiệm. Khi chọn đúng module cho từng vấn đề, ứng dụng Spring AI có thể mở rộng chiến lược truy xuất, kiểm soát context và đo chất lượng theo từng giai đoạn mà vẫn tích hợp với `ChatClient` qua Advisor API.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): dependency `spring-ai-rag`, `RetrievalAugmentationAdvisor`, Naive RAG, Advanced RAG, empty context và các module.
- [Spring AI — Modular RAG](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): query transformation, query expansion, document search, document join và post-retrieval.
- [Spring AI — Project Setup](https://docs.spring.io/spring-ai/reference/get-started/project-setup.html): BOM, Java và Spring Boot compatibility.
- [Spring AI API — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/advisor/RetrievalAugmentationAdvisor.html): API advisor và builder.
- [Spring AI API — VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html): topK, threshold, metadata filter và truy xuất Document.
- [Spring AI API — ContextualQueryAugmenter](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/generation/augmentation/ContextualQueryAugmenter.html): cách bổ sung context vào query.
- [Spring AI API — RewriteQueryTransformer](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/transformation/RewriteQueryTransformer.html) và [MultiQueryExpander](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html): các module chuẩn bị query.
- [Spring AI API — DocumentPostProcessor](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/postretrieval/document/DocumentPostProcessor.html): hợp đồng xử lý tài liệu sau truy xuất.
