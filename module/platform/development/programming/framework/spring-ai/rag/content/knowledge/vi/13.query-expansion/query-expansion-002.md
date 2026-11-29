# MultiQueryExpander và số lượng truy vấn được sinh

Trong ứng dụng **SPRING_AI_RAG**, một câu hỏi có thể được diễn đạt theo nhiều cách nhưng vẫn hướng đến cùng một nhu cầu thông tin. Vector search trên một câu hỏi duy nhất đôi khi bỏ lỡ tài liệu vì cách dùng từ của người hỏi khác với cách viết trong kho tri thức. `MultiQueryExpander` của Spring AI giải quyết vấn đề này bằng cách dùng một chat model tạo ra nhiều biến thể truy vấn có góc nhìn ngữ nghĩa khác nhau, sau đó pipeline RAG thực hiện retrieval cho từng biến thể và hợp nhất tài liệu tìm được.

Tham số `numberOfQueries` quyết định số biến thể mà mô hình được yêu cầu sinh. `includeOriginal` điều khiển việc giữ câu hỏi đầu vào trong danh sách. Hai tham số này ảnh hưởng trực tiếp đến số nhánh retrieval, số ứng viên tài liệu, độ bao phủ bằng chứng, độ trễ và chi phí. Cần hiểu rõ số truy vấn được sinh khác với số tài liệu được lấy ở mỗi truy vấn (`topK`).

## 1. Vì sao cần mở rộng một câu hỏi thành nhiều truy vấn?

Người dùng thường đặt câu hỏi theo ngôn ngữ tự nhiên, trong khi tài liệu kỹ thuật có thể dùng thuật ngữ, tên API hoặc cấu trúc khác. Ví dụ, người dùng hỏi:

> Spring AI xử lý thế nào khi model bị timeout lúc gọi API?

Trong kho tri thức, nội dung liên quan có thể được viết dưới các cách diễn đạt:

- Cấu hình retry cho chat model khi nhà cung cấp trả lỗi timeout.
- Backoff policy và giới hạn số lần thử lại khi request tới LLM thất bại.
- Xử lý `ReadTimeoutException` trong lời gọi HTTP tới model provider.
- Resilience và phục hồi lỗi tạm thời trong Spring AI.

Embedding của câu hỏi gốc có thể không nằm gần tất cả các đoạn dùng thuật ngữ chuyên biệt trên. Nếu tạo một số truy vấn diễn đạt cùng ý theo những cách khác nhau, vector store có thêm cơ hội tìm được đoạn phù hợp.

`MultiQueryExpander` phù hợp khi:

- Câu hỏi rộng hoặc có nhiều cách diễn đạt tương đương.
- Tài liệu sử dụng từ vựng chuyên ngành khác với ngôn ngữ người dùng.
- Câu hỏi có nhiều khía cạnh cần tìm bằng các truy vấn con.
- Một truy vấn đơn thường bỏ lỡ bằng chứng dù tài liệu có tồn tại.

Không phải truy vấn nào cũng cần mở rộng. Với câu hỏi ngắn, có mã định danh chính xác, tên class, số phiên bản hoặc error code, một truy vấn giữ nguyên có thể đã đủ chính xác. Mở rộng không cần thiết có thể tạo thêm nhiễu và làm tăng chi phí.

## 2. MultiQueryExpander hoạt động như thế nào?

`MultiQueryExpander` triển khai interface `QueryExpander` trong package `org.springframework.ai.rag.preretrieval.query.expansion`. Nó nhận một `Query`, gọi chat model thông qua `ChatClient.Builder` để sinh các biến thể, rồi trả về `List<Query>`.

```mermaid
flowchart TD
    A[Câu hỏi đầu vào: Query] --> B[MultiQueryExpander]
    B --> C[Chat model sinh các cách diễn đạt khác nhau]
    C --> D[Danh sách Query mở rộng]
    A --> E{includeOriginal?}
    D --> F[Danh sách truy vấn cuối]
    E -->|true| F
    E -->|false| G[Chỉ các truy vấn được sinh]
    G --> F
    F --> H1[Retrieval cho query 1]
    F --> H2[Retrieval cho query 2]
    F --> H3[Retrieval cho query n]
    H1 --> J[DocumentJoiner]
    H2 --> J
    H3 --> J
    J --> K[Tập tài liệu hợp nhất]
```

Quá trình gồm ba phần:

