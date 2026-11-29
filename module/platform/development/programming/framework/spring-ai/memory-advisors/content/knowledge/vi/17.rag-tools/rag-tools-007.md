# Vòng lặp gọi công cụ và thứ tự tương đối của Memory Advisor

## 1. Mục tiêu bài học và bài toán thực tế

Một lượt trò chuyện có sử dụng công cụ (*tool calling*) không nhất thiết chỉ có một lần gọi mô hình. Chẳng hạn khi người dùng hỏi “Tôi đã hoàn thành bao nhiêu bài học và cần ôn phần nào?”, mô hình có thể yêu cầu gọi công cụ đọc tiến độ học, ứng dụng thực thi công cụ, trả kết quả cho mô hình, rồi mô hình mới viết câu trả lời cuối. Nếu cần thêm thông tin, vòng này có thể lặp nhiều lần.

Trong Spring AI, **vị trí của Memory Advisor so với `ToolCallingAdvisor` quyết định những message nào được đọc và ghi qua từng vòng**. Đặt memory ở bên ngoài có nghĩa chỉ ghi cặp yêu cầu/kết quả cuối; đặt bên trong có thể giữ cả yêu cầu gọi công cụ và kết quả công cụ, nhưng đòi hỏi backend phù hợp và cách điều phối history chính xác.

Bài học thuộc chương **RAG và công cụ** của module **SPRING_AI_MEMORY_ADVISORS**, nơi chúng ta học quản lý ngữ cảnh bằng `ChatMemory`, `ChatMemoryRepository` và advisor gắn với `ChatClient`, kết hợp truy hồi ngữ nghĩa, bảo mật, chi phí và tính nhất quán.

Sau bài học, bạn có thể:

1. Vẽ và giải thích vòng `ChatModel → tool → ChatModel`, phân biệt một **turn** của người dùng với nhiều **model rounds**.
2. Đọc đúng quy tắc `getOrder()` của advisor, xác định vị trí **ngoài** và **trong** vòng gọi công cụ.
3. Cấu hình mặc định `MessageChatMemoryAdvisor` an toàn với nhiều repository và cấu hình nâng cao để giữ tool transcript.
4. Giải thích lý do phải tránh **hai bộ điều phối lịch sử** đồng thời khi memory được đặt bên trong tool loop.
5. Quan sát vai trò message theo từng vòng mà không log nội dung nhạy cảm.
6. Thiết kế test có thể kiểm chứng việc lưu `UserMessage`, `AssistantMessage` có tool call và `ToolResponseMessage`.
7. Biết khi nào nên chọn **Session Memory 2.1.0+** thay vì thay đổi thứ tự advisor ở API cũ.

**Phạm vi phiên bản:** Cơ chế `ToolCallingAdvisor` như một *recursive advisor* trong `ChatClient` được giới thiệu ở Spring AI **2.0** và vẫn tồn tại ở **2.1.0**. Ở **Spring AI 1.x**, vòng gọi tool nằm trong `ChatModel` nên mẹo đổi order để quan sát từng vòng **không áp dụng tương tự**. Kể từ **2.1.0**, `ChatMemory`, `ChatMemoryRepository` và `MessageChatMemoryAdvisor` bị đánh dấu *deprecated*, dự kiến loại bỏ ở 3.0.0; dự án mới nên cân nhắc **Session Memory**.

## 2. Một lượt người dùng có thể gồm nhiều vòng gọi mô hình

Giả sử ứng dụng cung cấp công cụ `getCompletedLessonCount()`:

```text
User: "Tôi đã hoàn thành bao nhiêu bài? Hãy nhận xét tiến độ."

Model round 1:
  UserMessage: câu hỏi ban đầu
  AssistantMessage: toolCall(getCompletedLessonCount)

Ứng dụng thực thi:
  ToolResponseMessage: {"completedLessons": 12}

Model round 2:
  Prompt gồm câu hỏi + tool-call request + tool response
  AssistantMessage: "Bạn đã hoàn thành 12 bài..."

Kết thúc một ChatClient.call():
  Một câu trả lời cuối được trả cho người dùng.
```

Với tool gọi nhiều bước, round 2 có thể tiếp tục sinh tool call và round 3 hoặc round 4 mới có câu trả lời cuối. Điểm phân biệt:

| Khái niệm | Ý nghĩa | Đơn vị |
| --- | --- | --- |
| **User turn** | Một lời gọi `ChatClient.prompt().call()` hoặc `.stream()` của ứng dụng cho một yêu cầu người dùng | Thường một lượt |
| **Model round** | Một lần gửi prompt đến `ChatModel` bên trong vòng tool | Có thể nhiều vòng/turn |
| **Tool call** | Yêu cầu thực thi công cụ do mô hình sinh, kèm tên và arguments | Một round có thể có nhiều tool calls |
| **Tool response** | Kết quả ứng dụng thực sự nhận sau khi thực thi công cụ | Có ID/correlation cần khớp với call |
| **Final assistant answer** | Phản hồi đã qua vòng tool, không còn yêu cầu gọi tool tiếp | Một kết quả cuối, trừ trường hợp lỗi, giới hạn hoặc return-direct |

Trong Spring AI 2.x, `ToolCallingAdvisor` chạy vòng lặp này thông qua `ToolCallingManager`. Khi phát hiện `ChatResponse` có tool calls, advisor chuyển yêu cầu thực thi cho manager, cập nhật history dùng trong vòng, rồi **gọi lại phần advisor chain phía sau** để nhận phản hồi model tiếp theo.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as ChatClient
    participant T as ToolCallingAdvisor
    participant M as ChatModel
    participant X as ToolCallingManager
    participant S as Service / API
    U->>C: Một câu hỏi
    C->>T: Request qua advisor chain
    T->>M: Round 1: prompt + tool definitions
    M-->>T: AssistantMessage: tool call
    T->>X: Thực thi tool call
    X->>S: Gọi phương thức / API
    S-->>X: Kết quả có dữ liệu
    X-->>T: ToolResponseMessage
    T->>M: Round 2: prompt + tool call + tool result
    M-->>T: AssistantMessage cuối
    T-->>C: Kết thúc loop
    C-->>U: Câu trả lời cuối
