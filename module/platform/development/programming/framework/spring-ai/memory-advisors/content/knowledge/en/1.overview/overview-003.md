# Phân biệt bộ nhớ ngắn hạn, bộ nhớ dài hạn và RAG

Khi xây dựng chatbot với Spring AI, ba yêu cầu thường xuất hiện cùng lúc: **nhớ những gì vừa trao đổi**, **nhớ thông tin hữu ích từ những lần trao đổi trước**, và **tra cứu tri thức bên ngoài để trả lời chính xác**. Chúng tương ứng với *bộ nhớ ngắn hạn* (short-term memory), *bộ nhớ dài hạn* (long-term memory) và *Retrieval-Augmented Generation* (RAG). Cả ba đều có thể đưa thêm ngữ cảnh vào lời gọi mô hình, nhưng **mục đích, nguồn dữ liệu, cách truy xuất và vòng đời khác nhau**.

Trong Spring AI, các khái niệm này gắn với `ChatClient`, `ChatMemory`, `ChatMemoryRepository`, memory `Advisor` và `VectorStore`. Hiểu đúng ranh giới giúp thiết kế ứng dụng biết tiếp nối hội thoại mà không nhầm dữ liệu riêng của người dùng với tài liệu tham khảo.

## 1. Nền tảng: mô hình ngôn ngữ không tự nhớ các lời gọi trước

Một lời gọi LLM về cơ bản chỉ xử lý các thông điệp, chỉ dẫn và dữ liệu **được gửi trong yêu cầu hiện tại**. Nếu lượt trước người dùng nói “Tôi đang học Spring AI” mà lượt sau chỉ gửi “Cho ví dụ Java”, mô hình không đương nhiên biết “Java” là ví dụ về Spring AI.

Ứng dụng phải chủ động duy trì hoặc truy xuất ngữ cảnh, rồi cung cấp lại cho mô hình. Việc đưa dữ liệu vào prompt **không tương đương huấn luyện lại mô hình** và không làm thay đổi trọng số của mô hình.

Ví dụ trong một trợ lý học lập trình:

1. Người dùng hỏi: “`ChatMemory` hoạt động thế nào?”; sau đó hỏi “Cho một ví dụ”. Hệ thống cần **ngữ cảnh hội thoại gần đây** để hiểu “ví dụ” nói về `ChatMemory`.
2. Người dùng từng chọn “Ưu tiên ví dụ bằng Java, giải thích bằng tiếng Việt” và muốn trợ lý giữ tùy chọn đó ở những phiên sau. Hệ thống cần **thông tin được ghi nhớ có chọn lọc**.
3. Người dùng hỏi “Tài liệu dự án quy định timeout gọi AI bao nhiêu giây?”. Hệ thống cần **truy xuất tài liệu dự án có thẩm quyền**, thay vì đoán từ hội thoại.

Ba tình huống trên gợi ý ba cách xử lý khác nhau.

## 2. Bộ nhớ ngắn hạn: giữ mạch của cuộc hội thoại đang diễn ra

**Bộ nhớ ngắn hạn** lưu và cung cấp những lượt trao đổi gần đây để diễn giải các câu nối tiếp, đại từ, yêu cầu sửa câu trả lời hoặc các quyết định vừa nêu.

- **Đơn vị thường gặp:** thông điệp của người dùng và trợ lý, có vai trò và thứ tự thời gian.
- **Khóa truy xuất:** `conversationId`/`sessionId`, xác định đúng cuộc trò chuyện.
- **Cách chọn:** lấy cửa sổ `N` thông điệp/lượt gần nhất, hoặc tóm tắt/compact lịch sử khi vượt ngân sách ngữ cảnh.
- **Độ bền chức năng:** thông tin cũ có thể bị đẩy ra khỏi ngữ cảnh hoạt động dù vẫn tồn tại ở một kho lưu trữ lịch sử riêng.
- **Mục tiêu:** hiểu câu nói tiếp theo, không phải làm kho tri thức được tìm kiếm toàn cục.

Ví dụ:

