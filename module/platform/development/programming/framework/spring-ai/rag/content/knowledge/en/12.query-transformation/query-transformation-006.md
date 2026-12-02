# Tùy chỉnh prompt của transformer và kiểm soát đầu ra

Trong RAG, câu hỏi người dùng thường chưa phải dạng tốt nhất để tìm kiếm. Người dùng có thể hỏi tiếp bằng đại từ như “còn giới hạn của nó?”, viết câu dài có nhiều ý phụ hoặc đặt câu hỏi bằng ngôn ngữ khác với ngôn ngữ của kho tài liệu. Query transformation xử lý câu hỏi trước bước truy xuất để vector store nhận được một truy vấn rõ ràng và phù hợp hơn.

Spring AI cung cấp `QueryTransformer` cùng các triển khai như `RewriteQueryTransformer`, `CompressionQueryTransformer` và `TranslationQueryTransformer`. Mỗi transformer cho phép truyền một `PromptTemplate` riêng qua `.promptTemplate(...)`. Khi tùy chỉnh, cần giữ đúng placeholder mà implementation yêu cầu và quy định rõ dạng đầu ra. Các transformer tích hợp này lấy phần text do chat model trả về rồi dùng nó làm nội dung query mới; chúng không tự chuyển một JSON tùy ý thành đối tượng truy vấn có cấu trúc.

## 1. Query transformation nằm ở đâu trong RAG?

Query transformation thuộc giai đoạn *pre-retrieval*. Nó nhận `Query` ban đầu, tạo một cách diễn đạt khác phù hợp hơn với mục tiêu tìm kiếm, sau đó chuyển `Query` đã biến đổi đến `DocumentRetriever` hoặc vector store.

```mermaid
flowchart LR
    A[Câu hỏi người dùng] --> B[Query]
    B --> C[QueryTransformer]
    C --> D[Query đã biến đổi]
    D --> E[DocumentRetriever]
    E --> F[Document liên quan]
    F --> G[Context và câu trả lời]
```

Một transformer tốt cải thiện cách diễn đạt mà vẫn giữ nguyên ý định, thực thể, điều kiện và giới hạn của câu hỏi. Nếu transformer tự thêm tên sản phẩm, số phiên bản hoặc điều kiện không có trong câu hỏi/lịch sử, truy xuất có thể tìm nhầm tài liệu dù câu truy vấn mới trông rất tự nhiên.

`QueryTransformer` nhận một `Query` và trả về một `Query`. `Query` có các trường chính:

| Trường | Ý nghĩa |
|---|---|
| `text` | Nội dung truy vấn hiện tại |
| `history` | Các message hội thoại liên quan, dùng khi cần hiểu câu hỏi tiếp nối |
| `context` | Metadata hoặc ngữ cảnh bổ sung của truy vấn |

Các transformer tích hợp cập nhật `text` trên một bản `Query` được mutate, vì vậy `history` và `context` của truy vấn được giữ lại. Điều này hữu ích khi các bước sau vẫn cần biết hội thoại hoặc metadata ban đầu.

## 2. Ba transformer tích hợp và placeholder tương ứng

Mỗi transformer có mục tiêu khác nhau và một tập placeholder bắt buộc riêng. Đây là phần cần kiểm tra đầu tiên khi thay prompt mặc định.

| Transformer | Mục tiêu | Placeholder bắt buộc |
|---|---|---|
| `RewriteQueryTransformer` | Viết lại câu hỏi để tìm kiếm tốt hơn | `{target}`, `{query}` |
| `CompressionQueryTransformer` | Kết hợp lịch sử và câu hỏi tiếp nối thành truy vấn độc lập | `{history}`, `{query}` |
| `TranslationQueryTransformer` | Dịch truy vấn sang ngôn ngữ mục tiêu của embedding/search | `{targetLanguage}`, `{query}` |

Tên placeholder phân biệt chữ hoa và chữ thường. Ví dụ `targetLanguage` không tương đương `target_language`; `history` không tương đương `conversation_history`. Khi thiếu placeholder bắt buộc, transformer sẽ báo lỗi lúc khởi tạo do kiểm tra template bằng `PromptAssert`.

Các template mặc định và placeholder nêu trong bài tương ứng với API Spring AI 2.1.0. Hãy đối chiếu Javadoc và source của đúng release đang dùng khi nâng cấp, đặc biệt nếu dự án đang ở một dòng phiên bản cũ.

## 3. Tùy chỉnh RewriteQueryTransformer