1. **Sinh biến thể**: chat model tạo những truy vấn khác nhau về cách diễn đạt hoặc góc tiếp cận nhưng vẫn giữ mục đích tìm kiếm của câu hỏi.
2. **Giữ hoặc bỏ truy vấn gốc**: nếu `includeOriginal` bật, câu hỏi ban đầu được đưa vào danh sách cuối cùng cùng các biến thể. Đây là hành vi mặc định.
3. **Truy xuất và hợp nhất**: khi dùng trong `RetrievalAugmentationAdvisor`, retriever được gọi cho từng truy vấn; `DocumentJoiner` hợp nhất các danh sách tài liệu thành một tập kết quả.

`MultiQueryExpander` chỉ chịu trách nhiệm tạo truy vấn. Nó không tự tìm tài liệu trong vector store, không tự quyết định `topK` và không sinh câu trả lời cuối cùng. Những công việc đó thuộc `DocumentRetriever`, `DocumentJoiner`, các post-processor và chat model trong pipeline.

## 3. numberOfQueries và includeOriginal quyết định số nhánh retrieval

Hai cấu hình quan trọng nhất là:

| Tham số | Ý nghĩa |
| --- | --- |
| `numberOfQueries(n)` | Số biến thể truy vấn mà chat model được yêu cầu tạo |
| `includeOriginal(true/false)` | Có đưa truy vấn đầu vào vào danh sách cuối cùng hay không; mặc định là `true` |

Khi `includeOriginal` là `true`, tổng số truy vấn cuối cùng bằng số biến thể cộng thêm một truy vấn gốc. Khi tắt, danh sách chỉ gồm các biến thể được sinh.

| Cấu hình | Biến thể được yêu cầu sinh | Query gốc | Tổng truy vấn dự kiến |
| --- | ---: | --- | ---: |
| `numberOfQueries(1)`, original bật | 1 | Có | 2 |
| `numberOfQueries(3)`, original bật | 3 | Có | 4 |
| `numberOfQueries(5)`, original bật | 5 | Có | 6 |
| `numberOfQueries(3)`, original tắt | 3 | Không | 3 |