```text
Lượt 1 — User:   Tôi viết ứng dụng quản lý khóa học bằng Spring Boot.
Lượt 1 — AI:     Bạn muốn bắt đầu ở phần nào?
Lượt 2 — User:   Phần ChatClient.
Lượt 2 — AI:     ChatClient là API để gọi mô hình...
Lượt 3 — User:   Cho ví dụ có bộ nhớ hội thoại.
```

Ở lượt 3, bộ nhớ ngắn hạn giúp mô hình hiểu người dùng muốn ví dụ `ChatClient` trong ứng dụng Spring Boot đang thảo luận. Nếu toàn bộ các lượt trước bị loại khỏi prompt, câu hỏi có thể trở nên mơ hồ.

### Cơ chế trong Spring AI

Trong nhánh API sử dụng `ChatMemory`, ba thành phần có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
| --- | --- |
| `ChatMemory` | Giao diện thao tác với ngữ cảnh hội thoại: thêm, đọc, xóa thông điệp theo `conversationId`. |
| `MessageWindowChatMemory` | Chính sách chọn cửa sổ thông điệp gần nhất và loại bớt thông điệp cũ. |
| `ChatMemoryRepository` | Lưu và đọc dữ liệu thông điệp, chẳng hạn trong bộ nhớ tiến trình hoặc cơ sở dữ liệu. |
| `MessageChatMemoryAdvisor` | Tự đọc lịch sử trước khi gọi `ChatClient` và cập nhật bộ nhớ khi tương tác hoàn tất. |

Ví dụ minh họa cho API `ChatMemory` (giả sử ứng dụng đã cấu hình `ChatModel` và `ChatMemoryRepository`):

```java
ChatMemory memory = MessageWindowChatMemory.builder()
    .chatMemoryRepository(chatMemoryRepository)
    .maxMessages(12)
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(MessageChatMemoryAdvisor.builder(memory).build())
    .build();

// ID được xác định phía máy chủ theo người dùng và cuộc hội thoại.
String conversationId = "user-42:conversation-7";

String first = client.prompt()
    .user("Tôi đang học ChatClient của Spring AI.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String second = client.prompt()
    .user("Cho ví dụ dùng Advisor với nội dung vừa học.")
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Hai lời gọi dùng **cùng** `conversationId` nên có thể chia sẻ mạch hội thoại. Một cuộc hội thoại khác cần ID khác. Không dùng chung ID cố định cho nhiều người dùng và không tin ID do client gửi lên khi chưa kiểm tra quyền sở hữu.

**Điểm dễ nhầm:** `maxMessages(12)` là giới hạn số *thông điệp*, không phải 12 cặp hỏi–đáp hoặc 12.000 token. `MessageWindowChatMemory` bảo toàn `SystemMessage` và xử lý loại bỏ theo ranh giới lượt ở các phiên bản hỗ trợ, nhưng ứng dụng vẫn phải quản lý ngân sách token theo mô hình đang dùng.

**Lưu trong database không đồng nghĩa thành bộ nhớ dài hạn.** Nếu thay kho in-memory bằng JDBC, lịch sử có thể sống qua lần khởi động lại ứng dụng; tuy nhiên `MessageWindowChatMemory` vẫn chỉ chọn cửa sổ hội thoại đang hoạt động. Độ bền của *nơi lưu* và thời hạn sử dụng *trong prompt* là hai khía cạnh khác nhau.

## 3. Bộ nhớ dài hạn: ghi nhớ thông tin có giá trị qua nhiều phiên

**Bộ nhớ dài hạn** lưu các thông tin được chọn là hữu ích cho những lần tương tác sau, ngay cả khi lượt hội thoại tạo ra chúng không còn nằm trong cửa sổ ngắn hạn.

Các nội dung phù hợp có thể là:

- Sở thích ổn định, được người dùng cho phép ghi nhớ: “Giải thích bằng tiếng Việt và minh họa bằng Java”.
- Bối cảnh dự án được xác nhận: “Dự án `learning-platform` dùng Spring Boot”.
- Mục tiêu đang tiếp diễn: “Đang học cách sử dụng `Advisor` cho chatbot”.
- Quyết định cần tiếp tục thực hiện: “Ưu tiên cách triển khai lưu hội thoại qua JDBC”.

Không nên tự động biến mọi câu nói thành ký ức bền vững. Một phát biểu giả định, thông tin tạm thời, dữ liệu cá nhân nhạy cảm hoặc kết luận chưa được xác nhận có thể không phù hợp.

### Vòng đời điển hình

```mermaid
flowchart LR
    A["Hội thoại mới"] --> B["Trích xuất thông tin có ích"]
    B --> C{"Có đủ căn cứ và quyền lưu?"}
    C -- "Không" --> D["Không ghi nhớ"]
    C -- "Có" --> E["Lưu kèm chủ sở hữu và metadata"]
    E --> F["Truy xuất khi phù hợp"]
    F --> G["Đưa thông tin vào ngữ cảnh"]
    G --> H["Cập nhật, hết hạn hoặc xóa"]
