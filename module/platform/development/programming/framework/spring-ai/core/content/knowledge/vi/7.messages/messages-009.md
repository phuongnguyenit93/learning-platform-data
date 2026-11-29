# Phân biệt gửi lại lịch sử với cơ chế bộ nhớ hội thoại tự động

Mô hình ngôn ngữ lớn (LLM) thường xử lý từng yêu cầu dựa trên nội dung được gửi trong lần gọi đó. Nếu người dùng hỏi tiếp “vậy phương án thứ hai thì sao?”, model chỉ hiểu được câu hỏi đang nói đến điều gì khi ứng dụng cung cấp lại ngữ cảnh cần thiết. Spring AI hỗ trợ hai cách tổ chức phổ biến: ứng dụng tự nạp và gửi lại lịch sử hội thoại trong mỗi `Prompt`, hoặc dùng cơ chế chat memory kết hợp advisor để tự động lấy và cập nhật lịch sử cho từng cuộc hội thoại.

Hai cách này đều dựa trên dữ liệu hội thoại được lưu bên ngoài model. Cơ chế memory giúp giảm mã quản lý lịch sử ở tầng gọi model, nhưng không làm model tự nhớ mọi cuộc trò chuyện, không tự biết danh tính người dùng và cũng không thay thế chính sách lưu trữ dữ liệu của ứng dụng.

## 1. Vì sao phải duy trì lịch sử hội thoại?

Một lời gọi chat thường gồm các thông điệp có vai trò khác nhau, ví dụ `SystemMessage`, `UserMessage` và `AssistantMessage`. Mỗi lần gọi model, ứng dụng gửi một prompt chứa các thông điệp liên quan. Sau khi nhận câu trả lời, model không mặc nhiên giữ trạng thái của request đó để dùng cho request tiếp theo.

Ví dụ:

```text
Lượt 1
User: Tôi muốn lên kế hoạch học Spring AI trong 4 tuần.
Assistant: Ta có thể chia thành nền tảng, prompt, memory và tích hợp provider.

Lượt 2
User: Hãy nói kỹ hơn về tuần thứ hai.
```

Nếu chỉ gửi thông điệp ở lượt 2, model không biết “tuần thứ hai” thuộc kế hoạch nào. Ứng dụng cần gửi lại một phần hoặc toàn bộ lịch sử thích hợp, hoặc dùng một thành phần quản lý memory để làm việc đó.

Trong Spring AI, các API như `ChatModel`, `Prompt`, `ChatResponse` và `ChatClient` giúp tạo request và đọc response. Việc giữ lịch sử là trách nhiệm của ứng dụng hoặc cơ chế `ChatMemory` được cấu hình trong pipeline gọi model.

## 2. Cách thứ nhất: ứng dụng tự gửi lại lịch sử

Ở cách này, ứng dụng lưu các thông điệp của mỗi cuộc hội thoại trong database hoặc một kho lưu trữ khác. Khi có câu hỏi mới, ứng dụng tải lịch sử, chọn các thông điệp cần thiết, thêm câu hỏi hiện tại rồi gửi một `Prompt` mới đến model.

Luồng xử lý:

```text
Người dùng gửi câu hỏi mới
          |
          v
Ứng dụng xác định conversationId và quyền truy cập
          |
          v
Tải lịch sử từ ConversationHistoryStore
          |
          v
Chọn system message + lịch sử phù hợp + câu hỏi mới
          |
          v
ChatModel.call(Prompt)
          |
          v
Nhận ChatResponse và lấy câu trả lời
          |
          v
Lưu UserMessage + AssistantMessage vào kho lịch sử
          |
          v
Trả câu trả lời cho người dùng
```

### 2.1. Ví dụ với `ChatModel` và `Prompt`

