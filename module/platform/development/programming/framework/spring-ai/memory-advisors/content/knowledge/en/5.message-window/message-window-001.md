# MessageWindowChatMemory và cơ chế giữ một cửa sổ hữu hạn

Trong ứng dụng hội thoại, mô hình cần một phần lịch sử để hiểu những câu như “ý đó nghĩa là gì?” hoặc “giải thích tiếp ví dụ trước”. Nhưng nếu gửi **toàn bộ các lượt chat từ đầu đến cuối**, prompt sẽ tăng dần theo thời gian, chi phí suy luận tăng và cuối cùng có thể vượt giới hạn ngữ cảnh của mô hình. **MessageWindowChatMemory** trong Spring AI cung cấp một cách đơn giản để chỉ duy trì một **cửa sổ hữu hạn các thông điệp gần đây**.

Bài học thuộc chương **Cửa sổ thông điệp** của module **SPRING_AI_MEMORY_ADVISORS**. Nội dung đặt MessageWindowChatMemory trong hệ thống quản lý ngữ cảnh gồm **ChatMemory**, **ChatMemoryRepository** và **Advisor** của **ChatClient**; đồng thời làm rõ giới hạn về số message, chất lượng ngữ cảnh, quyền riêng tư, chi phí và tính nhất quán. Khi cần nhớ thông tin dài hạn, ứng dụng có thể kết hợp thêm truy xuất ngữ nghĩa từ **Vector Store**, nhưng đó là một cơ chế bổ sung.

## 1. Mục tiêu học tập

Sau bài học, bạn sẽ có thể:

1. Giải thích cửa sổ thông điệp hữu hạn là gì và vì sao ứng dụng chat cần giới hạn lịch sử.
2. Phân biệt giới hạn theo **message**, theo **turn** và theo **token**.
3. Tạo **MessageWindowChatMemory** với **maxMessages** và một **ChatMemoryRepository**.
4. Dự đoán thông điệp nào được giữ lại khi lịch sử vượt kích thước cửa sổ.
5. Kết nối bộ nhớ cửa sổ với **ChatClient** qua **MessageChatMemoryAdvisor** và **conversation ID**.
6. Nhận ra các giới hạn của cửa sổ đối với system message, tool call, hội thoại đồng thời và nhu cầu lưu trữ dài hạn.
7. Chọn chính sách bộ nhớ phù hợp với chi phí, quyền truy cập và yêu cầu nghiệp vụ.

Kiến thức nền: Java, Spring Boot, cách gọi ChatClient và các vai trò thông điệp **SYSTEM**, **USER**, **ASSISTANT**, **TOOL**.

## 2. Cửa sổ hữu hạn giải quyết vấn đề gì?

Giả sử người dùng trao đổi 100 lượt, mỗi lượt gồm một **UserMessage** và một **AssistantMessage**. Chỉ riêng hội thoại đơn giản đó đã có khoảng **200 message**. Nếu mọi lần gọi ChatModel đều kèm toàn bộ lịch sử, lượng dữ liệu đầu vào có thể tăng đáng kể. Một câu hỏi ngắn ở lượt thứ 101 cũng có thể phải mang theo các cuộc trao đổi đã không còn liên quan.

Một **message window** giới hạn phần lịch sử đang được duy trì để phục vụ các lượt tiếp theo. Ví dụ đặt tối đa **6 message** cho hội thoại chỉ có các cặp USER–ASSISTANT:

~~~mermaid
flowchart LR
    A["U1"] --> B["A1"]
    B --> C["U2"]
    C --> D["A2"]
    D --> E["U3"]
    E --> F["A3"]
    F --> G["U4"]
    G --> H["A4"]
    subgraph W["Cửa sổ 6 message sau lượt 4"]
        C
        D
        E
        F
        G
        H
    end
~~~

Sau lượt 4, hai message cũ nhất (**U1**, **A1**) đã ra khỏi cửa sổ; **U2 → A4** còn nằm trong lịch sử hoạt động. Mô hình vẫn có thể trả lời câu hỏi dựa trên thông tin hiện diện trong các thông điệp còn giữ, nhưng **không thể được bảo đảm nhớ những chi tiết chỉ xuất hiện ở U1/A1**.