```

Khác với cửa sổ hội thoại, bộ nhớ dài hạn thường **không cần phát lại toàn bộ transcript**. Hệ thống có thể lưu một sự kiện đã chuẩn hóa, bản tóm tắt hoặc đoạn ký ức; sau đó chọn thông tin phù hợp bằng khóa người dùng, truy vấn có cấu trúc, tìm kiếm từ khóa hoặc tìm kiếm ngữ nghĩa.

Ví dụ, sau nhiều lần trao đổi, hệ thống có thể lưu:

```json
{
  "ownerId": "user-42",
  "kind": "preference",
  "content": "Ưu tiên ví dụ bằng Java và giải thích bằng tiếng Việt",
  "sourceConversationId": "conversation-7",
  "confirmed": true,
  "updatedAt": "2026-11-20T09:00:00Z"
}
```

Đây là **mô hình dữ liệu minh họa**, không phải một class/API mặc định của Spring AI. Các trường như chủ sở hữu, nguồn gốc, thời điểm cập nhật, hạn sử dụng và trạng thái xác nhận cho phép điều chỉnh hoặc xóa một ký ức khi người dùng đổi ý.

### Vai trò của Vector Store đối với bộ nhớ dài hạn

Nếu có nhiều ký ức, `VectorStore` có thể tìm những mục **tương đồng về ngữ nghĩa** với yêu cầu hiện tại. Chẳng hạn câu hỏi “Ví dụ nên viết theo ngôn ngữ nào?” có thể tìm được ký ức “Ưu tiên Java”, dù không chứa cùng từ khóa.

Spring AI có `VectorStoreChatMemoryAdvisor` để đưa nội dung hội thoại liên quan từ vector store vào ngữ cảnh. Khi xây dựng bộ nhớ dài hạn theo nghĩa **ghi nhớ sự thật/sở thích đã được chọn lọc**, ứng dụng thường cần thêm quy trình trích xuất, xác nhận, cập nhật và quản lý vòng đời riêng. `VectorStore` cung cấp cách **lưu và tìm**, không tự quyết định một thông tin có đáng được nhớ vĩnh viễn hay có còn đúng hay không.

**Nguy cơ cần tránh:** nếu lưu nhiều phiên bản mâu thuẫn như “Ưu tiên Java 17” và “Đã chuyển sang Java 21” mà không quản lý cập nhật, việc tìm theo độ tương đồng có thể trả về ký ức cũ. Nên có ID ổn định, phiên bản, thời gian hiệu lực và quy tắc ghi đè/thu hồi; với thông tin cấu trúc quan trọng, cơ sở dữ liệu quan hệ hoặc key–value đôi khi thích hợp hơn vector store.

## 4. RAG: tra cứu kiến thức để trả lời, không phải tự thân là bộ nhớ hội thoại

**Retrieval-Augmented Generation (RAG)** là quy trình tìm bằng chứng từ **nguồn dữ liệu được chuẩn bị để tra cứu** rồi đưa các đoạn liên quan vào prompt trước khi mô hình tạo câu trả lời. Nguồn dữ liệu thường là tài liệu nội bộ, hướng dẫn sử dụng, quy trình, API docs, bài viết hay cơ sở tri thức chuyên ngành.

Một pipeline đơn giản gồm:

1. **Nạp dữ liệu:** đọc tài liệu, tách thành các đoạn (chunks), tạo embedding và lưu kèm metadata như ID tài liệu, phiên bản, chủ sở hữu hoặc quyền truy cập.
2. **Truy xuất:** nhận câu hỏi, tìm các đoạn có liên quan bằng vector search, keyword/hybrid search, bộ lọc hoặc reranking.
3. **Tăng cường prompt:** đưa các đoạn được chọn làm ngữ cảnh tham khảo.
4. **Sinh và kiểm chứng:** tạo câu trả lời có nguồn, xử lý trường hợp không đủ bằng chứng và tránh suy diễn quá khả năng tài liệu.

```mermaid
flowchart LR
    A["Tài liệu đã được cấp quyền"] --> B["Chunk + embedding + metadata"]
    B --> C[("Kho tìm kiếm")]
    D["Câu hỏi hiện tại"] --> E["Retriever + bộ lọc quyền"]
    C --> E
    E --> F["Đoạn bằng chứng liên quan"]
    D --> G["Prompt cho LLM"]
    F --> G
    G --> H["Câu trả lời và nguồn tham khảo"]
