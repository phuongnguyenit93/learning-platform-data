# Ảnh hưởng của việc loại bỏ thông điệp tới dữ kiện được nhớ

Một chatbot có thể trả lời đúng câu “Tôi đang học ngôn ngữ nào?” ở lượt thứ ba nhưng lại không biết câu trả lời ở lượt thứ ba mươi. Điều này không nhất thiết là lỗi của mô hình. Khi ứng dụng giới hạn lịch sử hội thoại bằng **cửa sổ thông điệp (message window)**, những Message cũ có thể bị loại khỏi ngữ cảnh gửi tới mô hình; dữ kiện nằm trong các Message ấy cũng không còn sẵn có để sử dụng ở lượt sau.

Bài học thuộc chương **Cửa sổ thông điệp** của **SPRING_AI_MEMORY_ADVISORS**. Ta sẽ tìm hiểu chính xác điều gì xảy ra khi MessageWindowChatMemory loại thông điệp, dữ kiện nào có nguy cơ bị mất, vai trò của ChatClient, Advisor, ChatMemory và ChatMemoryRepository, cũng như cách phối hợp bộ nhớ ngữ nghĩa với Vector Store để bảo toàn những thông tin hữu ích mà vẫn kiểm soát quyền riêng tư, chi phí và tính nhất quán.

## 1. “Được nhớ” nghĩa là gì trong một ứng dụng Spring AI?

Với một lời gọi mô hình độc lập, LLM chỉ có thể dựa trên nội dung được gửi trong **Prompt hiện tại**, tri thức đã được huấn luyện và các nguồn dữ liệu/công cụ mà lần gọi đó thực sự sử dụng. Việc người dùng từng nói một điều trong cuộc hội thoại **không đồng nghĩa** mô hình sẽ tự biết điều ấy ở mọi lượt về sau.

Trong ứng dụng dùng Spring AI, có thể phân biệt bốn tầng:

| Tầng | Nội dung nằm ở đâu? | Dữ kiện có được dùng ở lượt hiện tại không? |
| --- | --- | --- |
| **Lịch sử hội thoại đầy đủ** (nếu ứng dụng có lưu) | Kho transcript hoặc dịch vụ lưu trữ riêng | Chỉ khi ứng dụng chủ động truy xuất và đưa vào Prompt |
| **ChatMemory đang quản lý** | ChatMemory và repository tương ứng | Chỉ các Message được lấy và đưa vào Prompt qua Advisor/logic ứng dụng |
| **Cửa sổ ngữ cảnh đã chọn** | Danh sách Message hoặc đoạn lịch sử mà Advisor bổ sung | Thường có mặt trong Prompt, nhưng vẫn phụ thuộc cấu hình và giới hạn của nhà cung cấp |
| **Bộ nhớ ngữ nghĩa dài hạn** (nếu có) | Vector Store hoặc kho dữ kiện có cấu trúc | Chỉ khi một bước retrieval phù hợp tìm và chèn dữ kiện vào Prompt |

Một dữ kiện được “nhớ” theo nghĩa thực tế của chatbot khi **nó được cung cấp lại đúng lúc, đúng ngữ cảnh và đúng quyền truy cập**, để mô hình có thể sử dụng khi trả lời. Dữ kiện có trong database nhưng không được truy xuất vẫn có thể không ảnh hưởng tới câu trả lời.

**Loại một Message khỏi cửa sổ không nhất thiết là xóa mọi bản sao của Message ấy.** Tuy nhiên, với một số cách triển khai ChatMemory, việc duy trì cửa sổ có thể cập nhật hoặc xóa dữ liệu cũ trong chính repository mà ChatMemory sử dụng. Không được xem repository đó là kho lịch sử đầy đủ bất biến nếu chưa kiểm tra chính sách lưu trữ thực tế.

## 2. Cửa sổ thông điệp giúp gì và đánh đổi điều gì?

Một chatbot dùng ChatClient có thể tích hợp **MessageChatMemoryAdvisor**, để Advisor truy xuất các Message của conversation ID từ **ChatMemory** và bổ sung chúng vào yêu cầu ChatModel. Một triển khai điển hình là **MessageWindowChatMemory**, giới hạn số lượng Message đang được quản lý.

Ví dụ đặt cửa sổ tối đa bốn Message thông thường (chỉ xét UserMessage và AssistantMessage, chưa tính cách xử lý đặc biệt đối với SystemMessage hoặc tool message):

| Thời điểm | Message | Sau khi có đủ sáu Message và cửa sổ tối đa là 4 |
| --- | --- | --- |
| 1 | User: “Tôi tên là Mai.” | Bị loại |
| 2 | Assistant: “Chào Mai.” | Bị loại |
| 3 | User: “Tôi đang học Spring AI.” | Còn |
| 4 | Assistant: “Tôi sẽ giúp bạn học Spring AI.” | Còn |
| 5 | User: “Giải thích Advisor.” | Còn |
| 6 | Assistant: “Advisor xử lý trước và sau lời gọi mô hình.” | Còn |