```

Đường `.call()` và `.stream()` đều được hỗ trợ, nhưng streaming có thêm các sự kiện delta của tool call. `ToolCallingAdvisor` không mặc định trả toàn bộ các phản hồi tool-call trung gian dưới dạng nội dung text cuối cho người dùng.

## 3. Nguyên tắc thứ tự Advisor: số nhỏ đứng ngoài

Các advisor trong `ChatClient` được sắp theo `getOrder()`. **Giá trị order nhỏ hơn chạy trước ở chiều request**, trở thành lớp bao ngoài các advisor có order lớn hơn. Trên chiều response, kết quả từ lớp bên trong quay ra lớp bên ngoài.

Thứ tự mặc định quan trọng ở Spring AI 2.0/2.1:

| Thành phần | Order mặc định | Vị trí và số lần chạy |
| --- | --- | --- |
| `MessageChatMemoryAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 200` | **Ngoài** tool loop; một lần/turn |
| `ToolCallingAdvisor` | `Ordered.HIGHEST_PRECEDENCE + 300` | Điều khiển vòng gọi tool |
| Custom advisor ở `+400` | Do ứng dụng đặt | **Trong** loop; một lần/model round |
| `SessionTurnAdvisor` (2.1+) | `HIGHEST_PRECEDENCE + 200` | Ngoài loop; quản lý turn/compaction |
| `SessionMemoryAdvisor` (2.1+) | `HIGHEST_PRECEDENCE + 1000` | Trong loop; nạp và lưu theo từng round |

Đây là phép so sánh **order tương đối**; không nên so sánh `+200` với một con số tùy ý theo thứ tự đăng ký trong `defaultAdvisors(...)`. Khi hai advisor có **cùng order**, không được dựa vào một thứ tự tương đối chưa được bảo đảm. Nếu ứng dụng thay đổi order của `ToolCallingAdvisor` bằng cấu hình, ranh giới *trong/ngoài loop* cũng thay đổi.

```mermaid
flowchart TD
    U["ChatClient: một user turn"] --> A["Memory Advisor (order +200)"]
    A --> T["ToolCallingAdvisor (order +300)"]
    T --> B["Advisor theo từng round (order +400)"]
    B --> M["ChatModel"]
    M -->|"Tool call?"| D{"Có yêu cầu công cụ?"}
    D -->|Có| X["ToolCallingManager thực thi"]
    X -->|"Tool result + history"| B
    D -->|Không| R["Final assistant response"]
    R --> T
    T --> A
    A --> U
```

Trong sơ đồ, **Memory Advisor ở `+200` không được gọi lại khi `ToolCallingAdvisor` tái nhập chain phía sau**. Nếu chuyển Memory Advisor sang `+400`, nó nằm trong phần chain được gọi lại theo từng round.

## 4. Chế độ mặc định: Memory Advisor nằm ngoài vòng lặp

Đây là cấu hình được khuyên dùng với `MessageChatMemoryAdvisor` và hầu hết `ChatMemoryRepository` thuộc API cũ:

```java
ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(20)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(chatMemory).build())
        .build();
```

Với `ChatClient` Spring AI 2.0+, `ToolCallingAdvisor` được **tự đăng ký** theo mặc định, không cần tự tạo thêm chỉ để các `.tools(...)` hoạt động. `MessageChatMemoryAdvisor` có order `+200` và `ToolCallingAdvisor` có order `+300`; vì vậy:

1. Trước khi tool loop bắt đầu, memory advisor **đọc một lần** các message của `conversationId` và đưa chúng vào prompt.
2. `ToolCallingAdvisor` giữ **lịch sử nội bộ của turn hiện tại** để mỗi round tiếp theo nhận các tool call/request/response đã xảy ra.
3. Khi vòng tool kết thúc, memory advisor ngoài loop chỉ quan sát kết quả cuối và **lưu UserMessage cùng AssistantMessage cuối**.
4. `ChatMemoryRepository` không cần biết cách serialize `ToolResponseMessage` hay những `AssistantMessage` chứa tool calls, bởi các message trung gian không đi qua cơ chế ghi bên ngoài.

Ví dụ trước và sau một lượt dùng tool:

| Thời điểm | Kho `ChatMemoryRepository` ở chế độ mặc định |
| --- | --- |
| Trước turn | `[U0, A0]`: lịch sử cũ nếu có |
| Trong round 1 | Kho **chưa cần ghi** tool-call request; history nội bộ của tool advisor theo dõi nó |
| Sau khi tool trả dữ liệu | Tool response có mặt trong **history nội bộ vòng này**, không bắt buộc có trong repository |
| Sau final answer | `[U0, A0, U1, A1-final]`, có thể bị cắt bởi memory window |

**Đừng nhầm:** Việc `ChatMemoryRepository` không chứa `ToolResponseMessage` **không có nghĩa là mô hình ở round 2 không nhìn thấy tool result**. `ToolCallingAdvisor` đã giữ history của vòng hiện tại. Đây là hai phạm vi nhớ khác nhau: **bộ đệm nội bộ trong một turn** và **bộ nhớ được giữ qua nhiều turn**.

### Khi nào chế độ mặc định là lựa chọn tốt?

- Người dùng chỉ cần tiếp tục nói chuyện dựa trên câu trả lời cuối.
- Tool output có thể chứa PII, token hoặc JSON lớn và không cần lưu lại nguyên văn qua nhiều lượt.
- Repository đang dùng **không hỗ trợ** lưu tool-call/tool-response message.
- Muốn giảm số message phải lưu, giảm prompt tokens ở lượt sau và tránh vô tình đưa thông tin nhạy cảm trở lại model.

Đổi lại, nếu người dùng hỏi “Trong vòng trước, công cụ nào đã thất bại? API đã trả JSON gì?”, memory ở ngoài loop **không chắc còn đủ bằng chứng** để trả lời. Nếu đó là yêu cầu nghiệp vụ, cần nơi lưu tool transcript phù hợp.

## 5. Chế độ nâng cao: đặt Memory Advisor bên trong vòng tool

Để memory quan sát được **từng model round**, đặt order lớn hơn `ToolCallingAdvisor.DEFAULT_ORDER`, ví dụ `+400`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

var repository = new InMemoryChatMemoryRepository();
ChatMemory chatMemory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(30)
        .build();

var innerMemoryAdvisor = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(innerMemoryAdvisor)
        .build();
```