Ví dụ, cấu hình `numberOfQueries(3)` với mặc định `includeOriginal(true)` tạo ba biến thể và giữ thêm câu hỏi gốc. Khi tích hợp với advisor, hệ thống có bốn nhánh retrieval. Spring AI minh họa cấu hình này trong tài liệu RAG và bài viết kỹ thuật về Modular RAG. [Spring AI Reference — Query Expansion](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html) · [Spring Engineering Blog — Modular RAG](https://spring.io/blog/2026/10/02/spring-ai-modular-rag-typesafe-jev/)

Điều này rất quan trọng khi ước lượng tải. Không nên đọc `numberOfQueries(3)` thành “chỉ có ba lượt tìm kiếm tổng cộng” nếu `includeOriginal` vẫn bật.

## 4. Cấu hình MultiQueryExpander độc lập

Để hiểu rõ kết quả mở rộng, có thể gọi `expand(...)` trực tiếp trước khi đưa thành phần này vào advisor:

```java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;

public class QueryExpansionService {

    private final MultiQueryExpander expander;

    public QueryExpansionService(ChatModel queryExpansionChatModel) {
        this.expander = MultiQueryExpander.builder()
                .chatClientBuilder(ChatClient.builder(queryExpansionChatModel))
                .numberOfQueries(3)
                .includeOriginal(true)
                .build();
    }

    public List<Query> expand(String question) {
        return this.expander.expand(new Query(question));
    }
}
```

`ChatModel` được inject riêng cho bước sinh truy vấn. Cách này giúp kiểm soát model dùng cho query expansion và tránh vô tình dùng một `ChatClient` đã gắn advisor RAG làm model phụ trợ, gây gọi lặp pipeline. Có thể dùng `ChatClient.Builder` được inject từ Spring Boot thay cho `ChatClient.builder(chatModel)` nếu ứng dụng quản lý builder tập trung.

Kết quả trả về là `List<Query>`, không phải `List<Document>`. Nếu gọi `MultiQueryExpander` độc lập, ứng dụng cần tự chạy retrieval cho từng `Query` và hợp nhất kết quả. Khi dùng `RetrievalAugmentationAdvisor`, bước điều phối này đã được advisor thực hiện.

## 5. Tích hợp với RetrievalAugmentationAdvisor

Đây là cách dùng phổ biến trong Spring AI. `queryExpander(...)` gắn `MultiQueryExpander` vào giai đoạn pre-retrieval; `documentRetriever(...)` cung cấp cách tìm tài liệu cho từng query; `documentJoiner(...)` hợp nhất các kết quả.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.expansion.MultiQueryExpander;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.core.task.TaskExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MultiQueryRagConfiguration {

    @Bean
    RetrievalAugmentationAdvisor multiQueryAdvisor(
            ChatModel queryExpansionChatModel,
            VectorStore vectorStore,
            TaskExecutor ragTaskExecutor) {

        MultiQueryExpander expander = MultiQueryExpander.builder()
                .chatClientBuilder(ChatClient.builder(queryExpansionChatModel))
                .numberOfQueries(3)
                .includeOriginal(true)
                .build();

        return RetrievalAugmentationAdvisor.builder()
                .queryExpander(expander)
                .documentRetriever(VectorStoreDocumentRetriever.builder()
                        .vectorStore(vectorStore)
                        .topK(5)
                        .similarityThreshold(0.60)
                        .build())
                .documentJoiner(new ConcatenationDocumentJoiner())
                .taskExecutor(ragTaskExecutor)
                .build();
    }
}
```

Gắn advisor vào `ChatClient`:

```java
@Bean
ChatClient ragChatClient(
        ChatClient.Builder chatClientBuilder,
        RetrievalAugmentationAdvisor multiQueryAdvisor) {

    return chatClientBuilder
            .defaultAdvisors(multiQueryAdvisor)
            .build();
}
```

Trong ví dụ, `numberOfQueries(3)` và `includeOriginal(true)` tạo bốn query đầu vào cho retrieval. `topK(5)` được áp dụng cho từng query, vì vậy trước khi loại trùng, số ứng viên lý thuyết có thể lên tới 20 Document. Đây là giới hạn trên đơn giản; thực tế có thể ít hơn vì từng truy vấn không tìm đủ năm kết quả hoặc nhiều truy vấn trả về cùng chunk.

## 6. Phân biệt numberOfQueries với topK

Hai tham số thường bị nhầm lẫn nhưng điều khiển hai tầng khác nhau:

| Tham số | Tầng xử lý | Tác động |
| --- | --- | --- |
| `numberOfQueries` | Query expansion | Số cách tìm kiếm khác nhau được tạo ra |
| `includeOriginal` | Query expansion | Có thêm truy vấn gốc trong danh sách hay không |
| `topK` | Mỗi lần retrieval | Số Document tối đa lấy cho một truy vấn |
| `similarityThreshold` | Mỗi lần retrieval | Loại Document có điểm tương đồng không đạt ngưỡng |
| Giới hạn sau join/rerank | Sau retrieval | Số Document cuối cùng được giữ lại để xây context |

Nếu đặt `numberOfQueries(3)`, `includeOriginal(true)` và `topK(5)`, pipeline có bốn truy vấn, mỗi truy vấn lấy tối đa năm Document. Không có nghĩa kết quả cuối cùng chắc chắn có 20 Document. `DocumentJoiner` có thể loại trùng, còn post-processor có thể lọc, rerank hoặc giới hạn số chunk trước khi tạo context.

Có thể ước lượng số ứng viên thô theo công thức:

\[
N_{candidate}^{max} = (N_{generated} + I_{original}) \times topK
\]

Trong đó `I_original` bằng 1 khi giữ query gốc và bằng 0 khi bỏ query gốc. Ví dụ: ba biến thể, có query gốc, `topK = 5` thì giới hạn ứng viên thô là `(3 + 1) × 5 = 20`.

Công thức này dùng để dự toán tải và context. Nó không dự đoán số Document duy nhất sau khi hợp nhất.

## 7. Truy xuất song song và hợp nhất kết quả

Khi advisor nhận danh sách query từ `QueryExpander`, nó thực hiện retrieval cho từng query trên `TaskExecutor`. Các nhánh có thể chạy song song, sau đó kết quả được chuyển đến `DocumentJoiner` để tạo một danh sách chung. Nếu không cấu hình query expander, advisor chỉ chạy một truy vấn.

`ConcatenationDocumentJoiner` là joiner mặc định. Nó kết hợp các danh sách tài liệu, giữ lần xuất hiện đầu tiên khi một Document có ID trùng nhau và sắp xếp kết quả theo score. Nhờ vậy, cùng một chunk được tìm thấy bởi nhiều biến thể không cần xuất hiện lặp lại trong context. [Spring AI Reference — RetrievalAugmentationAdvisor](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)

```mermaid
flowchart LR
    Q0[Query gốc] --> E[MultiQueryExpander]
    E --> Q1[Query 1]
    E --> Q2[Query 2]
    E --> Q3[Query 3]
    E --> Q4[Query gốc được giữ]
    Q1 --> R1[Vector search]
    Q2 --> R2[Vector search]
    Q3 --> R3[Vector search]
    Q4 --> R4[Vector search]
    R1 --> J[DocumentJoiner]
    R2 --> J
    R3 --> J
    R4 --> J
    J --> U[Tập Document hợp nhất]
```

Song song giúp giảm thời gian chờ so với chạy tuần tự khi backend và executor có đủ tài nguyên. Tuy nhiên, số nhánh tăng có thể gây áp lực lên connection pool, giới hạn request của vector database và thread pool. Cần cấu hình `TaskExecutor` có giới hạn phù hợp với lưu lượng, thay vì tăng số query mà không đo khả năng chịu tải.

Khi cần chiến lược xếp hạng phức tạp hơn, có thể thay joiner hoặc thêm `DocumentPostProcessor` để rerank sau khi hợp nhất. Không nên giả định score từ mọi truy vấn thể hiện chính xác cùng một phân phối; hãy đánh giá cách join/rerank trên tập dữ liệu thực tế.

## 8. Chọn số lượng truy vấn như thế nào?

Số biến thể lớn hơn có thể mở rộng độ bao phủ nhưng cũng tạo thêm truy vấn trùng ý, tăng số ứng viên và chi phí. Nên chọn số lượng theo độ phức tạp câu hỏi và mức tăng chất lượng đo được.

| Số biến thể | Tổng nhánh nếu giữ query gốc | Khi nên thử |
| ---: | ---: | --- |
| 1 | 2 | Câu hỏi đơn giản nhưng muốn có thêm một cách diễn đạt |
| 2 | 3 | Câu hỏi có một vài thuật ngữ hoặc cách diễn đạt khác nhau |
| 3 | 4 | Điểm bắt đầu hợp lý cho câu hỏi có nhiều góc tiếp cận |
| 5 | 6 | Câu hỏi nhiều khía cạnh, kho tri thức lớn và cần độ bao phủ cao |
| 8 trở lên | 9 trở lên | Chỉ thử khi benchmark chứng minh lợi ích và hạ tầng chịu được tải |

Không có một con số tối ưu cho mọi kho tri thức. Một ứng dụng FAQ nhỏ có thể không cần mở rộng. Một kho tài liệu kỹ thuật đa nhóm, nhiều thuật ngữ và nhiều cách đặt câu hỏi có thể hưởng lợi từ ba đến năm biến thể. Bắt đầu ở mức nhỏ, đo recall và chi phí, sau đó mới tăng.

### Quy trình chọn số lượng

1. Tạo tập câu hỏi đại diện, gồm câu hỏi đơn giản, câu hỏi nhiều ý, câu hỏi có thuật ngữ nội bộ và câu hỏi khó.
2. Chạy baseline chỉ với query gốc (`numberOfQueries` không bật hoặc không dùng expander).
3. Thử 1, 2, 3 và 5 biến thể; giữ nguyên embedding model, vector store, `topK`, threshold và reranker.
4. So sánh số bằng chứng chuẩn được tìm thấy, số Document duy nhất, mức trùng lặp, latency và chi phí.
5. Chọn mức nhỏ nhất đạt chất lượng mục tiêu; đặt giới hạn tối đa để tránh chi phí tăng không kiểm soát.

## 9. Khi nào nên giữ query gốc?

`includeOriginal` mặc định là `true`. Giữ query gốc có một số lợi ích:

- Không mất cách diễn đạt chính xác mà người dùng đã chọn.
- Giữ nguyên các tên riêng, mã lỗi, phiên bản hoặc thuật ngữ hiếm mà mô hình có thể diễn đạt lại chưa chuẩn.
- Cho phép retrieval trên cả câu hỏi trực tiếp lẫn các góc tiếp cận do LLM sinh.

Có thể tắt query gốc khi muốn chỉ tìm theo các truy vấn đã được chuẩn hóa hoặc khi pipeline đã có một bước rewrite riêng và không muốn thêm nhánh cho query trước đó. Tuy nhiên, cần kiểm tra rằng bước rewrite không làm mất điều kiện quan trọng.

Ví dụ:

```java
MultiQueryExpander expander = MultiQueryExpander.builder()
        .chatClientBuilder(ChatClient.builder(queryExpansionChatModel))
        .numberOfQueries(3)
        .includeOriginal(false)
        .build();
```

Với cấu hình này, danh sách cuối chỉ gồm ba biến thể. Hãy so sánh với `includeOriginal(true)` trên các câu hỏi có identifier chính xác, số phiên bản, tên API hoặc điều kiện phủ định để biết có mất recall hay không.

## 10. Viết biến thể đa dạng nhưng không làm lệch ý định

Chất lượng của MultiQueryExpander phụ thuộc nhiều vào prompt và model được dùng để sinh truy vấn. Một danh sách có bốn câu gần như giống nhau không tạo ra nhiều góc tìm kiếm. Ngược lại, các câu quá rộng hoặc thêm giả định có thể kéo retrieval ra khỏi ý định gốc.

Ví dụ với câu hỏi “Làm sao giới hạn retry khi API embedding trả 429?”:

| Truy vấn | Đánh giá |
| --- | --- |
| “Cấu hình số lần retry khi embedding provider trả HTTP 429” | Giữ đúng ý và đổi cách diễn đạt |
| “Backoff và rate limit khi gọi API embedding bị throttling” | Bổ sung thuật ngữ gần nghĩa, hữu ích cho tài liệu kỹ thuật |
| “Xử lý lỗi quota hoặc too many requests trong embedding client” | Mở rộng sang cách ghi lỗi thường gặp |
| “Cách tăng quota tài khoản embedding provider” | Có thể lệch ý nếu người dùng hỏi về retry ở phía ứng dụng |

Khi tùy chỉnh `promptTemplate(...)`, nên hướng dẫn model:

- Giữ nguyên mục tiêu tìm kiếm và các ràng buộc nghiệp vụ của câu hỏi.
- Tạo các góc diễn đạt thực sự khác nhau, không lặp lại câu gốc bằng cách thay vài từ.
- Bảo toàn tên API, class, method, error code, version, ID, ngày tháng và giá trị số.
- Không đảo ngược phủ định, điều kiện hoặc quan hệ nguyên nhân-kết quả.
- Không thêm giả định, tên sản phẩm hoặc công nghệ không xuất hiện trong câu hỏi.
- Nếu câu hỏi có nhiều ý độc lập, có thể tạo query con tương ứng nhưng không bỏ mất ý nào.

Spring AI cho phép cung cấp `PromptTemplate` qua builder `promptTemplate(...)`. Hãy kiểm thử prompt tùy chỉnh với các câu hỏi có mã định danh và điều kiện chính xác; prompt sinh truy vấn tốt cho văn xuôi có thể làm sai các truy vấn chứa code hoặc tên phiên bản.

## 11. Kết hợp query transformation và query expansion

`RewriteQueryTransformer` và `MultiQueryExpander` có mục đích khác nhau:

| Thành phần | Đầu vào | Đầu ra | Mục đích |
| --- | --- | --- | --- |
| `RewriteQueryTransformer` | Một Query | Một Query đã viết lại | Làm câu hỏi rõ hơn, loại bỏ phần thừa hoặc giải quyết cách diễn đạt mơ hồ |
| `MultiQueryExpander` | Một Query | Danh sách Query | Tạo nhiều góc tìm kiếm có ý nghĩa tương đương hoặc các truy vấn con |

Có thể dùng cả hai trong `RetrievalAugmentationAdvisor` khi câu hỏi vừa dài/mơ hồ vừa có nhiều cách diễn đạt cần tìm. Ví dụ, rewrite biến câu hỏi hội thoại thành một truy vấn độc lập, sau đó expander tạo các biến thể để tăng độ bao phủ.

```java
RetrievalAugmentationAdvisor advisor = RetrievalAugmentationAdvisor.builder()
        .queryTransformers(rewriteQueryTransformer)
        .queryExpander(multiQueryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(new ConcatenationDocumentJoiner())
        .build();
```

Mỗi module bổ sung một model call hoặc một nhóm thao tác. Hãy bắt đầu với một trong hai, xác định vấn đề retrieval còn lại rồi mới ghép thành phần thứ hai. Nếu cả rewrite và expansion đều sinh ra những truy vấn quá giống nhau, chi phí tăng mà độ bao phủ không tăng tương ứng.

Khi kết hợp nhiều module, cần kiểm tra phiên bản query được đưa đến retriever, joiner và post-processor. Trong Modular RAG, query dùng để tìm kiếm có thể đã được rewrite/expand, trong khi bước hậu xử lý hoặc augmentation vẫn cần giữ câu hỏi gốc để đánh giá mức độ liên quan và tạo câu trả lời đúng ý người dùng.

## 12. Tác động đến chi phí, độ trễ và tài nguyên

Multi-query tăng chi phí ở hai lớp:

1. **Sinh truy vấn**: chat model cần xử lý câu hỏi và tạo danh sách biến thể. Số lượng, độ dài truy vấn và model được chọn ảnh hưởng token đầu ra và thời gian sinh.
2. **Retrieval**: mỗi query tạo một nhánh tìm kiếm. Nếu có bốn query và mỗi query lấy tối đa năm chunk, vector store phải xử lý bốn lượt retrieval và có thể trả tối đa 20 ứng viên thô trước khi hợp nhất.

| Thay đổi | Lợi ích có thể có | Chi phí/rủi ro |
| --- | --- | --- |
| Tăng `numberOfQueries` | Tăng cơ hội tìm được cách diễn đạt khác | Thêm nhánh retrieval, nhiều ứng viên và khả năng trùng lặp |
| Giữ `includeOriginal(true)` | Bảo toàn truy vấn người dùng | Thêm một lượt retrieval |
| Tăng `topK` | Lấy nhiều bằng chứng hơn cho mỗi query | Tăng candidate set, dung lượng context và chi phí rerank |
| Dùng model expansion lớn hơn | Có thể tạo biến thể chính xác, đa dạng hơn | Tăng token, latency và chi phí model |
| Chạy song song | Giảm thời gian chờ tổng khi tài nguyên đủ | Tăng concurrency, connection và áp lực lên vector store |

Một số biện pháp kiểm soát:

- Đặt số query tối đa theo loại câu hỏi hoặc ngân sách request.
- Dùng model expansion có chi phí thấp và độ trễ phù hợp; chỉ dùng model mạnh hơn khi benchmark cho thấy cải thiện rõ.
- Giới hạn độ dài query được sinh và loại các query rỗng hoặc trùng lặp trước retrieval nếu ứng dụng tự điều phối.
- Cấu hình `TaskExecutor` có giới hạn, timeout và hàng đợi phù hợp với vector store.
- Dùng `topK` vừa đủ cho mỗi nhánh; rerank hoặc giới hạn context sau khi hợp nhất.
- Theo dõi token expansion, số lượt retrieval, số chunk duy nhất, latency p95 và chi phí trên mỗi request.

## 13. Đánh giá hiệu quả của số truy vấn được sinh

Không nên đánh giá MultiQueryExpander chỉ bằng số lượng câu được tạo ra. Mục tiêu cuối cùng là tìm thêm bằng chứng hữu ích và cải thiện câu trả lời.

| Tầng đánh giá | Chỉ số/câu hỏi | Ý nghĩa |
| --- | --- | --- |
| Query generation | Số query hợp lệ, độ đa dạng, tỷ lệ trùng | Model có sinh đủ biến thể và giữ đúng ý định không? |
| Retrieval | Recall@K, Precision@K, MRR, nDCG | Các biến thể có tìm thêm tài liệu liên quan không? |
| Join | Số chunk duy nhất, duplicate ratio, độ phủ nguồn | Hợp nhất có giảm trùng lặp và giữ bằng chứng tốt không? |
| Context | Context precision/recall, token count | Context cuối có đủ bằng chứng mà không quá dài không? |
| Answer | Faithfulness, groundedness, citation correctness | Câu trả lời có chính xác hơn và dẫn nguồn tốt hơn không? |
| Operations | Latency p50/p95, số retrieval call, chi phí | Mức tăng chất lượng có xứng đáng với tài nguyên không? |

Một thử nghiệm đơn giản có thể so sánh các cấu hình sau trên cùng tập câu hỏi:

| Thí nghiệm | `numberOfQueries` | `includeOriginal` | Tổng query dự kiến |
| --- | ---: | --- | ---: |
| A — baseline | Không dùng expander | — | 1 |
| B | 1 | true | 2 |
| C | 2 | true | 3 |
| D | 3 | true | 4 |
| E | 3 | false | 3 |
| F | 5 | true | 6 |

Giữ cố định embedding model, vector store, metadata filter, `topK`, threshold, joiner và reranker trong lượt thử đầu tiên. Nếu thay nhiều yếu tố cùng lúc, khó xác định việc cải thiện đến từ query expansion hay thành phần khác.

Chọn số query dựa trên mức tăng recall hoặc answer quality biên. Ví dụ, nếu tăng từ ba lên năm biến thể chỉ tìm thêm một chunk trùng hoặc không được dùng trong câu trả lời, chi phí tăng có thể không đáng. Nếu tăng từ một lên ba biến thể giúp tìm đúng tài liệu trước đó bị bỏ lỡ, cấu hình mới có thể hợp lý.

## 14. Kiểm thử và xử lý tình huống bất thường

Nên kiểm tra cả `MultiQueryExpander` độc lập lẫn pipeline advisor:

| Ca kiểm thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Giữ query gốc | `includeOriginal(true)` | Danh sách có query đầu vào cùng các biến thể |
| Bỏ query gốc | `includeOriginal(false)` | Danh sách chỉ có các biến thể được sinh |
| Số lượng nhỏ | `numberOfQueries(1)` | Sinh một biến thể theo cấu hình |
| Số lượng lớn hơn | `numberOfQueries(3)` | Sinh ba biến thể; nếu giữ query gốc thì có bốn nhánh |
| Bảo toàn identifier | Câu hỏi có `HTTP 429`, `text-embedding-3`, `v2` | Các truy vấn không làm mất hoặc đổi identifier quan trọng |
| Bảo toàn phủ định | Câu hỏi có “không”, “ngoại trừ”, “chỉ khi” | Không tạo biến thể đảo ngược điều kiện |
| Nhiều ý | Câu hỏi có hai yêu cầu độc lập | Các query con bao phủ đủ hai ý |
| Trùng lặp | Model tạo các biến thể gần như giống nhau | Đo duplicate ratio và loại trùng trước retrieval nếu cần |
| Retrieval thiếu kết quả | Một số nhánh không có Document | Joiner vẫn hợp nhất được các nhánh còn kết quả |
| Một nhánh lỗi | Vector store timeout ở một truy vấn | Quan sát lỗi, retry/fallback theo policy; không âm thầm coi kết quả thiếu là đủ |
| Tải đồng thời | Nhiều request cùng mở rộng query | Executor và vector store không vượt giới hạn tài nguyên |

Trong unit test, có thể mock chat model để kiểm tra cấu hình và danh sách query mà expander trả về mà không phụ thuộc model thật. Integration test nên chạy trên vector store adapter đang dùng để đo số nhánh retrieval, kết quả hợp nhất, filter metadata và latency. Khi thay chat model hoặc prompt template, chạy lại bộ câu hỏi chuẩn vì cách sinh query có thể thay đổi.

## 15. Bảo mật và độ tin cậy của query mở rộng

Query expansion gửi nội dung câu hỏi đến chat model phụ trợ. Nếu câu hỏi chứa dữ liệu cá nhân, mã khách hàng hoặc thông tin nội bộ, cần đánh giá chính sách xử lý dữ liệu của model provider và giới hạn thông tin đưa vào bước sinh query.

Ngoài ra, query do LLM tạo ra cũng là dữ liệu cần kiểm soát:

- Không cho phép query expansion tự thay đổi tenant, ACL hoặc điều kiện phân quyền.
- Các metadata filter bắt buộc phải được gắn từ security context phía server cho mọi nhánh retrieval.
- Giữ nguyên các ràng buộc nghiệp vụ như thời gian, phiên bản, phạm vi sản phẩm và phủ định.
- Giới hạn số lượng và độ dài truy vấn được sinh để tránh prompt injection hoặc đầu ra quá lớn làm tăng chi phí.
- Không xem một truy vấn được sinh là bằng chứng; chỉ Document được retrieval trả về và qua kiểm tra mới được đưa vào context.
- Log số lượng query, độ dài và ID request; tránh ghi nội dung nhạy cảm hoặc toàn bộ câu hỏi nếu không cần.

Nếu query expansion không tạo được biến thể hợp lệ hoặc model phụ trợ gặp lỗi, ứng dụng có thể cân nhắc fallback về truy vấn gốc theo chính sách đã định nghĩa. Fallback cần được ghi nhận để đo tỷ lệ lỗi và không được bỏ các filter bảo mật.

## 16. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Tăng số query nhưng recall không tăng | Các biến thể quá giống nhau hoặc không mở rộng đúng thuật ngữ | Tùy chỉnh prompt, đánh giá độ đa dạng và thử số lượng nhỏ hơn |
| Kết quả chứa nhiều chunk trùng | Nhiều query tìm cùng một đoạn | Dùng joiner loại trùng theo Document ID và đo duplicate ratio |
| Câu trả lời lệch câu hỏi | Query mở rộng thêm giả định hoặc làm mất điều kiện | Bảo toàn thực thể, số liệu, phủ định; giữ query gốc và kiểm thử prompt |
| Latency tăng mạnh | Nhiều nhánh retrieval chạy song song nhưng backend thiếu tài nguyên | Giảm số query, giới hạn TaskExecutor và kiểm tra connection pool |
| Chi phí model tăng | Số query/độ dài output quá lớn hoặc model expansion đắt | Giảm `numberOfQueries`, giới hạn output và chọn model phù hợp |
| Không thấy query gốc trong kết quả | `includeOriginal(false)` | Bật lại `includeOriginal(true)` nếu cần giữ cách diễn đạt ban đầu |
| Chỉ có một số nhánh trả kết quả | Threshold cao, filter quá chặt hoặc một số truy vấn không phù hợp | Kiểm tra từng query và metadata filter; không tự bỏ điều kiện bảo mật |
| Query expansion gọi lặp advisor | ChatClient dùng cho expander kế thừa chính advisor RAG | Dùng ChatClient/model builder riêng cho giai đoạn expansion |

## 17. Quy trình triển khai đề xuất

1. Xác định vấn đề retrieval cụ thể mà query gốc chưa giải quyết được.
2. Tạo tập câu hỏi đại diện và lưu các tài liệu bằng chứng mong đợi.
3. Cấu hình `MultiQueryExpander` với chat model phụ trợ riêng.
4. Đặt rõ `numberOfQueries` và `includeOriginal`; không dựa vào giá trị mặc định khi cần kiểm soát tải.
5. Gắn expander vào `RetrievalAugmentationAdvisor` qua `queryExpander(...)`.
6. Cấu hình `VectorStoreDocumentRetriever` với `topK`, threshold và filter an toàn cho từng request.
7. Chọn `DocumentJoiner` để hợp nhất và loại trùng; thêm post-processor nếu cần rerank hoặc giới hạn context.
8. Giới hạn concurrency, timeout và số query tối đa theo ngân sách.
9. Đo recall, độ trùng, chất lượng câu trả lời, latency và chi phí trên cùng tập test.
10. Chỉ tăng số query khi lợi ích biên được chứng minh và hệ thống đáp ứng tải.

`MultiQueryExpander` giúp một câu hỏi có nhiều cơ hội tìm được bằng chứng nhờ các cách diễn đạt khác nhau. `numberOfQueries` kiểm soát số biến thể được sinh, còn `includeOriginal` quyết định có thêm câu hỏi gốc vào các nhánh tìm kiếm hay không. Khi kết hợp hai tham số này với `topK`, joiner và giới hạn tài nguyên, ứng dụng Spring AI RAG có thể cân bằng giữa độ bao phủ retrieval, chất lượng context, độ trễ và chi phí.

## Tài liệu tham khảo

- [Spring AI 2.1.0 Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `MultiQueryExpander`, `numberOfQueries`, `includeOriginal`, `promptTemplate`, tích hợp `RetrievalAugmentationAdvisor` và retrieval song song.
- [Spring AI API — MultiQueryExpander](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.html): class, `expand(Query)` và builder.
- [Spring AI API — MultiQueryExpander.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/expansion/MultiQueryExpander.Builder.html): `chatClientBuilder`, `numberOfQueries`, `includeOriginal`, `promptTemplate` và `build`.
- [Spring AI API — QueryExpander](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/expansion/QueryExpander.html): hợp đồng mở rộng một Query thành danh sách Query.
- [Spring Engineering Blog — Spring AI Modular RAG and TypeSafe Jev](https://spring.io/blog/2026/10/02/spring-ai-modular-rag-typesafe-jev/): ví dụ mở rộng ba biến thể, giữ query gốc, chạy retrieval song song và hợp nhất kết quả.
