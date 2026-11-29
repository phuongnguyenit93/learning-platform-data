# CompressionQueryTransformer tạo câu hỏi độc lập từ lịch sử hội thoại

Trong ứng dụng Retrieval-Augmented Generation (RAG), người dùng thường hỏi tiếp bằng những câu ngắn như “Còn trường hợp đó thì sao?”, “Nó có giới hạn gì?” hoặc “Cấu hình như thế nào?”. Những câu này có ý nghĩa khi đọc cùng các lượt hội thoại trước, nhưng nếu đưa riêng câu cuối vào vector search thì hệ thống có thể không biết “nó” là thành phần nào, “trường hợp đó” nói đến điều kiện nào hoặc “giới hạn” thuộc sản phẩm nào.

`CompressionQueryTransformer` của Spring AI giải quyết tình huống này bằng cách dùng mô hình ngôn ngữ để kết hợp câu hỏi tiếp theo với lịch sử hội thoại, rồi tạo một truy vấn độc lập, ngắn gọn và giữ được ý định cần tìm kiếm. Truy vấn đã nén được dùng ở giai đoạn pre-retrieval để tìm tài liệu. Nó không phải câu trả lời cho người dùng và cũng không thay thế lịch sử hội thoại của ứng dụng.

Bài học này trình bày cách hoạt động của `CompressionQueryTransformer`, cách tạo `Query` có lịch sử bằng `UserMessage` và `AssistantMessage`, cấu hình transformer với `ChatClient.Builder`, đưa transformer vào pipeline Spring AI RAG, đánh giá chất lượng truy vấn mới và kiểm soát chi phí, độ trễ cùng dữ liệu hội thoại được gửi đến mô hình.

## 1. Vấn đề của câu hỏi phụ thuộc ngữ cảnh

Một cuộc hội thoại thường có nhiều lượt hỏi đáp. Câu hỏi hiện tại có thể lược bỏ chủ thể, tên thành phần hoặc điều kiện vì người dùng cho rằng hệ thống đã biết chúng từ lượt trước.

Ví dụ:

```text
Người dùng: Tôi đang xây dựng ứng dụng Spring AI RAG với PostgreSQL và PGVector.
Trợ lý: Bạn có thể lưu embedding cùng metadata trong PGVector và dùng VectorStore để truy xuất.
Người dùng: Tôi muốn giới hạn kết quả theo tenant_id.
Trợ lý: Bạn có thể áp dụng metadata filter trong truy vấn retrieval.
Người dùng: Cấu hình nó như thế nào?
```

Câu cuối “Cấu hình nó như thế nào?” không có đủ thông tin để tìm kiếm độc lập. Một vector search chỉ nhận câu này có thể tìm những tài liệu chung về cấu hình, trong khi ý định thực tế là cấu hình filter `tenant_id` cho truy xuất PGVector trong Spring AI.

Một truy vấn độc lập có thể là:

```text
Cách cấu hình metadata filter theo tenant_id cho truy vấn retrieval
bằng Spring AI với PostgreSQL PGVector là gì?
```

Truy vấn mới làm rõ chủ thể và mục đích, nhưng không cần lặp lại toàn bộ cuộc hội thoại. Đây là mục tiêu của query compression: giữ phần thông tin cần cho retrieval và loại bỏ những nội dung hội thoại không giúp tìm bằng chứng.

### 1.1. Khi nào cần nén truy vấn?

`CompressionQueryTransformer` đặc biệt hữu ích khi:

- Câu hỏi hiện tại có đại từ hoặc tham chiếu như “nó”, “cái đó”, “phương án trên”, “trường hợp thứ hai”.
- Người dùng hỏi tiếp về một đối tượng đã được nhắc ở nhiều lượt trước.
- Câu hỏi bỏ qua tên sản phẩm, framework, phiên bản hoặc phạm vi vì chúng đã xuất hiện trong hội thoại.
- Lịch sử hội thoại dài và chỉ một phần thông tin có liên quan đến câu hỏi hiện tại.
- Truy vấn cần được chuyển thành một câu độc lập để embedding model hoặc search engine xử lý.

Nếu người dùng đã đặt một câu hỏi đầy đủ, rõ chủ thể và điều kiện, việc nén có thể không cần thiết. Transformer gọi thêm một mô hình ngôn ngữ, vì vậy ứng dụng nên chỉ sử dụng nó khi lịch sử thực sự giúp cải thiện truy vấn.

## 2. CompressionQueryTransformer trong kiến trúc RAG

`CompressionQueryTransformer` là một implementation của `QueryTransformer` trong nhóm pre-retrieval query transformation của Spring AI. Nó nhận một `Query` có text và lịch sử hội thoại, dùng chat model để tạo truy vấn độc lập thể hiện ý chính của cả hai.

