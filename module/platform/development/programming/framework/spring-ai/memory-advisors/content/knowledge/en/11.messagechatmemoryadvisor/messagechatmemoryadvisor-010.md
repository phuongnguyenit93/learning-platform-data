# Theo dõi cuộc hội thoại nhiều lượt để kiểm chứng cơ chế ghi và đọc

## 1. Bài toán và mục tiêu

Một chatbot Spring AI có thể trả lời đúng câu hỏi “Tôi đã nói mình đang học gì?” vì nhiều lý do: lịch sử hội thoại được nạp đúng, thông tin nằm ngay trong câu hỏi hiện tại, hoặc mô hình chỉ tình cờ đoán đúng. Vì thế, **đọc được một câu trả lời hợp lý chưa đủ để kết luận cơ chế ghi và đọc bộ nhớ đang hoạt động**.

Trong module **SPRING_AI_MEMORY_ADVISORS**, chương **MessageChatMemoryAdvisor**, chúng ta kiểm chứng cả hai chiều của bộ nhớ hội thoại: ứng dụng ghi lại `UserMessage`/`AssistantMessage` sau mỗi lượt, sau đó đọc các thông điệp cũ để bổ sung vào prompt ở lượt tiếp theo. Bài học hướng dẫn theo dõi ba vị trí có thể quan sát và so sánh kết quả bằng dữ liệu thực tế.

Sau khi hoàn thành, bạn có thể:

- Hiểu chính xác vai trò của `MessageChatMemoryAdvisor`, `ChatMemory`, `ChatMemoryRepository` và `conversationId`.
- Ghi lại trạng thái memory **trước và sau** mỗi lượt, kiểm tra loại message, số lượng, thứ tự và nội dung thử nghiệm.
- Dùng một advisor quan sát **prompt sau khi được nạp lịch sử** để xác minh bước đọc thực sự diễn ra.
- Thử ít nhất ba lượt cùng ID, hai ID độc lập, vượt cửa sổ, xóa rồi gọi lại, và các tình huống gây lỗi.
- Phân biệt giới hạn số message với token, cách lưu kết quả tool calling, xử lý streaming và cạnh tranh ghi.
- Áp dụng phân quyền, retention và quan sát chi phí khi chuyển từ bài thực hành sang production.

**Phạm vi phiên bản:** Mã ví dụ tập trung vào Spring AI **1.1.x/2.0.x** dùng `ChatMemory` và `MessageChatMemoryAdvisor`. Từ Spring AI **2.1.0**, những API này cùng các repository tương ứng được đánh dấu *deprecated*, dự kiến loại bỏ trong 3.0.0; Spring AI đề xuất **Session Memory** cho dự án mới. Cách xây dựng bằng chứng ghi/đọc vẫn có giá trị, nhưng lớp và phương thức kiểm tra cần đổi theo API phiên bản mới.

## 2. Những thành phần tham gia một lượt hội thoại

| Thành phần | Nhiệm vụ | Điểm có thể kiểm chứng |
| --- | --- | --- |
| `ChatClient` | Tạo prompt và gọi `ChatModel` | Mỗi `.prompt()` gửi một yêu cầu mới với tham số riêng. |
| `MessageChatMemoryAdvisor` | Lấy lịch sử và thêm các message có role vào prompt; sau phản hồi ghi lượt trao đổi | Quan sát prompt sau advisor và nội dung memory sau lượt gọi. |
| `ChatMemory` | Giao diện `add(id, ...)`, `get(id)`, `clear(id)` | Đọc trạng thái ngay trước/sau một lượt theo ID. |
| `MessageWindowChatMemory` | Giữ cửa sổ message gần đây và áp dụng quy tắc cắt lượt | So sánh danh sách trước/sau khi vượt `maxMessages`. |
| `ChatMemoryRepository` | Lưu và khôi phục danh sách thông điệp | `findByConversationId(id)` trả snapshot được lưu. |
| `conversationId` | Khóa định tuyến một chuỗi hội thoại | Cùng ID đọc được lịch sử; ID khác không được tự đọc lẫn. |

Luồng cơ bản của một request thành công:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant L as ChatModel
    U->>C: Hỏi câu tiếp theo + conversationId
    C->>A: Prompt hiện tại và ID
    A->>M: get(conversationId)
    M->>R: findByConversationId(id)
    R-->>M: Các message cũ
    M-->>A: Lịch sử thuộc ID
    A->>L: Prompt gồm lịch sử + câu hỏi mới
    L-->>A: Assistant response
    A->>M: add(id, các message của lượt)
    M->>R: saveAll(id, snapshot đã xử lý)
    A-->>C: Trả response
    C-->>U: Nội dung trả lời
```

Sơ đồ mô tả thứ tự logic, không phải biểu diễn chính xác từng lời gọi phương thức nội bộ ở mọi bản Spring AI. Đặc biệt, với streaming việc ghi có thể diễn ra khi đã tổng hợp phản hồi; khi request lỗi hoặc bị hủy, không mặc nhiên coi việc ghi đã thành công.

**Phân biệt hai chữ “đọc”:** `chatMemory.get(id)` cho biết kho nhớ trả gì, còn lời gọi mô hình chỉ chắc chắn **đã nhận lịch sử** khi bạn quan sát được prompt sau advisor hoặc kiểm tra hành vi qua một phép thử kiểm soát. Cả hai bằng chứng đều cần thiết.

## 3. Chuẩn bị dự án và cấu hình cố định

Giả sử bạn đã có một dự án Spring Boot và phiên bản Spring AI tương thích được quản lý bằng Spring AI BOM. Với ví dụ dùng OpenAI, phần dependency Gradle cần có:

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-starter-model-openai'
}
```

Trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Đặt `OPENAI_API_KEY` trong biến môi trường/secret manager. Không ghi khóa thực trong Git, log, hay nội dung hội thoại dùng làm dữ liệu thử. Nếu đã sử dụng nhà cung cấp mô hình khác thì giữ starter và cấu hình nhà cung cấp đó; cơ chế `MessageChatMemoryAdvisor` không phụ thuộc riêng OpenAI.

Tạo `MemoryLabConfiguration.java` trong package được Spring Boot quét:

```java
package com.example.memorylab;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MemoryLabConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(6)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
        return builder
                .defaultSystem(
                        "Bạn là trợ lý học Spring AI. Trả lời ngắn, "
                                + "chỉ dùng thông tin có bằng chứng.")
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Ở cấu hình này, `ChatMemoryRepository` và `ChatMemory` là **bean dùng chung trong một JVM**. Repository in-memory được khai báo tường minh cho mục đích học; nếu Spring AI đã tự cấu hình repository đúng nhu cầu, bạn không cần khai báo bean tương tự lần nữa. `maxMessages(6)` giới hạn số đối tượng message được giữ cho một ID, **không giới hạn sáu lượt và không phải sáu token**.

Chỉ khai báo `ChatMemory` vẫn chưa làm `ChatClient` nhớ thông tin. Điểm kết nối cần thiết là:

```java
.defaultAdvisors(
    MessageChatMemoryAdvisor.builder(chatMemory).build()
)
```

Advisor sẽ dùng đúng `ChatMemory` được truyền vào. Nếu ứng dụng có nhiều bean `ChatMemory` hoặc nhiều `ChatClient`, hãy xác nhận dependency injection không vô tình dùng một kho khác với kho bạn đang kiểm tra.

## 4. Đo trước và sau từng lượt bằng `ChatMemory`

Ta cần một lớp không dựa vào câu trả lời “có vẻ nhớ đúng” để quyết định bộ nhớ có hoạt động hay không. Lớp `MemoryLab` dưới đây đọc danh sách message trước lời gọi, gọi model qua cùng `ChatClient`, rồi đọc `ChatMemory` và `ChatMemoryRepository` sau khi có kết quả.

```java
package com.example.memorylab;

import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.stereotype.Service;

@Service
public class MemoryLab {

    private final ChatClient client;
    private final ChatMemory memory;
    private final ChatMemoryRepository repository;

    public MemoryLab(ChatClient client, ChatMemory memory,
            ChatMemoryRepository repository) {
        this.client = client;
        this.memory = memory;
        this.repository = repository;
    }

    public record TurnSnapshot(
            String answer,
            List<MessageType> beforeRoles,
            List<MessageType> afterRoles,
            List<MessageType> storedRoles) {}

    private static List<MessageType> roles(List<Message> messages) {
        return messages.stream().map(Message::getMessageType).toList();
    }