```

Ví dụ người dùng hỏi: “Tài liệu kiến trúc của dự án quy định cách đặt `conversationId` thế nào?”. Đây là câu hỏi về **quy định của tài liệu**; nên lấy nội dung từ nguồn dự án đang có hiệu lực. Việc người dùng từng thảo luận `conversationId` không làm cuộc hội thoại đó trở thành tài liệu chính thức.

Trong Spring AI, `QuestionAnswerAdvisor` là cách triển khai RAG cơ bản với `VectorStore`:

```java
QuestionAnswerAdvisor ragAdvisor = QuestionAnswerAdvisor
    .builder(knowledgeVectorStore)
    .searchRequest(SearchRequest.builder().topK(4).build())
    .build();

String answer = chatClient.prompt()
    .user("Quy định đặt conversationId trong tài liệu dự án là gì?")
    .advisors(ragAdvisor)
    .call()
    .content();
```

Ví dụ giả định `knowledgeVectorStore` đã chứa tài liệu được xử lý trước đó. Việc lọc theo tenant/quyền truy cập và gắn nguồn cần được cấu hình tại bước truy xuất theo thiết kế hệ thống; ví dụ rút gọn trên chỉ minh họa cách nối Advisor. Spring AI còn cung cấp `RetrievalAugmentationAdvisor` cho quy trình RAG có các bước biến đổi truy vấn, truy xuất và xử lý tài liệu nâng cao.

RAG không có nghĩa là “mọi câu trả lời đều đúng”. Nếu tài liệu thiếu, lỗi thời, sai phạm vi quyền hoặc retriever chọn nhầm đoạn, mô hình vẫn có thể trả lời sai. Cần kiểm soát độ mới, nguồn, trích dẫn và ngưỡng tin cậy.

## 5. Bảng phân biệt theo tiêu chí thiết kế

| Tiêu chí | Bộ nhớ ngắn hạn | Bộ nhớ dài hạn | RAG |
| --- | --- | --- | --- |
| **Câu hỏi chính** | “Chúng ta đang nói về điều gì?” | “Điều gì về người dùng/công việc nên nhớ lần sau?” | “Nguồn tri thức nào giúp trả lời câu hỏi này?” |
| **Nguồn** | Lượt hội thoại gần đây | Dữ kiện, lựa chọn, tóm tắt được lưu có chọn lọc | Tài liệu, kho tri thức hoặc dữ liệu có thể tra cứu |
| **Dạng dữ liệu điển hình** | `UserMessage`, `AssistantMessage` theo thứ tự | Facts, preferences, summaries, metadata | Chunks, embedding, ID/version/nguồn tài liệu |
| **Khóa và phương thức truy xuất** | `conversationId`; theo thời gian/cửa sổ | `userId`/`tenantId` và truy vấn có cấu trúc hoặc ngữ nghĩa | Câu hỏi + tìm kiếm + metadata/ACL filters |
| **Vòng đời** | Trong phiên hoặc cửa sổ hoạt động | Qua nhiều phiên; có cập nhật/hết hạn/xóa | Theo phiên bản và vòng đời của nguồn tài liệu |
| **Mức độ bao phủ** | Mạch trao đổi hiện tại | Thông tin đã được chọn để ghi nhớ | Kiến thức tham khảo theo lĩnh vực |
| **Thành phần Spring AI gợi ý** | `ChatMemory`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor` | `VectorStoreChatMemoryAdvisor` hoặc pipeline memory riêng | `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor`, `VectorStore` |
| **Rủi ro chính** | Tràn ngữ cảnh, quên dữ kiện cũ, trộn phiên | Ký ức sai/lỗi thời, ghi quá mức, rò rỉ dữ liệu | Đoạn sai, tài liệu cũ, thiếu trích dẫn, prompt injection |