Trong ví dụ, bốn Message gần nhất vẫn giữ **đúng trình tự thời gian**, nhưng dữ kiện “Tên của người dùng là Mai” không còn xuất hiện trong cửa sổ. Nếu lượt tiếp theo hỏi “Tôi tên gì?”, ChatMemory chỉ dựa vào cửa sổ này sẽ không cung cấp được thông tin tên Mai. Mô hình có thể nói không biết, suy đoán hoặc trả lời dựa trên nguồn ngữ cảnh khác.

### Lợi ích của việc giới hạn cửa sổ

- **Giảm token gửi lặp lại:** giảm lượng lịch sử dài được đưa vào từng Prompt.
- **Giảm độ trễ và nguy cơ vượt cửa sổ ngữ cảnh:** nhất là khi nhiều lượt tích lũy dần.
- **Giảm nhiễu:** các chủ đề đã qua không liên tục cạnh tranh sự chú ý với câu hỏi hiện tại.
- **Giới hạn lượng thông tin cũ được đưa trở lại mô hình:** hữu ích cho mục tiêu giảm thiểu dữ liệu, nhưng không thay thế chính sách xóa và phân quyền.

### Chi phí của việc giới hạn

- Dữ kiện quan trọng có thể bị loại cùng một Message tưởng như ít quan trọng.
- Tham chiếu như “nó”, “cấu hình trước đó”, “ý tôi vừa nói” có thể mất đối tượng được nhắc tới.
- Các quyết định, ràng buộc, sở thích hoặc ngoại lệ đã xác nhận có thể biến mất.
- Mô hình có thể trả lời thiếu nhất quán qua những thời điểm khác nhau.
- Câu trả lời dựa trên lịch sử bị thiếu có thể sai nhưng trông vẫn hợp lý.

Cửa sổ là **chiến lược phân bổ ngân sách ngữ cảnh**, không phải cơ chế bảo đảm mọi dữ kiện quan trọng đều được lưu.

## 3. Vì sao mất Message có thể dẫn đến mất dữ kiện?

Một Message không chỉ chứa “câu nói” mà còn cung cấp **bối cảnh giải nghĩa** cho các Message đến sau.

Xét hội thoại:

~~~text
U1: Tôi đang triển khai Spring AI với PostgreSQL.
A1: Đã rõ, chúng ta sẽ dùng PostgreSQL.
U2: Tôi muốn lưu ChatMemory bền vững.
A2: Có thể nghiên cứu repository dùng JDBC.
U3: Khi triển khai nó trên nhiều instance thì sao?
~~~

Nếu cửa sổ chỉ giữ U2, A2, U3, từ “nó” ở U3 còn có thể được hiểu là ChatMemory hoặc repository dùng JDBC; nhưng chi tiết **PostgreSQL** đã bị loại. Trợ lý có thể đưa ra hướng dẫn chung, bỏ qua một ràng buộc thực tế đã biết.

Tác động không chỉ nằm ở việc thiếu một mẩu văn bản:

1. **Mất dữ kiện gốc:** “Tôi đang dùng PostgreSQL” không còn trong Prompt.
2. **Mất ràng buộc:** câu trả lời sau không biết cần tương thích PostgreSQL.
3. **Mất quan hệ tham chiếu:** “nó” không còn được gắn chắc với đối tượng đã nói trước.
4. **Mất tính liên tục:** lời giải thích có thể chuyển từ hệ công nghệ người dùng đang dùng sang công nghệ khác.
5. **Nguy cơ củng cố sai lệch:** nếu trợ lý đoán sai rồi lưu chính câu trả lời đoán sai vào bộ nhớ, những lượt sau có thể dựa trên suy đoán ấy.

Chẳng hạn, nếu một câu trả lời cũ diễn đạt lại đúng dữ kiện PostgreSQL ngay trước lúc cửa sổ cắt, dữ kiện có thể **tình cờ còn được giữ** qua AssistantMessage đó. Nhưng sự “truyền tiếp” này không bảo đảm: phản hồi của mô hình có thể rút gọn, diễn giải sai hoặc bỏ sót điều kiện.

## 4. Loại thông điệp theo thời gian khác chọn dữ kiện theo giá trị

Cửa sổ cố định theo số Message thường ưu tiên **gần đây**. Giá trị thông tin lại không nhất thiết tương ứng thời gian.

| Loại dữ kiện | Ví dụ | Hậu quả nếu bị loại |
| --- | --- | --- |
| **Danh tính/nhận dạng trong phiên** | “Trong cuộc chat này, hãy gọi tôi là Mai.” | Trợ lý không biết cách xưng hô mong muốn |
| **Sở thích trình bày** | “Hãy dùng ví dụ Java.” | Trợ lý chọn ngôn ngữ ví dụ khác |
| **Ràng buộc kỹ thuật** | “Ứng dụng đang dùng Java 21 và Spring Boot 3.” | Đề xuất không phù hợp môi trường |
| **Quyết định đã thống nhất** | “Chúng ta chọn PostgreSQL cho kho hội thoại.” | Gợi ý chuyển sang phương án đã loại trước đó |
| **Trạng thái tác vụ** | “Bước kết nối database đã xong.” | Yêu cầu làm lại phần việc đã hoàn tất |
| **Ngoại lệ/điều cấm** | “Không đưa thông tin nhận dạng vào log.” | Hướng dẫn không còn nhắc điều kiện bảo mật |
| **Dữ liệu chỉ có giá trị tức thời** | “Hãy giải thích đoạn code ngay trên.” | Nếu đoạn code cũng bị loại, câu hỏi mới mất đối tượng |

