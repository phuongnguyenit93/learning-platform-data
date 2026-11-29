# Mô hình quên thông tin dù ứng dụng đã gắn Memory Advisor

## 1. Triệu chứng và mục tiêu

Trợ lý học Java dùng `ChatClient` và `MessageChatMemoryAdvisor`. Người học gửi hai lượt:

~~~text
Lượt 1: "Tôi chỉ có 35 phút mỗi tối để học Java."
Lượt 2: "Ngày mai tôi nên dành bao nhiêu phút học?"
Assistant: "Bạn có thể học khoảng một giờ mỗi tối."
~~~

Người dùng nói mô hình “quên” dù code đã gắn Memory Advisor. Tuy nhiên, có ít nhất bốn nguyên nhân hoàn toàn khác nhau: **không ghi**, **không đọc**, **không đưa lịch sử vào prompt**, hoặc **model có lịch sử nhưng vẫn trả sai**.

Bài thuộc chương **Chẩn đoán lỗi** của module **SPRING_AI_MEMORY_ADVISORS**. Phạm vi bao gồm `ChatMemory`, `ChatMemoryRepository`, các Advisor của `ChatClient`, cửa sổ ngữ cảnh, semantic memory qua Vector Store, quyền riêng tư, chi phí và tính nhất quán.

Sau bài này, bạn có thể:

1. Xác minh Memory Advisor nằm trong **đúng ChatClient đang phục vụ request**.
2. Truy tìm `conversationId` từ API đến Advisor và repository.
3. Phân biệt message bị eviction với không được lưu, cũng như không có dữ liệu với backend bị lỗi.
4. Kiểm tra dữ liệu model thật sự nhận thay vì chỉ nhìn UI hoặc repository.
5. Hiểu các trường hợp streaming cancel, tool loop, context budget, semantic retrieval và nhiều instance.
6. Triển khai diagnostic probe không làm lộ raw prompt, PII hay secret.
7. Viết bài kiểm thử có marker giả và runbook giúp khoanh vùng lỗi ổn định.

> **Phiên bản:** Ví dụ chính dùng Spring AI 1.x/2.1.x với `ChatMemory` và `MessageChatMemoryAdvisor`. Từ **2.1.0**, ChatMemory API, repositories và MessageChatMemoryAdvisor được đánh dấu *deprecated*, hướng chuyển sang **Session Memory**. `VectorStoreChatMemoryAdvisor` không bị deprecated. Cần đối chiếu đúng phiên bản khi xác minh hành vi của Advisor hoặc kho lưu trữ.

## 2. Chat Memory khác Chat History

LLM về cơ bản **không tự nhớ các model calls trước đó**. Ứng dụng phải gửi ngữ cảnh cần thiết lại vào lần gọi mới.

| Khái niệm | Chức năng | Hệ quả khi chẩn đoán |
|---|---|---|
| `ChatMemory` | Chọn message còn hữu ích cho prompt hiện tại | Có thể loại dữ kiện cũ có chủ đích |
| `ChatMemoryRepository` | Lưu/đọc message theo conversation ID | Có thể dùng RAM, JDBC hay backend khác |
| Chat history/transcript | Lịch sử giao diện hoặc log hội thoại đầy đủ | UI còn message **không có nghĩa** LLM nhìn thấy |
| `MessageChatMemoryAdvisor` | Nạp memory và đưa typed messages vào `ChatClient`; cập nhật memory | Chỉ có tác dụng trên request đi qua Advisor |
| `VectorStoreChatMemoryAdvisor` | Truy xuất memory theo độ tương đồng và đưa vào system context | Không bảo đảm luôn truy xuất mọi dữ kiện |
| RAG tri thức | Truy xuất tài liệu từ `VectorStore` | Không phải lịch sử hội thoại của user |
| Session Memory 2.1+ | Event log và context view | Có thể có event cũ trong log nhưng **không ở active view** |

**Nguyên tắc:** không kết luận “memory hỏng” chỉ vì mô hình không nhắc lại một chi tiết xuất hiện trên giao diện.

## 3. Bốn tầng gây hiện tượng quên

~~~mermaid
flowchart TD
    U["User request"] --> API["API + authorization"]
    API --> CLIENT["ChatClient có Advisor?"]
    CLIENT --> MEMORY["ChatMemory.get(conversationId)"]
    MEMORY --> REPO[("ChatMemoryRepository")]
    REPO --> WINDOW["Window / turn boundary"]
    WINDOW --> PROMPT["Prompt sau Advisor"]
    PROMPT --> MODEL["ChatModel"]
    MODEL --> RESPONSE["Assistant response"]
    RESPONSE --> SAVE["Memory update/commit"]
    SAVE --> REPO
~~~

| Tầng | Dấu hiệu | Cần xác minh |
|---|---|---|
| **Write** | Lượt A không tồn tại trong memory sau phản hồi | Advisor có ghi chưa, có lỗi/timeout/cancel không? |
| **Read** | Lượt A có trong kho, lượt B lấy lịch sử trống | ID khác, repository khác hoặc phân vùng khác? |
| **Prompt assembly** | Memory đọc đúng nhưng prompt model không có A | Advisor order, Client khác, transformer loại message? |
| **Model inference** | Prompt có A mà model vẫn trả sai | Chỉ dẫn mâu thuẫn, dữ liệu lỗi thời, prompt quá dài, mô hình? |

Cách khoanh vùng hiệu quả nhất là dùng **marker không nhạy cảm** trong môi trường test:

~~~text
Lượt A: "Mã bài học giả là COURSE_LIMIT_35_MIN."
Lượt B: "Hãy lặp lại chính xác mã bài học tôi vừa cung cấp."
~~~

Sau lượt A, kiểm tra memory; trước lượt B, kiểm tra dữ liệu model nhận. Đừng dùng email thật, số định danh hoặc credential để debug.

## 4. Cây quyết định ngắn trước khi sửa code

~~~mermaid
flowchart TD
    START["Model trả lời sai dữ kiện cũ"] --> A{"memory.get(id) chứa dữ kiện?"}
    A -->|Không| B{"ID, repository, write status đúng?"}
    B -->|Không| FIX1["Sửa scope/commit/backend"]
    B -->|Có| EVICT["Kiểm tra eviction, clear, TTL, cancel"]
    A -->|Có| C{"Request B đi qua Advisor?"}
    C -->|Không| FIX2["Sửa ChatClient/Advisor wiring"]
    C -->|Có| D{"Prompt model có dữ kiện?"}
    D -->|Không| FIX3["Kiểm tra order và prompt mutation"]
    D -->|Có| F{"Dữ kiện đúng và còn hiệu lực?"}
    F -->|Không| FIX4["Xử lý summary/nguồn mâu thuẫn"]
    F -->|Có| FIX5["Đánh giá model và instruction"]
