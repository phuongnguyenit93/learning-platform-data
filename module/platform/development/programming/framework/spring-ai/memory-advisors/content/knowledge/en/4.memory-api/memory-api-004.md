# Xóa bộ nhớ một hội thoại bằng ChatMemory.clear

Trong một trợ lý AI hỗ trợ nhiều lượt trò chuyện, người dùng có thể muốn **bắt đầu lại từ đầu**, xóa ngữ cảnh cũ hoặc kết thúc một phiên trao đổi. Trong Spring AI, thao tác cốt lõi cho nhu cầu đó là **ChatMemory.clear(conversationId)**: yêu cầu ChatMemory xóa các thông điệp đang được quản lý cho **một mã hội thoại xác định**.

Bài học nằm trong chương **API bộ nhớ** của module **SPRING_AI_MEMORY_ADVISORS**. Sau bài này, bạn sẽ biết cách xác định đúng conversation ID, xóa bộ nhớ khi dùng ChatClient và Memory Advisor, kiểm tra kết quả bằng ChatMemory.get, tránh ảnh hưởng hội thoại khác, và hiểu giới hạn của thao tác xóa đối với ChatMemoryRepository, Vector Store, quyền riêng tư, chi phí và tính nhất quán.

## 1. ChatMemory.clear giải quyết vấn đề gì?

Một lời gọi mô hình ngôn ngữ không mặc nhiên biết các câu hỏi của người dùng trong quá khứ. Ứng dụng Spring AI thường gắn **Memory Advisor** vào ChatClient để lấy lịch sử từ ChatMemory và thêm lịch sử đó vào yêu cầu mới. ChatMemory có thể dùng **ChatMemoryRepository** để lưu thông điệp trong bộ nhớ tiến trình hoặc cơ sở dữ liệu.

Khi cần quên những thông điệp của một hội thoại, gọi:

~~~java
chatMemory.clear(conversationId);
~~~

Trong đó, **conversationId** là khóa định danh của cuộc hội thoại cần xóa. Hành vi mong đợi là các Message được quản lý dưới khóa này không còn được ChatMemory trả về ở những lần truy xuất tiếp theo.

Ví dụ minh họa:

~~~text
Trước khi clear("thread-A"):

thread-A:
  User:      "Tôi đang học Spring AI"
  Assistant: "Tôi sẽ giải thích theo Java"
thread-B:
  User:      "Tôi đang học Kotlin"
  Assistant: "Tôi sẽ dùng ví dụ Kotlin"

Sau khi clear("thread-A"):

thread-A: []
thread-B:
  User:      "Tôi đang học Kotlin"
  Assistant: "Tôi sẽ dùng ví dụ Kotlin"
~~~

**Điểm cốt lõi:** clear được gọi với **một conversation ID**. Nó không có ý nghĩa “xóa tất cả cuộc hội thoại của mọi người dùng”, và không phải một câu lệnh gửi tới mô hình để yêu cầu mô hình tự quên.

### Phân biệt các thao tác trong ChatMemory

| API | Mục đích | Ảnh hưởng thường gặp |
| --- | --- | --- |
| **add(conversationId, messages)** | Thêm thông điệp vào bộ nhớ của một hội thoại. | Các Message mới có thể xuất hiện khi truy xuất lịch sử, tùy chính sách cửa sổ. |
| **get(conversationId)** | Truy xuất các thông điệp ChatMemory đang quản lý cho hội thoại đó. | Phục vụ đưa ngữ cảnh vào Prompt; không có nghĩa truy vấn toàn bộ transcript lưu vĩnh viễn. |
| **clear(conversationId)** | Xóa những thông điệp đang được quản lý cho hội thoại đó. | Những lượt tiếp theo không còn nhận lại các thông điệp đã xóa từ chính ChatMemory này. |

**ChatMemory** là giao diện thao tác ở tầng bộ nhớ; **ChatMemoryRepository** là tầng lưu trữ mà một triển khai ChatMemory có thể sử dụng. Ứng dụng nên gọi thao tác thông qua ChatMemory để nhất quán với trừu tượng và chính sách đang dùng, thay vì tự ý xóa bản ghi trong database rồi giả định mọi bản sao/trạng thái bộ nhớ đã đồng bộ.

