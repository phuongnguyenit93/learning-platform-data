# Vượt cửa sổ ngữ cảnh dù maxMessages đã được giới hạn

Bạn đã cấu hình **MessageWindowChatMemory.maxMessages(10)** nhưng đôi khi ứng dụng Spring AI vẫn gặp lỗi “context length exceeded”, “request too large”, không còn chỗ cho câu trả lời, hoặc phải gửi lại một prompt ngắn hơn. Điều này không nhất thiết là lỗi của **ChatMemoryRepository**. **Mười message không đồng nghĩa mười đoạn văn ngắn, và càng không tương đương một giới hạn token.** Một trong mười message có thể chứa hàng chục nghìn token; ngoài lịch sử, ChatClient còn có system instructions, câu hỏi hiện tại, kết quả RAG, tool schemas, tool responses và nội dung đa phương thức.

Bài thuộc chương **Chẩn đoán lỗi** của module **SPRING_AI_MEMORY_ADVISORS**. Trong module này, chúng ta học cách quản lý ngữ cảnh bằng **ChatMemory**, **ChatMemoryRepository** và các **Advisor** gắn vào **ChatClient**; thực hành cửa sổ message, bộ nhớ ngữ nghĩa qua **Vector Store**, và kiểm soát quyền riêng tư, chi phí, tính nhất quán. Chủ đề bài là **vì sao vẫn vượt cửa sổ ngữ cảnh khi maxMessages đã được giới hạn**, cách xác định nguồn chiếm token, phân biệt các giới hạn trong pipeline và thiết kế biện pháp ngăn lỗi có kiểm thử hồi quy.

> **Kết luận định hướng:** `maxMessages` là **chính sách đếm thông điệp** của một cơ chế memory; `context window` là **giới hạn dung lượng mà model/provider áp dụng cho yêu cầu**. Phải phân tích **toàn bộ request tới ChatModel**, bao gồm phần do Advisor và công cụ bổ sung, chứ không chỉ gọi `chatMemory.get(conversationId).size()`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt số **message**, số **turn**, số **token**, dung lượng **context window**, hạn mức **output** và **bộ nhớ lưu trữ**.
2. Giải thích vì sao **một message rất dài** vẫn vượt context dù `maxMessages=1` hoặc `maxMessages=4`.
3. Nhận diện mọi nguồn bổ sung ngữ cảnh: **system prompt, ChatClient templates, memory, user input, RAG, semantic memory, tool definitions/results, media** và overhead theo provider.
4. Xác định lỗi xảy ra ở **input request**, **output reservation**, **tool loop**, **retrieval** hay **model configuration**.
5. Dùng một **RecordingChatModel giả** để bắt `Prompt` ở ranh giới ChatModel mà không cần gọi dịch vụ LLM.
6. Xây một **bảng ngân sách token** có khoảng dự phòng và dự trữ cho đầu ra, phân biệt token ước tính với token provider đo thực tế.
7. Đặt hạn mức cho **RAG chunks, tài liệu dài, tool output, prompt template** và nội dung người dùng.
8. Áp dụng **trim theo token/turn**, tóm tắt/compaction và truy xuất thông tin có chọn lọc mà không cắt hỏng cấu trúc Message/tool event.
9. Giải thích khác biệt giữa **MessageWindowChatMemory legacy** và **Session Memory/TokenCountTrigger** trong Spring AI 2.1.
10. Viết test tái hiện lỗi bằng message rất dài, kiểm tra cách ly conversation ID và xác minh biện pháp khắc phục.
11. Thiết lập metrics, phương án giảm chất lượng có kiểm soát (*graceful degradation*) và nguyên tắc bảo vệ dữ liệu khi debug prompt.

Kiến thức cần có: Java, Spring Boot, ChatClient, ChatMemory, các loại Message, căn bản về tokenization, RAG/Vector Store và tool calling.

### 1.1. Phạm vi phiên bản và dependency cho các ví dụ

Các ví dụ dùng API ChatClient/ChatModel và ChatMemory legacy của Spring AI 2.0/2.1. Trong dự án Maven cần Spring AI BOM cùng dependency cung cấp ChatClient (ví dụ **spring-ai-client-chat**) và các module Memory tương ứng; phần RAG có thêm **spring-ai-rag**; bài kiểm thử Java cần **JUnit Jupiter/AssertJ** hoặc Spring Boot Starter Test. Phần Session Memory 2.1 sử dụng **spring-ai-session-advisor** và session repository được chọn. Tránh trộn các artifact Spring AI khác dòng version.

**Không cần provider LLM hay API key** cho test dùng RecordingChatModel và InMemoryChatMemoryRepository; riêng kiểm chứng token usage/model context thực tế cần một môi trường provider thử nghiệm hoặc công cụ token counting được model đó hỗ trợ. Khi dùng Spring AI 2.1+, nên ưu tiên thiết kế mới với **Session Memory** thay vì xây mới trên ChatMemory API đã deprecated.

## 2. Message window và model context window là hai giới hạn khác nhau

Giả sử:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(4)
        .build();
~~~

Ở đây **4** là số lượng thông điệp mà chính sách memory cố gắng giữ lại, **không phải** 4.000 token, 4 KB hay bốn lượt hội thoại. Một message có thể dài một dòng, một chương tài liệu hoặc một kết quả JSON khổng lồ.

| Giới hạn | Đơn vị | Tác động | Không giải quyết |
|---|---|---|---|
| `maxMessages(4)` | Message | Loại message cũ theo chính sách window | Không đo token trong từng message |
| Session `lastTurns(4)` | Lượt hội thoại | Giữ các lượt hoàn chỉnh | Một lượt có thể chứa rất nhiều token |
| Session `lastEvents(20)` | Session event | Giữ một phần active view | Không nhất thiết vừa context nếu event rất dài |
| Session `tokenBudget(4000)` | Token **ước tính** | Chọn active view theo ngân sách | Không bao trùm mặc định mọi RAG/tool context ngoài session |
| Model context window | Token/provider-specific units | Giới hạn nội dung model có thể xử lý | Không tự xóa dữ liệu trong memory |
| Maximum output tokens | Token đầu ra | Giới hạn mức model được phép sinh | Không rút ngắn lịch sử, RAG hoặc câu hỏi hiện tại |
| Storage TTL/retention | Thời gian | Quản lý vòng đời dữ liệu trong kho | Không trực tiếp giới hạn token trong một prompt |

### 2.1. Ví dụ: bốn message, mỗi message dài rất khác nhau

~~~text
Message 1 — SYSTEM: 1.100 token
Message 2 — USER:       90 token
Message 3 — ASSISTANT: 120 token
Message 4 — USER:   13.000 token (paste một file log lớn)

Tổng text ước tính: 14.310 token
~~~

Ngay cả khi window chỉ có bốn Message, một model có giới hạn nhận ngữ cảnh nhỏ hơn tổng đó vẫn có thể từ chối yêu cầu. Thêm retrieved documents và dự trữ output sẽ khiến áp lực lớn hơn.

**Chú ý:** các con số minh họa, không phải đo đạc provider cụ thể. Token không bằng từ, ký tự hay byte theo một hệ số cố định. Mỗi model/tokenizer, ngôn ngữ, JSON, code, ký tự Unicode, hình ảnh và công cụ có quy tắc tính khác nhau.

### 2.2. “Số message lưu trong DB” không phải “số message đến model”

~~~mermaid
flowchart TD
    R[("ChatMemoryRepository")] --> W["MessageWindowChatMemory<br/>maxMessages = 4"]
    W --> A["MessageChatMemoryAdvisor"]
    S["ChatClient defaultSystem / .system"] --> P["Prompt cuối"]
    U["User input hiện tại"] --> P
    A --> P
    V["RAG + Vector memory"] --> P
    T["Tool definitions / responses"] --> P
    M["Media / template / formatting"] --> P
    P --> L["ChatModel + provider context limit"]
~~~

Đừng hiểu sơ đồ như cam kết mọi thành phần luôn chuyển thành một `Message` riêng. RAG có thể nối tài liệu vào một USER hoặc SYSTEM message; tool schema có thể nằm trong **model options**, còn hình ảnh/audio có cấu trúc riêng. Chính vì vậy, **đếm số Message ở cuối cũng chưa đủ để ước lượng đầy đủ kích thước request**.

## 3. Những nguyên nhân thường gây vượt context dù maxMessages thấp

### 3.1. Một câu hỏi hiện tại quá dài

Người dùng có thể paste:

- một tệp log máy chủ hàng chục nghìn dòng;
- cả tài liệu PDF đã được trích xuất thành text;
- một stack trace cộng source code của nhiều class;
- JSON response hàng megabyte;
- một message lịch sử chứa câu trả lời dài mà model từng tạo.

`MessageWindowChatMemory` không thể “bẻ” một UserMessage thành nhiều message nhỏ rồi tự loại một nửa nội dung theo token. **Một message riêng lẻ cũng có thể vượt giới hạn.** Nếu user nhập đã vượt hạn mức, tăng hay giảm `maxMessages` sẽ không giải quyết.

### 3.2. SystemMessage được ưu tiên giữ lại

Theo tài liệu Spring AI, **MessageWindowChatMemory giữ các `SystemMessage`** theo chính sách của implementation, đồng thời xử lý eviction theo **ranh giới turn**. Ngoài các system message được lưu trong memory, `ChatClient.defaultSystem(...)` hoặc `.system(...)` còn có thể tạo system prompt **ngoài danh sách memory**.

Ví dụ:

~~~text
Memory window:       3 message ngắn
ChatClient system:    2.000 token về vai trò/quy định
User input:           4.500 token
RAG:                  2.200 token
~~~

Lỗi có thể đến từ **system + user + RAG**, không liên quan trực tiếp đến số lượng memory message. **Không xóa mù quáng system instructions để tiết kiệm token**; trước tiên rút gọn phần trùng, phần không thiết yếu, và tách dữ liệu tham khảo ra khỏi chỉ dẫn chính sách thực sự.

### 3.3. RAG truy xuất ít Document nhưng mỗi chunk quá dài

Với `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor`, `topK(3)` chỉ nói **tối đa ba Document** được chọn bởi retriever, không có nghĩa mỗi Document dài tối đa 300 token.

~~~text
topK = 3
Chunk A = 2.800 token
Chunk B = 3.600 token
Chunk C = 4.200 token
Tổng RAG ≈ 10.600 token, chưa có message nào khác
~~~

