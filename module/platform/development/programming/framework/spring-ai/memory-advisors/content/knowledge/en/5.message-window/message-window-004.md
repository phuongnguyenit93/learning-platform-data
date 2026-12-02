# Quy tắc loại bỏ thông điệp cũ khi vượt kích thước cửa sổ

> **Chương:** Cửa sổ thông điệp  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Trọng tâm:** `MessageWindowChatMemory`, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor` và giới hạn ngữ cảnh khi dùng `ChatClient`.  
> **Phiên bản để thực hành:** Spring AI **2.0.x**; các thay đổi từ **2.1.x** được nêu riêng. Ví dụ sử dụng Java 17+ và không cần gọi mô hình AI có tính phí.

## 1. Bài toán: lịch sử dài hơn cửa sổ ngữ cảnh

Mô hình ngôn ngữ không tự nhớ những cuộc hội thoại đã diễn ra. Ứng dụng phải gửi lại những thông điệp cần thiết trong mỗi yêu cầu. Nếu mỗi lượt đều gửi **toàn bộ** lịch sử, prompt sẽ dài, tốn token, tăng chi phí và cuối cùng có thể vượt giới hạn của mô hình.

Trong Spring AI, `ChatMemory` quản lý phần lịch sử sẽ được dùng làm ngữ cảnh; `ChatMemoryRepository` đảm nhiệm lưu và truy xuất danh sách thông điệp. `MessageWindowChatMemory` là một chiến lược `ChatMemory` có giới hạn số lượng thông điệp. Khi cửa sổ đầy, nó chọn những thông điệp cũ cần loại khỏi **memory đang hoạt động** để giữ ngữ cảnh gần đây.

Ví dụ, học viên hỏi trợ lý:

1. `USER`: “Tôi học Spring AI.”
2. `ASSISTANT`: “Ta có thể bắt đầu với ChatClient.”
3. `USER`: “Memory Advisor làm gì?”
4. `ASSISTANT`: “Nó đưa lịch sử vào prompt.”
5. `USER`: “Vậy khi lịch sử quá dài thì sao?”

Không thể cứ cắt ngẫu nhiên ba message đầu hoặc chọn bốn message gần nhất mà không xét vai trò: có thể còn lời đáp nhưng mất câu hỏi tương ứng. Cơ chế cửa sổ cần giữ **mạch hội thoại có ý nghĩa** và các hướng dẫn hệ thống.

### Mục tiêu

Sau bài học, bạn có thể:

- Giải thích chính xác `maxMessages` đếm gì, mặc định bao nhiêu và khi nào xảy ra eviction (loại khỏi cửa sổ).
- Mô phỏng quy tắc giữ `SystemMessage` và loại **trọn lượt** khi vượt ngưỡng.
- Dự đoán kết quả `chatMemory.get(conversationId)` sau nhiều lần thêm message.
- Kết nối `MessageWindowChatMemory` với `ChatMemoryRepository` và `MessageChatMemoryAdvisor`.
- Đánh giá hệ quả đối với dữ liệu, quyền riêng tư, chi phí token và các request đồng thời.

## 2. Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Có lưu toàn bộ hội thoại? |
| --- | --- | --- |
| **Chat memory** | Những thông điệp được chọn để gửi lại cho mô hình trong lần gọi tiếp theo | **Không bảo đảm** |
| **Chat history** | Bản ghi đầy đủ các lượt, đủ cho hiển thị, tra cứu hoặc audit | Có, nếu ứng dụng xây dựng kho riêng |
| **Context window của model** | Giới hạn token mà model xử lý trong một yêu cầu | Không phải cơ sở lưu trữ |

`maxMessages(10)` có nghĩa là **tối đa khoảng 10 đối tượng `Message` đang được quản lý** theo quy tắc cửa sổ, không phải 10 cặp hỏi/đáp, 10.000 ký tự, 10 token hay 10 phút. Một lượt chỉ có USER và ASSISTANT thường gồm 2 message; một lượt gọi nhiều tool có thể nhiều hơn.

Sơ đồ:

```mermaid
flowchart LR
    CLIENT["Người dùng"] --> ADVISOR["MessageChatMemoryAdvisor"]
    ADVISOR --> MEMORY["MessageWindowChatMemory<br/>maxMessages = N"]
    MEMORY <--> REPO["ChatMemoryRepository"]
    ADVISOR --> MODEL["ChatClient / Model"]
    HISTORY["Kho chat history đầy đủ<br/>(thiết kế riêng)"] -.-> CLIENT