## 2. Vị trí của clear trong vòng đời hội thoại

Hãy hình dung một ứng dụng dùng ChatClient với MessageChatMemoryAdvisor. Trong hai lượt đầu, Advisor nạp các Message cũ rồi ghi thêm lượt hỏi đáp. Khi người dùng chọn “Xóa ngữ cảnh”, ứng dụng gọi ChatMemory.clear bằng **đúng ID mà Advisor đang dùng**.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant API as Ứng dụng
    participant M as ChatMemory
    participant R as ChatMemoryRepository
    participant A as Memory Advisor
    participant L as ChatModel

    U->>API: Yêu cầu xóa ngữ cảnh thread-A
    API->>API: Xác thực và kiểm tra quyền với thread-A
    API->>M: clear("thread-A")
    M->>R: Xóa thông điệp của thread-A
    R-->>M: Hoàn tất thao tác xóa
    M-->>API: Hoàn tất
    API-->>U: Đã làm mới bộ nhớ hội thoại
    U->>API: Câu hỏi mới trong thread-A
    API->>A: Prompt mới + conversationId thread-A
    A->>M: get("thread-A")
    M->>R: Đọc lịch sử còn lại
    R-->>M: Không có thông điệp trước đó
    M-->>A: []
    A->>L: Yêu cầu mới không có lịch sử vừa xóa
    L-->>A: Câu trả lời
    A-->>API: Kết quả và cập nhật bộ nhớ mới
    API-->>U: Câu trả lời
~~~

Sơ đồ mô tả đường đi **khái niệm** trong tình huống không có yêu cầu đang xử lý đồng thời. Chi tiết thứ tự ghi Message hoặc cách truy xuất khác nhau theo Advisor và phiên bản Spring AI. Đặc biệt, ứng dụng phải xử lý riêng những yêu cầu cũ còn đang chạy nếu muốn cam kết sau khi xóa sẽ không có thông điệp cũ được ghi trở lại.

Có ba ranh giới cần phân biệt:

1. **Xóa bộ nhớ quản lý bởi ChatMemory:** lịch sử được trả về qua ChatMemory.get(conversationId) thay đổi.
2. **Đổi Prompt gửi tới mô hình ở tương lai:** Memory Advisor sẽ không tự thêm lại những Message vừa được xóa từ nguồn ChatMemory đó.
3. **Xóa mọi bản sao dữ liệu:** đây là bài toán rộng hơn, vì transcript, log, bản sao lưu, dữ liệu đã gửi tới nhà cung cấp mô hình hoặc Vector Store có thể được quản lý riêng.

Hành vi ở mục 1 không tự động bảo đảm mục 3.

## 3. Ví dụ tối giản: thêm, đọc, xóa rồi đọc lại

Để thực hành mà không cần gọi API mô hình, có thể sử dụng **MessageWindowChatMemory** và **InMemoryChatMemoryRepository**. Đoạn code dưới đây minh họa API phổ biến trong Spring AI 1.x; hãy đồng bộ dependency với phiên bản Spring AI của ứng dụng.

~~~java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

public class ClearMemoryDemo {

    public static void main(String[] args) {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(10)
                .build();

        String threadA = "thread-A";
        String threadB = "thread-B";

        memory.add(threadA, List.of(
                new UserMessage("Tôi học Spring AI bằng Java.")
        ));
        memory.add(threadB, List.of(
                new UserMessage("Tôi học Kotlin.")
        ));

        System.out.println(memory.get(threadA).size()); // 1
        System.out.println(memory.get(threadB).size()); // 1

        memory.clear(threadA);

        System.out.println(memory.get(threadA).isEmpty()); // true
        System.out.println(memory.get(threadB).size());    // 1
    }
}
~~~

Trong ví dụ:

- Hai khóa threadA và threadB đại diện hai hội thoại riêng.
- Sau khi gọi clear(threadA), danh sách các Message của A đang được ChatMemory quản lý trở thành rỗng.
- Các Message của threadB vẫn còn, vì thao tác xóa nhắm vào ID của A.

Đây là kiểm tra tại lớp ChatMemory. Nó không khẳng định dữ liệu đã biến mất khỏi mọi hệ thống phụ trợ. InMemoryChatMemoryRepository phù hợp với demo, nhưng không bền vững khi tiến trình khởi động lại.