Ví dụ sau minh họa rõ việc ứng dụng tự quản lý lịch sử. `ConversationHistoryStore` là interface do ứng dụng định nghĩa; phần triển khai có thể dùng JDBC, MongoDB, Redis hoặc một kho dữ liệu phù hợp.

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class ManualConversationService {

    private final ChatModel chatModel;
    private final ConversationHistoryStore historyStore;

    public ManualConversationService(
            ChatModel chatModel,
            ConversationHistoryStore historyStore) {
        this.chatModel = chatModel;
        this.historyStore = historyStore;
    }

    public String ask(String conversationId, String question) {
        List<Message> messages = new ArrayList<>();
        messages.add(new SystemMessage(
                "Bạn là trợ lý kỹ thuật Spring AI. Trả lời rõ ràng bằng tiếng Việt."));
        messages.addAll(historyStore.load(conversationId));
        messages.add(new UserMessage(question));

        ChatResponse response = chatModel.call(new Prompt(messages));
        String answer = response.getResult().getOutput().getText();

        historyStore.append(conversationId, List.of(
                new UserMessage(question),
                new AssistantMessage(answer)));

        return answer;
    }
}

interface ConversationHistoryStore {
    List<Message> load(String conversationId);

    void append(String conversationId, List<Message> messages);
}
```

Đây là ví dụ về cấu trúc service; cần triển khai `ConversationHistoryStore`, xác thực quyền truy cập cuộc hội thoại và xử lý lỗi lưu trữ theo yêu cầu ứng dụng. Nếu lời gọi model thất bại, ví dụ không lưu cặp thông điệp hoàn chỉnh. Hệ thống cần độ bền cao có thể lưu user turn ở trạng thái `PENDING`, sau đó cập nhật thành `COMPLETED` hoặc `FAILED` để phục hồi và tránh thêm trùng khi retry.

### 2.2. Ứng dụng chịu trách nhiệm gì?

Khi tự gửi lại lịch sử, ứng dụng kiểm soát toàn bộ vòng đời thông điệp:

- Tạo và xác thực `conversationId`.
- Lưu thông điệp người dùng và câu trả lời assistant.
- Giữ đúng thứ tự và vai trò của từng message.
- Chọn bao nhiêu lượt lịch sử sẽ gửi vào prompt.
- Cắt bớt hoặc tóm tắt lịch sử khi gần chạm giới hạn token.
- Tránh lưu trùng khi request được gửi lại.
- Đồng bộ các request đồng thời trong cùng cuộc hội thoại.
- Áp dụng thời hạn lưu, xóa dữ liệu và quyền truy cập.

Ưu điểm là kiểm soát rõ dữ liệu và cách xây dựng ngữ cảnh. Ứng dụng có thể kết hợp lịch sử với dữ liệu nghiệp vụ, chỉ lấy các lượt cần thiết hoặc thay đổi chính sách theo loại cuộc hội thoại. Đổi lại, mã quản lý lịch sử và các trường hợp lỗi cần được thiết kế, kiểm thử và vận hành.

## 3. Cách thứ hai: dùng ChatMemory và advisor

Spring AI có abstraction `ChatMemory` để lưu và truy xuất thông điệp hội thoại. Khi kết hợp `MessageChatMemoryAdvisor` với `ChatClient`, advisor có thể nạp các message trước đó vào ngữ cảnh của request và cập nhật memory quanh lời gọi model.

Trong cách này, ứng dụng vẫn phải cung cấp định danh cuộc hội thoại. Advisor cần biết lịch sử thuộc conversation nào; nếu không truyền đúng conversation ID, các lượt có thể không được nhóm theo cuộc hội thoại mong muốn.

Luồng khái quát:

```text
Người dùng gửi câu hỏi + conversationId
          |
          v
ChatClient nhận prompt và advisor parameters
          |
          v
MessageChatMemoryAdvisor đọc ChatMemory
          |
          v
ChatMemoryRepository lấy message theo conversationId
          |
          v
Advisor bổ sung lịch sử vào request
          |
          v
ChatModel xử lý prompt
          |
          v
Advisor cập nhật message vào ChatMemoryRepository
          |
          v
ChatClient trả nội dung cho ứng dụng
```

### 3.1. Tạo `MessageWindowChatMemory`

`MessageWindowChatMemory` là một implementation của `ChatMemory`, giữ một cửa sổ message gần nhất theo giới hạn cấu hình. Ví dụ:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;

@Configuration
public class ChatMemoryConfiguration {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .maxMessages(20)
                .build();
    }
}
```

