# Phân bổ cửa sổ ngữ cảnh cho chỉ dẫn, lịch sử, RAG, công cụ và đầu ra

> **Chương:** Ngân sách ngữ cảnh  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Phạm vi:** Thiết kế ngân sách token khi sử dụng `ChatClient` với `ChatMemory`, `ChatMemoryRepository`, các Advisor, Vector Store (RAG), tool calling và đầu ra của mô hình. Bài học chú trọng quyền riêng tư, chi phí và tính nhất quán.

## 1. Bối cảnh: một prompt không chỉ chứa câu hỏi

Một gia sư AI cho người học Java nhận yêu cầu:

> “Hãy giải thích sự khác nhau giữa ChatMemoryRepository và bộ nhớ ngữ nghĩa; dựa vào lịch sử tôi đã hỏi, trích dẫn tài liệu và viết ví dụ Java.”

Trước khi phản hồi, ứng dụng có thể phải cung cấp:

- **Chỉ dẫn bắt buộc:** vai trò gia sư, quy tắc bảo mật, định dạng câu trả lời.
- **Câu hỏi hiện tại:** nội dung người dùng vừa gửi, có thể kèm đoạn mã Java.
- **Lịch sử hội thoại:** message được `MessageChatMemoryAdvisor` đọc từ `ChatMemory` theo ID.
- **Tài liệu RAG:** các chunk được truy xuất từ `VectorStore` qua `QuestionAnswerAdvisor`.
- **Định nghĩa công cụ:** tên, mô tả và JSON schema của những tool được phép.
- **Kết quả công cụ:** nội dung tool trả về trong những vòng gọi model tiếp theo.
- **Đầu ra:** khoảng token dự trữ để mô hình sinh câu trả lời hoặc JSON hợp lệ.

Tất cả đều có thể ảnh hưởng tới mức sử dụng token. Nếu chỉ giới hạn lịch sử mà không tính RAG hoặc định nghĩa tool, một request vẫn có thể vượt khả năng xử lý của model. Ngược lại, một prompt chưa vượt giới hạn vẫn có thể chứa quá nhiều ngữ cảnh không liên quan, gây tăng độ trễ, chi phí và làm giảm chất lượng trả lời.

**Mục tiêu:** phân bổ từng phần có chủ đích, cắt giảm đúng nội dung, giữ đủ không gian đầu ra và kiểm chứng mức tiêu thụ thực tế.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Giải thích context window, input tokens, output reserve và margin.
2. Lập một bảng chia token cho instruction, user, ChatMemory, RAG, tool definitions, tool results và đầu ra.
3. Phân biệt `maxMessages` với giới hạn token thực tế.
4. Ước lượng token, đo `Usage` và hiệu chỉnh ngân sách theo model/provider.
5. Giới hạn chunk RAG và tool result mà không làm mất quyền truy cập hoặc định dạng quan trọng.
6. Thiết kế kiểm tra sau Advisor và tính lại ngân sách khi tool loop gọi model nhiều lần.
7. Xử lý lịch sử dài, tóm tắt, streaming, lỗi vượt context, dữ liệu nhạy cảm và cập nhật đồng thời.

## 2. Cửa sổ ngữ cảnh và các loại giới hạn

Cửa sổ ngữ cảnh là dung lượng token mà một model hoặc endpoint có thể xử lý trong một lần suy luận, theo quy tắc của nhà cung cấp. Không được giả định mọi model đều có cùng kích thước hoặc cách tính.

Một biểu thức hữu ích cho bước lập ngân sách:

\[
T_{\mathrm{system}}+T_{\mathrm{user}}+T_{\mathrm{history}}+
T_{\mathrm{RAG}}+T_{\mathrm{tool\_schemas}}+
T_{\mathrm{tool\_results}}+T_{\mathrm{output}}+
T_{\mathrm{margin}}\leq T_{\mathrm{limit}}
\]

| Nhóm | Nội dung ví dụ | Có thể thay đổi? |
| --- | --- | --- |
| System/instructions | System prompt, quy tắc bảo mật, output format | Chỉ thay theo thiết kế được duyệt; không bỏ policy |
| User | Câu hỏi, đoạn mã hiện tại | Có thể chia tác vụ, không âm thầm cắt |
| History | Message được Memory Advisor chọn | Chọn lượt, tóm tắt hoặc rút gọn |
| RAG | Các đoạn tài liệu có nguồn và đã phân quyền | Lọc, rerank, giới hạn token |
| Tool schemas | Mô tả và JSON schema của các tool | Chỉ gắn tool cần cho tác vụ |
| Tool results | JSON, văn bản trả từ công cụ | Phân trang, chọn trường, tóm tắt có nguồn |
| Output reserve | Token để mô hình sinh câu trả lời | Đặt trước, phù hợp yêu cầu |
| Safety margin | Dự phòng overhead và sai số ước lượng | Không nên triệt tiêu |

Công thức trên là **mô hình kế hoạch**, không phải phép đếm chính thức của provider. Một số model công bố riêng giới hạn input, giới hạn output và giới hạn tổng; có thể có token suy luận, cấu trúc role, multimodal và những quy tắc tính không thấy trong plain text.

### 2.1. Phân biệt các giới hạn

- **Context limit:** kích thước thông tin được phép xử lý trong một lượt gọi model.
- **Input token limit:** giới hạn token đầu vào nếu provider quy định riêng.
- **Output limit:** trần số token mô hình được phép sinh; cũng có thể phụ thuộc model và endpoint.
- **Token budget của ứng dụng:** chính sách nội bộ về số token được chi tiêu cho một yêu cầu.
- **Rate limit/quota:** hạn mức request hoặc token theo thời gian, không đồng nghĩa context window.
- **Ngân sách tiền:** tổng chi phí input, output, embeddings, tool và các lượt retry.

Một yêu cầu vẫn có thể dưới context limit nhưng vượt ngân sách chi phí; hoặc chưa hết quota hằng ngày nhưng gửi một prompt quá dài thì vẫn bị từ chối.

### 2.2. Không đếm token từ số từ hoặc ký tự

Số token phụ thuộc tokenizer của model, ngôn ngữ, văn bản tiếng Việt, JSON, source code, role markers và nội dung đa phương thức. Quy tắc như “1 token = 1 từ” hoặc “4 ký tự = 1 token” chỉ là phỏng đoán, không nên dùng làm bước xác nhận cuối.

Ngoài phần văn bản, tool schema và định dạng provider có thể thêm overhead. Vì thế cần **ước lượng bằng tokenizer tương thích, để margin và đo usage thực tế**.

## 3. Ví dụ ngân sách 32.000 token