### Điều gì xảy ra nếu gọi clear nhiều lần?

Với một triển khai ChatMemory thông thường, xóa hội thoại đã rỗng sẽ giữ kết quả truy xuất ở trạng thái rỗng. Đây là tính chất hữu ích khi ứng dụng retry yêu cầu xóa. Dù vậy, khi dùng repository tùy chỉnh, bạn vẫn nên kiểm tra cách triển khai xử lý trường hợp không có bản ghi và cách nó báo lỗi.

### Khi nào cần dùng clear thay vì chờ cửa sổ tự loại Message?

MessageWindowChatMemory giới hạn **số lượng Message gần đây**. Việc các Message cũ dần bị loại là chính sách duy trì ngữ cảnh ngắn; clear là hành động **có chủ đích xóa toàn bộ bộ nhớ đang quản lý của một conversation ID**, ngay cả khi cửa sổ vẫn còn nhiều thông điệp.

Hai cơ chế phục vụ mục tiêu khác nhau. Ví dụ, một người dùng muốn bắt đầu cuộc hội thoại mới ngay sau khi thảo luận thông tin nhạy cảm không nên phải tiếp tục hỏi đủ nhiều lần chỉ để dữ liệu cũ ra khỏi cửa sổ.

## 4. Gọi clear trong ứng dụng có ChatClient và Memory Advisor

Một cấu hình đơn giản kết nối **ChatClient → MessageChatMemoryAdvisor → ChatMemory → Repository** như sau:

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
public class MemoryConfig {

    @Bean
    ChatMemory chatMemory() {
        return MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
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

Đối tượng ChatMemory trong bean trên **phải là cùng bộ nhớ logic** mà Advisor dùng khi xử lý yêu cầu. Nếu ứng dụng tạo một ChatMemory khác để gọi clear, việc xóa có thể không ảnh hưởng nguồn mà Advisor đang truy xuất, nhất là khi các repository không dùng chung dữ liệu.

Một service có thể dùng cùng ChatMemory và ChatClient:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.stereotype.Service;

@Service
public class ConversationService {

    private final ChatClient chatClient;
    private final ChatMemory chatMemory;

    public ConversationService(
            ChatClient chatClient,
            ChatMemory chatMemory
    ) {
        this.chatClient = chatClient;
        this.chatMemory = chatMemory;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        ChatMemory.CONVERSATION_ID,
                        conversationId
                ))
                .call()
                .content();
    }

    public void clearConversation(String conversationId) {
        chatMemory.clear(conversationId);
    }
}
~~~

Điểm quan trọng nhất của đoạn code là phương thức ask và clearConversation sử dụng **cùng chuỗi conversationId**. Nếu lời gọi hỏi đáp dùng "user42:thread9" nhưng thao tác xóa lại dùng "thread9", hai khóa khác nhau và lịch sử thực tế có thể vẫn còn.

### Quy trình kiểm tra thủ công

Giả sử ứng dụng đã cấu hình ChatModel và các bean ở trên:

~~~java
String conversationId = "user42:thread9";

service.ask(conversationId,
        "Tôi muốn mọi ví dụ đều dùng Java.");

service.ask(conversationId,
        "Ngôn ngữ lập trình tôi muốn sử dụng là gì?");

service.clearConversation(conversationId);

String afterClear = service.ask(conversationId,
        "Ngôn ngữ lập trình tôi vừa yêu cầu là gì?");
~~~

Lời gọi cuối diễn ra sau clear. **Memory Advisor không còn lịch sử trước đó để lấy từ ChatMemory cho conversationId này**. Nhưng không nên kiểm tra thành công chỉ bằng cách kỳ vọng mô hình trả về một câu cụ thể: mô hình có thể suy đoán ngôn ngữ, nhận thông tin từ system prompt, từ Vector Store, hoặc từ các nguồn ngữ cảnh khác. Kết quả chắc chắn cần kiểm tra ở tầng bộ nhớ bằng ChatMemory.get(conversationId) ngay sau clear, trước khi gửi lượt mới.

## 5. Conversation ID và quyền xóa: tránh xóa nhầm hội thoại