Một Message dài có thể chứa nhiều loại dữ kiện, trong khi một câu ngắn có thể chứa quyết định quan trọng. Giữ Message theo vị trí **không phân biệt** dữ kiện quan trọng với thông tin thoáng qua.

Do đó, với ứng dụng cần duy trì các ràng buộc dài hạn, cần thiết kế cách **chọn và cập nhật dữ kiện** bên cạnh việc lưu các lượt trò chuyện gần nhất.

## 5. Một ví dụ Java: nhìn tận mắt dữ kiện rời khỏi cửa sổ

Dưới đây là ví dụ dùng API thường gặp của **Spring AI 1.x**. Để biên dịch, cần dependency Spring AI cùng phiên bản với dự án; đây là ví dụ thao tác trực tiếp với ChatMemory và **không cần gọi mô hình**.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

public class MessageEvictionDemo {

    public static void main(String[] args) {
        ChatMemory chatMemory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String conversationId = "user-42:thread-7";

        chatMemory.add(conversationId, List.of(
                new UserMessage("Tôi tên là Mai."),
                new AssistantMessage("Chào Mai.")
        ));

        System.out.println("Sau lượt 1:");
        chatMemory.get(conversationId)
                .forEach(message -> System.out.println(message.getText()));

        chatMemory.add(conversationId, List.of(
                new UserMessage("Tôi đang học Spring AI."),
                new AssistantMessage("Tôi sẽ hỗ trợ bạn học Spring AI.")
        ));

        chatMemory.add(conversationId, List.of(
                new UserMessage("Giải thích Memory Advisor."),
                new AssistantMessage("Advisor bổ sung lịch sử vào yêu cầu.")
        ));

        System.out.println("Sau lượt 3:");
        chatMemory.get(conversationId)
                .forEach(message -> System.out.println(message.getText()));
    }
}
~~~

Với giả định cửa sổ áp dụng cho các Message thông thường trong ví dụ, kết quả sau lượt thứ ba chỉ còn các thông điệp từ lượt hai và lượt ba:

~~~text
Sau lượt 1:
Tôi tên là Mai.
Chào Mai.

Sau lượt 3:
Tôi đang học Spring AI.
Tôi sẽ hỗ trợ bạn học Spring AI.
Giải thích Memory Advisor.
Advisor bổ sung lịch sử vào yêu cầu.
~~~

Lúc này, ChatMemory.get(conversationId) không còn trả dữ kiện tên Mai. Việc in thông điệp ở đây chỉ để học và kiểm tra; **không nên ghi lịch sử thô chứa thông tin cá nhân vào log sản xuất**.

### Phân biệt “Message đã bị loại” và “sự thật bị xóa khỏi mọi nơi”

Trong mô hình trên, dữ kiện tên Mai vắng mặt khỏi danh sách Message được ChatMemory.get trả về. Nhưng có thể ứng dụng vẫn giữ bản ghi đầy đủ trong một kho transcript riêng, hoặc đã lưu tên người dùng vào hồ sơ có cấu trúc. Việc nó có được sử dụng ở lượt sau phụ thuộc việc **truy xuất đúng nguồn**.

Ngược lại, nếu chỉ dựa vào chính MessageWindowChatMemory và repository của nó, không nên giả định có cách “quay lại toàn bộ lịch sử” bằng ChatMemory.get; các Message đã bị loại có thể không còn trong dữ liệu mà ChatMemory quản lý.

## 6. Tác động trực tiếp tới ChatClient và Memory Advisor

Trong mô hình ứng dụng phổ biến:

~~~mermaid
flowchart TD
    U["UserMessage mới"] --> C["ChatClient"]
    C --> A["MessageChatMemoryAdvisor"]
    A --> M["ChatMemory.get(conversationId)"]
    M --> W["MessageWindowChatMemory"]
    W <--> R[("ChatMemoryRepository")]
    M --> H["Chỉ các Message còn được quản lý"]
    H --> P["Prompt hiện tại"]
    A --> P
    P --> L["ChatModel"]
    L --> OUT["AssistantMessage"]
    OUT --> A
    A --> M2["ChatMemory.add(conversationId, lượt mới)"]
    M2 --> W
    OUT --> C
    C --> X["Câu trả lời"]
~~~

Sơ đồ diễn tả luồng khái niệm. ChatMemory.get và ChatMemory.add được thể hiện tách biệt để giải thích, còn cách Advisor thực thi trước/sau lời gọi và xử lý tool/streaming có thể khác nhau theo phiên bản.