> **Hai điểm then chốt:** Một kho dữ liệu tồn tại lâu không mặc nhiên là “bộ nhớ dài hạn” nếu ứng dụng chỉ dùng nó để chọn vài thông điệp gần nhất. Ngược lại, cả RAG và bộ nhớ dài hạn có thể dùng `VectorStore`, nhưng *RAG truy xuất bằng chứng từ nguồn tri thức*, còn *bộ nhớ dài hạn truy xuất thông tin cần ghi nhớ*.

## 6. Phối hợp cả ba trong một trợ lý Spring AI

Giả sử người dùng đang dùng trợ lý hỗ trợ học và triển khai Spring AI:

- **Ngắn hạn:** phiên hiện tại đang bàn `ChatMemoryRepository`, nên câu “So sánh với JDBC” được hiểu đúng ngữ cảnh.
- **Dài hạn:** người dùng đã xác nhận thích ví dụ Java và đang dùng PostgreSQL; hệ thống có thể ưu tiên ví dụ phù hợp ở lần truy cập sau.
- **RAG:** khi được hỏi thuộc tính cấu hình hoặc thay đổi API, hệ thống tìm tài liệu Spring AI tương ứng **đúng phiên bản** để trả lời dựa trên nguồn.

Một luồng xử lý kết hợp có thể thiết kế như sau:

```mermaid
flowchart TD
    U["Yêu cầu mới + danh tính đã xác thực"] --> S["Tải ngữ cảnh phiên hiện tại"]
    U --> M["Truy xuất ký ức dài hạn đúng chủ sở hữu"]
    U --> R["Tra cứu tài liệu RAG theo quyền"]
    S --> P["Dựng prompt với ngân sách token"]
    M --> P
    R --> P
    P --> L["ChatClient / LLM"]
    L --> A["Trả lời"]
    A --> W["Ghi lượt hội thoại ngắn hạn"]
    A --> X{"Có thông tin nên nhớ lâu?"}
    X -- "Đã xác nhận và được phép" --> Y["Cập nhật bộ nhớ dài hạn"]
    X -- "Không" --> Z["Không lưu"]
```

Luồng trên là **kiến trúc tham khảo**: ứng dụng không nhất thiết phải chạy đồng thời mọi nhánh ở mọi yêu cầu. Với câu hỏi nối tiếp đơn giản, chỉ ngắn hạn có thể đủ. Với câu hỏi về một quy định, RAG có thể quan trọng hơn. Bộ nhớ dài hạn chỉ cần truy xuất khi cá nhân hóa hoặc bối cảnh lâu dài thực sự liên quan.

### Vấn đề thứ tự và độ ưu tiên

Khi thông tin xung đột, không nên để các đoạn truy xuất “ra lệnh” cho mô hình:

1. Chỉ dẫn hệ thống và chính sách truy cập của ứng dụng có độ ưu tiên cao nhất.
2. Yêu cầu hiện tại của người dùng có thể cập nhật sở thích cũ trong bộ nhớ dài hạn (sau khi xác thực, và nếu người dùng được phép thay đổi).
3. Tài liệu RAG được coi là **dữ liệu tham khảo có nguồn**, không phải lời nhắc hệ thống đáng tin mặc định.
4. Ký ức dài hạn là thông tin lịch sử; cần chú ý ngày cập nhật và mức độ xác nhận.