Đoạn cấu hình dùng repository mặc định của implementation trong phiên bản Spring AI tương ứng. Với môi trường production, cần chọn repository có độ bền và khả năng chia sẻ phù hợp thay vì mặc định dùng bộ nhớ trong tiến trình. Hãy kiểm tra API và dependency của đúng release Spring AI mà dự án đang sử dụng.

### 3.2. Gắn memory advisor vào `ChatClient`

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;

@Configuration
public class AssistantClientConfiguration {

    @Bean
    ChatClient assistantChatClient(
            ChatClient.Builder builder,
            ChatMemory chatMemory) {
        return builder
                .defaultAdvisors(
                        MessageChatMemoryAdvisor.builder(chatMemory).build())
                .build();
    }
}
```

Advisor được gắn mặc định vào `ChatClient`. Mỗi lời gọi sẽ đi qua advisor này; ứng dụng không cần tự viết đoạn tải lịch sử rồi nối từng message vào `Prompt` cho luồng thông thường.

### 3.3. Truyền conversation ID theo từng request

Khi gọi client, truyền `ChatMemory.CONVERSATION_ID` để advisor đọc và cập nhật đúng cuộc hội thoại:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class MemoryConversationService {

    private final ChatClient chatClient;

    public MemoryConversationService(ChatClient assistantChatClient) {
        this.chatClient = assistantChatClient;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
                .system("Bạn là trợ lý kỹ thuật Spring AI. Trả lời bằng tiếng Việt.")
                .user(question)
                .advisors(advisor -> advisor.param(
                        ChatMemory.CONVERSATION_ID, conversationId))
                .call()
                .content();
    }
}
```

`conversationId` cần được ứng dụng xác định và kiểm tra quyền sở hữu trước khi gọi. Không lấy một ID bất kỳ từ request rồi tin rằng người gửi được phép đọc lịch sử tương ứng. Hãy ánh xạ ID về user/tenant ở backend và từ chối truy cập nếu không đúng quyền.

Tên package hoặc API có thể thay đổi theo release Spring AI. Nếu dự án dùng phiên bản khác, kiểm tra Javadoc và tài liệu của phiên bản đó trước khi áp dụng ví dụ.

## 4. So sánh hai cách tiếp cận

| Tiêu chí | Tự gửi lại lịch sử | `ChatMemory` + advisor |
|---|---|---|
| Nơi chọn lịch sử | Service hoặc tầng nghiệp vụ của ứng dụng | Memory implementation và advisor |
| Xây dựng prompt | Ứng dụng tự ghép message vào `Prompt` | Advisor bổ sung message vào request `ChatClient` |
| Lưu message | Ứng dụng gọi kho lưu trữ | Advisor cập nhật thông qua `ChatMemory` |
| Kiểm soát thứ tự, lọc và tóm tắt | Linh hoạt, ứng dụng tự triển khai | Phụ thuộc memory implementation; có thể mở rộng bằng advisor hoặc xử lý riêng |
| Mã nghiệp vụ | Nhiều logic quản lý lịch sử hơn | Gọn hơn cho hội thoại tiêu chuẩn |
| Tùy biến chính sách | Rất chủ động | Cần hiểu extension point và vòng đời advisor |
| Phù hợp | Luồng đặc thù, dữ liệu hội thoại gắn với nghiệp vụ | Chat nhiều lượt có quy tắc lưu và truy xuất tương đối chuẩn |

Không có lựa chọn duy nhất cho mọi hệ thống. Có thể dùng `ChatMemory` cho phần lớn hội thoại và vẫn có một lớp nghiệp vụ riêng để tóm tắt, lọc hoặc bổ sung ngữ cảnh đặc thù trước khi gọi model.

## 5. ChatMemory không phải là trí nhớ dài hạn của model

Từ “memory” dễ tạo cảm giác model tự học và nhớ thông tin sau mỗi lần gọi. Trong Spring AI, `ChatMemory` là cơ chế lưu trữ thông điệp bên ngoài model. Advisor lấy các message được lưu và đưa chúng trở lại prompt ở những lượt tiếp theo.

Cần phân biệt ba khái niệm:

