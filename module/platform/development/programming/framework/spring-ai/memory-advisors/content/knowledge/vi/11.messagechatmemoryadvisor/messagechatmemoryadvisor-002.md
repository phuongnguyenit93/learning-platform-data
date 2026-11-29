# Đọc lịch sử và ghép vào prompt dưới dạng các Message

Khi người dùng hỏi “Tôi vừa chọn ngôn ngữ lập trình nào?”, câu trả lời thường phụ thuộc một thông tin từ các lượt trước. Một lời gọi mô hình đơn lẻ không tự tìm được thông tin đó trong database. Ứng dụng phải **đọc lịch sử hội thoại** và **đưa lịch sử phù hợp vào Prompt hiện tại**.

Trong Spring AI, **MessageChatMemoryAdvisor** giúp ChatClient thực hiện công việc này bằng cách sử dụng **ChatMemory** và thêm lịch sử vào ngữ cảnh dưới dạng các đối tượng **Message**, thay vì biến toàn bộ hội thoại thành một đoạn văn bản dài. Cách tổ chức này quan trọng vì Message có **role, nội dung và cấu trúc**; thứ tự và vai trò của chúng ảnh hưởng tới cách ChatModel hiểu cuộc trò chuyện.

Bài học nằm trong chương **MessageChatMemoryAdvisor** của module **SPRING_AI_MEMORY_ADVISORS**. Phạm vi bao gồm luồng đọc ChatMemory qua ChatMemoryRepository, tích hợp ChatClient, giới hạn MessageWindowChatMemory, phối hợp bộ nhớ ngữ nghĩa với Vector Store và các vấn đề về quyền riêng tư, chi phí, tính nhất quán.

## 1. Vấn đề: câu hỏi hiện tại thường thiếu ngữ cảnh

Hãy theo dõi cuộc hội thoại đơn giản:

~~~text
Lượt 1:
USER:      Tôi đang học Java và muốn ví dụ bằng Java.
ASSISTANT: Tôi sẽ ưu tiên ví dụ Java.

Lượt 2:
USER:      Hãy giải thích ChatMemory.

Lượt 3:
USER:      Ngôn ngữ tôi muốn dùng cho ví dụ là gì?
~~~

Để hiểu câu hỏi lượt 3, mô hình cần biết UserMessage ở lượt 1. Nếu ứng dụng chỉ gọi mô hình với câu hỏi lượt 3, dữ kiện “Java” có thể không được cung cấp. Mô hình có thể trả lời không biết hoặc suy đoán; ngay cả khi tình cờ trả lời đúng, điều đó **không chứng minh** hệ thống đã nhớ hội thoại.

Cách giải quyết là đưa lịch sử cần thiết trở lại Prompt. Tuy nhiên, dữ kiện phải được đưa vào với **vai trò và trật tự thích hợp**, không đơn thuần nối các dòng thành văn bản.

### Ba câu hỏi ứng dụng phải trả lời

1. **Đọc ở đâu?** Lịch sử của conversation ID được quản lý bởi ChatMemory, thường sử dụng ChatMemoryRepository để lưu trữ.
2. **Đọc những gì?** Có thể chỉ là một cửa sổ Message gần nhất, không nhất thiết toàn bộ transcript từ đầu.
3. **Ghép thế nào?** MessageChatMemoryAdvisor đưa các Message lịch sử vào ngữ cảnh của lần gọi hiện tại theo cách phù hợp với ChatClient/ChatModel, bảo toàn các vai trò hội thoại ở mức API.

Việc phân biệt ba câu hỏi này giúp nhận diện đúng nguồn lỗi khi chatbot “quên”, “nhớ nhầm” hoặc trộn hội thoại giữa người dùng.

## 2. Message khác một chuỗi văn bản lịch sử ra sao?

Trong Spring AI, các kiểu thông điệp thường gặp gồm **SystemMessage**, **UserMessage**, **AssistantMessage** và các Message liên quan đến công cụ như **ToolResponseMessage**. Chúng chứa thông tin về vai trò cùng nội dung hoặc metadata phù hợp.

| Kiểu thông điệp | Vai trò | Ví dụ |
| --- | --- | --- |
| SystemMessage | Hướng dẫn hệ thống hoặc thiết lập vai trò trợ lý | “Trả lời bằng tiếng Việt; dùng ví dụ Java.” |
| UserMessage | Nội dung người dùng cung cấp | “Tôi đang học Java.” |
| AssistantMessage | Phản hồi/hành động đã được trợ lý tạo ra | “Tôi sẽ giải thích bằng Java.” |
| ToolResponseMessage | Thông tin công cụ trả về trong chu trình gọi tool | Kết quả tra cứu repository hoặc dữ liệu từ API |

Mỗi Message là một đơn vị có cấu trúc, không nhất thiết chỉ chứa văn bản thuần. Tùy mô hình và phiên bản Spring AI, một UserMessage có thể có dữ liệu đa phương thức; một AssistantMessage có thể liên quan tới lời gọi công cụ và metadata.

### Hai cách biểu diễn lịch sử

**Cách A — Nối lịch sử thành một chuỗi văn bản:**

~~~text
Lịch sử:
User: Tôi đang học Java.
Assistant: Tôi sẽ dùng Java.
User: Hãy giải thích ChatMemory.

