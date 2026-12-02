# Dùng ChatClient riêng cho biến đổi để tránh gọi RAG đệ quy

Trong một ứng dụng Retrieval-Augmented Generation (RAG), `RetrievalAugmentationAdvisor` có thể gọi `QueryTransformer` để làm rõ hoặc viết lại câu hỏi trước khi tìm tài liệu. Một số transformer dựng sẵn của Spring AI sử dụng `ChatClient` nội bộ để gọi chat model. Nếu `ChatClient` nội bộ đó lại được cấu hình cùng advisor RAG đang gọi transformer, luồng xử lý có thể quay về chính bước biến đổi query và lặp vô hạn.

Để tránh vòng lặp, hãy tạo một `ChatClient` hoặc `ChatClient.Builder` riêng cho tác vụ biến đổi truy vấn. Client này có thể dùng cùng `ChatModel` với ứng dụng, nhưng không được gắn `RetrievalAugmentationAdvisor` hoặc advisor khác có thể gọi ngược về cùng pipeline RAG. `ChatClient` phục vụ câu trả lời RAG vẫn giữ advisor retrieval; client phục vụ transformer chỉ gọi mô hình để biến đổi query.

Bài học thuộc chương **Biến đổi truy vấn** của module **SPRING_AI_RAG**. Module hướng dẫn xây dựng ứng dụng Retrieval-Augmented Generation bằng Spring AI, kết hợp nạp và chia nhỏ tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Nội dung chú trọng đánh giá chất lượng câu trả lời, dẫn nguồn, bảo vệ dữ liệu, quan sát pipeline và tối ưu chi phí.

Sau bài học, người học có thể:

- Giải thích vì sao transformer dùng `ChatClient` có thể gây gọi RAG đệ quy.
- Phân biệt client dùng để biến đổi query với client dùng để trả lời có retrieval.
- Tạo `ChatClient.Builder` độc lập từ `ChatModel` và cấu hình transformer an toàn.
- Tổ chức bean Spring để tránh phụ thuộc vòng và cấu hình advisor ngoài ý muốn.
- Kiểm tra chuỗi gọi, giới hạn độ sâu và xử lý lỗi khi biến đổi query.
- Đánh giá chi phí, độ trễ và chất lượng truy xuất sau khi tách client.

## 1. Vấn đề: transformer gọi lại chính pipeline RAG

`QueryTransformer` nhận một `Query` và trả về một `Query` đã được biến đổi. Các transformer như compression hoặc rewrite thường cần một chat model để diễn giải câu hỏi. Spring AI cho phép cấu hình chúng bằng `ChatClient.Builder`.

Một ứng dụng có thể tạo `ChatClient` trả lời như sau:

```java
ChatClient ragChatClient = chatClientBuilder
    .defaultAdvisors(retrievalAugmentationAdvisor)
    .build();
```

Nếu builder này cũng được dùng cho `CompressionQueryTransformer`, luồng có nguy cơ trở thành:

```mermaid
flowchart TD
    U[Người dùng gửi câu hỏi] --> R[ChatClient trả lời RAG]
    R --> A[RetrievalAugmentationAdvisor]
    A --> T[CompressionQueryTransformer]
    T --> C[ChatClient nội bộ của transformer]
    C --> A
    A --> T
    T --> C
```

Chuỗi gọi có thể diễn ra như sau:

1. Người dùng gửi câu hỏi qua `ragChatClient`.
2. `RetrievalAugmentationAdvisor` bắt đầu pipeline và gọi `QueryTransformer`.
3. Transformer gọi chat model thông qua `ChatClient` nội bộ.
4. `ChatClient` nội bộ chạy `RetrievalAugmentationAdvisor` một lần nữa.
5. Advisor lại gọi transformer, transformer lại gọi client nội bộ và vòng lặp tiếp tục.

Hệ quả có thể là stack overflow, request treo, timeout, nhiều lần gọi model phát sinh ngoài dự kiến hoặc hệ thống tiêu tốn quota nhanh chóng. Nếu vòng lặp có điều kiện dừng do timeout, đó vẫn là lỗi kiến trúc vì số lần gọi và độ sâu xử lý không được kiểm soát.

Điểm cần kiểm tra là **cấu hình advisor của client mà transformer sử dụng**, không chỉ tên biến hoặc tên bean. Đặt tên bean là `queryTransformChatClient` không tự làm client trở nên độc lập nếu nó vẫn được tạo từ builder có RAG advisor.