| Khái niệm | Nội dung | Ví dụ |
|---|---|---|
| Lịch sử hội thoại | Các message theo trình tự trong một cuộc trò chuyện | User hỏi, assistant trả lời, user hỏi tiếp |
| ChatMemory | Abstraction và cơ chế lưu/truy xuất lịch sử để đưa lại vào prompt | `MessageWindowChatMemory` cùng repository |
| Trí nhớ dài hạn/tri thức | Thông tin được chọn lọc hoặc tài liệu được truy xuất theo mức liên quan, không nhất thiết theo thứ tự hội thoại | Sở thích đã xác nhận, hồ sơ nghiệp vụ hoặc tài liệu trong vector store |

`ChatMemory` không tự biến câu trả lời của model thành tri thức đã được xác minh. Nếu cần ghi nhớ một thông tin như ngôn ngữ ưa thích, địa chỉ giao hàng hoặc quy tắc nghiệp vụ, ứng dụng nên trích xuất, xác nhận, lưu theo schema và áp dụng quyền truy cập riêng. Với tìm kiếm ngữ nghĩa, có thể dùng vector store hoặc hệ thống truy xuất thích hợp; đó là một kiến trúc bổ sung, không đồng nghĩa với việc bật chat memory.

## 6. Chọn repository và thời hạn lưu

`ChatMemory` định nghĩa cách làm việc với memory; `ChatMemoryRepository` chịu trách nhiệm lưu trữ message. Việc chọn repository ảnh hưởng trực tiếp đến độ bền, khả năng mở rộng và tính cô lập của cuộc hội thoại.

### 6.1. In-memory repository

Repository trong bộ nhớ phù hợp cho ví dụ, thử nghiệm hoặc môi trường phát triển đơn giản. Dữ liệu thường mất khi tiến trình dừng và không tự chia sẻ giữa nhiều instance. Nếu ứng dụng chạy nhiều replica, request tiếp theo có thể đến một instance khác không có lịch sử được giữ trong RAM của instance trước.

### 6.2. Repository bền vững

Với production, chọn repository dựa trên database hoặc storage dùng chung để lịch sử tồn tại qua restart và có thể được nhiều instance truy cập. Spring AI cung cấp abstraction repository để tách phần lưu trữ khỏi `ChatClient`; các adapter cụ thể và dependency có thể thay đổi theo phiên bản.

Khi chọn storage, đánh giá:

- Khả năng lưu message có cấu trúc và giữ đúng thứ tự.
- Phân vùng theo conversation, user và tenant.
- Transaction hoặc cơ chế chống ghi trùng khi retry.
- Chính sách backup, retention, xóa và phục hồi.
- Mã hóa khi truyền và khi lưu trữ.
- Quyền truy cập của service account và nhân viên vận hành.
- Khả năng xử lý nhiều request đồng thời cho cùng conversation.

Không coi repository bền vững là đủ để bảo đảm quyền riêng tư. Cần kiểm soát ai có thể đọc lịch sử, thời hạn lưu và quy trình xóa dữ liệu.

## 7. Quản lý cửa sổ ngữ cảnh

Gửi toàn bộ lịch sử trong mọi request khiến prompt ngày càng dài. Điều này làm tăng token đầu vào, chi phí và độ trễ, đồng thời có thể khiến prompt vượt giới hạn ngữ cảnh của model.

`MessageWindowChatMemory` cho phép giới hạn số message được giữ trong cửa sổ. Khi vượt giới hạn, message cũ có thể bị loại bỏ theo chính sách của implementation. Tuy nhiên, số message không tương đương số token: một message chứa tài liệu dài có thể lớn hơn nhiều message ngắn.

Các chiến lược thường dùng:

1. **Giới hạn cửa sổ:** chỉ giữ số lượt gần nhất đủ để hiểu ngữ cảnh hiện tại.
2. **Tóm tắt phần cũ:** chuyển các lượt xa thành bản tóm tắt ngắn, sau đó giữ tóm tắt cùng các lượt mới.
3. **Lọc theo mức liên quan:** chỉ đưa các message liên quan đến câu hỏi hiện tại vào prompt.
4. **Tách dữ liệu nghiệp vụ:** lưu các trạng thái có cấu trúc trong database, không dựa vào hội thoại để làm nguồn dữ liệu chính xác duy nhất.
5. **Dành ngân sách cho output:** giữ đủ chỗ cho câu trả lời dự kiến và các thành phần prompt khác.