Giả sử một model có **giới hạn tổng 32.000 token theo giả định minh họa**. Ta muốn giữ chỗ cho câu trả lời dài và một số công cụ.

| Thành phần | Số token dự trù |
| --- | ---: |
| Chỉ dẫn và policy | 1.800 |
| Câu hỏi hiện tại | 1.200 |
| Lịch sử ChatMemory | 8.500 |
| Tài liệu RAG | 10.500 |
| Định nghĩa công cụ | 3.200 |
| Đầu ra dự trữ | 4.200 |
| Margin | 2.600 |
| **Tổng** | **32.000** |

\[
1\,800+1\,200+8\,500+10\,500+3\,200+4\,200+2\,600=32\,000
\]

~~~mermaid
flowchart LR
    C["Context budget 32.000"]
    S["Instructions 1.800"]
    U["Current user 1.200"]
    H["History 8.500"]
    R["RAG 10.500"]
    T["Tools 3.200"]
    O["Output 4.200"]
    M["Margin 2.600"]
    C --> S
    C --> U
    C --> H
    C --> R
    C --> T
    C --> O
    C --> M
~~~

Những số này là **trần cấp phát**, không phải mục tiêu buộc phải dùng hết. Nếu RAG chỉ có 2.000 token liên quan, không nên lấy thêm tài liệu kém chất lượng chỉ để lấp phần trống.

Khi tool thực thi và trả kết quả, **ngân sách vòng tiếp theo phải bao gồm tool results**; không coi 3.200 token của tool schemas là tổng chi phí mọi vòng tool calling.

### 3.1. Thay đổi phân bổ theo tác vụ

| Loại tác vụ | Ưu tiên | Có thể giảm |
| --- | --- | --- |
| Định nghĩa ngắn | Instructions, user, output ngắn | History/RAG/tool không cần |
| Hội thoại tiếp nối | Lượt gần, fact hiện hành | Các lượt cũ lặp ý |
| Hỏi đáp tài liệu | RAG có nguồn, citation, output | Chunk không chứa đáp án |
| Sửa mã Java | Source code, chỉ dẫn, output | Lịch sử không liên quan |
| Truy vấn hệ thống | Tool cần thiết và chỗ cho kết quả | Tool không liên quan |
| Sinh JSON | Schema/định dạng và output đủ lớn | Context dư không cần |

**Không cắt policy bảo mật hoặc câu hỏi hiện tại chỉ để giữ nhiều lịch sử/RAG hơn.** Nếu nội dung bắt buộc đã vượt giới hạn, cần chia bài toán hoặc chọn mô hình phù hợp.

## 4. Thứ tự ưu tiên khi phải cắt giảm

Một chính sách giảm token nhất quán thường đi theo thứ tự:

1. Giữ nguyên chỉ dẫn bắt buộc và kiểm soát quyền.
2. Giữ câu hỏi hiện tại, hoặc chia nhỏ tác vụ một cách minh bạch.
3. Dự trữ đầu ra đủ hoàn thành yêu cầu.
4. Chỉ khai báo những tool thực sự cần và được phép.
5. Giữ các lượt hội thoại gần, còn hiệu lực và đầy đủ ranh giới.
6. Chọn RAG có nguồn, đúng tenant/ACL, gần nội dung câu hỏi.
7. Bỏ các đoạn lặp, tài liệu lỗi thời và metadata không cần trong prompt.
8. Nếu vẫn không vừa, chuyển sang xử lý nhiều bước thay vì cắt bừa.

Đây là thứ tự tham khảo, không phải công thức bất biến. Với câu hỏi dựa trên tài liệu pháp lý, tài liệu RAG được phép có thể cần ưu tiên cao hơn history. Nhưng **quyền truy cập phải được xác nhận trước khi truy xuất**, bất kể ngân sách.

### 4.1. Các kỹ thuật phù hợp

| Kỹ thuật | Khi hữu ích | Rủi ro |
| --- | --- | --- |
| Giữ N lượt gần | Chat tiếp nối | Mất fact cũ quan trọng |
| Tóm tắt lịch sử xa | Hội thoại nhiều trăm lượt | Sai hoặc mất chi tiết |
| Rerank RAG | Nhiều chunk cùng chủ đề | Chi phí xử lý bổ sung |
| Giới hạn `topK` | Giảm số kết quả vector | Không giới hạn token từng chunk |
| Giới hạn kích thước chunk | Tránh đoạn quá dài | Có thể mất nguồn/bối cảnh |
| Khử trùng | Cùng đoạn được lấy bởi nhiều Advisor | Có thể loại nhầm đoạn cần |
| Lọc tool | Schema mặc định quá nhiều | Tool bị loại không thể gọi |
| Phân trang tool | Kết quả hàng nghìn bản ghi | Phải quản lý truy vấn tiếp nối |
| Chọn model khác | Nội dung cần thiết không thể chia | Chi phí và data policy khác |

## 5. ChatMemory: maxMessages không phải maxTokens

`MessageWindowChatMemory` của Spring AI giữ cửa sổ theo **số message**. Theo tài liệu hiện hành, mặc định là 20; việc eviction có thể bảo toàn system message và tránh cắt giữa lượt hội thoại.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository repository =
        new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(12)
        .build();
~~~

`maxMessages(12)` **không đồng nghĩa** 12 lượt hỏi–đáp, 12.000 token hoặc một prompt dưới giới hạn model.

Ví dụ một message chứa 15.000 token mã Java vẫn là **một message**. Ngoài ra, Memory Advisor chỉ là một trong nhiều nguồn đưa dữ liệu vào prompt; RAG, tool definitions và câu hỏi hiện tại vẫn tiêu tốn token riêng.

### 5.1. Lịch sử được gửi và lịch sử được lưu

Phân biệt:

- **Lịch sử nghiệp vụ**: toàn bộ các tin đã trao đổi, nếu ứng dụng có yêu cầu lưu và xem lại.
- **Bộ nhớ ChatMemory**: những message còn được chính sách cửa sổ quản lý cho `conversationId`.
- **View prompt**: những message thực sự được chọn để mô hình đọc trong một lần gọi.

Với `MessageWindowChatMemory`, thay đổi cửa sổ có thể dẫn đến repository lưu snapshot rút gọn. Tăng `maxMessages` sau khi đã loại bỏ message cũ **không khôi phục chúng**.

Nếu sản phẩm cần lịch sử đầy đủ để audit, nên dùng event log hoặc kho lịch sử riêng. Không ghi đè repository chỉ để làm gọn một prompt nếu việc ấy phá hủy bản ghi cần giữ.

### 5.2. Cách chọn history theo token