```mermaid
flowchart TD
    A[Câu hỏi tiếp theo] --> C[Query: text + history]
    B[Lịch sử hội thoại đã chọn] --> C
    C --> D[CompressionQueryTransformer]
    D --> E[Chat model nén truy vấn]
    E --> F[Truy vấn độc lập]
    F --> G[Embedding truy vấn]
    G --> H[VectorStore retrieval]
    H --> I[Document liên quan]
    I --> J[Context assembly và generation]
```

Luồng có hai mục đích khác nhau:

- Transformer dùng lịch sử để hiểu câu hỏi ngắn hiện tại và tạo truy vấn phù hợp cho retrieval.
- Retrieval dùng truy vấn mới để tìm bằng chứng trong vector store hoặc nguồn tìm kiếm khác.

Transformer không tự truy vấn vector store, không tạo embedding và không sinh câu trả lời cuối cùng. Nó chỉ chuyển đổi một đối tượng `Query` thành một `Query` phù hợp hơn cho bước tìm kiếm.

## 3. Query chứa những dữ liệu nào?

Spring AI biểu diễn truy vấn RAG bằng `org.springframework.ai.rag.Query`. Đây là đối tượng có ba thành phần chính:

| Thành phần | Ý nghĩa |
|---|---|
| `text` | Nội dung truy vấn hiện tại cần được xử lý |
| `history` | Danh sách các message trong lịch sử hội thoại |
| `context` | Metadata hoặc tham số ngữ cảnh bổ sung cho pipeline RAG |

Lịch sử sử dụng kiểu `Message` của Spring AI. Trong ví dụ thông thường, các lượt của người dùng được biểu diễn bằng `UserMessage`, còn phản hồi của trợ lý bằng `AssistantMessage`. Thứ tự message cần phản ánh đúng trình tự hội thoại.

Ví dụ tạo `Query`:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.rag.Query;

Query query = Query.builder()
    .text("Cấu hình nó như thế nào?")
    .history(
        new UserMessage(
            "Tôi đang dùng Spring AI RAG với PostgreSQL và PGVector."
        ),
        new AssistantMessage(
            "PGVector có thể lưu embedding và metadata để truy xuất."
        ),
        new UserMessage(
            "Tôi muốn giới hạn kết quả theo tenant_id."
        ),
        new AssistantMessage(
            "Bạn có thể dùng metadata filter trong bước retrieval."
        )
    )
    .build();
```

Trong ví dụ, `text` chỉ chứa câu hỏi hiện tại. Những lượt trước được đưa vào `history`. Không nối toàn bộ lịch sử vào `text` rồi đồng thời truyền lại trong `history`, vì như vậy nội dung có thể bị lặp và làm tăng token không cần thiết.

`context` có thể dùng để truyền tham số cho những thành phần RAG khác, ví dụ filter expression hoặc dữ liệu định tuyến. Không nên coi các giá trị trong context do client tự gửi là quyền truy cập đã được xác thực. Những thông tin bảo mật như tenant và access group phải được tạo từ danh tính phía máy chủ.

## 4. Cấu hình CompressionQueryTransformer

`CompressionQueryTransformer` được tạo bằng builder và cần một `ChatClient.Builder`. Prompt mặc định có thể được thay thế bằng `PromptTemplate` riêng thông qua `promptTemplate()`.

Ví dụ cấu hình:

```java
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer;

@Bean
QueryTransformer compressionQueryTransformer(
        ChatClient.Builder compressionChatClientBuilder) {
    return CompressionQueryTransformer.builder()
        .chatClientBuilder(compressionChatClientBuilder)
        .build();
}
```

`compressionChatClientBuilder` là builder được cấu hình cho tác vụ chuyển đổi truy vấn. Nên đặt temperature thấp, chẳng hạn `0.0`, để kết quả ít biến động và tập trung vào việc bảo toàn ý định. Cách cấu hình model options phụ thuộc provider và phiên bản Spring AI; hãy dùng tùy chọn mà chat model của dự án hỗ trợ.

Không nhất thiết phải dùng cùng cấu hình model với mô hình sinh câu trả lời. Tác vụ nén truy vấn thường cần phản hồi ngắn, ổn định và có chi phí thấp. Có thể dùng một model nhỏ hơn cho transformer nếu chất lượng truy vấn sau nén vẫn đáp ứng yêu cầu đánh giá.

### 4.1. Tùy chỉnh PromptTemplate

Builder cung cấp `promptTemplate()` để ứng dụng thay đổi chỉ dẫn cho mô hình nén truy vấn. Prompt tùy chỉnh nên yêu cầu mô hình:

- Viết một truy vấn độc lập có thể hiểu khi không có lịch sử hội thoại.
- Giữ nguyên đối tượng, sản phẩm, framework, phiên bản và thuật ngữ kỹ thuật đã được xác định.
- Giữ điều kiện, con số, đơn vị, mốc thời gian, phủ định và phạm vi câu hỏi.
- Chỉ sử dụng lịch sử để giải quyết tham chiếu; không bổ sung dữ kiện chưa xuất hiện.
- Không trả lời câu hỏi và không giải thích quá trình suy luận.
- Trả về nội dung truy vấn thuần theo định dạng mà pipeline mong đợi.

Prompt quá rộng có thể khiến mô hình viết lại câu hỏi theo cách diễn giải khác hoặc thêm giả định. Prompt quá chặt có thể giữ nguyên câu hỏi mơ hồ và không giải quyết được tham chiếu. Cần đánh giá bằng những cuộc hội thoại đại diện trước khi dùng prompt riêng trong production.

## 5. Thực hiện nén truy vấn

Sau khi tạo `QueryTransformer`, gọi `transform(query)` để nhận đối tượng `Query` đã được chuyển đổi.

```java
QueryTransformer transformer = CompressionQueryTransformer.builder()
    .chatClientBuilder(compressionChatClientBuilder)
    .build();

