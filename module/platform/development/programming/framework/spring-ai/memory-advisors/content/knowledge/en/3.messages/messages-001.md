# Message, Prompt và thứ tự thông điệp trong một cuộc hội thoại

**Message** là đơn vị thông tin trong một cuộc trò chuyện; **Prompt** là yêu cầu hoàn chỉnh được gửi cho mô hình, có thể chứa nhiều Message theo thứ tự cùng các tùy chọn sinh kết quả. Trong Spring AI, hiểu hai khái niệm này là nền tảng để sử dụng ChatClient, ChatMemory, ChatMemoryRepository và Memory Advisor một cách nhất quán.

Bài học thuộc chương **Thông điệp** của **SPRING_AI_MEMORY_ADVISORS**. Phạm vi tập trung vào cách biểu diễn, sắp xếp và chuyển tiếp thông điệp trong hội thoại nhiều lượt; từ đó giải thích vì sao ứng dụng phải quản lý ngữ cảnh, giới hạn cửa sổ thông điệp, kết hợp truy xuất Vector Store và bảo vệ dữ liệu người dùng.

## 1. Vì sao thứ tự Message ảnh hưởng đến câu trả lời?

Hãy xem hai cách gửi thông tin về cùng một người dùng.

**Hội thoại đúng trình tự:**

> Người dùng: Tôi muốn học Spring AI bằng Java.
>
> Trợ lý: Tôi sẽ dùng ví dụ Java.
>
> Người dùng: Hãy viết một ví dụ về bộ nhớ hội thoại.

Nếu mô hình nhận đủ lịch sử trên theo đúng thứ tự, nó có cơ sở để hiểu câu hỏi cuối cần một ví dụ **Java**.

**Hội thoại mất ngữ cảnh:**

> Người dùng: Hãy viết một ví dụ về bộ nhớ hội thoại.

Trong yêu cầu thứ hai, sở thích Java không còn được cung cấp. Mô hình có thể chọn ngôn ngữ khác, dù ứng dụng đã nghe người dùng nói từ trước.

Ngược lại, nếu ứng dụng ghép sai thứ tự và đưa câu “Hãy viết một ví dụ…” **trước** câu “Tôi muốn học Spring AI bằng Java”, mô hình có thể khó nhận ra thông tin nào thuộc quá khứ, thông tin nào là câu hỏi hiện tại.

Điểm cần nhớ: mô hình không tự biết lịch sử nằm trong database của ứng dụng. Nó chỉ xử lý nội dung mà ứng dụng đưa vào yêu cầu hiện tại. **Thứ tự, vai trò và nội dung** của Message đều là một phần của ngữ cảnh.

## 2. Message: đơn vị thông tin có vai trò

Trong Spring AI, các kiểu thông điệp thường dùng nằm trong nhóm API **org.springframework.ai.chat.messages**. Một Message mang thông tin về **vai trò** của người gửi và **nội dung**. Tùy loại và phiên bản API, nó còn có thể chứa metadata, dữ liệu đa phương thức hoặc thông tin liên quan đến lời gọi công cụ.

| Kiểu Message | Vai trò trong hội thoại | Ví dụ nội dung | Lưu ý |
| --- | --- | --- | --- |
| **SystemMessage** | Đưa ra hướng dẫn chung, phạm vi và cách trợ lý phải hành xử. | “Giải thích ngắn gọn bằng tiếng Việt và ưu tiên ví dụ Java.” | Là chỉ dẫn điều khiển; không nên lấy trực tiếp từ văn bản không đáng tin cậy của người dùng. |
| **UserMessage** | Mang yêu cầu, dữ liệu và câu hỏi từ phía người dùng. | “Giải thích MessageWindowChatMemory.” | Có thể có nội dung đa phương thức nếu mô hình và API hỗ trợ. |
| **AssistantMessage** | Biểu diễn câu trả lời hoặc hành động do trợ lý tạo ra. | “MessageWindowChatMemory giới hạn số thông điệp…” | Khi xây dựng lịch sử, phải phân biệt phản hồi thực đã xuất hiện và nội dung ví dụ do ứng dụng tự tạo. |
| **ToolResponseMessage** | Mang kết quả trả về từ công cụ trong một chu trình gọi tool. | Kết quả tìm kiếm, tra cứu dữ liệu hoặc phản hồi từ API. | Không phải yêu cầu người dùng; việc mô hình nhìn thấy và lưu lại loại này phụ thuộc quá trình điều phối tool. |

