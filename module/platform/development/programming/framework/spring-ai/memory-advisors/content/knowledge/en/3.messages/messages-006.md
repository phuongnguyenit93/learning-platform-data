# Biểu diễn một lượt hội thoại có nhiều thông điệp

Trong ứng dụng chat, người dùng thường nhìn thấy mỗi lượt hỏi–đáp như hai bong bóng: một câu hỏi và một câu trả lời. Tuy nhiên, khi kết nối với mô hình AI, **một lượt hội thoại có thể được biểu diễn thành nhiều thông điệp**: thông điệp người dùng, chỉ dẫn hệ thống, thông điệp trợ lý yêu cầu gọi công cụ, kết quả trả về từ công cụ và thông điệp trợ lý trả lời cuối cùng. Mỗi thông điệp có **vai trò, nội dung và vị trí trong thứ tự hội thoại**; các thành phần này quyết định mô hình hiểu ngữ cảnh như thế nào.

Đây là kiến thức nền của chương **Thông điệp** trong module **SPRING_AI_MEMORY_ADVISORS**. Module tập trung vào cách quản lý ngữ cảnh hội thoại bằng **ChatMemory**, **ChatMemoryRepository** và **Advisor** của **ChatClient**; từ đó giới hạn cửa sổ thông điệp, phối hợp truy xuất ngữ nghĩa với **Vector Store**, đồng thời kiểm soát quyền riêng tư, chi phí và tính nhất quán.

## 1. Mục tiêu

Sau bài học, bạn có thể:

1. Phân biệt **message**, **turn**, **conversation** và **prompt** trong một ứng dụng Spring AI.
2. Biểu diễn một lượt đơn giản, một lượt có sử dụng công cụ và một chuỗi nhiều lượt bằng các thông điệp có thứ tự.
3. Nhận biết các loại thông điệp thông dụng của Spring AI: **SystemMessage**, **UserMessage**, **AssistantMessage** và **ToolResponseMessage**.
4. Tạo **Prompt** từ danh sách **Message** và xử lý **AssistantMessage** từ phản hồi của mô hình.
5. Kết nối **ChatMemory** và **MessageChatMemoryAdvisor** để tái sử dụng thông điệp qua nhiều lượt.
6. Thiết kế cách ghi nhận, đọc lại và giới hạn lịch sử mà vẫn giữ ranh giới hội thoại và thông điệp liên quan với nhau.

Yêu cầu kiến thức trước: Java, Spring Boot và hiểu cơ bản cách gọi một chat model.

## 2. Thông điệp, lượt hội thoại, cuộc hội thoại và prompt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Message** | Một đơn vị thông tin có vai trò và nội dung; có thể kèm metadata, media hoặc thông tin gọi công cụ | Người dùng: “Đơn hàng A102 ở đâu?” |
| **Turn** (lượt) | Một lần tương tác logic, thường bắt đầu từ yêu cầu người dùng và kết thúc khi trợ lý hoàn thành phản hồi | Hỏi trạng thái đơn hàng, gọi công cụ tra cứu rồi trả lời |
| **Conversation** (cuộc hội thoại) | Chuỗi các lượt cùng ngữ cảnh, thường được gắn một **conversation ID** | Toàn bộ trao đổi của người dùng với trợ lý về đơn hàng |
| **Prompt** | Tập thông điệp và các tùy chọn được gửi tới mô hình tại một thời điểm | Chỉ dẫn hệ thống + lịch sử đã chọn + câu hỏi hiện tại |

**Một turn không bắt buộc bằng hai message.** Nếu trợ lý chỉ trả lời trực tiếp, lượt thường có một thông điệp **USER** và một thông điệp **ASSISTANT**. Nếu trợ lý gọi công cụ hoặc ứng dụng có bước điều phối phức tạp, lượt có thể gồm nhiều thông điệp **ASSISTANT** và **TOOL**.