## 2. Tách hai trách nhiệm ChatClient

Trong ứng dụng RAG, nên phân biệt hai vai trò:

| Client | Nhiệm vụ | Advisor phù hợp |
|---|---|---|
| `queryTransformChatClient` | Làm rõ, rewrite hoặc dịch câu hỏi trước retrieval | Thường không cần RAG advisor; giữ cấu hình tối thiểu cho tác vụ biến đổi |
| `ragChatClient` | Nhận câu hỏi, truy xuất tài liệu và tạo câu trả lời cuối | Có `RetrievalAugmentationAdvisor` hoặc advisor RAG phù hợp |

Hai client có thể dùng cùng một `ChatModel`, cùng endpoint và cùng credential. Chúng khác nhau ở cách điều phối. Client biến đổi query không được gọi lại retriever; client RAG được phép chạy retriever đúng một lần trong luồng trả lời.

```mermaid
flowchart TD
    U[Người dùng] --> RC[ragChatClient]
    RC --> RA[RetrievalAugmentationAdvisor]
    RA --> QT[QueryTransformer]
    QT --> TC[queryTransformChatClient]
    TC --> CM[ChatModel]
    CM --> QT
    QT --> DR[DocumentRetriever]
    DR --> VS[(VectorStore)]
    VS --> RA
    RA --> CM2[ChatModel tạo câu trả lời]
    CM2 --> O[Câu trả lời]
```

Trong sơ đồ, `queryTransformChatClient` chỉ gọi chat model để biến đổi query. Sau khi transformer hoàn tất, `DocumentRetriever` mới tìm tài liệu; chat model được gọi ở bước tạo câu trả lời cuối cùng. Không có mũi tên từ client biến đổi quay lại advisor RAG.

## 3. Tạo ChatClient riêng từ ChatModel

Một cách rõ ràng để tách cấu hình là tạo builder mới trực tiếp từ `ChatModel` bằng factory của `ChatClient`, thay vì tái sử dụng builder đã được gắn advisor RAG.

Ví dụ:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.transformer.CompressionQueryTransformer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class QueryTransformationConfiguration {

    @Bean
    QueryTransformer compressionQueryTransformer(ChatModel chatModel) {
        ChatClient.Builder queryTransformBuilder =
            ChatClient.builder(chatModel);

        return CompressionQueryTransformer.builder()
            .chatClientBuilder(queryTransformBuilder)
            .build();
    }
}
```

`ChatClient.builder(chatModel)` tạo một builder mới gắn với chat model được truyền vào. Trong ví dụ này, builder không được gọi `defaultAdvisors(retrievalAugmentationAdvisor)`, vì vậy lời gọi nội bộ của transformer không quay lại retrieval advisor.

API factory và package có thể thay đổi theo release Spring AI. Nếu phiên bản dự án cung cấp `ChatClient.create(chatModel)` để tạo client trực tiếp nhưng transformer yêu cầu builder, hãy dùng factory builder tương ứng của phiên bản đó. Nguyên tắc kiến trúc vẫn giữ nguyên: tạo cấu hình client mới từ chat model và không gắn advisor RAG vào client dùng cho transformer.

Nếu ứng dụng có nhiều `ChatModel`, hãy chỉ rõ model cần dùng bằng `@Qualifier`:

```java
@Bean
QueryTransformer compressionQueryTransformer(
        @Qualifier("ragChatModel") ChatModel chatModel) {

    return CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .build();
}
```

Không nên để Spring chọn nhầm model qua injection mơ hồ. Model cho query transformation có thể dùng chung với model trả lời, hoặc là một model nhỏ hơn để giảm chi phí; quyết định này cần dựa trên chất lượng rewrite, độ trễ và ngân sách.

## 4. Cấu hình đầy đủ: query client riêng và RAG client riêng

Ví dụ sau thể hiện rõ hai đường cấu hình. `QueryTransformer` được tạo từ builder độc lập; `RetrievalAugmentationAdvisor` dùng transformer đó cùng `VectorStoreDocumentRetriever`; cuối cùng `ragChatClient` mới được gắn advisor.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.QueryTransformer;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.rag.transformer.CompressionQueryTransformer;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RagConfiguration {

    @Bean
    QueryTransformer queryTransformer(ChatModel chatModel) {
        ChatClient.Builder isolatedBuilder = ChatClient.builder(chatModel);

        return CompressionQueryTransformer.builder()
            .chatClientBuilder(isolatedBuilder)
            .build();
    }

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            VectorStore vectorStore,
            QueryTransformer queryTransformer) {

        var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(5)
            .build();

        return RetrievalAugmentationAdvisor.builder()
            .queryTransformers(queryTransformer)
            .documentRetriever(retriever)
            .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatModel chatModel,
            RetrievalAugmentationAdvisor retrievalAugmentationAdvisor) {

        return ChatClient.builder(chatModel)
            .defaultAdvisors(retrievalAugmentationAdvisor)
            .build();
    }
}
```