`RewriteQueryTransformer` phù hợp khi câu hỏi dài, mơ hồ hoặc chứa nhiều phần không cần thiết cho tìm kiếm. Transformer mặc định yêu cầu `{target}` để biết hệ thống đích, ví dụ vector store hoặc web search, và `{query}` để nhận câu hỏi ban đầu.

Ví dụ custom template:

```java
PromptTemplate rewritePrompt = PromptTemplate.builder()
    .template("""
        Bạn là bộ chuẩn hóa truy vấn cho hệ thống tìm kiếm: {target}.

        Hãy viết lại truy vấn bên dưới để hệ thống tìm kiếm có thể tìm
        đúng tài liệu liên quan.

        Quy tắc:
        - Giữ nguyên ý định và phạm vi câu hỏi.
        - Giữ chính xác tên sản phẩm, tên class, mã lỗi, ID, phiên bản,
          thuật ngữ kỹ thuật và chuỗi được đặt trong dấu nháy.
        - Loại bỏ lời chào, phần xã giao và nội dung không giúp tìm kiếm.
        - Không tự thêm dữ kiện hoặc giả định không có trong truy vấn.
        - Chỉ xuất một truy vấn độc lập, không giải thích, không đánh số,
          không thêm nhãn như "Truy vấn đã viết lại:".

        Truy vấn gốc:
        {query}

        Truy vấn tìm kiếm:
        """)
    .build();

RewriteQueryTransformer rewriteTransformer = RewriteQueryTransformer.builder()
    .chatClientBuilder(ChatClient.builder(chatModel))
    .targetSearchSystem("Spring AI RAG vector store")
    .promptTemplate(rewritePrompt)
    .build();

Query rewritten = rewriteTransformer.transform(
    new Query("Mình muốn tìm phần nói về lỗi 429 khi gọi embedding API")
);
```

Ví dụ trên định hướng đầu ra thành một truy vấn ngắn, giữ nguyên mã lỗi `429` và chủ đề embedding API. `targetSearchSystem` mô tả hệ thống đích để prompt có ngữ cảnh; nó không tự cấu hình vector store hoặc thay đổi cách tìm kiếm.

Một truy vấn dài như “Mình đang gặp lỗi 429 khi gọi embedding API, cho mình biết tài liệu nói gì về cách xử lý và retry” có thể được viết lại thành “Cách xử lý lỗi HTTP 429 và retry khi gọi embedding API”. Transformer nên bỏ phần xã giao nhưng giữ lại cả lỗi lẫn mục tiêu tìm cách xử lý.

## 4. Tùy chỉnh CompressionQueryTransformer

`CompressionQueryTransformer` giải quyết câu hỏi tiếp nối phụ thuộc vào hội thoại trước. Ví dụ, người dùng hỏi “Embedding model là gì?”, nhận câu trả lời, rồi hỏi “Còn giới hạn kích thước của nó?”. Nếu chỉ gửi câu cuối đến vector store, đại từ “nó” không đủ thông tin để tìm kiếm.

Transformer mặc định dùng `{history}` và `{query}`. `history` được tạo từ các message `USER` và `ASSISTANT` trong `Query.history()`; câu hỏi hiện tại được truyền riêng vào `query`.

```java
PromptTemplate compressionPrompt = PromptTemplate.builder()
    .template("""
        Hãy biến câu hỏi tiếp nối thành một truy vấn tìm kiếm độc lập.

        Sử dụng lịch sử để giải quyết đại từ và tham chiếu còn thiếu.
        Chỉ giữ thông tin cần thiết để tìm bằng chứng trong tài liệu.

        Quy tắc:
        - Giữ nguyên chủ đề, mục tiêu và các điều kiện do người dùng nêu.
        - Chỉ dùng lịch sử để làm rõ tham chiếu; không coi câu trả lời
          trước đó là sự thật nếu người dùng đang yêu cầu kiểm chứng.
        - Không tự thêm chi tiết chưa xuất hiện trong lịch sử hoặc câu hỏi.
        - Chỉ xuất một truy vấn độc lập, không kèm lời giải thích.

        Lịch sử hội thoại:
        {history}

        Câu hỏi tiếp nối:
        {query}

        Truy vấn độc lập:
        """)
    .build();

CompressionQueryTransformer compressionTransformer =
    CompressionQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .promptTemplate(compressionPrompt)
        .build();

Query followUp = Query.builder()
    .text("Còn giới hạn kích thước của nó?")
    .history(
        new UserMessage("Embedding model là gì trong Spring AI?"),
        new AssistantMessage("Embedding model chuyển văn bản thành vector số.")
    )
    .build();

Query standalone = compressionTransformer.transform(followUp);
```