1. Lấy các message thuộc conversation ID đã xác thực.
2. Ước lượng số token mỗi message/lượt.
3. Giữ lượt gần nhất **trọn vẹn** trước, thay vì cắt riêng assistant reply khỏi user message.
4. Giảm lượt cũ nếu hết ngân sách.
5. Khi cần, dùng tóm tắt có nguồn hoặc retrieval dài hạn để phục hồi fact cũ.
6. Không tự biến dữ liệu lịch sử không đáng tin thành system instructions.
7. Kiểm lại tổng token sau khi Memory Advisor đưa nội dung vào prompt.

Nếu một lượt chứa tool result và quá dài, có thể cần tóm tắt kết quả được phép hoặc phân trang; không cắt JSON tùy tiện.

### 5.3. Lưu ý nâng cấp API

Spring AI ghi nhận `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` **deprecated từ 2.1.0**, dự kiến loại bỏ ở 3.0.0; ứng dụng mới được hướng sang **Session Memory**. Session Memory tách log sự kiện và view dùng làm prompt, phù hợp với việc rút gọn ngữ cảnh mà vẫn giữ bản ghi gốc. Bài này vẫn sử dụng ChatMemory vì đó là phạm vi module.

## 6. RAG: lấy đúng tài liệu trước, chọn theo token sau

`QuestionAnswerAdvisor` có thể truy xuất tài liệu từ Vector Store và bổ sung vào nội dung câu hỏi. Ví dụ:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                QuestionAnswerAdvisor.builder(vectorStore)
                        .searchRequest(SearchRequest.builder()
                                .topK(4)
                                .similarityThreshold(0.70d)
                                .build())
                        .build())
        .build();
~~~

`chatModel` và `vectorStore` là các thành phần đã được cấu hình trước. Ví dụ giới hạn **số kết quả** và **độ tương đồng**, chưa phải công cụ giới hạn token.

Bốn chunk mỗi chunk 5.000 token vẫn có thể tạo phần RAG 20.000 token. Vì thế cần thêm bước:

- Áp dụng **tenant/ACL filter** từ backend trước khi truy hồi.
- Rerank theo khả năng chứa đáp án, không chỉ cùng chủ đề.
- Giảm trùng giữa chunk, tài liệu và lịch sử.
- Ước tính token của đoạn cuối thực sự đưa vào prompt, gồm citation/header.
- Chọn theo ngân sách RAG riêng.
- Khi một chunk quá dài, chọn đoạn hữu ích hoặc tạo tóm tắt có nguồn.

Ví dụ giới hạn RAG 4.000 token:

~~~text
Chunk R1: 1.600 tokens, trả lời trực tiếp    -> chọn
Chunk R2: 1.300 tokens, ví dụ bổ sung        -> chọn
Chunk R3: 2.200 tokens, lặp R1              -> bỏ
Chunk R4:   800 tokens, định nghĩa mới      -> chọn
Tổng được chọn: 3.700 tokens
Dự phòng:       300 tokens
~~~

`topK(4)` không có nghĩa 4.000 token. Cần đo nội dung cuối và điều chỉnh bằng giới hạn riêng.

### 6.1. Không nhầm memory retrieval với RAG tài liệu

`MessageChatMemoryAdvisor` lấy các message gần nhất từ ChatMemory; `QuestionAnswerAdvisor` lấy tài liệu phục vụ trả lời. `VectorStoreChatMemoryAdvisor` lấy những ký ức hội thoại gần nghĩa từ Vector Store theo conversation ID của nó.

Nếu gắn nhiều Advisor lên cùng ChatClient, cần kiểm tra nội dung bị chèn lặp, thời điểm ghi và filter quyền riêng cho từng nguồn. Một tham số `conversationId` trong Advisor context **không tự áp dụng cho mọi truy vấn RAG tùy chỉnh**.

### 6.2. Filter quyền quan trọng hơn giới hạn token

Dữ liệu thuộc tenant khác dù liên quan và rất ngắn cũng không được phép đưa vào prompt. Spring AI hỗ trợ `QuestionAnswerAdvisor.FILTER_EXPRESSION` để chọn filter per-request; filter phải được backend dựng từ user/tenant và quyền truy cập đã xác thực, không cho client tùy ý cung cấp điều kiện bỏ qua ACL.

## 7. Tool calling: tính cả schema và kết quả

Ngay cả khi model chưa sử dụng tool, định nghĩa tool vẫn có thể chiếm token vì model cần đọc tên, mô tả, JSON schema và các quy định về tham số.

Một ứng dụng có nhiều tool như tra tiến độ khóa học, lịch thi, bài tập và thông tin sinh viên không nên gắn hết tool vào mọi request.

~~~java
String answer = chatClient.prompt()
        .user("Cho tôi xem tiến độ học Java")
        .tools(progressTools)
        .call()
        .content();
~~~

`progressTools` là đối tượng có phương thức `@Tool` hợp lệ, hoặc các callback/provider theo cấu hình. `defaultTools(...)` áp dụng mặc định; `.tools(...)` theo request **được thêm vào**, không nhất thiết thay thế default tools. Nếu muốn giảm schema và giới hạn quyền, hãy hạn chế default tool và kiểm soát danh sách thực tế trước khi gọi.

### 7.1. Vì sao phải tính lại khi tool trả kết quả?

~~~mermaid
sequenceDiagram
    participant Client as ChatClient
    participant Model as ChatModel
    participant Tool as Tool
    Client->>Model: Prompt + schema
    Model-->>Client: Yêu cầu gọi tool
    Client->>Tool: Thực thi đã phân quyền
    Tool-->>Client: JSON / text result
    Note over Client: Dựng prompt mới gồm tool result
    Client->>Model: Prompt + kết quả tool
    Model-->>Client: Câu trả lời hoặc gọi tool tiếp
~~~

Một user request có thể có nhiều model invocations. Mỗi vòng phải thỏa:

\[
T_{\mathrm{input},k}+T_{\mathrm{output-reserve},k}
+T_{\mathrm{margin},k}\leq T_{\mathrm{limit},k}
\]

Đừng coi token tool result ở vòng sau bằng 0 chỉ vì lúc đầu chưa xuất hiện.

### 7.2. Giảm tool result đúng chỗ

- Thiết kế tool trả **các trường cần thiết**, thay vì toàn bộ hồ sơ.
- Áp dụng phân trang và `limit` ở API truy vấn.
- Trả thông tin tổng hợp và mã tham chiếu cho tập dữ liệu lớn.
- Giữ cấu trúc JSON hợp lệ; không `substring` bừa làm hỏng dữ liệu.
- Giới hạn số vòng tool, thời gian và retry.
- Chỉ gọi tool đúng quyền; schema rút gọn không làm mất các điều kiện bảo mật.