Ở cấu hình này, quan hệ phụ thuộc đi theo một chiều:

```text
ChatModel
  ├── queryTransformer
  │     └── ChatClient.Builder riêng, không có RAG advisor
  └── ragChatClient
        └── RetrievalAugmentationAdvisor
              ├── queryTransformer
              └── VectorStoreDocumentRetriever
```

`queryTransformer` phụ thuộc vào chat model nhưng không phụ thuộc `ragChatClient` hoặc `RetrievalAugmentationAdvisor`. Advisor phụ thuộc transformer và retriever. `ragChatClient` phụ thuộc advisor để tạo luồng trả lời. Cấu trúc này tránh cả vòng lặp lời gọi lúc chạy lẫn phụ thuộc bean vòng trong cấu hình Spring.

Ví dụ là cấu hình khái quát. Tên package, builder method và cách tạo `RetrievalAugmentationAdvisor` cần được đối chiếu với phiên bản Spring AI mà BOM của dự án quản lý. Nếu đã có bean `ChatClient.Builder` do Spring Boot auto-configuration cung cấp, không mặc định rằng builder đó là builder độc lập: hãy xem các default option và advisor đã được áp dụng hay chưa.

## 5. Cấu hình sai thường gặp

Một cấu hình dễ gây lỗi là dùng cùng builder đã được gắn advisor RAG cho cả client trả lời và transformer:

```java
// Minh họa cấu hình có nguy cơ đệ quy
ChatClient.Builder sharedBuilder = ChatClient.builder(chatModel)
    .defaultAdvisors(retrievalAugmentationAdvisor);

ChatClient ragChatClient = sharedBuilder.build();

QueryTransformer transformer = CompressionQueryTransformer.builder()
    .chatClientBuilder(sharedBuilder)
    .build();
```

Khi transformer dùng builder này để gọi mô hình, client nội bộ có thể mang cùng `RetrievalAugmentationAdvisor`. Nếu advisor đó lại dùng chính transformer, vòng lặp được tạo ra.

Một dạng cấu hình khác là inject `ragChatClient` vào một service biến đổi query rồi gọi `ragChatClient.prompt()` từ trong `QueryTransformer`. Đây cũng là vòng lặp trực tiếp nếu client đã gắn advisor retrieval.

Không phải mọi lần dùng chung `ChatModel` đều gây đệ quy. `ChatModel` chỉ là abstraction gọi mô hình; vòng lặp xuất hiện khi đường gọi nội bộ của transformer đi qua client/advisor có thể gọi lại transformer hoặc pipeline RAG đang thực thi.

## 6. Dùng ChatClient riêng cho nhiều transformer

Nếu ứng dụng có compression, rewrite và translation, mỗi transformer có thể được cấu hình bằng builder độc lập tạo từ cùng `ChatModel`:

```java
@Bean
QueryTransformer sequentialQueryTransformer(ChatModel chatModel) {
    QueryTransformer compression = CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .build();

    QueryTransformer rewrite = RewriteQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .build();

    QueryTransformer translation = TranslationQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .targetLanguage("English")
        .build();

    return new SequentialQueryTransformer(
        List.of(compression, rewrite, translation));
}
```

Ở đây `SequentialQueryTransformer` là lớp điều phối tuần tự của ứng dụng. Mỗi transformer nhận một builder được tạo từ `ChatModel`, không sử dụng builder của `ragChatClient`. Nếu các builder có chung các cấu hình không liên quan đến RAG như default system instruction hoặc observation, hãy áp dụng có chủ đích; không thêm advisor retrieval vào chúng.

Không nhất thiết phải tạo một client vật lý hoặc một connection pool riêng cho mỗi transformer. Các builder có thể cùng tham chiếu một `ChatModel` và dùng hạ tầng kết nối do provider quản lý. Mục tiêu là tách cấu hình điều phối advisor, không phải nhân đôi toàn bộ hạ tầng model.