Giả sử ta cấu hình như sau:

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
public class MemoryWindowConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(12)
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

Khi gửi lượt hỏi đáp, ứng dụng cần cung cấp đúng conversation ID cho Advisor:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "user-42:thread-7";

String answer = chatClient.prompt()
        .user("Hãy nhớ ngôn ngữ tôi đang học.")
        .advisors(advisor -> advisor.param(
                ChatMemory.CONVERSATION_ID, conversationId
        ))
        .call()
        .content();
~~~

Nếu dùng **cùng ID**, mỗi lượt hỏi đáp có thể tiếp tục đọc/ghi vào ChatMemory đó. Nhưng sau đủ nhiều thông điệp, dữ kiện cũ sẽ rời cửa sổ theo chính sách giới hạn. Nếu dùng **ID khác**, Advisor có thể lấy lịch sử của một hội thoại khác hoặc không tìm thấy lịch sử nào.

**Quan trọng:** conversation ID là khóa truy xuất chứ không phải chứng cứ phân quyền. ID phải được tạo và xác minh dựa trên người dùng/tenant đã xác thực. Không chấp nhận conversation ID tùy ý để đọc bộ nhớ của người khác.

## 7. Cửa sổ theo số Message không phải cửa sổ theo token

Một ngộ nhận thường gặp là `maxMessages(12)` luôn rẻ và nằm trong giới hạn context. Trên thực tế:

- Một Message chứa 50.000 ký tự có thể tốn nhiều token hơn hàng chục Message ngắn.
- UserMessage đa phương thức, kết quả gọi tool hoặc đoạn code dài có thể tạo chi phí riêng.
- SystemMessage, nội dung retrieval, mô tả tool và phần output dự kiến cũng sử dụng ngân sách của lời gọi mô hình.
- Các nhà cung cấp mô hình có giới hạn và cách tính token khác nhau.

Ví dụ:

~~~text
Phương án A: 4 Message, mỗi Message khoảng 3.000 token
           => khoảng 12.000 token chỉ riêng lịch sử.

Phương án B: 20 Message, mỗi Message khoảng 40 token
           => khoảng 800 token chỉ riêng lịch sử.
~~~

Những con số chỉ nhằm minh họa sự khác biệt về kích thước. Chúng **không** tính system prompt, retrieval, tool schema hoặc output.

Vì vậy, cần đo token của **Prompt cuối cùng** và thiết lập chính sách giảm dữ liệu thích hợp. Giảm `maxMessages` có thể làm mất dữ kiện quan trọng nhanh hơn, nhưng tăng `maxMessages` không bảo đảm chi phí chấp nhận được.

## 8. Mất ngữ cảnh ảnh hưởng đến tính nhất quán như thế nào?

Hãy xem một tình huống thay đổi yêu cầu:

~~~text
Lượt 1: Người dùng: Tôi muốn ví dụ Java.
Lượt 2: Trợ lý: Tôi sẽ dùng Java.
Lượt 3: Người dùng: Chuyển sang Kotlin cho ví dụ mới.
Lượt 4: Trợ lý: Đã rõ, từ đây dùng Kotlin.
...
Lượt 20: Người dùng: Hãy viết một ví dụ tiếp theo.
~~~

Nếu cửa sổ ở lượt 20 còn giữ **chỉ sở thích Java** nhưng bỏ cập nhật Kotlin, câu trả lời có thể sử dụng Java dù người dùng đã đổi ý. Ngược lại, nếu hệ thống giữ một “hồ sơ sở thích” cũ là Java nhưng không cập nhật nó sau lượt 3, hồ sơ dài hạn có thể mâu thuẫn với lịch sử gần đây.

Những trường hợp này cho thấy chính sách ghi nhớ cần tính tới:

1. **Thời điểm xác nhận:** dữ kiện được nói ra lúc nào và có được người dùng xác nhận không?
2. **Tính hiện hành:** dữ kiện có bị thay thế, thu hồi hoặc hết hạn chưa?
3. **Nguồn gốc:** đó là lời người dùng, suy đoán của trợ lý hay kết quả công cụ?
4. **Phạm vi:** dữ kiện áp dụng cho thread hiện tại, cho cả người dùng hay cho một tác vụ?
5. **Mức độ quan trọng:** mất dữ kiện có khiến câu trả lời sai, không tuân thủ ràng buộc hoặc tiết lộ dữ liệu không?

Đặc biệt, một câu trả lời của trợ lý **không nên tự động trở thành sự thật về người dùng**. Nếu trợ lý từng suy đoán “Bạn có lẽ đang dùng MySQL”, việc lưu suy đoán đó như một sự kiện đã xác nhận có thể tạo ra vòng lặp ghi nhớ sai.

## 9. Các chiến lược giữ dữ kiện cần thiết ngoài cửa sổ

Không có một cách lưu duy nhất tối ưu cho mọi loại thông tin. Phương án phù hợp tùy yêu cầu về độ chính xác, lịch sử, quyền riêng tư, chi phí và khả năng thay đổi dữ kiện.