~~~

Nếu gặp lỗi đọc/ghi repository, **không chuyển exception thành “history rỗng”**; đó là outage, không phải chưa từng trò chuyện.

## 5. Xác minh đúng ChatClient đã gắn Advisor

### 5.1. Cấu hình cơ bản

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryChatConfig {

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(20)
            .build();
    }

    @Bean
    ChatClient memoryChatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
~~~

Ví dụ này tạo client có memory; **không chứng minh** controller đang inject đúng bean. Nếu có nhiều ChatClient, dùng `@Qualifier`:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
class LessonChatService {
    private final ChatClient client;

    LessonChatService(
            @Qualifier("memoryChatClient") ChatClient client) {
        this.client = client;
    }
}
~~~

Cần kiểm tra mọi endpoint: có nơi dùng `chatClient.prompt()`, có nơi lại gọi `chatModel.call(...)` trực tiếp. **ChatModel không tự chạy Advisors đã được gắn trên một ChatClient khác**.

### 5.2. Sai lầm: tạo Memory mới mỗi request

~~~java
// SAI nếu thực thi lại bên trong mỗi HTTP handler:
ChatMemory temporary = MessageWindowChatMemory.builder().build();
ChatClient perRequest = ChatClient.builder(model)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(temporary).build()
    )
    .build();
~~~

Hai HTTP requests tạo hai repository RAM riêng. Cùng `conversationId` nhưng không có cùng dữ liệu. Chọn một bean memory/repository dùng chung hoặc backend bền vững.

Nếu sử dụng Spring Boot auto-config, xác nhận bean thực sự được chọn thay vì dựa vào tên starter. `ChatClient.Builder` có thể được auto-configure nhưng **không có nghĩa mọi ChatClient được build đều đã gắn Memory Advisor**.

## 6. Xác minh conversation ID — lỗi phổ biến nhất

Spring AI yêu cầu tham số ID tường minh cho Memory Advisors; từ **1.0.8** không còn default conversation ID. Thiếu giá trị có thể ném `IllegalArgumentException`, nhưng ID **khác nhau ở từng lượt** vẫn hợp lệ và làm mỗi lượt bắt đầu một memory scope mới.

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "student-17:java-lesson-003";