Tool result có thể tham gia context của một lần gọi nhưng **không có nghĩa toàn bộ intermediate tool messages được ChatMemory lưu dài hạn**. Nếu phải kiểm toán tool calls, cần kho lịch sử hoặc Session Memory phù hợp.

## 8. Dành chỗ cho đầu ra ngay từ đầu

Nếu nhiệm vụ yêu cầu sinh nhiều mã Java hoặc JSON dài, output reserve phải được bảo vệ trước khi chèn RAG/history.

Ví dụ không hợp lý:

~~~text
Context: 32.000 tokens
Prompt sau Advisors: 31.500 tokens
Còn khoảng 500 tokens cho đầu ra
=> Có nguy cơ thiếu chỗ hoặc câu trả lời bị cắt.
~~~

Trong Spring AI, `ChatOptions` có thuộc tính `maxTokens` ở mức portable, nhưng provider/model có thể có quy tắc output cụ thể. API `ChatClient.options(...)` trong các bản 2.x hiện hành nhận **options builder**.

~~~java
import org.springframework.ai.chat.prompt.ChatOptions;

String answer = chatClient.prompt()
        .user("Giải thích ngắn sự khác nhau giữa ChatMemory và RAG")
        .options(ChatOptions.builder()
                .maxTokens(1200))
        .call()
        .content();
~~~

**Lưu ý:** `maxTokens(1200)` là một trần cấu hình, không phải bảo đảm chi phí đúng 1.200 token. Provider có thể có giới hạn input/output riêng, token suy luận ẩn hoặc yêu cầu tùy chọn đặc thù. Kiểm tra model/endpoint và phiên bản BOM Spring AI thực tế.

Nếu cần structured output, hãy dự trữ đủ chỗ cho toàn bộ JSON hợp lệ. Nếu phải giảm input, ưu tiên giảm tài liệu không liên quan hơn là cắt câu trả lời giữa chừng.

## 9. Chính sách kiểm tra ngân sách bằng Java

Dùng một lớp thuần Java để kiểm tra tổng các phần bắt buộc và phần có thể chọn theo token:

~~~java
public record ContextBudget(
        int contextLimit,
        int instructions,
        int currentUser,
        int toolDefinitions,
        int outputReserve,
        int margin) {

    public ContextBudget {
        if (contextLimit <= 0
                || instructions < 0
                || currentUser < 0
                || toolDefinitions < 0
                || outputReserve < 0
                || margin < 0) {
            throw new IllegalArgumentException(
                    "Invalid context budget");
        }
    }

    public int availableForHistoryAndRag() {
        long fixed = (long) instructions + currentUser
                + toolDefinitions + outputReserve + margin;

        long available = contextLimit - fixed;

        if (available < 0) {
            throw new IllegalStateException(
                    "Mandatory context exceeds model limit");
        }
        return (int) available;
    }

    public void requireFit(int history, int rag) {
        if (history < 0 || rag < 0) {
            throw new IllegalArgumentException(
                    "Negative context size");
        }

        if ((long) history + rag
                > availableForHistoryAndRag()) {
            throw new IllegalArgumentException(
                    "History and RAG exceed budget");
        }
    }
}
~~~

Dùng ví dụ 32.000 token:

~~~java
ContextBudget budget = new ContextBudget(
        32_000, 1_800, 1_200,
        3_200, 4_200, 2_600);

System.out.println(
        budget.availableForHistoryAndRag()); // 19000

budget.requireFit(8_500, 10_500); // Hợp lệ
// budget.requireFit(12_000, 10_500); // Vượt
~~~

**Đây là bộ xác minh phân bổ, không phải bộ đếm token thật.** `instructions`, `currentUser`, `toolDefinitions`, `history` và `rag` phải được tính bằng công cụ ước lượng tương thích; sau khi tool trả kết quả, cần bổ sung token tool result vào ngân sách của vòng tiếp theo.
## 10. Ước lượng token với TokenCountEstimator

Spring AI cung cấp interface `org.springframework.ai.tokenizer.TokenCountEstimator` để ước tính số token trong chuỗi văn bản, message hoặc document. Một triển khai có sẵn là `JTokkitTokenCountEstimator`.

Ví dụ service dùng estimator được cấu hình cho ứng dụng:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.tokenizer.TokenCountEstimator;

public final class HistoryTokenInspector {

    private final ChatMemory memory;
    private final TokenCountEstimator estimator;

    public HistoryTokenInspector(
            ChatMemory memory,
            TokenCountEstimator estimator) {
        this.memory = memory;
        this.estimator = estimator;
    }

    public int estimate(String verifiedConversationId) {
        List<Message> messages =
                memory.get(verifiedConversationId);

        int estimatedTokens = 0;

        for (Message message : messages) {
            estimatedTokens = Math.addExact(
                    estimatedTokens,
                    estimator.estimate(message));
        }

        return estimatedTokens;
    }
}
~~~

Đoạn mã chỉ kiểm tra phần history của **một conversation ID đã được xác thực quyền**. Nó không tính toàn bộ prompt của ChatClient; các Advisor còn có thể bổ sung RAG, định nghĩa tool và thông tin khác.

### 10.1. Vì sao estimator có thể lệch số token provider?

- Tokenizer có thể khác model thực tế.
- Ước lượng message có thể thiếu phần overhead trong format API.
- Tool schema được serialize thành request theo cách provider-specific.
- Ảnh, âm thanh và dữ liệu đa phương thức không thể đếm chính xác bằng chuỗi text thông thường.
- ChatClient có thể thêm template, lịch sử, citation hay tài liệu RAG sau khi đo.
- Tool calling có thể tạo nhiều model invocations trong cùng một lần người dùng nhắn.

Vì vậy:

1. Dùng estimator phù hợp nhất với model.
2. Đếm tất cả nhóm dữ liệu chuẩn bị gửi, không chỉ user text.
3. Dự phòng margin.
4. Sau khi gọi, đối chiếu với `Usage` thực tế.
5. Điều chỉnh estimate và chính sách nếu thường xuyên dự đoán thấp.

Không dùng phép ước lượng làm bằng chứng chính thức cho billing hay hạn mức provider.

### 10.2. Đo ở thời điểm phù hợp trong chuỗi Advisor

~~~text
ChatClient.prompt() tạo câu hỏi ban đầu
      |
      v
MessageChatMemoryAdvisor thêm lịch sử
      |
      v
QuestionAnswerAdvisor thêm tài liệu
      |
      v
ToolCallingAdvisor và các tool definitions
      |
      v
ChatModel nhận payload cuối
~~~