Cửa sổ có ba lợi ích thường gặp:

- **Giảm lịch sử được gửi vào prompt:** bớt dữ liệu cũ lặp lại ở những lần gọi mô hình tiếp theo.
- **Giới hạn tăng trưởng lịch sử hoạt động:** tránh để số message tăng vô hạn đối với một cuộc hội thoại.
- **Tạo chính sách dễ giải thích:** giới hạn được biểu diễn bằng một số nguyên rõ ràng, có thể cấu hình và kiểm tra.

Đổi lại, việc loại bỏ message cũ có thể làm mất các dữ kiện người dùng muốn sử dụng về sau. Cửa sổ hữu hạn là một chính sách **chọn ngữ cảnh gần**, không phải một dạng ghi nhớ dài hạn hoàn hảo.

## 3. Phân biệt message, turn và token

Đây là khác biệt quan trọng nhất khi cấu hình **maxMessages**:

| Đơn vị | Đại diện cho | Ví dụ | MessageWindowChatMemory giới hạn trực tiếp? |
|---|---|---|---|
| **Message** | Một thông điệp của SYSTEM, USER, ASSISTANT, TOOL… | “Tôi đang học Spring AI” của USER | **Có**, bằng `maxMessages` với cách xử lý đặc biệt cho SystemMessage |
| **Turn** | Một lần tương tác logic của người dùng với trợ lý | USER → ASSISTANT, hoặc USER → ASSISTANT(tool call) → TOOL → ASSISTANT | **Không**; một turn có thể chứa nhiều message |
| **Token** | Đơn vị mà mô hình xử lý khi tính độ dài và chi phí | Câu dài và đoạn code có thể chiếm rất nhiều token | **Không**; một message có thể ngắn hoặc rất dài |

Ví dụ hai cuộc hội thoại đều có **4 message**:

- Hội thoại A: bốn câu ngắn, tổng nội dung ít.
- Hội thoại B: một message chứa hàng nghìn dòng log và ba câu trả lời ngắn.

Cả hai đều có cùng số message, nhưng mức tiêu thụ token có thể chênh lệch rất lớn. Vì vậy, **`maxMessages(10)` không đồng nghĩa với 10 lượt và không đồng nghĩa với 10 token**. Để kiểm soát ngân sách thật sự, cần kết hợp giới hạn thông điệp với đo độ dài prompt, giới hạn đầu vào, thống kê token và chính sách xử lý dữ liệu quá dài.

## 4. MessageWindowChatMemory nằm ở đâu trong kiến trúc?