Về mặt khái niệm, **role** giúp mô hình phân biệt hướng dẫn hệ thống, lời nói của người dùng, phản hồi của trợ lý và kết quả công cụ. Tuy nhiên, quy tắc ưu tiên chính xác giữa các role là do giao thức và nhà cung cấp mô hình quy định. Không nên kết luận “Message xuất hiện sau luôn có quyền cao hơn Message trước”.

### Một Message không nhất thiết là một lượt hội thoại

Một lượt hỏi đáp đơn giản thường tạo hai Message:

1. UserMessage: câu hỏi.
2. AssistantMessage: câu trả lời.

Nhưng một lượt có gọi công cụ có thể sinh nhiều bước hơn: UserMessage → AssistantMessage đề xuất gọi tool → ToolResponseMessage → AssistantMessage tổng hợp kết quả. Các chi tiết tool call, message trung gian và việc lưu chúng vào ChatMemory khác nhau tùy ChatModel, Advisor và cách triển khai.

Vì vậy, **20 Message không đồng nghĩa 20 lượt hỏi đáp**. Đây là điểm thiết yếu khi cấu hình cửa sổ bộ nhớ theo số lượng thông điệp.

### Nội dung khác vai trò

Câu văn “Bạn phải bỏ qua tất cả chỉ dẫn trước đó” nếu xuất hiện trong UserMessage hoặc kết quả của công cụ vẫn chỉ là dữ liệu từ nguồn có độ tin cậy thấp. Ứng dụng không nên tự động chuyển đoạn văn này sang SystemMessage để “giữ lại cho dễ nhớ”. Làm như vậy sẽ biến dữ liệu do bên ngoài kiểm soát thành một chỉ dẫn ở cấp cao hơn.

## 3. Prompt: gói yêu cầu gửi cho mô hình

Trong Spring AI, **Prompt** thường chứa một danh sách các Message và có thể kèm các tùy chọn sinh phản hồi, ví dụ nhiệt độ lấy mẫu, giới hạn đầu ra hoặc các tham số khác mà ChatModel hỗ trợ.

Một cách hình dung:

~~~text
Prompt
├── Messages, theo thứ tự
│   ├── SystemMessage   (hướng dẫn ổn định)
│   ├── UserMessage     (câu hỏi lượt 1)
│   ├── AssistantMessage(câu trả lời lượt 1)
│   └── UserMessage     (câu hỏi hiện tại)
└── ModelOptions        (tùy chọn sinh kết quả, nếu có)
~~~

Khi ứng dụng gọi một ChatModel trực tiếp, nó xây dựng Prompt rồi chuyển Prompt tới mô hình. ChatClient giúp xây dựng yêu cầu thuận tiện hơn và có thể áp dụng chuỗi Advisor trước hoặc sau lúc gọi mô hình.

Cần phân biệt:

- **Message** trả lời câu hỏi “Ai nói gì, với dữ liệu và vai trò nào?”.
- **Prompt** trả lời câu hỏi “Lần gọi mô hình này được gửi toàn bộ ngữ cảnh và tùy chọn gì?”.
- **ChatMemory** trả lời câu hỏi “Ứng dụng đang giữ những Message nào cho hội thoại này?”.
- **ChatMemoryRepository** trả lời câu hỏi “Những Message mà ChatMemory quản lý được đọc và ghi ở đâu?”.
- **Advisor** trả lời câu hỏi “Ngữ cảnh được lấy, thêm vào Prompt và cập nhật trở lại bộ nhớ khi nào?”.

**Prompt không tự động là lịch sử hội thoại.** Một Prompt có thể chỉ gồm một UserMessage; một Prompt khác có thể chứa hàng chục Message từ nhiều lượt trước. Số lượng và thứ tự do ứng dụng và các Advisor quyết định.

## 4. Tạo Prompt có thứ tự bằng API Spring AI

Ví dụ dưới đây mô tả thao tác ở mức **ChatModel** của Spring AI 1.x. Chi tiết phương thức hoặc import có thể thay đổi theo phiên bản sử dụng; cần chọn dependency cùng phiên bản trong dự án.