Trong đoạn minh họa, `chatModel` là `ChatModel` đã cấu hình từ ứng dụng. Với **Spring AI 2.1.0**, `MessageChatMemoryAdvisor.Builder.order(...)` là dạng được trình bày trong tài liệu Tool Calling. Một số upgrade notes cũ ghi `advisorOrder(...)`; hãy đối chiếu API đúng phiên bản đang sử dụng.

Khi memory nằm trong vòng:

1. Mỗi round đi qua Memory Advisor và nạp **view history** của conversation.
2. Advisor có thể lưu message yêu cầu tool và message phản hồi tool để round sau (hoặc turn sau) biết chi tiết trước đó.
3. Repository phải có khả năng lưu **`AssistantMessage` có tool-call metadata** và **`ToolResponseMessage`**.
4. Bộ nhớ window phải được thiết kế đủ lớn để giữ **trọn một turn** nhiều round; cắt mất nửa đoạn tool call–tool response khiến model thấy lịch sử không nhất quán.

### Tại sao cần tắt history nội bộ của ToolCallingAdvisor?

Nếu `ToolCallingAdvisor` đã tự chèn tool transcript trong prompt round tiếp theo, đồng thời Memory Advisor trong loop cũng **nạp lại** các message vừa lưu, model có nguy cơ nhìn thấy những đoạn **lặp hoặc sai thứ tự**.

Do đó, khi memory nằm trong loop, phải có **một nơi chịu trách nhiệm dựng history của từng round**.

**Với `ToolCallingAdvisor` tự đăng ký:** Spring AI 2.1.0 tự phát hiện `MemoryAdvisor` bên trong loop và **tắt internal conversation history**, không cần bạn cấu hình thủ công. `ToolCallingAdvisor` vẫn quản lý thông tin cần cho cơ chế giới hạn gọi tool trong turn hiện tại.

**Với `ToolCallingAdvisor` do bạn tự tạo:** Gọi `.disableInternalConversationHistory()` (tương đương cấu hình history false), rồi đăng ký nó cùng Memory Advisor:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;
import org.springframework.ai.chat.client.advisor.ToolCallingAdvisor;

var toolLoop = ToolCallingAdvisor.builder()
        .disableInternalConversationHistory()
        .advisorOrder(BaseAdvisor.HIGHEST_PRECEDENCE + 300)
        .build();

var innerMemory = MessageChatMemoryAdvisor.builder(chatMemory)
        .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
        .build();

ChatClient chatClient = ChatClient.builder(chatModel)
        .defaultAdvisors(toolLoop, innerMemory)
        .build();