Tăng `similarityThreshold` hay giảm `topK` có thể hạn chế số Document, nhưng **không phải giới hạn độ dài của từng chunk**. Cần thêm giới hạn **kích thước chunk khi ingest**, **post-processing/compression**, **token budget cho tổng RAG** và chính sách giữ dẫn nguồn.

### 3.4. Bộ nhớ ngữ nghĩa chèn thêm những đoạn dài

`VectorStoreChatMemoryAdvisor` có thể truy xuất các đoạn hội thoại tương đồng và thêm chúng vào **system message dạng text**. Khi dùng **cả MessageChatMemoryAdvisor và VectorStoreChatMemoryAdvisor**, ứng dụng có thể vô tình chèn **nội dung lặp**: một đoạn vừa nằm trong window gần, vừa được truy xuất như semantic memory.

Nguyên tắc: xác định **mỗi Advisor quản lý nguồn nào**, dùng metadata/source ID để deduplicate khi phù hợp và kiểm soát budget cho phần memory ngữ nghĩa. **Similarity search không tự đảm bảo tổng kích thước prompt nhỏ.**

### 3.5. Tool definitions và tool results

Một lời gọi có thể gửi cho model:

- tên, mô tả và **JSON schema** của nhiều tool;
- các tham số/tool-call messages trong một vòng;
- kết quả DB, HTTP hoặc file rất dài;
- phản hồi tổng hợp từ nhiều tool.

**ToolContext** do ứng dụng truyền riêng để backend dùng không phải là các đối số model tự thấy, nhưng **tool definitions/schema và nội dung tool result** có thể góp vào context. Với `ToolCallingAdvisor`, nhiều vòng gọi tool có thể làm lượng dữ liệu tăng ở các request nội bộ; một kết quả tool quá lớn có thể làm vòng tiếp theo vượt giới hạn dù đầu vào người dùng rất ngắn.

### 3.6. Nội dung đa phương thức

Ảnh, audio, video và file đính kèm có thể được provider định giá/đếm token theo cách khác text thuần. Một Prompt có vài dòng văn bản nhưng chứa ảnh độ phân giải cao **không thể đánh giá bằng `getText().length()`**. Dùng tokenizer/estimator và tài liệu của provider có hỗ trợ media tương ứng, cộng khoảng dự phòng.

### 3.7. Lặp lịch sử do cấu hình Advisor

Một số trường hợp:

1. Đã khai báo Memory Advisor bằng `defaultAdvisors(memoryAdvisor)`.
2. Ở mỗi `prompt()` lại thêm **cùng Memory Advisor** một lần nữa.
3. Hoặc caller tự nối lịch sử vào `.user(...)`, trong khi Memory Advisor cũng chèn lịch sử.
4. Hoặc một Advisor tùy biến nhân đôi USER/System text khi chuyển request.

Khi đó, **memory repository vẫn có ít message**, nhưng Prompt đi tới model có thể chứa cùng lịch sử **hai hoặc nhiều bản**. Phải quan sát Prompt cuối thay vì dựa vào kích thước repository.

### 3.8. Model hoặc cấu hình output không đúng dự tính

Ngay cả khi prompt không quá lớn, một request có thể vượt giới hạn khi tính cả **dự trữ cho đầu ra**, hoặc bị từ chối vì một **giới hạn riêng của provider**:

- context window của model đã chọn nhỏ hơn tài liệu tham khảo;
- giới hạn input, output và context không đồng nhất;
- reserve/max output đặt quá cao so với chỗ trống còn lại;
- thêm reasoning budget hoặc giới hạn đặc thù của model;
- token overhead cho schema/role/format khác tokenizer offline.

**Không nhầm** lỗi “max output tokens reached” với lỗi “input prompt quá dài”. Trường hợp đầu có thể chỉ khiến câu trả lời bị cắt do chạm hạn mức đầu ra; trường hợp sau có thể khiến request bị từ chối trước khi model sinh token.

## 4. Đọc đúng thông báo lỗi trước khi thay cấu hình

Không phải mọi HTTP 400, 413 hoặc lỗi “too long” đều có cùng nguyên nhân. Provider và Spring AI version có thể có cách đặt mã lỗi khác nhau; cần đọc **error class, provider code, request ID và giới hạn được mô tả trong response**.

| Dấu hiệu | Giả thuyết cần kiểm chứng | Bước điều tra đầu tiên |
|---|---|---|
| “context length exceeded” / “maximum context length” | Tổng input + output reserve lớn hơn giới hạn model | Chụp kích thước Prompt cuối, model ID, output budget |
| “input tokens exceed limit” | Phần input đã vượt giới hạn | Đo input theo tokenizer/provider |
| “maximum output tokens” / finish reason length | Model ngừng vì giới hạn đầu ra | Kiểm tra output cap và nội dung response đã sinh |
| HTTP 413 “Payload Too Large” | Body HTTP hoặc gateway quá lớn | Kiểm tra reverse proxy, upload limit, request bytes |
| Timeout sau một tool result dài | Tool/backend/model chậm hoặc vòng tool kéo dài | Đếm vòng tool, đo kích thước kết quả và thời gian |
| Chỉ lỗi với image/audio | Phần đa phương thức làm vượt giới hạn | Kiểm tra loại media, độ phân giải, provider token accounting |
| Chỉ lỗi với RAG | Retrieved context lớn hoặc trùng | Đếm chunk, kích thước, source, post-processing |
| Lỗi sau 10–20 lượt | Lịch sử hoặc summary tích lũy | So sánh Prompt lượt trước/lượt lỗi; kiểm tra window thực |
| Chỉ lỗi một tenant/project | Tài liệu lớn hoặc quyền/retriever khác biệt | So sánh thống kê prompt theo scope, không in raw data |

### 4.1. Không “chữa” mọi lỗi bằng cách tăng maxTokens

Ở một số API, thuộc tính `maxTokens`/giới hạn output mô tả **số token đầu ra tối đa**, không phải khả năng nạp thêm input. **Tăng output cap có thể làm tăng phần ngân sách cần dự trữ**, khiến prompt dài càng khó vừa context. Tên property khác nhau theo provider và version, nên cần đọc đúng ChatOptions API của model thực tế.

### 4.2. Context lớn không đồng nghĩa model ghi nhớ tốt hơn

Ngay cả khi provider cho phép prompt rất dài, đưa tất cả lịch sử vào một lần có thể gây **chi phí cao, độ trễ lớn, thông tin nhiễu hoặc giảm chất lượng chọn bằng chứng**. Giảm có chọn lọc thường tốt hơn nâng model context chỉ để giữ các đoạn ít liên quan.

## 5. Quy trình chẩn đoán theo từng lớp

~~~mermaid
flowchart TD
    E["Provider báo context/input quá lớn"] --> M["Xác nhận model + giới hạn thực"]
    M --> C["Capture Prompt cuối tại ChatModel boundary"]
    C --> G["Phân loại system, history, user, RAG, tool, media"]
    G --> Q{"Nguồn nào chiếm phần lớn?"}
    Q -->|"User hiện tại"| U["Giới hạn input / chunk / workflow"]
    Q -->|"History"| H["Token-aware trim / summarize / compaction"]
    Q -->|"RAG"| R["Chunking, topK, post-process, dedup"]
    Q -->|"Tool"| T["Giới hạn schema, output, vòng tool"]
    Q -->|"System / template"| S["Rút gọn phần trùng, giữ policy"]
    Q -->|"Output reserve / model"| O["Chỉnh output cap hoặc model phù hợp"]
    U --> B["Tính lại budget + regression test"]
    H --> B
    R --> B
    T --> B
    S --> B
    O --> B
~~~

### 5.1. Bước 1 — Cố định mẫu lỗi

Ghi lại **model ID**, phiên bản Spring AI, loại request (`call()` hay `stream()`), tên các Advisor và thứ tự `getOrder()`, số tool call, conversation ID test và thời điểm lỗi. Nếu lỗi chỉ xảy ra ở một hội thoại, **không dùng hội thoại thật chứa PII làm fixture**. Dùng một test case có dữ liệu giả tương đương về kích thước và cấu trúc.

### 5.2. Bước 2 — Quan sát ngay trước ChatModel

`chatMemory.get(id)` chỉ phản ánh trạng thái memory, **không phải request đầy đủ**. Phương pháp đáng tin hơn:

~~~text
ChatClient + tất cả Advisor
          ↓
    ChatModel interface
          ↓
    Provider adapter
~~~

Đặt fake/spy tại **ChatModel interface** để chụp **`Prompt.getInstructions()`** và thông tin options có liên quan. Đừng chụp trước Memory/RAG Advisor rồi kết luận đó là Prompt cuối.

### 5.3. Bước 3 — Tách nguồn thay vì đoán theo tổng

Trong môi trường test, so sánh có kiểm soát:

1. Chỉ User + system, **không memory, không RAG, không tool**.
2. Thêm Memory Advisor.
3. Thêm RAG/semantic memory.
4. Thêm tool definitions và kết quả tool giả.
5. Thêm media tương đương nếu có.

Sự chênh lệch kích thước giữa các cấu hình giúp tìm nguồn phình to. **Không chạy thử bằng cách tắt ACL hoặc system policy trên production**, và không tự bỏ các thành phần bảo mật chỉ để yêu cầu đi qua provider.

### 5.4. Bước 4 — Xác nhận request thực sự đến model nào

Một ứng dụng có thể chọn model khác theo tenant, profile, fallback hoặc provider router. Nếu developer nghĩ đang dùng model context lớn nhưng runtime lại gọi model context nhỏ, việc giảm `maxMessages` chỉ là giải pháp tạm.

Xác minh **model/deployment/region/API version**, giới hạn đầu vào, giới hạn output và cách tính media/schema của chính cấu hình được gọi. Không dựa vào tên model trong comment hoặc README.

## 6. Bắt Prompt cuối bằng ChatModel giả

Để kiểm chứng mà **không gọi LLM thật**, hãy giữ **ChatClient và Advisor thật** nhưng thay ChatModel bằng fake ghi lại mọi Prompt. Cách này phát hiện phần lịch sử có thực sự được chèn, RAG có đưa tài liệu vào text không và một UserMessage dài còn tồn tại khi đi tới model hay không.

### 6.1. Tạo RecordingChatModel

~~~java
import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;
import org.springframework.ai.chat.prompt.Prompt;

import reactor.core.publisher.Flux;

public final class RecordingChatModel implements ChatModel {

    private final CopyOnWriteArrayList<Prompt> prompts =
            new CopyOnWriteArrayList<>();

    @Override
    public ChatResponse call(Prompt prompt) {
        prompts.add(prompt);
        return fixedResponse();
    }

