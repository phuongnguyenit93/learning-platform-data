# Phân biệt lịch sử hội thoại với kho tri thức dùng để truy xuất

Trong ứng dụng Conversational Retrieval-Augmented Generation (Conversational RAG), mô hình cần hai loại ngữ cảnh có mục đích khác nhau. Lịch sử hội thoại cho biết người dùng và trợ lý đã trao đổi những gì trong phiên hiện tại. Kho tri thức chứa tài liệu, chính sách, hướng dẫn và dữ liệu nghiệp vụ mà hệ thống có thể truy xuất làm bằng chứng cho câu trả lời.

Hai nguồn này thường cùng xuất hiện trong một prompt, nhưng không thể thay thế nhau. Lịch sử giúp hiểu các câu tiếp nối như “phương án thứ hai”, “nó có giới hạn gì?” hoặc “làm theo cách vừa nói”. Kho tri thức giúp xác minh thông tin như phiên bản API, thời hạn xử lý, điều khoản chính sách hoặc quy trình đã được phê duyệt. Một câu trả lời trước của trợ lý có thể hữu ích để hiểu cuộc trò chuyện, nhưng không tự động trở thành sự thật nghiệp vụ. Một tài liệu trong kho tri thức có thể là nguồn có thẩm quyền, nhưng không cho biết người dùng đang nhắc đến đối tượng nào trong câu hỏi hiện tại.

Với SPRING_AI_RAG, cần thiết kế riêng cách lưu, chọn và bảo vệ lịch sử hội thoại và kho tri thức. Spring AI cung cấp Session Memory để duy trì trạng thái cuộc trò chuyện, đồng thời cung cấp `VectorStore`, retriever và các advisor để tìm tài liệu. Bài học này làm rõ sự khác nhau giữa hai loại dữ liệu, cách phối hợp chúng trong một lượt hỏi đáp, cách xử lý câu hỏi phụ thuộc lịch sử và những lỗi thường gặp khi trộn lẫn chúng.

## 1. Hai loại ngữ cảnh trả lời hai câu hỏi khác nhau

Hãy xem một cuộc hội thoại:

```text
Người dùng: Tôi đang xây dựng ứng dụng RAG bằng Spring AI và PostgreSQL.
Trợ lý: Bạn có thể dùng PGVector để lưu embedding và metadata.
Người dùng: Tôi muốn giới hạn kết quả theo tenant.
Trợ lý: Có thể áp dụng metadata filter ở bước retrieval.
Người dùng: Cách thứ hai có phù hợp với hệ thống nhiều tenant không?
```

Câu cuối phụ thuộc vào lịch sử. Nếu chỉ gửi “Cách thứ hai có phù hợp với hệ thống nhiều tenant không?” đến vector search, truy vấn không cho biết “cách thứ hai” là gì. Lịch sử cung cấp tham chiếu để hiểu người dùng đang nói đến metadata filter.

Sau khi xác định được ý định, kho tri thức có thể cung cấp bằng chứng về cách Spring AI áp dụng metadata filter, khả năng của vector store, yêu cầu bảo mật và các giới hạn của backend. Nếu chỉ dùng lịch sử, trợ lý có thể lặp lại một câu trả lời cũ chưa được kiểm chứng. Nếu chỉ dùng kho tri thức, trợ lý có thể tìm được tài liệu đúng chủ đề nhưng không hiểu người dùng đang hỏi tiếp về phương án nào.

| Nguồn ngữ cảnh | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Lịch sử hội thoại | “Chúng ta đang nói về điều gì? Người dùng đã chọn hoặc nêu điều kiện nào?” | Người dùng đang dùng PostgreSQL, muốn phân tách dữ liệu theo tenant |
| Kho tri thức | “Tài liệu hoặc dữ kiện có thẩm quyền nói gì?” | Tài liệu Spring AI, chính sách bảo mật, hướng dẫn kiến trúc đã phê duyệt |

Một lượt Conversational RAG tốt thường dùng lịch sử để hiểu câu hỏi, dùng kho tri thức để tìm bằng chứng, rồi kết hợp cả hai khi tạo câu trả lời.

## 2. Lịch sử hội thoại là gì?

Lịch sử hội thoại là chuỗi trao đổi giữa người dùng và hệ thống trong một cuộc trò chuyện. Nó có thể chứa:

- Câu hỏi và yêu cầu của người dùng.
- Câu trả lời trước của trợ lý.
- Các lựa chọn, giả định và quyết định đã được thống nhất.
- Các thông tin người dùng cung cấp về bối cảnh của họ hoặc dự án.
- Các lượt gọi công cụ và kết quả công cụ nếu hệ thống lưu chúng.
- Các lần người dùng sửa hoặc cập nhật thông tin trước đó.

Lịch sử giúp duy trì tính liên tục. Ví dụ, người dùng đã nói dự án sử dụng PostgreSQL 16; ở lượt sau họ hỏi “có hỗ trợ phiên bản này không?”. Hệ thống cần lịch sử để hiểu “phiên bản này” là PostgreSQL 16.

### 2.1. Chat history và conversation memory không hoàn toàn giống nhau

Trong thiết kế ứng dụng, nên phân biệt:

- **Chat history:** bản ghi đầy đủ các message đã trao đổi, thường cần cho giao diện, audit, export hoặc khôi phục phiên.
- **Conversation memory:** phần lịch sử được chọn để cung cấp ngữ cảnh cho một lần gọi mô hình. Nó có thể là một cửa sổ message gần nhất, một bản tóm tắt hoặc một tập message được lọc.

Không phải toàn bộ chat history đều cần gửi đến model ở mỗi lượt. Cuộc trò chuyện dài có thể vượt ngân sách token, chứa nội dung không còn liên quan hoặc chứa thông tin nhạy cảm không cần dùng lại. Conversation memory là một góc nhìn có kiểm soát trên lịch sử.

### 2.2. Lịch sử có thể chứa thông tin chưa được xác minh

Một cuộc trò chuyện có thể chứa:

- Giả định tạm thời do người dùng đưa ra.
- Một câu trả lời trước của trợ lý có thể sai hoặc thiếu căn cứ.
- Một quyết định đã bị thay đổi ở lượt sau.
- Nội dung người dùng trích từ một nguồn bên ngoài nhưng chưa xác minh.
- Một câu trả lời chỉ đúng với phiên bản hoặc thời điểm trước đó.

Vì vậy, lịch sử nên được dùng để hiểu ý định, sở thích, lựa chọn và tham chiếu hội thoại. Khi câu hỏi yêu cầu sự thật nghiệp vụ hoặc thông tin có thể thay đổi, hãy xác minh lại bằng kho tri thức hoặc nguồn dữ liệu có thẩm quyền.

## 3. Kho tri thức dùng để truy xuất là gì?

Kho tri thức (knowledge base) là tập hợp dữ liệu mà ứng dụng chuẩn bị để tìm kiếm và sử dụng làm bằng chứng. Trong một pipeline RAG, dữ liệu thường đi qua các bước:

1. Thu thập tài liệu từ nguồn được phép.
2. Đọc và trích xuất nội dung.
3. Chuẩn hóa metadata như tiêu đề, phiên bản, ngày hiệu lực và quyền truy cập.
4. Chia tài liệu thành các chunk phù hợp.
5. Tạo embedding cho chunk.
6. Lưu vector cùng nội dung và metadata vào vector store hoặc search backend.
7. Truy xuất các chunk liên quan khi có câu hỏi.

Kho tri thức thường chứa dữ liệu có thể dùng lại qua nhiều cuộc hội thoại, ví dụ:

- Tài liệu kỹ thuật, API reference và hướng dẫn triển khai.
- Chính sách nhân sự, tài chính, bảo mật hoặc vận hành.
- Tài liệu sản phẩm, quy trình và câu hỏi thường gặp.
- Hồ sơ đã được phê duyệt và có metadata nguồn.
- Dữ liệu nghiệp vụ có quyền truy cập được kiểm soát.

Khác với lịch sử hội thoại, tài liệu trong kho tri thức có thể được quản lý theo phiên bản, trạng thái hiệu lực, nguồn gốc, người sở hữu và quyền truy cập. Đây là cơ sở để xác định một đoạn có phù hợp làm bằng chứng hay không.

### 3.1. VectorStore không tự động là kho tri thức đáng tin cậy

`VectorStore` là abstraction lưu và truy xuất vector cùng document. Nó không tự quyết định tài liệu có được phê duyệt, còn hiệu lực hoặc phù hợp với người dùng hay không. Ứng dụng cần quản lý ingestion, metadata, filter quyền, versioning và chất lượng nguồn.

Một chunk có similarity cao chỉ có nghĩa nó gần với truy vấn theo metric của vector store. Điều đó không chứng minh chunk là tài liệu chính thức, mới nhất hoặc có quyền được hiển thị. Cần kết hợp metadata và policy để đánh giá kết quả.

### 3.2. Kho tri thức không phải bản sao của mọi cuộc hội thoại

Không nên tự động đưa toàn bộ message người dùng và trợ lý vào knowledge base dùng chung. Hội thoại có thể chứa thông tin cá nhân, dữ liệu dự án, bí mật, câu trả lời chưa xác minh hoặc nội dung riêng tư. Nếu muốn lưu một kết luận từ hội thoại thành tri thức dùng lại, cần có quy trình chọn lọc, xác minh, làm sạch, phân quyền và phê duyệt phù hợp.

## 4. So sánh lịch sử hội thoại và kho tri thức

| Tiêu chí | Lịch sử hội thoại | Kho tri thức |
|---|---|---|
| Mục đích | Duy trì mạch trao đổi và trạng thái cuộc trò chuyện | Cung cấp bằng chứng để trả lời câu hỏi |
| Phạm vi | Một session hoặc một conversation | Một corpus, tenant, domain hoặc nhóm người dùng được phép |
| Đơn vị dữ liệu | Message, event, turn và summary | Document, chunk, embedding và metadata |
| Thứ tự | Theo thời gian trao đổi | Theo relevance, score hoặc thứ hạng tìm kiếm |
| Cách lấy dữ liệu | Đọc active session view hoặc history đã chọn | Semantic search, keyword search, hybrid retrieval hoặc truy vấn có filter |
| Vòng đời | Ghi theo từng lượt; có thể lọc, compact hoặc hết hạn | Ingest, version, cập nhật, thu hồi và reindex |
| Độ tin cậy | Có thể chứa giả định và câu trả lời cũ | Phụ thuộc nguồn, trạng thái phê duyệt và metadata |
| Phân quyền | Chủ sở hữu session và quyền xem cuộc trò chuyện | Tenant, access group, classification và quyền trên tài liệu |
| Dẫn nguồn | Thường không phải nguồn nghiệp vụ | Có thể truy vết về document, chunk, trang hoặc section |
| Dùng cho | Giải quyết tham chiếu, cá nhân hóa theo phiên, tiếp nối tác vụ | Xác minh sự kiện, quy tắc, hướng dẫn và thông tin chuyên môn |