String answerA = chatClient.prompt()
    .user("Mã bài học giả của tôi là COURSE_LIMIT_35_MIN.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String answerB = chatClient.prompt()
    .user("Nhắc lại mã bài học tôi vừa nói.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

Trong Spring AI 2.1 có thể dùng `MemoryAdvisor.CONVERSATION_ID` cho cùng context key.

**Không nhầm Advisor context và prompt template variables:**

~~~java
// SAI: "id" chỉ được thay vào chuỗi user, không chọn memory scope.
chatClient.prompt()
    .user(u -> u.text("Hội thoại: {id}")
        .param("id", conversationId))
    .call()
    .content();
~~~

Nếu chỉ truyền biến template `id`, Memory Advisor vẫn thiếu `ChatMemory.CONVERSATION_ID`.

| Nguyên nhân | Kết quả | Cách khắc phục |
|---|---|---|
| `UUID.randomUUID()` cho mỗi request | Hai lượt ghi vào hai ID | Tạo ID khi mở conversation, tái dùng |
| Dùng `requestId` thay `conversationId` | Mỗi request thành conversation riêng | Phân biệt attempt/request và conversation |
| Mỗi lần refresh trang tạo ID mới | Không đọc được lịch sử cũ | Quản lý ID trong state ứng dụng hợp lệ |
| Canonical ID khác giữa pod | Partition/namespace khác | Chuẩn hóa nhất quán theo server |
| Đổi tenant/user khi xây key | ID trỏ sang kho khác | ID gắn đúng owner, kiểm tra scope |
| Một ID chung `default` cho tất cả | Trộn hội thoại, nguy cơ rò dữ liệu | Phân vùng theo user và conversation |
| Không có quyền mà vẫn dùng ID người khác | Rò lịch sử | Chặn trước Memory Advisor |

Conversation ID là **khóa tra cứu**, không phải bằng chứng quyền truy cập. Tầng API phải xác thực actor và kiểm tra owner/tenant trước khi cho phép đọc history.

## 7. Xác minh repository và cấu hình môi trường

`MessageWindowChatMemory` dùng `ChatMemoryRepository` để lưu dữ liệu. Spring AI có thể auto-configure `InMemoryChatMemoryRepository` khi chưa có repository khác, nên việc “chạy tốt trên local rồi quên sau deploy” là tín hiệu cần kiểm tra backend.

| Repository | Sau restart | Khi nhiều JVM/pod | Điểm cần xem |
|---|---|---|---|
| In-memory | Mất dữ liệu | Không tự chia sẻ | Tạo bean RAM mới? Pod khác? |
| JDBC | Có nếu dữ liệu được commit | Có thể dùng chung DB | Datasource, schema, transaction |
| Redis/NoSQL | Tùy TTL và cấu hình | Tùy cluster/namespace | Key prefix, TTL, serialization |
| Session Memory | Theo repository/session store | Theo implementation | Session ID, event log, active view |
| Vector Store semantic memory | Theo index và chính sách | Tùy collection | Embedding, filter, similarity, consistency |

Những câu hỏi nhanh:

1. `ChatClient` và đoạn diagnostics có thực sự dùng **cùng bean ChatMemory/repository** không?
2. Profile `test/dev/prod` dùng các kết nối khác nhau không?
3. Có nhiều `DataSource` hoặc schema khác nhau không?
4. Khởi động lại instance có làm mất dữ liệu không?
5. Load balancer có chuyển request B sang pod khác dùng RAM riêng không?
6. Có TTL, scheduler dọn lịch sử, lệnh `clear(id)` hoặc DELETE chạy song song không?
7. Có chuyển từ ChatMemory truyền thống sang Session Memory nhưng chưa migrate dữ liệu không?

**Spring AI 2.1 lưu ChatMemory và Session Memory ở các bảng riêng**: chỉ thay Advisor sang Session Memory không tự làm lịch sử trong bảng ChatMemory cũ xuất hiện trong active session.

## 8. So sánh memory view với repository — đừng nhìn UI

Trong test hoặc một cổng diagnostics **đã phân quyền**, đọc dữ liệu bằng `ChatMemory` đang gắn với Advisor và repository tương ứng:

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> contextView = chatMemory.get(conversationId);
List<Message> stored =
    repository.findByConversationId(conversationId);

// Chỉ dùng count và role cho telemetry ở production.
int viewCount = contextView.size();
int storedCount = stored.size();
~~~

Không để endpoint diagnostics công khai gọi `findConversationIds()` hoặc đọc memory tùy ID client cung cấp.

| View | Repository | Hướng điều tra |
|---|---|---|
| Có marker A | Có marker A | Đường lưu hoạt động; kiểm tra request B |
| Không có A | Không có A | Write failure, sai ID, eviction, clear, TTL |
| Không có A | Có A | View/filter/cửa sổ, backend/instance, cache khác |
| Có A | Không có A | Đọc nhầm repository, snapshot, timing |
| Ném exception | Không rõ | Outage, schema, auth, serialization; không coi là EMPTY |

**ChatMemory không phải transcript đầy đủ.** Với `MessageWindowChatMemory`, việc loại message cũ có thể ghi thay trạng thái lưu trong repository. Đừng cho rằng tăng `maxMessages` về sau khôi phục được dữ liệu đã bị eviction.

### 8.1. Công cụ chỉ đo role và số lượng

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public final class MemoryStatsProbe {

    public record Stats(int total, long user, long assistant) {}

    public static Stats inspect(ChatMemory memory, String authorizedId) {
        List<Message> messages = memory.get(authorizedId);

        long users = messages.stream()
            .filter(m -> m.getMessageType().name().equals("USER"))
            .count();

        long assistants = messages.stream()
            .filter(m -> m.getMessageType().name().equals("ASSISTANT"))
            .count();

        return new Stats(messages.size(), users, assistants);
    }

    private MemoryStatsProbe() {}
}
~~~

`authorizedId` chỉ có ý nghĩa khi **caller đã được server kiểm tra quyền**. Utility không tự authorize; nó không nên in message text hay dùng ID thật làm metric label.

## 9. MessageWindowChatMemory và eviction theo ranh giới lượt

`MessageWindowChatMemory` mặc định giữ tối đa **20 message**, có thể đổi bằng `maxMessages(int)`. **Message** không đồng nghĩa **turn**; một lượt có tool calling có thể gồm nhiều message.

Trong Spring AI 2.1, khi cần eviction, window giữ `SystemMessage` và cắt **trọn lượt** để không để tool response tách khỏi tool call. Vì vậy `maxMessages=5` có thể chỉ còn **4 message**.

~~~text
maxMessages = 5

Turn 1: User Q1, Assistant A1
Turn 2: User Q2, Assistant A2
Turn 3: User Q3, Assistant A3

Nếu lấy đúng 5 message cuối: A1, Q2, A2, Q3, A3
-> Bắt đầu bằng Assistant A1 thiếu câu hỏi.

Turn-boundary eviction:
-> Giữ Q2, A2, Q3, A3 (4 message).
~~~

Khi cửa sổ nhỏ hơn một turn nhiều tool messages, toàn bộ non-system messages có thể bị loại để giữ ranh giới. Vì vậy một giá trị `maxMessages` có vẻ “đủ 8 message” chưa chắc giữ 4 lượt nguyên vẹn.

**Chẩn đoán:** thêm lượt với dữ liệu giả và kiểm tra `chatMemory.get(id)` sau từng lượt. Nếu marker của lượt cũ bị loại đúng chính sách, đây là **giới hạn được cấu hình**, không phải DB hỏng.

### 9.1. Điều chỉnh để không quên dữ kiện quan trọng

- Tăng `maxMessages` có kiểm soát nếu token budget cho phép.
- Tóm tắt các mục tiêu, quyết định, ràng buộc và ngoại lệ; giữ provenance/version.
- Dùng Vector Store để tìm lại dữ kiện cũ theo ngữ nghĩa, với filter đúng scope.
- Với Spring AI 2.1+, xem xét Session Memory có event log và context view riêng.

Không giữ toàn bộ lịch sử vô hạn trong prompt: tăng chi phí, tạo thông tin mâu thuẫn và nguy cơ vượt giới hạn context.

## 10. Memory đã có dữ liệu nhưng model vẫn không thấy

Nếu `chatMemory.get(id)` có marker mà câu trả lời vẫn sai, kiểm tra prompt assembly:

1. Request có đi qua **đúng `ChatClient`** đã gắn Memory Advisor không?
2. Có custom Advisor nào tạo `Prompt` mới nhưng quên copy history không?
3. `getOrder()` có khiến Advisor truy xuất/chỉnh prompt chạy khác dự kiến không?
4. Có RAG hoặc tool output quá lớn làm lấn át dữ kiện cũ không?
5. Model/provider có hỗ trợ kiểu message do Advisor gửi không?
6. Có logic thủ công dựng prompt chỉ từ user message hiện tại không?
7. Có giới hạn token/compaction cắt đi dữ kiện trước khi gọi model không?

### 10.1. Advisor order

Spring AI chạy request theo `getOrder()` tăng dần; số nhỏ hơn xử lý **sớm hơn ở chiều request**, nhưng muộn hơn ở chiều response. Hai Advisor có cùng order không có thứ tự tương đối được bảo đảm. Một custom Advisor có thể vô ý xóa lịch sử do Memory Advisor đã chèn.

Nên kiểm tra dữ liệu ngay **tại fake ChatModel boundary** trong test, thay vì bật log raw prompt của user thật.

### 10.2. Hai namespace param khác nhau

~~~java
chatClient.prompt()
    .user(u -> u.text("Giải thích {topic}")
        .param("topic", "ChatMemory"))
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

`.user(...param("topic"))` xử lý **prompt template**. `.advisors(a -> a.param(...))` là **Advisor context**. Nhầm hai loại này sẽ không tạo ra conversation ID đúng cho memory.

### 10.3. Token budget

~~~text
input request =
    system instructions
  + current UserMessage
  + history từ ChatMemory
  + RAG documents
  + tool definitions / tool outputs
  + provider overhead
~~~

Model còn cần phần dung lượng cho output. `maxMessages` giới hạn số message, **không giới hạn số token**; `topK` của RAG giới hạn số Document, **không giới hạn số token**. Khi prompt quá dài, phân tích kích thước thực và thứ tự trimming; không tự bỏ các chỉ dẫn bảo mật để lấy thêm chỗ.

## 11. Streaming: đã thấy chunk không có nghĩa đã ghi memory

Với streaming, `ChatClient.stream().content()` trả một `Flux<String>`. Publisher chỉ thực thi khi được subscribe; một stream bị hủy giữa chừng có thể không đi qua đường cập nhật assistant final như khi `call()` hoàn tất.

~~~java
import reactor.core.publisher.Flux;

Flux<String> chunks = chatClient.prompt()
    .user("Nhớ mã bài học giả COURSE_LIMIT_35_MIN.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content();
~~~

Bản thân việc tạo biến `chunks` **không chứng minh** model đã xử lý hoặc Advisor đã lưu. Khi dùng WebFlux, framework subscribe khi gửi HTTP response; nếu client đóng tab hoặc hủy kết nối, upstream có thể nhận `cancel`.

### 11.1. Ba kết thúc khác nhau

| Trường hợp | Reactor | Tác động có thể lên memory |
|---|---|---|
| Stream hoàn tất | `onComplete` | Advisor có thể hoàn tất ghi user/assistant theo implementation |
| Provider lỗi sau vài chunk | `onError` | User có thể đã ghi nhưng assistant final chưa được ghi |
| Người dùng bấm Stop / mất mạng | `cancel` hoặc I/O error tùy tầng | Không bảo đảm assistant hoàn chỉnh đã được commit |

Các hành vi này **phụ thuộc phiên bản và vị trí Advisor**, do đó phải đọc repository sau từng kịch bản trong test. Đừng chỉ thấy UI đã hiển thị chữ rồi kết luận history đã cập nhật.

~~~java
Flux<String> observed = chatClient.prompt()
    .user(question)
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .stream()
    .content()
    .doOnError(error -> countModelStreamError())
    .doOnCancel(() -> countUserCancellation())
    .doFinally(signal -> recordTerminalSignal(signal));
~~~

`countModelStreamError`, `countUserCancellation` và `recordTerminalSignal` là hàm metrics của ứng dụng. Không log raw chunk, prompt hoặc exception message; không block trong callback.

### 11.2. Những anti-pattern làm “quên”

~~~java
// SAI: trả Flux nhưng chưa ai subscribe, sau đó tưởng đã ghi memory.
Flux<String> flux = chatClient.prompt().user(question)
    .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, id))
    .stream().content();

// SAI: subscribe để log, rồi trả cùng Flux cho WebFlux subscribe lần nữa.
flux.subscribe(System.out::println);
return flux;
~~~

Nếu subscribe hai lần, model/Advisor có thể xử lý hai lượt độc lập, làm dữ liệu trùng hoặc không nhất quán. Với streaming HTTP, chỉ **return publisher**, để framework quản lý subscription. Khi cần log, dùng hook không ghi nội dung.

**Mẹo chẩn đoán:** chạy lại cùng hai lượt bằng `.call().content()` trong test. Nếu non-streaming nhớ đúng còn streaming quên, điều tra cancellation/finish reason, adapter HTTP và thời điểm ghi của Advisor, không vội thay repository.

## 12. Tool calling: Memory Advisor không lưu mọi bước trung gian

Một lỗi dễ gây hiểu lầm:

~~~text
User: "Hãy chạy công cụ kiểm tra trạng thái build."
Tool trả: "BUILD_STATUS=SUCCESS".
Assistant cuối: "Build đã thành công."

Lượt sau User: "Công cụ đã in mã lỗi chi tiết nào?"
Assistant: "Tôi không có thông tin đó."
~~~

Trong Spring AI 2.1, `ToolCallingAdvisor` mặc định có order `HIGHEST_PRECEDENCE + 300`; `MessageChatMemoryAdvisor` mặc định `HIGHEST_PRECEDENCE + 200`, tức nằm **bên ngoài tool loop**. Memory Advisor chỉ ghi user message đầu và assistant message cuối; nó **không lưu tool call/response trung gian**.

Do đó câu hỏi về raw tool JSON/log ở lượt sau có thể không trả lời được, dù memory đang hoạt động đúng. Đây là **ranh giới thiết kế**, không phải bằng chứng repository đánh mất mọi thứ.

### 12.1. Khi cần giữ tool transcript

Các lựa chọn:

1. Thiết kế final assistant response chứa **tóm tắt các dữ kiện công cụ thực sự cần giữ**, có nguồn và trạng thái rõ.
2. Lưu tool transcript ở kho sự kiện/audit riêng, sau đó truy xuất theo quyền khi cần.
3. Dùng **Session Memory** cho event log và active context view hỗ trợ tool messages.
4. Nếu đặt Memory Advisor **inside tool loop** trong Spring AI 2.x, phải hiểu các loại message được repository hỗ trợ, thứ tự Advisor và lịch sử nội bộ của ToolCallingAdvisor.

**Lưu ý JDBC:** Tài liệu Spring AI 2.1 cho biết `JdbcChatMemoryRepository` không hỗ trợ tool-call messages; `AssistantMessage` có tool calls và `ToolResponseMessage` được lọc khi save, nên không xuất hiện khi đọc. Những message trung gian loại này **không thể được cứu chỉ bằng tăng `maxMessages`**.

Đặt memory vào tool loop sai chỗ có thể tạo lịch sử trùng hoặc làm hỏng prompt. Trong Spring AI 2.1, auto-registered ToolCallingAdvisor xử lý internal history khi phát hiện Memory Advisor inside loop; nếu tự cấu hình tool Advisor, cần kiểm tra `disableInternalConversationHistory()` đúng API đang dùng.

## 13. Semantic memory: VectorStoreChatMemoryAdvisor không tương đương lịch sử tuần tự

`MessageChatMemoryAdvisor` dựa trên message window theo ID và thứ tự. Ngược lại, `VectorStoreChatMemoryAdvisor` truy xuất thông điệp **theo độ tương đồng ngữ nghĩa** rồi đưa kết quả vào system context. Nó không có nghĩa model luôn nhìn thấy tất cả chi tiết từng nói.

Ví dụ người học từng nói:

~~~text
Lượt cũ: "Tối thứ Sáu tôi chỉ có 10 phút; các tối khác 35 phút."
Lượt mới: "Lập kế hoạch tối mai."
~~~

Nếu similarity search không chọn đoạn chứa ngoại lệ thứ Sáu, model có thể trả kế hoạch 35 phút. Trường hợp này khác với lỗi viết `MessageChatMemoryAdvisor`.

### 13.1. Quy trình chẩn đoán vector memory

| Câu hỏi | Cách kiểm tra |
|---|---|
| Lượt cũ có được **index** chưa? | Đối chiếu ingestion/write status và source ID trong môi trường test |
| EmbeddingModel có chạy đúng không? | Kiểm tra lỗi/quota, model embedding và dimension |
| Search dùng đúng conversation/tenant filter không? | Quan sát metadata filter được server tạo |
| Giá trị `topK` có quá nhỏ không? | Thử với K khác trong test, so sánh precision/recall |
| Nội dung mới được index chưa? | Đánh giá index lag/eventual consistency |
| Có nhiều đoạn trùng/ngữ nghĩa gần nhưng không liên quan không? | Dedupe, rerank, gắn provenance |
| Nội dung cũ có bị xóa/TTL không? | Kiểm tra retention và delete |
| Có dùng Vector Store khác khi deploy không? | So sánh collection/index, profile, embedding configuration |

Trong những bản Spring AI dùng `VectorStoreChatMemoryAdvisor.TOP_K`, có thể cấu hình giới hạn kết quả theo request. Nhưng **K lớn hơn** không bảo đảm chọn đúng dữ kiện, còn có thể làm prompt tăng token. Đối với dữ kiện bắt buộc, kiểm tra độ chính xác truy xuất rồi quyết định có cần recent memory hoặc summary đi kèm.

### 13.2. Không nhầm với QuestionAnswerAdvisor

`QuestionAnswerAdvisor` và `RetrievalAugmentationAdvisor` là RAG để tìm **tài liệu kiến thức**. Nếu câu hỏi “Nhớ lịch học tôi đã nói tuần trước” không có trong tài liệu RAG, tăng `topK` của RAG **không** giúp tìm chat history. Phải xác định bạn muốn đọc message memory hay tài liệu tri thức.

**Vector Store có dữ liệu không đồng nghĩa một request đã truy xuất được dữ liệu đó.** Kiểm tra pipeline retrieval, context augmentation và bộ lọc quyền trước khi quy lỗi cho model.

## 14. Session Memory 2.1+: event log có thể đầy đủ nhưng view vẫn thiếu

Spring AI 2.1+ đưa ra `SessionAdvisors` gồm hai Advisor:

- `SessionTurnAdvisor` hoạt động theo **một ChatClient turn**, nằm ngoài tool loop; phụ trách vòng đời turn và compaction.
- `SessionMemoryAdvisor` hoạt động theo **mỗi model round**, bên trong tool loop; lấy active view và lưu các sự kiện thích hợp.

Cấu hình kiểu tài liệu chính thức:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.advisor.SessionAdvisors;

// sessionService là bean được cấu hình cho Session Memory 2.1+.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        SessionAdvisors.builder(sessionService).build()
    )
    .build();