    @Override
    public Flux<ChatResponse> stream(Prompt prompt) {
        return Flux.defer(() -> {
            prompts.add(prompt);
            return Flux.just(fixedResponse());
        });
    }

    public List<Prompt> recordedPrompts() {
        return List.copyOf(prompts);
    }

    private static ChatResponse fixedResponse() {
        return new ChatResponse(List.of(
                new Generation(new AssistantMessage("FAKE-OK"))));
    }
}
~~~

**Cách hoạt động:** fake trả `FAKE-OK`, nhưng giữ được Prompt đã được truyền vào `ChatModel.call(Prompt)`. `stream(Prompt)` dùng `Flux.defer` để capture khi subscriber thực sự chạy nhánh stream. Fake không tạo một request mạng hoặc sinh token thật.

Để test một pipeline Memory/RAG, **đừng cho fake tự thêm history hoặc tự rút ngắn Prompt**. Mục đích của fake là quan sát *đầu ra của Advisor*, không sửa lại lỗi để test pass.

### 6.2. Tạo ChatClient với window thấp nhưng input cực dài

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemoryRepository repository =
        new InMemoryChatMemoryRepository();

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(2)
        .build();

RecordingChatModel fake = new RecordingChatModel();
ChatClient client = ChatClient.builder(fake)
        .defaultSystem("Bạn là trợ lý giải thích lỗi Spring AI.")
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String hugeInput = "DỮ-LIỆU-GIẢ-".repeat(10_000);

client.prompt()
        .user(hugeInput)
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, "conv-large-001"))
        .call()
        .content();
~~~

Đây là đoạn thiết lập đặt trong một phương thức test, không phải một ứng dụng Spring Boot độc lập. **`hugeInput` chỉ là dữ liệu giả** để ép kích thước text rất lớn; nó không có ý nghĩa ngôn ngữ hay số token tương đương một provider thật.

### 6.3. Đo số Message và độ dài text trên Prompt

~~~java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

Prompt captured = fake.recordedPrompts().get(0);

List<Message> instructions = captured.getInstructions();

long userMessageCount = instructions.stream()
        .filter(m -> m.getMessageType() == MessageType.USER)
        .count();

int textCharacters = instructions.stream()
        .map(Message::getText)
        .filter(Objects::nonNull)
        .mapToInt(String::length)
        .sum();

System.out.println("messageCount=" + instructions.size());
System.out.println("userMessageCount=" + userMessageCount);
System.out.println("textCharacters=" + textCharacters);
~~~

**Không in nội dung Prompt ra console**. Đoạn minh họa chỉ ghi **số lượng, độ dài**, không chứa dữ liệu người dùng. Trong CI/production, nên xuất metric tổng hợp và có chính sách không lưu raw prompt.

**Cần phân biệt:**

- `instructions.size()`: đếm Message của Prompt mà fake nhìn thấy.
- `textCharacters`: tổng độ dài text Java, **không phải token**.
- `captured.getOptions()`: chứa cấu hình request/model; có thể bao gồm tool definitions hoặc output limit theo provider.
- Media/audio/video hoặc tool schema **không được đếm hết** bằng `Message.getText()`.

Do đó đây là **bước phân tích cấu trúc**, không phải phép đo context tokens đáng tin cậy cuối cùng.

### 6.4. Kiểm tra biến động theo Advisor

Tạo hai ChatClient test dùng cùng fake type:

~~~text
A: ChatClient + Memory Advisor
B: ChatClient + Memory Advisor + RAG Advisor
~~~

Cho cùng USER text và cùng nguồn memory hợp lệ, capture Prompt mỗi phương án rồi so sánh tổng text length, Message types và marker tài liệu. Nếu B lớn hơn nhiều, **RAG là nguồn chênh lệch**. Nếu A đã lớn, xem system, history hoặc user input.

**Không dùng cùng một repository để chạy test A rồi B liên tiếp mà không reset**: lời gọi A có thể ghi thêm message, khiến dữ liệu của B không còn tương đương và kết luận sai.

## 7. Tính ngân sách token thay vì chỉ đếm message

Một phương pháp thực tế là phân bổ ngân sách trước khi ChatModel gửi request. Với model có context window `C`, hãy dự tính:

\[
T_\text{input} + T_\text{output-reserve} + T_\text{safety} \le C
\]

Trong đó **input** có thể bao gồm:

\[
T_\text{input} \approx T_\text{system}
+ T_\text{history}
+ T_\text{user}
+ T_\text{RAG}
+ T_\text{semantic-memory}
+ T_\text{tools}
+ T_\text{media}
+ T_\text{provider-overhead}
\]

**Đây là mô hình lập ngân sách**, không phải phép tính mà mọi provider thực hiện nguyên xi. Một số provider có giới hạn input và output độc lập, và các loại reasoning/media có cách hạch toán đặc biệt. Hãy đối chiếu model thực tế, không lấy công thức chung để vượt giới hạn cụ thể của provider.

### 7.1. Ví dụ tính ngân sách cho context 8.192

| Thành phần | Token giả định | Ghi chú |
|---|---:|---|
| System + prompt template | 1.200 | Chỉ dẫn cố định |
| History (dù chỉ vài Message) | 1.700 | Message dài |
| User input hiện tại | 2.800 | Paste log/source |
| RAG documents | 2.100 | Vài chunk |
| Tool definitions + kết quả | 500 | Schema và tool text |
| Dự trữ output | 1.200 | Giới hạn sinh câu trả lời |
| Khoảng dự phòng | 300 | Overhead/ước lượng sai |
| **Tổng dự kiến** | **9.800** | **Vượt 1.608 so với 8.192** |

Tổng ở bảng là số học **minh họa**; không phải thông số của một model Spring AI cụ thể. Dù `maxMessages=4`, hệ thống vẫn phải **cắt giảm ít nhất khoảng 1.608 token theo cách tính giả định**, tốt hơn là giảm nhiều hơn để có safety margin.

### 7.2. Phân chia budget theo ưu tiên

Một phương án mới:

| Thành phần | Budget mục tiêu |
|---|---:|
| System + policy bắt buộc | 1.200 |
| History chọn lọc/tóm tắt | 800 |
| User input đã chia/thu gọn | 1.200 |
| RAG đoạn thật sự liên quan | 1.000 |
| Tool definitions/results | 400 |
| Dự trữ output | 1.200 |
| Dự phòng | 300 |
| **Tổng** | **6.100** |

Như vậy còn **2.092** token trong giả định context 8.192, giúp giảm rủi ro khi token estimator chưa chính xác hoặc request có metadata bổ sung.

**Ưu tiên an toàn:** đừng bỏ system policy, filter tenant hoặc yêu cầu xác nhận tool để tiết kiệm token. Trước tiên loại nội dung RAG không liên quan, history lặp, tool output quá chi tiết và input có thể xử lý theo từng đoạn.

### 7.3. Java: một hàm tính ngân sách thuần

~~~java
public record ContextBudget(
        int contextLimit,
        int outputReserve,
        int providerOverheadReserve,
        int safetyMargin) {

    public ContextBudget {
        if (contextLimit <= 0
                || outputReserve < 0
                || providerOverheadReserve < 0
                || safetyMargin < 0) {
            throw new IllegalArgumentException(
                    "Invalid context budget");
        }
        if ((long) outputReserve
                + providerOverheadReserve
                + safetyMargin >= contextLimit) {
            throw new IllegalArgumentException(
                    "No room for prompt input");
        }
    }

    public int availableInputTokens() {
        return contextLimit
                - outputReserve
                - providerOverheadReserve
                - safetyMargin;
    }

    public boolean fits(int estimatedInputTokens) {
        return estimatedInputTokens >= 0
                && estimatedInputTokens <= availableInputTokens();
    }
}
~~~

Hàm này **chỉ tính budget số học**. Phần khó là lấy `estimatedInputTokens` đáng tin theo model/tokenizer và toàn bộ request thực tế. Không dùng `text.length()/4` như một kiểm chứng bảo đảm; tỷ lệ ký tự/token biến đổi mạnh theo tiếng Việt, mã nguồn, emoji, JSON và provider.

### 7.4. Unit test ngân sách

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class ContextBudgetTest {

    @Test
    void reservesOutputAndSafetyBeforeAdmittingInput() {
        ContextBudget budget =
                new ContextBudget(8192, 1200, 300, 300);

        assertThat(budget.availableInputTokens())
                .isEqualTo(6392);

        assertThat(budget.fits(6392)).isTrue();
        assertThat(budget.fits(6393)).isFalse();
    }
}
~~~

Đây là unit test của **công thức phân bổ**, không khẳng định 6.392 token ước tính sẽ luôn vừa provider. Hãy kiểm tra lượng token thực tế từ provider với các trường hợp biên và điều chỉnh safety margin.

### 7.5. Đối chiếu với token usage thật sau lời gọi thành công

Spring AI cung cấp usage qua metadata khi provider trả dữ liệu:

~~~java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = client.prompt()
        .user("Một câu hỏi thử nghiệm ngắn")
        .call()
        .chatResponse();

if (response != null
        && response.getMetadata() != null
        && response.getMetadata().getUsage() != null) {

    var usage = response.getMetadata().getUsage();
    Integer promptTokens = usage.getPromptTokens();
    Integer completionTokens = usage.getCompletionTokens();
    // Ghi metric tổng hợp khi provider thực sự cung cấp số liệu.
}
~~~

**Cẩn trọng:** giao diện `Usage` thuộc package `org.springframework.ai.chat.metadata` ở các bản Spring AI hiện hành; đoạn ví dụ dùng `var` để tránh phải import. Một `RecordingChatModel` giả thường **không có usage thật**, còn lỗi bị provider từ chối trước khi sinh response có thể không trả usage. Đối với tool loops, usage ở ChatClient có thể được **cộng dồn qua các lần gọi model**; khi xác định một prompt nào vượt context, cần quan sát **từng call**, không chỉ cộng cả lượt.

## 8. Giải pháp cho từng nguồn phình to

### 8.1. User input dài: giới hạn, phân đoạn hoặc yêu cầu thu hẹp

Nếu câu hỏi mới đã lớn hơn **phần ngân sách còn lại**, không có window history nào khắc phục hoàn toàn. Có thể:

1. **Giới hạn độ dài ở API** theo byte/ký tự để ngăn input quá lớn, nhưng đây chỉ là lớp sơ bộ, không phải giới hạn token cuối.
2. **Ước lượng token thực** bằng tokenizer tương thích model trước khi gọi provider.
3. **Yêu cầu người dùng chọn phạm vi** (đoạn code, thời gian trong log, trường dữ liệu cần phân tích) thay vì cắt tùy tiện.
4. **Phân đoạn tài liệu** rồi xử lý theo map–reduce hoặc từng phần có cấu trúc.
5. Với file lớn, **index vào hệ thống retrieval**, chỉ lấy chunk liên quan cho từng câu hỏi.
6. Trả một lỗi nghiệp vụ rõ ràng nếu **nội dung tối thiểu bắt buộc** vẫn vượt giới hạn.

Ví dụ workflow cho log:

~~~mermaid
flowchart TD
    L["Log lớn"] --> P["Parse + lọc trường/loại secret"]
    P --> K["Chia theo time range / trace ID"]
    K --> F["Tóm tắt từng nhóm với budget"]
    F --> J["Gộp các summary đã kiểm chứng"]
    J --> Q["Trả lời câu hỏi cụ thể của user"]
~~~

**Không cắt ngẫu nhiên giữa JSON/stack trace** nếu người dùng cần sự kiện đầy đủ hoặc tính toàn vẹn của record. Chọn ranh giới theo cấu trúc và ghi rõ những phần không được phân tích.

### 8.2. History dài: giảm theo token, giữ nguyên cấu trúc lượt

`maxMessages=10` có thể được giảm xuống 4 để giảm lịch sử, nhưng **không chắc đủ**. Giải pháp mạnh hơn là phân bổ **token budget cho history**, chọn **các lượt gần** rồi tóm tắt những lượt cũ có giá trị.

~~~text
History trước:
  U1 A1 U2 A2 U3 A3 U4 A4 U5 A5

Sau giảm có kiểm soát:
  SUMMARY(U1..A3) + U4 A4 + U5 A5
~~~

Tóm tắt nên giữ:

- thực thể/nhiệm vụ đang được nói đến;
- quyết định hoặc ràng buộc được người dùng chấp thuận;
- thông tin nguồn còn hiệu lực;
- nhãn thiếu chắc chắn hoặc câu hỏi còn mở;
- những dữ kiện cần kiểm chứng lại từ nguồn hiện tại.

**Không đưa mọi chi tiết nhạy cảm vào summary chỉ vì trước đó chúng nằm trong transcript.** Summary là dữ liệu mới cần phân quyền, retention và khả năng xóa.

### 8.3. Không cắt đôi một lượt công cụ

Một lượt có thể là:

~~~text
USER: "Kiểm tra đơn hàng 42"
ASSISTANT_TOOL_CALL: getOrder(42), toolCallId=x1
TOOL_RESPONSE: {"status":"SHIPPED"}, toolCallId=x1
ASSISTANT_FINAL: "Đơn hàng đang vận chuyển."
~~~

Nếu cắt bằng cách chỉ lấy **3 Message cuối** một cách máy móc, mô hình có thể thấy ToolResponse mà không còn UserMessage hoặc AssistantToolCall tương ứng. Điều này gây lỗi định dạng, hiểu sai nguồn dữ liệu hoặc không thể tái dựng tool loop.

Theo tài liệu Spring AI, `MessageWindowChatMemory` ở các bản hiện hành cố gắng **evict theo ranh giới turn**, không cắt giữa một lượt. Với Session Memory 2.1, compaction cũng giữ ranh giới turn và có nguyên tắc riêng cho tool events.

**Ngoại lệ cần biết:** nếu một lượt đơn lẻ đã rất dài, chiến lược giữ **lượt mới nhất hoàn chỉnh** có thể vẫn vượt token budget. Khi đó không thể giải quyết bằng cách xóa lượt cũ; phải hạn chế độ dài tool results hoặc chia lại workflow.

### 8.4. RAG: giảm lượng bằng chứng mà không làm mất nguồn

Với modular RAG:

~~~java
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;

var rag = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(
                VectorStoreDocumentRetriever.builder()
                        .vectorStore(vectorStore)
                        .topK(3)
                        .similarityThreshold(0.65)
                        .build())
        .build();
~~~

Giả định `vectorStore` đã được tạo/index và **truy vấn có filter quyền theo tenant/user**. Ví dụ này giới hạn **số kết quả retrieval**, **chưa giới hạn tổng token của chunks**.

Một giải pháp production thường cần phối hợp:

| Kỹ thuật | Cải thiện | Cần thận trọng |
|---|---|---|
| Chunking khi ingest | Mỗi Document nhỏ hơn | Chunk quá ngắn mất liên hệ, overlap tạo trùng |
| `topK` nhỏ hơn | Giảm số Document | Có thể bỏ bằng chứng cần thiết |
| Similarity threshold | Loại kết quả kém liên quan | Điểm số phụ thuộc embedding/backend |
| Dedup theo source/đoạn | Tránh đưa cùng text nhiều lần | Không làm mất các bản có nội dung khác |
| DocumentPostProcessor | Rerank/filter/compress | Có thể thêm chi phí nếu dùng model |
| Chỉ trích đoạn liên quan | Giảm token | Giữ metadata nguồn và câu trích không bị sai lệch |
| Budget riêng cho RAG | Chặn vượt ngân sách | Cần token estimator và fallback khi thiếu bằng chứng |

**Không đưa toàn bộ một Document 100 trang** vào prompt chỉ vì VectorStore trả một chunk có tên tài liệu ấy. Chia nhỏ ở ingest, kiểm tra đường pipeline có vô tình **gộp lại full file** sau retrieval hay không.

### 8.5. Semantic memory: lấy fact chọn lọc

Với `VectorStoreChatMemoryAdvisor`, hãy kiểm tra text được đưa vào system message qua template. Các fact người dùng đã phê duyệt có thể quan trọng hơn toàn bộ chat history, nhưng cũng cần:

- ưu tiên **fact đang có hiệu lực**;
- giới hạn số và độ dài fact;
- loại bản trùng/đã thu hồi;
- lọc đúng conversation/tenant;
- không nhầm fact được truy xuất với system policy;
- dọn các fact không còn giá trị hoặc không còn quyền sử dụng.

Nếu một fact chỉ là câu trả lời sai của model ở lượt cũ, việc lưu lại thành semantic memory rồi liên tục chèn vào system prompt vừa gây tốn token, vừa làm lỗi sai khó được sửa.

### 8.6. Tool results: trả đúng phần cần thay vì raw payload

Một tool `getOrders()` trả **1.000 dòng JSON** có thể làm prompt ở vòng tiếp theo tăng đột biến. Thay vì trả tất cả:

- phân trang/giới hạn bản ghi và chỉ cho những trường được phép;
- truy xuất theo ID/điều kiện rõ ràng;
- trả **summary có cấu trúc** cùng link/reference nội bộ có kiểm tra quyền;
- giữ một **operation ID** để model dùng ở lượt sau thay vì mang toàn bộ payload;
- giảm các tool không cần thiết trong `.defaultTools()`.

**Không cắt JSON tùy ý giữa chuỗi hoặc object** rồi kỳ vọng model hiểu chính xác. Tạo response schema nhỏ hơn hoặc paginate tại backend. Tool service vẫn phải kiểm tra ACL và ngăn lộ dữ liệu; giới hạn token không thay thế quyền.

### 8.7. System prompt: giảm trùng lặp chứ không bỏ bảo vệ

Hãy rà soát phần system và prompt template:

~~~text
defaultSystem
  + .system(...) theo request
  + policy trong Memory Advisor
  + RAG contextual template
  + developer/tool instructions
~~~

Không giả định mọi phần được nối theo đúng công thức trên ở tất cả version; **capture Prompt** để biết thực tế. Nếu cùng một quy định được lặp bốn lần, hợp nhất vào một chỉ dẫn ngắn, rõ, nhất quán. Dữ liệu tham khảo không nên bị đưa nhầm thành một SystemMessage dài.

**Không tối ưu bằng cách tắt phân quyền, loại bỏ hướng dẫn không tiết lộ secrets hoặc bỏ xác nhận tool** chỉ vì system text quá dài. Ưu tiên nén phần diễn giải dư thừa và di chuyển tài liệu ngoài sang RAG đã lọc.

## 9. Spring AI 2.1: Session Memory và token-aware compaction

Một điểm về phiên bản: **ChatMemory**, `ChatMemoryRepository`, `MessageWindowChatMemory` và `MessageChatMemoryAdvisor` được đánh dấu **deprecated từ Spring AI 2.1**, hướng thay thế là **Session Memory**. Ở dự án đang dùng 2.0/1.x, ví dụ `maxMessages` vẫn hữu ích; với dự án 2.1, nên đánh giá compaction của session.

### 9.1. Window theo event, turn và token

Spring AI 2.1 cung cấp `WindowCompactionStrategy`:

~~~java
import org.springframework.ai.session.compaction.WindowCompactionStrategy;

var byEvents = WindowCompactionStrategy.builder()
        .lastEvents(20)
        .build();

var byTurns = WindowCompactionStrategy.builder()
        .lastTurns(10)
        .build();

var byTokens = WindowCompactionStrategy.builder()
        .tokenBudget(4000)
        .build();
~~~

Những đoạn này là các **lựa chọn cấu hình**, không phải ba chiến lược chạy đồng thời. Với `tokenBudget(4000)`, framework chọn một active view của **session** theo bộ ước lượng token, trừ phần **pinned events** trước khi chọn suffix.

### 9.2. Trigger theo token

~~~java
import org.springframework.ai.session.compaction.TokenCountTrigger;
import org.springframework.ai.session.compaction.WindowCompactionStrategy;

var trigger = TokenCountTrigger.builder()
        .threshold(4000)
        .build();

var strategy = WindowCompactionStrategy.builder()
        .tokenBudget(3500)
        .build();

var result = sessionService.compact(
        sessionId, trigger, strategy);

boolean unchanged = result.isUnchanged();
~~~

`sessionService` là bean `SessionService`, còn `sessionId` phải được tạo và kiểm tra quyền theo ứng dụng. **TokenCountTrigger** dùng **TokenCountEstimator** (mặc định được tài liệu mô tả là JTokkit), không phải bộ đếm token provider đã xác nhận.

**Thận trọng quan trọng:** khi dùng ChatClient, `SessionTurnAdvisor` có thể compact **sau khi lượt gọi trả về**. Nếu **request đầu tiên đã quá dài**, nó có thể thất bại **trước khi** đợt compaction sau lượt có cơ hội chạy. Vì vậy, luôn cần **preflight token budget** cho request hiện tại.

### 9.3. Vì sao tokenBudget của Session vẫn chưa chặn mọi lỗi?

Các tình huống:

1. **Pinned system prompt** một mình đã gần bằng budget.
2. **Lượt mới nhất** rất dài: chiến lược giữ turn hoàn chỉnh nên không thể cắt nó mà không làm sai ngữ nghĩa.
3. **User input hiện tại** chưa được tính vào active view nếu thời điểm compaction trước khi lượt được append.
4. **RAG, tool schemas, media, output reserve** nằm ngoài phạm vi estimation của Session Memory.
5. Tokenizer mặc định không trùng cách tính đặc thù của provider.

Do đó: **Session compaction chỉ quản lý phần memory view**. Để kiểm soát toàn yêu cầu, cần tổng budget tại ranh giới ChatModel, tính cả những thành phần khác và áp dụng chính sách từ chối/chia nhỏ khi không thể đáp ứng.

### 9.4. Có thể tóm tắt phần cũ bằng ChatModelSummarizer

Spring AI 2.1 hỗ trợ `ChatModelSummarizer` cho session compaction, thay các lượt cũ bằng một summary turn trong active view. Các sự kiện cũ vẫn tồn tại trong **append-only log**; compaction thay **view**, không mặc định là xóa dữ liệu để bảo đảm retention.

Tóm tắt có thể giúp giảm token nhưng có giới hạn:

- bản tóm tắt cũng có token và có thể tăng dài theo thời gian;
- phép tóm tắt có thể bỏ sót điều kiện/ngoại lệ quan trọng;
- lời gọi model để tóm tắt có **chi phí** và có thể tự vượt context khi đầu vào quá lớn;
- **không** đưa nội dung không đáng tin từ history thành system instruction đáng tin;
- test cần kiểm tra câu hỏi nối tiếp vẫn tìm đúng chủ thể từ summary.

Với history rất lớn, dùng **tóm tắt phân tầng theo chunk** hoặc compaction theo lượt để giữ ngữ cảnh có thể xử lý được, không gửi toàn bộ transcript tới summarizer một lần.

### 9.5. So sánh hướng xử lý theo phiên bản

| API/version | Điều giới hạn | Khi nào vẫn vượt context? |
|---|---|---|
| Legacy `MessageWindowChatMemory.maxMessages(n)` | Số Message / turn eviction | Một message dài, system, RAG, tool, media |
| Session `lastEvents(n)` | Event trong active view | Một event/lượt dài; pinned context |
| Session `lastTurns(n)` | Lượt hoàn chỉnh | Một lượt tool-heavy dài |
| Session `tokenBudget(n)` | Token **ước tính** trong view | Ngoài view có RAG/tools/user/output |
| Session `ChatModelSummarizer` | Nén lịch sử cũ thành summary | Summary sai/lâu, summarizer quá tải |
| Gate budget trước ChatModel | Toàn request theo estimator được chọn | Estimator lệch provider; cấu trúc media/hidden overhead |

**Không có một cấu hình đơn lẻ nào thay thế được việc đo Prompt cuối và kiểm tra giới hạn model thật.**

## 10. Những tình huống dễ làm kết luận chẩn đoán sai

### 10.1. Test một memory nhưng ChatClient sử dụng memory khác

Giả sử ứng dụng có hai bean:

~~~java
ChatMemory memoryA = MessageWindowChatMemory.builder()
        .maxMessages(3)
        .build();

ChatMemory memoryB = MessageWindowChatMemory.builder()
        .maxMessages(20)
        .build();
~~~

Nếu ChatClient thật đăng ký **MessageChatMemoryAdvisor.builder(memoryB)**, kiểm tra **memoryA.get(...)** không giúp tìm lỗi. Với Spring bean có nhiều implementation, qualifier hoặc các nơi tự gọi ChatClient.builder, phải xác nhận **instance nào** được inject vào Advisor của đường request lỗi.

**Cách điều tra:** tạo fixture nhỏ với cùng cách wiring thực tế; thay ChatModel bằng fake để đọc Prompt. Không đo một repository khác rồi kết luận cấu hình maxMessages bị bỏ qua.

### 10.2. Có nhiều nơi cùng thêm history

Một service có thể đọc lịch sử rồi tự nối vào user text, trong khi Memory Advisor cũng chèn các Message cũ. Kết quả:

~~~text
UserMessage = câu hỏi + toàn bộ history đã nối thủ công
Memory Advisor = chèn lại các Message từ ChatMemory
Prompt cuối = history xuất hiện hai lần
~~~

Chọn **một chủ sở hữu của việc đưa history vào prompt**. Nếu dùng Memory Advisor, tránh tự nối transcript vào UserMessage, trừ khi đó là một nhiệm vụ tóm tắt có chủ đích. Kiểm tra các lần đăng ký Advisor trùng ở defaultAdvisors và tại prompt request.

### 10.3. Lỗi nằm ở ChatModel nội bộ, không ở final answer model

Một lượt có thể có nhiều model calls:

~~~text
Model A: rewrite query cho RAG
Model B: rerank / summarize Document hoặc history
Model C: final assistant answer
Model D: các vòng tool calling
~~~

Prompt lớn có thể gây lỗi **ở Model A hoặc B**, ngay cả khi final Prompt của Model C nhỏ. Vì vậy, capture final ChatModel chưa đủ cho toàn pipeline. Hãy phân loại từng lời gọi bằng tên workflow, model ID, attempt ID và ước lượng tokens ở chính ranh giới đó. Một query transformer tự gọi lại cùng ChatClient chứa RAG Advisor còn có thể gây vòng lặp.

### 10.4. Streaming, retry và context thay đổi giữa các attempt

Với ChatClient.stream().content(), một Flux lạnh bị subscribe hai lần có thể khởi chạy lại pipeline. Lúc retry, trạng thái memory, RAG results hoặc tool outputs có thể khác lần đầu. Để chẩn đoán:

1. Ghi conversationId, turnId, attemptId theo chính sách logging an toàn.
2. Đếm số subscription, số ChatModel calls và số vòng tool.
3. Đo kích thước Prompt ở **mỗi attempt**, không chỉ đầu tiên.
4. Phân biệt cancel, error và complete; không mặc định một stream bị hủy đã lưu final response.
5. Nếu retry có side effect, áp dụng idempotency cho tool và memory write.

### 10.5. Tổng ký tự thấp nhưng request vẫn quá dài

Một số nguyên nhân không hiển thị hết bằng Message.getText():

- Tool JSON schema hoặc structured options.
- Image/audio/video parts tính token theo provider.
- Role/name/formatting overhead khi serializing.
- Prompt template và output format cấu trúc.
- Model thực khác với tokenizer dùng offline.
- Giới hạn input riêng nhỏ hơn context window mong đợi.

Hãy kiểm tra Message types, Prompt options, media và thông tin usage/provider. Nếu thiếu estimator cho modality nào đó, cần **hạn mức modality riêng**, không tự xem số ký tự text là tổng context tokens.

### 10.6. Đổi sang model context lớn hơn không chữa mọi nguyên nhân

Nâng model có thể giúp một request vừa hạn, nhưng không sửa lịch sử bị nhân đôi, RAG chunk khổng lồ, tool result không giới hạn hoặc quyền truy xuất sai. Khi context lớn hơn, chi phí, độ trễ và nguy cơ nhiễu ngữ cảnh có thể tăng. **Vẫn cần ngân sách và regression tests** để kiểm soát dữ liệu tăng trong tương lai.

## 11. Kiểm thử hồi quy không dùng dịch vụ LLM

Sử dụng **RecordingChatModel** ở mục 6 cùng JUnit 5/AssertJ. Không cần API key, token thật hoặc request mạng vì fake là ChatModel cuối. Những trường hợp dưới đây **chỉ chứng minh kích thước và cấu trúc Prompt**, còn điều kiện provider từ chối cần có estimator/provider contract test riêng.

### 11.1. Một UserMessage lớn vẫn được gửi khi maxMessages bằng 2

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.ai.chat.prompt.Prompt;

class HugeInputDespiteMessageWindowTest {

    @Test
    void giantUserTextIsStillOneMessage() {
        RecordingChatModel fake = new RecordingChatModel();

        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(2)
                .build();

        ChatClient client = ChatClient.builder(fake)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();

        String huge = "DEMO-VERY-LONG-TEXT-".repeat(10_000);

        String answer = client.prompt()
                .user(huge)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, "test-conv"))
                .call()
                .content();

        assertThat(answer).isEqualTo("FAKE-OK");
        assertThat(fake.recordedPrompts()).hasSize(1);

        Prompt captured = fake.recordedPrompts().get(0);

        List<String> userTexts =
                captured.getInstructions().stream()
                        .filter(message ->
                                message.getMessageType()
                                        == MessageType.USER)
                        .map(Message::getText)
                        .toList();

        assertThat(userTexts).contains(huge);
        assertThat(huge.length()).isGreaterThan(100_000);
    }
}
~~~

**Điều test chứng minh:** số Message thấp nhưng có một USER message dài hơn 100.000 ký tự trong Prompt. **Điều test không chứng minh:** số token chính xác hoặc request có vượt giới hạn mọi model không. Fake không có tokenizer tương đương provider.

### 11.2. Một RAG Document cũng có thể làm Prompt tăng vọt

Ví dụ giả lập retriever trả một Document cực dài, không cần VectorStore hoặc EmbeddingModel:

~~~java
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;

RecordingChatModel fake = new RecordingChatModel();

DocumentRetriever hugeRetriever = query ->
        List.of(new Document(
                "RAG-MARKER-001:" + "X".repeat(80_000)));

var ragAdvisor = RetrievalAugmentationAdvisor.builder()
        .documentRetriever(hugeRetriever)
        .build();

ChatClient ragClient = ChatClient.builder(fake)
        .defaultAdvisors(ragAdvisor)
        .build();

ragClient.prompt()
        .user("Hãy giải thích tài liệu tham khảo.")
        .call()
        .content();
~~~

Đây là **đoạn test setup**, dùng dependency Spring AI **spring-ai-rag**. Kiểm tra marker trong Prompt capture:

~~~java
import java.util.Objects;
import java.util.stream.Collectors;

String allPromptText =
        fake.recordedPrompts().get(0)
                .getInstructions().stream()
                .map(m -> m.getText())
                .filter(Objects::nonNull)
                .collect(Collectors.joining("\n"));

assertThat(allPromptText)
        .contains("RAG-MARKER-001:");
assertThat(allPromptText.length())
        .isGreaterThan(80_000);
~~~

Kết quả cho thấy **khâu augment prompt** đưa text Document vào yêu cầu gửi model. Không suy ra VectorStore thật có thể trả Document này với quyền đúng; đó là **bài integration test ACL và retrieval riêng**.