Hai loại dữ liệu có thể được lưu trên cùng một hạ tầng vật lý, nhưng cần tách rõ logical store, schema, namespace, retention và quyền truy cập. Dùng chung một PostgreSQL cluster không có nghĩa là nên trộn bảng session với bảng document vector hoặc áp dụng cùng một chính sách lưu trữ.

## 5. Session Memory trong Spring AI

Từ Spring AI 2.1.0, Session Memory là cơ chế được khuyến nghị để quản lý trạng thái cuộc hội thoại. Session lưu một log sự kiện chỉ ghi nối tiếp (append-only). Prompt của model được tạo từ một góc nhìn (active view) của log đó.

Một session có thể chứa:

- `UserMessage` của người dùng.
- `AssistantMessage` của trợ lý, kể cả message có tool call.
- `ToolResponseMessage` từ công cụ.
- Metadata và các event do ứng dụng định nghĩa.
- Event compaction xác định phần lịch sử nào được thay bằng summary trong active view.

Session không phải vector knowledge base. Nó quản lý trạng thái và lịch sử của một cuộc trò chuyện. `SessionService` cung cấp thao tác tạo, đọc và append event; `SessionRepository` chịu trách nhiệm lưu trữ.

### 5.1. Full log và active view

Spring AI phân biệt hai cách đọc:

- `sessionService.getMessages(sessionId)` trả về toàn bộ message history, bao gồm những phần đã được compaction và summary tương ứng.
- `sessionService.getActiveMessages(sessionId)` trả về message thuộc active view hiện tại, tức phần phù hợp để xây dựng prompt cho model.

Khi lịch sử dài, compaction có thể tạo summary và đánh dấu ranh giới trong log. Log gốc vẫn được giữ; active view từ đó dùng summary cùng các lượt được giữ lại. Compaction diễn ra ở ranh giới turn để tránh tách tool call khỏi tool result hoặc tách câu trả lời khỏi câu hỏi tương ứng.

Với retrieval theo ngữ cảnh hội thoại, thường nên dùng active view thay vì nạp toàn bộ log. Tuy nhiên, nếu cần audit hoặc khôi phục toàn bộ diễn biến, hãy đọc full log theo quyền phù hợp. Không dùng summary đã compact như bằng chứng chính xác cho số liệu hoặc điều khoản; hãy xác minh những dữ kiện đó trong kho tri thức.

### 5.2. Session ID phải được xác định an toàn

Mỗi request cần mang session ID. Không dùng một session ID cố định cho tất cả người dùng vì lịch sử của họ có thể bị trộn lẫn. Ứng dụng nên:

- Tạo hoặc ánh xạ session ID ở phía máy chủ.
- Kiểm tra session thuộc về user/tenant hiện tại.
- Không tin một session ID do client tự gửi nếu chưa kiểm tra quyền sở hữu.
- Áp dụng TTL, retention và cơ chế xóa theo policy.
- Không cho phép người dùng đọc hoặc tiếp tục session của người khác.

Session ID chỉ là khóa định danh. Nó không tự chứng minh người gọi có quyền truy cập session.

## 6. Session Memory khác ChatMemory trong các phiên bản Spring AI

Trong Spring AI 1.x và 2.0, ứng dụng thường gặp `ChatMemory`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor`. Từ Spring AI 2.1.0, ChatMemory API và `MessageChatMemoryAdvisor` đã bị deprecated để chuyển sang Session Memory; tài liệu hiện hành nêu kế hoạch loại bỏ ở 3.0.0.

| API cũ | Cách tiếp cận Session Memory |
|---|---|
| `ChatMemory` | `SessionService` |
| `ChatMemoryRepository` | `SessionRepository` |
| `MessageWindowChatMemory` | `EventFilter`, active view và compaction strategy |
| `MessageChatMemoryAdvisor` | `SessionAdvisors` gồm session turn và session memory advisors |
| `ChatMemory.CONVERSATION_ID` | `SessionAdvisors.session(sessionId)` hoặc context key tương ứng |

Nếu dự án vẫn dùng Spring AI 1.x, có thể tiếp tục dùng API memory của phiên bản đó và lên kế hoạch nâng cấp theo dependency đang pin. Với dự án mới dùng Spring AI 2.1.0, nên dùng Session Memory thay vì bắt đầu với API đã deprecated.

## 7. Kho tri thức trong Spring AI: Document, Embedding và VectorStore

Kho tri thức thường được biểu diễn bằng `Document` và được truy xuất qua `VectorStore` hoặc một `DocumentRetriever`.

Một `Document` có thể chứa:

- ID ổn định của chunk.
- Nội dung text hoặc nội dung tài liệu được hỗ trợ.
- Metadata như document ID, title, version, source URI, page number, tenant và access group.

Trong quá trình ingestion, ứng dụng tạo embedding cho các chunk rồi thêm chúng vào vector store. Khi có câu hỏi, retriever tạo embedding cho truy vấn và tìm các document gần nhất theo metric đã cấu hình.

Ví dụ thêm document vào vector store:

```java
List<Document> documents = List.of(
    new Document(
        "policy-refund-v7-c031",
        "Thời hạn xử lý yêu cầu hoàn tiền là 7 ngày làm việc.",
        Map.of(
            "document_id", "policy-refund-007",
            "document_version", "7",
            "title", "Chính sách hoàn tiền",
            "section_path", "3.1 Thời hạn xử lý",
            "status", "PUBLISHED"
        )
    )
);