String answer = client.prompt()
    .user("Giải thích Session Memory.")
    .advisors(SessionAdvisors.session(sessionId))
    .call()
    .content();
~~~

**Chú ý:** `SessionAdvisors` thuộc module `spring-ai-session-advisor` với package `org.springframework.ai.session.advisor` trong Spring AI 2.1.0. Không tự lấy `ChatMemory.get(id)` để chẩn đoán một Session Memory repository.

### 14.1. Cần kiểm tra gì khi nâng cấp?

1. Đã đổi từ `MessageChatMemoryAdvisor` sang **đủ cặp Session Advisors** chưa?
2. Mọi request đã gắn **`SessionAdvisors.session(sessionId)`** hoặc context key tương ứng chưa?
3. `SessionRepository` dùng đúng datasource/schema không?
4. Event cũ còn trong event log nhưng đã bị `EventFilter.lastN`/compaction loại khỏi **active view** chưa?
5. Có custom filter chỉ cho một số role/message type vào active view không?
6. Có compaction/summary bỏ sót ngoại lệ hoặc số liệu quan trọng không?
7. Có dữ liệu cũ còn nằm ở `SPRING_AI_CHAT_MEMORY` mà chưa migrate sang Session Memory không?

### 14.2. Phân biệt event và active view

~~~text
Session Event Log (đầy đủ hơn):
  Turn 1: học mỗi tối 35 phút
  Turn 2: chỉ thứ Sáu 10 phút
  Turn 3: hỏi Java generics
  ...
  Turn 25: hỏi lịch học