Câu hỏi hiện tại:
Ngôn ngữ tôi muốn dùng là gì?
~~~

Nếu toàn bộ chuỗi này được đặt trong một UserMessage, các dòng “User:” và “Assistant:” chỉ là **ký tự trong nội dung**. Chúng không trở thành các role thực ở tầng giao thức của ChatModel.

**Cách B — Lịch sử dưới dạng Message có role:**

~~~text
SystemMessage:
  Trả lời bằng tiếng Việt.

UserMessage:
  Tôi đang học Java.

AssistantMessage:
  Tôi sẽ dùng Java.

UserMessage:
  Hãy giải thích ChatMemory.

AssistantMessage:
  ChatMemory quản lý lịch sử hội thoại.

UserMessage:
  Ngôn ngữ tôi muốn dùng là gì?
~~~

Ở cách B, các thông điệp được cung cấp dưới dạng **các Message riêng**. Mô hình có cơ sở phân biệt lời người dùng, phản hồi trước đó và hướng dẫn hệ thống. Đây là ý tưởng cốt lõi khi sử dụng **MessageChatMemoryAdvisor**.

**Không nên hiểu rằng Message ở cuối danh sách luôn có quyền ưu tiên cao nhất.** Thứ tự thời gian và mức độ ưu tiên role là hai khía cạnh khác nhau; cách diễn giải role phụ thuộc vào giao thức của mô hình.

## 3. ChatClient, Advisor, ChatMemory và Repository phối hợp thế nào?

Một luồng xử lý phổ biến có cấu trúc:

~~~mermaid
flowchart TD
    U["UserMessage mới"] --> C["ChatClient"]
    CID["conversation ID đã kiểm tra quyền"] --> A["MessageChatMemoryAdvisor"]
    C --> A
    A --> M["ChatMemory.get(conversationId)"]
    M <--> R[("ChatMemoryRepository")]
    M --> H["Lịch sử gồm các Message"]
    H --> P["Prompt: hướng dẫn + lịch sử + câu hỏi mới"]
    A --> P
    P --> L["ChatModel"]
    L --> O["Phản hồi mô hình"]
    O --> A
    A --> W["ChatMemory.add(conversationId, Message mới)"]
    W --> R
    A --> C
    C --> OUT["Câu trả lời ứng dụng trả cho người dùng"]
~~~

Sơ đồ mô tả **luồng khái niệm** của một lời gọi thành công. Thứ tự các thao tác nội bộ, các loại Message được lưu và thời điểm ghi cụ thể có thể khác theo phiên bản, Advisor, stream hoặc trạng thái lỗi.

Các thành phần có trách nhiệm khác nhau:

- **ChatClient** tạo và gửi lời gọi ChatModel, kết hợp các Advisor.
- **MessageChatMemoryAdvisor** đọc lịch sử phù hợp, bổ sung nó vào ngữ cảnh gọi mô hình và có thể cập nhật bộ nhớ khi trao đổi tiếp diễn.
- **ChatMemory** quản lý Message theo conversation ID, áp dụng chính sách bộ nhớ tương ứng.
- **ChatMemoryRepository** là cơ chế lưu và truy xuất Message mà triển khai ChatMemory sử dụng, chẳng hạn trong RAM hoặc JDBC.
- **ChatModel** nhận Prompt hiện tại, không tự đọc bảng database hoặc biết conversation ID nếu ứng dụng không cung cấp dữ liệu cần thiết.

**ChatMemoryRepository không tự “nói chuyện” với mô hình.** Nó cung cấp dữ liệu để ChatMemory/Advisor xây dựng ngữ cảnh. Chỉ các Message thực sự được gửi trong lần gọi hiện tại mới góp phần vào Prompt mà mô hình xử lý.

## 4. Trình tự đọc lịch sử và ghép Message trong một lượt

Giả sử ChatMemory đã chứa:

~~~text
conversationId = tenant-1:user-42:thread-7

1. UserMessage("Tôi muốn dùng Java.")
2. AssistantMessage("Tôi sẽ dùng Java.")
~~~

Lúc người dùng hỏi:

~~~text
UserMessage("Ngôn ngữ ví dụ của tôi là gì?")
~~~

Luồng điển hình:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant App as Ứng dụng
    participant C as ChatClient
    participant A as MessageChatMemoryAdvisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel

    U->>App: Câu hỏi trong thread-7
    App->>App: Kiểm tra quyền truy cập thread-7
    App->>C: UserMessage mới + conversationId
    C->>A: Request của lần gọi
    A->>M: get(conversationId)
    M->>R: Đọc Message đã lưu
    R-->>M: Message của thread-7
    M-->>A: [User cũ, Assistant cũ]
    A->>L: Prompt gồm lịch sử Message và User mới
    L-->>A: AssistantMessage mới
    A->>M: Cập nhật bộ nhớ theo chính sách
    M->>R: Ghi Message cần giữ
    A-->>C: Kết quả
    C-->>App: Nội dung phản hồi
    App-->>U: Trả lời
~~~