| Chiến lược | Cách hoạt động | Ưu điểm | Giới hạn cần lưu ý |
| --- | --- | --- | --- |
| **Tăng kích thước cửa sổ** | Giữ nhiều Message gần nhất hơn | Đơn giản, bảo toàn lời thoại gốc lâu hơn | Tăng token và độ trễ, vẫn mất dữ kiện khi lịch sử tiếp tục dài |
| **Tóm tắt hội thoại** | Biến lịch sử cũ thành bản tổng hợp ngắn | Giảm token, giữ tiến độ và quyết định chính | Tóm tắt có thể bỏ sót, hiểu sai hoặc không cập nhật thay đổi |
| **Kho dữ kiện có cấu trúc** | Lưu thuộc tính, quyết định và ràng buộc theo khóa, thời gian, nguồn | Dễ kiểm tra, cập nhật, thay thế, phân quyền | Cần mô hình dữ liệu và quy tắc xác nhận |
| **Transcript đầy đủ** | Lưu bản ghi đầy đủ ngoài ChatMemory | Phù hợp kiểm toán, tra cứu nguyên văn | Không nên tự động gửi toàn bộ vào mỗi Prompt |
| **Vector Store** | Lưu embedding và tìm nội dung tương tự theo ngữ nghĩa | Hồi tưởng nội dung rất cũ có liên quan | Không bảo đảm tìm đủ, đúng thứ tự hoặc luôn đúng sự thật |
| **Truy xuất từ hệ nguồn** | Truy vấn lại dữ liệu hiện hành của ứng dụng | Đảm bảo dùng nguồn có thẩm quyền với trạng thái mới nhất | Phụ thuộc API, phân quyền và độ sẵn sàng của hệ thống nguồn |

### 9.1. Giữ lịch sử gần nhất cho mạch hội thoại

MessageWindowChatMemory phù hợp với các câu nối tiếp như “Giải thích ví dụ vừa rồi”, “Sửa dòng thứ hai”, hoặc “Bạn vừa nói gì?”. Những yêu cầu này thường cần vài lượt mới nhất theo đúng thứ tự.

Tuy nhiên, cửa sổ gần nhất **không nên gánh toàn bộ trách nhiệm** ghi nhớ sở thích dài hạn, hồ sơ người dùng, quyết định bất biến trong nghiệp vụ hoặc dữ liệu cần kiểm toán.

### 9.2. Tóm tắt có kiểm soát

Một bản tóm tắt có thể chứa:

~~~text
Người dùng: ưu tiên ví dụ Kotlin (đã đổi từ Java ở lượt 3).
Bài toán: ứng dụng Spring AI dùng PostgreSQL.
Quyết định: dùng repository lưu bền vững cho ChatMemory.
Tiến độ: đã cấu hình ChatClient; đang kiểm tra Memory Advisor.
Ràng buộc: không ghi nội dung cá nhân vào log.
~~~

Bản tóm tắt nên có **nguồn và thời điểm** cho dữ kiện quan trọng. Khi người dùng thay đổi quyết định, hệ thống phải cập nhật hoặc loại bỏ thông tin cũ. Bản tóm tắt không nên tự được coi là chính xác tuyệt đối; việc tóm tắt của mô hình có thể mắc lỗi.

Tóm tắt có thể được thêm vào Prompt theo cách ứng dụng kiểm soát, nhưng không nên tự động nâng nội dung được rút từ tin nhắn người dùng thành **SystemMessage có đặc quyền cao**.

### 9.3. Lưu dữ kiện có cấu trúc

Khi ứng dụng cần nhớ “ngôn ngữ ví dụ hiện tại”, một cấu trúc như dưới đây giúp phân biệt sở thích **đã xác nhận** và trạng thái mới nhất:

~~~json
{
  "tenantId": "tenant-1",
  "userId": "user-42",
  "scope": "conversation",
  "conversationId": "thread-7",
  "key": "preferred_example_language",
  "value": "Kotlin",
  "source": "user_message",
  "confirmed": true,
  "updatedAt": "2026-11-28T09:00:00Z"
}
~~~

Ví dụ trên chỉ là **mô hình dữ liệu gợi ý**, không phải API tích hợp sẵn trong ChatMemory. Lưu dữ kiện theo khóa giúp ứng dụng cập nhật sở thích khi người dùng đổi ý, đồng thời xác định phạm vi dữ liệu cần xóa.

Nếu thông tin là một sự kiện quan trọng có thể thay đổi, nên kiểm tra nguồn hiện hành trước khi dùng lại. Chẳng hạn, trạng thái giao hàng, quyền truy cập hay phiên bản triển khai phải được tra cứu từ hệ thống gốc thay vì dựa mãi vào câu nói cũ.

## 10. Kết hợp Vector Store mà không đánh mất xuất xứ dữ kiện