~~~mermaid
flowchart TD
    U["Người dùng gửi yêu cầu<br/>conversationId + nội dung"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A -->|"get(conversationId)"| M["MessageWindowChatMemory"]
    M <-->|"đọc / lưu cửa sổ"| R["ChatMemoryRepository"]
    A --> P["Prompt chứa ngữ cảnh được chọn"]
    P --> L["ChatModel"]
    L --> A
    A -->|"add(conversationId, các message mới)"| M
    A --> C
    C --> U
~~~

Vai trò của từng thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| **ChatMemory** | Giao diện ứng dụng dùng để thêm, lấy và xóa thông điệp theo conversation ID |
| **MessageWindowChatMemory** | Một triển khai ChatMemory áp dụng chính sách cửa sổ thông điệp hữu hạn |
| **ChatMemoryRepository** | Tầng lưu trữ mà ChatMemory sử dụng, chẳng hạn in-memory hoặc JDBC |
| **MessageChatMemoryAdvisor** | Kết nối việc lấy/lưu lịch sử với quá trình xử lý prompt của ChatClient |
| **ChatClient / ChatModel** | Tạo yêu cầu và gọi mô hình để sinh phản hồi |

**MessageWindowChatMemory quyết định thông điệp nào còn trong bộ nhớ hoạt động**; repository quyết định chúng được lưu ở đâu. Nếu dùng repository bền vững, bạn có thể giữ cửa sổ qua các lần khởi động ứng dụng. Tuy nhiên, **lưu bền vững một cửa sổ không biến nó thành kho lưu trữ toàn bộ lịch sử**: những message bị loại khỏi cửa sổ có thể không còn trong repository mà MessageWindowChatMemory quản lý.

### 4.1. Vai trò của `conversationId`

Các lời gọi sau thao tác trên **hai lịch sử độc lập**:

~~~java
memory.add("user-17:conversation-1", List.of(
        new UserMessage("Tôi thích ví dụ Java.")
));

memory.add("user-17:conversation-2", List.of(
        new UserMessage("Hãy giải thích bằng Kotlin.")
));
~~~

Trong bản demo, conversation ID được truyền bằng chuỗi để dễ theo dõi. Ở hệ thống thật, ID phải gắn với danh tính đã xác thực và quyền truy cập; người dùng không được đọc lịch sử của nhau chỉ bằng cách đoán một ID.

## 5. Cơ chế giữ cửa sổ của MessageWindowChatMemory

Với chuỗi USER–ASSISTANT thông thường, ta có thể hiểu quá trình thêm message theo các bước logic:

1. Từ **conversation ID**, lấy những message hiện có từ **ChatMemoryRepository**.
2. Thêm message mới vào cuối chuỗi lịch sử tương ứng.
3. Áp dụng giới hạn **maxMessages**, ưu tiên bỏ các thông điệp hội thoại cũ để giữ phần gần nhất.
4. Lưu lại tập message sau khi xử lý qua repository.
5. Khi yêu cầu kế tiếp đến, **get(conversationId)** trả về lịch sử hoạt động đang được lưu.

Để quan sát quy tắc cắt cửa sổ, giả sử **maxMessages = 4** và chỉ có USER/ASSISTANT, không có SYSTEM/TOOL:

| Thời điểm | Message mới thêm | Lịch sử đang được giữ | Message bị loại ở bước này |
|---|---|---|---|
| Bắt đầu | Chưa có | *(rỗng)* | — |
| Lượt 1 | U1, A1 | U1, A1 | — |
| Lượt 2 | U2, A2 | U1, A1, U2, A2 | — |
| Lượt 3 | U3, A3 | U2, A2, U3, A3 | U1, A1 |
| Lượt 4 | U4, A4 | U3, A3, U4, A4 | U2, A2 |

Nếu các message được thêm từng cái một và không theo cặp, cửa sổ cũng dịch chuyển từng message. Khi đó nó có thể bắt đầu bằng một **ASSISTANT** hoặc kết thúc bằng một **USER**; thuật toán giới hạn theo số message **không hứa bảo toàn nguyên vẹn từng turn**.

### 5.1. SystemMessage có cách xử lý đặc biệt

Trong thiết kế của **MessageWindowChatMemory**, thông điệp **SYSTEM** được ưu tiên duy trì khi phải cắt lịch sử, thay vì bị loại giống thông điệp đối thoại thông thường. Các SystemMessage có thể được xử lý khác với USER/ASSISTANT khi xuất hiện thông điệp hệ thống mới. Cụ thể, cách duy trì hoặc thay thế các system message nên được xác minh ở phiên bản Spring AI đang sử dụng, đặc biệt nếu ứng dụng thường xuyên thay đổi chỉ dẫn hệ thống.

Không nên coi `maxMessages = 4` là cam kết rằng **tổng số phần tử trả về luôn đúng tối đa bốn bất kể vai trò**. Chính sách dành riêng cho SystemMessage là một ngoại lệ cần tính đến. Cũng không nên đưa tất cả chính sách bảo mật vào những system message cũ có thể bị thay thế. Quy định cốt lõi cần được thiết lập nhất quán ở cấu hình prompt và lớp ứng dụng.

### 5.2. Khi có TOOL message hoặc media

Một lượt dùng công cụ có thể gồm:

~~~text
[USER]       Hỏi trạng thái đơn hàng
[ASSISTANT]  Yêu cầu gọi công cụ getOrderStatus
[TOOL]       Công cụ trả kết quả
[ASSISTANT]  Trả lời cuối cùng
~~~

Lượt này chiếm **bốn message** nếu toàn bộ chuỗi được đưa vào lịch sử. Việc cắt theo số message có thể khiến lịch sử chỉ còn một phần của chuỗi, chẳng hạn TOOL không còn yêu cầu gọi công cụ tương ứng. Cấu hình tool và Advisor quyết định những message trung gian nào thực sự được ghi vào ChatMemory; vì vậy phải kiểm tra trên phiên bản và luồng gọi cụ thể.

Với thông điệp chứa hình ảnh, âm thanh hoặc nội dung đa phương thức, giới hạn số message vẫn không trực tiếp kiểm soát kích thước media hoặc chi phí xử lý.

## 6. Thực hành cơ bản: tạo cửa sổ mà chưa gọi mô hình

Ví dụ sau tách riêng việc kiểm chứng cửa sổ khỏi kết nối mô hình AI. Các import/API minh họa theo dòng Spring AI 1.x:

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

public class MessageWindowDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String conversationId = "demo-001";

        memory.add(conversationId, List.of(
                new UserMessage("U1"),
                new AssistantMessage("A1")
        ));
        memory.add(conversationId, List.of(
                new UserMessage("U2"),
                new AssistantMessage("A2")
        ));
        memory.add(conversationId, List.of(
                new UserMessage("U3"),
                new AssistantMessage("A3")
        ));

        List<Message> window = memory.get(conversationId);
        window.forEach(message ->
                System.out.println(
                        message.getMessageType() + ": " + message.getText()
                ));
    }
}
~~~