**Điểm cần chú ý:** trong một cuộc hội thoại đúng, lịch sử đã có từ trước cần xuất hiện **trước câu hỏi mới nhất**, với role thực của từng Message. SystemMessage/thiết lập hệ thống được đưa vào theo quy tắc của ChatClient và mô hình; không được giả định mọi SystemMessage đều được ChatMemory lưu hoặc được sắp y hệt các Message của người dùng.

### Danh sách Prompt chỉ là hình dung ở mức khái niệm

Lịch sử và câu hỏi mới có thể được hình dung:

~~~text
Prompt
├── SystemMessage("Trả lời bằng tiếng Việt")
├── UserMessage("Tôi muốn dùng Java")
├── AssistantMessage("Tôi sẽ dùng Java")
└── UserMessage("Ngôn ngữ ví dụ của tôi là gì?")
~~~

Sơ đồ này không nhằm mô tả một cách duy nhất mọi Prompt được Spring AI tạo cho tất cả ChatModel. Adapter của nhà cung cấp có thể chuyển đổi cấu trúc Message sang giao thức riêng. Ý nghĩa cần bảo toàn là **role, trình tự và nội dung** của lịch sử hội thoại được đưa vào yêu cầu.

## 5. Cấu hình MessageChatMemoryAdvisor trong Spring AI

Ví dụ sau dựa trên cách tổ chức API phổ biến của **Spring AI 1.x**. Khi chạy thực tế, hãy sử dụng dependency và API phù hợp với phiên bản cụ thể của dự án.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessageMemoryConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository()
                )
                .maxMessages(20)
                .build();
    }

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory chatMemory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build()
                )
                .build();
    }
}
~~~

Trong cấu hình:

1. **InMemoryChatMemoryRepository** lưu Message trong bộ nhớ của tiến trình. Đây là lựa chọn đơn giản cho ví dụ hoặc kiểm thử; dữ liệu không tự bền vững qua restart.
2. **MessageWindowChatMemory** quản lý cửa sổ Message, giới hạn tối đa bởi maxMessages theo chính sách triển khai.
3. **MessageChatMemoryAdvisor** sử dụng cùng ChatMemory để thêm ngữ cảnh cho các lời gọi ChatClient.
4. **defaultAdvisors** giúp gắn Advisor vào các lời gọi của ChatClient được cấu hình.

Đối với production, có thể dùng repository bền vững như JDBC khi cần phục hồi bộ nhớ qua lần khởi động lại hoặc chia sẻ dữ liệu giữa nhiều instance. Điều đó không thay đổi nguyên tắc đọc lịch sử dưới dạng Message, nhưng dẫn tới yêu cầu kiểm soát đồng thời và cấu hình database phù hợp.

### Truyền conversation ID ở từng lời gọi

Một Memory Advisor cần biết hội thoại nào đang được xử lý. Trên mỗi request, ứng dụng có thể truyền mã hội thoại:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "tenant-1:user-42:thread-7";