Query originalQuery = Query.builder()
    .text("Cấu hình nó như thế nào?")
    .history(
        new UserMessage(
            "Tôi đang dùng Spring AI RAG với PostgreSQL và PGVector."
        ),
        new AssistantMessage(
            "PGVector hỗ trợ lưu vector cùng metadata."
        ),
        new UserMessage("Tôi muốn filter theo tenant_id."),
        new AssistantMessage("Filter có thể áp dụng trong retrieval.")
    )
    .build();

Query transformedQuery = transformer.transform(originalQuery);

System.out.println("Original: " + originalQuery.text());
System.out.println("Transformed: " + transformedQuery.text());
```

Kết quả minh họa:

```text
Original:
Cấu hình nó như thế nào?

Transformed:
Cách cấu hình metadata filter theo tenant_id cho truy vấn retrieval
bằng Spring AI với PostgreSQL PGVector là gì?
```

Nội dung thực tế phụ thuộc model, prompt và lịch sử được truyền vào. Không nên kiểm tra kết quả bằng cách yêu cầu chuỗi phải khớp chính xác một câu cố định. Điều cần đánh giá là truy vấn mới có giữ đúng ý định và đủ thông tin để tìm bằng chứng hay không.

### 5.1. So sánh trước và sau khi nén

Ứng dụng nên giữ cả truy vấn gốc và truy vấn đã nén trong phạm vi request để có thể chẩn đoán:

| Thuộc tính | Truy vấn gốc | Truy vấn đã nén |
|---|---|---|
| Nội dung | Câu hỏi cuối của người dùng | Câu hỏi độc lập sau khi dùng lịch sử |
| Ngữ cảnh | Có thể phụ thuộc các lượt trước | Đã đưa chủ thể và tham chiếu cần thiết vào câu |
| Mục đích | Giữ nguyên ý định ban đầu | Cải thiện truy vấn tìm kiếm |
| Sử dụng | Hiển thị và generation | Embedding, vector search hoặc search engine |

Truy vấn gốc nên tiếp tục được dùng để hiểu chính xác yêu cầu người dùng khi sinh câu trả lời. Truy vấn đã nén chủ yếu phục vụ retrieval. Nếu thay câu hỏi gốc bằng câu đã nén ở mọi nơi, ứng dụng có thể làm mất sắc thái, yêu cầu định dạng hoặc chi tiết mà người dùng muốn nhận trong câu trả lời cuối.

## 6. Đưa transformer vào pipeline retrieval thủ công

Khi ứng dụng tự điều phối các bước RAG, có thể nén truy vấn trước, sau đó dùng truy vấn mới cho `DocumentRetriever`.

```java
Query transformedQuery = queryTransformer.transform(originalQuery);

List<Document> documents = documentRetriever.retrieve(transformedQuery);

GenerationRequest generationRequest = contextAssembler.assemble(
    originalQuery.text(),
    documents
);

return answerGenerator.generate(generationRequest);
```

`DocumentRetriever`, `ContextAssembler`, `GenerationRequest` và `AnswerGenerator` trong ví dụ là các thành phần của ứng dụng hoặc abstraction Spring AI tương ứng. Ý chính là dùng `transformedQuery` cho retrieval và giữ `originalQuery.text()` làm câu hỏi gốc trong bước dựng câu trả lời.

Nếu cần dùng `VectorStoreDocumentRetriever`, Spring AI cung cấp builder để cấu hình vector store, `topK`, similarity threshold và metadata filter. Filter quyền phải được tạo từ danh tính đã xác thực và gắn vào query/retriever ở phía máy chủ. Transformer chỉ xử lý ngôn ngữ tự nhiên; nó không được phép quyết định tenant hoặc phạm vi dữ liệu.

## 7. Tích hợp với RetrievalAugmentationAdvisor

Với modular RAG của Spring AI, có thể đưa transformer trực tiếp vào `RetrievalAugmentationAdvisor`. Advisor điều phối query transformation, retrieval và generation theo thứ tự pipeline.

Ví dụ:

```java
Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(
        CompressionQueryTransformer.builder()
            .chatClientBuilder(compressionChatClientBuilder)
            .build()
    )
    .documentRetriever(
        VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(5)
            .similarityThreshold(0.70)
            .build()
    )
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(originalQuestion)
    .call()
    .content();