Tóm tắt do model tạo ra cũng có thể sai hoặc bỏ sót chi tiết. Với quyết định, số liệu hoặc ràng buộc quan trọng, cần giữ nguồn có cấu trúc và kiểm tra lại trước khi dùng bản tóm tắt làm ngữ cảnh.

## 8. Cô lập conversation và bảo vệ dữ liệu

Memory chứa nội dung người dùng đã gửi, có thể gồm thông tin cá nhân, bí mật kinh doanh hoặc dữ liệu nhạy cảm. Một lỗi phổ biến là dùng conversation ID do client gửi mà không xác thực quyền truy cập. Kẻ tấn công có thể đoán hoặc lấy ID của cuộc hội thoại khác và khiến hệ thống nạp nhầm lịch sử.

Áp dụng các nguyên tắc sau:

- Sinh ID đủ khó đoán hoặc dùng ID nội bộ; không xem ID là bằng chứng xác thực.
- Mỗi request phải kiểm tra user/tenant hiện tại có quyền với conversation ID.
- Phân vùng dữ liệu theo tenant và enforce quyền ở tầng repository/service.
- Không chia sẻ cùng một conversation ID giữa người dùng độc lập.
- Có retention và thao tác xóa lịch sử theo chính sách dữ liệu.
- Mã hóa dữ liệu khi truyền/lưu và giới hạn quyền truy cập database.
- Không log toàn bộ message hoặc prompt nếu không có mục đích và biện pháp bảo vệ rõ ràng.
- Xem nội dung trong memory là dữ liệu không đáng tin cậy; lịch sử có thể chứa prompt injection hoặc chỉ dẫn độc hại do người dùng cung cấp.

Memory chỉ cung cấp ngữ cảnh. Nó không cấp quyền thực hiện hành động. Trước khi gọi tool để đọc hồ sơ, gửi email, thay đổi dữ liệu hoặc thực hiện giao dịch, backend vẫn phải kiểm tra quyền của người dùng và xác nhận tham số theo nghiệp vụ.

## 9. Lỗi và tình huống cần xử lý

| Tình huống | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Model không hiểu câu hỏi tiếp nối | Không tải lịch sử hoặc conversation ID thay đổi | Kiểm tra ID ở mọi lượt và xác nhận advisor được áp dụng |
| Lịch sử của hai người dùng bị trộn | Dùng chung conversation ID hoặc thiếu kiểm tra quyền | Tách ID theo user/tenant và xác thực ở backend |
| Mất lịch sử sau restart | Dùng repository chỉ lưu trong RAM | Chọn repository bền vững và kiểm tra backup/restore |
| Mất lịch sử khi chạy nhiều instance | Mỗi instance giữ memory riêng | Dùng storage chia sẻ hoặc định tuyến có chủ đích; ưu tiên repository dùng chung |
| Prompt tăng quá dài | Giữ quá nhiều message hoặc message có tài liệu lớn | Giới hạn cửa sổ theo token, lọc hoặc tóm tắt lịch sử |
| Message bị lặp | Retry hoặc request đồng thời ghi cùng một lượt nhiều lần | Dùng request ID/idempotency key và transaction phù hợp |
| Thứ tự hội thoại sai | Hai request cùng conversation xử lý song song | Tuần tự hóa theo conversation hoặc dùng cơ chế version/optimistic locking |
| Nội dung cũ tiếp tục được sử dụng sau khi người dùng xóa | Cache, bản tóm tắt hoặc kho vector còn giữ dữ liệu | Xóa hoặc vô hiệu hóa mọi bản sao liên quan theo chính sách lưu trữ |

Với cùng một conversation, hai request đồng thời có thể cùng đọc một trạng thái lịch sử rồi ghi kết quả theo thứ tự không mong muốn. Nếu thứ tự hội thoại quan trọng, hãy tuần tự hóa xử lý theo conversation ID hoặc thiết kế versioning và xử lý xung đột.

## 10. Kiểm thử hai cách quản lý lịch sử

### 10.1. Kiểm thử thủ công

Với cách tự gửi lịch sử, kiểm thử rằng:

- Lượt đầu tạo đúng system và user message.
- Lượt tiếp theo tải các message theo đúng thứ tự.
- Câu hỏi mới chỉ được thêm một lần.
- Chỉ lưu câu trả lời assistant sau khi lời gọi hoàn tất.
- Lịch sử được lọc khi vượt giới hạn đã đặt.
- Conversation khác không nhận message của nhau.

### 10.2. Kiểm thử memory advisor

Với `ChatMemory`, có thể dùng repository trong bộ nhớ và model giả để kiểm tra việc nạp/cập nhật message mà không gọi provider thật. Kiểm thử hai lượt có cùng conversation ID và một lượt có ID khác; xác nhận ngữ cảnh được cô lập. Cũng cần kiểm tra advisor có được gắn vào đúng `ChatClient` và tham số conversation ID được truyền ở mọi request.

Ví dụ luồng kiểm thử ở mức khái niệm:

```text
conversation-A: "Tên dự án là Atlas" -> assistant trả lời
conversation-A: "Tên dự án là gì?" -> ngữ cảnh có lượt trước
conversation-B: "Tên dự án là gì?" -> không được nhận lịch sử của A
```

Trong test thực tế, không phụ thuộc câu chữ đầu ra cố định của LLM. Có thể dùng stub model để xác nhận prompt nhận được có chứa hoặc không chứa các message mong đợi. Kiểm thử tích hợp với provider thật nên tách riêng, bật có chủ đích và không dùng dữ liệu nhạy cảm.

## 11. Chọn cách nào cho ứng dụng?

Chọn tự gửi lại lịch sử khi ứng dụng cần kiểm soát chi tiết cách truy vấn, lọc, ghép hoặc chuyển đổi message; khi lịch sử gắn chặt với workflow nghiệp vụ; hoặc khi cần một quy trình lưu trữ đặc thù.

Chọn `ChatMemory` cùng advisor khi ứng dụng có hội thoại nhiều lượt theo quy tắc phổ biến và muốn giảm mã lặp trong từng service. Vẫn cần cấu hình repository, conversation ID, cửa sổ message, quyền truy cập và retention.

Có thể kết hợp hai cách: repository lưu lịch sử chuẩn của nghiệp vụ; một lớp chọn lọc tạo context cho request; advisor hỗ trợ memory cho những đoạn hội thoại thông thường. Cần tránh để cả service và advisor cùng thêm một message, gây trùng lịch sử hoặc lưu lặp câu trả lời.

## 12. Checklist trước khi đưa chat memory vào production

- [ ] Đã xác định rõ conversation ID được tạo và xác thực ở backend.
- [ ] Đã chọn giữa tự gửi lịch sử và `ChatMemory` theo nhu cầu kiểm soát.
- [ ] Nếu dùng advisor, đã truyền `ChatMemory.CONVERSATION_ID` cho mọi request liên quan.
- [ ] Đã chọn repository phù hợp với restart, nhiều instance và yêu cầu độ bền.
- [ ] Đã đặt giới hạn cửa sổ và ngân sách token cho lịch sử.
- [ ] Đã có chiến lược tóm tắt/lọc khi hội thoại dài.
- [ ] Đã kiểm tra chống ghi trùng, retry và request đồng thời.
- [ ] Đã cô lập message theo user/tenant và kiểm tra quyền đọc/xóa.
- [ ] Đã định nghĩa retention, xóa dữ liệu, backup và kiểm soát truy cập.
- [ ] Đã bảo vệ log và xem nội dung memory là dữ liệu không đáng tin cậy.
- [ ] Đã kiểm thử nhiều lượt, nhiều conversation và lỗi repository mà không phụ thuộc provider thật.

## Kết luận

Gửi lại lịch sử là cách ứng dụng tự tải, chọn và ghép message vào mỗi `Prompt`; `ChatMemory` kết hợp advisor giúp tự động hóa việc lấy và cập nhật lịch sử quanh lời gọi `ChatClient`. Cả hai đều lưu ngữ cảnh bên ngoài model và cần conversation ID, giới hạn cửa sổ, repository cùng chính sách bảo vệ dữ liệu. Chọn cách phù hợp với mức độ kiểm soát cần thiết, sau đó kiểm thử thứ tự message, cô lập conversation, retry và hành vi khi triển khai nhiều instance.