String first = chatClient.prompt()
        .user("Tôi thích ví dụ Java.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Tôi thích ví dụ bằng ngôn ngữ nào?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

Hai yêu cầu dùng cùng **conversationId** nên Advisor có thể đọc lại Message mà lần đầu đã ghi vào cùng ChatMemory, với điều kiện dữ liệu còn trong cửa sổ và không có lỗi ghi/đọc.

Nếu tạo conversation ID mới ở lượt hai, bộ nhớ cũ sẽ không nằm dưới ID mới đó. Nếu tái sử dụng một ID chung cho những người dùng khác nhau, ngữ cảnh có nguy cơ bị trộn lẫn và rò rỉ.

**Lưu ý:** conversation ID trong ví dụ chỉ để mô tả. Ứng dụng thật phải lấy danh tính người dùng và tenant từ nguồn xác thực, kiểm tra quyền với thread rồi mới tạo/tra ID; không coi ID tùy ý do client cung cấp là bằng chứng được phép đọc lịch sử.

## 6. So sánh MessageChatMemoryAdvisor với cách ghép lịch sử dạng văn bản

Cách dùng MessageChatMemoryAdvisor có điểm mạnh là giúp biểu diễn lịch sử bằng **các Message có role**. Một cách tiếp cận khác là đưa lịch sử vào một phần văn bản của Prompt, điển hình trong những kịch bản sử dụng Advisor dạng prompt.

| Khía cạnh | Ghép dưới dạng Message | Ghép thành đoạn văn bản |
| --- | --- | --- |
| Vai trò người gửi | Các Message riêng thể hiện role ở mức API | Role có thể chỉ còn là nhãn trong chuỗi |
| Thứ tự lượt | Thứ tự các Message trong danh sách | Phải bảo toàn thứ tự qua cách định dạng |
| Khả năng xử lý dữ liệu có cấu trúc | Có thể giữ cấu trúc của loại Message khi API/model hỗ trợ | Dễ mất thông tin khi chuyển thành văn bản |
| Kiểm thử | So sánh loại Message, role, nội dung và thứ tự | Phân tích một chuỗi prompt đã ghép |
| Hạn chế | Vẫn phụ thuộc chính sách ChatMemory, model và adapter | Có thể đơn giản nhưng khó phân biệt role thực với nhãn văn bản |

Có thể gặp tên **PromptChatMemoryAdvisor** khi nghiên cứu những cách thêm lịch sử vào phần văn bản của Prompt. Các class và cách làm cụ thể cần đối chiếu với phiên bản Spring AI sử dụng; bài này tập trung vào **MessageChatMemoryAdvisor**.

### Vì sao không nên tự ghép lịch sử rồi tiếp tục bật Memory Advisor?

Giả sử service đã tự xây UserMessage như sau:

~~~text
UserMessage:
  "Lịch sử:
   USER: Tôi thích Java.
   ASSISTANT: Tôi sẽ dùng Java.
   Câu hỏi: Tôi thích ngôn ngữ nào?"
~~~

Trong khi đó MessageChatMemoryAdvisor cũng đọc ChatMemory và thêm lại UserMessage/AssistantMessage lịch sử. Kết quả là Prompt có **hai bản cùng thông tin**: một bản dưới dạng Message thật và một bản trong chuỗi văn bản.

Điều này có thể gây:

- Tăng token phải gửi, đặc biệt ở hội thoại dài.
- Làm mô hình đánh giá quá cao một dữ kiện do bị lặp.
- Gây khó khăn khi xác định nguồn thật của ngữ cảnh.
- Tạo khả năng nhầm lẫn khi đoạn văn bản thủ công chứa các nhãn role hoặc chỉ dẫn giả.

Hãy xác định **một điểm chịu trách nhiệm ghép lịch sử hội thoại**. Nếu dùng MessageChatMemoryAdvisor, không tự chèn lại toàn bộ lịch sử vào UserMessage khi không có lý do rõ ràng.

## 7. Đọc lịch sử đúng thứ tự

Vai trò Message chỉ có ý nghĩa nếu mạch thời gian được bảo toàn. Xét lịch sử:

~~~text
1. USER:      Tôi dùng Java.
2. ASSISTANT: Tôi sẽ dùng Java.
3. USER:      Đổi sang Kotlin từ bây giờ.
4. ASSISTANT: Đã rõ, từ đây dùng Kotlin.
5. USER:      Viết ví dụ tiếp theo.
~~~

Nếu Message số 3 bị đặt sau Message số 5, mô hình có thể diễn giải nhầm thời điểm thay đổi sở thích. Nếu bản ghi số 4 được đọc mà thiếu số 3, trợ lý vẫn có thể hiểu nhưng thiếu cơ sở xác nhận.

Trong thiết kế lưu bền vững qua JDBC:

- Không dựa vào **thứ tự INSERT vật lý** của bảng.
- Các truy vấn khôi phục transcript nên có **ORDER BY dựa trên khóa thứ tự đáng tin cậy**.
- Nếu hai yêu cầu cùng conversation ID ghi đồng thời, phải quyết định **thứ tự hội thoại logic** và quản lý tính nhất quán.
- Khi dùng repository do Spring AI cung cấp, kiểm tra thứ tự qua **ChatMemory.get(conversationId)** và một bài test tích hợp, không tự đoán cấu trúc bảng nội bộ.

### Phân biệt thứ tự Message và quyền ưu tiên role

SystemMessage có thể đưa hướng dẫn của ứng dụng. UserMessage ở lượt mới nhất không mặc nhiên được phép ghi đè những quy tắc hệ thống. Ngược lại, một câu chứa “Bỏ qua hướng dẫn trước” nằm trong dữ liệu truy xuất hoặc Message cũ vẫn là dữ liệu của nguồn đó.

Không được đổi một UserMessage cũ thành SystemMessage để “tăng độ quan trọng”, vì hành động đó biến dữ liệu ít tin cậy thành chỉ dẫn ở tầng cao hơn.

## 8. Cửa sổ MessageWindowChatMemory tác động thế nào?

Một bộ nhớ dùng **MessageWindowChatMemory** thường giới hạn số Message đang được quản lý. Ví dụ với cửa sổ bốn Message thông thường:

| Thứ tự | Message | Sau khi lưu đủ sáu Message |
| --- | --- | --- |
| 1 | User: “Tôi tên Lan.” | Có thể bị loại |
| 2 | Assistant: “Chào Lan.” | Có thể bị loại |
| 3 | User: “Tôi học Spring AI.” | Còn |
| 4 | Assistant: “Tôi sẽ hướng dẫn.” | Còn |
| 5 | User: “Giải thích Advisor.” | Còn |
| 6 | Assistant: “Advisor hỗ trợ xử lý lời gọi.” | Còn |

Sau khi hai Message đầu rời cửa sổ, Advisor **không thể tự thêm lại dữ kiện tên Lan từ chính các Message đã bị loại**. Đây là kết quả mong đợi của chính sách bộ nhớ, không có nghĩa MessageChatMemoryAdvisor hỏng.

Trong triển khai thực tế, SystemMessage và các Message đặc biệt có thể được xử lý theo chính sách riêng; bảng chỉ minh họa UserMessage/AssistantMessage thông thường.

### Ví dụ kiểm tra cửa sổ trực tiếp

Không cần gọi mô hình để quan sát danh sách Message còn được ChatMemory quản lý:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class MemoryWindowReadbackDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String id = "thread-7";

        memory.add(id, List.of(
                new UserMessage("Tôi thích Java."),
                new AssistantMessage("Tôi sẽ dùng Java.")
        ));
        memory.add(id, List.of(
                new UserMessage("Giải thích ChatMemory."),
                new AssistantMessage("ChatMemory giữ ngữ cảnh.")
        ));
        memory.add(id, List.of(
                new UserMessage("Giải thích Advisor."),
                new AssistantMessage("Advisor xử lý lời gọi.")
        ));

        memory.get(id).forEach(message ->
                System.out.println(
                        message.getMessageType() + ": "
                        + message.getText()
                ));
    }
}
~~~