Thông điệp **SYSTEM** thường đặt chính sách và phạm vi làm việc cho mô hình. Nó có thể được ghép vào prompt mỗi lần gọi, nhưng không nhất thiết thuộc về một lượt hội thoại cụ thể. Vì vậy, cần phân biệt **các thông điệp xuất hiện trong prompt** với **các thông điệp được lưu như lịch sử lượt**.

### 2.1. Một lượt hỏi–đáp đơn giản

~~~text
Conversation: conv-101
Turn:         turn-001

[USER]       "Spring AI lưu hội thoại bằng gì?"
[ASSISTANT]  "Bạn có thể dùng ChatMemory và một ChatMemoryRepository."
~~~

Hai message nằm trong cùng một turn. Khi người dùng hỏi tiếp, ứng dụng có thể đưa các message này trở lại prompt để mô hình biết ngữ cảnh đã trao đổi.

### 2.2. Một lượt chứa nhiều message do gọi công cụ

Ví dụ người dùng yêu cầu kiểm tra tình trạng đơn hàng:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Trợ lý AI
    participant T as Công cụ tra đơn hàng
    U->>A: USER: "Đơn A102 đang ở đâu?"
    A->>T: ASSISTANT: tool call getOrderStatus(A102)
    T-->>A: TOOL: kết quả {status: "in_transit"}
    A-->>U: ASSISTANT: "Đơn A102 đang vận chuyển."
~~~

Trong cách nhìn theo message, cùng một lượt logic có thể gồm:

| Thứ tự | Vai trò | Nội dung chính | Mục đích |
|---|---|---|---|
| 1 | **USER** | “Đơn A102 đang ở đâu?” | Yêu cầu của người dùng |
| 2 | **ASSISTANT** | Yêu cầu gọi **getOrderStatus** với đối số **A102** | Trợ lý yêu cầu sử dụng công cụ |
| 3 | **TOOL** | Trạng thái **in_transit** gắn với lời gọi tương ứng | Công cụ trả dữ liệu cho mô hình |
| 4 | **ASSISTANT** | “Đơn A102 đang vận chuyển.” | Câu trả lời hoàn chỉnh cho người dùng |

**Điểm quan trọng:** yêu cầu gọi công cụ là một phần của thông điệp **ASSISTANT**, không phải một thông điệp **USER** mới. Kết quả công cụ được ghi nhận ở vai trò **TOOL**. ID của lần gọi giúp ghép phản hồi công cụ với yêu cầu đã tạo ra nó.

Ở tầng triển khai, framework có thể điều phối việc gọi công cụ trong một chu kỳ phản hồi. Cách Spring AI đưa các thông điệp trung gian ấy vào lịch sử lưu trữ còn phụ thuộc phiên bản, công cụ và cách dùng Advisor. Không nên suy luận rằng mọi message trung gian đều được lưu tự động chỉ vì mô hình đã gọi công cụ.

## 3. Cấu trúc message trong Spring AI

Spring AI cung cấp một số biểu diễn chung trong package **org.springframework.ai.chat.messages**. Các loại phổ biến gồm:

| Loại Java | Vai trò logic | Nội dung thường gặp |
|---|---|---|
| **SystemMessage** | **SYSTEM** | Chỉ dẫn hệ thống, quy tắc ứng xử |
| **UserMessage** | **USER** | Nội dung người dùng gửi; có thể kết hợp media |
| **AssistantMessage** | **ASSISTANT** | Văn bản trợ lý trả lời hoặc thông tin tool call do mô hình yêu cầu |
| **ToolResponseMessage** | **TOOL** | Kết quả một hoặc nhiều lời gọi công cụ |
| **Message** | Giao diện trừu tượng | Cho phép làm việc với các loại message bằng một danh sách thống nhất |

Về mặt mô hình dữ liệu, ta thường phải quan tâm đến:

- **role / message type**: ai là nguồn của thông điệp;
- **content**: văn bản hoặc nội dung có cấu trúc; với thông điệp có media, không được giả định mọi thông tin đều nằm trong một chuỗi text;
- **metadata**: các thuộc tính bổ sung do API hoặc ứng dụng quản lý;
- **tool calls và tool results**: thông tin đặc thù của lượt sử dụng công cụ;
- **thứ tự xuất hiện**: quyết định luồng hội thoại và quan hệ nhân quả.