**Kết quả kỳ vọng về mặt nội dung và thứ tự** (cách hiển thị tên enum vai trò phụ thuộc vào định dạng `toString()`):

~~~text
USER:      U2
ASSISTANT: A2
USER:      U3
ASSISTANT: A3
~~~

**A1 và U1 đã bị loại**; output thực tế chỉ gồm U2, A2, U3, A3. Nếu in ra một danh sách có sáu message, hãy kiểm tra bean memory, conversation ID và version API.

Với ví dụ này:

- Ba lần **add(...)** có tổng cộng sáu message đầu vào.
- Cửa sổ chỉ giữ bốn message mới nhất.
- Repository trong RAM giữ lịch sử theo conversation ID trong vòng đời tiến trình.
- Việc gọi **get(...)** không sinh câu trả lời AI; nó chỉ đọc lại các message.

### 6.1. Thử thay `maxMessages`

Thay 4 bằng 2, rồi dự đoán kết quả trước khi chạy. Với dữ liệu trên, hai message còn lại sẽ là **U3** và **A3**. Thay 4 bằng 5 sẽ giữ **A1, U2, A2, U3, A3**; điều đó cho thấy ranh giới cửa sổ có thể rơi giữa một cặp hỏi–đáp.

Không nên dựa vào `maxMessages` lẻ như 5 để tự động giữ “hai lượt rưỡi”; đơn vị của chính sách vẫn là message. Nếu nghiệp vụ cần luôn giữ nguyên một turn đầy đủ, ứng dụng phải tự định nghĩa cách nhóm và chọn turn.

### 6.2. Xóa lịch sử của một cuộc hội thoại

~~~java
memory.clear("demo-001");
System.out.println(memory.get("demo-001").size()); // 0
~~~

`clear(conversationId)` dùng để xóa các message của cuộc hội thoại tương ứng khỏi ChatMemory đang cấu hình. Nó không tự động xóa bản sao trong log, backup, bảng audit hoặc chỉ mục Vector Store mà ứng dụng có thể đã tạo riêng.

## 7. Đưa cửa sổ vào ứng dụng Spring Boot

Trong ứng dụng thực tế, nên cấu hình số message qua property riêng và quản lý đối tượng bộ nhớ bằng Spring Bean, tránh mỗi HTTP request lại tạo một **InMemoryChatMemoryRepository** mới.

### 7.1. Cấu hình

**application.yml**:

~~~yaml
app:
  chat:
    memory:
      max-messages: 8
~~~

Prefix `app.chat.memory` do **ứng dụng tự định nghĩa**, không phải property tự động điều khiển MessageWindowChatMemory của Spring AI. Ta sẽ đọc nó bằng `@ConfigurationProperties`.