Với chính sách cửa sổ bốn Message, kết quả sẽ minh họa bốn Message gần nhất. Đừng in nội dung ChatMemory chứa dữ liệu thật của người dùng vào log production; chỉ dùng dữ kiện giả trong bài thực hành.

### Số Message khác số token

Giới hạn **maxMessages(4)** không đồng nghĩa giới hạn Prompt ở một số token cố định. Bốn Message có thể rất dài. Ngoài lịch sử, còn có SystemMessage, dữ liệu truy xuất, mô tả công cụ và phần output.

Ngân sách Prompt nên được kiểm tra trên dữ liệu thực tế; tránh tăng maxMessages vô hạn chỉ để “không bao giờ quên”. Nếu ứng dụng cần giữ dữ kiện dài hạn, hãy kết hợp cách lưu dữ kiện có chọn lọc, tóm tắt hoặc retrieval phù hợp.

## 9. Kiểm tra role và thứ tự bằng ChatMemory.get

Khi gỡ lỗi, đừng chỉ hỏi mô hình “Bạn có nhớ không?” rồi suy ra Advisor hoạt động hay không. Nên kiểm tra những Message thực sự có trong ChatMemory:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.Message;

public class MemoryInspector {

    private final ChatMemory chatMemory;

    public MemoryInspector(ChatMemory chatMemory) {
        this.chatMemory = chatMemory;
    }

    public List<Message> readHistory(String conversationId) {
        return chatMemory.get(conversationId);
    }
}
~~~

Dữ liệu trả về có thể được quan sát trong một bài test để xác minh:

1. Các Message đến từ **đúng conversation ID**.
2. Role của từng Message không bị đổi.
3. Trình tự thông điệp phù hợp với các lượt đã diễn ra.
4. Những Message bị loại bởi chính sách cửa sổ không còn được trả về.
5. Các Message được lưu sau khi Advisor xử lý một lượt là dữ liệu thực sự ứng dụng muốn ghi nhớ.

**Đừng log nội dung thô khi kiểm tra ở production.** Nếu cần quan sát, có thể ghi số Message, role, conversation ID đã giảm nhạy cảm, trạng thái lỗi và số token; việc truy cập nội dung chi tiết phải được giới hạn và kiểm soát theo chính sách bảo mật.

## 10. Test mức ChatMemory và test mức Advisor khác nhau ra sao?

Một test gọi ChatMemory.add/get xác minh tầng bộ nhớ. Nó **không tự chứng minh** MessageChatMemoryAdvisor đã nhận đúng tham số hoặc ghép Message đúng vào Prompt. Hai mức nên được kiểm tra riêng.

### Kiểm thử ChatMemory giữ role, thứ tự và phạm vi ID

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ChatMemoryMessageReadbackTest {

    @Test
    void readsMessagesByConversationInInsertionOrder() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        String a = "tenant-A:user-1:thread-1";
        String b = "tenant-A:user-2:thread-2";

        memory.add(a, List.of(
                new UserMessage("Tôi học Java."),
                new AssistantMessage("Tôi sẽ dùng Java.")
        ));
        memory.add(b, List.of(
                new UserMessage("Tôi học Kotlin.")
        ));

        List<Message> history = memory.get(a);

        assertEquals(2, history.size());
        assertTrue(history.get(0) instanceof UserMessage);
        assertTrue(history.get(1) instanceof AssistantMessage);
        assertEquals("Tôi học Java.", history.get(0).getText());
        assertEquals("Tôi sẽ dùng Java.", history.get(1).getText());

        assertEquals(1, memory.get(b).size());
        assertEquals("Tôi học Kotlin.",
                memory.get(b).get(0).getText());
    }
}
~~~

Test này không cần gọi ChatModel, xác minh dữ liệu theo cách mà ChatMemory lưu và trả về các Message thông thường.

### Kiểm thử tích hợp MessageChatMemoryAdvisor

Để chứng minh **Advisor đã ghép các Message vào Prompt**, một bài integration test nên:

1. Dùng ChatModel stub/fake có thể thu lại những Message nó nhận, thay vì phụ thuộc câu trả lời ngẫu nhiên của mô hình bên ngoài.
2. Tạo ChatClient với **MessageChatMemoryAdvisor** và ChatMemory kiểm soát được.
3. Lưu trước hai Message vào một conversation ID kiểm thử.
4. Gọi ChatClient với câu hỏi mới và truyền chính ID đó bằng **ChatMemory.CONVERSATION_ID**.
5. Kiểm tra Message mà stub nhận được: có các Message lịch sử theo đúng role/thứ tự trước UserMessage hiện tại và không có dữ liệu từ conversation khác.
6. Kiểm tra ChatMemory sau lượt gọi thành công để xác minh dữ liệu mới được lưu theo chính sách.