Active Prompt View (sau window/compaction):
  Summary: "Học mỗi tối 35 phút"
  Turn 23...
  Turn 24...
  Turn 25...
~~~

Nếu summary làm mất ngoại lệ **thứ Sáu 10 phút**, model có thể trả lời sai dù log còn đúng. Đây là **lỗi chất lượng compaction/view**, khác với lỗi repository không lưu.

**Không khẳng định Session Memory tự bảo đảm mô hình nhớ chính xác mọi chi tiết**. Event log và view là hai lớp khác nhau; cần đánh giá summary, provenance, version và token budget.

## 15. Concurrent requests và lost update

Hai HTTP requests với cùng conversation ID có thể chạy song song:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Repository
    participant B as Request B
    A->>R: Đọc history H0
    R-->>A: H0
    B->>R: Đọc history H0
    R-->>B: H0
    A->>A: Gọi model, tạo A1
    B->>B: Gọi model, tạo B1
    A->>R: saveAll(H0+A1)
    B->>R: saveAll(H0+B1)
    Note over R: Writer sau có thể làm mất A1
~~~

Trong API truyền thống, `ChatMemoryRepository.saveAll(id, messages)` **thay thế danh sách message**, không phải phép append có expectedVersion. Việc một repository có transaction hoặc map thread-safe không tự giải quyết chu kỳ **đọc → model → ghi** của hai request.

### 15.1. Chẩn đoán

- Dữ kiện A **có ngay sau lượt A**, nhưng biến mất sau khi B kết thúc?
- Có hai request cùng ID đang active trong log attempt?
- Hai pod có cùng write/read history snapshot?
- Có retry vô điều kiện toàn bộ `ChatClient.call()`?
- Có request DELETE hoặc `clear(id)` chạy lúc generation đang diễn ra?

### 15.2. Hướng xử lý

- Tuần tự hóa **toàn bộ turn theo conversation ID**.
- Với một JVM, có thể dùng lock theo ID; với nhiều instance, dùng queue/durable ownership/lease và fencing phù hợp.
- Không dùng `ReentrantLock` rồi `unlock` trên một thread Reactor khác; streaming cần async permit/queue giữ quyền tới complete/error/cancel.
- Dùng attempt ID, idempotency key và backend version/CAS nếu có.
- Với Session Memory, `SessionRepository.appendEvents(..., expectedVersion)` phát hiện tranh chấp event version, nhưng vẫn cần serialize nếu lượt B phải **thấy** A trước khi model trả lời.

**Không tự retry cả turn khi commit conflict:** model và tool có thể đã tạo side effects, chi phí và câu trả lời khác. Phải xác minh trạng thái rồi quyết định có sinh lại hay từ chối.

## 16. Người dùng xóa, TTL hoặc retention khiến memory “quên”

Những trường hợp không liên quan đến lỗi của Advisor:

- Backend cấu hình TTL (ví dụ Redis/Cassandra) và message đã hết hạn.
- Scheduler dọn conversation cũ.
- User đổi tài khoản/tenant nên không còn được truy cập conversation.
- API `chatMemory.clear(id)` được gọi khi đóng phiên, dù sản phẩm định tiếp tục hôm sau.
- UI tạo cuộc trò chuyện mới nhưng vẫn hiển thị transcript cũ từ frontend cache.
- Thao tác DELETE hoàn tất, nhưng client vẫn gửi conversation ID cũ.
- Outbox/Vector Store bị dọn bởi retention riêng, không đồng bộ với ChatMemory.

**Không tắt kiểm soát quyền hay khôi phục dữ liệu đã xóa để “sửa lỗi quên”.** Nếu dữ liệu đã hết thời hạn hoặc bị xóa hợp lệ, trợ lý phải phản ánh không còn ngữ cảnh; tạo conversation mới khi được phép.