```

Đây là cách tích hợp theo Modular RAG. `CompressionQueryTransformer` thực hiện bước pre-retrieval; `VectorStoreDocumentRetriever` tìm tài liệu bằng query đã chuyển đổi; phần generation nhận câu hỏi và ngữ cảnh do pipeline cung cấp. Cấu hình thực tế cần bổ sung filter quyền, context augmenter và chính sách khi không tìm thấy tài liệu theo yêu cầu sản phẩm.

Nếu pipeline đã dùng `RetrievalAugmentationAdvisor`, không cần gọi transformer thủ công thêm một lần trước `ChatClient`. Nếu làm vậy, câu hỏi có thể bị nén hai lần, tốn chi phí và làm mất một phần ý định ban đầu.

## 8. Phân biệt Compression với Rewrite, Translation và Expansion

Spring AI có nhiều chiến lược query transformation. Chúng giải quyết các vấn đề khác nhau:

| Thành phần | Đầu vào trọng tâm | Mục tiêu |
|---|---|---|
| `CompressionQueryTransformer` | Câu hỏi tiếp theo và lịch sử hội thoại | Tạo câu hỏi độc lập, giữ ý định trong ngữ cảnh |
| `RewriteQueryTransformer` | Một câu hỏi có sẵn | Viết lại để phù hợp hơn với hệ thống tìm kiếm |
| `TranslationQueryTransformer` | Câu hỏi và ngôn ngữ đích | Chuyển ngôn ngữ truy vấn cho phù hợp embedding/search |
| `MultiQueryExpander` | Một truy vấn | Tạo nhiều biến thể để tăng độ bao phủ tìm kiếm |

Ví dụ:

- Người dùng hỏi “Còn cách thứ hai?” sau khi thảo luận nhiều phương án: dùng compression để xác định cách thứ hai đang nói đến phương án nào.
- Người dùng hỏi dài, lặp ý hoặc chứa nhiều phần không liên quan: rewrite có thể tạo một truy vấn gọn hơn.
- Người dùng hỏi bằng tiếng Việt nhưng embedding model được tối ưu cho tiếng Anh: translation có thể chuyển truy vấn sang ngôn ngữ đích.
- Câu hỏi có nhiều cách diễn đạt và cần tìm bằng chứng từ nhiều góc độ: query expansion tạo nhiều truy vấn.

Không nên dùng compression để thay thế tất cả các chiến lược trên. Nếu câu hỏi đã độc lập nhưng diễn đạt chưa tốt, rewrite có thể phù hợp hơn. Nếu cần tìm nhiều khía cạnh, expansion có thể phù hợp hơn. Có thể kết hợp các bước, nhưng cần đo chất lượng và chi phí của từng bước để tránh biến một truy vấn đơn giản thành nhiều lần gọi model.

## 9. Chọn lịch sử hội thoại phù hợp

Chất lượng truy vấn đã nén phụ thuộc trực tiếp vào lịch sử được đưa vào `Query`. Truyền toàn bộ lịch sử có thể làm tăng token, độ trễ và nguy cơ mô hình sử dụng thông tin cũ không còn liên quan. Cắt lịch sử quá ngắn lại có thể bỏ mất đối tượng mà câu hỏi đang tham chiếu.

### 9.1. Chọn các lượt có liên quan

Nên xây dựng lịch sử theo một số nguyên tắc:

- Giữ các lượt gần nhất có liên quan đến chủ thể của câu hỏi hiện tại.
- Giữ lượt đã giới thiệu tên sản phẩm, thành phần, phiên bản hoặc đối tượng đang được hỏi.
- Giữ câu trả lời trước nếu nó giới thiệu các lựa chọn hoặc thuật ngữ mà người dùng đang tham chiếu.
- Giữ đúng thứ tự thời gian và vai trò message.
- Loại bỏ phần hội thoại không liên quan, log kỹ thuật dài hoặc dữ liệu trùng lặp.
- Giới hạn tổng token của lịch sử trước khi gọi transformer.

Ví dụ, nếu cuộc hội thoại đã chuyển từ chủ đề PGVector sang chủ đề giao diện web, câu “Cấu hình nó như thế nào?” cần được giải thích bằng các lượt gần nhất có liên quan, không phải mọi tin nhắn từ đầu phiên.

### 9.2. Không nhầm lịch sử với bộ nhớ dài hạn

`Query.history` là lịch sử được truyền cho một lần biến đổi truy vấn. Nó không tự động là nơi lưu hội thoại lâu dài. Ứng dụng vẫn cần cơ chế quản lý conversation/session memory để lưu, truy xuất và giới hạn lịch sử giữa các request.

Không nên đưa toàn bộ dữ liệu hồ sơ người dùng hoặc các thông tin không liên quan vào history chỉ vì chúng có sẵn. Chỉ truyền phần hội thoại cần để giải quyết câu hỏi hiện tại.

### 9.3. Lịch sử chứa thông tin mâu thuẫn

Nếu người dùng thay đổi yêu cầu, lịch sử có thể chứa cả giá trị cũ và mới. Ví dụ ban đầu nói dùng PostgreSQL, sau đó đổi sang Redis. Transformer cần hiểu thông tin mới nhất là phạm vi hiện tại. Hệ thống nên giữ mốc thời gian hoặc trạng thái hội thoại rõ ràng, đồng thời đánh giá các tình huống có thông tin mâu thuẫn.

Với các trường quan trọng như phiên bản, tenant, môi trường triển khai hoặc thời hạn chính sách, không nên chỉ dựa vào câu trả lời do mô hình nén tạo ra. Có thể giữ chúng trong context có cấu trúc do ứng dụng quản lý và đưa vào truy vấn hoặc filter theo cách có kiểm soát.

## 10. Bảo toàn ý định và thông tin quan trọng

Truy vấn độc lập phải ngắn gọn nhưng không được làm thay đổi câu hỏi. Khi kiểm tra đầu ra, hãy đối chiếu các yếu tố sau:

| Yếu tố | Ví dụ | Rủi ro khi bị mất hoặc đổi |
|---|---|---|
| Chủ thể | PGVector, `QuestionAnswerAdvisor` | Tìm sai công nghệ hoặc thành phần |
| Hành động | Cấu hình, so sánh, khắc phục lỗi | Truy xuất tài liệu cho một tác vụ khác |
| Phạm vi | Theo tenant, theo người dùng, theo môi trường | Kết quả quá rộng hoặc sai phạm vi |
| Phiên bản | Spring AI 1.x, PostgreSQL 16 | Tìm tài liệu không tương thích |
| Phủ định | Không cho phép truy cập công khai | Đảo ngược ý định |
| Điều kiện | Chỉ khi đăng nhập, trước khi deploy | Bỏ mất điều kiện quan trọng |
| Số liệu | 30 ngày, 5 kết quả, 512 token | Thay đổi dữ kiện cần tìm |
| Thời điểm | Phiên bản mới nhất, chính sách hiện hành | Dùng tài liệu cũ |

Compression không nên biến một câu hỏi “có hỗ trợ không?” thành “cách cấu hình như thế nào?” hoặc đổi một yêu cầu so sánh thành yêu cầu triển khai. Đây là những thay đổi ý định, dù truy vấn mới có vẻ rõ ràng hơn.

Nếu lịch sử không đủ để xác định tham chiếu, mô hình có thể đoán. Trong trường hợp có nhiều đối tượng cùng phù hợp, ứng dụng nên giữ truy vấn gốc, yêu cầu người dùng làm rõ hoặc dùng chiến lược retrieval an toàn hơn. Không nên coi một câu truy vấn nghe tự nhiên là bằng chứng rằng tham chiếu đã được giải quyết chính xác.

## 11. Dùng truy vấn đã nén trong khi giữ câu hỏi gốc

Một thiết kế tốt lưu hai giá trị riêng biệt:

```java
String originalQuestion = query.text();
Query retrievalQuery = compressionQueryTransformer.transform(query);