## 7. Nếu cần dùng bean ChatClient.Builder được Spring quản lý

Một số ứng dụng muốn quản lý builder riêng bằng Spring bean để tái sử dụng cấu hình. Có thể tạo bean có tên và qualifier rõ ràng từ `ChatModel`:

```java
@Bean("queryTransformChatClientBuilder")
ChatClient.Builder queryTransformChatClientBuilder(ChatModel chatModel) {
    return ChatClient.builder(chatModel);
}

@Bean
QueryTransformer compressionQueryTransformer(
        @Qualifier("queryTransformChatClientBuilder")
        ChatClient.Builder queryTransformChatClientBuilder) {

    return CompressionQueryTransformer.builder()
        .chatClientBuilder(queryTransformChatClientBuilder)
        .build();
}
```

Nếu có nhiều transformer, cần hiểu builder có bị thay đổi trong lúc cấu hình hay không và cách từng transformer sử dụng builder. Để giảm nguy cơ cấu hình bị chia sẻ ngoài ý muốn, có thể tạo builder riêng cho mỗi transformer hoặc tạo một factory trả về builder mới. Quan trọng là bean này không được cấu hình `defaultAdvisors(retrievalAugmentationAdvisor)`.

Qualifier giúp Spring inject đúng bean, nhưng không tự loại bỏ advisor. Hãy kiểm tra nơi builder được khởi tạo và mọi cấu hình được áp dụng trước khi truyền nó cho transformer.

## 8. Phân biệt recursion với dependency cycle của Spring

Hai lỗi này có liên quan nhưng khác nhau:

| Loại lỗi | Thời điểm xảy ra | Nguyên nhân | Dấu hiệu thường gặp |
|---|---|---|---|
| Dependency cycle | Khi Spring khởi tạo ApplicationContext | Bean A cần B, B lại cần A trực tiếp hoặc gián tiếp | Lỗi tạo bean, thông báo circular dependency |
| Runtime recursion | Khi xử lý request | Client nội bộ gọi advisor, advisor gọi transformer và transformer lại gọi client | Stack tăng liên tục, request lặp, timeout hoặc quá nhiều model call |

Ví dụ dependency cycle:

```text
ragChatClient
  -> retrievalAugmentationAdvisor
      -> queryTransformer
          -> ragChatClient
```

Ví dụ runtime recursion có thể xảy ra ngay cả khi Spring tạo bean thành công:

```text
ragChatClient.call()
  -> RetrievalAugmentationAdvisor.before()
      -> QueryTransformer.transform()
          -> internalChatClient.call()
              -> RetrievalAugmentationAdvisor.before()
                  -> QueryTransformer.transform()
                      -> ...
```

Không nên xử lý bằng cách bật cơ chế cho phép circular references hoặc tăng stack size. Cần sửa đồ thị phụ thuộc và loại advisor RAG khỏi client nội bộ của transformer.

## 9. Giới hạn trách nhiệm của query transformation client

Client dành cho biến đổi truy vấn chỉ cần thực hiện tác vụ ngôn ngữ đã xác định. Nó không cần truy xuất vector store, đọc tài liệu hoặc tạo câu trả lời RAG.

Nên giữ các nguyên tắc:

- Không gắn `RetrievalAugmentationAdvisor`, `QuestionAnswerAdvisor` hoặc advisor nào gọi lại retrieval pipeline.
- Không inject `ragChatClient` vào transformer.
- Không gắn memory advisor có thể gọi lại cùng luồng hỏi đáp nếu không có nhu cầu rõ ràng.
- Cung cấp đúng lịch sử cần thiết cho compression thông qua `Query` theo API của Spring AI.
- Giới hạn độ dài query và lịch sử đưa vào prompt biến đổi.
- Dùng system instruction chuyên biệt, yêu cầu giữ thực thể, mã định danh, mốc thời gian và ý định gốc.
- Không đưa credential, ACL hoặc dữ liệu nhạy cảm không cần thiết vào prompt.

Nếu cần log hoặc quan sát lời gọi transformer, dùng callback/observation phù hợp với ứng dụng. Logging không được gọi ngược vào `ragChatClient` hoặc thực hiện retrieval.

## 10. Kiểm tra không có gọi RAG đệ quy

Nên xác minh cấu trúc bằng kiểm thử và quan sát runtime, thay vì chỉ dựa vào việc ứng dụng khởi động thành công.