### 16.1. Race giữa DELETE và streaming

~~~text
T1: Assistant đang stream.
T2: User xóa conversation.
T3: Repository đã xóa dữ liệu.
T4: Stream cũ hoàn tất, Advisor lại saveAll vào conversation ID.
~~~

Kết quả có thể khiến lịch sử **tái xuất hiện**. Cần trạng thái `DELETING/DELETED` và chặn stale writers; API DELETE phải phối hợp cùng cơ chế điều phối theo conversation ID. Không để `doFinally` tự xóa memory sau mỗi request thành công.

## 17. Quyền riêng tư và giới hạn khi quan sát

Để chẩn đoán “quên” cần số liệu nhưng không nhất thiết phải xem nội dung chat thật. Các log sau rất nguy hiểm:

~~~java
// KHÔNG NÊN trong production:
log.info("chat history={}", chatMemory.get(id));
log.info("prompt={}", request);
log.debug("assistant response={}", response);
~~~

Tốt hơn:

~~~text
operation=memory.read
result=success
message_count=8
role_user_count=4
role_assistant_count=4
window_limit=20
instance_group=chat-service
trace_id=<opaque id>
~~~

Không dùng `conversationId` raw làm metric label; có thể tạo high cardinality và rò định danh. Không log exception message/stack trace chứa payload trước khi áp dụng redaction.

Theo tài liệu Spring AI Observability, logging **nội dung prompt/completion mặc định tắt**. Một vài property cần kiểm tra:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
~~~

Việc đặt các giá trị false không tự tắt HTTP access logs, gateway/APM, custom Advisor logging hoặc tool result logs. Nếu cần kiểm tra nội dung thực, dùng **dữ liệu canary giả trong môi trường test cô lập**, không bật raw production prompt.

### 17.1. Diagnostics cũng phải kiểm tra quyền

Một endpoint debug cho phép `GET /conversation/{id}/memory` sẽ tạo lỗ hổng nếu không kiểm tra owner/tenant. Với sản phẩm đa người dùng, chỉ cho kỹ sư được phép xem metadata cần thiết, có audit, giới hạn thời gian và không cung cấp một cổng đọc mọi conversation ID.

## 18. Runbook 10 phút theo thứ tự xác minh

Dùng thứ tự này cho một sự cố không liên quan tới quyền xóa/retention:

| Bước | Phép kiểm tra | Nếu thất bại |
|---:|---|---|
| 1 | Xác minh actor có quyền trên ID; ID trùng giữa A và B | Sửa lifecycle ID/permission |
| 2 | Xác nhận endpoint B dùng đúng bean ChatClient | Sửa `@Qualifier`, wiring, bỏ ChatModel path nhầm |
| 3 | Xác nhận ChatClient có `MessageChatMemoryAdvisor` | Thêm đúng Advisor trong builder |
| 4 | Kiểm tra backend repository thực tế | Sửa RAM vs JDBC/profile/schema/pod |
| 5 | Sau lượt A, đọc `ChatMemory.get(id)` an toàn | Điều tra write, cancel, eviction, clear |
| 6 | Trước lượt B, đọc cùng ID tại cùng backend | Điều tra ID change, TTL, persistence, wrong instance |
| 7 | So `maxMessages` và vị trí turn chứa dữ kiện | Tăng window hoặc dùng summary/semantic retrieval |
| 8 | Dùng fake model/trace test để thấy prompt thực | Kiểm tra Advisor order, prompt mutation, token |
| 9 | Nếu có tool/vector/session, kiểm tra cơ chế tương ứng | Tool transcript, similarity, active view/compaction |
| 10 | Test hai lượt cùng ID và các lượt concurrent | Thêm regression test, metric và ownership |

**Khi repository không sẵn sàng**, trước hết báo rõ đây là lỗi truy xuất, không “sửa” bằng cách trả history rỗng. **Khi dữ liệu bị xóa theo yêu cầu**, không tự khôi phục để thử.

### 18.1. Dấu hiệu giúp khoanh vùng ngay

- “Mất sau restart” → in-memory/default repository hoặc migration.
- “Chỉ mất trên một pod” → instance-local store/cấu hình khác.
- “Mất sau 10–20 message” → maxMessages/turn-boundary eviction.
- “Chỉ mất khi stream bị Stop” → cancellation/commit path.
- “Chỉ mất dữ liệu tool JSON” → mặc định memory outside tool loop hoặc repository filter.
- “Kho có dữ liệu nhưng model không thấy” → wrong ChatClient, order hoặc prompt view.
- “Chỉ hỏi gián tiếp mới quên” → vector similarity/topK/filter.
- “Mất khi 2 request đồng thời” → lost update/sequence.
- “Mất sau nâng cấp 2.1” → chưa migrate chat memory sang session memory.
- “UI có lịch sử nhưng model không biết” → transcript khác active memory.

## 19. JUnit: xác minh window và conversation isolation không cần model thật

Bắt đầu từ `ChatMemory` để tách lỗi storage/window khỏi model:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

class ChatMemoryRegressionTest {

    @Test
    void sameConversationCanReadPreviousTurn() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(8)
            .build();

        String id = "course-test-001";

        memory.add(id, List.of(
            new UserMessage("COURSE_LIMIT_35_MIN"),
            new AssistantMessage("Đã nhận mã.")
        ));

        List<Message> messages = memory.get(id);

        assertEquals(2, messages.size());
        assertEquals("COURSE_LIMIT_35_MIN",
            messages.get(0).getText());
    }

    @Test
    void differentConversationDoesNotShareMemory() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(8)
            .build();

        memory.add("course-A", new UserMessage("ONLY_A"));

        assertTrue(memory.get("course-B").isEmpty());
    }

    @Test
    void removesOldWholeTurnWhenWindowExceeded() {
        ChatMemory memory = MessageWindowChatMemory.builder()
            .chatMemoryRepository(new InMemoryChatMemoryRepository())
            .maxMessages(5)
            .build();

        String id = "course-window";

        memory.add(id, List.of(
            new UserMessage("Q1"),
            new AssistantMessage("A1"),
            new UserMessage("Q2"),
            new AssistantMessage("A2"),
            new UserMessage("Q3"),
            new AssistantMessage("A3")
        ));

        List<Message> kept = memory.get(id);

        // Với hành vi turn-boundary của Spring AI 2.1:
        assertEquals(4, kept.size());
        assertEquals("Q2", kept.get(0).getText());
    }
}
~~~

**Test cuối phụ thuộc phiên bản:** nếu dùng Spring AI cũ có chính sách eviction khác, cần kiểm chứng implementation. Dù vậy, nó là regression test hữu ích để tránh nhầm `maxMessages` với số lượt.

### 19.1. Kiểm thử ChatClient + Advisor ở tầng integration