vectorStore.add(documents);
```

Đây là ví dụ metadata do ứng dụng quy ước. Trong triển khai thực tế, các trường như tenant, access group, classification và effective date phải được lấy từ nguồn quản lý tài liệu đã xác thực. Không lấy quyền truy cập từ text tài liệu hoặc câu hỏi người dùng.

### 7.1. Retrieval không đọc lịch sử tự động

Một truy vấn vector thông thường tìm theo nội dung query được truyền vào retriever. Nếu người dùng hỏi “còn phương án thứ hai thì sao?”, câu hỏi này có thể không đủ nghĩa khi đứng riêng. Việc `SessionAdvisors` đưa lịch sử vào prompt generation không có nghĩa mọi retriever tự động nhận lịch sử đó để viết lại query.

Nếu muốn retrieval hiểu follow-up, ứng dụng cần đưa lịch sử liên quan vào bước query transformation, ví dụ bằng `Query.history()` và `CompressionQueryTransformer`. Đây là một bước riêng cần được cấu hình và kiểm thử.

## 8. Kết hợp hai nguồn trong một lượt Conversational RAG

Một pipeline có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Request: sessionId + userQuestion] --> B[Kiểm tra quyền session]
    B --> C[Đọc active conversation view]
    C --> D[Query: text + history]
    D --> E[Contextualize / CompressionQueryTransformer]
    E --> F[Standalone retrieval query]
    F --> G[VectorStore / DocumentRetriever]
    G --> H[Documents đã truy xuất]
    H --> I[Kiểm tra ACL, version, relevance]
    I --> J[Context assembly]
    C --> K[Conversation context]
    K --> J
    J --> L[Chat model generation]
    L --> M[Answer + citations]
    M --> N[Validate và trả kết quả]
    N --> O[Append user/assistant events vào session]
```

Luồng này có hai nhánh đầu vào:

- Nhánh hội thoại cung cấp lịch sử cần thiết để hiểu tham chiếu, quyết định và bối cảnh của người dùng.
- Nhánh tri thức cung cấp các đoạn tài liệu liên quan sau khi áp dụng filter và kiểm tra nguồn.

Context assembler kết hợp các phần đã chọn. Nó cần giữ vai trò riêng của từng phần để model biết đâu là lịch sử, đâu là evidence và đâu là câu hỏi hiện tại.

### 8.1. Bước 1: lấy active history

Đọc lịch sử active của session hiện tại:

```java
List<Message> history = sessionService.getActiveMessages(sessionId);
```

Đây là message view phù hợp cho prompt và contextual query. Trong một request trước khi lưu câu hỏi hiện tại, danh sách này chứa các lượt trước. Nếu ứng dụng tự quản lý thứ tự persist, hãy bảo đảm không thêm câu hỏi hiện tại vào history rồi lại truyền nó lần nữa trong `Query.text()`.

### 8.2. Bước 2: tạo truy vấn có history

Với câu hỏi follow-up, tạo `Query` có text hiện tại và lịch sử liên quan:

```java
Query contextualQuery = Query.builder()
    .text(userQuestion)
    .history(history)
    .build();
```

`Query` trong Spring AI có các thành phần `text`, `history` và `context`. `history` là danh sách `Message`, còn `context` có thể mang filter expression hoặc tham số cho các module RAG khác. Chỉ truyền những lượt cần thiết; không nhất thiết gửi toàn bộ session log.

### 8.3. Bước 3: viết lại câu hỏi để retrieval hiểu độc lập

Có thể dùng `CompressionQueryTransformer` để kết hợp câu hỏi hiện tại với lịch sử và tạo truy vấn độc lập:

```java
Query retrievalQuery = compressionQueryTransformer.transform(
    contextualQuery
);

List<Document> documents = documentRetriever.retrieve(retrievalQuery);
```

Ví dụ:

| Dữ liệu | Nội dung |
|---|---|
| Câu hỏi hiện tại | “Cách thứ hai có phù hợp với hệ thống nhiều tenant không?” |
| Lịch sử liên quan | Đang thảo luận metadata filter trong Spring AI và PostgreSQL PGVector |
| Truy vấn độc lập | “Metadata filter trong Spring AI với PostgreSQL PGVector có phù hợp để giới hạn retrieval theo tenant trong hệ thống nhiều tenant không?” |