**conversationId là khóa dữ liệu, không phải bằng chứng về quyền truy cập.** Nếu client được phép truyền tùy ý ID của người khác, kẻ xấu có thể xóa lịch sử ngoài phạm vi của mình dù ChatMemory.clear hoạt động hoàn toàn đúng theo API.

Một thiết kế ứng dụng cần:

1. Lấy danh tính người dùng và tenant từ nguồn **đã xác thực**.
2. Kiểm tra người đó có quyền với thread cần thao tác.
3. Tạo conversation ID **nhất quán** với ID sử dụng khi gọi ChatClient.
4. Chỉ sau đó gọi ChatMemory.clear(conversationId).

Ví dụ dùng một endpoint REST. **ThreadAccessService** ở đây là dịch vụ phân quyền nghiệp vụ mà ứng dụng cần tự triển khai:

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/threads")
public class ThreadMemoryController {

    private final ConversationService conversationService;
    private final ThreadAccessService threadAccessService;

    public ThreadMemoryController(
            ConversationService conversationService,
            ThreadAccessService threadAccessService
    ) {
        this.conversationService = conversationService;
        this.threadAccessService = threadAccessService;
    }

    @DeleteMapping("/{threadId}/memory")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void clearMemory(
            @PathVariable UUID threadId,
            Authentication authentication
    ) {
        String userId = authentication.getName();

        // Phải ném lỗi nếu người dùng không được phép xóa bộ nhớ thread.
        threadAccessService.assertCanClearMemory(userId, threadId);

        // Cùng quy tắc tạo ID phải được dùng khi gọi ChatClient.
        String conversationId = userId + ":" + threadId;
        conversationService.clearConversation(conversationId);
    }
}
~~~

Endpoint minh họa cơ chế xác thực và ủy quyền; để biên dịch dự án cần dependency Spring Web, Spring Security và triển khai ThreadAccessService. Trong hệ thống đa tenant hoặc hội thoại được chia sẻ, quy tắc tạo ID phải phù hợp mô hình sở hữu của ứng dụng (thường có tenant ID và thread ID do máy chủ quản lý), tránh ghép tùy tiện các đầu vào không được chuẩn hóa.

**Trả HTTP 204** chỉ nên diễn ra sau khi phương thức xóa hoàn tất mà không báo lỗi. Tuy nhiên, kết quả này chỉ đại diện cho phạm vi của thao tác xóa bộ nhớ; không tự chứng nhận mọi bản sao ở log, kho transcript, vector hay backup đã được tiêu hủy.

### “Làm mới ngữ cảnh” và “Xóa cuộc hội thoại” có giống nhau?

Không nhất thiết. Trong sản phẩm, hai nút có thể mang ý nghĩa khác nhau:

| Tác vụ sản phẩm | Cần xử lý |
| --- | --- |
| **Làm mới bộ nhớ hội thoại** | ChatMemory.clear đúng conversation ID; giữ thread và cho phép trò chuyện tiếp không dùng lịch sử vừa xóa. |
| **Tạo cuộc hội thoại mới** | Sinh conversation ID mới; tùy yêu cầu nghiệp vụ có thể giữ lại bộ nhớ của thread cũ để người dùng quay lại. |
| **Xóa lịch sử trò chuyện hiển thị** | Xóa transcript mà giao diện sử dụng; nếu chatbot còn ChatMemory, phải đồng bộ với chính sách sản phẩm. |
| **Yêu cầu xóa dữ liệu cá nhân** | Xác định và xử lý dữ liệu liên quan trên mọi kho được phép lưu, gồm transcript, ChatMemory, Vector Store và các bản sao khác theo chính sách. |

Không nên ánh xạ tất cả những hành động này vào một lệnh clear rồi khẳng định mọi nơi đã được xóa.

## 6. Xóa có tác động gì tới ChatMemoryRepository?

Khi dùng MessageWindowChatMemory, ChatMemory thường ủy quyền việc lưu và truy xuất Message cho ChatMemoryRepository. Gọi clear là thao tác ở tầng ChatMemory; tầng dưới cần thực hiện việc xóa theo backend tương ứng.