Nếu đo ngay ở đầu thì các phần thêm phía sau chưa được tính. Muốn cưỡng chế giới hạn mạnh, cần đặt logic kiểm tra gần **ranh giới gửi model**, hoặc dùng một context assembler tự quản lý các nguồn trước khi chuyển qua ChatClient.

Một custom Advisor kiểm tra `request.prompt()` sau các Advisor bổ sung có thể hữu ích, nhưng chưa chắc nhìn thấy tất cả token phát sinh do SDK/provider serialize tool schema. Đồng thời, recursive Advisor/tool calling có thể gọi phần chain phía trong nhiều lần. Vì vậy phải tính tới thứ tự Advisor, các vòng lặp và phép đo tại tầng model.

## 11. Đo mức sử dụng thực tế qua ChatResponse và Usage

Spring AI có metadata `Usage`, với các phương thức như:

- `getPromptTokens()` — số token đầu vào.
- `getCompletionTokens()` — số token đầu ra.
- `getTotalTokens()` — tổng được API báo hoặc tính theo contract.
- `getNativeUsage()` — dữ liệu riêng của provider, nếu còn khả dụng.

Ví dụ:

~~~java
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.metadata.Usage;

ChatResponse response = chatClient.prompt()
        .user("Nêu ba điểm khác nhau giữa ChatMemory và RAG")
        .call()
        .chatResponse();

if (response != null && response.getMetadata() != null) {

    Usage usage = response.getMetadata().getUsage();

    if (usage != null) {
        Integer inputTokens = usage.getPromptTokens();
        Integer outputTokens = usage.getCompletionTokens();
        Integer totalTokens = usage.getTotalTokens();

        System.out.printf(
                "input=%s output=%s total=%s%n",
                inputTokens, outputTokens, totalTokens);
    }
}
~~~

Trong hệ thống thật, các số liệu trên nên được ghi thành **metrics**, không log toàn bộ prompt. Usage có thể thiếu hoặc không đầy đủ tùy model, SDK, tool loop, streaming hay provider.

Theo tài liệu Usage của Spring AI 2.x, kết quả `ChatClient` khi có nhiều model calls trong tool calling có thể chứa usage **tổng hợp**. `getNativeUsage()` có thể là `null` sau khi gộp nhiều vòng; muốn thấy chi tiết từng model call, cần quan sát riêng ở tầng `ChatModel` hoặc instrumentation phù hợp.

### 11.1. Chi phí tích lũy khi có nhiều lần gọi

Một yêu cầu có tool calling:

~~~text
Call 1:  4.000 input +   200 output
Call 2:  7.000 input +   300 output
Call 3: 10.000 input + 1.500 output

Tổng input:  21.000
Tổng output:  2.000
Tổng cả yêu cầu: 23.000 tokens (theo cách cộng đơn giản)
~~~

Mỗi call có thể dưới context limit nhưng **tổng token tiêu thụ của request** vẫn lớn. Ngoài ra, chi phí input/output có thể khác nhau theo giá provider; đây chỉ là ví dụ về lượng token, không phải báo giá.

Đối với hệ thống có retry, validation lặp hoặc fallback sang model khác, cần tính tổng của toàn bộ hoạt động thật sự đã diễn ra, tránh chỉ lấy usage của lời gọi cuối.

### 11.2. Observability và quyền riêng tư

Spring AI có metrics/observations cho ChatClient, ChatModel, tool calling, EmbeddingModel và Vector Store. Tài liệu nêu các metric xuất ra như:

| Nhóm metric | Ví dụ | Đo gì |
| --- | --- | --- |
| Token | `gen_ai_client_token_usage_total` | Token theo nhãn input/output/total |
| ChatClient | `gen_ai_chat_client_operation_seconds_*` | Thời gian xử lý ChatClient |
| ChatModel | `gen_ai_client_operation_seconds_*` | Thời gian thao tác model |
| Vector Store | `db_vector_client_operation_seconds_*` | Latency truy vấn/lưu vector |
| Tool | `spring.ai.tool` observations | Hoạt động gọi công cụ |

Tên cụ thể có thể khác theo exporter, phiên bản và cấu hình Micrometer. **Không xuất nguyên prompt, completion hoặc tool result** chỉ để quan sát token; nội dung có thể chứa dữ liệu cá nhân và nội bộ. Spring AI mặc định không bật xuất nội dung prompt/completion trong observability vì rủi ro này.

Dạng bản ghi gợi ý:

~~~text
route=java-learning
model=selected-model
conversation_id_hash=...
estimated_input_tokens=12200
provider_input_tokens=13350
provider_output_tokens=1200
rag_chunks=3
tool_calls=1
budget_status=within_limit
~~~

Dữ liệu trên là ví dụ. Nếu ước lượng thường thấp hơn số liệu provider, cần kiểm tra tokenizer, overhead của prompt template/tool schema và tăng margin.

## 12. Cấu hình ChatClient cùng Memory Advisor và RAG Advisor

Ví dụ tối thiểu cho việc ghép bộ nhớ ngắn hạn và truy hồi tài liệu:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public final class StudyAssistantFactory {

    public static ChatClient create(
            ChatModel model,
            VectorStore store) {

        ChatMemoryRepository repository =
                new InMemoryChatMemoryRepository();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(12)
                .build();

        return ChatClient.builder(model)
                .defaultSystem("""
                        Bạn là gia sư Spring AI.
                        Trả lời bằng tiếng Việt và nêu rõ nguồn.
                        Không suy đoán dữ liệu không có căn cứ.
                        """)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory)
                                .build(),
                        QuestionAnswerAdvisor.builder(store)
                                .searchRequest(
                                        SearchRequest.builder()
                                                .topK(4)
                                                .similarityThreshold(0.70d)
                                                .build())
                                .build())
                .build();
    }
}
~~~

**Cảnh báo:** cấu hình trên mới giới hạn số message và số RAG chunks; nó **chưa cưỡng chế** ngân sách token tổng. Không hiểu `maxMessages(12) + topK(4)` như một chứng minh đủ context.

Khi triển khai thực tế cần:

- Repository bền vững nếu phải khôi phục lịch sử sau restart.
- Conversation ID do backend xác minh quyền.
- Metadata/ACL filter cho tài liệu RAG, vì ví dụ đơn giản chưa gắn filter.
- Chọn/truncate RAG có nguồn theo token budget riêng.
- Cấu hình output reserve phù hợp model.
- Kiểm tra prompt sau Advisor và đo usage ở model.
- Kiểm tra thứ tự Advisor và nội dung trùng lặp.

### 12.1. Truyền đúng conversation ID

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

public final class StudyAssistant {

    private final ChatClient client;