Thêm một **fake ChatModel** hỗ trợ `call()` trong môi trường test (không cần API key), cấu hình ChatClient có Memory Advisor và cùng repository:

1. Lượt 1 gửi `COURSE_LIMIT_35_MIN`, fake model trả lời bất kỳ.
2. Kiểm tra `chatMemory.get(id)` có message mới.
3. Lượt 2 dùng **cùng ID**.
4. Fake model lưu **chỉ số, role và marker giả** trong `Prompt` được nhận để test assert lịch sử có mặt.
5. Thử đổi ID: marker không được xuất hiện.
6. Thử bỏ Advisor: marker không được tự gửi tới model.
7. Thử `maxMessages` nhỏ: marker cũ bị loại theo đúng chính sách.
8. Thử provider lỗi/stream cancel: đọc lại repository theo lifecycle thực.

**Đừng chỉ assert model trả đúng marker**, vì mô hình thật có tính ngẫu nhiên. Cần assert dữ liệu thực tới model rồi mới kiểm tra chất lượng diễn giải.

## 20. JUnit: chứng minh lost update và sai ID trong ứng dụng

Một lỗi race có thể tái hiện mà không cần model thật bằng repository giả lưu snapshot:

~~~text
1. Stored history = H0.
2. Worker A đọc H0; Worker B cũng đọc H0.
3. A chuẩn bị H0 + A.
4. B chuẩn bị H0 + B.
5. A saveAll(H0 + A).
6. B saveAll(H0 + B).
7. Repository cuối chỉ còn H0 + B.
~~~

Để sửa, phải serialize **chu kỳ đọc → xử lý → ghi** theo conversation ID, không chỉ lock quanh `saveAll`. Với nhiều JVM, `synchronized` hay `ReentrantLock` cục bộ không đủ.

Các regression tests nên có:

| Test | Bằng chứng cần kiểm |
|---|---|
| Same ID, same repository | Lượt B đọc được dữ liệu A sau commit |
| Different ID | Không có rò memory chéo scope |
| Same ID, different JVM | Backend bền vững thật sự chia sẻ dữ liệu |
| Parallel turns | Không lost update hoặc đảo thứ tự ngoài chính sách |
| Retry sau timeout | Không gọi model/tool hai lần không chủ ý |
| DELETE trong khi stream | Không có message bị ghi lại sau delete |
| Raw tool output lớn | Default Advisor không nhân bản tool JSON vào memory |
| Session compaction | Ngoại lệ/số liệu quan trọng còn trong active view |
| Vector recall | Đúng tenant, đúng nguồn, đúng similarity và topK |
| Memory storage failure | Báo lỗi, không coi là “new conversation” |

## 21. Bộ nhớ vẫn đầy đủ nhưng mô hình suy luận sai

Khi chứng minh dữ liệu **đã có trong model prompt**, mới tập trung vào model behavior:

### 21.1. Dữ liệu cũ mâu thuẫn bản mới

~~~text
Lượt 1: "Tôi học 30 phút mỗi tối."
Lượt 5: "Bắt đầu từ tuần sau, tôi học 45 phút."
Lượt 6: "Tôi học bao lâu?"
~~~

Nếu prompt chứa cả hai giá trị mà không có thông tin “tuần nào là hiện tại”, model có thể chọn sai. Xử lý bằng summary/metadata có **thời điểm hiệu lực** và quy tắc khi user sửa dữ kiện.

### 21.2. Câu hỏi không chỉ rõ tham chiếu

“Cái đó vẫn như cũ chứ?” có thể tham chiếu nhiều thực thể. Không nên coi mọi trường hợp model hỏi lại là quên. Nếu chi tiết quan trọng chưa rõ, hỏi lại người dùng có thể tốt hơn đoán.

### 21.3. Lịch sử có nhiều tài liệu gây nhiễu

Nếu RAG hoặc tool trả 100 KB log và nhiều tài liệu tương tự, thông tin ngắn ở lịch sử dễ bị chìm. Dùng giới hạn token, lọc nguồn, loại trùng và tóm tắt ngắn có kiểm chứng thay vì cứ tăng `maxMessages`.

### 21.4. Model/provider không nhận đủ role hoặc context

`MessageChatMemoryAdvisor` đưa lịch sử thành typed messages. Một số model/provider có yêu cầu riêng cho role/tool messages hoặc độ dài. Với một model không hỗ trợ định dạng, kiểm tra adapter và lỗi request; không tự chuyển dữ liệu nhạy cảm thành system prompt text hoặc bỏ ranh giới role.

**Không có bảo đảm rằng LLM sẽ luôn trích xuất đúng mọi chi tiết đã thấy**. Thiết kế production nên có nguồn sự thật có cấu trúc cho các quyết định quan trọng, thay vì buộc model phải nhớ chính xác từ history dài.

## 22. Ma trận nguyên nhân → bằng chứng → sửa

| Triệu chứng | Bằng chứng xác nhận | Hướng sửa |
|---|---|---|
| Mỗi câu hỏi như chat mới | ID khác hoặc repo mới mỗi request | Giữ ID ổn định, sửa bean lifecycle |
| Mất sau restart | Repo RAM, không có bản ghi bền vững | Chọn JDBC/session store, kiểm tra config |
| Mất sau deploy nhiều pod | Pod dùng map riêng | Dùng backend chia sẻ theo đúng tenant |
| Có data trong repo nhưng không trong prompt | Client khác, order hoặc prompt mutation | Kiểm tra đúng đường ChatClient/fake model |
| Mất dữ kiện cũ sau nhiều lượt | `maxMessages` nhỏ hoặc compaction | Window/summarization/semantic memory |
| Lượt mới nhớ sai sau tool calling | Tool result không được lưu trong default memory | Summary tool final hoặc session events |
| Chỉ mất trong stream | Cancel, error, thiếu finish/commit | Test streaming lifecycle |
| Chỉ quên khi 2 lượt gửi cùng lúc | `saveAll` lost update | Serialize per conversation, version control |
| Vector Store chứa dữ liệu nhưng không recall | filter/topK/similarity/index lag | Test retrieval và quyền |
| Nâng cấp 2.1 xong memory rỗng | ChatMemory và Session dùng kho khác | Migrate dữ liệu, đổi API đúng cách |
| Memory có marker nhưng LLM không nhắc lại | Model reasoning hoặc context overload | Prompt/evaluation và dữ liệu có cấu trúc |
| Một user “nhớ” dữ kiện user khác | ID chung hoặc thiếu permission | Cách ly tenant và chặn truy cập |
| Câu trả lời còn trên UI nhưng storage rỗng | UI transcript không đồng bộ với memory | Phân biệt store và commit status |
| Backend timeout nhưng lịch sử “trống” | Catch lỗi và trả `List.of()` | Phân loại UNAVAILABLE, fail safely |

## 23. Bài tập thực hành