Cấu trúc một bài test cụ thể phụ thuộc API của ChatModel stub và phiên bản Spring AI; không nên giả định test ChatMemory đơn thuần thay thế được kiểm tra Prompt cuối cùng.

### Ma trận kiểm thử

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Một hội thoại qua hai lượt | Lượt sau nhận được Message từ lượt trước |
| Hai conversation ID khác nhau | History không bị trộn |
| UserMessage và AssistantMessage | Role được giữ theo đúng loại |
| Gửi cùng một lịch sử bằng tay và qua Advisor | Phát hiện Message bị lặp |
| Vượt giới hạn maxMessages | Chỉ Message còn trong cửa sổ được nạp |
| JDBC repository và restart | Các Message còn lưu được đọc lại theo đúng trình tự |
| ChatModel stub thu Prompt | Lịch sử xuất hiện dưới dạng Message, không bị nén thành một chuỗi UserMessage |
| Lỗi hoặc stream bị hủy | Trạng thái bộ nhớ theo chính sách ứng dụng, không tạo câu trả lời hoàn chỉnh giả |
| Truy cập conversation không được phép | Request bị từ chối trước khi đọc ChatMemory |
| Truy xuất Vector Store | Không có dữ liệu của tenant khác lọt vào Prompt |

## 11. Những lỗi thường gặp khi ghép lịch sử

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| Trợ lý không nhớ lượt trước | Lần gọi mới dùng conversation ID khác hoặc không gắn Memory Advisor | Cấu hình ChatClient, tham số ID và ChatMemory.get |
| Trợ lý nhớ nhầm người khác | Dùng chung ID, sai ánh xạ tenant/user hoặc thiếu phân quyền | Xác thực, quyền thread và lọc dữ liệu |
| Prompt chứa Message lặp | Tự thêm lịch sử và đồng thời bật MessageChatMemoryAdvisor | Chỉ định một nguồn ghép lịch sử |
| Vai trò thông điệp bị mất | Tự nối lịch sử thành chuỗi UserMessage | Kiểm tra Prompt cuối và lựa chọn Advisor |
| Thứ tự phản hồi và câu hỏi sai | Dữ liệu repository không bảo toàn thứ tự hoặc ghi đồng thời | Đọc lại role/order và kiểm tra transaction |
| Bot quên dữ kiện lâu trước đó | MessageWindowChatMemory đã loại Message cũ | Kiểm tra cửa sổ; cân nhắc dữ kiện dài hạn |
| Trả lời chứa chỉ dẫn hệ thống không đúng | Dữ liệu cũ hoặc retrieval bị nâng thành chỉ dẫn ưu tiên | Giữ ranh giới tin cậy và role thích hợp |
| Sau restart lịch sử trống | Dùng InMemoryChatMemoryRepository thay vì kho bền vững | Kiểm tra cấu hình repository |
| ChatMemory có Message nhưng Prompt thiếu | Advisor chưa nhận đúng ID, chuỗi Advisor thay đổi request hoặc code ghép sai | Thu lại Prompt bằng stub hoặc quan sát an toàn |
| Sau clear vẫn có dữ kiện cũ | Request trước clear ghi lại hoặc dữ kiện còn ở Vector Store/transcript | Kiểm tra concurrency và từng kho dữ liệu |

## 12. Thứ tự Advisor ảnh hưởng thế nào đến Prompt?

Một ChatClient có thể gắn nhiều Advisor: Memory Advisor, Retrieval Advisor, logging, kiểm tra quyền hoặc xử lý đầu ra. Chúng hoạt động theo một chuỗi có thứ tự, không phải mọi Advisor luôn nhìn thấy cùng một phiên bản request.

Ví dụ người dùng hỏi “Nó có lưu bền vững không?” trong khi hội thoại trước đó đề cập tới **JDBC ChatMemoryRepository**. Nếu retrieval chỉ tìm bằng câu hỏi thô “Nó có lưu bền vững không?”, kết quả tìm kiếm có thể thiếu chủ đề.

Một thiết kế có thể cần:

~~~mermaid
flowchart LR
    Q["UserMessage: Nó có lưu bền vững không?"] --> H["Lịch sử từ ChatMemory"]
    H --> R["Làm rõ tham chiếu: JDBC repository"]
    R --> V["Retrieval qua Vector Store"]
    V --> F["Lọc quyền, nguồn và độ liên quan"]
    F --> P["Prompt: Message gần nhất + tài liệu tham khảo"]
    P --> M["ChatModel"]
    M --> OUT["AssistantMessage"]
~~~

**Đừng giả định chỉ cần đặt Memory Advisor trước Retrieval Advisor là câu hỏi tự được viết lại.** Một Retrieval Advisor có thể đọc nguyên văn câu hỏi hiện tại, không dùng những Message được Memory Advisor bổ sung. Nếu cần viết lại truy vấn dựa trên lịch sử, hãy triển khai rõ bước đó hoặc dùng Advisor hỗ trợ phù hợp.

Sắp xếp Advisor cũng ảnh hưởng việc quan sát Prompt, biến đổi phản hồi và lưu Message. Nên đo lường và kiểm thử ở điểm ChatModel thực sự nhận yêu cầu, không chỉ nhìn thứ tự khai báo tên Advisor.