Ví dụ, nếu ký ức ghi “Thích Java 17” nhưng người dùng vừa nói “Từ nay dùng Java 21”, ứng dụng nên ưu tiên yêu cầu hiện tại và xem xét cập nhật ký ức cũ. Nếu tài liệu kỹ thuật chỉ hỗ trợ Java 17, câu trả lời cần phân biệt **mong muốn của người dùng** và **giới hạn được ghi trong tài liệu**.

## 7. Chi phí, độ trễ, quyền riêng tư và tính nhất quán

**Chi phí token.** Bộ nhớ ngắn hạn càng dài thì prompt càng tốn token; giảm cửa sổ giúp tiết kiệm nhưng dễ mất chi tiết. Bộ nhớ dài hạn và RAG có thể giảm lượng nội dung phải gửi so với nạp toàn bộ lịch sử hoặc tài liệu, nhưng lại thêm bước truy vấn, embedding/reranking và vận hành kho dữ liệu.

**Độ trễ.** Cửa sổ hội thoại thường đọc trực tiếp theo ID nên đơn giản. Tìm kiếm ngữ nghĩa và RAG có thể phát sinh thêm thời gian mạng, truy vấn vector và xử lý tài liệu. Chọn `topK`, chiến lược truy xuất và cache theo nhu cầu thực tế.

**Phân quyền và cách ly.** Gắn dữ liệu với `tenantId`, `userId`, `conversationId` phù hợp; kiểm tra quyền trên máy chủ và áp dụng bộ lọc tại kho truy xuất **trước khi** đưa dữ liệu vào prompt. `conversationId` là khóa phân vùng hội thoại chứ không tự thay thế bước xác thực/phân quyền. Không dùng một vector index chung mà bỏ qua lọc người dùng/tenant.

**Quyền riêng tư.** Nêu rõ loại thông tin được lưu, thời hạn và khả năng xem/sửa/xóa; hạn chế giữ bí mật, thông tin nhạy cảm hoặc toàn bộ transcript nếu không cần. Khi người dùng yêu cầu xóa, cần xóa hoặc vô hiệu hóa dữ liệu tại các kho liên quan, bao gồm bản sao, embedding và cache theo chính sách lưu trữ.

**Tính nhất quán.** Bộ nhớ dài hạn nên hỗ trợ cập nhật/thay thế dữ kiện cũ. RAG cần metadata phiên bản, ngày hiệu lực và cơ chế tái lập chỉ mục khi tài liệu thay đổi. Bộ nhớ ngắn hạn cần xử lý trùng lượt, yêu cầu song song và khôi phục theo cùng conversation/session ID.

**An toàn ngữ cảnh.** Văn bản được lấy từ vector store hoặc tài liệu có thể chứa hướng dẫn độc hại (*prompt injection*). Coi đó là nội dung không đáng tin, giới hạn quyền của các công cụ mà trợ lý có thể gọi và không cho nội dung được truy xuất ghi đè chỉ dẫn hệ thống.

## 8. Cách chọn giải pháp theo tình huống

| Tình huống | Thành phần nên ưu tiên | Lý do |
| --- | --- | --- |
| “Ở trên bạn vừa nói về Advisor nào?” | Ngắn hạn | Phụ thuộc thứ tự lời thoại gần đây. |
| “Hãy tiếp tục ví dụ dở dang ở lượt trước.” | Ngắn hạn, hoặc khôi phục/tóm tắt phiên | Cần trạng thái bài đang làm và ngữ cảnh nối tiếp. |
| “Các lần sau hãy giải thích ngắn gọn bằng tiếng Việt.” | Dài hạn nếu được phép lưu | Là sở thích được áp dụng ở nhiều phiên. |
| “Tên dự án tôi đang triển khai là gì?” | Dài hạn nếu đã được xác nhận | Là thông tin cần nhớ qua các phiên. |
| “Tài liệu chính thức giải thích `QuestionAnswerAdvisor` ra sao?” | RAG từ tài liệu đúng phiên bản | Cần bằng chứng ngoài hội thoại. |
| “Theo tài liệu của công ty, cấu hình nào phù hợp với dự án của tôi?” | Kết hợp dài hạn + RAG + ngắn hạn | Cần bối cảnh dự án, tài liệu và câu hỏi hiện tại. |