Một số kiểm tra hữu ích:

1. Tạo một câu hỏi có lịch sử cần compression và gọi `ragChatClient` một lần.
2. Ghi nhận số lần `QueryTransformer.transform(...)` được gọi trong request.
3. Ghi nhận số lần vector store search được gọi; với một pipeline cơ bản, retrieval cần diễn ra theo số lần được thiết kế, không tăng theo số vòng transformer.
4. Ghi nhận số lần chat model được gọi cho bước biến đổi và bước trả lời riêng biệt.
5. Kiểm tra builder của transformer không chứa advisor RAG.
6. Kiểm tra request có timeout và giới hạn số lần gọi model hợp lý.
7. Thử lỗi ở transformer và xác minh fallback không gọi lại client RAG.

Ví dụ kiểm thử bằng mock ở mức service có thể xác nhận transformer được gọi một lần và retriever được gọi một lần:

```java
@Test
void queryTransformationDoesNotReenterRagAdvisor() {
    // Arrange: mock QueryTransformer và DocumentRetriever.
    // Act: gọi ChatClient/service với một câu hỏi.
    // Assert: transformer và retriever chỉ được gọi theo số lần đã thiết kế.
}
```

Đây là phác thảo tiêu chí kiểm thử; cách mock `ChatClient`, advisor và retriever phụ thuộc API và cấu trúc test của dự án. Có thể dùng spy hoặc mock ở ranh giới `QueryTransformer` và `DocumentRetriever`, tránh kiểm thử chi tiết nội bộ không ổn định của provider.

## 11. Quan sát và phân biệt hai nhóm lời gọi model

Để điều tra chi phí, nên phân loại lời gọi theo mục đích:

| Nhóm | Ví dụ span hoặc operation | Số liệu nên theo dõi |
|---|---|---|
| Query transformation | `query.compress`, `query.rewrite`, `query.translate` | Số lần gọi, token, độ trễ, lỗi và fallback |
| Retrieval | `vector.search` | Số query, topK, result count, độ trễ và lỗi |
| Answer generation | `rag.answer` | Token context, token output, độ trễ và chi phí |

Gắn cùng `requestId` hoặc trace ID để thấy thứ tự các bước. Nếu một request tạo nhiều span transformation lặp lại theo cấu trúc lồng nhau, cần kiểm tra recursion hoặc retry ngoài dự kiến.

Không ghi toàn bộ lịch sử hội thoại hay nội dung tài liệu nhạy cảm vào trace mặc định. Có thể dùng query hash, độ dài, model ID, số kết quả và thời gian để điều tra. Khi cần lưu nội dung trong môi trường phát triển, chỉ dùng dữ liệu thử nghiệm không nhạy cảm.

## 12. Tối ưu chi phí và lựa chọn model

Tách client không bắt buộc phải dùng hai model khác nhau. Có ba cách tổ chức thường gặp:

| Cách dùng | Ưu điểm | Đánh đổi |
|---|---|---|
| Cùng một `ChatModel`, hai client cấu hình riêng | Đơn giản, nhất quán, ít cấu hình provider | Model trả lời có thể lớn và tốn chi phí cho tác vụ rewrite nhỏ |
| Model nhỏ cho transformer, model lớn cho câu trả lời | Giảm chi phí và độ trễ ở bước biến đổi | Cần kiểm tra chất lượng compression/rewrite và độ ổn định thuật ngữ |
| Model chuyên dụng cho dịch hoặc chuẩn hóa | Có thể tốt hơn cho tác vụ hẹp | Tăng số integration, credential và điểm vận hành |

Nên đo:

- Tỷ lệ query sau biến đổi giúp tăng Recall@k hoặc Precision@k.
- Tỷ lệ query bị biến đổi sai thực thể, mã định danh hoặc phạm vi.
- Token và chi phí riêng của từng transformer.
- Độ trễ p50/p95 của transformation và retrieval.
- Tỷ lệ fallback, timeout, 429 và lỗi output không hợp lệ.

Không chạy compression hoặc rewrite cho mọi request nếu câu hỏi đã rõ và độc lập. Một router đơn giản dựa trên loại câu hỏi hoặc metadata request có thể bỏ qua các bước không cần thiết, miễn là quyết định đó có thể kiểm thử và không ảnh hưởng đến ACL.