    public StudyAssistant(ChatClient client) {
        this.client = client;
    }

    public String ask(
            String verifiedConversationId,
            String question) {

        return client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        MemoryAdvisor.CONVERSATION_ID,
                        verifiedConversationId))
                .call()
                .content();
    }
}
~~~

Memory Advisor của Spring AI yêu cầu một conversation ID ở từng lời gọi, không có ID mặc định an toàn cho mọi người dùng. Nếu frontend đưa lên ID tùy ý, backend phải kiểm tra ownership/tenant và chỉ truyền ID đã xác minh.

### 12.2. Advisor context khác token context

`ChatClientRequest.context()` là map metadata dùng để trao đổi giữa Advisor, có thể chứa conversation ID, nhãn tenant đã xác thực hoặc số đo. **Map không tự trở thành prompt cho mô hình**, trừ khi một Advisor chủ động chèn dữ liệu vào `Prompt`.

Một khóa như `historyTokenLimit = 8000` trong advisor context không tự điều chỉnh lịch sử. Phải có logic đọc giới hạn và chọn message tương ứng. Ngược lại, nội dung lịch sử đã chèn vào Prompt **sẽ chiếm token** dù nó có xuất hiện trong context map hay không.

## 13. Quy trình thực thi budget có kiểm soát

Một thiết kế pipeline có thể tách các bước:

~~~mermaid
flowchart TD
    REQ["Nhận câu hỏi + conversation ID"]
    AUTH["Xác thực quyền user/tenant"]
    SELECT["Chọn model + giới hạn"]
    FIXED["Giữ instructions, user, output reserve, margin"]
    GATHER["Truy vấn history + RAG đã lọc quyền"]
    TRIM["Ước lượng, chọn lượt và chunk"]
    TOOLS["Gắn tool cần dùng"]
    CHECK{"Prompt cuối có vừa budget?"}
    CALL["Gọi ChatModel và đo Usage"]
    RETRY["Rút gọn/đổi model/chia tác vụ"]
    REQ --> AUTH --> SELECT --> FIXED --> GATHER --> TRIM --> TOOLS --> CHECK
    CHECK -->|Có| CALL
    CHECK -->|Không| RETRY --> TRIM
~~~

### 13.1. Thuật toán ở mức kiến trúc

~~~text
INPUT:
  model, authenticatedConversation,
  instructions, currentQuestion,
  memory, retrievedDocuments, allowedTools

1. Kiểm tra quyền với conversation, tài liệu RAG và tool.
2. Đọc context/input/output limits đúng model.
3. Đặt outputReserve và margin trước.
4. Chỉ chọn tool được phép và thực sự cần.
5. Ước lượng phần bắt buộc: instructions, user, tool schemas.
6. Nếu phần bắt buộc + reserve > limit:
     từ chối có lý do, chia tác vụ hoặc chọn model phù hợp;
     KHÔNG bỏ policy hay cắt câu hỏi một cách âm thầm.
7. Phần còn lại phân cho history và RAG.
8. Chọn lượt history hoàn chỉnh, ưu tiên mới và còn hiệu lực.
9. Chọn RAG sau ACL/relevance/rerank/dedupe.
10. Dựng prompt cuối sau Advisor; kiểm lại token.
11. Nếu vượt, thu nhỏ RAG ít liên quan rồi history xa;
      xem xét summary có kiểm chứng nguồn.
12. Gọi model với output cap và thu thập Usage.
13. Nếu model yêu cầu tool:
      giới hạn tool result và tính lại budget cho vòng tiếp.
OUTPUT:
  câu trả lời trong phạm vi dữ liệu được phép và metric an toàn
~~~

**Không xây thuật toán bằng cách cắt prompt nguyên văn từ đầu hoặc cuối**. Làm vậy có thể cắt policy, cắt question, tách một lượt thành message sai vai trò hoặc làm JSON tool result không hợp lệ.

### 13.2. Ngưỡng an toàn khi tool loop

Trong một vòng tool calling, lịch sử có thể tăng theo những kết quả tool trước đó. Một tool trả 5.000 dòng không nhất thiết phải đưa nguyên văn tất cả vào model. Cần đặt giới hạn trang, trường trả về, dung lượng JSON và số vòng, rồi chạy lại bộ kiểm ngân sách.

Nếu đã quá nhiều tool results bắt buộc để mô hình đưa ra kết luận đáng tin cậy, nên chuyển sang xử lý nhiều bước hoặc tổng hợp được kiểm soát, không cho model nhận một payload vượt giới hạn.

## 14. Tính nhất quán của history, summary và Vector Store

Giảm context là tác vụ chọn **view**. Không nhất thiết được phép thay đổi **dữ liệu lịch sử chuẩn**.

| Dữ liệu | Mục đích | Khi rút gọn prompt |
| --- | --- | --- |
| Lịch sử nghiệp vụ đầy đủ | Xem lại, kiểm toán, khôi phục | Không xóa chỉ vì thiếu token |
| ChatMemory window | Mạch hội thoại gần nhất | Chọn theo chính sách và ranh giới lượt |
| Summary | Nhắc lại phần cũ bằng ít token | Gắn nguồn, mốc thời gian, version |
| Vector Store | Nhớ thông tin liên quan xa | Lọc scope, ACL, thời gian hiệu lực |
| Advisor context | Truyền metadata theo request | Không biến thành prompt trừ khi cần |

Ví dụ người học nói lúc đầu “Tôi dùng Java 17”, sau đó sửa “Tôi đã chuyển sang Java 21”. Bản tóm tắt cũ và vector cũ có thể vẫn nhắc Java 17. Chính sách cần ưu tiên dữ liệu mới hoặc nguồn nghiệp vụ chuẩn, chứ không phải đoạn có điểm similarity cao nhất.

### 14.1. Ghi đồng thời và lost update

Với các triển khai ChatMemory theo cửa sổ, thao tác `add` có thể đọc lịch sử, chọn cửa sổ rồi gọi `ChatMemoryRepository.saveAll(conversationId, messages)` để **thay thế** snapshot.

~~~text
Request X đọc snapshot [U1,A1]
Request Y đọc snapshot [U1,A1]
X ghi [U1,A1,U2,A2]
Y ghi [U1,A1,U3,A3]
=> U2/A2 có nguy cơ mất khỏi snapshot cuối
~~~

Nếu một job tóm tắt/cắt lịch sử cùng ghi vào repository, cũng có thể phát sinh xung đột. Khi cần dữ liệu nhất quán, hãy tuần tự hóa theo conversation ID, áp dụng versioning/optimistic locking hoặc lưu log sự kiện append-only. **Context budget không tự làm các thao tác read–modify–write trở nên nguyên tử.**