| Loại lưu trữ | Tác động mong đợi của clear | Điều cần kiểm tra |
| --- | --- | --- |
| **InMemoryChatMemoryRepository** | Loại bỏ thông điệp gắn với conversation ID trong tiến trình đang dùng repository. | Có bao nhiêu instance, mỗi instance có chung dữ liệu hay không? |
| **Repository dùng JDBC** | Cập nhật/xóa thông điệp của ID trong kho dữ liệu quan hệ theo triển khai tương ứng. | Transaction, lỗi kết nối, cache, tính bền vững và quyền truy cập. |
| **Repository tự xây dựng** | Hành vi phụ thuộc cách triển khai hợp đồng lưu trữ. | Có xóa đúng phạm vi ID, xử lý retry, đồng thời, bản sao và TTL không? |

Trong môi trường nhiều instance, chỉ gọi clear trên một repository **lưu trong RAM** không thể làm các instance khác quên lịch sử đang giữ riêng. Kho dữ liệu chia sẻ hỗ trợ tính nhất quán tốt hơn nhưng không tự xử lý mọi cache hoặc yêu cầu đang chạy.

Khi cần biết dữ liệu được xóa vật lý lúc nào, phải xem xét cơ chế backend: transaction đã commit chưa, có replica hay cache nào, dữ liệu nằm trong log giao dịch hoặc backup bao lâu, và chính sách lưu giữ áp dụng ra sao. **ChatMemory.clear không cung cấp một cam kết xóa vật lý đồng thời ở mọi lớp lưu trữ.**

## 7. Tình huống khó: xóa trong khi yêu cầu khác vẫn đang chạy

Đây là vấn đề quan trọng khi chatbot xử lý bất đồng bộ hoặc streaming.

Giả sử trong cùng thread-A có hai thao tác:

- **Yêu cầu A:** bắt đầu gọi mô hình, Advisor đã đọc lịch sử cũ nhưng mô hình chưa trả lời xong.
- **Yêu cầu B:** người dùng nhấn “Xóa bộ nhớ”, ứng dụng gọi clear("thread-A").

Nếu yêu cầu A hoàn tất **sau khi** B đã xóa, Advisor có thể ghi lượt trao đổi A trở lại ChatMemory. Kết quả là lịch sử xuất hiện trở lại dù B đã clear thành công tại thời điểm gọi.

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Yêu cầu A đang chạy
    participant M as ChatMemory
    participant B as Yêu cầu xóa B
    participant L as ChatModel

    A->>M: get("thread-A")
    M-->>A: Lịch sử trước đó
    A->>L: Gọi mô hình bằng lịch sử cũ
    B->>M: clear("thread-A")
    M-->>B: Hoàn tất, bộ nhớ đang rỗng
    L-->>A: Trả lời cho yêu cầu A
    A->>M: add("thread-A", lượt A)
    Note over M: Hội thoại có Message trở lại
~~~

Đây là **race condition** thuộc vòng đời ứng dụng; việc clear chạy thành công không đồng nghĩa đã hủy các lời gọi mô hình đang chạy hoặc các Message mà những lời gọi đó đang giữ trong bộ nhớ cục bộ.

Các chiến lược có thể cân nhắc:

- **Xử lý tuần tự theo conversation ID:** các yêu cầu hỏi đáp và xóa cùng thread được điều phối trong một luồng tác vụ logic. Khi xóa đến lượt, không còn thao tác cũ được ghi sau nó.
- **Epoch/version của hội thoại:** mỗi lần xóa tăng phiên bản; phản hồi của lượt cũ chỉ được ghi khi phiên bản lúc bắt đầu vẫn bằng phiên bản hiện hành.
- **Hủy/loại bỏ kết quả đang chạy:** nếu nghiệp vụ cần “xóa tức thì”, ứng dụng có thể hủy streaming hoặc không chấp nhận ghi tiếp từ những tác vụ thuộc thế hệ cũ.

Ở môi trường phân tán, lock trong một JVM có thể không đủ. Cần thiết kế cơ chế nhất quán tương ứng giữa nhiều instance. Đặc biệt, nếu sử dụng cơ chế version, việc **kiểm tra version và ghi** phải có bảo vệ phù hợp để tránh khoảng hở kiểm tra rồi bị thay đổi ngay trước lúc ghi.

### Clear và lời gọi mô hình đã được gửi