```

`ChatMemoryRepository` giữ dữ liệu memory mà `ChatMemory` quyết định đưa vào; repository **không tự quyết định chiến lược cắt**. Với `MessageWindowChatMemory`, việc loại message cũ làm thay đổi nội dung các lần `get` kế tiếp. Nếu cần khôi phục đoạn đã bị loại, không nên chỉ trông chờ vào kho memory: hãy lưu transcript đầy đủ vào cơ chế phù hợp riêng.

## 3. Các quy tắc loại thông điệp của `MessageWindowChatMemory`

Theo tài liệu Spring AI nhánh 2.0 và mô tả API:

1. **Giới hạn mặc định là 20 message.** Dùng `.maxMessages(n)` để thay đổi; `n` phải **lớn hơn 0**, nếu không builder không tạo được memory hợp lệ.
2. **Không quá giới hạn thì chưa loại:** message mới được nối vào sau những message đang giữ; thứ tự dự kiến là **cũ nhất → mới nhất**.
3. **`SystemMessage` được ưu tiên bảo toàn:** khi phải cắt, các system message hiện có không phải đối tượng bị loại vì cũ. Khi thêm một system message **mới**, các system message cũ được thay thế theo quy tắc của triển khai. Vì thế hệ thống có thể cập nhật chỉ dẫn nền mà không tiếp tục mang hướng dẫn cũ.
4. **Ưu tiên cắt theo ranh giới lượt:** một *turn* bắt đầu ở `UserMessage` và bao gồm các assistant reply cùng tool call/response tiếp theo, đến ngay trước `UserMessage` kế tiếp. Khi điểm cắt tính từ giới hạn rơi vào giữa lượt, cơ chế đẩy điểm cắt tiến tới `UserMessage` tiếp theo để tránh giữ nửa lượt.
5. **Số message còn lại có thể ít hơn `maxMessages`:** vì phải loại **cả phần còn lại của lượt cũ**, không chỉ đúng số phần tử đang vượt.
6. **Nếu một lượt quá dài:** khi `maxMessages` quá nhỏ so với một lượt có nhiều tool call, toàn bộ non-system message có thể bị loại. Hãy chọn giới hạn đủ chứa ít nhất một lượt đại diện.

Ngoại lệ quan trọng: do ưu tiên giữ `SystemMessage`, `maxMessages` **không phải cam kết cứng về số token hay kích thước prompt**. Trường hợp ứng dụng thêm rất nhiều system message bất thường cần được kiểm soát ở tầng thiết kế, thay vì dựa vào cơ chế cửa sổ.

### 3.1. Diễn giải thuật toán bằng các bước

Với danh sách message đã lưu và một nhóm message mới, có thể hiểu quy trình như sau:

```text
1. Đọc memory đang lưu theo conversationId.
2. Nếu nhóm mới có SystemMessage mới, xử lý thay thế system cũ.
3. Nối nhóm message mới vào cuối danh sách.
4. Nếu tổng số lượng <= maxMessages: giữ danh sách.
5. Nếu vượt ngưỡng:
   a. Tính số phần tử phải bớt theo giới hạn.
   b. Chỉ xét các message KHÔNG PHẢI SYSTEM để loại.
   c. Tìm điểm cắt sao cho phần non-system được giữ
      bắt đầu tại một USER mới (đầu của một turn).
   d. Xóa các non-system trước điểm cắt;
      luôn giữ các SystemMessage.