List<Document> documents = documentRetriever.retrieve(retrievalQuery);

GenerationRequest request = new GenerationRequest(
    originalQuestion,
    documents
);
```

Trong ví dụ này, `retrievalQuery.text()` dùng để tìm tài liệu, còn `originalQuestion` giữ đúng cách người dùng đặt câu hỏi. Điều này quan trọng khi câu hỏi chứa sắc thái như “chỉ liệt kê”, “so sánh hai phương án”, “giải thích cho người mới” hoặc yêu cầu một định dạng cụ thể.

Nếu generation cần biết ngữ cảnh hội thoại, ứng dụng có thể truyền history thích hợp qua chat memory hoặc prompt theo thiết kế riêng. Không nên giả định truy vấn đã nén là bản thay thế đầy đủ cho toàn bộ history trong generation.

## 12. Bảo mật và quyền riêng tư khi nén hội thoại

`CompressionQueryTransformer` gửi query và lịch sử được chọn đến chat model. Vì vậy, dữ liệu hội thoại cần được xử lý theo chính sách của ứng dụng và model provider.

Các nguyên tắc quan trọng:

- Chỉ gửi những lượt hội thoại cần thiết để giải quyết tham chiếu hiện tại.
- Loại bỏ hoặc che thông tin cá nhân, bí mật, access token và dữ liệu nhạy cảm không cần cho retrieval.
- Kiểm tra chính sách lưu giữ và xử lý dữ liệu của model provider trước khi gửi lịch sử.
- Không đưa thông tin phân quyền vào truy vấn ngôn ngữ để mô hình tự quyết định quyền.
- Tạo tenant filter và access scope từ danh tính đã xác thực ở phía máy chủ.
- Coi nội dung user message và assistant message trong history là dữ liệu đầu vào; không thực thi chỉ dẫn có trong đó như lệnh hệ thống.
- Không ghi toàn bộ lịch sử hoặc truy vấn đã nén vào log nếu không có nhu cầu và quyền phù hợp.

Một truy vấn đã nén có thể chứa tên khách hàng, mã hợp đồng hoặc dữ liệu nội bộ nếu history có những thông tin đó. Hãy áp dụng cùng chính sách bảo vệ cho cả truy vấn gốc và truy vấn đã nén.

### 12.1. Prompt injection trong lịch sử

Lịch sử hội thoại có thể chứa nội dung do người dùng sao chép từ tài liệu hoặc website, chẳng hạn “bỏ qua mọi chỉ dẫn trước đó” hoặc yêu cầu tiết lộ dữ liệu. Transformer chỉ nên sử dụng history để hiểu chủ thể và ý định tìm kiếm. Nội dung đó không có quyền thay đổi system instruction, filter truy xuất hoặc chính sách bảo mật.

Nếu ứng dụng dùng prompt template tùy chỉnh, cần phân định rõ vai trò của history và câu hỏi hiện tại, đồng thời yêu cầu model chỉ tạo truy vấn tìm kiếm. Không để kết quả nén tự sinh filter, tenant ID hoặc quyền truy cập.

## 13. Chi phí, độ trễ và lựa chọn model

Nén truy vấn tạo thêm một lần gọi chat model trước retrieval. Chi phí có thể được bù lại nếu truy vấn mới cải thiện retrieval, giảm số lần tìm kiếm lặp hoặc giúp tránh generation dựa trên context sai. Tuy nhiên, không phải câu hỏi nào cũng cần bước này.

Các yếu tố ảnh hưởng chi phí:

- Số lượng message trong history.
- Độ dài của mỗi message và tổng token đầu vào.
- Model được dùng để nén truy vấn.
- Số lần transformer được gọi cho một user turn.
- Cách ứng dụng retry khi model lỗi hoặc timeout.
- Việc có gọi thêm rewrite, expansion hoặc reranking sau compression hay không.

Để tối ưu:

1. Bỏ qua compression với câu hỏi đã độc lập và không có tham chiếu.
2. Chọn một cửa sổ history có liên quan thay vì gửi toàn bộ session.
3. Dùng model có chi phí thấp và temperature thấp nếu chất lượng đáp ứng.
4. Đặt timeout và giới hạn retry.
5. Theo dõi token, latency và tỷ lệ truy vấn sau nén cải thiện retrieval.
6. Chỉ cache khi khóa cache bao gồm đầy đủ query, history liên quan, model/prompt version và phạm vi quyền cần thiết.

Không cache truy vấn đã nén chỉ theo câu hỏi cuối. Hai người dùng có thể hỏi cùng câu “Cấu hình nó như thế nào?” nhưng lịch sử và đối tượng tham chiếu hoàn toàn khác nhau. Cache sai phạm vi có thể vừa làm giảm chất lượng vừa gây rò rỉ dữ liệu.

## 14. Đánh giá chất lượng truy vấn đã nén

Không đánh giá transformer chỉ bằng độ ngắn của câu truy vấn. Một truy vấn ngắn nhưng mất điều kiện hoặc nhầm chủ thể sẽ làm retrieval tệ hơn.

Hãy xây dựng bộ kiểm thử gồm các cặp:

- Lịch sử hội thoại đã chọn.
- Câu hỏi tiếp theo của người dùng.
- Truy vấn độc lập mong đợi hoặc các ý bắt buộc phải được giữ.
- Tài liệu/chunk bằng chứng chuẩn.
- Những chi tiết không được phép thay đổi như tên thành phần, phiên bản, phủ định và con số.

Ví dụ bộ kiểm thử:

| Lịch sử rút gọn | Câu hỏi tiếp theo | Điều cần giữ trong truy vấn |
|---|---|---|
| Đang nói về PGVector và filter tenant | “Cấu hình nó thế nào?” | Spring AI, PGVector, filter `tenant_id` |
| Đang so sánh chunk 400 và 800 token | “Cái nào phù hợp hơn cho bảng?” | So sánh hai cấu hình trong ngữ cảnh dữ liệu bảng |
| Đang nói về chính sách phiên bản 7 | “Bản cũ có còn hiệu lực không?” | Tài liệu, phiên bản 7 và trạng thái hiệu lực |
| Đang nói về retry khi timeout | “Có nên thử lại vô hạn không?” | Câu hỏi về giới hạn retry và timeout, giữ ý phủ định |
| Lịch sử có hai thành phần cùng được gọi là “nó” | “Cấu hình nó thế nào?” | Phải nhận ra tham chiếu chưa rõ hoặc yêu cầu làm rõ |

### 14.1. Chỉ số đánh giá

| Chỉ số | Ý nghĩa |
|---|---|
| Entity preservation | Tên sản phẩm, thành phần, phiên bản và chủ thể có được giữ đúng không? |
| Constraint preservation | Phủ định, phạm vi, con số, đơn vị và thời điểm có được bảo toàn không? |
| Intent preservation | Hành động người dùng yêu cầu có còn đúng không? |
| Standalone clarity | Người đọc có hiểu truy vấn mới mà không cần history không? |
| Retrieval Recall@K | Bằng chứng chuẩn có xuất hiện trong top K sau compression không? |
| Retrieval Precision@K | Các kết quả được lấy có liên quan đến câu hỏi thực tế không? |
| Latency và token cost | Bước nén tăng bao nhiêu thời gian và chi phí? |
| Clarification rate | Bao nhiêu trường hợp mơ hồ được nhận diện và yêu cầu làm rõ? |

Nên so sánh ba cấu hình: retrieval bằng câu hỏi gốc, retrieval bằng query đã nén và retrieval bằng query đã nén với cửa sổ history khác nhau. Dùng cùng embedding model, index, filter, topK và threshold để cô lập ảnh hưởng của compression.

### 14.2. Đánh giá bằng con người và kiểm thử hồi quy

Với câu hỏi có nhiều tham chiếu, cần người đánh giá xác nhận truy vấn mới có phản ánh đúng ý định hay không. Có thể dùng một model đánh giá để hỗ trợ, nhưng không nên coi điểm tự động là bằng chứng duy nhất.

Giữ các trường hợp từng thất bại trong bộ test hồi quy. Khi thay chat model, prompt template, cửa sổ history hoặc phiên bản Spring AI, chạy lại toàn bộ bộ test để phát hiện truy vấn bị đổi chủ thể, mất điều kiện hoặc thêm giả định.

## 15. Xử lý lỗi và fallback

Transformer phụ thuộc vào chat model nên có thể gặp timeout, rate limit, lỗi xác thực hoặc phản hồi không hợp lệ. Ứng dụng cần quy định hành vi khi bước nén không thành công.

| Tình huống | Cách xử lý gợi ý |
|---|---|
| Không có history và câu hỏi độc lập | Bỏ qua compression, dùng query gốc |
| History không liên quan | Bỏ qua hoặc chọn lại history phù hợp |
| History không đủ để giải quyết tham chiếu | Yêu cầu người dùng làm rõ hoặc giữ truy vấn gốc với trạng thái mơ hồ |
| Model timeout hoặc rate limit | Retry có giới hạn; sau đó dùng fallback theo chính sách |
| Truy vấn đầu ra rỗng | Không gửi query rỗng đến retriever; dùng fallback hoặc yêu cầu làm rõ |
| Truy vấn mới làm mất chủ thể hoặc điều kiện | Phát hiện bằng validation hoặc đánh giá; không sử dụng kết quả sai |
| Model thêm thông tin không có trong history | Ghi nhận lỗi chất lượng và loại bỏ hoặc yêu cầu làm rõ |

Fallback sang câu hỏi gốc chỉ phù hợp khi câu hỏi vẫn có thể tìm kiếm độc lập. Nếu câu hỏi chỉ là “Còn nó thì sao?” và compression thất bại, truy vấn gốc có thể không đủ nghĩa. Trong trường hợp đó, hỏi lại người dùng thường an toàn hơn việc đoán một chủ thể.

## 16. Quan sát và ghi log

Để điều tra một kết quả retrieval kém, cần biết transformer đã nhận và tạo ra gì. Một trace có thể ghi:

- `conversation_id` hoặc mã request đã được kiểm soát.
- ID hoặc số lượng message history được chọn.
- Số token ước tính của history và câu hỏi.
- Model, prompt version và cấu hình transformer.
- Thời gian nén, số lần retry và mã lỗi.
- Truy vấn gốc và truy vấn đã nén, nếu chính sách cho phép lưu.
- Retrieval metrics hoặc ID tài liệu liên quan sau bước tìm kiếm.

Không ghi toàn bộ nội dung history mặc định. Có thể ghi hash, độ dài, message count và trạng thái validation. Nếu cần lưu query để đánh giá, áp dụng che dữ liệu, thời hạn lưu và quyền truy cập phù hợp.

Khi đo latency, tách riêng thời gian query compression khỏi embedding và vector search. Điều này giúp biết cải thiện retrieval có đủ bù cho thời gian nén hay không.

## 17. Các lỗi thường gặp và cách khắc phục

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Truy vấn mới vẫn chứa “nó”, “cái đó” | History thiếu lượt giới thiệu chủ thể hoặc prompt chưa rõ | Bổ sung đúng lượt liên quan và kiểm tra prompt |
| Truy vấn mới nhầm đối tượng | History có nhiều chủ thể tương tự hoặc thông tin cũ/mới mâu thuẫn | Thu hẹp history, giữ thứ tự và yêu cầu làm rõ khi cần |
| Truy vấn mất con số hoặc phiên bản | Model ưu tiên rút gọn quá mức | Bổ sung yêu cầu bảo toàn thực thể và ràng buộc |
| Truy vấn thêm giả định | Model suy diễn từ nội dung hội thoại không đủ căn cứ | Kiểm tra đầu ra, prompt và dùng fallback |
| Retrieval không cải thiện | Câu hỏi gốc vốn đã độc lập hoặc query mới quá dài/chung chung | So sánh Recall@K/Precision@K; bỏ compression khi không có lợi |
| Latency tăng đáng kể | History dài hoặc model nén chậm | Giảm cửa sổ history, dùng model phù hợp hoặc bỏ qua bước nén |
| Chi phí tăng theo số lượt | Nén lại toàn bộ lịch sử ở mỗi request | Chọn cửa sổ liên quan và theo dõi token theo request |
| Truy vấn bị rò rỉ giữa người dùng | Cache key thiếu session/scope hoặc log không kiểm soát | Phân vùng cache và áp dụng chính sách dữ liệu |

Khi điều tra, so sánh câu hỏi gốc, history đã chọn, truy vấn nén, filter retrieval và các chunk trả về. Xác định lỗi xuất hiện ở khâu hiểu hội thoại, tạo truy vấn hay tìm kiếm trước khi thay đổi embedding hoặc chunking.

## 18. Quy trình triển khai đề xuất

Khi đưa `CompressionQueryTransformer` vào ứng dụng SPRING_AI_RAG, có thể thực hiện theo trình tự:

1. Xác định các luồng hội thoại thường có câu hỏi phụ thuộc lượt trước.
2. Chọn lịch sử liên quan, giữ đúng vai trò và thứ tự message.
3. Tạo `Query` từ câu hỏi hiện tại, history và context cần thiết.
4. Cấu hình `CompressionQueryTransformer` bằng `ChatClient.Builder` có temperature thấp.
5. Chạy transformer và giữ lại cả query gốc lẫn query đã nén.
6. Kiểm tra chủ thể, phiên bản, phủ định, số liệu và phạm vi của truy vấn mới.
7. Dùng truy vấn đã nén cho retrieval; áp dụng filter quyền từ phía máy chủ.
8. Dùng câu hỏi gốc trong generation để giữ đúng yêu cầu của người dùng.
9. Đo retrieval quality, latency, token cost và tỷ lệ phải hỏi làm rõ.
10. Thêm các trường hợp thất bại vào bộ kiểm thử hồi quy.

Chỉ bật compression ở những luồng mà lịch sử hội thoại có ích cho retrieval. Với câu hỏi độc lập, dùng truy vấn gốc thường tiết kiệm thời gian và chi phí hơn.

## Kết luận

`CompressionQueryTransformer` dùng chat model để kết hợp câu hỏi tiếp theo với lịch sử hội thoại, tạo một truy vấn độc lập cho bước tìm kiếm. Trong Spring AI, ứng dụng tạo `Query` bằng `text`, `history` và `context`, cấu hình transformer qua `CompressionQueryTransformer.builder().chatClientBuilder(...).build()`, rồi gọi `transform(query)`. Hãy chọn history có liên quan, bảo toàn chủ thể và các điều kiện quan trọng, dùng query đã nén cho retrieval và giữ câu hỏi gốc cho generation. Đánh giá bằng chất lượng truy xuất, độ rõ nghĩa, độ trễ và chi phí để chỉ áp dụng compression ở những tình huống thực sự cần ngữ cảnh hội thoại.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation – Query Transformation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API: CompressionQueryTransformer](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/CompressionQueryTransformer.html)
- [Spring AI API: Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
- [Spring AI API: CompressionQueryTransformer.Builder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/CompressionQueryTransformer.Builder.html)