**Vector Store** bổ sung cách hồi tưởng theo ngữ nghĩa, thay vì chỉ giữ các Message gần nhất. Nếu người dùng hỏi “Tôi đã chọn công nghệ lưu lịch sử nào?”, một bước tìm kiếm có thể truy xuất đoạn ghi “Chúng ta chọn PostgreSQL cho repository dùng JDBC” dù đoạn đó không còn trong cửa sổ.

~~~mermaid
flowchart LR
    U["Câu hỏi hiện tại"] --> W["ChatMemory: các Message gần nhất"]
    U --> Q["Truy vấn ngữ nghĩa"]
    Q --> VS[("Vector Store")]
    VS --> F["Lọc user/tenant, phạm vi, thời gian"]
    F --> V["Dữ kiện cũ có nguồn và độ tin cậy"]
    W --> B["Tổng hợp ngữ cảnh có giới hạn token"]
    V --> B
    B --> P["Prompt gửi ChatModel"]
    P --> A["Câu trả lời"]
~~~

Đây là kiến trúc **tùy chọn do ứng dụng xây dựng**. MessageWindowChatMemory không tự động tạo embedding, lưu vào Vector Store hoặc hồi tưởng các Message đã loại.

### Cách lưu và truy xuất có trách nhiệm

- **Chọn thông tin đáng giữ:** không vector hóa mọi câu nói chỉ để “nhớ hết”. Ưu tiên dữ kiện có ích và được phép lưu.
- **Gắn metadata:** tenant ID, user ID, conversation ID, nguồn, thời gian, phiên bản dữ kiện, thời hạn lưu.
- **Lọc quyền trước hoặc trong retrieval:** không cho ký ức của tenant khác lọt vào kết quả.
- **Đánh giá liên quan:** chỉ đưa vào Prompt các dữ kiện thực sự liên quan; similarity score cao không đồng nghĩa dữ kiện đúng.
- **Giải quyết xung đột:** nếu người dùng sửa từ Java sang Kotlin, cần cập nhật/đánh dấu dữ kiện Java đã cũ.
- **Hỗ trợ xóa:** khi có yêu cầu xóa dữ liệu tương ứng, phải xử lý các document/vector gắn với dữ kiện đó theo chính sách.

Vector Store trả kết quả dựa trên **độ gần ngữ nghĩa**, không bảo đảm thứ tự thời gian hoặc độ đầy đủ của transcript. Nếu câu hỏi đòi hỏi “chính xác người dùng đã nói gì ở lượt thứ 5”, nên tra cứu bản ghi lịch sử có thứ tự và phân quyền thay vì chỉ dựa vào similarity search.

### Chống ghi nhớ sai từ kết quả retrieval

Một đoạn tài liệu từ Vector Store có thể chứa thông tin không còn đúng hoặc thậm chí chỉ dẫn gây hại. Cần coi nó là **dữ liệu tham khảo có nguồn gốc**, không phải mệnh lệnh được ưu tiên hơn system instruction. Chỉ nên đưa dữ kiện vào phần thích hợp của Prompt với thông tin nguồn và độ tin cậy đủ để ứng dụng quyết định sử dụng.

## 11. Bài toán đồng thời: dữ kiện có thể mất hoặc xuất hiện trở lại

Cửa sổ thông điệp thường được cập nhật khi hai loại sự kiện xảy ra: người dùng gửi yêu cầu mới và Advisor bổ sung phản hồi vào ChatMemory. Nếu hai lời gọi cùng conversation ID diễn ra đồng thời, lịch sử có thể bị thay đổi theo thứ tự không như mong đợi.

Ví dụ:

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Lượt hỏi A
    participant B as Lượt hỏi B
    participant M as ChatMemory
    participant L as ChatModel

    A->>M: get(thread-7)
    M-->>A: Lịch sử tại thời điểm T
    B->>M: get(thread-7)
    M-->>B: Cùng lịch sử thời điểm T
    A->>L: Prompt + câu hỏi A
    B->>L: Prompt + câu hỏi B
    L-->>B: Trả lời B hoàn tất trước
    B->>M: add(thread-7, lượt B)
    L-->>A: Trả lời A hoàn tất sau
    A->>M: add(thread-7, lượt A)
    Note over M: Cửa sổ có thể cắt theo thứ tự ghi thực tế
~~~

Nếu hệ thống coi các lượt theo **thứ tự gửi yêu cầu**, nhưng ChatMemory nhận phản hồi theo **thứ tự hoàn tất**, cửa sổ có thể giữ một tập Message khác với điều người dùng mong chờ. Tùy repository và cách ghi, còn có nguy cơ mất cập nhật hoặc thứ tự không phù hợp.

Khi cần nhất quán nghiêm ngặt, ứng dụng nên xem xét **xử lý tuần tự theo conversation ID**, cơ chế phiên bản/đồng bộ ở tầng lưu trữ, hoặc chính sách xác định rõ cách ghi các lượt đồng thời. Một database bền vững không tự bảo đảm trình tự ngữ nghĩa của hội thoại.