Nếu Prompt chứa lịch sử cũ **đã gửi tới mô hình** trước thời điểm clear, lệnh xóa tại repository không thể rút lại dữ liệu khỏi lời gọi đang xử lý. Chính sách dữ liệu của nhà cung cấp mô hình và cơ chế hủy request là một phạm vi khác, cần quản lý tại tầng tích hợp nhà cung cấp.

## 8. ChatMemory.clear không tự xóa Vector Store

Trong module này, ChatMemory có thể được kết hợp với một **Vector Store** để tìm lại ngữ cảnh lâu dài theo ý nghĩa. Đây là hai nguồn dữ liệu với mục đích khác nhau:

- **ChatMemory:** quản lý những Message của một conversation ID, thường ưu tiên các lượt gần nhất.
- **Vector Store:** lưu embedding và nội dung/metadata để truy xuất ngữ nghĩa. Thông tin liên quan có thể xuất hiện từ rất lâu, nằm ngoài cửa sổ hiện tại.

Ví dụ, người dùng từng nói “Tôi thích ví dụ Java” và hệ thống lưu sở thích đó vào Vector Store như một ký ức dài hạn. Khi người dùng gọi clear("thread-A"), danh sách Message của thread-A trong ChatMemory có thể rỗng nhưng truy vấn ngữ nghĩa vẫn tìm thấy sở thích cũ.

~~~mermaid
flowchart TD
    U["Người dùng yêu cầu xóa thread-A"] --> API["Ứng dụng xác thực và phân quyền"]
    API --> C["ChatMemory.clear(thread-A)"]
    C --> R[("ChatMemoryRepository")]
    API -. "Nếu chính sách yêu cầu xóa thêm" .-> D["Dịch vụ quản lý dữ liệu"]
    D --> T[("Kho transcript")]
    D --> V[("Vector Store")]
    D --> O[("Các bản sao/log theo chính sách")]
~~~

**Đừng đồng nhất thao tác xóa ChatMemory với xóa trí nhớ ngữ nghĩa.** Nếu sản phẩm cho phép “xóa tất cả dữ liệu hội thoại”, cần biết những document/vector nào thuộc thread hoặc người dùng nào, áp dụng bộ lọc quyền, và xóa theo ID/phạm vi được kiểm soát. Không được xóa toàn bộ Vector Store hoặc dữ liệu của các thread khác vì một yêu cầu dành riêng cho một hội thoại.

Metadata như tenant, user, thread, thời gian tạo và nguồn trích xuất giúp khoanh vùng bản ghi khi cần chỉnh sửa hoặc xóa. Tuy nhiên, quyền truy cập vẫn phải được kiểm tra ở tầng nghiệp vụ trước khi truy vấn hay xóa.

## 9. Quyền riêng tư, chi phí và lưu giữ dữ liệu

Xóa bộ nhớ ảnh hưởng trực tiếp đến dữ liệu có thể được đưa vào Prompt ở những lượt sau. Vì thế, chức năng này liên quan cả đến trải nghiệm người dùng lẫn quyền riêng tư.

**Phạm vi đúng:** không cho client tự chỉ định conversation ID bất kỳ rồi gọi clear. Hãy kiểm tra người dùng/tenant đã xác thực và quyền sở hữu thread; ghi lại kết quả vận hành ở mức cần thiết mà không ghi nguyên văn dữ liệu nhạy cảm.

**Lưu giữ và xóa:** nếu hệ thống có ChatMemoryRepository bền vững, transcript, bản sao lưu, log và Vector Store, cần phân biệt việc làm rỗng ngữ cảnh với yêu cầu xóa dữ liệu rộng hơn. Thời hạn lưu và cơ chế xóa nên được tài liệu hóa theo từng kho.

**Chi phí:** sau clear, các lượt mới thường ít Message lịch sử hơn, nên có thể tiết kiệm token của Prompt. Tuy nhiên, clear không tự xóa tài liệu retrieval hoặc SystemMessage cố định; chi phí cũng không nhất thiết giảm đáng kể nếu các nguồn này đang chiếm phần lớn Prompt.

**Nhất quán:** việc người dùng nhìn thấy một giao diện lịch sử trống trong khi Advisor vẫn đọc được Message cũ là lỗi trải nghiệm và có thể là rủi ro riêng tư. Cần xác định nguồn sự thật và đồng bộ giữa giao diện, transcript, bộ nhớ mô hình và chức năng xóa.