6. Lưu trạng thái cửa sổ mới vào repository.
```

Đây là **mô tả khái niệm** theo hành vi đã công bố, không phải API hay đoạn mã riêng cần tự viết lại. Trường hợp có nhiều `SystemMessage` hoặc nhiều lần gọi song song phải được kiểm tra theo phiên bản và kho lưu trữ thật.

## 4. Ví dụ 1: loại đúng số message theo ranh giới lượt

Giả sử `maxMessages = 5` và các message đến theo thứ tự:

| Vị trí | Role | Nội dung tóm tắt |
| --- | --- | --- |
| 0 | `SYSTEM` | Trả lời bằng tiếng Việt |
| 1 | `USER` | U1: Tôi học Java |
| 2 | `ASSISTANT` | A1: Tốt, bắt đầu với Java |
| 3 | `USER` | U2: Tôi học Spring AI |
| 4 | `ASSISTANT` | A2: Spring AI kết nối model |
| 5 | `USER` | U3: ChatMemory là gì? |
| 6 | `ASSISTANT` | A3: Nó giữ ngữ cảnh hội thoại |

Sau khi thêm U3 và A3, danh sách có **7 message**, vượt giới hạn **2**. Hai message non-system đầu tiên là U1 và A1, tạo thành một lượt trọn vẹn. Cửa sổ giữ lại:

```text
Trước: SYSTEM | U1 A1 | U2 A2 | U3 A3
                   ↓ loại lượt cũ nhất
Sau:   SYSTEM | U2 A2 | U3 A3   (5 message)
```

Ở ví dụ này, cắt hai phần tử đầu vừa đủ đạt `maxMessages` vừa không làm hỏng ranh giới lượt. `SYSTEM` vẫn được giữ dù xuất hiện trước cả U1.

## 5. Ví dụ 2: ranh giới lượt khiến giữ **ít hơn** giới hạn

Giữ nguyên danh sách ở ví dụ 1, nhưng đặt `maxMessages = 4`.

Nếu cắt máy móc ba message non-system đầu, kết quả sẽ là:

```text
SYSTEM | A2 | U3 | A3
```

Lúc này A2 bị giữ lại mà **không còn U2**, khiến assistant reply đứng đầu phần hội thoại còn lại. `MessageWindowChatMemory` tránh trường hợp này bằng cách đi tới **`UserMessage` tiếp theo**: loại trọn U1/A1 và U2/A2.

```text
Trước: SYSTEM | U1 A1 | U2 A2 | U3 A3  (7 message)
                      ↓ điều chỉnh điểm cắt