### 11.3. So sánh nhiều cấu hình theo cùng fixture

Tạo dữ liệu test nhất quán:

~~~text
Fixture 1: chỉ system + USER hiện tại
Fixture 2: system + USER + Memory Advisor (history 4 message)
Fixture 3: fixture 2 + RAG Document 20.000 ký tự
Fixture 4: fixture 3 + tool description dài
~~~

Với mỗi fixture, capture:

- số Message theo role;
- số ký tự text theo role;
- có/không có marker history, RAG và tool data;
- thông tin options/cấu hình gửi tới provider;
- số model calls và tool iterations nếu có.

So sánh phần chênh lệch; **đừng dùng một repository chung rồi chạy tất cả fixture liên tiếp** vì ChatClient có thể ghi thêm history làm dữ liệu không còn giống nhau.

### 11.4. Test giới hạn history nhưng giữ cấu trúc Message

Chuẩn bị:

~~~text
SYSTEM: chính sách giả
USER: câu 1
ASSISTANT: trả lời 1
USER: câu 2
ASSISTANT: trả lời 2
USER: câu 3
~~~

Sau window/compaction cần kiểm tra:

1. SystemMessage bắt buộc vẫn được giữ theo contract của Advisor.
2. UserMessage mới nhất chưa bị cắt mất nội dung theo cách làm sai yêu cầu.
3. Không giữ ToolResponse mồ côi thiếu User/AssistantToolCall.
4. Không có dữ liệu của conversation B trong Prompt A.
5. Summary không biến thông tin USER thành chỉ thị SYSTEM giả.

**Kích thước Prompt là một bất biến hiệu năng; quyền đọc đúng nguồn là một bất biến bảo mật riêng.** Không vì đã vừa token budget mà bỏ bài kiểm thử tenant ACL.

### 11.5. Test chính xác ngưỡng của ContextBudget

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;

class ContextBudgetBoundaryTest {

    @Test
    void checksInclusiveInputLimit() {
        ContextBudget budget =
                new ContextBudget(8192, 1200, 300, 300);

        assertThat(budget.availableInputTokens())
                .isEqualTo(6392);
        assertThat(budget.fits(6391)).isTrue();
        assertThat(budget.fits(6392)).isTrue();
        assertThat(budget.fits(6393)).isFalse();
    }
}
~~~

Đừng coi phép test số học là đủ cho provider: phải đánh giá **estimator sai lệch bao nhiêu** trên dữ liệu token usage thật. Thử thêm đầu vào tiếng Việt, emoji, code, JSON, schema dài, media và giới hạn output khác nhau.

### 11.6. Test lỗi provider mà không thực sự gọi provider

Một fake có thể chủ động ném lỗi khi Prompt có **số ký tự vượt ngưỡng giả**:

~~~java
int maxSyntheticCharacters = 10_000;

int charCount = prompt.getInstructions().stream()
        .map(Message::getText)
        .filter(java.util.Objects::nonNull)
        .mapToInt(String::length)
        .sum();

if (charCount > maxSyntheticCharacters) {
    throw new IllegalArgumentException(
            "SYNTHETIC_PROMPT_TOO_LARGE");
}
~~~

Đặt đoạn này **bên trong một fake ChatModel test** đang nhận biến **prompt**. Tên lỗi có tiền tố SYNTHETIC để người học không hiểu nhầm đó là mã lỗi chuẩn của Spring AI/provider.

Với fake lỗi này có thể xác minh:

- API của ứng dụng bắt lỗi và trả message dễ hiểu, không lộ raw prompt;
- không tiếp tục retry không giới hạn một input chắc chắn quá lớn;
- trạng thái Memory Advisor không bị ghi thêm một “final answer” giả sau khi call thất bại;
- cách xử lý khi input buộc phải được chia nhỏ.

**Không giả định** mọi Memory Advisor/version ghi USER Message đúng cùng một thời điểm trước/sau lỗi. Kiểm tra trạng thái repository thực tế trong từng test.

## 12. Một ca chẩn đoán hoàn chỉnh: lỗi chỉ xuất hiện khi bật RAG

### 12.1. Triệu chứng

Một chatbot tài liệu cấu hình:

~~~java
ChatMemory memory = MessageWindowChatMemory.builder()
        .maxMessages(6)
        .build();
~~~

Tại màn hình chat, người dùng chỉ hỏi:

~~~text
"Trong tài liệu dự án, cấu hình Redis memory TTL nằm ở đâu?"
~~~

Nhưng request vẫn bị provider từ chối vì vượt giới hạn input. Người vận hành kiểm tra **memory.get(id).size() = 5** và định tăng maxMessages lên 10 vì cho rằng model cần thêm lịch sử.

**Sai hướng chẩn đoán:** tăng maxMessages có thể làm tình trạng nặng hơn. Cần kiểm tra request cuối:

~~~text
System policy:              ~1.000 token
History 5 message:            ~850 token
User question:                ~45 token
RAG Document 1:            ~3.600 token
RAG Document 2:            ~4.200 token
RAG Document 3:            ~2.900 token
Tool schemas / formatting:   ~500 token
Output reserve:            ~1.000 token
Safety:                      ~300 token
-------------------------------------
Tổng giả định:             ~14.395 token
~~~

Ví dụ số token giả định này cho thấy **10.700 token đến từ ba Document**, còn history chỉ khoảng 850. Vấn đề nằm ở **cấu hình retrieval/ingestion** chứ không ở số history message.

### 12.2. Các bước sửa cụ thể

1. **Xác minh model ID** và context/input limit của deployment đang chạy.
2. Dùng RecordingChatModel ghi Prompt trước khi gọi provider trong test tương đương.
3. Đánh dấu mỗi Document bằng source ID; xác định ba tài liệu đang chứa quá nhiều nội dung.
4. Kiểm tra ingestion có tạo chunk quá lớn hoặc bước augmenter có lấy lại **toàn file** không.
5. Giảm `topK` có kiểm chứng; chọn trích đoạn thực sự có bằng chứng và xử lý tài liệu trùng.
6. Áp dụng **RAG token budget**, giữ tên/ID nguồn để câu trả lời có thể truy vết.
7. Nếu bằng chứng cần thiết không vừa, đề nghị người dùng thu hẹp câu hỏi hoặc chia workflow tìm kiếm thành nhiều bước.
8. Chạy lại fake test; sau đó kiểm tra usage/giới hạn ở provider sandbox theo chính sách kiểm thử.

### 12.3. Không chọn Document chỉ theo độ dài

Một tài liệu ngắn nhưng sai chủ đề có thể làm model trả lời sai. Đừng tối ưu bằng cách lấy các Document nhỏ nhất một cách mù quáng. Hãy chọn **nguồn được phép + có liên quan + đủ bằng chứng**, rồi áp dụng budget.

Một policy đơn giản cho danh sách Document **đã được retriever xếp theo thứ tự ưu tiên** có thể viết bằng Java thuần:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.ToIntFunction;

record EvidenceChunk(
        String documentId, String text) {}

public final class EvidenceBudgetPicker {

    private EvidenceBudgetPicker() {}

    public static List<EvidenceChunk> choose(
            List<EvidenceChunk> orderedCandidates,
            ToIntFunction<String> estimateTokens,
            int tokenBudget) {

        if (tokenBudget < 0) {
            throw new IllegalArgumentException("tokenBudget < 0");
        }

        List<EvidenceChunk> selected = new ArrayList<>();
        int remaining = tokenBudget;

        for (EvidenceChunk chunk : orderedCandidates) {
            int tokens = estimateTokens.applyAsInt(chunk.text());
            if (tokens < 0) {
                throw new IllegalArgumentException(
                        "Invalid token estimate");
            }
            if (tokens > remaining) {
                continue;
            }
            selected.add(chunk);
            remaining -= tokens;
        }

        return List.copyOf(selected);
    }
}
~~~

**Giới hạn của ví dụ:** `estimateTokens` là hàm **ứng dụng phải triển khai**, đúng tokenizer/model/format. `EvidenceChunk` là kiểu package-private, còn `EvidenceBudgetPicker` là lớp public; có thể đặt hai kiểu trong cùng file `EvidenceBudgetPicker.java` nếu cùng package. Code chỉ tính token của **text chunk**, chưa trừ overhead khi augment context, metadata source và prompt template; cần trừ trước vào budget. Nó **không rerank**, không rút gọn Document, và có thể bỏ qua chunk dài dù quan trọng. Khi thiếu bằng chứng, hãy trả **không đủ nguồn** hoặc xử lý trích đoạn/summary có kiểm soát, không tự bịa câu trả lời.

### 12.4. Kiểm thử policy chọn chunk

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import java.util.List;
import org.junit.jupiter.api.Test;

class EvidenceBudgetPickerTest {

    @Test
    void skipsChunkThatDoesNotFit() {
        var candidates = List.of(
                new EvidenceChunk("doc-A", "123456789"),
                new EvidenceChunk("doc-B", "AB"),
                new EvidenceChunk("doc-C", "XYZ"));

        // Estimator giả dùng số ký tự như một đơn vị thử nghiệm.
        // KHÔNG coi đây là tokenizer thực của provider.
        var selected = EvidenceBudgetPicker.choose(
                candidates, String::length, 5);

        assertThat(selected.stream()
                .map(EvidenceChunk::documentId).toList())
                .containsExactly("doc-B", "doc-C");
    }
}
~~~

Phép thử minh họa **budget algorithm**, không xác nhận độ chính xác của tokenizer. Để ngăn hallucination, nên có thêm test nội dung mà tài liệu bắt buộc phải xuất hiện khi câu hỏi cần nó.

## 13. Hành vi khi không thể thu gọn an toàn

Đừng mặc định mọi prompt phải được gửi đi. Một chiến lược fail-safe nên phân biệt:

| Điều kiện | Hành vi thích hợp |
|---|---|
| History hơi dài | Bỏ lượt cũ theo ranh giới turn/tóm tắt có kiểm chứng |
| RAG có nhiều tài liệu trùng | Dedup và giữ nguồn phù hợp nhất |
| Một Document vượt budget nhưng có thể đọc theo đoạn | Phân đoạn hoặc trích theo phạm vi có nguồn |
| Một UserMessage là JSON cần toàn vẹn | Yêu cầu file/định danh, chia theo record hoặc từ chối |
| Một tool result lớn | Phân trang, tóm tắt có cấu trúc, dùng ID tham chiếu |
| System policy đã chiếm gần hết context | Cấu hình lại workflow/model; **không bỏ policy bảo mật** |
| Current turn tự vượt giới hạn | Yêu cầu thu hẹp hoặc chuyển sang workflow nhiều bước |
| Thiếu bằng chứng sau khi cắt RAG | Nói rõ không đủ nguồn, không suy diễn như có Document |
| Media vượt giới hạn | Giảm kích thước/độ phân giải hoặc dùng pipeline xử lý riêng |