    public TurnSnapshot ask(String conversationId, String question) {
        if (conversationId == null || conversationId.isBlank()
                || question == null || question.isBlank()) {
            throw new IllegalArgumentException(
                    "conversationId và question là bắt buộc");
        }

        // B1: đọc ngữ cảnh đã lưu TRƯỚC lượt hiện tại.
        List<MessageType> before = roles(memory.get(conversationId));

        // B2: để advisor tự lấy lịch sử, gọi model, ghi lại lượt.
        String answer = client.prompt()
                .user(question)
                .advisors(a -> a.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();

        // B3: đọc lại trạng thái sau khi lời gọi hoàn tất.
        List<MessageType> after = roles(memory.get(conversationId));
        List<MessageType> raw = roles(
                repository.findByConversationId(conversationId));

        return new TurnSnapshot(answer, before, after, raw);
    }

    public List<Message> inspect(String conversationId) {
        return memory.get(conversationId);
    }

    public void reset(String conversationId) {
        memory.clear(conversationId);
    }
}
```

Điểm cần đọc trong ví dụ:

- `beforeRoles` là thứ ứng dụng **có thể khôi phục trước khi model sinh câu trả lời**. Ở lượt đầu với ID mới, danh sách phải rỗng.
- `afterRoles` là kết quả khi advisor đã hoàn tất một lời gọi bình thường. Với lượt text cơ bản, thường thêm một `USER` và một `ASSISTANT`, có tính đến giới hạn cửa sổ.
- `storedRoles` là snapshot thực tế của repository. Với `MessageWindowChatMemory` dùng repository nói trên, sau khi kết thúc lượt, danh sách này nhìn chung khớp `afterRoles`.
- `answer` dùng cho người học quan sát chất lượng trả lời, **không phải** bằng chứng duy nhất của thao tác đọc/ghi.

Phần ví dụ dùng **lời gọi đồng bộ `.call()`**, không có tool calling, không sử dụng nhiều request đồng thời vào cùng ID và giả định provider trả phản hồi bình thường. Khi có exception, phương thức không trả `TurnSnapshot`; hãy bắt lỗi tại lớp gọi và kiểm tra kho theo trạng thái thực tế, không suy luận rằng thao tác ghi đã xong.

Để xem các thông điệp trong **môi trường thử nghiệm không có dữ liệu nhạy cảm**:

```java
for (Message message : memoryLab.inspect("lab-conversation-a")) {
    System.out.println(
            message.getMessageType() + " | " + message.getText());
}
```

Ở production, nên chỉ ghi loại message, số lượng và thời gian truy xuất. Không xuất nguyên prompt, message hoặc tool result chứa dữ liệu khách hàng vào log.

## 5. Kịch bản ba lượt có thể lặp lại

Hãy dùng một conversation ID thử nghiệm duy nhất, ví dụ `lab-conversation-a`. Thực hiện **tuần tự**, mỗi lần đợi request trước hoàn tất.

```java
String id = "lab-conversation-a";
memoryLab.reset(id);

var first = memoryLab.ask(
        id, "Mã màu thử nghiệm của tôi là BLUE-77.");
var second = memoryLab.ask(
        id, "Hãy nhắc lại mã màu thử nghiệm tôi đã nêu.");
var third = memoryLab.ask(
        id, "Tôi vừa hỏi bạn điều gì ở lượt trước?");

System.out.println(first.beforeRoles());
System.out.println(first.afterRoles());
System.out.println(second.beforeRoles());
System.out.println(second.afterRoles());
System.out.println(third.beforeRoles());
System.out.println(third.afterRoles());
```

Với memory in-memory mới, `maxMessages(6)`, các lượt trao đổi text thông thường và không có message công cụ, kết quả có thể quan sát:

| Mốc | `beforeRoles` | `afterRoles` | Ý nghĩa |
| --- | --- | --- | --- |
| Lượt 1 | `[]` | `[USER, ASSISTANT]` | Advisor lưu cặp trao đổi đầu. |
| Lượt 2 | `[USER, ASSISTANT]` | `[USER, ASSISTANT, USER, ASSISTANT]` | Có thể đọc lại lượt 1, rồi lưu lượt 2. |
| Lượt 3 | `[USER, ASSISTANT, USER, ASSISTANT]` | `[USER, ASSISTANT, USER, ASSISTANT, USER, ASSISTANT]` | Cửa sổ đang chứa tối đa sáu message. |

Đây là **kỳ vọng cho kịch bản tối giản**, không phải quy luật cho mọi prompt hoặc mọi phiên bản. System messages, các lượt dùng công cụ, filtering hoặc cơ chế window có thể thay đổi số message. `ChatClient.defaultSystem(...)` không mặc nhiên đồng nghĩa với một `SYSTEM` mới được ghi vào memory sau mỗi lượt; hãy quan sát `memory.get(id)` thay vì cộng thêm system message theo giả định.

Mã `BLUE-77` chỉ là marker giả dùng để tránh ghi dữ liệu cá nhân. Việc mô hình trả lời đúng marker ở lượt hai là **tín hiệu hữu ích**, nhưng bằng chứng đáng tin hơn là:

1. Sau lượt một, `repository.findByConversationId(id)` thực sự chứa `UserMessage` với marker.
2. Trước lượt hai, `ChatMemory.get(id)` khôi phục `UserMessage` đó.
3. Prompt sau memory advisor của lượt hai có lịch sử đã được gắn vào **trước khi** gửi model.

Mục 6 chỉ cách quan sát điểm thứ ba.

## 6. Kiểm chứng bước đọc thực sự đi vào prompt

Đọc `memory.get(id)` trước lời gọi chỉ chứng minh repository **có thể đọc** lịch sử. Để kiểm tra advisor có thực sự **đưa lịch sử vào prompt của model**, ta tạo một `CallAdvisor` quan sát nằm **sau `MessageChatMemoryAdvisor`** trong chuỗi request.

Trong Spring AI 2.0, thứ tự mặc định của `MessageChatMemoryAdvisor` là `Ordered.HIGHEST_PRECEDENCE + 200`; `ToolCallingAdvisor` mặc định là `+ 300`. Đặt advisor quan sát tại `+ 250` sẽ giúp nó thấy prompt sau bước memory trước khi tới model. `getOrder()` nhỏ hơn chạy trước ở chiều request.

```java
package com.example.memorylab;

import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.ai.chat.client.ChatClientRequest;
import org.springframework.ai.chat.client.ChatClientResponse;
import org.springframework.ai.chat.client.advisor.api.CallAdvisor;
import org.springframework.ai.chat.client.advisor.api.CallAdvisorChain;
import org.springframework.ai.chat.messages.MessageType;
import org.springframework.core.Ordered;

public final class PromptShapeAdvisor implements CallAdvisor {

    private static final Logger log =
            LoggerFactory.getLogger(PromptShapeAdvisor.class);

    @Override
    public String getName() {
        return "PromptShapeAdvisor";
    }

    @Override
    public int getOrder() {
        return Ordered.HIGHEST_PRECEDENCE + 250;
    }