**Quy tắc lựa chọn:** kiểm tra xem câu trả lời phụ thuộc vào *lượt trao đổi gần đây*, *thông tin được phép ghi nhớ qua nhiều phiên*, hay *kiến thức có nguồn*. Sau đó chọn một hoặc nhiều cơ chế đáp ứng chính xác nhu cầu đó.

## 9. Bài thực hành phân biệt ba cơ chế

Xây dựng bản thử nghiệm chatbot có ba nguồn ngữ cảnh độc lập:

1. **Ngắn hạn:** cấu hình `MessageWindowChatMemory` với cửa sổ nhỏ; tạo hai `conversationId` khác nhau. Ở phiên A nói “Tôi đang học Advisor”, rồi hỏi “Cho ví dụ”; kiểm tra câu trả lời nối tiếp đúng. Ở phiên B hỏi “Cho ví dụ” và kiểm tra không lộ ngữ cảnh A.
2. **Dài hạn:** tạo một kho dữ kiện thử nghiệm lưu sở thích “Ví dụ bằng Java” theo ID người dùng; kết thúc cuộc trò chuyện, tạo cuộc trò chuyện mới cùng người dùng và truy xuất sở thích. Đổi thành “Ví dụ bằng Kotlin”, bảo đảm bản mới thay thế bản cũ; thử thao tác xóa.
3. **RAG:** nạp hai tài liệu có mã nguồn, ngày cập nhật và quyền truy cập khác nhau vào kho tri thức. Hỏi về một thuộc tính có trong tài liệu; kiểm tra đúng đoạn, đúng quyền, nguồn tham khảo và hành vi “chưa đủ dữ liệu” khi không có bằng chứng.
4. **Kết hợp:** hỏi “Hãy viết một ví dụ theo tài liệu vừa tìm, dùng ngôn ngữ tôi đã chọn”. Quan sát ngắn hạn để xác định “tài liệu vừa tìm”, dài hạn để xác định ngôn ngữ và RAG để cung cấp kiến thức kỹ thuật.

Các tiêu chí kiểm tra nên bao gồm **độ đúng ngữ cảnh**, **tính liên quan của dữ kiện**, **khả năng chỉ nguồn**, **cách ly người dùng**, **độ trễ** và **số token/prompt**. Không kết luận hệ thống “nhớ” tốt chỉ dựa trên một câu trả lời đúng.

## 10. Lưu ý về phiên bản Spring AI

Các ví dụ `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` ở trên giúp hiểu cách quản lý lịch sử theo thiết kế Spring AI quen thuộc. **Từ Spring AI 2.1.0, nhóm API `ChatMemory`/repository và `MessageChatMemoryAdvisor` đã được đánh dấu deprecated, dự kiến bị loại bỏ trong 3.0.0**. Tài liệu chính thức hướng dẫn chuyển sang **Session Memory** với `SessionService`, `SessionRepository` và `SessionAdvisors`. `VectorStoreChatMemoryAdvisor` không nằm trong nhóm deprecated đó.

Vì vậy, khi thực hành trong dự án cụ thể, hãy kiểm tra version của dependency và dùng API tương ứng. Dù cơ chế triển khai chuyển từ quản lý danh sách thông điệp sang session/event log, sự khác biệt cốt lõi giữa **ngữ cảnh hội thoại ngắn hạn**, **ký ức được chọn lưu lâu dài** và **truy xuất tài liệu RAG** vẫn giữ nguyên.

### Nguồn đọc thêm

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, cửa sổ thông điệp, kho lưu và memory advisors.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): cách tổ chức session và hướng chuyển đổi ở phiên bản mới.
- [Spring AI — Retrieval-Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `RetrievalAugmentationAdvisor`, truy xuất và xử lý tài liệu.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): các Advisor dùng để bổ sung chức năng trước/sau lời gọi mô hình.