Sau:   SYSTEM | U3 A3                 (3 message)
```

Kết quả chỉ có **3** message, dù giới hạn là 4. Đây là hệ quả có chủ đích: **giữ lượt hoàn chỉnh quan trọng hơn lấp kín cửa sổ**.

| Giới hạn | Sau khi thêm U3/A3 | Cửa sổ được giữ | Số lượng còn lại |
| --- | --- | --- | --- |
| 7 | Không phải cắt | SYSTEM, U1, A1, U2, A2, U3, A3 | 7 |
| 5 | Loại U1/A1 | SYSTEM, U2, A2, U3, A3 | 5 |
| 4 | Loại U1/A1 và U2/A2 | SYSTEM, U3, A3 | 3 |
| 2 | Không đủ chỗ cho lượt U3/A3 cùng SYSTEM | Có thể chỉ còn SYSTEM | 1 |

> Các ví dụ giả định mỗi lượt có đúng một USER và một ASSISTANT, không chứa nhiều lời gọi tool. Với turn dài hơn, số phần tử bị loại theo ranh giới lượt có thể nhiều hơn.

## 6. Ví dụ 3: cập nhật `SystemMessage` và giới hạn rất nhỏ

`SystemMessage` mang hướng dẫn do ứng dụng quyết định, ví dụ “Trả lời bằng tiếng Việt”. Nó không được loại chỉ vì là message cũ nhất. Nếu ứng dụng cần đổi chính sách thành “Chỉ trả lời theo dữ liệu đã kiểm chứng”, nên gửi **system message mới** theo cơ chế thích hợp để thay chỉ dẫn cũ, thay vì nối một bản khác ở mỗi request.

| Sự kiện | Điều cần kỳ vọng |
| --- | --- |
| Bộ nhớ chứa SYSTEM, U1, A1 và còn chỗ | Giữ cả ba theo thứ tự |
| Thêm U2, A2 làm vượt giới hạn | Loại turn cũ theo quy tắc, giữ SYSTEM |
| Thêm system message mới | Các system message trước được thay thế theo quy tắc memory |
| Đặt `maxMessages(1)` rồi thêm SYSTEM và một lượt 2 message | Có thể chỉ còn SYSTEM, vì không thể giữ trọn lượt mà vẫn tôn trọng giới hạn |

Không nên coi một `SystemMessage` trong kho memory là bản sao bất biến của chính sách đang chạy. Khi policy thay đổi, hãy xem xét version policy, xóa/migrate context không còn hợp lệ và bảo đảm người dùng không thể tự chèn thông điệp có role SYSTEM vào memory của hệ thống.

## 7. Thực hành Java: quan sát cửa sổ ngay trong RAM

Thí nghiệm này chỉ dùng `ChatMemory` và `InMemoryChatMemoryRepository`, **không gọi LLM, không cần API key**. Đoạn mã dưới đây dùng API Spring AI 2.0.x:

```java
import java.util.List;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class WindowEvictionDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(5)
                .build();

        String conversationId = "student-7:window-demo";
        memory.add(conversationId, List.of(
                new SystemMessage("Trả lời bằng tiếng Việt."),
                new UserMessage("U1: Tôi học Java."),
                new AssistantMessage("A1: Ta bắt đầu với Java.")));

        memory.add(conversationId, List.of(
                new UserMessage("U2: Tôi học Spring AI."),
                new AssistantMessage("A2: Spring AI kết nối mô hình.")));

        memory.add(conversationId, List.of(
                new UserMessage("U3: ChatMemory là gì?"),
                new AssistantMessage("A3: Bộ nhớ ngữ cảnh hội thoại.")));

        List<Message> kept = memory.get(conversationId);
        kept.forEach(message -> System.out.println(
                message.getMessageType() + ": " + message.getText()));
    }
}
```

**Kết quả dự kiến:**

```text
SYSTEM: Trả lời bằng tiếng Việt.
USER: U2: Tôi học Spring AI.
ASSISTANT: A2: Spring AI kết nối mô hình.
USER: U3: ChatMemory là gì?
ASSISTANT: A3: Bộ nhớ ngữ cảnh hội thoại.
```

Thay `.maxMessages(5)` thành `.maxMessages(4)`, chạy lại từ đầu: kết quả dự kiến còn `SYSTEM, U3, A3` như mục 5. Thay thành `.maxMessages(20)`: toàn bộ 7 message sẽ được giữ.

### Lấy lại dữ liệu, xóa dữ liệu và phân tách hội thoại

```java
List<Message> previous = memory.get(conversationId);

// Một cuộc hội thoại mới không tự chia sẻ memory với ID cũ.
String otherId = "student-8:window-demo";
List<Message> other = memory.get(otherId);

// Xóa memory đang gắn với ID được chỉ định.
memory.clear(conversationId);
List<Message> cleared = memory.get(conversationId);
```

`get` trả về phần memory **còn lại sau khi cắt**, không phải toàn bộ bản ghi lịch sử. `clear` dùng khi cần xóa trạng thái memory của cuộc hội thoại. Với repository bền vững hoặc các hệ thống có bản sao/log riêng, việc xóa memory cần đi kèm chính sách xóa dữ liệu ở những nơi còn lưu bản ghi; không suy ra chỉ một lệnh `clear` đã xóa sạch mọi bản sao lịch sử.

## 8. Gắn vào `ChatClient` bằng `MessageChatMemoryAdvisor`

Trong ứng dụng Spring Boot, có thể tạo `ChatMemory` dùng repository đã cấu hình:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(10)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
```

Tại điểm gọi:

```java
String conversationId = "tenant42:student7:learning-thread";

String answer = chatClient.prompt()
        .user("Hãy giải thích vì sao lượt cũ bị loại khỏi memory.")
        .advisors(a -> a.param(ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

`MessageChatMemoryAdvisor` sẽ đọc memory của conversation ID được chỉ định, cung cấp context cho model và quản lý cập nhật message. **Không gọi `memory.add` thủ công để lưu lại cùng lượt** nếu advisor đã xử lý lượt đó, vì sẽ tạo message trùng, khiến eviction xảy ra sớm hơn và tốn token. Với memory advisor của nhánh này, `ChatMemory.CONVERSATION_ID` là **bắt buộc** cho từng request; thiếu có thể gây `IllegalArgumentException`.

Để quan sát chính xác cơ chế cắt mà không phụ thuộc độ dài/cách trả lời của LLM, ưu tiên thí nghiệm RAM ở mục 7. Sau đó mới kiểm tra tích hợp với model provider, các request thật và chi phí phát sinh.

## 9. Ranh giới lượt và những trường hợp dễ bị hiểu sai

### 9.1. Một lượt có nhiều thông điệp

Turn không nhất thiết chỉ là `USER → ASSISTANT`. Một lượt có thể là:

```text
USER:       Cho biết thời tiết.
ASSISTANT:  tool_call getWeather(id=call-8)
TOOL:       tool_result id=call-8
ASSISTANT:  Nhiệt độ hiện tại là ...
```

Khi phải cắt, giữ mỗi `TOOL` hoặc mỗi `ASSISTANT` cuối mà mất `USER` ở đầu có thể khiến đoạn hội thoại sai cấu trúc. Quy tắc turn-boundary tránh để cửa sổ **bắt đầu** bằng phần giữa của một lượt.

Tuy nhiên, **khả năng lưu tool message là vấn đề khác với thuật toán eviction**. Spring AI ghi nhận một số `ChatMemoryRepository` truyền thống, chẳng hạn JDBC, không lưu các assistant tool call hoặc tool response theo cách đầy đủ. `MessageChatMemoryAdvisor` truyền thống cũng không nhất thiết ghi lại toàn bộ tương tác tool trung gian. Khi cần replay chính xác các bước tool, nên đánh giá **Session Memory** và repository hỗ trợ đầy đủ tool messages, thay vì mặc định `MessageWindowChatMemory` sẽ lưu tất cả.

### 9.2. Dữ liệu bị cắt không giống một cuộc trò chuyện được tóm tắt

Eviction **loại bỏ** ngữ cảnh cũ. Nó không tự:

- Tạo bản tóm tắt lưu các sự kiện quan trọng.
- Đưa dữ liệu đã cắt vào `VectorStore`.
- Tự kiểm tra những dữ kiện nào vẫn cần nhớ.
- Cam kết vẫn nhớ tên người dùng hay quyết định cũ sau nhiều lượt.

Ví dụ, câu “Tên tôi là Mai” có thể bị loại khỏi cửa sổ sau nhiều trao đổi. Câu hỏi “Tên tôi là gì?” về sau có thể không còn đủ thông tin để trả lời, dù memory hoạt động đúng. Muốn giữ sự kiện dài hạn, cần thiết kế **summary, hồ sơ người dùng có quyền kiểm soát, hoặc memory ngữ nghĩa** theo chính sách rõ ràng.

### 9.3. Truy hồi bằng Vector Store không khôi phục thứ tự thời gian

`VectorStoreChatMemoryAdvisor` có thể tìm các đoạn lịch sử có nội dung tương tự truy vấn. Những đoạn được chọn theo **độ liên quan ngữ nghĩa**, không nhất thiết theo thứ tự cũ nhất → mới nhất. Vì vậy việc thêm vector memory không biến `MessageWindowChatMemory` thành kho chat history đầy đủ. Khi cần chứng minh một quyết định thay đổi theo thời gian, hãy tham chiếu transcript gốc có conversation ID và sequence/order rõ ràng.

## 10. Chọn kích thước cửa sổ thế nào?

Không có một `maxMessages` phù hợp cho mọi hệ thống. Giá trị phụ thuộc số message trong một lượt, chiều dài nội dung, dung lượng token của model và trải nghiệm cần giữ.

| Tình huống | Gợi ý khởi đầu để thử nghiệm | Điểm phải kiểm tra |
| --- | --- | --- |
| Chat hỏi đáp ngắn, ít tool | 10–20 message | Có đủ giữ vài lượt gần nhất không? |
| Hỏi đáp có file/ảnh hoặc câu dài | Giới hạn theo message **kèm đo token** | Một message có thể rất dài |
| Agent nhiều tool calls | Cửa sổ đủ lớn cho **ít nhất một turn điển hình** | Có bị loại toàn bộ non-system giữa chu trình tool? |
| Hỗ trợ nhiều bước, cần nhớ mục tiêu cũ | Window kết hợp cơ chế lưu sự kiện/tóm tắt | Khi mất lượt cũ, mục tiêu quan trọng còn được truy hồi hợp lệ không? |
| Yêu cầu lịch sử đầy đủ, audit | Kho chat history hoặc Session Memory phù hợp | Có đầy đủ lượt, ID, thời gian và chính sách xóa không? |

Các số 10–20 chỉ là **mức để đo thử**, không phải thông số bảo đảm an toàn cho mọi model. Chỉ tăng `maxMessages` khi có lý do từ độ chính xác ngữ cảnh; tăng quá cao sẽ khiến prompt dài và chi phí tăng.

### Ngân sách token là bài toán riêng

Đặt:

- \(W\): số message còn trong cửa sổ;
- \(t_i\): token sau khi tokenizer của provider xử lý message thứ \(i\);
- \(T_{\text{extra}}\): token từ system prompt, tool definitions, retrieved documents và template khác;
- \(T_{\text{output}}\): token dự kiến dành cho câu trả lời.

Thì cần kiểm tra một cách **ước lượng**:

\[
T_{\text{request}} \approx \sum_{i=1}^{W} t_i + T_{\text{extra}} + T_{\text{output}}
\]

Giới hạn \(W \leq \text{maxMessages}\) **không kéo theo** \(T_{\text{request}}\) nhỏ hơn giới hạn context của model. Một `UserMessage` chứa tài liệu dài có thể tiêu thụ hàng nghìn token, trong khi nhiều message ngắn có thể ít tốn hơn. Thống kê token nên lấy từ tokenizer hoặc usage của provider khi có, kèm dự phòng cho output.

## 11. Tính nhất quán và quyền riêng tư khi xóa message

### 11.1. Hai request đồng thời dùng cùng conversation ID

Một tình huống dễ xảy ra:

```text
Request A đọc: SYSTEM, U1, A1
Request B đọc: SYSTEM, U1, A1
A thêm: U2, A2  -> ghi danh sách A
B thêm: U3, A3  -> ghi danh sách B
```

Nếu cả hai xử lý cùng một snapshot và cùng ghi đè mà không có bảo vệ đồng thời, một lượt có thể bị **mất cập nhật**, dù thuật toán cắt từng lượt hoàn toàn đúng. Đừng mặc định `ConcurrentHashMap` của repository in-memory sẽ đảm bảo **toàn bộ chuỗi đọc → cắt → ghi** là một transaction bất khả phân.

Trong ứng dụng thực, hãy xác định thứ tự lượt theo conversation và dùng cơ chế thích hợp, như serialization theo conversation ID, transaction/locking, optimistic concurrency hoặc một hàng đợi sự kiện; đồng thời quản lý retry để tránh ghi lại cùng lượt. Cần đo thử với nhiều request thật, không chỉ test tuần tự.

### 11.2. Conversation ID là ranh giới bảo mật

- Conversation ID nên gắn với **tenant, người dùng đã xác thực và thread**, do backend xác định hoặc xác minh quyền truy cập.
- Không chấp nhận một ID do client cung cấp mà không kiểm tra quyền sở hữu; nếu hai người dùng cùng ID, memory có thể bị trộn hoặc lộ dữ liệu.
- Không ghi nguyên prompt hoặc thông điệp chứa thông tin cá nhân vào log vận hành nếu không cần thiết. Khi cần debug eviction, ưu tiên log số message trước/sau, loại role, mã truy vết đã ẩn danh.
- Tách **chính sách eviction** (giới hạn context) khỏi **chính sách retention** (thời hạn lưu, xóa theo yêu cầu, backup, TTL). Eviction không phải một cơ chế xóa dữ liệu cá nhân trên toàn hệ thống.
- Với `VectorStore`, dữ liệu embedding và bản ghi được lập chỉ mục cũng cần quy tắc phân quyền, giới hạn truy hồi và thời hạn lưu riêng.

### 11.3. Memory trong RAM và memory bền vững

`InMemoryChatMemoryRepository` thích hợp để học quy tắc cắt nhưng sẽ mất trạng thái khi tiến trình khởi động lại. `JdbcChatMemoryRepository` có thể giữ memory qua restart khi đã cấu hình DataSource, schema và migration phù hợp. Ở Spring AI 2.0, JDBC dùng `sequence_id` để trả message theo thứ tự **cũ nhất → mới nhất**; timestamp phục vụ thời gian hiển thị, không nên dùng thay cho thứ tự hội thoại.

Trong hệ thống nhiều instance, memory mỗi instance chỉ nằm trong RAM riêng sẽ khiến context không nhất quán. Chuyển sang repository dùng chung giải quyết phần lưu trữ, nhưng vẫn phải đánh giá vấn đề **ghi đồng thời, phân quyền, truy xuất thứ tự và xử lý lỗi**.

## 12. Kiểm thử hành vi eviction

Thực hiện kiểm thử với `InMemoryChatMemoryRepository` để dự đoán cửa sổ **không phụ thuộc LLM**. Các ca nên có:

| Ca kiểm thử | Thiết lập | Điều cần khẳng định |
| --- | --- | --- |
| Chưa vượt ngưỡng | `maxMessages=5`, thêm 5 message | Không tự loại message |
| Vượt ngưỡng đúng cặp | `maxMessages=5`, SYSTEM + ba cặp U/A | Giữ SYSTEM, U2/A2, U3/A3 |
| Cắt ngay giữa lượt | `maxMessages=4`, SYSTEM + ba cặp U/A | Giữ SYSTEM, U3/A3; không còn A2 đứng đơn lẻ |
| Cửa sổ quá nhỏ | `maxMessages=1`, SYSTEM + một cặp U/A | Có thể chỉ còn SYSTEM; không giữ nửa lượt |
| Không có system | `maxMessages=4`, ba cặp U/A | Giữ hai cặp U2/A2, U3/A3 |
| Thay đổi system | Thêm system message mới sau system cũ | System mới thay system cũ theo quy tắc |
| Tách conversation | Thêm message cho ID A, đọc ID B | ID B không nhận message của ID A |
| Xóa context | `clear(id)` sau khi đã thêm message | `get(id)` rỗng |
| Có tool trong turn | USER + ASSISTANT(tool call) + TOOL + ASSISTANT | Không giữ nửa turn nếu repository hỗ trợ các message này |
| Nhiều request đồng thời | Cùng conversation ID, nhiều lượt gần nhau | Không mất lượt hay trùng thứ tự khi đã áp dụng cơ chế đồng bộ của ứng dụng |

### Ví dụ assertion với JUnit

Sau khi chạy ví dụ ở mục 7 với `maxMessages(5)`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.List;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;

List<Message> kept = memory.get(conversationId);

assertEquals(List.of(
        MessageType.SYSTEM,
        MessageType.USER,
        MessageType.ASSISTANT,
        MessageType.USER,
        MessageType.ASSISTANT
), kept.stream().map(Message::getMessageType).toList());

assertEquals(List.of(
        "Trả lời bằng tiếng Việt.",
        "U2: Tôi học Spring AI.",
        "A2: Spring AI kết nối mô hình.",
        "U3: ChatMemory là gì?",
        "A3: Bộ nhớ ngữ cảnh hội thoại."
), kept.stream().map(Message::getText).toList());
```