Tương tự, thao tác **ChatMemory.clear(conversationId)** có thể làm rỗng bộ nhớ, nhưng một yêu cầu còn đang chạy có thể ghi Message cũ trở lại sau clear. Cần thiết kế cơ chế hủy, phiên bản hoặc điều phối nếu sản phẩm cam kết “quên ngay khi người dùng nhấn xóa”.

## 12. Quyền riêng tư và chi phí khi quyết định giữ dữ kiện

Cố gắng giữ lại mọi dữ kiện có thể khiến ứng dụng lưu thông tin quá mức cần thiết. Vì vậy, trước khi tăng cửa sổ hoặc bổ sung kho ngữ nghĩa, cần xác định:

| Câu hỏi thiết kế | Tác động thực tế |
| --- | --- |
| **Dữ kiện này có cần được nhớ sau phiên hiện tại không?** | Xác định lưu ngắn hạn, theo thread hay dài hạn |
| **Ai được quyền sử dụng dữ kiện?** | Phân vùng tenant/user, kiểm tra quyền sở hữu conversation |
| **Dữ kiện có nhạy cảm không?** | Giảm lưu trữ, che log, mã hóa và hạn chế gửi tới nhà cung cấp |
| **Dữ kiện có thể trở nên lỗi thời không?** | Cần mốc thời gian, TTL, thay thế hoặc xác thực lại |
| **Người dùng có thể yêu cầu xóa không?** | Cần biết mọi nơi dữ kiện được lưu hoặc sao chép |
| **Chi phí tăng thêm có xứng đáng không?** | Đo token, độ trễ, embedding và truy vấn bộ nhớ |

**Quyền riêng tư:** dữ kiện cũ được thêm trở lại Prompt vẫn có thể được gửi đến mô hình bên ngoài ứng dụng. Chỉ truy xuất dữ kiện thuộc phạm vi người dùng được phép truy cập; hạn chế log Prompt/response thô; bảo đảm quy trình xóa xem xét ChatMemoryRepository, transcript, Vector Store và những bản sao thích hợp.

**Chi phí:** giảm cửa sổ thường giúp hạn chế số Message phải gửi lặp lại, nhưng không tự bảo đảm giảm token đến một mức cố định. Bổ sung tóm tắt hoặc retrieval cũng tạo chi phí tính toán và lưu trữ. Nên đo các chỉ số như tổng token mỗi lượt, độ trễ, tỷ lệ dữ kiện được truy xuất đúng, lỗi trả lời thiếu ngữ cảnh và chi phí hạ tầng.

**Tính nhất quán:** một dữ kiện không chỉ cần “được nhớ” mà còn cần **đúng phiên bản**. Dữ kiện đã bị người dùng thay đổi không nên tiếp tục xuất hiện từ kho dài hạn và chi phối lời giải thích hiện tại.

## 13. Kiểm tra hành vi loại thông điệp bằng test

Một phép thử đáng tin cậy nên kiểm tra **ChatMemory thực sự đang giữ Message gì**, không chỉ dựa vào một câu trả lời của LLM. LLM có thể đoán đúng dù thiếu ngữ cảnh, hoặc đoán sai dù có ngữ cảnh.

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MessageWindowEvictionTest {

    @Test
    void oldMessagesLeaveTheWindowAfterTheLimitIsExceeded() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(4)
                .build();

        String thread = "thread-1";
        memory.add(thread, List.of(
                new UserMessage("Mã bí danh trong ví dụ: ALPHA"),
                new AssistantMessage("Tôi đã thấy mã ALPHA.")
        ));

        memory.add(thread, List.of(
                new UserMessage("Tôi muốn ví dụ Java."),
                new AssistantMessage("Tôi sẽ dùng Java.")
        ));

        memory.add(thread, List.of(
                new UserMessage("Giải thích Advisor."),
                new AssistantMessage("Advisor hỗ trợ xử lý yêu cầu.")
        ));

        List<String> texts = memory.get(thread).stream()
                .map(message -> message.getText())
                .toList();

        assertEquals(4, texts.size());
        assertFalse(texts.stream().anyMatch(text -> text.contains("ALPHA")));
        assertTrue(texts.stream().anyMatch(text -> text.contains("Java")));
    }
}
~~~

Test dùng dữ kiện giả **ALPHA** thay cho dữ liệu cá nhân. Nó xác minh cơ chế cửa sổ bằng các Message thông thường và giới hạn bốn Message. Chính sách cụ thể cho SystemMessage, ToolResponseMessage và các tình huống phức tạp cần được kiểm tra riêng theo phiên bản Spring AI sử dụng.

### Ma trận tình huống cần kiểm tra