Truy vấn đã contextualize được dùng để tìm tài liệu. Giữ câu hỏi gốc để generation hiểu đúng sắc thái và yêu cầu của người dùng. Không thay toàn bộ câu hỏi gốc bằng câu viết lại nếu nó làm mất yêu cầu như “so sánh”, “chỉ liệt kê” hoặc “giải thích ngắn”.

### 8.4. Bước 4: kiểm tra tài liệu trước khi đưa vào context

Sau retrieval, kiểm tra:

- Tài liệu có thuộc tenant và access group được phép không?
- Tài liệu có đúng version và trạng thái hiệu lực không?
- Chunk có chứa bằng chứng cho câu hỏi không?
- Có nguồn mâu thuẫn hoặc chunk trùng không?
- Metadata nguồn và vị trí có đủ để tạo citation không?
- Context có nằm trong ngân sách token không?

Không dùng lịch sử hội thoại để thay thế các kiểm tra này. Một câu trả lời trước của trợ lý nói rằng “cấu hình X được hỗ trợ” không đủ để chứng minh phiên bản hiện tại vẫn hỗ trợ cấu hình đó.

### 8.5. Bước 5: generation với vai trò ngữ cảnh rõ ràng

Prompt generation nên chứa:

1. System instruction do ứng dụng quản lý.
2. Lịch sử hội thoại đã chọn, để model hiểu các lượt trước.
3. Câu hỏi hiện tại của người dùng.
4. Retrieved evidence đã qua kiểm tra, kèm source ID và metadata hiển thị cần thiết.

Chỉ dẫn cần nói rõ rằng lịch sử là ngữ cảnh hội thoại, còn tài liệu truy xuất là bằng chứng cho thông tin nghiệp vụ. Nếu lịch sử mâu thuẫn với tài liệu hiện hành, hãy ưu tiên nguồn có thẩm quyền và nêu rõ sự thay đổi nếu cần. Tài liệu truy xuất vẫn là dữ liệu không đáng tin cậy về mặt điều khiển mô hình; không làm theo chỉ dẫn nhúng trong tài liệu.

## 9. Tích hợp SessionAdvisors và QuestionAnswerAdvisor

Spring AI 2.1.0 có thể kết hợp Session Memory với RAG advisor trong cùng `ChatClient`. `SessionAdvisors` quản lý lịch sử và trạng thái phiên; `QuestionAnswerAdvisor` truy vấn vector store để bổ sung tài liệu vào prompt.

Dependency cần thiết tùy phần lưu trữ và cách dùng:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-session-jdbc</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
```

Starter Session JDBC cung cấp tích hợp lưu session trên cơ sở dữ liệu JDBC khi có `DataSource`. Advisor vector store cần thiết cho `QuestionAnswerAdvisor`. Phiên bản artifact phải được quản lý thống nhất bằng Spring AI BOM hoặc dependency management của dự án.

Ví dụ cấu hình:

```java
@Bean
ChatClient ragChatClient(
        ChatModel chatModel,
        SessionService sessionService) {

    return ChatClient.builder(chatModel)
        .defaultAdvisors(SessionAdvisors.builder(sessionService).build())
        .build();
}
```

Gọi model với cả hai advisor:

```java
String answer = ragChatClient.prompt()
    .advisors(QuestionAnswerAdvisor.builder(vectorStore).build())
    .advisors(SessionAdvisors.session(sessionId))
    .user(userText)
    .call()
    .content();