Khi thực hiện test tự động thực tế, đặt các assertion **bên trong một phương thức `@Test`**, khởi tạo repository/memory mới cho từng test để tránh trạng thái bài trước ảnh hưởng bài sau. Các kiểm tra quyền truy cập và concurrency nên là test riêng ở tầng service/repository.

## 13. Bài tập áp dụng

**Tình huống:** Một trợ lý học tập dùng `MessageWindowChatMemory` với `maxMessages(6)`. Sau một thời gian, memory xuất hiện các message theo thứ tự:

```text
S    = SYSTEM "Bạn là trợ giảng."
U1   = USER   "Tôi học Java."
A1   = ASSISTANT "Hãy học kiểu dữ liệu trước."
U2   = USER   "Tôi muốn học Spring."
A2   = ASSISTANT "Ta bắt đầu từ Spring Boot."
U3   = USER   "Spring AI dùng để làm gì?"
A3   = ASSISTANT "Spring AI tích hợp AI vào ứng dụng."
U4   = USER   "ChatMemory có ý nghĩa gì?"
A4   = ASSISTANT "Nó đưa ngữ cảnh trước đó vào prompt."
```

Hãy trả lời:

1. Tổng cộng có bao nhiêu message trước eviction? Cần loại ít nhất bao nhiêu phần tử để đạt ngưỡng 6?
2. Theo quy tắc **giữ SYSTEM và chỉ bắt đầu non-system từ một USER**, những message nào được giữ? Có luôn đúng bằng 6 phần tử không?
3. Nếu giảm `maxMessages` từ 6 xuống 4 và **thêm một lượt mới** U5/A5, kết quả dự kiến là gì? Lưu ý thay đổi cấu hình không nhất thiết tự cắt dữ liệu cho đến khi có lần cập nhật memory tiếp theo.
4. Vì sao câu “Tôi học Java” có thể không được nhớ lại khi trợ lý cần ôn kiến thức cũ? Nêu hai giải pháp giữ thông tin dài hạn.
5. Giải thích vì sao nhiều worker xử lý đồng thời cùng conversation ID có thể gây thất lạc lượt và bạn sẽ kiểm chứng/cải thiện như thế nào.