**WindowProperties.java**:

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.chat.memory")
public record WindowProperties(int maxMessages) {
    public WindowProperties {
        if (maxMessages <= 0) {
            throw new IllegalArgumentException(
                    "app.chat.memory.max-messages must be > 0");
        }
    }
}
~~~

**WindowMemoryConfiguration.java**:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(WindowProperties.class)
public class WindowMemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(
            ChatMemoryRepository repository,
            WindowProperties properties) {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(repository)
                .maxMessages(properties.maxMessages())
                .build();
    }
}
~~~

Trong ví dụ này, Spring giữ một repository bean và một ChatMemory bean để các request cùng sử dụng. Nếu project đã có bean `ChatMemoryRepository` do một starter khác cấu hình tự động, cần tránh khai báo trùng hoặc chọn chính xác bean mong muốn.

### 7.2. Tích hợp MessageChatMemoryAdvisor với ChatClient

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatClientConfiguration {

    @Bean
    ChatClient chatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(memory).build())
                .build();
    }
}
~~~

**ChatModel** đến từ model starter mà dự án đã chọn. Đoạn cấu hình trên dùng một bean ChatModel; nếu có nhiều model bean, cần chỉ định mô hình được sử dụng.

**ConversationService.java**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ChatClient chatClient;

    public ConversationService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String message) {
        return chatClient.prompt()
                .system("Bạn hỗ trợ học Java và Spring AI bằng tiếng Việt.")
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

Khi gọi `ask("conv-01", ...)` nhiều lần, Advisor sử dụng cùng một lịch sử của **conv-01**. Nếu dùng `conv-02`, lịch sử hoạt động được tách biệt. **Chỉ thay conversation ID không phải là một cơ chế phân quyền**: API phải xác thực và kiểm tra quyền sở hữu trước khi dùng ID để truy cập bộ nhớ.

Đã cấu hình **MessageChatMemoryAdvisor** thì không nên viết thêm logic `memory.add(...)` cho chính cùng cặp USER–ASSISTANT nếu chưa kiểm soát chống ghi trùng. Trách nhiệm đọc/ghi ngữ cảnh nên có một điểm sở hữu rõ ràng.

### 7.3. Quan sát sự dịch chuyển của cửa sổ

Có thể thử năm lượt đơn giản trong cùng một conversation ID:

| Lượt | Nội dung yêu cầu | Mục tiêu quan sát |
|---|---|---|
| 1 | “Tôi đang học Java.” | Hình thành ngữ cảnh ban đầu |
| 2 | “Spring AI dùng để làm gì?” | Trợ lý sử dụng lịch sử gần |
| 3 | “Hãy nhớ ví dụ về ChatMemory.” | Tăng số message |
| 4 | “Giải thích tiếp.” | Kiểm tra tham chiếu tới lượt gần |
| 5 | “Tôi nói đã học ngôn ngữ gì ở lượt đầu?” | Kiểm tra khi thông tin đầu có thể đã ra khỏi cửa sổ |

Với cửa sổ 8 message và các lượt chỉ gồm USER–ASSISTANT, sau bốn lượt bộ nhớ có khoảng tám message; sau lượt thứ năm, cặp đầu có thể bị loại. Kết quả ngôn ngữ tự nhiên không đủ để khẳng định cửa sổ hoạt động đúng, vì mô hình có thể tự suy đoán; nên kiểm tra thêm `memory.get(conversationId)` tại điểm thích hợp hoặc dùng test có dữ liệu cố định.

## 8. Chọn giá trị maxMessages phù hợp

Không tồn tại một giá trị tối ưu cho mọi sản phẩm. Các câu hỏi sau giúp xác định giới hạn ban đầu:

| Câu hỏi | Tác động tới cấu hình |
|---|---|
| Người dùng thường hỏi nối tiếp bao nhiêu lượt? | Cần giữ đủ lịch sử gần để hiểu đại từ và tham chiếu |
| Một lượt thường có bao nhiêu message? | Tool call có thể chiếm nhiều vị trí cửa sổ |
| Có thường xuyên gửi code, log hay tài liệu dài không? | Cần đo token và giới hạn độ dài từng message |
| Có yêu cầu lưu lịch sử dài hạn hoặc audit không? | Cần kho dữ liệu riêng thay vì chỉ dựa vào cửa sổ |
| Có nhiều người dùng hoặc tenant không? | Phải cô lập lịch sử và kiểm soát quyền |
| Có nhiều request đồng thời trong một cuộc hội thoại không? | Cần chính sách thứ tự, retry và đồng bộ ghi |

Ví dụ khởi đầu để thử nghiệm:

- **4–6 message:** minh họa trực quan chính sách cắt cửa sổ; có thể làm mất ngữ cảnh nhanh.
- **10–20 message:** thử nghiệm với hội thoại ngắn hoặc trung bình; cần đo thực tế với kiểu message của ứng dụng.
- **Nhiều hơn:** có thể phù hợp với hội thoại dài, nhưng không mặc nhiên có lợi nếu nội dung lớn hoặc đã không liên quan.

Các giá trị trên chỉ là **gợi ý để đo thử**, không phải ngưỡng do Spring AI hoặc nhà cung cấp mô hình khuyến nghị chung. Chọn số cuối cùng dựa trên độ chính xác câu trả lời, token sử dụng, chi phí, độ trễ và dữ liệu thực tế.

## 9. Các giới hạn và tình huống dễ hiểu sai

### 9.1. Bộ nhớ cửa sổ không phải kho lưu trữ mọi cuộc trao đổi

Nếu MessageWindowChatMemory đã loại thông điệp cũ và repository lưu trạng thái cửa sổ đã xử lý, một repository JDBC cũng **không mặc nhiên lưu vĩnh viễn** các thông điệp cũ. Khi cần hiển thị toàn bộ lịch sử cho người dùng, xuất transcript hoặc phục vụ audit, cần tổ chức kho lưu trữ lịch sử độc lập với bộ nhớ ngữ cảnh dùng cho mô hình.

### 9.2. Cửa sổ không tự tóm tắt kiến thức

Message cũ bị loại sẽ không được biến thành bản tóm tắt tự động chỉ nhờ MessageWindowChatMemory. Nếu cần nhớ lâu dài như “người dùng thích các ví dụ Java”, có thể xây một bước **tóm tắt được kiểm soát**, lưu cấu trúc dữ liệu rõ ràng hoặc sử dụng **Vector Store** để truy xuất thông tin theo ngữ nghĩa.

Sử dụng Vector Store cần giới hạn dữ liệu theo người dùng/tenant, kiểm tra nguồn và thời điểm, thiết kế quyền xóa và tránh đưa mọi dữ liệu nhạy cảm vào embedding.

### 9.3. Giới hạn theo message không bảo đảm prompt không vượt token

Một UserMessage dài hàng nghìn từ vẫn có thể tiêu thụ nhiều token, cho dù cửa sổ chỉ giữ hai message. Ngoài `maxMessages`, cần kiểm soát kích thước đầu vào, theo dõi token thực tế do mô hình tính và quyết định cắt/tóm tắt dữ liệu khi gần ngưỡng.

### 9.4. Streaming, tool call và retry đòi hỏi chính sách lưu rõ ràng

Với streaming, nên xác định khi nào AssistantMessage là kết quả hoàn chỉnh trước khi đưa vào lịch sử. Với tool call, cần giữ tính hợp lệ của quan hệ yêu cầu–phản hồi công cụ nếu những message này được lưu. Retry có thể ghi trùng nếu ứng dụng lưu cùng một lượt nhiều lần.

Không giả định mọi message trung gian của tool call được **MessageChatMemoryAdvisor** tự động ghi lại ở mọi phiên bản hoặc cấu hình. Hãy kiểm chứng luồng thực tế nếu ứng dụng cần phát lại chính xác từng bước của công cụ.

### 9.5. Nhiều request đồng thời có thể làm lệch thứ tự

Hai request đọc cùng lịch sử cũ và ghi vào cùng conversation ID có thể làm mất cập nhật hoặc đảo thứ tự. Việc sử dụng JDBC repository không tự động biến các bước **đọc → bổ sung → cắt → ghi** thành một thao tác nguyên tử cho toàn bộ lượt. Cần cân nhắc xử lý tuần tự theo conversation ID, khóa, phiên bản ghi hoặc cơ chế nhất quán khác phù hợp với mức độ quan trọng của dữ liệu.

### 9.6. Quyền riêng tư và thời hạn lưu

Giới hạn cửa sổ có thể làm giảm lượng dữ liệu ở bộ nhớ hoạt động, nhưng **không thay thế chính sách bảo vệ dữ liệu**. Nội dung vẫn có thể xuất hiện trong log, bản sao lưu, hệ thống quan sát hoặc nhà cung cấp AI. Nên có chính sách không ghi secret vào log, lọc dữ liệu nhạy cảm, phân quyền truy cập, retention và xóa dữ liệu.

## 10. Kiểm tra và xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| ChatClient không nhớ lượt trước | Advisor chưa được đăng ký hoặc conversation ID thay đổi | Kiểm tra `defaultAdvisors`, tham số `ChatMemory.CONVERSATION_ID`, kết quả `memory.get(id)` |
| Cửa sổ có nhiều phần tử hơn dự đoán | Có SystemMessage được xử lý đặc biệt, hoặc đang xem danh sách ngoài memory | Kiểm tra loại message và nơi dữ liệu được lấy ra |
| Thông tin cũ mất sớm | `maxMessages` nhỏ; mỗi lượt có nhiều message hoặc tool call | Đếm message thực tế sau mỗi lượt, không đếm turn |
| Prompt vẫn quá dài | Chỉ giới hạn số message, không giới hạn token | Đo token, kích thước nội dung và lựa chọn tóm tắt |
| Restart là mất ngữ cảnh | Repository trong RAM | Chọn repository bền vững nếu cần giữ cửa sổ qua restart |
| Thông điệp xuất hiện hai lần | Advisor và code ứng dụng cùng lưu hoặc retry không idempotent | Thống nhất một điểm ghi, thiết kế chống trùng |
| Lịch sử lẫn giữa tài khoản | Không kiểm tra quyền theo conversation ID | Gắn ID với user/tenant và kiểm tra ở tầng dịch vụ |
| Tool response không khớp tool call | Cắt cửa sổ giữa chuỗi message có liên hệ | Kiểm tra tính toàn vẹn nhóm message hoặc chọn chính sách lưu khác |
| Có nhiều repository bean | Khai báo manual và auto-configuration cùng lúc | Chọn bean rõ ràng, bỏ cấu hình thừa |

### 10.1. Các phép kiểm tra tối thiểu nên thực hiện

Thử nghiệm đáng tin cậy nên dùng **message cố định** với ChatMemory trực tiếp để tránh độ bất định của mô hình. Kiểm tra ba tình huống:

1. Thêm message vào **conv-a**, sau đó vào **conv-b**: hai danh sách phải độc lập.
2. Thêm nhiều hơn `maxMessages` message USER/ASSISTANT vào **conv-a**: số message còn lại và thứ tự phải khớp chính sách.
3. Gọi `clear("conv-a")`: danh sách conv-a rỗng, còn conv-b vẫn giữ dữ liệu.

Đối với SystemMessage, tool calls, streaming hoặc nhiều request đồng thời, thêm bài kiểm tra riêng đúng với hợp đồng mà ứng dụng cần bảo đảm. Không nên xem một câu trả lời đúng của mô hình là bằng chứng duy nhất rằng việc cắt và lưu lịch sử đã hoạt động.

## 11. Bài thực hành

### Bài 1 — Tính cửa sổ bằng tay

Một conversation có các message theo thứ tự **U1, A1, U2, A2, U3, A3, U4, A4**. Với `maxMessages = 5` và không có SystemMessage:

1. Liệt kê năm message còn được giữ.
2. Cho biết có cặp hỏi–đáp nào bị cắt giữa chừng không.
3. Giải thích vì sao không nên hiểu cấu hình đó là “năm lượt”.

**Đáp án gợi ý:** còn **A2, U3, A3, U4, A4**; cặp U2–A2 bị cắt và chỉ A2 còn trong cửa sổ.

### Bài 2 — Viết demo không cần model

Tạo MessageWindowChatMemory với repository trong RAM và `maxMessages = 3`. Thêm các UserMessage/AssistantMessage của hai conversation ID. In ra từng message sau mỗi lần add; dự đoán lúc nào message đầu tiên bị loại.

**Tiêu chí đạt:** phân biệt được dữ liệu giữa hai conversation, số message và thứ tự đúng với giá trị cấu hình.

### Bài 3 — Tích hợp ChatClient

Dùng cấu hình Spring Bean và MessageChatMemoryAdvisor ở mục 7 để đặt `maxMessages = 8`. Gửi năm lượt liên tiếp với cùng conversation ID rồi quan sát lịch sử; thử lại bằng ID khác.

**Tiêu chí đạt:** cùng ID chia sẻ lịch sử theo cửa sổ; ID khác không kế thừa lịch sử. Mọi ID đều được kiểm tra quyền truy cập nếu triển khai qua API.

### Bài 4 — Thiết kế cải tiến cho trợ lý dài hạn

Một trợ lý hỗ trợ khách hàng cần nhớ **những trao đổi gần nhất**, **thông tin đơn hàng hiện tại** và **lịch sử đủ để xuất transcript**. Hãy phân công nơi quản lý ba nhóm dữ liệu:

- MessageWindowChatMemory giữ ngữ cảnh hội thoại gần cho model.
- Hệ thống nghiệp vụ hoặc công cụ tra cứu cung cấp trạng thái đơn hàng mới nhất.
- Kho transcript hoặc audit lưu lịch sử theo chính sách retention, độc lập với cửa sổ.

Nếu muốn nhớ các ghi chú theo ngữ nghĩa, bổ sung Vector Store với kiểm soát quyền và phạm vi truy xuất. Nêu rõ lý do không nên chỉ tăng `maxMessages` lên một giá trị rất lớn để thay thế toàn bộ các cơ chế này.

## 12. Câu hỏi tự kiểm tra

1. MessageWindowChatMemory giải quyết vấn đề nào của hội thoại nhiều lượt?
2. Vì sao `maxMessages = 10` không đồng nghĩa với mười lượt hội thoại hoặc giới hạn mười token?
3. ChatMemoryRepository và MessageWindowChatMemory có trách nhiệm khác nhau ra sao?
4. Conversation ID ảnh hưởng thế nào đến việc truy xuất lịch sử?
5. SystemMessage có đặc điểm gì khiến số message trong cửa sổ không nhất thiết được tính giống USER/ASSISTANT?
6. Tại sao cửa sổ có thể giữ lại nửa cặp hỏi–đáp?
7. Vì sao một repository bền vững không mặc nhiên đồng nghĩa với lưu toàn bộ transcript?
8. Khi có tool call, streaming và retry, cần kiểm tra thêm những bất biến nào?
9. Khi nào nên thêm cơ chế tóm tắt hoặc Vector Store?
10. Bạn cần kiểm soát điều gì để tránh lộ lịch sử giữa các tài khoản?

## 13. Ghi nhớ

**MessageWindowChatMemory** là triển khai ChatMemory giúp giữ một phần lịch sử hội thoại hữu hạn theo **số message**, dùng ChatMemoryRepository làm tầng lưu trữ và có thể nối vào ChatClient bằng **MessageChatMemoryAdvisor**. Khi vượt giới hạn, cửa sổ ưu tiên giữ thông điệp gần đây; thông điệp hệ thống có cách xử lý đặc biệt. Cấu hình này hữu ích để kiểm soát lượng lịch sử hoạt động, nhưng **không tự giới hạn token, không bảo đảm giữ nguyên turn và không lưu toàn bộ quá khứ**.

Một cấu hình phù hợp phải được xác minh bằng dữ liệu message thực tế và cân bằng giữa độ liên quan của ngữ cảnh, ngân sách token, độ trễ, tính toàn vẹn chuỗi công cụ, phân quyền và nhu cầu lưu trữ. Khi cần nhớ dài hạn hoặc truy xuất thông tin theo ngữ nghĩa, hãy thiết kế cơ chế bổ sung thay vì dựa hoàn toàn vào cửa sổ message.