### Bài A — Tìm lỗi conversation ID

Tạo endpoint demo dùng `UUID.randomUUID()` mỗi request, sau đó thay bằng ID tạo một lần cho conversation. Gửi hai lượt với marker giả, so sánh memory view.

**Tiêu chí đạt:** chỉ ra đúng chỗ tạo ID mới và giải thích vì sao cả hai lượt đều trả HTTP thành công nhưng không cùng history.

### Bài B — Cắt cửa sổ

Tạo `MessageWindowChatMemory` với `maxMessages(5)`, thêm ba lượt `Q1/A1, Q2/A2, Q3/A3`. Đọc `get(id)`, ghi lại số message và dữ kiện bị loại.

**Tiêu chí đạt:** không nhầm maxMessages với maxTurns; giải thích được ranh giới lượt.

### Bài C — RAM so với persistent

Chạy một bài test với `InMemoryChatMemoryRepository`, tạo memory mới để mô phỏng restart. So sánh với một JDBC repository test được cấu hình bền vững ở môi trường riêng.

**Tiêu chí đạt:** hiểu phạm vi lưu và không suy rằng persist được giữa hai JVM chỉ vì cùng conversation ID.

### Bài D — Tool calling

Cho tool giả trả `BUILD_STATUS=SUCCESS` kèm một log dài. Sau tool loop, đọc message memory và xác định liệu raw tool response có được lưu hay không. Sau đó thử Session Memory trong môi trường hỗ trợ.

**Tiêu chí đạt:** phân biệt “assistant trả summary” với “lưu toàn bộ tool transcript”, không ghi JSON khổng lồ vào memory vô điều kiện.

### Bài E — Streaming cancel

Dùng fake streaming model phát hai chunk rồi cancel/error. Kiểm tra memory sau khi luồng dừng và so với `call()` thành công.

**Tiêu chí đạt:** không hứa message assistant đã commit khi stream chỉ phát vài chunk.

### Bài F — Vector semantic recall

Index message giả có ngoại lệ “thứ Sáu 10 phút”, hỏi lại bằng hai dạng câu hỏi khác nhau. Quan sát filter, topK và provenance của kết quả; không đưa dữ liệu tenant khác vào kết quả.

**Tiêu chí đạt:** chứng minh similarity retrieval có thể bỏ sót dù document vẫn tồn tại.

### Bài G — Chẩn đoán không lộ PII

Thiết kế dashboard chỉ có request trace ID an toàn, message counts, role counts, store type, latency, errors, eviction và last commit status. Sử dụng canary giả trong môi trường test để kiểm tra prompt.

**Tiêu chí đạt:** từ dashboard xác định được tầng lỗi mà không xuất raw prompt/response ở production.

### Câu hỏi tự kiểm tra

1. Vì sao LLM không nhớ các model calls trước nếu ứng dụng không đưa lại ngữ cảnh?
2. Khác nhau giữa ChatMemory, ChatMemoryRepository và transcript là gì?
3. Vì sao chỉ có `ChatMemory` bean không chứng minh endpoint đã chạy Memory Advisor?
4. `ChatMemory.CONVERSATION_ID` phải được truyền ở đâu?
5. Tại sao biến mẫu `{id}` không thay thế Advisor context param?
6. Lý do nào khiến in-memory repository quên sau restart hoặc đổi pod?
7. `maxMessages(20)` nghĩa là 20 messages hay 20 turns?
8. Vì sao cắt theo turn boundary có thể để ít message hơn max?
9. Khi nào nên dùng summary/semantic memory thay vì chỉ tăng window?
10. Memory Advisor mặc định lưu tool-call response chi tiết không?
11. Repository JDBC truyền thống có hỗ trợ mọi tool messages không?
12. Vì sao tạo `Flux` chưa chứng minh memory đã được ghi?
13. Làm gì khi source error xuất hiện sau vài chunk?
14. `VectorStoreChatMemoryAdvisor` khác RAG Advisor như thế nào?
15. Vì sao một Document đã được index chưa chắc xuất hiện trong recall?
16. Session event log có thể chứa dữ kiện nhưng active view không chứa không?
17. Khi hai requests cùng ID chạy song song, lỗi lost update hình thành ra sao?
18. Vì sao không bật raw prompt logging trong production để debug?
19. Nếu model đã nhận marker nhưng trả sai, bước kiểm tra tiếp theo là gì?
20. Những nguồn dữ liệu nào cần rà soát khi user xóa conversation?

## 24. Tổng kết

Khi mô hình **quên thông tin dù đã gắn Memory Advisor**, hãy truy dấu theo chuỗi:

**ChatClient được gọi → Advisor được thực thi → conversation ID đúng → repository/active view có dữ liệu → prompt thực sự chứa lịch sử → model suy luận đúng.**

Sửa theo bằng chứng, không theo phỏng đoán. Lỗi thường gặp là dùng sai ID, tạo memory RAM mới cho mỗi request, deploy nhiều pod không có shared repository, giới hạn `maxMessages` khiến dữ kiện cũ bị eviction, stream bị cancel trước commit, hoặc nhầm rằng tool results/RAG documents tự được lưu vào chat memory.

Trong Spring AI 2.1, `MessageChatMemoryAdvisor` mặc định chỉ lưu user và assistant cuối ở ngoài tool loop; `VectorStoreChatMemoryAdvisor` tìm ký ức theo tương đồng; Session Memory tách event log khỏi active context view. **Mỗi cơ chế có một lý do riêng khiến dữ kiện không xuất hiện ở lượt sau**, nên phải quan sát đúng tầng.

Nếu history vào prompt nhưng model vẫn trả sai, hãy đánh giá mâu thuẫn dữ kiện, context budget, compaction và chất lượng model. Đồng thời duy trì phân quyền theo user/tenant, bảo vệ dữ liệu log, đảm bảo commit/đồng thời và không phục hồi trái phép những dữ liệu đã được xóa.

### Tài liệu tham khảo

- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, conversation IDs, repository, turn-boundary eviction và lộ trình Session Memory.
- [Spring AI 2.1 — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient`, prompt template, Advisor context và streaming.
- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): order, `MessageChatMemoryAdvisor` và `VectorStoreChatMemoryAdvisor`.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vị trí Memory Advisor so với ToolCallingAdvisor và lưu intermediate tool messages.
- [Spring AI 2.1 — Session Memory Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionAdvisors`, session ID, active view, compaction và tool loop.
- [Spring AI 2.1 — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): event log, repository và context view.
- [Spring AI 2.1 — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html): metrics, tracing, logging prompt/completion mặc định tắt.
- [Spring AI 2.1 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): query, metadata filter và indexing.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): yêu cầu conversation ID tường minh và API thay đổi qua phiên bản.
- [Project Reactor — Flux](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): subscription, error, cancel và lifecycle khi streaming.