**Gợi ý tự đối chiếu cho câu 1–2:** Có 9 message, vượt giới hạn 3. Loại U1/A1 mới được 2, điểm cắt tiếp theo rơi vào A2 nên phải loại thêm U2/A2. Kết quả còn **S, U3, A3, U4, A4** (5 message). Điều này thể hiện rõ vì sao cần cắt theo ranh giới lượt.

## 14. Ghi chú về phiên bản API và nguồn tra cứu

Các ví dụ của bài hướng tới **Spring AI 2.0.x**, nhánh hỗ trợ `ChatMemory`/`MessageChatMemoryAdvisor` theo cách truyền thống. Từ **Spring AI 2.1.0**, API `ChatMemory` và các advisor/repository liên quan đã được đánh dấu **deprecated**, dự kiến loại bỏ ở 3.0.0. Khi xây mới bằng 2.1.x, hãy nghiên cứu **Session Memory**: session lưu sự kiện dạng append-only, còn window/compaction xác định phần nào đi vào prompt; cách này phù hợp khi cần giữ lịch sử đầy đủ và quản lý tool events.

Nguồn chính thức:

- [Spring AI 2.0 — Chat Memory và Turn-boundary eviction](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — Chat Memory (tài liệu hiện hành)](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — ChatClient và MessageChatMemoryAdvisor](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — MessageWindowChatMemory (Javadoc)](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/memory/MessageWindowChatMemory.html)
- [Spring AI — Mã nguồn MessageWindowChatMemory, kiểm tra theo tag phiên bản](https://github.com/spring-projects/spring-ai/blob/main/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

**Điểm cần nhớ:** giới hạn `maxMessages` giảm số message đi vào ngữ cảnh, nhưng **không** tự bảo đảm ngân sách token, lịch sử đầy đủ, tính nhất quán khi nhiều request ghi cùng lúc hay quyền riêng tư. Khi vượt giới hạn, hãy kiểm tra **thứ tự, ranh giới lượt và system message** trước khi kết luận cửa sổ hoạt động sai.