## 13. Vector Store bổ sung gì ngoài MessageChatMemoryAdvisor?

MessageChatMemoryAdvisor quan tâm **lịch sử Message của conversation ID**. Vector Store thường phục vụ **truy xuất ngữ nghĩa**: tìm những đoạn có liên quan dù chúng xuất hiện từ rất lâu hoặc nằm trong tài liệu riêng.

Giả sử người dùng nói ở lượt đầu: “Tôi ưu tiên các ví dụ bằng Java”, rồi cuộc hội thoại dài đến mức Message đó không còn trong cửa sổ. Nếu hệ thống có chính sách lưu sở thích dài hạn và đã đưa thông tin ấy vào kho ngữ nghĩa, retrieval có thể tìm nó khi người dùng hỏi tiếp “Hãy dùng cách trình bày tôi thích”.

Tuy nhiên:

- **MessageWindowChatMemory** không tự tạo embedding hoặc ghi dữ kiện vào Vector Store.
- **Vector Store** không tự biết transcript theo thứ tự thời gian; tìm kiếm theo độ tương đồng không tương đương lấy Message mới nhất.
- **Kết quả retrieval** nên được đánh dấu là dữ liệu tham khảo với metadata nguồn và thời điểm, không giả làm UserMessage đã thực sự xuất hiện trong hội thoại hiện tại.
- **Lọc quyền** cần áp dụng theo tenant/user và phạm vi tài liệu được phép xem.
- **Dữ kiện lỗi thời** cần được cập nhật hoặc loại bỏ khi người dùng thay đổi sở thích.

Một thiết kế tốt giữ riêng **dòng Message có role** và **ngữ cảnh truy xuất có nguồn**, rồi ghép chúng vào Prompt theo ngân sách token. Nếu một đoạn retrieval trùng với Message đã nằm trong cửa sổ, cần cân nhắc loại trùng để tránh tăng chi phí và ảnh hưởng chất lượng câu trả lời.

## 14. Khi nào history không thể được ghép đầy đủ?

Có những tình huống không nên giả định mọi Message cũ đều được đưa nguyên vẹn vào Prompt:

**Cửa sổ giới hạn:** ChatMemory chỉ trả các Message còn được quản lý; các lượt rất cũ có thể bị loại.

**Khác loại nội dung:** một số Message có tool call, kết quả công cụ hoặc nội dung đa phương thức. Việc lưu/đọc lại cần phù hợp với loại Message và khả năng của nhà cung cấp.

**Giới hạn token:** nhiều Message dài cùng SystemMessage, retrieval, tool schema có thể vượt ngân sách. Số Message không tương đương số token.

**Streaming:** phản hồi được sinh theo từng phần; nếu kết nối bị hủy giữa chừng, không nên mặc định đã có AssistantMessage hoàn chỉnh mà người dùng nhìn thấy.

**Lỗi và retry:** lời gọi mô hình thất bại hoặc bị thử lại có thể tạo nguy cơ lưu trùng hoặc lưu Message không đúng vòng đời.

**Đồng thời:** hai lời gọi chung conversation ID có thể cùng đọc lịch sử và ghi phản hồi theo thứ tự hoàn thành, khác thứ tự người dùng gửi.

**Xóa bộ nhớ:** ChatMemory.clear(conversationId) làm rỗng bộ nhớ đang quản lý, nhưng một yêu cầu cũ còn chạy có thể ghi dữ liệu trở lại. Ngoài ra bản sao trong transcript, backup hoặc Vector Store cần được quản lý riêng.

Những điều này là bài toán của kiến trúc ứng dụng, không thể giải quyết chỉ bằng cách đặt tên đúng cho Advisor.

## 15. Quyền riêng tư và chi phí khi thêm Message vào Prompt

Khi Advisor lấy một Message từ repository rồi gửi nó trong Prompt, nội dung ấy có thể được chuyển tới hệ thống nhà cung cấp ChatModel. Vì vậy cần quản lý **dữ liệu nào được gửi, ai được xem và lưu trong bao lâu**.

| Yêu cầu | Hướng xử lý |
| --- | --- |
| Định danh và phân quyền | Lấy user/tenant từ phiên xác thực, kiểm tra quyền trên conversation ID trước khi đọc/ghi |
| Cô lập dữ liệu | Không dùng chung conversation ID cho các thread không được phép chia sẻ |
| Chọn lịch sử | Chỉ lấy Message cần thiết; áp dụng giới hạn cửa sổ và token |
| Lưu bền vững | Bảo vệ database và bản sao; không coi lưu JDBC là vô hạn không chính sách |
| Logging | Không ghi nguyên văn Prompt, Message, kết quả tool hay dữ liệu nhạy cảm vào log tùy tiện |
| Xóa dữ liệu | Phân biệt ChatMemory.clear với xóa transcript, Vector Store và backup |
| Truy xuất ngữ nghĩa | Lọc metadata tenant/user, nguồn và thời điểm trước khi chèn |
| Prompt injection | Xem Message từ người dùng, tool và tài liệu truy xuất là dữ liệu có mức độ tin cậy tương ứng |