    @Override
    public ChatClientResponse adviseCall(
            ChatClientRequest request,
            CallAdvisorChain chain) {

        List<MessageType> roles = request.prompt().getInstructions()
                .stream()
                .map(message -> message.getMessageType())
                .toList();

        // Quan sát cấu trúc, không ghi nội dung hay conversationId thô.
        log.info("Prompt roles ngay trước model: {}", roles);

        return chain.nextCall(request);
    }
}
```

Trong lớp cấu hình mục 3, bổ sung advisor quan sát **sau khi khai báo memory advisor**:

```java
@Bean
ChatClient chatClient(ChatClient.Builder builder, ChatMemory chatMemory) {
    return builder
            .defaultSystem("Bạn là trợ lý học Spring AI.")
            .defaultAdvisors(
                    MessageChatMemoryAdvisor.builder(chatMemory).build(),
                    new PromptShapeAdvisor())
            .build();
}
```

**Cấu hình trên thay thế bean `chatClient` ở mục 3**, không tạo thêm một bean thứ hai. Framework sắp xếp theo `getOrder()`, không nên dựa riêng vào vị trí các đối số `defaultAdvisors(...)`.

Với lượt thứ nhất, log prompt thường gồm system instruction và user message hiện tại. Ở lượt thứ hai, prompt được quan sát sau memory advisor sẽ có thêm role `USER` và `ASSISTANT` từ lượt trước cùng yêu cầu hiện tại. Đây là kiểm tra trực tiếp rằng advisor đã nạp **lịch sử có role** vào prompt, thay vì chỉ kiểm tra model đoán đúng câu trả lời.

**Chú ý khả năng quan sát:** `PromptShapeAdvisor` log danh sách role, không log text. Trong môi trường lab cô lập, có thể so sánh thêm marker thử nghiệm `BLUE-77` trong `request.prompt().getInstructions()` bằng assertion của test. Không đưa mã kiểm tra nội dung này vào log của production hoặc dùng dữ liệu thật. Nếu framework thay đổi default order ở phiên bản khác, phải kiểm tra lại thứ tự thực tế trước khi kết luận advisor quan sát đã đứng đúng vị trí.

## 7. Cùng ID, ID khác và việc xóa lịch sử

Đây là ba phép thử bắt buộc để chứng minh **cách ly hội thoại**.

### 7.1. Dùng lại ID trong hai request

```java
memoryLab.reset("lab-alice");

memoryLab.ask("lab-alice", "Tên giả trong bài thử của tôi là Alice.");
var next = memoryLab.ask("lab-alice", "Tên giả của tôi là gì?");
```

Trước lượt hai, `beforeRoles` phải chứa lượt một; prompt sau memory advisor cũng phải có lịch sử này. Đây là điều kiện cần để model có cơ sở trả lời “Alice”.

### 7.2. Đổi sang ID chưa sử dụng

```java
memoryLab.reset("lab-bob");

var bob = memoryLab.ask(
        "lab-bob", "Tên giả của tôi là gì?");

System.out.println(bob.beforeRoles()); // []
```

Với một repository chung nhưng ID độc lập, `lab-bob` không được lấy lịch sử `lab-alice`. Câu trả lời model có thể là “Tôi chưa biết” hoặc diễn đạt khác; điều cần kiểm chứng là **danh sách lưu trữ/đầu vào prompt không chứa thông điệp của Alice**.

### 7.3. Reset đúng một cuộc hội thoại

```java
memoryLab.reset("lab-alice");

System.out.println(memoryLab.inspect("lab-alice").size()); // 0
System.out.println(memoryLab.inspect("lab-bob").size());   // vẫn có lượt của Bob
```

`chatMemory.clear(id)` xóa ngữ cảnh của một ID trong repository đang dùng. Nó không phải cơ chế xóa toàn bộ dữ liệu người dùng khỏi log, vector store, sao lưu hoặc hệ thống ngoài. Khi ứng dụng thật có chức năng reset/xóa, phải xác thực quyền sở hữu trước khi cho phép gọi `clear`.

### 7.4. Thiếu `conversationId` hoặc dùng ID cố định

Đoạn gọi không truyền tham số memory:

```java
chatClient.prompt()
        .user("Bạn còn nhớ tôi không?")
        .call()
        .content();
```

Với `MessageChatMemoryAdvisor` của Spring AI hiện đại, đây là lỗi cấu hình: `ChatMemory.CONVERSATION_ID` **bắt buộc** và không có ID mặc định. Runtime có thể ném `IllegalArgumentException`. Dùng `.advisors(a -> a.param(ChatMemory.CONVERSATION_ID, "default"))` để tránh lỗi chỉ làm **gộp** lịch sử mọi người nếu cùng chia sẻ chuỗi `default`; đó không phải cách sửa an toàn.

## 8. Kiểm chứng cửa sổ thông điệp và giới hạn lưu trữ

Ta đang dùng `maxMessages(6)`. Sau ba lượt text, `ChatMemory` thường có sáu message. Nếu hỏi lượt thứ tư, bộ nhớ vượt giới hạn và cần loại các message cũ. Với cơ chế window của Spring AI có bảo toàn ranh giới lượt, lượt cũ nhất có thể bị loại **theo cặp**.

```java
var fourth = memoryLab.ask(
        "lab-conversation-a",
        "Hãy giải thích thêm về cách phân biệt memory và repository.");

System.out.println(fourth.beforeRoles()); // thường 6 message
System.out.println(fourth.afterRoles());  // tối đa 6 message
```

Với chuỗi bốn lượt, mỗi lượt chỉ có một user message và một assistant message, kỳ vọng sau lượt thứ tư là ba lượt gần nhất (lượt 2, 3, 4). Để **chứng minh** lượt một đã bị loại, hãy xem text/marker giả của các `Message` bằng `memoryLab.inspect(id)` trong môi trường lab và đối chiếu với `repository.findByConversationId(id)`. Không đoán chỉ bằng số lượng.

Các điểm phải phân biệt:

- `maxMessages` đếm **message**, không phải token hoặc số lượt. Một lời nhắn chứa 20.000 ký tự vẫn chỉ là một message nhưng có thể rất tốn token.
- `MessageWindowChatMemory` có quy tắc giữ `SystemMessage` và xử lý việc thay system message cũ; một danh sách có system message có thể bị cắt khác kịch bản chỉ có user/assistant.
- Repository nhận snapshot của cửa sổ. Nếu các lượt cũ đã bị `MessageWindowChatMemory` loại, đọc lại trực tiếp repository cũng **không nhất thiết** tìm thấy các lượt đó.
- Không dùng `ChatMemory` làm bản ghi kiểm toán đầy đủ. Nếu sản phẩm cần lịch sử lâu dài, phải lưu song song transcript/event log thích hợp hoặc dùng Session Memory có log sự kiện.

Trong nhánh Spring AI có thuật toán cắt theo lượt hoàn chỉnh, một lượt chứa nhiều tool messages có thể làm danh sách còn **ít hơn** `maxMessages`. Với bản 1.x/2.0.x cụ thể, cần xác nhận cách cắt lượt trong Javadoc/source đúng phiên bản. Không suy ra số lượng chính xác từ ví dụ đơn giản rồi áp dụng cho mọi cấu trúc message.

## 9. Chỉ ghi repository hay thực sự có memory advisor?

Làm thêm một đối chứng: giữ nguyên `ChatMemory` nhưng tạo một `ChatClient` **không đăng ký advisor** và gọi model với cùng user question.

```java
// Ví dụ đối chứng: dùng ChatModel đã được Spring Boot inject.
ChatClient withoutMemoryAdvisor = ChatClient.builder(chatModel).build();

String answer = withoutMemoryAdvisor.prompt()
        .user("Mã màu tôi đã nói ở lượt trước là gì?")
        .call()
        .content();
```

`ChatMemory` và repository vẫn có thể chứa lịch sử từ những lời gọi trước, nhưng `withoutMemoryAdvisor` **không tự lấy lịch sử đó**. Prompt gửi model trong lời gọi đối chứng chỉ có nội dung do chính lời gọi này cấu hình. Nếu cần một test thật chặt, so sánh prompt của hai client bằng một advisor quan sát hoặc mock model, thay vì chỉ so sánh text câu trả lời.

Một lỗi khác là **vừa gắn `MessageChatMemoryAdvisor` vừa tự `chatMemory.add(...)` cho mỗi request**. Khi advisor cũng tự lưu cùng lượt, lịch sử có thể bị trùng message. Chọn rõ một cơ chế quản lý memory: dùng advisor cho `ChatClient`, hoặc tự quản lý hoàn toàn khi gọi `ChatModel` trực tiếp.

### Dùng `ChatModel` trực tiếp thì cần thao tác thủ công

```java
ChatMemory memory = MessageWindowChatMemory.builder().build();
String id = "manual-001";

memory.add(id, new UserMessage("Mã màu là BLUE-77."));
ChatResponse first = chatModel.call(new Prompt(memory.get(id)));
memory.add(id, first.getResult().getOutput());

memory.add(id, new UserMessage("Mã màu của tôi là gì?"));
ChatResponse second = chatModel.call(new Prompt(memory.get(id)));
memory.add(id, second.getResult().getOutput());
```

Mã trên minh họa trách nhiệm mà advisor đảm nhận giúp lập trình viên; ví dụ giả định model trả kết quả hợp lệ. Khi dùng `ChatClient` có memory advisor, không cần lặp lại các thao tác `add` này.

## 10. Streaming và việc kiểm tra sau khi kết thúc

Với `.stream()`, ứng dụng nhận từng mảnh kết quả qua `Flux` và có thể dùng cùng memory advisor:

```java
Flux<String> chunks = chatClient.prompt()
        .user("Hãy giải thích ba cách lưu lịch sử hội thoại.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .stream()
        .content();
```

**Tạo `Flux` chưa đồng nghĩa với đã gửi request và ghi history.** Luồng cần được subscribe và xử lý. Đối với bài lab, chờ consumer nhận hết luồng rồi kiểm tra `chatMemory.get(id)`. Nếu client đóng kết nối, provider timeout hoặc stream báo lỗi, không mặc nhiên coi lượt đó đã được ghi đầy đủ.

Trong ứng dụng WebFlux, có thể dùng `doOnComplete`, `doOnError`, `doFinally` để **quan sát** trạng thái luồng, nhưng thứ tự side effect của advisor và các operator sau nó cần được kiểm tra thực tế. Đặc biệt, `doFinally` có thể chạy với tín hiệu `CANCEL`, và khi hủy sớm số message lưu được có thể khác luồng hoàn tất.

Không gọi `.block()` hoặc `.collectList().block()` trên event loop production chỉ để “đợi ghi nhớ”; điều đó có thể cản streaming và tăng độ trễ. Khi cần đo phản hồi đã ghép, Spring AI cung cấp `ChatClientMessageAggregator` hoặc phương án quan sát tương đương đúng phiên bản.

## 11. Tool calling: các message nào sẽ xuất hiện?

Trong Spring AI 2.0, `ToolCallingAdvisor` điều khiển vòng lặp model → gọi công cụ → model. Thứ tự mặc định là:

```text
MessageChatMemoryAdvisor: HIGHEST_PRECEDENCE + 200
ToolCallingAdvisor:       HIGHEST_PRECEDENCE + 300
```

Vì số order nhỏ hơn chạy trước, memory advisor **nằm ngoài** vòng tool. Nó thường lấy lịch sử một lần trước vòng tool và chỉ ghi `UserMessage` cùng **`AssistantMessage` cuối cùng** sau vòng đó. Nó không mặc nhiên thấy hoặc ghi `AssistantMessage` yêu cầu tool và `ToolResponseMessage` trung gian. Đây là hành vi bình thường, không phải chứng cứ repository bị lỗi.

Khi kiểm tra, có thể thu được:

| Thành phần | Xuất hiện trong lịch sử theo cấu hình mặc định? | Giải thích |
| --- | --- | --- |
| User hỏi về đơn hàng | Thường **có** | Đây là user message đầu lượt. |
| Assistant tạo tool call | Thường **không** | Nằm trong vòng tool ở phía trong memory advisor. |
| Tool trả JSON kết quả | Thường **không** | Memory advisor bên ngoài không quan sát message trung gian. |
| Assistant diễn đạt kết quả cuối | Thường **có** | Đây là phản hồi mà advisor nhận được sau vòng tool. |

Nếu cần lưu đầy đủ transcript công cụ trên nhánh 2.0.x, phải cân nhắc thứ tự advisor **bên trong** `ToolCallingAdvisor` và chọn backend có khả năng lưu những loại message đó (ví dụ InMemory, Redis hoặc Neo4j ở các bản hỗ trợ). JDBC/Cassandra/MongoDB Chat Memory API cũ có giới hạn riêng với tool messages. Với dự án mới, Session Memory 2.1.0+ được thiết kế để lưu chuỗi sự kiện công cụ và dùng window theo lượt tốt hơn.

Trong bài lab này, trước hết hãy kiểm chứng chuỗi hội thoại chỉ có **USER/ASSISTANT text**. Sau đó mới mở rộng sang tool calling để tránh trộn hai nguyên nhân: advisor không nhìn thấy message và repository không lưu được message.

## 12. Nhiều người dùng, nhiều instance và cập nhật cạnh tranh

Một `ChatClient` bean có thể dùng chung cho nhiều người dùng, miễn là từng `.prompt()` có dữ liệu riêng và advisor nhận đúng `conversationId`. Nhưng `conversationId` chỉ là **khóa bộ nhớ**, không phải chứng nhận quyền sở hữu.

- **Ràng buộc user/tenant:** Tạo conversation ID trên server hoặc kiểm tra rằng ID công khai được chọn thuộc người dùng đã xác thực. Dùng một memory key nội bộ đã kiểm tra quyền trước khi chuyển vào advisor.
- **Không dùng ID hằng toàn hệ thống:** Nếu mọi người dùng chung `"default"`, lịch sử sẽ trộn nhau dù `ChatClient` và repository vận hành đúng chức năng kỹ thuật.
- **Không dùng field mutable trong singleton:** `currentConversationId` lưu trong một `@Service` singleton có thể bị request khác ghi đè; truyền ID bằng biến cục bộ vào request spec.
- **Nhiều instance:** `InMemoryChatMemoryRepository` của mỗi JVM lưu dữ liệu riêng, mất khi restart. Muốn nhiều pod đọc cùng lịch sử cần backend chia sẻ như JDBC phù hợp với yêu cầu triển khai.
- **Hai lượt đồng thời cùng ID:** `MessageWindowChatMemory` có thể đọc snapshot cũ, thêm message, rồi `saveAll`. Hai request có thể ghi đè các cập nhật của nhau. Một database chung không tự biến toàn bộ chuỗi đọc–sửa–ghi thành transaction duy nhất; cần điều phối theo conversation hoặc cơ chế kiểm soát phiên bản.

Ví dụ race:

```text
T0: memory [U1, A1]
T1: Request R2 đọc [U1, A1]
T2: Request R3 đọc [U1, A1]
T3: R2 ghi [U1, A1, U2, A2]
T4: R3 ghi [U1, A1, U3, A3]
=> có thể mất lượt R2 dù R2 đã trả thành công.
```

Khi viết bài kiểm thử, hãy gửi hai request đồng thời vào **hai ID khác nhau** để chứng minh không lẫn ngữ cảnh, rồi thử hai request trên **cùng một ID** để phát hiện race. Hai kịch bản kiểm tra hai đặc tính khác nhau.

## 13. Bộ nhớ ngữ nghĩa, chi phí và quyền riêng tư

`MessageChatMemoryAdvisor` khôi phục lịch sử dưới dạng **danh sách message có role**; `VectorStoreChatMemoryAdvisor` khôi phục các đoạn liên quan theo **độ tương đồng ngữ nghĩa** và bổ sung chúng vào text chỉ dẫn của prompt. Hai cơ chế có thể kết hợp nhưng không nên coi kết quả vector search là transcript chính xác, đầy đủ hoặc đã được phân quyền sẵn.

| Khía cạnh | Kiểm tra với `MessageChatMemoryAdvisor` | Khi bổ sung Vector Store |
| --- | --- | --- |
| Dữ liệu khôi phục | Message theo `conversationId`, có role và thứ tự | Các đoạn tương tự theo embedding, có thể ở nhiều thời điểm. |
| Bằng chứng đọc | `chatMemory.get(id)` + prompt sau advisor | Dữ liệu/metadata của kết quả retrieval, bộ lọc ACL và prompt sau retrieval advisor. |
| Bằng chứng ghi | `repository.findByConversationId(id)` sau lượt | Kiểm tra document/chunk có thực sự được ghi vào vector index. |
| Quản lý dung lượng | `maxMessages` và lưu trữ backend | Số đoạn, kích thước chunk, token và thời hạn lưu. |
| Rủi ro | Lẫn ID, mất lượt khi cạnh tranh | Lộ dữ liệu giữa tenant, kết quả gần đúng, thông tin cũ không còn chính xác. |

**Chi phí:** Khi advisor nạp lại lịch sử, model nhận nhiều token hơn. `maxMessages(6)` không bảo đảm prompt có tối đa một lượng token cố định; một message chứa code dài hoặc JSON lớn vẫn có thể tốn hàng nghìn token. Theo dõi `ChatResponse.getMetadata().getUsage()` khi provider hỗ trợ, cùng số message và độ dài context.

**Quyền riêng tư:** Nội dung lịch sử có thể chứa dữ liệu cá nhân, thông tin doanh nghiệp và kết quả công cụ nhạy cảm. Chỉ log role/count cho mục đích vận hành; dùng marker giả nếu cần thử so khớp text. Kiểm tra ACL khi đọc/ghi/xóa conversation, áp dụng retention và bảo vệ cả dữ liệu ở repository, vector index, backup và các hệ thống phụ.

**Độ tin cậy:** Nếu một câu trả lời phụ thuộc vào thông tin nghiệp vụ như trạng thái đơn hàng hoặc số dư tài khoản, lấy dữ liệu từ hệ thống nguồn có quyền truy cập phù hợp. Một câu mà model “nhớ” từ lịch sử có thể lỗi thời, không đầy đủ hoặc bị ảnh hưởng bởi prompt injection.

## 14. Ma trận kiểm chứng đề xuất

| Phép thử | Thao tác | Bằng chứng mong đợi |
| --- | --- | --- |
| Lượt đầu | Dùng ID mới, gửi một câu | Trước: rỗng. Sau: có user/assistant. |
| Lượt hai cùng ID | Hỏi lại marker `BLUE-77` | Trước: đã có lượt một; prompt sau memory có các message lịch sử; sau: thêm lượt hai. |
| Lượt ba cùng ID | Hỏi câu phụ thuộc ngữ cảnh trước | Lịch sử được nạp theo đúng thứ tự; sau lượt có ba cặp nếu chưa bị cắt. |
| Lượt thứ tư | Vượt `maxMessages(6)` | Window loại lượt cũ theo chính sách; phân biệt đếm message với token. |
| ID khác | Gửi câu hỏi nhưng không giới thiệu marker | Không có lịch sử ID đầu; không làm lộ text từ conversation khác. |
| Thiếu ID | Gọi client với memory advisor nhưng bỏ param | Lỗi cấu hình, thường `IllegalArgumentException`. |
| Xóa một ID | `chatMemory.clear(id)` | Chỉ memory ID đó rỗng; ID khác vẫn còn. |
| Không đăng ký advisor | Gọi client khác cùng model nhưng không có memory advisor | Prompt không tự nạp history, dù repository đang có dữ liệu. |
| Restart in-memory | Tắt và mở lại ứng dụng | Repository trong RAM mất dữ liệu. |
| Dùng kho bền vững | Restart khi dùng repository JDBC dùng chung | Lịch sử vẫn có nếu database bền vững, schema và cấu hình đúng. |
| Tool calling | Gọi công cụ rồi đọc memory | Mặc định thường chỉ có user/final assistant, không có tool transcript trung gian. |
| Streaming bị hủy | Cancel `Flux` trước khi kết thúc | Quan sát trạng thái thực tế; không giả định assistant message hoàn chỉnh đã được lưu. |
| Hai request cùng ID | Gửi đồng thời | Phát hiện trùng lượt, mất lượt hoặc đảo thứ tự; bổ sung cơ chế điều phối. |

Khi lập báo cáo thực hành, mỗi dòng nên ghi `testCase`, `conversationId` giả, `beforeRoles`, `promptRoles`, `afterRoles`, `repositoryRoles`, `windowSize`, trạng thái lỗi/cancel và số token (nếu có). Không sử dụng thông tin định danh thật hoặc in nguyên transcript người dùng.

### Những kết luận sai cần tránh

1. **“Model trả lời đúng nên memory chắc chắn đã đọc đúng.”** Có thể là đoán, do câu hỏi đã chứa đáp án hoặc do công cụ/RAG trả dữ liệu.
2. **“Repository có message nên advisor chắc chắn đã đưa message đó vào prompt.”** Phải kiểm tra chuỗi advisor và `conversationId`.
3. **“Có `ChatMemory` bean là ChatClient sẽ tự ghi.”** Chỉ đúng khi đã gắn advisor hoặc tự xử lý add/get.
4. **“Memory có sáu message nghĩa là đã giữ sáu lượt.”** Sáu message text thường chỉ đủ ba cặp user/assistant.
5. **“Cùng conversation ID trên hai pod nghĩa là cùng lịch sử.”** Sai nếu mỗi pod dùng repository in-memory riêng.
6. **“Tool được gọi nhưng không thấy message TOOL tức là DB lỗi.”** Advisor mặc định có thể nằm ngoài vòng tool.

## 15. Hướng chuyển sang Session Memory

Ở Spring AI 2.1.0+, thay vì lưu một danh sách message có thể bị cắt trực tiếp trong repository, **Session Memory** lưu các sự kiện vào log, rồi tạo *view* dùng để dựng prompt. Nhờ vậy có thể giữ lịch sử đầy đủ trong kho session và xây dựng cửa sổ/compaction độc lập.

| Điểm cần kiểm tra | Chat Memory (API cũ) | Session Memory (API mới) |
| --- | --- | --- |
| Nạp ngữ cảnh | `MessageChatMemoryAdvisor` + `ChatMemory.get(id)` | `SessionMemoryAdvisor` lấy active view qua `SessionService`. |
| Ghi sau lượt | `ChatMemory.add(id, messages)` rồi lưu snapshot | `SessionService` append các event của cuộc hội thoại. |
| ID mỗi request | `ChatMemory.CONVERSATION_ID` | `SessionAdvisors.session(id)` hoặc context key phù hợp. |
| Giới hạn cửa sổ | `MessageWindowChatMemory.maxMessages(n)` | Event filtering/compaction theo ranh giới lượt. |
| Quan sát sau lượt | `chatMemory.get(id)` và repository | `sessionService.getActiveMessages(id)` và event log của session. |
| Lưu bền | Repository in-memory/JDBC/NoSQL tương ứng | Session Repository in-memory hoặc JDBC cùng schema mới. |

Khi xây dựng bài test trên API mới, tiếp tục giữ ba bằng chứng: **dữ liệu trước lượt**, **prompt được dựng từ active view**, **log/view sau lượt**. `InMemorySessionRepository` cũng không tồn tại qua restart; với nhiều instance cần dùng backend session bền vững. Việc chuyển starter từ JDBC Chat Memory sang JDBC Session **không tự di chuyển lịch sử cũ**.

## 16. Bài tập tổng hợp

Xây một chatbot cho người học lập trình với hai `conversationId`: `lab-java` và `lab-spring`. Mỗi ID có ba lượt riêng, dùng marker giả như `JAVA-101` và `SPRING-202` để kiểm chứng.

1. Ghi bảng `beforeRoles` và `afterRoles` cho mỗi lượt. Gắn `PromptShapeAdvisor` và ghi thêm `promptRoles` tại thời điểm trước model.
2. Thực hiện lượt thứ tư ở `lab-java` với `maxMessages(6)`; chứng minh lượt cũ bị cắt và không xuất hiện trong repository snapshot.
3. Reset `lab-java`; kiểm tra `lab-spring` không bị xóa. Giải thích vì sao các ID này trong hệ thống thật vẫn phải được kiểm tra quyền.
4. Bỏ `ChatMemory.CONVERSATION_ID` ở một lượt; xác nhận loại lỗi phát sinh. Đừng chữa bằng một ID cố định dùng chung.
5. Tạo một client không có memory advisor để chứng minh repository có dữ liệu không đồng nghĩa model đã được nạp lịch sử.
6. Mở rộng bằng streaming hoặc một tool nhỏ; giải thích khác biệt giữa nội dung UI nhận, nội dung advisor quan sát và dữ liệu còn trong repository.

Một bài thực hành được coi là **kiểm chứng thành công** khi kết luận được dựa trên trạng thái đọc/ghi và cấu trúc prompt quan sát được, chứ không chỉ dựa trên câu trả lời tự nhiên của mô hình.

## Tài liệu tham khảo

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, ID bắt buộc và chuyển sang Session Memory.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): `CallAdvisor`, thứ tự `getOrder()`, `CallAdvisorChain` và thay đổi prompt trong advisor.
- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): `ChatClient.Builder`, `defaultAdvisors`, `.prompt()`, `.call()`, `.stream()`.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html#_memory_and_the_tool_loop): vị trí memory advisor và những message được ghi khi có tool loop.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): log sự kiện, active view, session advisors và kho JDBC.