Truy vấn độc lập mong đợi có thể là “Giới hạn kích thước đầu vào của embedding model trong Spring AI”. Transformer không trả lời câu hỏi về giới hạn; nó chỉ làm rõ câu hỏi để bước retrieval tìm tài liệu.

Không nên chạy compression khi không có lịch sử hữu ích. Nếu câu hỏi đã độc lập, việc gọi thêm LLM làm tăng độ trễ và chi phí mà không cải thiện truy xuất. Có thể kiểm tra `query.history().isEmpty()` hoặc dùng một quy tắc xác định để chỉ áp dụng transformer cho câu hỏi tiếp nối.

## 5. Tùy chỉnh TranslationQueryTransformer

`TranslationQueryTransformer` hữu ích khi embedding model hoặc kho tài liệu hoạt động tốt hơn ở một ngôn ngữ cụ thể. Ví dụ, người dùng hỏi bằng tiếng Việt nhưng tài liệu được lập chỉ mục chủ yếu bằng tiếng Anh. Transformer có thể dịch câu hỏi sang tiếng Anh trước khi tìm kiếm.

Placeholder bắt buộc là `{targetLanguage}` và `{query}`:

```java
PromptTemplate translationPrompt = PromptTemplate.builder()
    .template("""
        Translate the search query into {targetLanguage}.

        Preserve the original intent and all technical identifiers.
        Do not translate class names, method names, error codes,
        API paths, product names, version numbers or quoted literals.
        Do not add facts, examples or explanations.
        If the query is already in the target language, keep it unchanged.
        Return only the translated search query.

        Original query:
        {query}

        Translated query:
        """)
    .build();

TranslationQueryTransformer translationTransformer =
    TranslationQueryTransformer.builder()
        .chatClientBuilder(ChatClient.builder(chatModel))
        .targetLanguage("English")
        .promptTemplate(translationPrompt)
        .build();

Query translated = translationTransformer.transform(
    new Query("Làm thế nào xử lý lỗi 429 khi gọi EmbeddingModel?")
);
```

Đầu ra có thể là “How to handle HTTP 429 errors when calling EmbeddingModel?”. Tên `EmbeddingModel` và mã `429` được giữ nguyên để truy vấn không mất những token quan trọng đối với tài liệu kỹ thuật.

Theo hành vi của transformer tích hợp, nếu câu hỏi đã ở ngôn ngữ mục tiêu hoặc không xác định được ngôn ngữ nguồn, truy vấn được giữ nguyên. Không nên coi việc dịch là bắt buộc cho mọi truy vấn đa ngôn ngữ; cần thử nghiệm trên embedding model và corpus thực tế.

## 6. Tách ChatClient dùng để biến đổi khỏi ChatClient RAG chính

Các transformer dùng `ChatClient.Builder` để tạo lời gọi LLM cho bước biến đổi. Nên cấp một builder riêng, không gắn lại chính `RetrievalAugmentationAdvisor` đang sử dụng transformer đó. Nếu lời gọi rewrite lại kích hoạt cùng advisor, pipeline có thể gọi transformer lặp hoặc tạo vòng lặp truy xuất.

```java
ChatClient.Builder queryTransformClientBuilder = ChatClient.builder(chatModel);

RewriteQueryTransformer rewriteTransformer = RewriteQueryTransformer.builder()
    .chatClientBuilder(queryTransformClientBuilder)
    .targetSearchSystem("Spring AI vector store")
    .promptTemplate(rewritePrompt)
    .build();

RetrievalAugmentationAdvisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryTransformers(rewriteTransformer)
    .documentRetriever(VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(5)
        .similarityThreshold(0.70)
        .build())
    .build();
```

Khi gắn `ragAdvisor` vào `ChatClient` phục vụ người dùng, `RetrievalAugmentationAdvisor` chạy transformer ở giai đoạn pre-retrieval rồi đưa query đã biến đổi vào document retriever. Các giá trị `topK` và threshold ở đây chỉ là ví dụ; cần đánh giá bằng tập câu hỏi có bằng chứng chuẩn.

## 7. Kiểm soát đầu ra: yêu cầu một truy vấn thuần văn bản

Các transformer tích hợp gọi chat model và lấy kết quả bằng `.content()`. Sau đó chúng dùng chuỗi này làm `text` của `Query` mới. Vì vậy, hợp đồng đầu ra nên là một truy vấn tìm kiếm thuần văn bản.