```

Đây là **phương án thay thế** cho đoạn code chỉ dùng auto-registration, không copy cả hai phương án vào cùng một `ChatClient`. Một chain chỉ được có **một ToolAdvisor**, và Spring AI có cơ chế tránh tự đăng ký tool advisor thứ hai khi bạn cung cấp một instance phù hợp. Nếu thêm hai ToolAdvisor tùy biến vào cùng chain, framework có thể báo lỗi lúc tạo chain.

**Cảnh báo nhất quán:** Một repository có thể hỗ trợ serialize tool messages nhưng vẫn cần bảo vệ cập nhật đồng thời, giữ thứ tự và khóa `conversationId`. Không phải cứ tắt internal history là memory advisor tự nhiên trở thành event log bền vững, có transaction hoặc phục hồi được mọi lỗi.

## 6. Bảng so sánh nội dung thực sự được lưu

Giả sử một turn gồm các message:

```text
U1          : "Kiểm tra tiến độ học của tôi"
A1-toolcall : gọi getCompletedLessons()
T1-result   : {"completed": 12}
A2-final    : "Bạn đã hoàn thành 12 bài học"
```

| Nội dung | Ngoài loop (`+200`) | Trong loop (`+400`) |
| --- | --- | --- |
| `U1` — yêu cầu đầu turn | **Có** | **Có** (không nên nhân đôi giữa các round) |
| `A1-toolcall` — assistant yêu cầu tool | **Không** | **Có**, nếu repository hỗ trợ |
| `T1-result` — message kết quả công cụ | **Không** | **Có**, nếu được xử lý/lưu qua vòng |
| `A2-final` — kết quả cuối | **Có** | **Có**, khi vòng đi tới model reply cuối |
| Lịch sử cũ của turn trước | Nạp một lần ở đầu turn | Nạp lại qua memory view theo từng model round |
| Có thể replay đầy đủ vòng tool? | **Không** chỉ từ repository | **Có thể** nếu backend và đường thực thi đã ghi đủ; không mặc nhiên là audit log |
| Khả năng tương thích backend | Rộng nhất | Chỉ các repository lưu được đầy đủ message types |
| Chi phí token/lưu trữ | Thường thấp hơn | Thường cao hơn; còn tùy window, số tool calls và kích thước results |

**Không diễn giải “trong loop” thành chắc chắn luôn có bốn message:** nếu model không gọi tool, chỉ có user/final assistant. Nếu tool `returnDirect` kết thúc mà không có model round tiếp theo, hay request bị dừng vì xác nhận/giới hạn/lỗi, đường ghi có thể khác. Những trường hợp ngoại lệ cần kiểm thử riêng ở mục 13.

## 7. Khả năng lưu tool messages của các repository

Theo tài liệu Spring AI 2.0/2.1 về **Chat Memory API cũ**, các repository tích hợp sau hỗ trợ đầy đủ loại message cho tình huống memory nằm bên trong loop:

| Repository | Hỗ trợ tool request/response trong API cũ | Nhận xét |
| --- | --- | --- |
| `InMemoryChatMemoryRepository` | **Có** | Dễ thử nghiệm, nhưng mất khi restart và không chia sẻ giữa các pod |
| `RedisChatMemoryRepository` | **Có** | Dùng hạ tầng Redis, cần chiến lược key/TTL và khả năng chịu đồng thời |
| `Neo4jChatMemoryRepository` | **Có** | Lưu message/tool structures dạng đồ thị, cần kiểm tra schema và serialization |
| `JdbcChatMemoryRepository` | **Không hỗ trợ đầy đủ** | Tool-call messages và `ToolResponseMessage` có thể bị loại khi lưu |
| Cassandra/MongoDB Chat Memory API cũ | **Không nên giả định hỗ trợ đầy đủ** | Kiểm tra khả năng serialize từng loại message ở phiên bản đang dùng |

Đặc biệt, khi dùng JDBC chat memory cũ, dữ liệu `AssistantMessage` có tool calls và `ToolResponseMessage` có thể **bị lọc ra khi `saveAll`**. Một phép thử chỉ hỏi “model có gọi tool được không?” không phát hiện tình huống **sau restart không còn tool transcript**.

Nếu cần **JDBC bền vững** mà vẫn giữ đủ tool calls/responses và ranh giới lượt, nên dùng **Session Memory** cùng `JdbcSessionRepository` ở Spring AI 2.1.0+, thay vì cố biến JDBC Chat Memory cũ thành một event store.

### Vấn đề cửa sổ ngữ cảnh

`MessageWindowChatMemory` dùng `maxMessages`, không phải số lượng **round** hoặc **token**. Trong Spring AI hiện đại, khi vượt giới hạn nó có thể **cắt theo ranh giới turn** để không giữ phần assistant/tool bị tách khỏi user message gốc.

Một turn có 2 model rounds và 3 tool calls có thể gồm nhiều hơn bốn message. Nếu `maxMessages` nhỏ hơn số message của một turn dài, toàn bộ phần không phải system message có thể bị cắt. Khi muốn lưu tool transcript, cần dự trù kích thước cửa sổ theo **turn thực tế** và ngân sách token.

## 8. Ví dụ Spring Boot: chạy tool với memory mặc định

Bài thực hành dùng một công cụ **không tạo side effect**, chỉ trả một số liệu giả lập để tập trung vào thứ tự memory advisor. Cấu hình một kho memory in-memory có thể đọc lại:

```java
package com.example.toolmemory;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ToolMemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(30)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultSystem("Bạn là trợ lý học tập. Không tự bịa số liệu.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Đoạn trên chọn **một bean** `ChatMemoryRepository` cho phòng thí nghiệm; nếu ứng dụng đã auto-configure repository khác, cần tránh hai bean không rõ nguồn. `ChatClient.Builder` thường được Spring Boot cấp khi có ChatModel starter phù hợp. Không cần tự khai báo `ToolCallingAdvisor` ở cấu hình mặc định.

Tạo một công cụ read-only:

```java
package com.example.toolmemory;

import org.springframework.ai.tool.annotation.Tool;

public class StudyProgressTools {

    @Tool(description = "Tra cứu số bài đã hoàn thành của tài khoản demo")
    public int getCompletedLessonCount() {
        return 12;
    }
}
```

Trong service:

```java
package com.example.toolmemory;

import java.util.List;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.stereotype.Service;

@Service
public class ToolMemoryLab {

    private final ChatClient chatClient;
    private final ChatMemory memory;

    public ToolMemoryLab(ChatClient chatClient, ChatMemory memory) {
        this.chatClient = chatClient;
        this.memory = memory;
    }

    public String ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()) {
            throw new IllegalArgumentException("conversationId bắt buộc");
        }
        return chatClient.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .tools(new StudyProgressTools())
                .call()
                .content();
    }

    public List<Message> inspect(String conversationId) {
        return memory.get(conversationId);
    }
}
```

Chạy hai lượt với cùng ID:

```java
String id = "lab-tool-order-001";

String answer = lab.ask(id,
        "Hãy dùng công cụ tra cứu số bài hoàn thành rồi giải thích ngắn.");

for (var message : lab.inspect(id)) {
    System.out.println(message.getMessageType());
}
```

Ở **cấu hình mặc định**, sau lượt thành công danh sách lưu thường chỉ có `USER` và `ASSISTANT`; dù mô hình đã gọi công cụ ở giữa, repository không thấy tool transcript.

**Lưu ý về kiểm thử:** LLM có quyền **chọn có gọi tool hay không**; chỉ yêu cầu bằng ngôn ngữ tự nhiên không đảm bảo chắc chắn có tool call. Khi kiểm thử tự động thứ tự lưu, hãy dùng một **ChatModel giả được lập trình trước** hoặc provider fixture cho round 1 sinh tool call và round 2 sinh final answer. Kiểm tra thêm số lần tool thực sự được thực thi, thay vì suy từ nội dung answer.

Để thử chế độ **trong loop**, chỉ thay bean `chatClient` ở cấu hình trên bằng:

```java
@Bean
ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
    var advisor = MessageChatMemoryAdvisor.builder(memory)
            .order(org.springframework.core.Ordered.HIGHEST_PRECEDENCE + 400)
            .build();
    return builder
            .defaultSystem("Bạn là trợ lý học tập. Không tự bịa số liệu.")
            .defaultAdvisors(advisor)
            .build();
}
```

**Không đăng ký hai bean `ChatClient` từ hai đoạn cấu hình này đồng thời** chỉ để thay order. Giữ nguyên `InMemoryChatMemoryRepository` để kiểm tra khả năng lưu tool messages. Khi có một model scripted sinh tool call, kết quả lưu sau turn trong chế độ trong loop sẽ có thêm các message trung gian.

## 9. Quan sát từng model round bằng custom Advisor

Để tránh log arguments hoặc tool results chứa dữ liệu cá nhân, có thể tạo advisor **chỉ log loại message và số message**. Với order `+400`, advisor này chạy **bên trong tool loop**, tức mỗi lần `ToolCallingAdvisor` gọi lại downstream sẽ có một lần quan sát.

```java
package com.example.toolmemory;

import java.util.List;
import java.util.stream.Collectors;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisor;
import org.springframework.ai.chat.client.advisor.api.StreamAdvisorChain;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.core.Ordered;

import reactor.core.publisher.Flux;

public final class ToolRoundShapeAdvisor
        implements CallAdvisor, StreamAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(ToolRoundShapeAdvisor.class);

    @Override
    public String getName() {
        return "ToolRoundShapeAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 450;
    }

    private void logShape(ChatClientRequest request) {
        List<MessageType> types = request.prompt()
                .getInstructions()
                .stream()
                .map(message -> message.getMessageType())
                .collect(Collectors.toList());
        log.info("model round: count={}, roles={}", types.size(), types);
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request, CallAdvisorChain chain) {
        logShape(request);
        return chain.nextCall(request);
    }

    @Override
    public Flux<ChatClientResponse> adviseStream(
            ChatClientRequest request, StreamAdvisorChain chain) {
        logShape(request);
        return chain.nextStream(request);
    }
}
```

Đăng ký advisor:

```java
ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build(),
                new ToolRoundShapeAdvisor())
        .build();
```

Trong chế độ ngoài loop, `ToolRoundShapeAdvisor` sẽ chạy ở từng round bên trong tool advisor, trong khi memory vẫn chỉ hoạt động một lần. Khi model thật sự thực hiện một tool call, có thể thấy:

```text
Round 1: roles=[SYSTEM, USER]
Round 2: roles=[SYSTEM, USER, ASSISTANT, TOOL]
```

Đây là **kết quả minh họa**: số/loại system messages và metadata thực tế phụ thuộc ChatModel/provider và cách request được dựng. Tín hiệu quan trọng là **số lần advisor được gọi** và sự xuất hiện của `ToolResponseMessage` khi model vào round tiếp theo. Tránh in raw `request.prompt()`, token, nội dung tool result hay arguments ở môi trường thật.

**Thứ tự với memory bên trong:** Nếu advisor quan sát ở `+450`, nó thường thấy prompt **sau** bước nạp memory ở `+400`. Khi đặt observer ở một order nằm giữa tool loop và memory, bạn thấy dữ liệu trước bước memory của từng round. Cần phân biệt rõ điểm quan sát để không kết luận sai rằng memory “không đọc” chỉ vì log được đặt trước nó.

## 10. Vòng gọi tool và dữ liệu RAG/Vector Store

RAG và memory không có cùng mục đích:

- `MessageChatMemoryAdvisor` bảo toàn **lịch sử hội thoại** theo conversation.
- `QuestionAnswerAdvisor` hoặc `RetrievalAugmentationAdvisor` truy xuất **tài liệu tri thức** từ `VectorStore`.
- `VectorStoreChatMemoryAdvisor` lưu và tìm **ký ức hội thoại theo embedding**; nó không thay thế bản ghi tool-call có cấu trúc.
- `ToolCallingAdvisor` điều phối **các hành động/tool requests**; tool result có thể đến từ API nghiệp vụ hoặc một tool truy xuất tài liệu.

Vị trí tương đối của RAG advisor cũng quan trọng. Nếu RAG nằm **ngoài tool loop**, retrieval thường xảy ra một lần trước vòng. Nếu một custom retrieval advisor nằm **bên trong loop**, nó có thể truy vấn lại mỗi round và làm tăng số lần tìm, độ trễ, input tokens và nguy cơ lặp document. Không thay đổi order chỉ vì muốn “dùng cả RAG và tool”; cần chỉ rõ ở vòng nào cần truy xuất, dùng câu hỏi nào, và có cache/dedupe theo document ID hay chưa.

```mermaid
flowchart LR
    U["Câu hỏi đã phân quyền"] --> A["Memory / Session Advisor"]
    U --> R["RAG retrieval theo ACL"]
    R --> V[("VectorStore: tài liệu / evidence")]
    A --> P["Prompt có lịch sử"]
    V --> P
    P --> T["ToolCallingAdvisor"]
    T --> M["ChatModel rounds"]
    M --> E["Tool execution có ACL"]
    E --> M
```

**Không dùng một kết quả từ tool như “nguồn lịch sử chính xác” chỉ vì assistant đã tóm tắt nó ở cuối turn.** Nếu cần kiểm toán các tác vụ đã thực hiện, lưu audit log/event log nguồn riêng với tool call ID, tool name, thời điểm và trạng thái; che/mã hóa dữ liệu nhạy cảm theo chính sách.

## 11. An toàn dữ liệu: tool context và quyền người dùng

Mô hình có thể quyết định **gọi công cụ nào**, nhưng không được tự quyết định **đang hành động thay ai**. `conversationId` là khóa bộ nhớ, không phải bằng chứng sở hữu conversation hoặc hồ sơ nghiệp vụ.

Với công cụ cần dữ liệu của người dùng thật, Spring AI hỗ trợ `ToolContext` để chuyển metadata ứng dụng **không đưa vào prompt cho model**:

```java
import java.util.Map;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.ToolContext;

public class AuthorizedProgressTools {

    private final CourseProgressService service;

    public AuthorizedProgressTools(CourseProgressService service) {
        this.service = service;
    }

    @Tool(description = "Trả số bài hoàn thành theo người dùng đã xác thực")
    public int completedLessonCount(ToolContext toolContext) {
        String tenantId = (String)
                toolContext.getContext().get("tenantId");
        String subject = (String)
                toolContext.getContext().get("subject");

        // Service phải tự kiểm tra quyền và dữ liệu theo tenant/subject.
        return service.countCompleted(tenantId, subject);
    }
}
```

Gắn tool context **trên từng request**, sau khi authentication/authorization đã thành công:

```java
String result = chatClient.prompt()
        .user("Tôi đã hoàn thành mấy bài?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, authorizedMemoryKey))
        .tools(new AuthorizedProgressTools(progressService))
        .toolContext(Map.of(
                "tenantId", authenticatedTenantId,
                "subject", authenticatedUserId))
        .call()
        .content();
```

`CourseProgressService` là abstraction của **ứng dụng**, không phải API có sẵn của Spring AI. `authenticatedTenantId`, `authenticatedUserId` và `authorizedMemoryKey` phải lấy qua server-side security và tra quyền sở hữu conversation; không dùng ID do model, prompt hoặc khách hàng tự xưng cấp. Đối với WebFlux, không giả định `ThreadLocal` của request vẫn tồn tại khi tool chạy trên thread khác.

Khi chọn lưu **đầy đủ tool transcript**, dữ liệu nhạy cảm có thể nằm trong cả request arguments và tool response. Phải giới hạn quyền truy cập repository/session, định thời hạn lưu, hỗ trợ xóa dữ liệu hợp lệ và tránh log nguyên các message đó. Việc lịch sử kỹ thuật “đầy đủ” **không tự làm nó an toàn**.

## 12. Streaming: quan sát từng vòng nhưng không đánh đồng với câu trả lời cuối

`ToolCallingAdvisor` hỗ trợ `CallAdvisor` và `StreamAdvisor`. Khi dùng:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Dùng công cụ tra cứu tiến độ và giải thích.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .tools(new StudyProgressTools())
        .stream()
        .content();
```

`.stream().content()` chủ yếu phục vụ text gửi cho giao diện. Các delta về **tool-call arguments** có thể không chứa text; nếu muốn quan sát sự kiện công cụ, dùng đường `.stream().chatResponse()` hoặc advisor/probe trong loop, kiểm tra cấu trúc message parts đúng API và phiên bản.

Với một `StreamAdvisor` bên trong loop, `chain.nextStream(request)` được gọi cho từng round. Để theo dõi completion/error/cancel, sử dụng các Reactor operators:

```java
@Override
public Flux<ChatClientResponse> adviseStream(
        ChatClientRequest request, StreamAdvisorChain chain) {
    logShape(request);
    return chain.nextStream(request)
            .doOnError(error ->
                    log.warn("Tool round stream failed: {}",
                            error.getClass().getSimpleName()))
            .doFinally(signal ->
                    log.debug("Tool round finished: {}", signal));
}
```

Đây là biến thể **thay thế** phương thức `adviseStream` trong `ToolRoundShapeAdvisor`, không thêm một phương thức trùng chữ ký. `doFinally` quan sát cả `CANCEL`, `ON_ERROR` và `ON_COMPLETE`; một round kết thúc không đồng nghĩa toàn bộ turn đã hoàn tất.

Không nên gọi `block()` trên event loop hoặc ép `Flux` thành danh sách hoàn chỉnh chỉ để log; điều đó phá lợi ích streaming. Nếu khách hàng đóng kết nối, request bị cancel hoặc provider lỗi, **không mặc định** rằng mọi ToolResponse/AssistantMessage đã được ghi và index. Phải kiểm tra repository và trạng thái tool thật.

## 13. Ngoại lệ làm thay đổi “một lượt có bao nhiêu message”

Không phải mọi vòng tool kết thúc theo nhánh “model call → tool response → model call → final”:

| Trường hợp | Đường xử lý | Ảnh hưởng đến memory cần kiểm tra |
| --- | --- | --- |
| Không cần tool | Model trả lời trực tiếp vòng đầu | Chỉ có user/assistant, ở cả hai order |
| Một tool, sau đó final | Có ít nhất hai model rounds | Trong loop có thể có tool-call/tool-result; ngoài loop chỉ final pair |
| Nhiều tool trong một round | Manager thực thi nhiều callbacks phù hợp | Kiểm tra correlation ID và số message, không mặc định một tool response/round |
| `returnDirect=true` | Tool result được trả trực tiếp, không có model round sau | Tool result có thể không được lưu bởi chỉ một memory advisor bên trong; SessionTurnAdvisor xử lý nhánh kết thúc đặc biệt |
| Tool cần người dùng xác nhận (2.1+) | Vòng dừng trước khi tool chạy, chờ quyết định | Không ghi là tool đã thực thi; cần tiếp tục qua workflow xác nhận |
| Chạm giới hạn gọi tool | Manager có thể báo lỗi hoặc tạo error response theo policy | History có thể dở dang; phải lưu/trả trạng thái chính xác |
| Tool/provider lỗi | Request thất bại hoặc có kết quả lỗi được chuyển lại model | Không tuyên bố turn đã hoàn tất nếu không có sự kiện xác nhận |
| Streaming bị hủy | Không nhận hết chunks, loop có thể bị cancel | Không giả định assistant message đã được ghép/lưu đầy đủ |

Ví dụ `returnDirect`:

```java
import org.springframework.ai.tool.annotation.Tool;

public class QuickLookupTools {
    @Tool(
            description = "Trả kết quả tra cứu demo ngay cho người gọi",
            returnDirect = true)
    public String lookupDemo() {
        return "Kết quả demo từ công cụ";
    }
}
```

Nếu model chọn công cụ này, loop có thể kết thúc với kết quả tool **mà không gọi lại model**. Vì vậy quy tắc “mọi turn đều có assistant final từ model” không đúng cho toàn bộ hệ thống có tool calling. Hãy lưu riêng **kết quả thực thi**, **trạng thái kết thúc** và **lượt đã được xác nhận hoàn tất** theo chính sách ứng dụng.

Trường hợp tác vụ có side effect như đặt lịch, thanh toán hay sửa dữ liệu cần **idempotency key** và xác nhận phù hợp; retry model/stream không được làm công cụ chạy hai lần ngoài ý muốn.

## 14. Session Memory 2.1.0+: cách tiếp cận khuyến nghị cho transcript đầy đủ

Thay vì tự đặt `MessageChatMemoryAdvisor` vào trong tool loop và chọn một `ChatMemoryRepository` hỗ trợ tool messages, Spring AI 2.1.0 cung cấp **Session Memory** với hai advisor:

| Advisor mới | Order | Trách nhiệm |
| --- | --- | --- |
| `SessionTurnAdvisor` | `HIGHEST_PRECEDENCE + 200` | Chạy **ngoài** tool loop một lần/turn, tạo session, xử lý kết thúc đặc biệt như return-direct và thực hiện compaction |
| `SessionMemoryAdvisor` | `HIGHEST_PRECEDENCE + 1000` | Chạy **trong** tool loop mỗi round, nạp active view, lưu user/tool messages và phản hồi model |

Hai advisor được dựng chung bởi `SessionAdvisors`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.session.SessionService;
import org.springframework.ai.session.advisor.SessionAdvisors;

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                SessionAdvisors.builder(sessionService).build())
        .build();

String answer = client.prompt()
        .user("Hãy dùng công cụ kiểm tra tiến độ học.")
        .advisors(SessionAdvisors.session(sessionId))
        .tools(new StudyProgressTools())
        .call()
        .content();
```

`chatModel` và `sessionService` là những dependency được ứng dụng cấu hình; `sessionId` phải được phân quyền theo chủ sở hữu. Khi có nhiều instance và cần lưu bền, dùng `JdbcSessionRepository` hoặc backend hỗ trợ tương ứng, không dùng `InMemorySessionRepository` rồi kỳ vọng sống qua restart.

Khác biệt quan trọng:

- Session ghi sự kiện vào **log**, active view được dùng để dựng prompt; việc giới hạn context/compaction không có nghĩa phải xóa transcript gốc.
- `SessionMemoryAdvisor` mặc định ở trong loop và lưu cả diễn biến tool theo cơ chế được framework điều phối.
- `SessionTurnAdvisor` xử lý cấp **turn**, bao gồm những đường kết thúc không có thêm model round (ví dụ `returnDirect`), nên không chỉ dùng một MemoryAdvisor bên trong.
- Với auto-registered tool loop, Spring AI điều phối internal history và tránh nạp trùng message của turn; ở các trường hợp tùy biến thủ công cần kiểm tra điều kiện trùng lặp và order.
- `SessionService` không tự làm ACL hoặc bảo vệ tool permissions; user/tenant vẫn cần phân quyền ở server.

**Không thể thay `JdbcChatMemoryRepository` bằng `JdbcSessionRepository` và tự động khôi phục dữ liệu cũ**: schema và ý nghĩa lưu trữ khác nhau, phải thiết kế migration.

## 15. Kiểm thử thứ tự, việc lưu và tính nhất quán

Để kết luận memory advisor thực sự nằm đúng chỗ, đừng chỉ hỏi model “Bạn có nhớ công cụ nào đã chạy không?” và tin đáp án. Hãy kiểm tra **đầu vào từng round**, **tool execution** và **dữ liệu lưu thật**.

### Quy trình kiểm thử xác định

1. Dùng `ChatModel` test có phản hồi được lập trình trước: round đầu trả tool call `getCompletedLessonCount`, round thứ hai trả assistant final.
2. Tạo `conversationId` mới, xóa hoặc reset memory đúng ID (chỉ trên dữ liệu thử).
3. Thử với advisor memory **ngoài loop**; quan sát `ToolRoundShapeAdvisor` chạy ít nhất hai round, tool được gọi đúng một lần, repository chứa cặp user/final assistant.
4. Thử cấu hình memory **trong loop** trên `InMemoryChatMemoryRepository`; kiểm tra repository có `AssistantMessage` chứa tool call và `ToolResponseMessage`, và round sau có lịch sử hợp lệ.
5. Thử JDBC Chat Memory cũ để **phát hiện rõ giới hạn lưu tool**, không suy ra nó có khả năng replay tool transcript.
6. Chuyển sang Session Memory và kiểm tra event log/active view cho cả đường thường lẫn `returnDirect`.

Mã kiểm tra shape của kho sau một lượt:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

public static List<MessageType> storedRoles(
        ChatMemory memory, String conversationId) {
    return memory.get(conversationId).stream()
            .map(Message::getMessageType)
            .toList();
}
```

Ví dụ kỳ vọng:

```text
Ngoài loop: [USER, ASSISTANT]
Trong loop: [USER, ASSISTANT, TOOL, ASSISTANT]
```

Đây là **mẫu cho một tool call được thực thi thành công** với memory window đủ lớn và backend hỗ trợ. Để xác minh assistant ở vị trí thứ hai chứa tool call thực sự, kiểm tra **structured tool-call field** trong `AssistantMessage`, thay vì chỉ nhìn `MessageType.ASSISTANT`. Để xác minh `TOOL` đúng là kết quả của call đó, kiểm tra correlation ID và dữ liệu giả đã định trước trong test. Không in arguments/kết quả thật ra log.

### Ma trận kiểm thử

| Test case | Cấu hình | Kỳ vọng |
| --- | --- | --- |
| Không có tool call | Ngoài và trong | User/assistant được lưu, không có `TOOL` |
| Một tool call | Memory ngoài loop | Chỉ cặp user/assistant cuối trong repository |
| Một tool call | Memory trong loop + InMemory | Có tool-call request và tool-response phù hợp, không lặp |
| Một tool call | Memory trong loop + JDBC Chat Memory cũ | Phát hiện thiếu tool messages sau roundtrip hoặc sau restart |
| Hai round và nhiều tool | Memory trong loop | Thứ tự assistant/tool IDs khớp, không có tool result “mồ côi” |
| `returnDirect` | Memory trong và Session Memory | Quan sát khác biệt: SessionTurnAdvisor lưu kết thúc không có model round |
| Tool cần xác nhận | Session 2.1+ | Chưa xác nhận thì tool chưa được thực thi; trạng thái chờ không bị coi là kết quả |
| Tool lỗi | Mọi cấu hình | Không ghi “đã thành công” sai thực tế |
| Streaming cancel | Mọi cấu hình | Phân biệt chunk đã gửi với message/event thực sự đã được commit |
| Hai người dùng, hai ID | Mọi cấu hình | Tuyệt đối không lẫn lịch sử giữa các chủ sở hữu |
| Hai request cùng ID | Nhiều pod | Có chính sách tuần tự hóa/version để không mất lượt hoặc ghi đảo |
| Tool arguments chứa bí mật | Memory trong loop | Chính sách che/xóa và truy cập repository được kiểm tra |

### Bài tập tự luyện

**Bài 1:** Dùng một `ChatClient` có `MessageChatMemoryAdvisor` mặc định và `ToolRoundShapeAdvisor` ở `+450`. Viết sơ đồ chính xác advisor nào chạy một lần/turn, advisor nào chạy một lần/model round.

**Bài 2:** Chuyển Memory Advisor lên `+400` trên `InMemoryChatMemoryRepository`. Kiểm tra message tool được lưu, sau đó hỏi model một câu tham chiếu tới kết quả tool cũ. Không xem câu trả lời của model là bằng chứng duy nhất; đọc danh sách message có role.

**Bài 3:** Thử `returnDirect=true`. Giải thích vì sao vòng có thể kết thúc trước khi có assistant final từ mô hình và so sánh kết quả lưu giữa Chat Memory cũ và Session Memory.

**Bài 4:** Đăng ký custom advisor ở order `+100` và `+450` để đo số lần chúng chạy khi có ba model rounds; giải thích vì sao cùng một request nhưng số lần khác nhau.

**Bài 5:** Đo token và latency khi lưu tool transcript đầy đủ so với chỉ lưu final answer; đánh giá liệu người dùng thật có cần “nhớ” JSON nội bộ hay chỉ cần một bản tóm tắt được phép.

## 16. Bảo mật, chi phí và trách nhiệm vận hành

**Bảo mật:** Bật memory trong loop đồng nghĩa có thể lưu dữ liệu tool dưới dạng message tồn tại qua nhiều lượt. Áp dụng nguyên tắc quyền tối thiểu, mã hóa dữ liệu lưu, retention, xóa theo yêu cầu và phân quyền trên `conversationId`. Không bao giờ cho tool thực thi chỉ dựa vào user instructions nằm trong memory hoặc tài liệu RAG.

**Chi phí:** Mỗi model round đều có thể mang tool definitions, lịch sử gần và những tool results dài. Với một turn có ba round, tổng input tokens không phải một lần kích thước prompt mà là **tổng tokens của từng lần gọi model**. Giới hạn số tool calls, chiều dài tool response và cấu hình context window; đo usage do provider báo. Nếu có nhiều chục tool, cân nhắc cơ chế công bố công cụ theo nhu cầu thay vì luôn gửi toàn bộ schema.

**Tính nhất quán:** `MessageWindowChatMemory` trong API cũ có thể dùng quy trình đọc–sửa–ghi snapshot. Hai request vào **cùng `conversationId`** có nguy cơ mất lượt ngay cả khi repository có transaction cho mỗi thao tác. Trong ứng dụng nhiều pod, đồng bộ hóa trong một JVM không đủ. Dùng điều phối theo conversation, version/checkpoint hoặc Session Memory với cơ chế cạnh tranh phù hợp.

**Quan sát:** Theo dõi `roundCount`, `toolCallCount`, `toolDuration`, `toolErrors`, `memoryReadLatency`, `memoryWriteErrors`, `promptTokens`, `completionTokens` và các tín hiệu cancel. Không ghi nguyên tool arguments, JWT, khóa API, thông tin tài khoản hoặc transcript có PII vào logs/traces.

## 17. Tổng kết và tài liệu tham khảo

Với **Spring AI 2.0/2.1**, thứ tự advisor là chìa khóa hiểu hành vi ghi và đọc memory khi gọi công cụ: **`MessageChatMemoryAdvisor` ở `+200` nằm ngoài `ToolCallingAdvisor` ở `+300`**, chỉ nạp lịch sử một lần và lưu cặp user/assistant cuối; nếu đặt ở `+400`, memory nằm trong loop, có thể giữ tool transcript nhưng phải dùng repository hỗ trợ và bảo đảm chỉ một cơ chế quản lý history mỗi round. Với dự án mới hoặc nhu cầu JDBC bền vững, **Session Memory 2.1.0+** cung cấp cặp advisor ngoài/trong loop phù hợp hơn cho các lượt có tool calling. Việc lưu đủ dữ liệu không thay thế phân quyền, kiểm soát chi phí hay kiểm tra tính nhất quán.

- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): vòng tool, memory nằm ngoài/trong loop, thứ tự mặc định và backend compatibility.
- [Spring AI — ToolCallingAdvisor](https://docs.spring.io/spring-ai/reference/api/tools/tool-calling-advisor.html): `ToolCallingAdvisor.DEFAULT_ORDER`, builder, internal history, hooks, streaming và giới hạn một ToolAdvisor.
- [Spring AI — Recursive Advisors](https://docs.spring.io/spring-ai/reference/api/advisors-recursive.html): cách recursive advisor gọi lại downstream chain.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `MessageChatMemoryAdvisor`, `MessageWindowChatMemory`, hạn chế lưu tool và ghi chú deprecation.
- [Spring AI — Session Memory / ChatClient Integration](https://docs.spring.io/spring-ai/reference/api/session/chat-client.html): `SessionTurnAdvisor`, `SessionMemoryAdvisor`, tool round, return-direct và event log.
- [Spring AI — Session Extension Points](https://docs.spring.io/spring-ai/reference/api/session/extending.html): thứ tự các session advisors và các điểm tích hợp.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi memory precedence từ các phiên bản trước và hướng migration.