Từng loại message có khả năng biểu diễn riêng. Ví dụ, **AssistantMessage** có thể chứa thông tin tool call, còn **ToolResponseMessage** chuyên biểu diễn kết quả từ công cụ. Không nên ép toàn bộ nội dung này vào một trường text rồi kỳ vọng khôi phục chính xác.

### 3.1. Tạo danh sách message bằng Java

Đoạn Java sau dùng các API nền tảng của Spring AI 1.x, minh họa một prompt gồm system message, các thông điệp đã trao đổi và câu hỏi hiện tại:

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class MultiMessagePromptExample {

    private final ChatModel chatModel;

    public MultiMessagePromptExample(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String askFollowUp() {
        List<Message> messages = List.of(
                new SystemMessage("Trả lời ngắn gọn bằng tiếng Việt."),
                new UserMessage("ChatMemory dùng để làm gì?"),
                new AssistantMessage(
                        "ChatMemory giúp lưu và truy xuất ngữ cảnh hội thoại."),
                new UserMessage("Vậy ChatMemoryRepository có vai trò gì?")
        );

        Prompt prompt = new Prompt(messages);
        ChatResponse response = chatModel.call(prompt);
        AssistantMessage answer = response.getResult().getOutput();

        return answer.getText();
    }
}
~~~

Phần tử trong **List<Message>** được sắp theo trình tự mô hình nên đọc. Đây là **một lần gọi ChatModel** với nhiều thông điệp; code không khởi tạo bốn cuộc gọi riêng. Lời gọi mô hình có thể phát sinh chi phí cho toàn bộ ngữ cảnh được gửi, bao gồm cả phần lịch sử.

**ChatModel.call(prompt)** trong ví dụ nhận prompt và trả về **ChatResponse**. Kết quả được chọn từ response là một **AssistantMessage**. Khi làm sản phẩm thực tế, cần xử lý tình huống phản hồi thiếu kết quả, lỗi mạng, giới hạn token và cả các loại phản hồi không chứa text đơn thuần.

### 3.2. Một lần gọi có nhiều message không có nghĩa là nhiều lượt mới

Ở đoạn code trên, message đầu tiên là chỉ dẫn hệ thống; hai message tiếp theo là lượt hỏi–đáp trước đây; message cuối là câu hỏi hiện tại. Để mô hình trả lời câu hỏi mới, ứng dụng có thể đưa lịch sử vào prompt. Điều đó không có nghĩa ứng dụng **tạo lại** những lượt cũ trong kho lưu trữ mỗi khi gọi mô hình.

Nếu người dùng hỏi tiếp lần thứ ba, bạn thường chỉ cần lấy lại lịch sử hiện có và thêm **UserMessage** mới. Sau khi nhận câu trả lời, mới ghi phần tương tác vừa hoàn thành vào lịch sử, tránh lưu trùng các message đã có.

## 4. Biểu diễn một lượt nhiều message ở tầng nghiệp vụ

Để dễ quan sát hoặc lưu event, ứng dụng có thể dùng cách biểu diễn dữ liệu độc lập với thư viện AI. Ví dụ sau chỉ là **schema minh họa do ứng dụng định nghĩa**, không phải JSON request/response chính thức của API Spring AI:

~~~json
{
  "conversationId": "conv-101",
  "turnId": "turn-002",
  "events": [
    {
      "sequence": 1,
      "role": "USER",
      "text": "Đơn A102 đang ở đâu?"
    },
    {
      "sequence": 2,
      "role": "ASSISTANT",
      "toolCalls": [
        {
          "id": "call-7",
          "name": "getOrderStatus",
          "arguments": { "orderId": "A102" }
        }
      ]
    },
    {
      "sequence": 3,
      "role": "TOOL",
      "toolCallId": "call-7",
      "name": "getOrderStatus",
      "result": { "status": "in_transit" }
    },
    {
      "sequence": 4,
      "role": "ASSISTANT",
      "text": "Đơn A102 đang được vận chuyển."
    }
  ]
}
~~~

Để dữ liệu có thể đọc lại chính xác:

1. **conversationId** xác định cuộc hội thoại; mọi lượt thuộc cuộc hội thoại phải được ràng buộc với đúng người dùng hoặc tenant.
2. **turnId** xác định một lượt logic; đây là metadata nghiệp vụ nếu bạn tự xây dựng, **không phải thuộc tính bắt buộc của mọi Spring AI Message**.
3. **sequence** xác định thứ tự message. Không nên chỉ dựa vào thời điểm được ghi bằng đồng hồ vì các sự kiện gần nhau có thể trùng timestamp hoặc được xử lý song song.
4. **role** và dữ liệu đặc thù của role phải được bảo toàn; nhất là thông tin **toolCallId**, tên công cụ, đối số và kết quả khi cần tái hiện tool cycle.
5. **text / toolCalls / result** là các dạng nội dung khác nhau. Với message đa phương thức, schema cần chứa tham chiếu hoặc biểu diễn media và chính sách truy cập tương ứng.

### 4.1. Thiết kế DTO biểu diễn sự kiện

Một DTO đơn giản để hiển thị, ghi log có kiểm soát hoặc lưu event có thể được định nghĩa như sau:

~~~java
import java.time.Instant;
import java.util.Map;

public record ConversationEvent(
        String conversationId,
        String turnId,
        long sequence,
        Instant createdAt,
        String role,
        String text,
        Map<String, Object> details
) {}
~~~

Đây là **mô hình dữ liệu của ứng dụng**, không thay thế trực tiếp các loại **Message** của Spring AI. Khi chuyển đổi từ/to Spring AI Message, bạn phải xử lý từng message type và bảo toàn media, tool call, metadata quan trọng. Trường **details** cần có schema, kiểm tra dữ liệu đầu vào và quy tắc bảo mật rõ ràng; không nên coi một **Map** tùy ý là định dạng lưu trữ chuẩn lâu dài.

Nếu cần lưu cả thông điệp dùng để hiển thị và thông điệp đưa vào prompt, hãy xác định rõ hai nhu cầu: giao diện có thể chỉ cần câu trả lời cuối; việc tái hiện nguyên trạng một tool cycle có thể cần cả message trung gian. Không lưu tràn lan đối số và kết quả công cụ chứa dữ liệu nhạy cảm.

## 5. Từ danh sách message tới ChatMemory

Tạo **List<Message>** thủ công phù hợp khi bạn đang thử nghiệm một prompt đơn lẻ. Với ứng dụng chat nhiều lượt, việc lấy lịch sử, cắt cửa sổ và lưu thông điệp nên được tổ chức có chủ đích. Spring AI cung cấp **ChatMemory** làm interface truy xuất/lưu thông điệp theo conversation ID và **ChatMemoryRepository** làm tầng lưu trữ phía dưới.

~~~mermaid
flowchart TD
    U["Yêu cầu hiện tại<br/>conversationId + UserMessage"] --> H["Đọc ChatMemory theo conversationId"]
    H --> P["Ghép prompt theo thứ tự:<br/>SYSTEM + lịch sử + USER hiện tại"]
    P --> M["ChatModel"]
    M --> A["AssistantMessage"]
    A --> W["Lưu message mới vào ChatMemory"]
    W --> R["ChatMemoryRepository"]
    A --> C["Trả câu trả lời cho người dùng"]
~~~

Sơ đồ là luồng logic của một ứng dụng không có tool call trung gian. Khi dùng Advisor, các bước đọc/ghi được gắn vào chuỗi xử lý của ChatClient và có thể không cần viết bằng tay.

### 5.1. Tạo bộ nhớ cửa sổ bằng InMemoryChatMemoryRepository

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(new InMemoryChatMemoryRepository())
        .maxMessages(20)
        .build();
~~~

**maxMessages(20)** là giới hạn theo **số message**, không phải số lượt hoặc số token. Một turn có bốn message có thể chiếm nhiều vị trí trong cửa sổ hơn turn chỉ có hai message.

### 5.2. Lấy lịch sử và ghi cặp USER–ASSISTANT theo cách thủ công

Ví dụ dưới đây sử dụng **ChatModel** trực tiếp, phù hợp để hiểu một vòng đời đơn giản **không gọi công cụ**:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.prompt.Prompt;

public class ManualConversationService {

    private final ChatModel chatModel;
    private final ChatMemory memory;

    public ManualConversationService(ChatModel chatModel, ChatMemory memory) {
        this.chatModel = chatModel;
        this.memory = memory;
    }

    public String reply(String conversationId, String userText) {
        UserMessage currentUserMessage = new UserMessage(userText);

        List<Message> promptMessages = new ArrayList<>();
        promptMessages.add(new SystemMessage(
                "Bạn là trợ lý học Spring AI. Trả lời bằng tiếng Việt."));
        promptMessages.addAll(memory.get(conversationId));
        promptMessages.add(currentUserMessage);

        AssistantMessage assistantMessage = chatModel
                .call(new Prompt(promptMessages))
                .getResult()
                .getOutput();

        memory.add(conversationId,
                List.of(currentUserMessage, assistantMessage));

        return assistantMessage.getText();
    }
}
~~~

Các thông điệp đã lưu được lấy ra một lần, rồi **thông điệp mới** được thêm vào prompt. Sau khi có câu trả lời, ứng dụng chỉ lưu **hai thông điệp thuộc lượt hiện tại**. Nếu ghi lại toàn bộ prompt trong mỗi lần gọi, lịch sử có thể phình to và trùng lặp. Ví dụ này không bao gồm retry, streaming, tool calls và trường hợp mô hình trả về một response chưa hoàn chỉnh; ứng dụng thực tế cần xác định hành vi lưu trong các tình huống đó.

**Lưu ý về thứ tự:** phải đưa các message vào prompt theo thứ tự đúng. Nếu đặt AssistantMessage cũ sau UserMessage hiện tại, mô hình có thể hiểu sai đâu là câu hỏi mới nhất. Không nên gộp các role thành một đoạn văn duy nhất vì sẽ mất thông tin ai đã nói nội dung nào.

## 6. Cùng một lượt qua ChatClient và MessageChatMemoryAdvisor

Spring AI cho phép dùng **MessageChatMemoryAdvisor** để ChatClient lấy và lưu lịch sử qua **ChatMemory**. Trong trường hợp này, ứng dụng không cần tự nối các UserMessage/AssistantMessage mỗi khi nhận HTTP request.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;

public class AdvisorConversationService {

    private final ChatClient client;

    public AdvisorConversationService(ChatModel model, ChatMemory memory) {
        this.client = ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }

    public String reply(String conversationId, String message) {
        return client.prompt()
                .system("Bạn hỗ trợ học Spring AI bằng tiếng Việt.")
                .user(message)
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }
}
~~~

Lần thứ nhất, gửi **conversationId=conv-101**, nội dung “Tôi muốn học về ChatMemory”. Lần thứ hai vẫn dùng **conv-101**, nội dung “Nó lấy lại lịch sử bằng cơ chế nào?”. Advisor giúp đưa ngữ cảnh liên quan từ lần trước vào lời gọi mới theo cấu hình bộ nhớ.

Ngược lại, nếu dùng **conv-102**, ChatMemory sẽ xử lý đây là một không gian lịch sử khác. **Conversation ID cần được ràng buộc với danh tính người dùng/tenant ở tầng ứng dụng.** Đừng coi việc biết một ID là đủ quyền để đọc lịch sử.

**Không đồng thời dùng cả cách ghi thủ công ở mục 5.2 và Advisor tự ghi cho cùng một lượt** nếu không có chiến lược xử lý rõ ràng; nếu cả hai cùng lưu, một cặp message có thể bị lưu hai lần. Chọn một nơi chịu trách nhiệm cập nhật lịch sử, hoặc thiết kế một cơ chế bổ sung có chống trùng.

### 6.1. Advisor có lưu toàn bộ tool cycle không?

Đó là một câu hỏi cần xác minh ở từng phiên bản Spring AI và từng cách cấu hình công cụ. Mặc dù một lượt sử dụng công cụ có thể bao gồm bốn message về mặt logic, Advisor chỉ bảo đảm những gì contract/triển khai tương ứng thực sự đọc và ghi.

Khi yêu cầu **audit** cần tái hiện đầy đủ tool call, đối số, kết quả, thời điểm và thứ tự, hãy xác định riêng chính sách ghi sự kiện hoặc cơ chế lưu tool cycle. **Không dùng giả định “Advisor sẽ lưu tất cả” làm bằng chứng cho audit.** Đối với lịch sử đưa vào prompt, cũng cần kiểm tra xem các tool message có được lưu lại, cắt bỏ hoặc biên tập trước khi gửi mô hình không.

## 7. Giới hạn cửa sổ: số lượng message và tính toàn vẹn của lượt

Một chính sách cửa sổ có thể lấy N message gần nhất thay vì toàn bộ lịch sử. Điều này thường giúp giảm kích thước prompt và chi phí, nhưng cũng tạo ra những đánh đổi:

| Tình huống | Nguy cơ | Hướng xử lý |
|---|---|---|
| Cắt theo **20 message** | Số turn được giữ thay đổi khi mỗi turn có số message khác nhau | Theo dõi cả số message, độ dài token và số turn |
| Lượt có tool call nhiều bước | Cửa sổ có thể bỏ sót message tạo tool call hoặc kết quả đi kèm | Xác minh chuỗi message hợp lệ; giữ nguyên nhóm cần thiết hoặc tóm tắt |
| Thông điệp người dùng rất dài | Giữ ít message vẫn có thể vượt ngân sách token | Đo token và giới hạn nội dung hoặc tóm tắt |
| Nhiều yêu cầu đồng thời cùng conversation ID | Có thể đảo thứ tự hoặc ghi trùng | Dùng sequence, điều phối đồng thời hoặc cơ chế khóa phù hợp |
| Dữ liệu đã quá cũ | Lịch sử không còn chính xác | Làm rõ tính cập nhật của dữ liệu và truy vấn lại nguồn đáng tin cậy |

Chẳng hạn, một lượt có **USER → ASSISTANT(tool call) → TOOL → ASSISTANT** chiếm bốn message. Nếu bạn chỉ giữ ba message cuối cùng, prompt có thể thiếu yêu cầu gốc, dù câu trả lời công cụ vẫn còn. Tùy nhà cung cấp mô hình, một chuỗi có ToolResponseMessage mà thiếu AssistantMessage tương ứng có thể bị từ chối hoặc diễn giải sai. Khi xử lý lịch sử dùng công cụ, việc **kiểm tra tính toàn vẹn của chuỗi message** quan trọng không kém giới hạn số lượng.

**MessageWindowChatMemory** giúp giới hạn số message theo cấu hình. Nó không phải một cơ chế tóm tắt theo turn hoặc bộ kiểm tra token tự động. Nếu yêu cầu cần bảo toàn lượt hoàn chỉnh, hãy thiết kế chính sách lưu/chọn lịch sử phù hợp và kiểm chứng ở tầng ứng dụng.

## 8. Tính nhất quán khi lưu và phát lại lịch sử

Thông điệp có thứ tự không bảo đảm rằng chúng được lưu và phát lại đúng nếu hệ thống xử lý bất đồng bộ hoặc chạy trên nhiều instance.

### 8.1. Ba bất biến cần giữ

1. **Đúng cuộc hội thoại.** Message của conversation A không được tự động trộn với conversation B. Kiểm tra quyền truy cập ở API và khi truy xuất dữ liệu.
2. **Đúng trật tự.** Phản hồi công cụ phải xuất hiện sau yêu cầu gọi công cụ tương ứng; câu trả lời cuối cần đứng sau dữ liệu mà nó sử dụng.
3. **Không ghi trùng.** Retry hoặc hai thành phần cùng lưu có thể tạo message lặp. Khi cần, dùng event ID / idempotency key cho thao tác ghi.

### 8.2. Lưu khi nào?

Với ứng dụng đơn giản, thông thường bạn chỉ lưu **cặp USER–ASSISTANT sau khi nhận được phản hồi hoàn chỉnh**. Tuy nhiên, cách này không lưu những yêu cầu đã thất bại. Nếu nghiệp vụ cần theo dõi yêu cầu thất bại, có thể ghi nhận sự kiện **TURN_STARTED**, **TURN_COMPLETED**, **TURN_FAILED** ở kho sự kiện riêng hoặc lưu trạng thái rõ ràng cho từng lượt.

Đối với streaming, cần định nghĩa **khi nào một AssistantMessage được xem là hoàn tất** và có được lưu từng đoạn nội dung hay không. Cách lưu một lượt nửa chừng có thể khiến lần gọi tiếp theo đưa vào prompt những thông tin chưa được mô hình hoàn thành.

Khi cùng conversation ID nhận hai yêu cầu đồng thời, cần có chính sách: xử lý tuần tự, dùng version/sequence kiểm tra xung đột hoặc xác định rõ thứ tự chấp nhận. Repository bền vững hỗ trợ lưu qua nhiều instance, nhưng không tự giải quyết toàn bộ vấn đề thứ tự ghi.

## 9. Message, bộ nhớ ngữ nghĩa và dữ liệu riêng tư

**ChatMemory** thường lưu và truy xuất lịch sử message theo conversation ID. **Vector Store** phù hợp để tìm đoạn dữ liệu có liên quan theo ngữ nghĩa, chẳng hạn một ghi chú kiến thức người dùng đã cho phép dùng lại. Với ứng dụng kết hợp hai hướng:

~~~mermaid
flowchart TD
    Q["Câu hỏi hiện tại"] --> H["ChatMemory: lịch sử hội thoại gần"]
    Q --> S["Vector Store: truy xuất thông tin liên quan"]
    H --> P["Ghép prompt theo chính sách ngữ cảnh"]
    S --> P
    P --> L["ChatModel tạo phản hồi"]
~~~

Không nên nhập nhằng **lịch sử theo thứ tự message** với **tài liệu truy xuất theo độ tương đồng**: Vector Store không tự bảo toàn trật tự USER–ASSISTANT–TOOL và thường không đủ để phát lại một tool cycle. Nếu cần cả hai, hãy quản lý ID, phiên bản dữ liệu và chính sách truy xuất cho từng nguồn.

Những điểm cần kiểm soát khi biểu diễn và lưu một lượt nhiều message:

- **Quyền riêng tư:** hạn chế lưu thông tin định danh, bí mật, toàn văn dữ liệu công cụ khi không cần; quy định thời hạn giữ, quyền đọc/xóa và kiểm soát log.
- **Phân quyền:** lọc cả ChatMemoryRepository và Vector Store theo người dùng/tenant; không dựa duy nhất vào ID do client cung cấp.
- **Chi phí:** số lượng message, độ dài nội dung, hình ảnh/media và các lần tool call đều có thể tác động đến chi phí xử lý.
- **Tính nhất quán:** quản lý thứ tự, retry, các lượt lỗi và chính sách đồng bộ khi nhiều client cập nhật cùng cuộc hội thoại.
- **Chất lượng ngữ cảnh:** thông tin lấy từ Vector Store cần được kiểm chứng theo nguồn và thời điểm; một message cũ không bảo đảm phản ánh tình trạng hiện tại.

## 10. Bài thực hành

### Bài 1 — Vẽ một lượt nhiều message

Với yêu cầu “Cho biết thời tiết Hà Nội hôm nay” và công cụ **getWeather**, hãy lập bảng có bốn message: USER, ASSISTANT(tool call), TOOL, ASSISTANT(final answer). Ghi rõ thứ tự và ID liên kết giữa tool call với kết quả. Sử dụng dữ liệu giả lập; không cần truy cập dịch vụ thời tiết thật.

**Tiêu chí đạt:** người đọc phân biệt được câu hỏi người dùng, yêu cầu công cụ, kết quả công cụ và câu trả lời cuối.

### Bài 2 — Tạo Prompt từ lịch sử

Dùng **List<Message>** tạo system message và một lượt hỏi–đáp cũ, sau đó thêm user message mới. In ra vai trò và thứ tự các message trước khi gọi mô hình. Giải thích vì sao câu hỏi mới cần ở cuối danh sách hội thoại.

**Tiêu chí đạt:** một lần gọi mô hình nhận nhiều message theo đúng thứ tự; ứng dụng không lưu lại lịch sử cũ dưới dạng lượt mới.

### Bài 3 — Kiểm tra bộ nhớ theo conversation ID

Cấu hình **MessageWindowChatMemory** với giới hạn 6 message. Tạo hai cuộc hội thoại **conv-a** và **conv-b**; mỗi cuộc có các message khác nhau. Truy xuất và xác nhận lịch sử không bị trộn. Tiếp tục thêm message vào **conv-a** để quan sát cửa sổ hoạt động.

**Tiêu chí đạt:** giải thích được vì sao “6 message” không tương đương “6 lượt” và vì sao một lượt có tool call có thể chiếm nhiều chỗ hơn.

### Bài 4 — Phân tích đồng thời và bảo mật

Giả sử hai request vào cùng **conv-a** gần như đồng thời; một request gọi công cụ và request còn lại chỉ trả lời bằng text. Thiết kế sequence và quy tắc xử lý để lưu đúng thứ tự. Sau đó mô tả cách kiểm soát quyền nếu người dùng khác cố gửi cùng conversation ID.

**Tiêu chí đạt:** nêu được nguy cơ lộn thứ tự, ghi trùng và lộ lịch sử; đề xuất ít nhất một biện pháp xử lý cho mỗi nguy cơ.

## 11. Câu hỏi tự kiểm tra

1. Vì sao một lượt chat có thể chứa nhiều hơn hai message?
2. **AssistantMessage** chứa yêu cầu gọi công cụ và **ToolResponseMessage** khác nhau như thế nào?
3. Tại sao cần giữ đúng thứ tự các message khi tạo Prompt?
4. **Conversation ID** và **turn ID** phục vụ hai mục đích khác nhau ra sao?
5. Khi dùng **MessageChatMemoryAdvisor**, vì sao không nên tự ghi lại cùng cặp USER–ASSISTANT vào ChatMemory?
6. Vì sao giới hạn cửa sổ theo message có thể cắt mất một phần tool cycle?
7. Vector Store có thể thay thế việc lưu các message theo thứ tự không? Giải thích.
8. Nếu ứng dụng lưu kết quả từ công cụ chứa thông tin riêng tư, cần kiểm soát những gì?

## 12. Tổng kết

Để biểu diễn đúng một lượt hội thoại có nhiều thông điệp, cần giữ **vai trò, nội dung, thứ tự và mối liên hệ** giữa các message. Một turn có thể bắt đầu bằng **UserMessage**, gồm các **AssistantMessage** và **ToolResponseMessage** trung gian, rồi kết thúc bằng câu trả lời của trợ lý. **Prompt** là cách chọn và kết hợp thông điệp gửi tới mô hình; **conversation** là chuỗi các lượt được quản lý theo một định danh hội thoại.

Trong Spring AI, **Message** và **Prompt** biểu diễn dữ liệu truyền tới mô hình; **ChatMemory**, **ChatMemoryRepository** và **MessageChatMemoryAdvisor** hỗ trợ duy trì lịch sử qua các lượt. Khi thiết kế bộ nhớ, phải lưu ý cửa sổ thông điệp, tính toàn vẹn của chuỗi gọi công cụ, quyền truy cập theo người dùng, chi phí và việc ghi nhận những yêu cầu đồng thời. Những nguyên tắc đó giúp lịch sử có thể được truy xuất đúng và sử dụng an toàn trong các lượt tiếp theo.