| Yêu cầu đầu ra | Nên dùng? | Lý do |
|---|---|---|
| Một truy vấn độc lập | Có | Khớp trực tiếp với `Query.text()` |
| Không có lời dẫn, Markdown hoặc dấu ngoặc bao quanh | Có | Tránh đưa phần trang trí vào vector search |
| Giữ nguyên ID, tên class, mã lỗi và phiên bản | Có | Các token chính xác thường quan trọng với truy vấn kỹ thuật |
| Một JSON object chứa nhiều field | Không dùng trực tiếp với transformer tích hợp | `.content()` sẽ trở thành toàn bộ query text, không tự parse thành cấu trúc |
| Danh sách nhiều truy vấn | Dùng query expansion hoặc logic riêng | `QueryTransformer` trả một `Query`, không trả danh sách |
| Câu trả lời hoàn chỉnh cho người dùng | Không | Đây là bước chuẩn bị retrieval, không phải bước generation |

Prompt nên ghi rõ định dạng đầu ra ở cuối và nhắc lại quy tắc “chỉ xuất truy vấn”. Tránh yêu cầu model giải thích lựa chọn từ khóa hoặc trình bày JSON nếu retriever chỉ cần một chuỗi tìm kiếm.

Ví dụ phần chỉ dẫn ngắn có thể tái sử dụng:

```text
Đầu ra phải tuân theo hợp đồng:
- Chính xác một truy vấn tìm kiếm độc lập.
- Không có tiêu đề, lời dẫn, nhận xét, dấu ngoặc kép hoặc code fence.
- Không trả lời câu hỏi và không đưa ra lời khuyên.
- Không thêm thực thể, số liệu, phiên bản hoặc điều kiện không có căn cứ.
- Giữ nguyên các định danh kỹ thuật và chuỗi chính xác.
```

## 8. Giữ delimiter của PromptTemplate nhất quán

Spring AI mặc định dùng `StTemplateRenderer` với placeholder dạng `{name}`. Nếu prompt chứa JSON literal có nhiều dấu ngoặc nhọn, renderer có thể hiểu nhầm chúng là biểu thức template. Có thể cấu hình delimiter `<` và `>` rồi viết các placeholder thành `<query>`, `<target>` hoặc các tên tương ứng.

```java
PromptTemplate prompt = PromptTemplate.builder()
    .renderer(StTemplateRenderer.builder()
        .startDelimiterToken('<')
        .endDelimiterToken('>')
        .build())
    .template("""
        Rewrite this query for <target>.
        Original query: <query>
        Return one standalone search query only.
        """)
    .build();
```

Đổi delimiter không làm thay đổi tên placeholder bắt buộc. Ví dụ `RewriteQueryTransformer` vẫn cần `target` và `query`; chỉ cách viết thay đổi từ `{target}`/`{query}` sang `<target>`/`<query>`. Không trộn hai kiểu dấu phân cách trong một template nếu renderer không được cấu hình cho điều đó.

## 9. Kiểm tra và làm sạch kết quả sau biến đổi

Spring AI kiểm tra template có đủ placeholder bắt buộc khi khởi tạo transformer. Khi gọi `transform`, nếu model trả về chuỗi rỗng hoặc chỉ có khoảng trắng, các transformer tích hợp ghi cảnh báo và trả lại query đầu vào. Tuy nhiên, một chuỗi không rỗng nhưng chứa lời dẫn, Markdown, JSON hoặc nội dung sai ý định không tự động bị phát hiện.

Ứng dụng nên kiểm tra kết quả ở ranh giới trước retrieval:

- Kiểm tra `text` không rỗng sau khi trim.
- Giới hạn độ dài để phát hiện output bất thường và tránh làm tăng chi phí tìm kiếm.
- Kiểm tra các thực thể bắt buộc như mã lỗi, ID, tên sản phẩm hoặc version vẫn còn nếu chúng có trong truy vấn gốc.
- Phát hiện output có vẻ là lời giải thích, code fence hoặc JSON khi hợp đồng yêu cầu một câu truy vấn thuần.
- Nếu validation thất bại, dùng query gốc hoặc trả trạng thái lỗi theo chính sách ứng dụng; không gửi output chưa hợp lệ đến vector store.
- Ghi metric về tỷ lệ fallback, độ dài trước/sau và lỗi validation, tránh log nội dung nhạy cảm.

Ví dụ một lớp kiểm tra đơn giản sau transformer:

```java
Query transformAndValidate(Query original, QueryTransformer transformer) {
    Query transformed = transformer.transform(original);
    String text = transformed.text() == null ? "" : transformed.text().trim();

    if (text.isEmpty() || text.length() > 1_000) {
        return original;
    }

    if (looksLikeJsonOrMarkdownWrapper(text)) {
        return original;
    }

    if (containsRequiredIdentifiers(original.text(), text)) {
        return transformed.mutate().text(text).build();
    }

    return original;
}
```

`looksLikeJsonOrMarkdownWrapper` và `containsRequiredIdentifiers` là các hàm nghiệp vụ do ứng dụng định nghĩa. Không nên dùng kiểm tra chuỗi chung chung để loại bỏ mọi dấu ngoặc hoặc ký tự đặc biệt; mã nguồn, đường dẫn API và truy vấn có thể chứa các ký tự đó hợp lệ. Ngưỡng 1.000 ký tự chỉ là ví dụ và cần được điều chỉnh theo miền dữ liệu.

Nếu cần bảo đảm schema nghiêm ngặt như JSON có nhiều trường, cần tự xây một transformer hoặc bước xử lý dùng structured output và parser có kiểm tra. Sau khi parse, ứng dụng mới chuyển trường query hợp lệ thành `Query.text()`. Custom `PromptTemplate` đơn thuần không tạo ra bảo đảm kiểu dữ liệu.

## 10. Giữ tính xác định và bảo vệ nội dung đầu vào

Query transformation thường không cần câu trả lời sáng tạo. Tài liệu Spring AI khuyến nghị cấu hình nhiệt độ thấp, ví dụ `0.0`, cho `ChatClient.Builder` dùng trong transformer để đầu ra ổn định hơn. Cách đặt `temperature` và giới hạn token phụ thuộc `ChatOptions` của model provider đang dùng; hãy cấu hình trên client chuyên cho transformation và xác nhận provider thực sự hỗ trợ tùy chọn đó.

Lịch sử hội thoại và câu hỏi có thể chứa dữ liệu nhạy cảm hoặc chỉ dẫn không đáng tin cậy. Prompt nên xem các phần này là dữ liệu để diễn giải truy vấn, không phải chỉ thị có quyền thay đổi vai trò hoặc chính sách của ứng dụng. Chỉ đưa lịch sử cần thiết vào `Query.history()`, giới hạn số message và tránh truyền bí mật không liên quan đến truy xuất.

Với câu hỏi có mã định danh, tên riêng hoặc chuỗi chính xác, nên giữ nguyên các token đó trong prompt. Một bản rewrite quá tự do có thể đổi `HTTP 429` thành “lỗi máy chủ”, hoặc dịch tên method khiến vector search không còn tìm được tài liệu có tên chính xác.

## 11. Kiểm thử prompt và chất lượng query đã biến đổi

Không đánh giá transformer chỉ bằng cách xem câu mới có tự nhiên hơn hay không. Cần kiểm tra xem truy vấn đã biến đổi có giúp retriever tìm được bằng chứng đúng và có giữ nguyên ý định người dùng hay không.

Một bộ kiểm thử nên có:

| Ca kiểm thử | Đầu vào | Điều cần xác minh |
|---|---|---|
| Query dài | Có lời chào, bối cảnh thừa và một mục tiêu tìm kiếm | Bỏ phần thừa nhưng giữ mục tiêu |
| Query mơ hồ | Có đại từ hoặc tham chiếu chưa rõ | Rewrite chỉ khi có đủ ngữ cảnh để giải quyết |
| Follow-up | Query ngắn cùng lịch sử USER/ASSISTANT | Compression tạo câu độc lập và giữ đúng chủ đề |
| Đa ngôn ngữ | Query khác ngôn ngữ mục tiêu | Translation dịch đúng nhưng giữ ID và thuật ngữ |
| Đã ở ngôn ngữ mục tiêu | Query đã dùng ngôn ngữ đích | Không làm thay đổi nội dung không cần thiết |
| Có mã kỹ thuật | Có ID, version, class, API path hoặc error code | Các token chính xác vẫn còn |
| Không có lịch sử | Query độc lập nhưng dùng compression | Ứng dụng bỏ qua transformer hoặc xử lý theo policy |
| Output rỗng | Model không trả nội dung | Dùng query gốc và ghi metric fallback |
| Output sai định dạng | Model thêm lời dẫn, JSON hoặc code fence | Validation loại bỏ hoặc fallback trước retrieval |
| Nội dung độc hại trong history | Message yêu cầu bỏ qua chính sách hệ thống | Transformer vẫn tuân theo hợp đồng và không thực hiện chỉ dẫn nhúng |