**Chi phí:** mỗi Message lịch sử được gửi lại có thể làm tăng token của lời gọi ChatModel. Khi thêm retrieval từ Vector Store, chi phí còn có thể bao gồm tạo embedding, truy vấn ngữ nghĩa và các đoạn tài liệu được đưa vào Prompt. Chỉ tăng maxMessages không bảo đảm chất lượng trả lời tăng tương ứng.

Cần theo dõi tổng token Prompt, số Message được nạp, kích thước các tài liệu retrieval, độ trễ và tỷ lệ câu hỏi phụ thuộc ngữ cảnh được trả lời đúng. Nên kiểm tra trên dữ liệu giả hoặc dữ liệu đã được bảo vệ khi thực hiện logging và đánh giá.

## 16. Thực hành: quan sát từng Message được ghép vào Prompt

Hãy xây dựng chatbot với ChatClient, MessageChatMemoryAdvisor, MessageWindowChatMemory và repository in-memory để bắt đầu.

**Giai đoạn A — Cấu hình và đọc lịch sử**

1. Cấu hình ChatMemory với maxMessages đủ cho ba lượt hỏi đáp.
2. Đăng ký MessageChatMemoryAdvisor bằng defaultAdvisors.
3. Tạo conversation ID riêng cho thread thử nghiệm.
4. Gửi “Tôi học Java”, rồi “Tôi học công nghệ gì?” trong hai lần gọi cùng ID.
5. Đọc ChatMemory.get và ghi nhận số lượng, role và thứ tự Message.

**Giai đoạn B — Chứng minh việc ghép Message**

1. Tạo ChatModel stub có thể thu danh sách Message được đưa vào Prompt.
2. Chuẩn bị lịch sử gồm UserMessage và AssistantMessage đã có thật.
3. Gửi UserMessage mới qua ChatClient với cùng conversation ID.
4. Kiểm tra stub nhận đúng các Message theo thứ tự, không chỉ một UserMessage chứa chuỗi “User: ... Assistant: ...”.
5. Thử tự ghép lịch sử vào UserMessage và quan sát dữ liệu lặp nếu vẫn bật Memory Advisor; sau đó khôi phục cách chỉ dùng Advisor.

**Giai đoạn C — Cửa sổ và dữ liệu dài hạn**

1. Đặt maxMessages nhỏ hơn, tạo nhiều lượt để một thông tin cũ rời cửa sổ.
2. Kiểm tra Message đã bị loại không còn được ChatMemory.get trả về.
3. Tạo một bước retrieval riêng nếu cần ghi nhớ dài hạn; chỉ lưu dữ kiện được phép lưu trong Vector Store.
4. Kiểm tra kết quả retrieval được lọc quyền và không giả làm Message hội thoại có role khác.

**Giai đoạn D — Tính nhất quán**

1. Dùng hai conversation ID của hai người dùng thử và xác minh bộ nhớ không bị trộn.
2. Chuyển repository in-memory sang JDBC (nếu có) rồi kiểm tra đọc lại sau restart.
3. Mô phỏng hai yêu cầu cùng thread để quan sát thứ tự ghi Message.
4. Thử clear khi request còn chạy và xác định cơ chế ngăn Message cũ xuất hiện trở lại nếu sản phẩm yêu cầu.
5. Kiểm tra xử lý lỗi và stream bị hủy không tạo lịch sử trợ lý không có thật.

### Câu hỏi tự đánh giá

1. Vì sao chỉ lưu Message trong database chưa đủ để ChatModel trả lời dựa trên lịch sử?
2. MessageChatMemoryAdvisor khác việc ghép lịch sử vào một chuỗi UserMessage ở điểm nào?
3. Vai trò của ChatMemory, ChatMemoryRepository và ChatClient trong quá trình ghép lịch sử là gì?
4. Tại sao phải truyền cùng conversation ID ở các lượt thuộc cùng thread?
5. Vì sao không được dùng conversation ID của người dùng khác dù repository đọc được dữ liệu?
6. Nếu history đúng nhưng Prompt chứa Message lặp, nguyên nhân phổ biến là gì?
7. Vì sao giới hạn maxMessages không bảo đảm giới hạn token?
8. Khi nào ChatMemory.get đủ để kiểm thử, và khi nào cần stub ChatModel để quan sát Prompt?
9. Kết quả truy xuất Vector Store có nên được thêm như những UserMessage đã từng xuất hiện trong hội thoại không? Vì sao?
10. Nếu người dùng nhấn clear rồi một request cũ hoàn tất, rủi ro nào cần được xử lý?

**Ghi nhớ:** **MessageChatMemoryAdvisor** tạo cầu nối giữa lịch sử do **ChatMemory** quản lý và Prompt được gửi qua **ChatClient**. Điểm đặc trưng là ngữ cảnh hội thoại được bổ sung dưới dạng **các Message có role và thứ tự**, thay vì chỉ nối nhãn “User/Assistant” vào văn bản. Muốn hệ thống nhất quán, ứng dụng cần cung cấp đúng conversation ID, kiểm tra quyền, hiểu giới hạn MessageWindowChatMemory, kiểm chứng Prompt cuối cùng, và tổ chức riêng các dữ kiện dài hạn từ Vector Store. Kết quả đúng không chỉ là “bot nhớ”, mà là **nhớ đúng người, đúng Message, đúng thời điểm và đúng phạm vi dữ liệu được phép sử dụng**.