## 10. Kiểm thử thao tác xóa

Kiểm thử quan trọng nhất là **xóa một hội thoại, giữ nguyên hội thoại khác**. Có thể viết một unit test sử dụng repository in-memory mà không cần gọi ChatModel.

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ChatMemoryClearTest {

    @Test
    void clearRemovesOnlyMessagesOfTargetConversation() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .maxMessages(20)
                .build();

        String target = "tenant-1:user-7:thread-A";
        String another = "tenant-1:user-7:thread-B";

        memory.add(target, List.of(new UserMessage("Thông tin của A")));
        memory.add(another, List.of(new UserMessage("Thông tin của B")));

        memory.clear(target);

        assertTrue(memory.get(target).isEmpty());
        assertEquals(1, memory.get(another).size());
    }

    @Test
    void clearLeavesConversationEmptyOnRepeatedCalls() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(new InMemoryChatMemoryRepository())
                .build();

        String conversationId = "thread-empty";
        memory.clear(conversationId);
        memory.clear(conversationId);

        assertTrue(memory.get(conversationId).isEmpty());
    }
}
~~~

Kiểm thử ở đây xác minh hợp đồng với triển khai in-memory trong tình huống tuần tự. Nó chưa kiểm chứng khả năng lưu bền vững, xóa qua nhiều instance hoặc race condition. Những vấn đề đó nên được kiểm tra thêm bằng integration test trên repository và môi trường thực tế mà ứng dụng triển khai.

### Các trường hợp nên kiểm tra riêng

| Tình huống | Điều cần xác minh |
| --- | --- |
| Xóa thread A khi thread B cùng tồn tại | A rỗng, B vẫn giữ nguyên dữ liệu. |
| Gửi câu hỏi mới sau clear | Advisor chỉ nạp bộ nhớ còn lại và Message mới, không nạp lại các Message đã xóa. |
| Gọi clear nhiều lần | Không sinh thêm Message và không gây lỗi không cần thiết theo hợp đồng triển khai. |
| Người dùng không có quyền với thread | Từ chối trước khi gọi clear; dữ liệu thread không đổi. |
| Hai yêu cầu đồng thời, một yêu cầu clear | Không có thao tác cũ ghi ngược lại lịch sử sau mốc xóa mà sản phẩm đã cam kết. |
| Backend repository gặp lỗi | Không trả thông báo xóa thành công khi thao tác lưu trữ thất bại. |
| Có thêm Vector Store/trancript | Mỗi kho được xử lý theo phạm vi và chính sách xóa đã định nghĩa. |

## 11. Chẩn đoán những lỗi thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Gọi clear nhưng bot vẫn nhớ nội dung cũ | ID dùng để clear khác ID mà Advisor dùng; nội dung còn trong nguồn khác. | So sánh conversation ID đã chuẩn hóa, kiểm tra ChatMemory.get sau clear và truy nguồn các Advisor. |
| Bộ nhớ chỉ mất ở một instance | Dùng repository in-memory riêng giữa các instance. | Dùng backend chung hoặc giải pháp đồng bộ phù hợp kiến trúc. |
| Xóa một thread lại làm mất lịch sử thread khác | Tái sử dụng conversation ID chung hoặc xây sai khóa. | Thiết kế ID tách biệt theo user/tenant/thread; kiểm thử phân vùng. |
| Lịch sử xuất hiện lại ngay sau khi xóa | Request cũ vẫn chạy và ghi Message sau clear. | Điều phối tuần tự, epoch hoặc cơ chế hủy/không ghi kết quả cũ. |
| Giao diện đã trống nhưng Advisor vẫn có lịch sử | Chỉ xóa transcript phía giao diện. | Đồng bộ thao tác xóa với ChatMemory của thread. |
| ChatMemory rỗng nhưng truy xuất ngữ nghĩa vẫn nhớ | Vector Store giữ ký ức đã lưu trước đó. | Xác định chính sách xóa ký ức dài hạn và xóa theo ID có kiểm tra quyền. |
| Clear thất bại khi dùng JDBC | Lỗi kết nối, transaction, schema hoặc quyền ghi. | Kiểm tra lỗi repository và chỉ báo thành công sau khi hoàn tất. |
| Xóa xong nhưng vẫn thấy chỉ dẫn hệ thống cũ | Chỉ dẫn là SystemMessage/thiết lập cố định được tạo lại mỗi yêu cầu. | Phân biệt cấu hình hệ thống với bộ nhớ hội thoại; clear không thay đổi system prompt. |