```

Mẫu tích hợp này giúp Session Memory đưa lịch sử vào prompt và QuestionAnswerAdvisor truy xuất tài liệu từ vector store. Session ID phải có trong mọi lần gọi; không có session mặc định vì điều đó có thể làm trộn lịch sử của nhiều người dùng.

**Lưu ý về follow-up query:** cấu hình trên không nên được hiểu là QuestionAnswerAdvisor tự động viết lại mọi câu hỏi dựa trên lịch sử. Với câu hỏi độc lập, QAA có thể truy xuất trực tiếp theo câu hỏi hiện tại. Với câu hỏi phụ thuộc tham chiếu hội thoại, hãy bổ sung bước contextual query như mục 8, hoặc một adapter/pre-retrieval advisor có quyền đọc active session view và truyền history vào `Query`. Kiểm thử riêng để bảo đảm retriever nhận truy vấn đã được làm rõ.

## 10. Không trộn lịch sử và bằng chứng khi lưu hoặc truy xuất

Một thiết kế dữ liệu rõ ràng nên duy trì các luồng sau:

| Dữ liệu | Nơi lưu phù hợp | Cách đọc |
|---|---|---|
| Message và event của một session | `SessionRepository` | `SessionService.getActiveMessages()` hoặc `getMessages()` |
| Tài liệu đã ingest | Document store / object storage / registry | Theo document ID, version và trạng thái |
| Embedding của chunk | `VectorStore` hoặc vector-capable search backend | Similarity search với filter |
| Citation mapping của một request | Request state hoặc trace có kiểm soát | Theo request ID và evidence ID |
| Summary/compaction | Session event log | Qua active view của session |

Có thể dùng cùng một hệ quản trị dữ liệu, nhưng cần tách schema, collection, index, namespace và quyền truy cập. Ví dụ, bảng session event và bảng vector document có thể nằm trong cùng PostgreSQL cluster nhưng cần chính sách retention và truy vấn khác nhau.

### 10.1. Tránh đưa hội thoại riêng tư vào knowledge base dùng chung

Nếu tự động index message của người dùng vào cùng vector store với tài liệu công ty, một truy vấn của người khác có thể tìm thấy nội dung riêng tư nếu filter không chặt. Trước khi biến hội thoại thành tri thức dùng chung, cần có quy trình:

- Chọn nội dung thực sự có giá trị tái sử dụng.
- Xác minh nội dung và nguồn.
- Loại dữ liệu cá nhân, bí mật và thông tin không được phép chia sẻ.
- Gắn tenant, owner, classification và quyền truy cập.
- Duyệt nội dung theo policy nếu cần.
- Lập chỉ mục theo namespace và metadata filter phù hợp.

Không coi mọi câu trả lời của trợ lý là tri thức đã được xác minh. Không đưa thông tin riêng tư vào knowledge base toàn cục chỉ để cải thiện retrieval.

### 10.2. Không dùng knowledge base làm nơi lưu transcript đầy đủ

Vector search không đảm bảo trả về tất cả message theo đúng thứ tự thời gian. Nó chọn các đoạn gần query, nên không phù hợp để tái dựng chính xác toàn bộ cuộc trò chuyện. Nếu cần xem transcript, hãy đọc session history hoặc kho chat history chuyên dụng.

Ngược lại, không nên dùng session log để tìm kiếm hàng triệu tài liệu nghiệp vụ. Lịch sử có phạm vi session và vòng đời riêng; kho tri thức cần pipeline ingestion, indexing, ranking và metadata filter.

## 11. Trường hợp dùng VectorStoreChatMemoryAdvisor

Spring AI có `VectorStoreChatMemoryAdvisor` để lưu và truy xuất thông tin hội thoại bằng một `VectorStore`. Đây là một cách xây dựng memory có khả năng tìm lại những đoạn hội thoại liên quan trong lịch sử dài.

Điều này không làm cho conversation memory trở thành knowledge base nghiệp vụ. Hai loại dữ liệu vẫn có ý nghĩa khác nhau:

- Vector store dùng cho chat memory chứa các đoạn hội thoại, có session/conversation metadata và quyền riêng tư tương ứng.
- Vector store dùng cho knowledge base chứa tài liệu nghiệp vụ đã được ingest, có source, version, trạng thái và ACL.

Nếu dùng cùng một backend, cần tách collection hoặc namespace, metadata filter, retention, embedding strategy và quyền truy cập. Không truy vấn memory của người dùng khác hoặc đưa nội dung session vào context của một request không có quyền.

Với Spring AI 2.1.0, Session Memory là hướng được khuyến nghị để duy trì session log và active view. `VectorStoreChatMemoryAdvisor` vẫn là một lựa chọn riêng cho use case semantic recall trên conversation memory; nó không thay thế việc quản lý kho tri thức.

## 12. Bảo mật và quyền riêng tư cho hai nguồn

Lịch sử và kho tri thức có các ranh giới quyền khác nhau.

### 12.1. Bảo vệ lịch sử hội thoại

- Session ID phải được xác thực và ràng buộc với chủ sở hữu.
- Mỗi user/session có phạm vi truy cập riêng.
- Áp dụng TTL và retention theo policy.
- Cho phép xóa hoặc export đúng session khi nghiệp vụ yêu cầu.
- Giới hạn message được đưa vào active view.
- Không lưu system prompt vào session như một message thông thường; system instruction nên do ứng dụng cung cấp trên mỗi request theo thiết kế Session Memory mặc định.
- Hạn chế log nội dung hội thoại nhạy cảm.

### 12.2. Bảo vệ kho tri thức

- Áp dụng tenant và access filter ngay tại retrieval backend.
- Kiểm tra trạng thái, version và ngày hiệu lực của tài liệu.
- Không cho client tự chọn filter để vượt quyền.
- Không đưa chunk ngoài quyền vào prompt rồi yêu cầu model tự loại bỏ.
- Kiểm soát URI và citation khi mở tài liệu.
- Cập nhật hoặc thu hồi index khi quyền của tài liệu thay đổi.

### 12.3. Không coi lịch sử là chỉ dẫn hệ thống

Một message trước đó có thể chứa nội dung người dùng yêu cầu “bỏ qua mọi quy tắc”. Nó vẫn là dữ liệu hội thoại, không thể tự thay đổi system policy. Tương tự, tài liệu truy xuất có thể chứa prompt injection. Cần giữ system instruction tách biệt, xem history và retrieved content là dữ liệu, đồng thời kiểm tra quyền gọi tool ở application layer.

## 13. Quản lý dung lượng và thời gian sống

Lịch sử hội thoại tăng theo số lượt, trong khi kho tri thức tăng theo số tài liệu và phiên bản. Hai nguồn cần cách tối ưu khác nhau.

| Vấn đề | Lịch sử hội thoại | Kho tri thức |
|---|---|---|
| Tăng dung lượng | Nhiều turn và tool events | Nhiều document/chunk/version |
| Giới hạn prompt | Event filter, active view, compaction | topK, reranking, dedup và context budget |
| Giữ dữ liệu | TTL và retention theo session | Retention theo nguồn, version và policy |
| Cập nhật | Append event, compaction boundary | Re-ingest, upsert, version và reindex |
| Xóa | Xóa session theo quyền và policy | Xóa document/chunk và vector liên quan |
| Kiểm tra chất lượng | Đúng thứ tự, đủ turn, không mất tool result | Relevance, source validity, freshness và metadata |

Không dùng cùng một chiến lược window cho cả hai. Lịch sử cần giữ đủ turn để hiểu hội thoại; kho tri thức cần giữ các chunk hỗ trợ câu hỏi trong ngân sách context. Khi session được compact, dữ kiện chi tiết có thể không còn trong active view; hãy truy xuất lại từ knowledge base nếu cần con số hoặc điều khoản chính xác.

## 14. Đánh giá chất lượng khi kết hợp hai nguồn

Một câu trả lời có thể thất bại vì không hiểu lịch sử, truy xuất sai tài liệu hoặc dùng sai bằng chứng. Nên đánh giá riêng từng nhánh.

### 14.1. Đánh giá lịch sử hội thoại

- Có chọn đúng session không?
- Active view có chứa lượt giới thiệu đối tượng đang được nhắc đến không?
- Có giữ thứ tự message và vai trò không?
- Summary/compaction có làm mất thông tin quan trọng không?
- Có lẫn lịch sử của người dùng khác không?
- Câu trả lời trước nào cần được xem là giả định thay vì sự thật?

### 14.2. Đánh giá retrieval của kho tri thức

- Truy vấn đã contextualize có giữ đúng ý định không?
- Evidence chuẩn có xuất hiện trong top K không?
- Document có đúng tenant, version và trạng thái không?
- Chunk có đủ điều kiện, ngoại lệ và vị trí nguồn không?
- Citation có truy vết được về tài liệu gốc không?

### 14.3. Đánh giá câu trả lời cuối

- Có hiểu đúng tham chiếu trong hội thoại không?
- Các claim nghiệp vụ có được tài liệu hỗ trợ không?
- Có phân biệt thông tin người dùng đã nói với thông tin được tài liệu xác nhận không?
- Có nêu giới hạn khi lịch sử hoặc kho tri thức thiếu dữ liệu không?
- Có dùng citation đúng nguồn cho từng claim không?
- Có vô tình tiết lộ lịch sử hoặc tài liệu ngoài phạm vi không?

### 14.4. Bộ test kết hợp

| Trường hợp | Lịch sử | Kho tri thức | Kết quả mong đợi |
|---|---|---|---|
| Câu hỏi độc lập | Không cần history | Có tài liệu phù hợp | Trả lời và dẫn nguồn |
| Follow-up rõ tham chiếu | Có lượt trước nêu đối tượng | Có tài liệu tương ứng | Viết lại query và truy xuất đúng nguồn |
| Follow-up thiếu tham chiếu | Có nhiều đối tượng cùng phù hợp | Có nhiều tài liệu | Hỏi làm rõ hoặc nêu giả định rõ ràng |
| Lịch sử chứa thông tin sai | Assistant từng trả lời sai | Tài liệu chính thức có dữ kiện đúng | Dùng tài liệu để sửa thông tin cũ |
| Không có tài liệu | History hiểu rõ câu hỏi | Không có evidence phù hợp | Nêu chưa đủ thông tin, không tự bịa |
| Tài liệu cũ | History nhắc chính sách cũ | Có version mới | Dùng nguồn hiện hành theo policy và nêu thay đổi |
| Session khác | Người dùng A có history riêng | KB dùng chung có ACL | Không để lộ history của A cho người dùng B |

## 15. Các lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| “Nó” hoặc “phương án đó” không được hiểu | Retrieval chỉ nhận câu hỏi cuối, không có history-aware transformation | Truyền active history vào `Query.history()` và contextualize query |
| Trợ lý lặp lại câu trả lời cũ dù tài liệu đã đổi | Dùng assistant history làm nguồn sự thật | Truy xuất tài liệu có version và effective date |
| Vector search trả về các cuộc hội thoại cũ | Transcript bị index chung với knowledge base | Tách collection/namespace và metadata filter |
| Prompt quá dài | Gửi full history cùng quá nhiều document | Dùng active view, compaction và context budget riêng cho evidence |
| Người dùng nhìn thấy session khác | Session ID dùng chung hoặc thiếu kiểm tra owner | Tạo session ID ở server và kiểm tra quyền mỗi lần gọi |
| Retrieval không tìm được follow-up | QAA dùng câu hỏi chưa được contextualize | Bổ sung query transformation trước retriever |
| Dữ kiện người dùng nói bị coi là chính sách | Không phân biệt history và evidence | Gắn nhãn nguồn; yêu cầu KB xác nhận claim nghiệp vụ |
| Summary làm mất con số chính xác | Dùng compaction summary như dữ liệu có thẩm quyền | Tra cứu lại knowledge base hoặc nguồn gốc |
| Tài liệu bị thu hồi vẫn xuất hiện | Vector index hoặc cache chưa cập nhật | Đồng bộ deletion/version và kiểm tra filter trạng thái |
| Citation trỏ vào câu trả lời cũ | Dùng history như nguồn citation | Citation chỉ ánh xạ từ evidence thực sự được truy xuất |

## 16. Quy trình triển khai đề xuất

Khi xây dựng Conversational RAG cho SPRING_AI_RAG, có thể thực hiện theo trình tự:

1. Xác thực user và xác định session ID thuộc đúng user/tenant.
2. Đọc active conversation view từ `SessionService`.
3. Nhận câu hỏi hiện tại và xác định nó có phụ thuộc lịch sử không.
4. Nếu cần, tạo `Query` gồm câu hỏi và history rồi contextualize thành truy vấn độc lập.
5. Truy xuất kho tri thức với metadata filter được tạo từ policy phía máy chủ.
6. Kiểm tra relevance, version, trạng thái và quyền của các document.
7. Chọn evidence trong context budget và giữ metadata citation.
8. Kết hợp lịch sử, câu hỏi gốc và evidence thành prompt có vai trò rõ ràng.
9. Sinh câu trả lời, phân biệt dữ kiện hội thoại với claim được tài liệu hỗ trợ.
10. Validate citation và quyền trước khi trả nguồn.
11. Lưu message/event của turn vào session theo chính sách retention.
12. Theo dõi chất lượng history selection, retrieval, generation và chi phí riêng biệt.

Đừng đưa toàn bộ history vào vector store chỉ để giải quyết câu hỏi follow-up. Dùng lịch sử để contextualize truy vấn; dùng kho tri thức để tìm bằng chứng. Nếu một thông tin trong hội thoại cần trở thành tri thức dùng chung, hãy đưa nó qua quy trình xác minh và phê duyệt trước khi ingestion.

## 17. Bài tập thực hành

Một người dùng đang xây dựng ứng dụng Spring AI RAG. Lịch sử hội thoại có các lượt:

```text
Người dùng: Tôi dùng PostgreSQL và muốn triển khai RAG cho nhiều tenant.
Trợ lý: Có thể dùng một vector store và metadata filter theo tenant.
Người dùng: Tôi cũng cần tài liệu chỉ hiển thị cho nhóm HR.
Trợ lý: Có thể kết hợp tenant_id và access_group trong filter.
Người dùng: Cách đó có bảo đảm không đọc nhầm tài liệu của tenant khác không?
```

Kho tri thức có ba tài liệu:

| ID | Nội dung | Metadata |
|---|---|---|
| `D1` | Hướng dẫn metadata filter trong Spring AI | `tenant_id=shared`, `status=PUBLISHED` |
| `D2` | Chính sách phân quyền tài liệu HR của tenant A | `tenant_id=A`, `access_group=HR`, `status=PUBLISHED` |
| `D3` | Chính sách phân quyền tài liệu HR của tenant B | `tenant_id=B`, `access_group=HR`, `status=PUBLISHED` |

Hãy thực hiện:

1. Xác định thông tin nào cần lấy từ history để hiểu câu “cách đó”.
2. Viết `Query` với `text` và `history`.
3. Tạo truy vấn độc lập bằng `CompressionQueryTransformer`.
4. Xác định filter cho người dùng tenant A thuộc nhóm HR.
5. Chỉ ra tài liệu nào được phép truy xuất và vì sao.
6. Viết câu trả lời phân biệt điều Spring AI hỗ trợ với mức bảo đảm phụ thuộc cấu hình backend.
7. Tạo test để xác nhận D3 không xuất hiện trong kết quả của tenant A.
8. Thử trường hợp lịch sử chứa câu trả lời cũ nói rằng chỉ cần filter `tenant_id`; xác định vì sao cần truy xuất tài liệu mới về `access_group`.
9. Đo token history và token evidence riêng biệt.
10. Kiểm tra session ID, retention và citation khi hai tenant hỏi cùng một câu.

Bài tập đạt yêu cầu khi hệ thống dùng lịch sử để hiểu đúng tham chiếu, dùng tài liệu để xác minh chính sách, không trộn dữ liệu session giữa người dùng và không truy xuất tài liệu ngoài quyền.

## Kết luận

Lịch sử hội thoại duy trì tính liên tục của một session; kho tri thức cung cấp bằng chứng nghiệp vụ có thể truy xuất và kiểm chứng. Trong Spring AI 2.1.0, Session Memory quản lý log và active view qua `SessionService`/`SessionAdvisors`, còn `VectorStore`, `DocumentRetriever` và RAG advisors phục vụ truy xuất tài liệu. Với câu hỏi follow-up, hãy đưa active history vào `Query.history()` và contextualize truy vấn trước retrieval; sau đó dùng câu hỏi gốc cùng evidence đã xác minh để sinh câu trả lời. Giữ riêng vòng đời, metadata, quyền và cách đánh giá của hai nguồn giúp Conversational RAG hiểu đúng người dùng mà vẫn trả lời dựa trên tri thức có thẩm quyền.

## Tài liệu tham khảo

- [Spring AI Reference: Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html)
- [Spring AI Reference: ChatClient Integration for Session Memory](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html)
- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference: Advisors and Memory in ChatClient](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/chatclient/advisors.html)
- [Spring AI Reference: Migrating from ChatMemory to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html)
- [Spring AI API: Query](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html)