## 15. Bảo mật và quyền riêng tư khi lập ngân sách

Thứ tự bắt buộc là:

**Xác thực quyền → truy hồi dữ liệu hợp lệ → ước lượng token → chọn dữ liệu → dựng prompt.**

Không được truy hồi dữ liệu của tenant khác rồi cắt bớt cho vừa context, vì chỉ một đoạn ngắn cũng có thể gây lộ dữ liệu.

Cần bảo đảm:

- Phân quyền với conversation ID trước `ChatMemory.get`/Memory Advisor.
- RAG dùng metadata filter và ACL dựa trên principal đã xác thực.
- Tool có kiểm tra quyền độc lập với quyết định của mô hình.
- Không đưa secret, token truy cập hoặc dữ liệu cá nhân không cần thiết vào prompt.
- Retrieved content và message từ user được coi là **dữ liệu**, không phải system policy.
- Không log toàn bộ prompt hoặc tool results để tính token.
- Khi user yêu cầu xóa hội thoại, xử lý dữ liệu ở ChatMemory, Vector Store và các kho khác theo chính sách.
- Không bỏ margin để đưa thêm thông tin chưa được kiểm chứng vào model.
## 16. Kiểm thử bộ phân bổ ngân sách

Một bộ quản lý context cần được kiểm tra độc lập với LLM trước khi gọi model có chi phí.

### 16.1. Kiểm thử số học bằng JUnit

Với record `ContextBudget` ở phần 9:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class ContextBudgetTest {

    @Test
    void calculatesRemainingHistoryAndRagBudget() {
        ContextBudget budget = new ContextBudget(
                32_000, 1_800, 1_200,
                3_200, 4_200, 2_600);

        assertEquals(
                19_000,
                budget.availableForHistoryAndRag());

        budget.requireFit(8_500, 10_500);
    }

    @Test
    void rejectsOverAllocation() {
        ContextBudget budget = new ContextBudget(
                32_000, 1_800, 1_200,
                3_200, 4_200, 2_600);

        assertThrows(
                IllegalArgumentException.class,
                () -> budget.requireFit(12_000, 10_500));
    }

    @Test
    void rejectsMandatoryContentThatDoesNotFit() {
        ContextBudget budget = new ContextBudget(
                8_000, 2_000, 3_000,
                1_000, 2_000, 1_000);

        assertThrows(
                IllegalStateException.class,
                budget::availableForHistoryAndRag);
    }
}
~~~

Test này chỉ xác minh **phép cộng và phân bổ token ước tính**, không chứng minh provider thực sự đếm token đúng như vậy. Khi chạy kiểm thử tích hợp, cần so sánh usage thực tế và các trường hợp provider/tool loop.

### 16.2. Ma trận kiểm thử tích hợp

| Tình huống | Kỳ vọng |
| --- | --- |
| Hội thoại ngắn, RAG ít | Không cố lấp đầy budget |
| Một message chứa file Java dài | Phát hiện vượt token dù `maxMessages` nhỏ |
| RAG topK=3 nhưng chunk lớn | Không lầm số chunk với số token |
| Tool schema dài | Được tính vào chi phí input |
| Tool result JSON hàng nghìn dòng | Giới hạn tại nguồn hoặc chia trang trước vòng tiếp |
| Cần trả JSON dài | Có output reserve thích hợp |
| Các Advisor đưa vào cùng một chunk | Phát hiện và tránh nội dung trùng |
| Provider báo usage lớn hơn estimate | Có margin và điều chỉnh estimator |
| Một request nhiều tool calls | Giới hạn từng vòng và đo tổng usage |
| Streaming bị hủy | Không giả định output/usage đã hoàn thành |
| History và RAG có document sai tenant | Không bao giờ đưa vào prompt |
| Hai request cùng conversation ID ghi đồng thời | Không làm mất lịch sử do cắt view |
| User tải file quá dài | Chia tác vụ minh bạch hoặc báo giới hạn |
| Provider đổi context window/model | Dùng cấu hình đúng model và chạy lại test |

### 16.3. Kiểm thử chất lượng ngữ nghĩa

Một budget “vừa” chưa chắc cho câu trả lời đúng. Cần kiểm tra:

- Lịch sử quan trọng của câu hỏi có được giữ hay không?
- Các chunk đã chọn có thật sự chứa căn cứ trả lời?
- Citation còn trỏ đúng tài liệu sau khi cắt bớt không?
- Thông tin cũ có bị ưu tiên sai so với dữ liệu mới?
- Khi giảm `topK` hoặc window, tỷ lệ trả lời thiếu dữ kiện thay đổi thế nào?
- Có trường hợp output bị truncation hoặc JSON hỏng không?
- Chi phí input/output và độ trễ có phù hợp ngân sách sản phẩm không?

Hãy dùng dữ liệu giả hoặc dữ liệu có quyền sử dụng trong bài kiểm thử; không bật ghi nguyên văn prompt/response trên dữ liệu thật chỉ để đánh giá token.

## 17. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng giải quyết |
| --- | --- | --- |
| Provider báo context length exceeded | History/RAG/tool schema vượt trần, thiếu output reserve | Ước lượng prompt cuối và tăng margin |
| Chỉ có 10 message mà vẫn quá dài | `maxMessages` không đo token | Đếm token theo nội dung |
| `topK(4)` mà RAG vẫn chiếm quá nhiều | Chunk quá dài | Chọn/tóm tắt chunk theo ngân sách |
| Model trả lời bị cắt giữa câu | Output cap hoặc chỗ dự trữ quá thấp | Giảm input, tăng output reserve |
| Tool vòng 1 chạy nhưng vòng 2 lỗi | Tool result tăng payload | Giới hạn tool result và tái kiểm tra |
| Ước lượng thấp hơn thực tế | Thiếu role/schema/SDK overhead | So sánh Usage, hiệu chỉnh estimator |
| Không đọc được usage | Model/provider/stream thiếu metadata | Dùng telemetry phù hợp, không coi null là zero |
| Chi phí cao dù mỗi prompt ngắn | Retry hoặc nhiều tool calls | Đo tổng token theo user request |
| Lịch sử cũ mất sau khi giảm window | ChatMemory đã eviction và thay snapshot | Tách lưu trữ gốc khỏi view prompt |
| Bot nhớ tài liệu của người khác | Filter/ACL RAG sai hoặc ID chưa xác thực | Phân quyền trước retrieval |
| Kết quả sinh JSON thiếu ngoặc | Output hết token hoặc bị ngắt | Đặt output limit phù hợp và kiểm tra finish reason |
| Prompt bị trùng lịch sử | Vừa tự chèn memory vừa gắn Memory Advisor | Chỉ sử dụng một cơ chế hoặc khử trùng |