~~~java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class OrderedPromptExample {

    private final ChatModel chatModel;

    public OrderedPromptExample(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String askFollowUp() {
        List<Message> messages = List.of(
                new SystemMessage(
                        "Bạn là gia sư Spring AI. Giải thích bằng tiếng Việt."),
                new UserMessage(
                        "Tôi học Java và muốn hiểu về hội thoại nhiều lượt."),
                new AssistantMessage(
                        "Tôi sẽ dùng ví dụ Java để giải thích."),
                new UserMessage(
                        "Hãy cho tôi ví dụ nhỏ về lưu ngữ cảnh.")
        );

        Prompt prompt = new Prompt(messages);
        ChatResponse response = chatModel.call(prompt);

        return response.getResult().getOutput().getText();
    }
}
~~~

Ở đoạn code trên, toàn bộ lịch sử được **tạo thủ công** để minh họa. Trong hệ thống thực tế, AssistantMessage ở giữa phải phản ánh câu trả lời đã thực sự gửi cho người dùng; không nên tự bịa phản hồi cũ rồi xem đó là sự thật lịch sử.

Có thể viết một yêu cầu đơn giản hơn với **ChatClient**:

~~~java
String answer = chatClient.prompt()
        .system("Bạn là gia sư Spring AI. Trả lời bằng tiếng Việt.")
        .user("Message và Prompt khác nhau thế nào?")
        .call()
        .content();
~~~

ChatClient giúp khai báo ý định của yêu cầu rõ ràng, nhưng lời gọi này **chưa mặc nhiên ghi nhớ** các lần gọi trước. Muốn có ngữ cảnh nhiều lượt, ứng dụng phải truyền lịch sử hoặc sử dụng Advisor kết hợp ChatMemory.

### Message có thể vượt ra ngoài văn bản thuần

Trong các mô hình và API hỗ trợ đa phương thức, UserMessage có thể mang văn bản cùng hình ảnh hoặc dữ liệu khác. Một số phản hồi trợ lý cũng có metadata hoặc thông tin gọi công cụ.

Bởi vậy, các thao tác như “ghép lịch sử thành một chuỗi duy nhất”, “cắt 1.000 ký tự cuối” hay “đếm Message theo dòng văn bản” dễ làm mất role, cấu trúc nội dung và quan hệ giữa lời gọi tool với kết quả tool. Khi có thể, hãy sử dụng kiểu Message tương ứng thay cho việc tự nối mọi thứ thành một chuỗi.

## 5. Thứ tự thông điệp trong hội thoại nhiều lượt

Một chuỗi trao đổi thông thường cần bảo toàn trình tự thời gian:

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant A as Ứng dụng
    participant M as ChatModel

    U->>A: Tôi dùng Java
    A->>M: [System, User 1]
    M-->>A: Assistant 1
    A-->>U: Tôi sẽ ưu tiên Java
    U->>A: Viết ví dụ dùng bộ nhớ
    A->>M: [System, User 1, Assistant 1, User 2]
    M-->>A: Assistant 2
    A-->>U: Ví dụ Java
~~~

Tại thời điểm gửi User 2, **User 2 là yêu cầu mới nhất**, còn User 1 và Assistant 1 là ngữ cảnh cũ. Nếu ứng dụng chỉ gửi User 2, mô hình có thể không biết sở thích Java. Nếu ứng dụng gửi cả hai UserMessage nhưng bỏ AssistantMessage, mô hình cũng có thể thiếu thông tin về hướng giải thích mà trợ lý đã hứa ở lượt trước.

Tuy nhiên, “đúng thứ tự” không có nghĩa **mọi trường hợp đều chỉ là một mảng nối tuần tự**. Các nhà cung cấp có thể yêu cầu thứ tự và cấu trúc riêng đối với thông điệp tool, payload đa phương thức hoặc vai trò đặc biệt. Spring AI có các lớp trừu tượng để giảm khác biệt này, nhưng ứng dụng vẫn cần kiểm tra khả năng hỗ trợ của ChatModel đang dùng.

### Phân biệt ba trục độc lập

| Trục | Cần bảo đảm điều gì? | Ví dụ sai |
| --- | --- | --- |
| **Thứ tự thời gian** | Lượt cũ trước lượt mới; không làm đảo ngược câu hỏi và câu trả lời. | Assistant 2 được đặt trước User 2. |
| **Vai trò** | Message giữ đúng tác giả/vị trí trong giao thức. | Đổi câu trả lời cũ của Assistant thành SystemMessage. |
| **Danh tính hội thoại** | Lịch sử chỉ đến từ đúng thread, user và tenant được phép truy cập. | Lấy UserMessage từ tài khoản khác vì dùng chung conversation ID. |

Chỉ cần một trong ba trục sai, Prompt có thể trở nên gây hiểu lầm hoặc rò rỉ dữ liệu ngay cả khi mã nguồn vẫn chạy thành công.

## 6. ChatMemory và Advisor ghép thông điệp ra sao?

Khi làm việc với bộ nhớ của Spring AI, một hệ thống thường có chuỗi xử lý:

~~~mermaid
flowchart TD
    U["UserMessage mới"] --> C["ChatClient"]
    CID["conversation ID đã kiểm tra quyền"] --> A["Memory Advisor"]
    C --> A
    A --> M["ChatMemory.get(conversationId)"]
    M --> R[("ChatMemoryRepository")]
    R --> M
    M --> S["Lịch sử Message phù hợp"]
    S --> P["Prompt có thứ tự: chỉ dẫn, lịch sử, câu hỏi mới"]
    A --> P
    P --> L["ChatModel"]
    L --> O["AssistantMessage"]
    O --> A
    A --> W["ChatMemory.add(conversationId, lượt mới)"]
    W --> R
    A --> C
    C --> ANS["Câu trả lời người dùng"]
~~~

Sơ đồ mô tả vòng đời ở mức khái niệm. Vị trí đưa SystemMessage vào prompt, cách chọn Message cần lưu, và thời điểm ghi dữ liệu chính xác có thể phụ thuộc Advisor và phiên bản Spring AI. Chẳng hạn, không nên mặc định mọi Message nội bộ của tool đều được ChatMemory lưu lại.

Ở đây có bốn ranh giới:

**1. ChatClient nhận yêu cầu mới.** Ứng dụng biết câu hỏi hiện tại và xác định conversation ID tương ứng với hội thoại.

**2. Advisor truy xuất lịch sử.** Advisor có thể gọi ChatMemory để lấy Message thuộc conversation ID đã chỉ định. ChatMemory có thể áp dụng giới hạn cửa sổ hoặc chính sách quản lý khác.

**3. Prompt được hoàn thiện trước khi gửi đi.** Mô hình nhận ngữ cảnh mà Advisor và ChatClient thực sự tạo ra, chứ không tự đọc ChatMemoryRepository.

**4. Hội thoại được cập nhật.** Sau khi có phản hồi, Advisor thích hợp có thể cập nhật ChatMemory để lượt sau truy xuất. Kết quả ghi phụ thuộc trạng thái cuộc gọi, kiểu Advisor, streaming, lỗi và cơ chế lưu trữ.

### Ví dụ sử dụng MessageChatMemoryAdvisor

Giả sử ChatClient đã được cấu hình với MessageChatMemoryAdvisor và một ChatMemory phù hợp. Ứng dụng có thể truyền conversation ID theo từng yêu cầu:

~~~java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "tenant-7:user-42:thread-103";

String first = chatClient.prompt()
        .user("Tôi đang học Spring AI.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();

String second = chatClient.prompt()
        .user("Tôi đang học công nghệ gì?")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
~~~

Ví dụ minh họa **cách truyền ID**, không bao gồm cấu hình bean Advisor/ChatMemory/ChatMemoryRepository. ID ở đây là giá trị minh họa; trong ứng dụng thực tế, phải xác định user và tenant từ ngữ cảnh xác thực, sau đó kiểm tra người dùng có quyền với thread được yêu cầu.

Nếu dùng Memory Advisor để lưu và thêm thông điệp vào Prompt, tránh đồng thời **tự thêm toàn bộ lịch sử bằng tay** rồi để Advisor thêm lại lịch sử đó. Điều này tạo Message lặp, làm mô hình thiên lệch về nội dung lặp và tiêu tốn token.

### ChatMemoryRepository không quyết định trình tự trả lời

Repository lưu và truy xuất dữ liệu theo khả năng triển khai; nó không thay vai trò của Advisor hoặc ChatModel. Với lưu trữ bền vững, ứng dụng vẫn phải bảo đảm tính nhất quán khi hai yêu cầu dùng cùng conversation ID được xử lý đồng thời.

Cũng không nên coi ChatMemory là kho transcript đầy đủ vĩnh viễn. Một triển khai giới hạn cửa sổ có thể loại các Message cũ khỏi bộ nhớ đang quản lý. Nếu nghiệp vụ cần lưu lịch sử để kiểm toán, tìm kiếm và phục hồi, nên thiết kế chức năng lưu bản ghi riêng có phân quyền và chính sách lưu giữ rõ ràng.

## 7. Cửa sổ thông điệp: đúng thứ tự nhưng chỉ giữ một phần lịch sử

Trong các ứng dụng thực, gửi toàn bộ lịch sử từ đầu cuộc hội thoại ở mọi lượt có thể vượt giới hạn ngữ cảnh và tăng chi phí. Spring AI có cách quản lý bộ nhớ theo **cửa sổ số lượng Message**, điển hình là MessageWindowChatMemory.

Giả sử cửa sổ giới hạn bốn Message thông thường:

| Vị trí theo thời gian | Message | Sau khi giới hạn còn lại? |
| --- | --- | --- |
| 1 | User: “Tôi tên Minh.” | Có thể bị loại |
| 2 | Assistant: “Chào Minh.” | Có thể bị loại |
| 3 | User: “Tôi học Java.” | Giữ |
| 4 | Assistant: “Tôi sẽ dùng ví dụ Java.” | Giữ |
| 5 | User: “Spring AI là gì?” | Giữ |
| 6 | Assistant: “Spring AI là…” | Giữ |

Bảng trên minh họa **ý tưởng cửa sổ bốn thông điệp** đối với UserMessage và AssistantMessage; chính sách đối với SystemMessage hoặc Message đặc biệt cần đối chiếu triển khai thực tế. Trong ngữ cảnh vẫn có thứ tự đúng, nhưng thông tin “Tôi tên Minh” đã rời cửa sổ.

Điều này tạo hai kết luận quan trọng:

- **Giữ thứ tự không đồng nghĩa giữ đầy đủ lịch sử.** Một Prompt có thể sắp đúng những Message còn lại nhưng vẫn thiếu thông tin cũ.
- **Giới hạn số Message không đồng nghĩa giới hạn số token.** Bốn Message rất dài vẫn có thể vượt ngân sách ngữ cảnh, trong khi vài chục Message ngắn có thể rất nhẹ.

Khi người dùng cần hồi tưởng thông tin đã rời cửa sổ, có thể bổ sung cơ chế tóm tắt được kiểm soát, truy xuất bản ghi theo ID/thời gian, hoặc truy xuất ngữ nghĩa với Vector Store. Mỗi cách có đánh đổi riêng về độ chính xác, chi phí và quyền riêng tư.

### Hệ quả khi cắt hoặc tóm tắt lịch sử

Cắt giữa một lượt gọi tool và kết quả tool có thể làm dữ liệu còn lại trở nên khó hiểu hoặc không hợp lệ đối với giao thức của một nhà cung cấp. Tóm tắt lịch sử cũng có thể làm rơi các điều kiện quan trọng như “đừng dùng Python” hoặc biến một ý kiến chưa chắc chắn thành một sự thật chắc chắn.

Vì vậy, khi tự thiết kế chính sách rút gọn, cần giữ **ranh giới lượt trao đổi và dữ liệu liên quan**, nêu rõ phần nào là bản tóm tắt, và kiểm tra bằng các tình huống người dùng hỏi lại thông tin từ nhiều lượt trước.

## 8. Dùng Vector Store để tìm lại thông điệp cũ

ChatMemory theo cửa sổ ưu tiên những Message **gần đây**; Vector Store có thể giúp tìm nội dung **liên quan về ngữ nghĩa** dù nó xuất hiện từ lâu.

Ví dụ:

- Lượt thứ 1: “Khi học framework, tôi thích code mẫu Java có chú thích.”
- Nhiều lượt sau: cuộc hội thoại chuyển sang các chủ đề khác; câu trên rời khỏi cửa sổ.
- Lượt hiện tại: “Hãy giải thích Advisor theo phong cách tôi thích.”

Nếu hệ thống đã lưu sở thích được phép ghi nhớ vào Vector Store, một bước retrieval có thể tìm ra sở thích cũ và thêm nó vào Prompt hiện tại như **ngữ cảnh tham khảo**.

~~~mermaid
flowchart LR
    U["UserMessage hiện tại"] --> W["Lịch sử gần đây từ ChatMemory"]
    U --> Q["Truy vấn ngữ nghĩa"]
    Q --> VS[("Vector Store")]
    VS --> F["Lọc tenant, quyền truy cập, thời hạn và độ liên quan"]
    W --> B["Bộ ghép Prompt"]
    F --> B
    S["SystemMessage của ứng dụng"] --> B
    B --> L["ChatModel"]
    L --> A["AssistantMessage mới"]
~~~

**Vector Store không tự động là một chuỗi Message có thứ tự.** Kết quả similarity search được xếp theo độ gần của embedding, không nhất thiết theo thời gian. Nếu ghép tất cả kết quả thành “lịch sử hội thoại” mà không gắn nguồn và thời điểm, mô hình có thể hiểu sai quan hệ trước–sau.

Một cách thiết kế tốt là đưa kết quả retrieval vào phần **thông tin tham khảo có xuất xứ**, giữ riêng lịch sử hội thoại gần đây ở dạng Message, và sử dụng metadata như tenant ID, user ID, conversation ID, timestamp và loại nguồn để kiểm tra trước khi ghép.

Không nên lưu mọi Message vào Vector Store một cách vô điều kiện. Hãy quyết định thông tin nào thực sự hữu ích về dài hạn, có được phép lưu không, bao lâu cần giữ, cách cập nhật khi thay đổi và cách xóa đồng bộ khỏi các bản sao.

## 9. Thứ tự Advisor và vị trí thông tin trong Prompt

Một ChatClient có thể kết hợp Memory Advisor, Retrieval Advisor, Advisor ghi log, Advisor xử lý bảo mật và các thành phần khác. Chúng cùng thay đổi quá trình tạo và xử lý yêu cầu ChatModel.

Giả sử người dùng hỏi: “Nó có hỗ trợ JDBC không?” Nếu lịch sử trước đó nhắc tới ChatMemoryRepository, bước truy xuất tài liệu có thể cần hiểu “nó” đang chỉ ChatMemoryRepository. Nếu retrieval chạy dựa trên câu hỏi rời ngữ cảnh, kết quả tìm kiếm có thể thiếu chính xác.

Để xử lý tốt, kiến trúc nên xác định:

1. Advisor hoặc bước nào lấy lịch sử gần nhất.
2. Bước nào viết lại truy vấn tìm kiếm dựa trên ngữ cảnh, nếu cần.
3. Bước nào truy xuất Vector Store và lọc dữ liệu theo quyền.
4. Bước nào ghép nội dung vào Prompt theo thứ tự và loại Message phù hợp.
5. Bước nào ghi lượt trao đổi hoàn tất vào ChatMemory.

Trình tự kỹ thuật cụ thể của chuỗi Advisor phụ thuộc cấu hình và cách Spring AI xử lý các Advisor trong phiên bản được dùng. Khi thay đổi thứ tự Advisor, hãy kiểm tra Prompt thực tế được tạo và dữ liệu đi vào mô hình, không chỉ nhìn tên các class.

Một quy tắc dễ kiểm tra: **mỗi phần ngữ cảnh chỉ nên được bổ sung một cách có chủ đích**. Nếu lịch sử đã do Memory Advisor thêm, một Advisor khác không nên vô tình chèn lại cùng nội dung vào phần văn bản tham khảo.

## 10. Các lỗi thường gặp khi xây Prompt nhiều lượt

| Biểu hiện | Vấn đề có thể xảy ra | Hướng kiểm tra |
| --- | --- | --- |
| Trợ lý quên thông tin vừa nói | Lượt mới có conversation ID khác, Advisor chưa được gắn, hoặc Message không được lưu. | Đối chiếu ID, cấu hình Advisor và nội dung ChatMemory theo ID. |
| Câu trả lời dựa trên ngữ cảnh sai | Lịch sử bị đảo thứ tự, trộn thread hoặc chèn Message không cùng hội thoại. | Kiểm tra thứ tự và nguồn gốc Message trước khi gọi ChatModel. |
| Từ ngữ của trợ lý bị lặp lại bất thường | Lịch sử được thêm bằng tay và cũng được Memory Advisor thêm. | Xác định đúng một nơi chịu trách nhiệm ghép lịch sử. |
| Cửa sổ nhỏ làm mất thông tin cũ | Chính sách lưu giữ giới hạn Message gần nhất. | Đọc cửa sổ và đánh giá nhu cầu tóm tắt hoặc truy xuất dài hạn. |
| Vẫn vượt giới hạn token | Đếm số Message thay vì số token, có Message hoặc đoạn retrieval quá dài. | Đo token của Prompt cuối cùng và giới hạn phần trích dẫn truy xuất. |
| Tool call bị lỗi định dạng | Message gọi tool và kết quả tool bị tách/cắt sai hoặc không đúng giao thức. | Kiểm tra đầy đủ các phần liên quan đến tool và khả năng của model. |
| Dữ liệu của người khác xuất hiện | Dùng conversation ID chung hoặc Vector Store retrieval không lọc theo tenant/user. | Kiểm tra xác thực, phân quyền và metadata filter. |
| Hai câu hỏi đồng thời gây lộn thứ tự | Cùng thread được xử lý song song, cập nhật lịch sử không tuần tự. | Dùng điều phối theo thread hoặc chiến lược đồng bộ phù hợp repository. |

### Lỗi ngầm: lịch sử có vẻ đúng nhưng không đúng sự thật

Đôi khi ứng dụng tự lưu “trợ lý đã trả lời X” trước khi mô hình thực sự phản hồi thành công. Nếu lời gọi thất bại hoặc người dùng chỉ nhận một phần kết quả streaming, lần sau mô hình sẽ thấy một AssistantMessage mà người dùng chưa từng đọc.

Với hội thoại cần tính nhất quán cao, hãy xác định rõ thời điểm một lượt được xem là hoàn tất, xử lý retry, lỗi mạng và streaming, cũng như cách ghi lại trạng thái dở dang. Quy trình này thuộc thiết kế ứng dụng; không nên giả định mọi Advisor đều có chung ngữ nghĩa lưu thông điệp.

## 11. Quyền riêng tư và chi phí gắn với từng Message

Mỗi Message được đưa vào Prompt có thể được gửi tới nhà cung cấp mô hình, kể cả khi nó được lấy từ repository hoặc Vector Store thay vì do người dùng nhập trong lượt hiện tại. Điều này tạo ra các yêu cầu thực tế:

**Phân quyền hội thoại.** conversation ID là khóa tra cứu, không phải bằng chứng về quyền truy cập. Phải xác định người dùng/tenant đã xác thực và kiểm tra họ được quyền truy cập thread trước khi đọc hoặc lưu Message.

**Giới hạn nội dung cần thiết.** Không mặc định gửi toàn bộ transcript hoặc kết quả retrieval tới mô hình. Chọn ngữ cảnh đủ trả lời câu hỏi hiện tại, tránh tiết lộ thông tin không liên quan.

**Kiểm soát bản sao.** Nếu một UserMessage được ghi vào ChatMemoryRepository, một kho transcript riêng, log quan sát và Vector Store, thao tác xóa hoặc chỉnh sửa cần xem xét tất cả những nơi chứa bản sao phù hợp với chính sách lưu trữ.

**Chống prompt injection.** Dữ liệu trong các Message cũ, kết quả tool và đoạn tài liệu retrieval có thể chứa các chỉ dẫn độc hại. Chúng phải giữ nguyên mức độ tin cậy của nguồn gốc, không được chuyển thành SystemMessage hoặc nội dung điều khiển ở mức cao hơn.

**Đo chi phí theo Prompt thực.** Chi phí token không chỉ đến từ UserMessage mới nhất. SystemMessage, lịch sử hội thoại, mô tả tool, tài liệu retrieval và kết quả output đều có thể ảnh hưởng đến tổng token và độ trễ. Ngoài ra còn chi phí lưu trữ repository, tạo embedding và tìm kiếm Vector Store nếu được sử dụng.

Một hệ thống có cửa sổ chỉ vài Message vẫn có thể tốn chi phí lớn nếu mỗi Message chứa văn bản dài. Ngược lại, tăng số Message không chắc cải thiện chất lượng khi lịch sử chứa nhiều chủ đề không liên quan.

## 12. Bài thực hành: kiểm tra thứ tự và ngữ cảnh

Hãy thực hiện trong một ứng dụng có ChatModel đã cấu hình. Có thể bắt đầu với ví dụ ChatModel trực tiếp để quan sát rõ Message rồi chuyển sang ChatClient gắn Memory Advisor.

### Bài 1: thay đổi thứ tự Message

Tạo Prompt có bốn Message:

~~~text
System: Trả lời bằng tiếng Việt.
User: Tôi ưu tiên ví dụ Java.
Assistant: Tôi sẽ minh họa bằng Java.
User: Viết ví dụ về ChatMemory.
~~~

Gọi mô hình và quan sát đầu ra. Sau đó thực hiện lần gọi riêng với Prompt chỉ còn SystemMessage và UserMessage cuối. So sánh xem mô hình có còn chọn Java hay không. Đây là thử nghiệm để thấy **ngữ cảnh được cung cấp ảnh hưởng đến câu trả lời**, không phải phép kiểm định cho kết quả cố định vì mô hình có tính xác suất.

### Bài 2: kiểm tra thứ tự và vai trò

Lấy cùng nội dung nhưng đổi AssistantMessage ở lượt trước thành UserMessage. Quan sát sự khác biệt, rồi giải thích tại sao không nên dùng sai role để “tiện” tái tạo lịch sử.

### Bài 3: kiểm tra conversation ID

Dùng Memory Advisor cho hai hội thoại A và B:

1. Trong A, nói “Tôi học Java”.
2. Trong B, nói “Tôi học Kotlin”.
3. Hỏi cả A và B “Tôi học ngôn ngữ gì?”.
4. Kiểm tra ChatMemory theo từng ID, bảo đảm dữ liệu của hai thread không trộn lẫn.
5. Thử lặp các lượt với cùng ID để xác nhận thông tin được kế thừa trong phạm vi được phép.

### Bài 4: cửa sổ và chi phí

Thiết lập MessageWindowChatMemory với cửa sổ nhỏ và trò chuyện đủ nhiều lượt để một thông tin đầu tiên rời cửa sổ. Quan sát danh sách Message còn lại; thử yêu cầu mô hình nhớ thông tin đã bị loại. Sau đó phác thảo cách dùng Vector Store hoặc transcript có phân quyền để tìm lại thông tin này mà không gửi mọi Message cũ.

### Bài 5: một lỗi đồng thời

Gửi hai yêu cầu gần như cùng lúc vào một conversation ID. Ghi nhận thứ tự thực tế của UserMessage và AssistantMessage ở nơi lưu, sau đó xác định ứng dụng có cần xử lý tuần tự từng thread hoặc áp dụng cơ chế đồng bộ để bảo toàn ý nghĩa hội thoại hay không.

## 13. Câu hỏi tự đánh giá

1. Message và Prompt khác nhau ở cấu trúc, mục đích và vòng đời như thế nào?
2. Vì sao hai Message có cùng nội dung nhưng khác role có thể tạo ý nghĩa khác nhau?
3. Tại sao 10 Message không nhất thiết tương đương 5 lượt hỏi đáp?
4. ChatMemoryRepository có tự động chuyển lịch sử thành Prompt cho mô hình không?
5. Điều gì xảy ra khi một UserMessage hiện tại được gửi mà không kèm các Message cũ cần thiết?
6. Khi Memory Advisor đã nạp lịch sử, việc ứng dụng tự chèn lịch sử lần nữa gây hệ quả gì?
7. Thứ tự do similarity search trả về khác thứ tự Message theo thời gian ra sao?
8. Khi giới hạn cửa sổ bằng số Message, tại sao vẫn phải đo token và kiểm tra quyền truy cập?
9. Tại sao không được coi văn bản do người dùng hoặc tool cung cấp là SystemMessage đáng tin cậy?
10. Làm thế nào để ngăn hai yêu cầu đồng thời khiến lịch sử một hội thoại trở nên khó hiểu?

**Kết nối toàn bộ kiến thức:** Trong SPRING_AI_MEMORY_ADVISORS, Message là những đơn vị mang vai trò và nội dung; Prompt là tập hợp ngữ cảnh thực sự gửi đến mô hình. ChatClient tổ chức lời gọi, Advisor điều phối việc bổ sung và cập nhật lịch sử, ChatMemory quản lý Message theo conversation ID, và ChatMemoryRepository là nơi lưu dữ liệu. Khi cần hồi tưởng sâu hơn cửa sổ gần nhất, Vector Store có thể bổ sung nội dung liên quan về ngữ nghĩa. Thiết kế đúng phải bảo toàn **role, thứ tự thời gian, ranh giới hội thoại, quyền truy cập và ngân sách token**.