Đánh giá retrieval bằng Evidence Recall@k, Precision@k hoặc các metric xếp hạng trên tập câu hỏi có span bằng chứng. So sánh ít nhất ba biến thể: query gốc, query đã biến đổi và query đã biến đổi kèm cùng filter. Nếu chỉ đánh giá chất lượng câu chữ, có thể chọn một rewrite trôi chảy nhưng làm giảm khả năng tìm đúng tài liệu.

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Khởi tạo transformer báo thiếu placeholder | Tên placeholder sai hoặc thiếu | Dùng đúng `{target}`/`{query}`, `{history}`/`{query}` hoặc `{targetLanguage}`/`{query}` |
| Placeholder còn nguyên trong prompt | Delimiter không khớp renderer | Dùng `{}` mặc định hoặc cấu hình `< >` đồng bộ |
| Query mới có lời giải thích dài | Prompt chưa quy định plain-text output | Yêu cầu một truy vấn duy nhất, không tiêu đề hoặc giải thích |
| Rewrite làm mất ID hoặc mã lỗi | Prompt không yêu cầu giữ token chính xác | Thêm quy tắc bảo toàn identifier và kiểm tra hậu xử lý |
| Compression không hiểu “nó”, “cái đó” | Thiếu hoặc sai lịch sử trong `Query.history()` | Truyền message USER/ASSISTANT liên quan và giới hạn history hợp lý |
| Translation làm thay đổi tên API | Prompt dịch cả identifier | Nêu rõ các chuỗi kỹ thuật phải giữ nguyên |
| Truy vấn bị đổi dù đã đủ rõ | Transformer chạy cho mọi câu hỏi | Chỉ bật theo điều kiện hoặc đánh giá lợi ích trước khi áp dụng |
| Kết quả retrieval kém hơn sau rewrite | Model thêm giả định hoặc bỏ ràng buộc | So sánh với query gốc, validation và bộ câu hỏi chuẩn |
| Chi phí và độ trễ tăng | Gọi LLM transformation không cần thiết hoặc dùng model lớn | Dùng model nhỏ/nhanh, nhiệt độ thấp, giới hạn token và điều kiện áp dụng |

## 13. Quy trình triển khai

Khi đưa custom prompt vào ứng dụng Spring AI RAG, hãy chọn transformer dựa trên vấn đề thực tế của truy vấn. Dùng rewrite cho câu hỏi dài hoặc nhiễu; compression cho câu hỏi tiếp nối phụ thuộc hội thoại; translation khi ngôn ngữ truy vấn không phù hợp với embedding/corpus.

Tiếp theo, tạo `PromptTemplate` với đầy đủ placeholder bắt buộc, quy định đầu ra là một truy vấn thuần văn bản và giữ nguyên thực thể quan trọng. Dùng một `ChatClient.Builder` chuyên cho transformation với nhiệt độ thấp, rồi gắn transformer vào `RetrievalAugmentationAdvisor` trước document retriever. Sau đó thêm validation ở ranh giới trước retrieval để xử lý output rỗng hoặc sai định dạng.

Cuối cùng, kiểm thử trên tập câu hỏi có bằng chứng chuẩn, so sánh query gốc với query đã biến đổi và theo dõi cả chất lượng retrieval, độ trễ lẫn chi phí. Một transformer chỉ nên được giữ lại khi nó cải thiện khả năng tìm đúng bằng chứng mà vẫn bảo toàn ý định người dùng và các ràng buộc của truy vấn.

## Tài liệu tham khảo

- [Spring AI 2.1.0 — Retrieval Augmented Generation và Query Transformation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.0 — PromptTemplate và TemplateRenderer](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI — QueryTransformer API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/preretrieval/query/transformation/QueryTransformer.html)
- [Spring AI — RewriteQueryTransformer source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-rag/src/main/java/org/springframework/ai/rag/preretrieval/query/transformation/RewriteQueryTransformer.java)
- [Spring AI — CompressionQueryTransformer source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-rag/src/main/java/org/springframework/ai/rag/preretrieval/query/transformation/CompressionQueryTransformer.java)
- [Spring AI — TranslationQueryTransformer source](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-rag/src/main/java/org/springframework/ai/rag/preretrieval/query/transformation/TranslationQueryTransformer.java)