### Một hiểu lầm cần tránh

Nếu người dùng hỏi “Bạn còn nhớ tôi thích Java không?” ngay sau khi xóa, mô hình vẫn có thể trả lời “Java” do suy đoán hoặc do thông tin trong câu hỏi hiện tại. Đây không phải bằng chứng clear thất bại. Hãy kiểm tra **lịch sử thực sự được lấy từ ChatMemory** và **Prompt đã gửi tới mô hình**, với cơ chế quan sát bảo vệ dữ liệu nhạy cảm.

## 12. Bài thực hành tổng hợp

Hãy xây dựng một tính năng “Làm mới ngữ cảnh” cho chatbot Spring AI sử dụng ChatClient và MessageChatMemoryAdvisor:

1. Tạo hai conversation ID khác nhau, dùng cùng một ChatMemoryRepository.
2. Gửi ít nhất hai lượt hỏi đáp vào mỗi hội thoại, đảm bảo Message được lưu qua Advisor.
3. Gọi clear cho ID của hội thoại thứ nhất và đọc lại ChatMemory.get của cả hai ID.
4. Hỏi tiếp trong hội thoại thứ nhất, quan sát rằng các Message cũ của thread đó không còn được lấy từ ChatMemory.
5. Thử thực hiện thao tác xóa khi người dùng không có quyền với thread và xác minh ứng dụng từ chối yêu cầu.
6. Nếu có Vector Store cho bộ nhớ ngữ nghĩa, ghi rõ chiến lược xóa riêng: ký ức nào thuộc thread, ký ức nào thuộc người dùng, ký ức nào còn được giữ sau hành động “Làm mới ngữ cảnh”.
7. Mô phỏng hai yêu cầu đồng thời trong cùng thread, một yêu cầu đang gọi mô hình và một yêu cầu xóa; xem có cần cơ chế bảo vệ khỏi Message được ghi muộn không.

### Câu hỏi tự đánh giá

1. ChatMemory.clear cần tham số gì và vì sao tham số đó quan trọng đối với hệ thống nhiều người dùng?
2. Sau clear, ChatMemory.get(conversationId) dự kiến cho kết quả gì trong điều kiện không có thao tác ghi đồng thời?
3. Thay ChatMemoryRepository từ in-memory sang JDBC có làm thay đổi cách gọi ChatMemory.clear không? Những vấn đề vận hành nào vẫn cần xem xét?
4. Vì sao việc xóa Message trong ChatMemory không đồng nghĩa đã xóa embedding trong Vector Store?
5. Nếu ChatClient và thao tác clear dùng hai bean ChatMemory khác nhau, điều gì có thể xảy ra?
6. Tại sao một yêu cầu mô hình chưa hoàn thành có thể khiến bộ nhớ được ghi trở lại sau clear?
7. Nút “Bắt đầu chat mới” có nhất thiết phải gọi clear cho thread cũ không?
8. Cần kiểm tra quyền nào trước khi cho phép xóa bộ nhớ của một hội thoại?
9. Vì sao giảm số Message sau clear chỉ có thể giảm một phần chi phí token?
10. Làm thế nào kiểm tra rõ ràng việc xóa thành công mà không dựa vào một câu trả lời ngẫu nhiên của mô hình?

**Kết luận:** ChatMemory.clear(conversationId) là API trực tiếp để làm rỗng bộ nhớ của **một hội thoại** trong phạm vi ChatMemory đang quản lý. Để hành vi của chatbot đúng như mong đợi, hãy dùng cùng conversation ID với Memory Advisor của ChatClient, kiểm tra quyền trước khi xóa, xác minh bằng ChatMemory.get, xử lý yêu cầu đồng thời, và tách biệt chức năng xóa bộ nhớ khỏi quy trình xóa transcript, Vector Store hoặc mọi bản sao dữ liệu khác.