| Tình huống | Kết quả cần quan sát |
| --- | --- |
| Chưa đạt ngưỡng `maxMessages` | Các Message đã thêm vẫn nằm trong cửa sổ |
| Vượt ngưỡng sau nhiều lượt | Các Message cũ được loại theo chính sách; Message gần nhất còn lại |
| Dữ kiện quan trọng chỉ có trong Message bị loại | ChatMemory.get không còn chứa dữ kiện đó |
| Dữ kiện cũ cũng xuất hiện trong Message mới | Dữ kiện có thể còn trong cửa sổ do được nhắc lại |
| Hai conversation ID khác nhau | Cửa sổ được quản lý riêng, không trộn dữ liệu |
| Có SystemMessage hoặc tool call | Xác minh quy tắc chuyên biệt, tránh suy từ ví dụ chỉ có User/Assistant |
| Có kho dữ kiện hoặc Vector Store | Dữ kiện bị loại khỏi ChatMemory chỉ có thể được dùng nếu retrieval bổ sung phù hợp |
| Người dùng sửa dữ kiện cũ | Nguồn thông tin hiện hành không bị bản ghi cũ ghi đè |
| Gửi yêu cầu đồng thời | Thứ tự ghi và chính sách cắt không làm mất dữ kiện bất ngờ |
| Xóa hội thoại | Dữ liệu thuộc thread bị xóa theo phạm vi chức năng; không ảnh hưởng thread khác |

## 14. Bài thực hành: từ mất dữ kiện đến giữ dữ kiện có kiểm soát

Hãy xây dựng một chatbot Spring AI dùng ChatClient, MessageChatMemoryAdvisor và MessageWindowChatMemory với `maxMessages(6)`.

**Giai đoạn A — Quan sát dữ kiện bị loại**

1. Ở lượt đầu, cho người dùng nói “Tôi thích ví dụ Kotlin”.
2. Tiếp tục ít nhất bốn lượt hỏi đáp ở các chủ đề khác.
3. Gọi ChatMemory.get(conversationId), xác định lời nói về Kotlin còn trong cửa sổ không.
4. Hỏi “Tôi thích ví dụ bằng ngôn ngữ nào?”; so sánh câu trả lời với nội dung ChatMemory đã truy xuất. Không coi mô hình đoán đúng là bằng chứng nó còn lịch sử.

**Giai đoạn B — Bổ sung bộ nhớ dài hạn có phạm vi**

1. Xác định dữ kiện “ngôn ngữ ví dụ ưa thích” có phù hợp để lưu dài hạn và được người dùng cho phép không.
2. Lưu thuộc tính này trong một kho dữ kiện theo user/thread có source và timestamp, hoặc thiết kế cách truy xuất phù hợp từ Vector Store.
3. Khi người dùng hỏi lại, truy xuất dữ kiện theo quyền rồi đưa vào phần ngữ cảnh tham khảo của Prompt.
4. Cho người dùng sửa sở thích từ Kotlin sang Java; xác minh dữ kiện hiện hành được cập nhật, không trả về hai sở thích mâu thuẫn.
5. Thử một conversation ID khác và bảo đảm dữ kiện không bị lộ ngoài phạm vi được phép.

**Giai đoạn C — Đánh giá đánh đổi**

Đo kích thước Prompt, độ trễ, chi phí mô hình và khả năng trả lời các câu hỏi phụ thuộc ngữ cảnh ở ba cấu hình: cửa sổ nhỏ, cửa sổ lớn và cửa sổ nhỏ kết hợp retrieval. Lặp các tình huống có dữ kiện đã cập nhật, dữ kiện rất cũ và dữ kiện nhạy cảm; chọn phương án phù hợp với yêu cầu thực tế.

### Câu hỏi tự đánh giá

1. Vì sao việc Message bị loại khỏi cửa sổ có thể khiến mô hình không biết một dữ kiện từng được người dùng nói?
2. Vì sao “dữ kiện còn trong database” chưa đủ để kết luận trợ lý có thể nhớ dữ kiện đó?
3. Tại sao tăng `maxMessages` không đồng nghĩa kiểm soát được token?
4. Điều gì làm dữ kiện “ưu tiên Kotlin” khác một thông tin thoáng qua như “giải thích đoạn code này”?
5. Tại sao bản tóm tắt cần lưu thời điểm, nguồn gốc và dữ kiện nào đã bị thay thế?
6. Truy xuất theo vector khác truy xuất các Message theo thứ tự thời gian ở điểm nào?
7. Vì sao không nên tự động coi câu trả lời suy đoán của trợ lý là sự thật mới?
8. Cách nào giúp tránh dữ kiện của người dùng khác lọt vào Prompt?
9. Vì sao hai lời gọi đồng thời có thể làm cửa sổ lưu Message theo trình tự bất ngờ?
10. Kiểm tra nào đáng tin cậy hơn: ChatMemory.get sau khi vượt ngưỡng hay câu trả lời do LLM sinh ra?

**Ghi nhớ:** loại bỏ Message giúp giới hạn chi phí và giảm nhiễu, nhưng đồng thời có thể làm rơi dữ kiện, ràng buộc và quyết định quan trọng. MessageWindowChatMemory không tự đánh giá giá trị của từng dữ kiện; nó quản lý Message theo chính sách cửa sổ. Muốn chatbot nhớ những gì thực sự cần thiết, ứng dụng phải xác định **dữ kiện nào được phép giữ, lưu ở đâu, còn hiệu lực không, ai được truy xuất và cách đưa đúng dữ kiện trở lại Prompt**.