## 13. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Request lặp nhiều lần trước khi timeout | Client nội bộ của transformer có RAG advisor | Tạo builder mới từ `ChatModel`, không gắn advisor retrieval |
| Stack overflow | Runtime recursion giữa advisor và transformer | Vẽ lại call graph, tách client và kiểm tra dependency |
| Spring báo circular dependency | Bean transformer phụ thuộc RAG client trong khi RAG client phụ thuộc advisor chứa transformer | Cho transformer phụ thuộc trực tiếp `ChatModel` hoặc client chuyên dụng độc lập |
| Transformer không gọi được model | Builder không có model hoặc cấu hình provider chưa đầy đủ | Kiểm tra `ChatModel`, qualifier, credential và timeout |
| Transformer gọi nhầm model | Có nhiều `ChatModel` nhưng injection không chỉ rõ | Dùng `@Qualifier` và tên bean rõ ràng |
| Client riêng vẫn chạy retrieval | Builder được tạo từ cấu hình đã gắn advisor hoặc được cấu hình advisor ở nơi khác | Kiểm tra nơi khởi tạo builder và toàn bộ default advisors |
| Chi phí tăng bất thường | Transformer chạy nhiều lần, retry vô hạn hoặc chạy cho mọi request | Đếm lời gọi, đặt timeout/retry limit và chỉ biến đổi khi cần |
| Query sau biến đổi mất thực thể | Prompt rewrite/compression không bảo toàn thông tin quan trọng | Thêm chỉ dẫn, kiểm tra output và fallback về query trước đó |

## 14. Ví dụ xuyên suốt: trợ lý hỏi đáp chính sách

Giả sử nhân viên đang hỏi về chính sách nghỉ phép. Họ hỏi “Điều kiện đăng ký nghỉ phép là gì?” rồi tiếp tục “Còn trường hợp đặc biệt thì sao?”. Câu hỏi thứ hai cần compression để xác định rằng “trường hợp đặc biệt” vẫn thuộc chính sách nghỉ phép.

Khi request thứ hai đến:

1. `ragChatClient` nhận câu hỏi và chạy `RetrievalAugmentationAdvisor`.
2. Advisor gọi `CompressionQueryTransformer`.
3. Transformer dùng `queryTransformChatClient` riêng để làm rõ câu hỏi dựa trên lịch sử đã được truyền vào `Query`.
4. Client riêng gọi `ChatModel` và trả về query độc lập; nó không có advisor RAG nên không truy xuất lại.
5. Advisor dùng query đã làm rõ để gọi `DocumentRetriever` và tìm chunk chính sách nghỉ phép.
6. Chat model tạo câu trả lời cuối từ câu hỏi gốc cùng context được truy xuất.

Kết quả mong đợi là một lần biến đổi query, một lượt retrieval theo thiết kế và một lượt tạo câu trả lời. Nếu trace cho thấy transformer gọi lại advisor hoặc số lần retrieval tăng theo độ sâu lồng nhau, cấu hình client vẫn chưa được tách đúng.

## 15. Checklist triển khai

- [ ] Đã phân biệt client phục vụ query transformation và client trả lời RAG.
- [ ] Builder của transformer được tạo độc lập từ `ChatModel`.
- [ ] Client nội bộ không có `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor` hoặc advisor gọi lại retrieval.
- [ ] `QueryTransformer` không inject hoặc gọi `ragChatClient`.
- [ ] `RetrievalAugmentationAdvisor` dùng transformer và retriever theo một chiều phụ thuộc.
- [ ] Đã dùng `@Qualifier` nếu ứng dụng có nhiều `ChatModel` hoặc builder.
- [ ] Đã kiểm tra bean graph không có dependency cycle.
- [ ] Đã kiểm thử runtime để xác nhận không có recursion.
- [ ] Có timeout, retry limit và fallback cho transformer.
- [ ] Đã theo dõi số lần gọi model, retrieval, token, độ trễ và chi phí riêng biệt.
- [ ] Query transformation giữ nguyên thực thể và ý định; ACL vẫn do backend thực thi.

Khi transformer sử dụng `ChatClient` để biến đổi query, hãy tạo một client hoặc builder độc lập từ `ChatModel` và giữ cấu hình của nó không có advisor RAG. `ragChatClient` mới là client điều phối retrieval và sinh câu trả lời cuối. Tách hai đường gọi giúp tránh runtime recursion, dependency cycle, model call lặp và chi phí ngoài dự kiến, đồng thời làm cho pipeline RAG dễ quan sát và kiểm thử hơn.