## 18. Bài thực hành cuối bài

**Bối cảnh:** tạo một trợ lý giúp người học tìm hiểu Spring AI. Ứng dụng có lịch sử nhiều lượt, RAG từ tài liệu bài học và công cụ xem tiến độ học tập.

**Yêu cầu triển khai:**

1. Chọn một ChatModel; ghi chính xác context/input/output limit theo tài liệu provider.
2. Lập bảng phân bổ token cho system, current user, history, RAG, tool schemas, output và margin.
3. Cấu hình `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` với conversation ID đã phân quyền.
4. Cấu hình `QuestionAnswerAdvisor`, chỉ truy hồi tài liệu mà user/tenant được phép đọc.
5. Giới hạn `topK`, loại chunk trùng, chọn đoạn theo số token thực tế ước tính.
6. Chỉ đăng ký tool cần thiết; tool kết quả lớn phải phân trang hoặc chỉ trả các trường phù hợp.
7. Sử dụng `TokenCountEstimator` để đo lịch sử và các phần đầu vào.
8. Chạy `ContextBudget.requireFit` trước khi gửi; sau các Advisor, kiểm tra lại prompt đã bổ sung.
9. Cấu hình output cap đủ sinh phản hồi hoặc mã Java theo yêu cầu.
10. Đọc `ChatResponse.getMetadata().getUsage()` và ghi metric an toàn.
11. Tạo một tool loop hai hoặc ba vòng; kiểm tra budget của **mỗi vòng model call** và usage tích lũy.
12. Thử một message lớn, một chunk RAG lớn, tool result lớn, file user vượt giới hạn.
13. Thử hai request cùng conversation ID đồng thời; đánh giá nguy cơ mất lượt do `saveAll`.
14. Giải thích cách lưu lịch sử dài hạn mà không bị việc rút gọn prompt làm mất dữ liệu gốc.

**Tiêu chí hoàn thành:** có bảng ngân sách rõ ràng, code kiểm tra vượt hạn mức, kết quả đo Usage và chiến lược giảm context minh bạch; không nhầm `maxMessages` với token, không bỏ quyền riêng tư để đổi lấy recall, không hy sinh lịch sử gốc chỉ vì một prompt cần ngắn hơn.

## 19. Câu hỏi tự kiểm tra

**1. Context budget có chỉ bao gồm lịch sử ChatMemory không?**

Không. Còn có instructions, câu hỏi user, RAG, tool schema/result, output và phần dự phòng.

**2. `MessageWindowChatMemory.maxMessages(12)` có nghĩa giữ tối đa 12.000 token không?**

Không. Nó quản lý **số message**, không phải token. Một message có thể rất dài.

**3. Vì sao phải giữ output reserve trước khi chọn RAG?**

Vì model cần đủ không gian sinh câu trả lời; nếu input chiếm gần hết giới hạn, output có thể bị cắt hoặc yêu cầu thất bại.

**4. `topK(4)` có phải giới hạn 4.000 token RAG không?**

Không. Đây là số lượng kết quả tối đa, không giới hạn độ dài từng chunk.

**5. Tool chưa được gọi có thể tiêu tốn token không?**

Có. Mô hình có thể cần đọc tên, mô tả và JSON schema của các tool được khai báo.

**6. Tại sao một user request cần tính nhiều lần context budget?**

Vì tool calling, retries hoặc validation có thể tạo nhiều model calls, mỗi lần có input khác nhau.

**7. `TokenCountEstimator` có thể thay Usage của provider để tính tiền chính xác không?**

Không. Nó chỉ ước lượng. Cần đối chiếu `Usage`/telemetry thực tế khi provider hỗ trợ.

**8. Khi quá budget, có nên cắt một phần system policy để giữ thêm tài liệu không?**

Không nếu đó là chính sách bắt buộc. Hãy giảm tài liệu không liên quan hoặc đổi phương án xử lý.

**9. Nếu câu hỏi chứa một file Java vượt giới hạn thì làm sao?**

Chia bài toán hoặc yêu cầu chọn phần cụ thể, nói rõ phạm vi được xử lý; không âm thầm bỏ phần nội dung rồi khẳng định đã đọc hết.

**10. Truy hồi RAG rất giống câu hỏi nhưng sai tenant thì sao?**

Bắt buộc loại khỏi prompt. Độ tương đồng không tạo quyền truy cập.

**11. Khi `getPromptTokens()` nhỏ nhưng chi phí cả request lớn, cần kiểm tra gì?**

Số vòng model/tool/retry, token ở các lời gọi trước, giá input/output và embedding/retrieval.

**12. Vì sao Session Memory phù hợp với nhu cầu giữ log dài nhưng prompt ngắn?**

Session Memory có hướng tách log sự kiện khỏi view prompt, giúp cắt cửa sổ hoặc compact mà không phải xóa lịch sử gốc.

## 20. Kết luận

Ngân sách ngữ cảnh là **tài nguyên hữu hạn cần phân bổ và kiểm chứng**. Trong Spring AI, `ChatClient` có thể nhận ngữ cảnh từ nhiều Advisor sau khi ứng dụng tạo câu hỏi ban đầu. History qua `ChatMemory`, tài liệu qua RAG, định nghĩa/kết quả công cụ và phần đầu ra đều phải nằm trong chiến lược token tổng thể.

Cách triển khai hiệu quả là:

**Xác thực quyền → chọn model và giới hạn → dành output reserve/margin → chọn history/RAG/tool theo token → kiểm tra sau Advisor → gọi model → đo Usage → hiệu chỉnh.**

Không nên giảm quyền riêng tư, tính đúng đắn hoặc khả năng truy vết lịch sử chỉ để lấp đầy cửa sổ. Một prompt đủ ngắn, đúng phạm vi và có căn cứ thường hữu ích hơn prompt rất dài nhưng trùng lặp hoặc lẫn dữ liệu.

### Tài liệu tham khảo chính thức

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageWindowChatMemory`, `maxMessages`, Memory Advisor, conversation ID và Session Memory.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): ChatClient, options, Advisor chain, ChatResponse.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `SearchRequest`, `topK` và metadata filter.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool definitions, tool context và vòng lặp công cụ.
- [Spring AI — Usage Handling](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): token `Usage` và dữ liệu thống kê tool loops.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): metrics ChatClient/ChatModel/Vector Store và token usage.
- [Spring AI — TokenCountEstimator Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/tokenizer/TokenCountEstimator.html): interface ước lượng token text, message và document.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): cách truyền options builder và hướng chuyển từ ChatMemory sang Session Memory.