### 13.1. Thứ tự giảm tải an toàn

~~~text
1. Xóa bản sao trùng và phần không liên quan.
2. Rút gọn tài liệu tham khảo, tool output và context quá chi tiết.
3. Nén/lọc history cũ nhưng giữ phần cần cho câu hỏi.
4. Chia input hiện tại theo cấu trúc hoặc xin giới hạn phạm vi.
5. Kiểm tra output reserve và model context thực tế.
6. Nếu vẫn không vừa, từ chối có giải thích / chuyển workflow.
~~~

**Không lấy nguyên một câu hỏi 30.000 token, cắt còn 4.000 token cuối rồi trả lời như đã xem toàn bộ.** Phải nói rõ phạm vi đã được xử lý và phần chưa phân tích; nếu một phân tích cần đầy đủ dữ liệu thì yêu cầu cách nạp/chia nhỏ phù hợp.

### 13.2. Thông báo lỗi cho người dùng

Một phản hồi dễ hiểu:

> “Nội dung hiện tại dài hơn giới hạn xử lý của yêu cầu này. Bạn có thể gửi phần log quanh thời điểm xảy ra lỗi, hoặc chọn một file và một câu hỏi cụ thể. Tôi chưa phân tích toàn bộ nội dung.”

**Đừng** đưa system prompt, access token, số liệu quota nội bộ nhạy cảm hoặc raw provider exception vào thông báo lỗi. Có thể hiển thị một request ID để hỗ trợ xử lý.

### 13.3. Không retry vô hạn với prompt chắc chắn quá dài

Nếu kích thước request vượt giới hạn model, một retry **không thay đổi input** thường chỉ mất thời gian và chi phí. Phân biệt:

- **Lỗi không phục hồi bằng retry y nguyên:** kích thước prompt chắc chắn vượt limit, schema invalid, quyền bị từ chối.
- **Lỗi có thể thử lại theo chính sách:** timeout tạm thời, rate limit có retry-after, lỗi kết nối ngắn hạn.

Khi retry có tool hoặc streaming, áp dụng idempotency và giới hạn lần thử để không tạo phản hồi hoặc side effect trùng.

## 14. Metrics và observability không làm lộ Prompt

Trong production, bạn thường không muốn lưu nguyên toàn bộ hội thoại để chẩn đoán lỗi. Hãy thu thập **số đo tổng hợp** tại những ranh giới phù hợp:

| Metric | Ý nghĩa |
|---|---|
| `prompt_message_count` | Tổng Message trong Prompt được quan sát |
| `prompt_text_characters_by_role` | Chẩn đoán sơ bộ text theo SYSTEM/USER/ASSISTANT |
| `estimated_input_tokens` | Token estimator của ứng dụng dự đoán |
| `actual_prompt_tokens` | Usage do provider trả khi có |
| `completion_tokens` | Usage output thực tế khi có |
| `context_headroom_estimate` | Khoảng cách ước tính đến giới hạn |
| `history_message_count` | Mức độ tham gia của memory window |
| `retrieved_document_count` | Số Document đi qua retrieval |
| `rag_context_tokens_estimate` | Budget token dành cho RAG |
| `tool_schema_count` | Số định nghĩa tool đang đưa cho model |
| `tool_result_bytes` | Kích thước payload tool trước khi xử lý |
| `model_call_attempts` | Phát hiện tool loop, retry, nhiều subscription |
| `context_limit_rejections` | Số lần budget gate/provider từ chối do kích thước |
| `compaction_triggered_total` | Số lần session/history cần thu gọn |
| `summary_token_savings` | Ước lượng token tiết kiệm từ tóm tắt |

Lưu metric theo **model family, workflow, app version và tenant scope đã ẩn danh phù hợp**. Không tự xuất **raw prompt, nội dung RAG, tool JSON có dữ liệu cá nhân, ảnh/file hoặc embeddings** vào tracing chỉ để có biểu đồ đẹp.

### 14.1. Đừng lẫn request tokens với rate limit tokens

Hai giới hạn riêng:

- **Context window:** kích thước tối đa model xử lý trong **một lần gọi**.
- **Rate limit/quota:** số request/token được phép trong một khoảng thời gian trên tài khoản/deployment.

Một request ngắn có thể bị **rate limit** dù chưa tới context max; một request rất dài có thể vượt context dù tài khoản còn quota. Chọn đúng mã lỗi rồi mới quyết định giảm prompt hay điều chỉnh tần suất.

### 14.2. Cumulative usage qua tool loop

Trong Spring AI 2.1, usage mà ChatClient trả về sau một vòng tool có thể là **tổng usage của nhiều lần gọi model**. Còn giới hạn context thường được áp dụng **cho từng lần gọi**. Bởi vậy:

~~~text
Model call 1: 3.000 prompt tokens
Model call 2: 5.000 prompt tokens
Model call 3: 7.000 prompt tokens

Cumulative = 15.000 prompt tokens
~~~

Không thể từ **15.000 cộng dồn** mà kết luận một prompt đơn lẻ dài 15.000. Muốn xác định call nào sắp vượt context, cần metric **theo invocation**, không chỉ theo logical turn.

### 14.3. Tránh giám sát làm phát sinh chính lỗi cần sửa

Đừng tạo một **subscriber Flux riêng** chỉ để đếm token, rồi lại trả Flux đó cho WebFlux subscriber chính. Nếu nguồn lạnh, bạn có thể vô tình tạo hai lần model call. Đặt operator `doOnSubscribe`, `doOnNext`, `doFinally` trên **cùng Publisher** của request; khi cần thống kê token output, dùng usage từ provider hoặc estimator đã kiểm chứng.

## 15. Bảng xử lý lỗi nhanh

| Triệu chứng | Nguyên nhân có thể | Cách xác minh | Hướng khắc phục |
|---|---|---|---|
| maxMessages=4 nhưng request vẫn quá dài | Một USER/ASSISTANT message rất dài | Capture Prompt cuối, đo text từng Message | Chia input, giới hạn/tóm tắt theo token |
| Repository chỉ có 3 message nhưng Prompt lớn | System/default prompt, RAG hoặc tool ngoài window | So sánh Prompt với memory.get(id) | Budget riêng cho mọi nguồn |
| Giảm maxMessages vẫn lỗi cùng một câu hỏi | User input hoặc system/RAG chiếm phần chính | Tắt từng nguồn trong test có kiểm soát | Xử lý nguồn phình to, không chỉ history |
| Lỗi chỉ khi mở tài liệu từ VectorStore | Chunk quá lớn hoặc topK quá cao | Đếm Document, token ước tính mỗi chunk | Chunking, rerank, dedup, giới hạn RAG |
| Lỗi sau vòng tool thứ hai | Tool response dài | Trace từng model call trong tool loop | Trả JSON tối thiểu, phân trang, giới hạn vòng |
| Số message ít nhưng system rất lớn | SystemMessage được giữ, policy/template dài | Đo system text từ Prompt capture | Hợp nhất phần trùng nhưng giữ bảo mật |
| Lỗi với ảnh/audio nhưng text ngắn | Media tokens không được đếm theo ký tự | Đối chiếu metadata/provider | Budget đa phương thức, giới hạn media |
| Cùng lượt request gọi model nhiều lần | Query rewrite, summary, tool loop hoặc retry | Đếm invocation/attempt, không chỉ ChatClient call | Budget cho từng model, tránh self recursion |
| Prompt chứa lịch sử hai lần | Hai Memory Advisor hoặc thủ công nối history | Marker theo source và Prompt capture | Một điểm chịu trách nhiệm đưa history |
| maxMessages dường như không hiệu lực | ChatClient dùng bean ChatMemory khác | Kiểm tra wiring/qualifier/Advisor instance | Sửa dependency injection, test cùng path |
| Chỉ lỗi sau khi retry streaming | Subscription lặp, memory/tool data đổi | Đếm subscribers và Prompt từng attempt | Một subscriber chính, idempotency |
| Lỗi khi đã tăng output cap | Reserve output chiếm context | Xem model options và provider limit | Điều chỉnh output budget, giảm input |
| Provider trả 413 | Gateway HTTP body size | Đo request bytes và proxy limits | File upload/chunking, không đoán là context token |
| Provider trả 429 | Rate limit/quota | Kiểm tra rate limit code, retry-after | Backoff/throttle theo policy; không nhầm overflow |
| Provider cắt câu trả lời | Chạm output token cap hoặc finish reason | Đọc finish reason/usage | Điều chỉnh output limit hoặc chia nhiệm vụ |
| Session tokenBudget vẫn vượt | Pinned/system, newest turn lớn hoặc RAG bên ngoài | Capture Prompt cuối, xem active view | Preflight budget cho toàn request |
| Tóm tắt lịch sử lại bị lỗi quá dài | Summarizer nhận quá nhiều turn cùng lúc | Capture request summarizer | Chia nhỏ/hierarchical summary |
| Giảm RAG rồi model không trả lời được | Bằng chứng thiết yếu bị cắt | Đánh giá recall/grounding | Chọn chunk theo chất lượng, báo thiếu nguồn |

### 15.1. Một lệnh điều tra không thay thế mọi phép thử

Hãy lần lượt trả lời:

1. **Lỗi ở layer nào?** API gateway, provider input, provider output, database memory hay tool service?
2. **Model nào đang được gọi?** Model cuối, model rewrite hay model tóm tắt?
3. **Prompt cuối có những Message nào?** Role, length, nguồn và số lần chèn.
4. **Dữ liệu nào nằm ngoài memory window?** RAG, tool schema, media, system?
5. **Ngân sách dự phòng có đủ không?** Tính cả output và overhead.
6. **Cách sửa có làm mất bằng chứng, quyền hoặc ngữ cảnh quan trọng không?**
7. **Bộ test hồi quy nào đảm bảo lỗi không tái xuất?**

## 16. Bài thực hành

### Bài 1 — Chứng minh maxMessages không phải token limit

Tạo MessageWindowChatMemory với **maxMessages=2** và ChatClient dùng RecordingChatModel. Gửi một UserMessage giả dài hơn 100.000 ký tự.

**Tiêu chí đạt:** fake nhận một USER message rất dài; giải thích vì sao số Message thấp không đủ chứng minh request vừa model.

### Bài 2 — Tìm nguồn chiếm phần lớn Prompt

Tạo bốn fixture: system+user, thêm history, thêm RAG, thêm tool schema. Với dữ liệu giả cố định, capture số Message theo role và độ dài text.

**Tiêu chí đạt:** giải thích được chênh lệch theo từng thành phần; không so sánh nhầm history của fixture đã bị test trước ghi thêm.

### Bài 3 — Tính budget

Cho context giả định 8.192 token; dự trữ output 1.200, provider overhead 300 và safety 300. Hãy tính ngân sách input còn lại rồi kiểm tra các giá trị sát ngưỡng.

**Tiêu chí đạt:** nhận ra input allowance là 6.392, nhưng vẫn yêu cầu token estimator đúng model và không coi phép cộng là bằng chứng provider sẽ chấp nhận.

### Bài 4 — RAG chunk quá lớn

Tạo DocumentRetriever fake trả ba Document dài 5.000, 8.000 và 12.000 ký tự. Dùng RetrievalAugmentationAdvisor với ChatModel giả để chụp Prompt.

**Tiêu chí đạt:** chỉ ra vì sao topK=3 chưa bảo đảm budget; thiết kế post-processing/chunking/dedup mà vẫn giữ source IDs.

### Bài 5 — Tránh cắt tool turn

Chuẩn bị một lượt có USER → ASSISTANT_TOOL_CALL → TOOL_RESPONSE → ASSISTANT_FINAL và một lượt mới. Thực hiện window/compaction rồi kiểm tra ranh giới.

**Tiêu chí đạt:** không có ToolResponse mồ côi; hiểu vì sao một lượt tool-heavy mới nhất có thể vẫn vượt token budget.

### Bài 6 — Token-aware compaction của Session Memory

Trong Spring AI 2.1, dùng TokenCountTrigger và WindowCompactionStrategy.tokenBudget cho session test. Tạo nhiều lượt có nội dung giả rồi kiểm tra active view sau compaction.

**Tiêu chí đạt:** giải thích được trigger, strategy, pinned events và sự khác biệt giữa active view với append-only log; không khẳng định RAG/tool/schema ngoài session đã được tính.

### Bài 7 — Input một lượt quá lớn

Gửi một UserMessage lớn hơn budget để chứng minh mọi history cũ đã bị loại vẫn không đủ. Đề xuất API trả lỗi nghiệp vụ, phương án chia file/đoạn và thông tin người dùng cần cung cấp.

**Tiêu chí đạt:** không cắt dữ liệu một cách im lặng rồi trả lời như đã phân tích toàn bộ.

### Bài 8 — Đếm tool calls và usage

Tạo một workflow fake có hai vòng tool: lần đầu trả kết quả ngắn, lần hai kết quả rất dài. Đo Prompt tại từng lần gọi model và cumulative usage nếu có provider sandbox.

**Tiêu chí đạt:** phân biệt 1 logical request với nhiều model invocations và biết request nào quá lớn.

### Bài 9 — Streaming và subscribe trùng

Tạo fake stream dùng Flux.defer, đếm số subscription. Quan sát khi subscribe một lần, hai lần hoặc retry. Xác định tác động có thể xảy ra với Memory Advisor và RAG.

**Tiêu chí đạt:** không tự subscribe thêm trong WebFlux chỉ để log; có turnId/attemptId để chẩn đoán.

### Bài 10 — Ngân sách đi cùng quyền riêng tư

Tạo dữ liệu giả của tenant A/B trong RAG index test. Thiết kế logic budget chọn Document nhưng **không được bỏ metadata filter ACL** vì muốn tìm Document ngắn hơn.

**Tiêu chí đạt:** budget giảm token và mọi Document đưa vào Prompt vẫn thuộc quyền actor đã xác thực.

### Bài 11 — Phân loại lỗi provider

Chuẩn bị bốn loại lỗi giả: context length, max output reached, rate limit 429, gateway 413. Thiết kế xử lý API cho từng nhóm.

**Tiêu chí đạt:** chỉ thử lại khi có khả năng phục hồi; không thay đổi maxMessages cho lỗi quota hoặc gateway body size.

### Bài 12 — Thiết kế dashboard chẩn đoán

Chọn ít nhất bảy metric từ mục 14, xây một bảng cho model/workflow/attempt và tỷ lệ overflow. Đặt cảnh báo khi headroom quá thấp hoặc RAG/tool output tăng bất thường.

**Tiêu chí đạt:** không lưu raw prompt, tool JSON nhạy cảm hoặc bí mật vào logs/metrics; vẫn đủ dữ liệu để truy vết nguồn phình to.

## 17. Câu hỏi tự kiểm tra

1. `maxMessages` đo số Message hay số token?
2. Vì sao một UserMessage duy nhất có thể vượt giới hạn context?
3. Tại sao `chatMemory.get(id).size()` không phản ánh toàn bộ prompt?
4. SystemMessage được MessageWindowChatMemory xử lý như thế nào?
5. `ChatClient.defaultSystem` nằm trong hay ngoài repository theo từng cơ chế?
6. Vì sao topK của retriever không đặt giới hạn token tuyệt đối?
7. Khi dùng đồng thời message memory và semantic memory, có thể trùng nội dung gì?
8. Tool definitions/schema có thể làm request tăng kích thước theo cách nào?
9. Vì sao token của ảnh/audio không thể suy ra chỉ từ `getText().length()`?
10. Những loại lỗi nào không nên “chữa” bằng cách giảm maxMessages?
11. Tại sao tăng maximum output tokens có thể làm tổng budget căng hơn?
12. Cần capture Prompt tại đâu để thấy tác động cuối của Advisors?
13. Fake ChatModel chứng minh được điều gì và không chứng minh được điều gì?
14. Vì sao đo theo ký tự là một phép chẩn đoán sơ bộ chứ không phải tokenizer?
15. Token usage do provider trả về có thể không có khi nào?
16. Trong tool loop, cumulative usage khác usage từng model call thế nào?
17. Vì sao không nên cắt rời ToolResponse khỏi tool call và UserMessage của nó?
18. Nếu một lượt mới nhất tự vượt tokenBudget của Session, có thể compaction giải quyết toàn bộ không?
19. TokenCountTrigger và WindowCompactionStrategy.tokenBudget làm việc ở lớp nào?
20. Vì sao Session Memory compaction sau lượt không chắc ngăn được lỗi của lượt đầu quá lớn?
21. Khi nào nên tóm tắt history thay vì chỉ bỏ hết các message cũ?
22. Vì sao summary có thể tiếp tục làm tăng token hoặc chứa dữ kiện sai?
23. Một ChatClient có query transformer và RAG có thể gọi mấy model?
24. Vì sao retry nguyên một prompt quá dài thường không hữu ích?
25. Khi giảm RAG, vì sao cần quan tâm chất lượng dẫn chứng chứ không chỉ số token?
26. Model context window và provider rate limit/quota khác nhau ở đâu?
27. Những thông tin nào có thể ghi vào metric mà không lộ raw prompt?
28. Làm sao biết hai Memory Advisor hoặc history nối tay đang làm prompt bị nhân đôi?
29. Điều gì cần kiểm tra khi maxMessages đã giới hạn đúng nhưng UI vẫn trả lời thiếu ngữ cảnh?
30. Một biện pháp giới hạn token tốt có thể làm mất quyền bảo mật hay không? Cần ngăn bằng cách nào?

## 18. Tổng kết

**Vượt cửa sổ ngữ cảnh dù maxMessages đã được giới hạn không phải là mâu thuẫn.** `MessageWindowChatMemory.maxMessages(n)` giới hạn **số thông điệp** trong một phần history, trong khi model áp dụng giới hạn **dung lượng context** cho yêu cầu thực tế. Ngay một USER message, SystemMessage, đoạn RAG, tool schema/result hoặc media đều có thể làm request vượt ngưỡng dù repository rất nhỏ. Trong Spring AI, Prompt còn bị ảnh hưởng bởi cấu hình **ChatClient**, thứ tự **Advisor**, query transformer, tool loop, streaming và retry.

Quy trình chẩn đoán đáng tin cậy là **xác nhận đúng provider/model và loại lỗi → bắt Prompt ở ranh giới ChatModel → tách nguồn system/history/user/RAG/tool/media → ước lượng token và output reserve → áp dụng budget theo nguồn → kiểm thử hồi quy**. Dùng **RecordingChatModel** để kiểm tra cấu trúc mà không cần dịch vụ LLM; dùng token usage/provider test có kiểm soát để hiệu chỉnh phép ước lượng. Không coi số ký tự hoặc số Message là token count chính xác.

Với ứng dụng Spring AI 2.1+, **Session Memory** cung cấp token-aware compaction, nhưng compaction vẫn chỉ quản lý active view của session, có các pinned events và giữ lượt mới nhất; nó không tự giới hạn mọi nội dung ngoài session. Khi nội dung tối thiểu đã quá lớn, cần **chia workflow hoặc trả lỗi rõ ràng**, không tự bỏ chính sách bảo mật hay làm mất bằng chứng. Cân bằng **tính đúng đắn, quyền truy cập, độ trễ, chi phí và khả năng quan sát** quan trọng hơn việc chỉ cố gửi một prompt thật dài.

### Tài liệu tham khảo

- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): MessageWindowChatMemory, ranh giới turn, SystemMessage, ChatMemoryRepository và hướng Session Memory.
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html): system/user messages, Advisors, call/stream.
- [Spring AI Reference — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): request/response chain, thứ tự, context và observability.
- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): Retriever, topK, similarity threshold, DocumentPostProcessor, augmentation.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool definitions, JSON schema, ToolContext và tool calling workflow.
- [Spring AI Reference — Chat Response Metadata](https://docs.spring.io/spring-ai/reference/api/usage-handling.html): Usage prompt/completion tokens, cumulative usage qua tool loop.
- [Spring AI Reference — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, active view và Session Advisors.
- [Spring AI Reference — Session Compaction](https://docs.spring.io/spring-ai/reference/api/session/compaction.html): TokenCountTrigger, tokenBudget, pinned/newest turns và ChatModelSummarizer.
- [Spring AI Reference — Migrating to Session Memory](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/session-memory.html): ánh xạ ChatMemory legacy sang Session Memory.
- [Project Reactor — Hot versus Cold](https://projectreactor.io/docs/core/release/reference/advancedFeatures/reactor-hotCold.html): subscription và khả năng tái thực thi nguồn lạnh.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier để kiểm thử completion, error và cancel.






