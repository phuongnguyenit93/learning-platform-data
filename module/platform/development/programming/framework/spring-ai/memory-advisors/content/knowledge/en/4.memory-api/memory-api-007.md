# Phân biệt ghi trực tiếp vào bộ nhớ với ghi tự động qua Advisor

> **Chương:** API bộ nhớ  
> **Phạm vi:** Spring AI Memory Advisors — quản lý ngữ cảnh hội thoại bằng `ChatMemory`, `ChatMemoryRepository` và Advisor tích hợp với `ChatClient`. Bài này tập trung vào **ai quyết định ghi**, **ghi ở thời điểm nào**, **thông điệp nào được ghi** và **ai đưa lịch sử trở lại prompt**.

## Mục tiêu học tập

Khi xây dựng ứng dụng hội thoại, bạn thường cần nhớ người dùng đã nói gì ở các lượt trước. Spring AI cung cấp hai cách tổ chức phổ biến:

- **Ghi trực tiếp:** mã ứng dụng gọi `ChatMemory.add(...)`, `get(...)` và `clear(...)` để chủ động thao tác trên lịch sử.
- **Ghi tự động qua Advisor:** cấu hình một memory Advisor cho `ChatClient`; Advisor quản lý việc lấy và ghi lịch sử trong quá trình thực thi một yêu cầu chat.

Hai cách có thể dùng cùng một `ChatMemory` và cùng repository phía dưới, nhưng trách nhiệm điều phối rất khác nhau.

Sau bài học, bạn cần có khả năng:

1. Chỉ rõ sự khác biệt giữa thao tác trên kho bộ nhớ và việc đưa bộ nhớ vào yêu cầu gửi cho mô hình.
2. Viết một luồng chat nhiều lượt bằng cách gọi trực tiếp API `ChatMemory`.
3. Viết một luồng tương tự dùng `MessageChatMemoryAdvisor` trong `ChatClient`.
4. Tránh lỗi ghi trùng thông điệp khi vừa tự ghi vừa bật Advisor tự động.
5. Chọn cách triển khai phù hợp với nhu cầu nghiệp vụ, xác thực quyền truy cập và kiểm soát token, chi phí, đồng thời bảo đảm dữ liệu nhất quán.

## 1. Ba lớp trách nhiệm trước khi so sánh

Hãy phân biệt ba thành phần sau:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| `ChatMemory` | Cung cấp thao tác quản lý message theo conversation ID; implementation có thể áp dụng chính sách giới hạn bộ nhớ | `add(id, messages)`, `get(id)`, `clear(id)` |
| `ChatMemoryRepository` | Lưu trữ và truy xuất dữ liệu message ở tầng persistence | Repository trong bộ nhớ tiến trình, JDBC hoặc backend phù hợp |
| **Memory Advisor** | Kết nối quy trình đọc/ghi memory với vòng đời một lần gọi `ChatClient` | `MessageChatMemoryAdvisor` |

`MessageWindowChatMemory` là một implementation của `ChatMemory`: nó áp dụng cửa sổ giới hạn **số message** trên một repository. Repository giải quyết chuyện lưu ở đâu; memory giải quyết API và chính sách lấy/giữ message; Advisor giải quyết việc gắn memory vào luồng gọi mô hình.

Đặc biệt, **`ChatMemory.add(...)` chỉ ghi dữ liệu vào bộ nhớ**. Lệnh này tự nó không gọi LLM, không tự tạo phản hồi và không bảo đảm lịch sử đã được chèn vào prompt ở một yêu cầu sau. Việc đưa lịch sử vào prompt do ứng dụng hoặc Advisor đảm nhiệm.

Ngược lại, **việc cài đặt Advisor không tự lưu mọi thứ xuất hiện ở mọi nơi trong ứng dụng**. Advisor chỉ tham gia những yêu cầu `ChatClient` thực sự chạy qua nó; hành vi lưu cụ thể còn phụ thuộc loại Advisor, phiên bản Spring AI và chế độ gọi đồng bộ hay streaming.

## 2. Ghi trực tiếp vào ChatMemory là gì?

Ghi trực tiếp nghĩa là mã ứng dụng quyết định **lúc nào** và **message nào** được thêm hoặc xóa:

```java
String conversationId = "conversation-101";

chatMemory.add(conversationId, List.of(
    new UserMessage("Tôi đang học Java và Spring Boot.")
));

List<Message> savedMessages = chatMemory.get(conversationId);

chatMemory.clear(conversationId);
```

Đoạn mã giả định đã có bean `ChatMemory`, và đã import các kiểu `Message`, `UserMessage` và `List`. Đây là ba thao tác khác nhau:

- `add`: bổ sung message cho một conversation ID; chính sách memory đang cấu hình có thể giới hạn số lượng còn giữ.
- `get`: đọc các message còn tồn tại/được memory trả về của conversation đó.
- `clear`: xóa memory của conversation theo API; việc xóa bản sao trong log, backup, object store hoặc vector store cần cơ chế riêng.

Bạn có thể gọi các thao tác này từ controller, service, tác vụ import dữ liệu, xử lý sự kiện hoặc luồng kiểm soát nghiệp vụ. **Mã của bạn phải quyết định cách các message đó được dùng khi gọi mô hình.**

### 2.1. Ghi trước không đồng nghĩa với mô hình đã đọc

Ví dụ bạn chủ động lưu:

```java
chatMemory.add("conversation-101", List.of(
    new UserMessage("Tôi thích ví dụ bằng Java.")
));
```

Sau đó tạo một yêu cầu với `ChatClient` **không có memory Advisor**:

```java
String answer = plainChatClient.prompt()
    .user("Tôi thích ví dụ bằng ngôn ngữ nào?")
    .call()
    .content();
```

Mô hình không tự nhận được message đã lưu chỉ vì `plainChatClient` và `chatMemory` là các bean trong cùng Spring context. Để đọc được lịch sử, bạn cần tự lấy ra và đưa vào prompt:

```java
List<Message> history = chatMemory.get("conversation-101");

String answer = plainChatClient.prompt()
    .messages(history)
    .user("Tôi thích ví dụ bằng ngôn ngữ nào?")
    .call()
    .content();
```

Hoặc sử dụng một memory Advisor được cấu hình trên client đang gọi. Đây là khác biệt trọng tâm giữa **lưu message** và **sử dụng message làm ngữ cảnh**.

### 2.2. Khi nào ghi trực tiếp có ích?

Ghi trực tiếp đặc biệt phù hợp khi nghiệp vụ yêu cầu kiểm soát message:

1. **Nhập lịch sử từ hệ thống cũ:** chuyển các lượt hội thoại đã được xác minh sang memory mới.
2. **Khởi tạo ngữ cảnh:** thêm những message đã được biên tập và kiểm duyệt trước một lượt chat; cần giữ đúng role và nguồn gốc.
3. **Chỉnh vòng đời dữ liệu:** chủ động xóa memory khi người dùng đóng cuộc hội thoại, rút quyền hoặc hết thời gian lưu.
4. **Ghi một luồng chat tùy biến:** ứng dụng có bước kiểm duyệt, phê duyệt, biến đổi nội dung hoặc gọi nhiều model trước khi quyết định lưu kết quả.
5. **Kiểm thử/quan sát:** xác minh memory đã lưu gì theo từng conversation ID mà không cần suy ra từ câu trả lời LLM.

Lợi ích là quyền kiểm soát; chi phí là ứng dụng phải tự xử lý nhiều bước, đặc biệt khi có lỗi, retry hoặc nhiều request đồng thời.

## 3. Ghi tự động qua Advisor là gì?

Một memory Advisor kết nối `ChatMemory` với `ChatClient`. Với `MessageChatMemoryAdvisor`, ý tưởng chính là:

1. Nhận request hiện tại và xác định conversation ID trong Advisor context.
2. Đọc lịch sử phù hợp từ `ChatMemory`.
3. Đưa lịch sử và message của lượt hiện tại vào yêu cầu cho `ChatModel`.
4. Sau khi xử lý, lưu những message thuộc phạm vi quản lý của Advisor theo cách implementation quy định.

Bạn tập trung vào câu hỏi hiện tại, còn Advisor đảm nhận các thao tác memory thông thường trong vòng đời chat.

```mermaid
sequenceDiagram
    participant U as Ứng dụng
    participant C as ChatClient
    participant A as Memory Advisor
    participant M as ChatMemory
    participant R as Repository
    participant L as ChatModel

    U->>C: user(question), conversationId
    C->>A: Xử lý yêu cầu
    A->>M: get(conversationId)
    M->>R: Đọc dữ liệu lịch sử
    R-->>M: Message đã lưu
    M-->>A: Ngữ cảnh lịch sử
    A->>L: Prompt chứa lịch sử + câu hỏi
    L-->>A: Kết quả từ model
    A->>M: add(conversationId, message thuộc phạm vi lưu)
    M->>R: Ghi dữ liệu
    A-->>C: Kết quả
    C-->>U: Câu trả lời
```

Đây là sơ đồ logic điển hình để học khái niệm, **không phải cam kết về thời điểm ghi chính xác** trong mọi phiên bản Spring AI, mọi loại message hoặc mọi chế độ streaming. Muốn biết chính xác dữ liệu nào được lưu trong ứng dụng đang chạy, hãy quan sát kết quả `chatMemory.get(...)` và kiểm tra implementation/version được sử dụng.

### 3.1. Cấu hình Advisor cho ChatClient

Ví dụ cấu hình theo kiểu builder phổ biến ở Spring AI:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MemoryConfiguration {

    @Bean
    ChatMemoryRepository chatMemoryRepository() {
        return new InMemoryChatMemoryRepository();
    }

    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient advisedChatClient(ChatModel model, ChatMemory memory) {
        return ChatClient.builder(model)
            .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
            )
            .build();
    }
}
```

Tại đây:

- `InMemoryChatMemoryRepository` phù hợp cho minh họa; restart ứng dụng có thể mất lịch sử đã lưu.
- `MessageWindowChatMemory` quản lý một cửa sổ tối đa 12 message theo chính sách của implementation. Đây **không phải** giới hạn 12 lượt hỏi đáp hay 12.000 token.
- `defaultAdvisors(...)` khiến memory Advisor tham gia các lời gọi qua `advisedChatClient`.
- Nếu Spring Boot auto-configuration đã khai báo sẵn repository hoặc ChatClient, cần chọn một chiến lược bean rõ ràng để tránh trùng/không xác định bean.

Spring AI phát triển theo phiên bản: hãy đối chiếu dependency, package, builder và cơ chế cấu hình Advisor với phiên bản ứng dụng thực tế trước khi sao chép mã.

### 3.2. Gọi nhiều lượt với cùng conversation ID

```java
import org.springframework.ai.chat.memory.ChatMemory;

String conversationId = "conversation-202";

String first = advisedChatClient.prompt()
    .user("Tôi đang học Spring AI.")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

String second = advisedChatClient.prompt()
    .user("Tôi đang học công nghệ gì?")
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

Ứng dụng không tự gọi `chatMemory.get` hoặc `chatMemory.add` trong đoạn mã trên. Advisor thực hiện việc lấy/ghi lịch sử theo cấu hình. Câu trả lời của mô hình có thể thay đổi, nên hãy dùng `chatMemory.get(conversationId)` để kiểm tra dữ liệu thực sự được lưu khi thử nghiệm.

**Conversation ID phải ổn định giữa các lượt** của cùng hội thoại. Ở hệ thống thật, server phải kiểm tra quyền sở hữu ID trước khi sử dụng; đừng tin một ID bất kỳ chỉ vì client gửi nó tới API.

### 3.3. Advisor có phạm vi rõ ràng

Advisor tự động chỉ hoạt động khi:

- Client đang gọi thực sự được gắn memory Advisor, ở cấu hình mặc định hoặc theo từng request.
- Lời gọi đi qua pipeline tương ứng của `ChatClient`.
- Có conversation ID đúng theo cách Advisor yêu cầu.
- Repository và các bước lưu/đọc hoạt động thành công.

Nếu một lớp khác trong ứng dụng gọi trực tiếp `ChatModel`, hoặc một `ChatClient` khác không có memory Advisor, không nên mặc định rằng lời gọi đó đã tự động sử dụng cùng memory.

## 4. Đối chiếu hai luồng xử lý

| Tiêu chí | Ghi trực tiếp bằng `ChatMemory` | Ghi tự động qua memory Advisor |
| --- | --- | --- |
| Ai gọi `get/add`? | Service do ứng dụng viết | Advisor được gắn vào `ChatClient` |
| Ai quyết định thời điểm ghi? | Mã nghiệp vụ | Vòng đời xử lý do Advisor điều phối |
| Lịch sử đi vào prompt bằng cách nào? | Ứng dụng tự lấy và truyền các `Message` | Advisor tích hợp việc lấy và bổ sung lịch sử |
| Kiểm soát message nào được lưu? | Tùy biến trực tiếp từng lượt | Theo chính sách và phạm vi implementation của Advisor |
| Khối lượng mã trong luồng chat chuẩn | Nhiều hơn: lấy, ghép, gọi model, ghi | Ít hơn: cấu hình Advisor và truyền ID |
| Rủi ro chính | Quên đọc/ghi, sai thứ tự, retry gây ghi trùng | Gắn nhầm client, nhầm ID, hiểu sai dữ liệu được Advisor lưu |
| Lưu bền vững qua restart | Tùy repository phía dưới | Cũng tùy repository phía dưới |
| Giới hạn cửa sổ | Có thể dùng `MessageWindowChatMemory` | Có thể dùng cùng `MessageWindowChatMemory` |
| Ngữ nghĩa/Vector Store | Phải thiết kế riêng hoặc gọi cơ chế phù hợp | Chỉ có nếu cấu hình thêm loại Advisor/truy xuất hỗ trợ |
| Trường hợp phù hợp | Quy trình nghiệp vụ đặc thù, import, kiểm duyệt, xóa, kiểm soát ghi | Chat nhiều lượt tiêu chuẩn qua `ChatClient` |

Điểm giống nhau quan trọng: cả hai cách đều có thể dùng **cùng một kho lưu trữ**. Khác biệt cốt lõi nằm ở **ai điều phối thao tác memory trong một lượt gọi model**, chứ không nằm ở việc dữ liệu có được ghi vào database hay không.

## 5. Ví dụ đầy đủ: tự quản lý một lượt hỏi đáp

Giả sử bạn cần một luồng chat mà service tự quyết định lúc lưu câu hỏi và câu trả lời. Tạo `ChatClient` **không gắn memory Advisor**:

```java
@Bean
ChatClient plainChatClient(ChatModel model) {
    return ChatClient.builder(model).build();
}
```

Đây là bean minh họa trong một lớp `@Configuration` với các import tương ứng. Nếu cùng dự án có nhiều bean `ChatClient`, dùng tên bean/`@Qualifier` để tiêm đúng client.

Service thực hiện các bước rõ ràng:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ManualConversationService {

    private final ChatClient plainClient;
    private final ChatMemory memory;

    public ManualConversationService(
            @Qualifier("plainChatClient") ChatClient plainClient,
            ChatMemory memory) {
        this.plainClient = plainClient;
        this.memory = memory;
    }

    public String ask(String conversationId, String question) {
        // 1. Lấy lịch sử đã lưu trước lượt hiện tại.
        List<Message> promptMessages =
            new ArrayList<>(memory.get(conversationId));

        // 2. Bổ sung câu hỏi mới vào prompt.
        UserMessage currentUserMessage = new UserMessage(question);
        promptMessages.add(currentUserMessage);

        // 3. Gọi model qua client KHÔNG có memory Advisor.
        String answer = plainClient.prompt()
            .messages(promptMessages)
            .call()
            .content();

        // 4. Chỉ ghi cặp hỏi đáp sau khi nhận được phản hồi.
        memory.add(conversationId, List.of(
            currentUserMessage,
            new AssistantMessage(answer)
        ));
        return answer;
    }
}
```

Trong ví dụ đơn giản này, không có thao tác ghi trước khi gọi model. Khi gọi model thành công, service ghi câu hỏi và phản hồi cùng nhau. Đây là **lựa chọn nghiệp vụ để minh họa**, không phải một cơ chế bảo đảm tính nguyên tử xuyên qua model và repository. Nếu `content()` trả về `null`, provider lỗi hoặc thao tác `add` thất bại, ứng dụng thật cần chính sách xử lý rõ ràng.

**Luồng dữ liệu:**

```mermaid
flowchart TD
    A["ask(conversationId, question)"] --> B["memory.get(id)"]
    B --> C["Ghép lịch sử + UserMessage hiện tại"]
    C --> D["plainChatClient gọi ChatModel"]
    D --> E{"Có phản hồi hợp lệ?"}
    E -- "Có" --> F["memory.add(id, user + assistant)"]
    F --> G["Trả câu trả lời"]
    E -- "Không" --> H["Xử lý lỗi theo chính sách ứng dụng"]
```

Bạn có thể đổi bước 4 thành quy trình kiểm duyệt, xác nhận nghiệp vụ hoặc lưu trạng thái riêng trước khi ghi. Ngược lại, nếu muốn ghi cả câu hỏi thất bại để phục vụ điều tra, phải quyết định cách biểu diễn sự kiện đó trong hệ thống thay vì mặc định nó là một lượt chat đã hoàn thành.

### 5.1. Khi nào không nên viết service thủ công như vậy?

Đối với một ứng dụng chat nhiều lượt thông thường, việc lặp lại bước đọc lịch sử, ghép message, gọi model và ghi phản hồi ở nhiều service sẽ tăng nguy cơ sai lệch. Khi nhu cầu đơn giản là “lượt sau nhớ lượt trước”, memory Advisor thường giúp giữ hành vi nhất quán và giảm mã lặp.

## 6. Ví dụ tương đương: để Advisor tự điều phối

Dùng `advisedChatClient` đã cấu hình ở phần 3:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class AdvisedConversationService {

    private final ChatClient chatClient;

    public AdvisedConversationService(
            @Qualifier("advisedChatClient") ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String ask(String conversationId, String question) {
        return chatClient.prompt()
            .user(question)
            .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID, conversationId))
            .call()
            .content();
    }
}
```

So với `ManualConversationService`, service này chỉ cần cung cấp câu hỏi và conversation ID. Advisor chịu trách nhiệm tích hợp memory đã cấu hình với lời gọi model. Tuy nhiên, service vẫn phải xử lý **xác thực quyền**, **chống request đồng thời sai thứ tự**, **trả lỗi phù hợp**, **định mức tài nguyên** và các quy tắc nghiệp vụ khác.

Mẫu ngắn này không chứng minh rằng Advisor tự xử lý lưu lâu dài, lưu media, giao dịch database hay tìm kiếm ngữ nghĩa. Những chức năng đó phụ thuộc vào repository, loại Advisor và các thành phần bổ sung.

## 7. Lỗi quan trọng: ghi cùng một lượt hai lần

Giả sử ứng dụng đã dùng `MessageChatMemoryAdvisor` nhưng service vẫn tự thêm câu hỏi và câu trả lời:

```java
// MINH HỌA LỖI: advisedChatClient đã có memory Advisor!
chatMemory.add(conversationId, List.of(
    new UserMessage(question)
));

String answer = advisedChatClient.prompt()
    .user(question)
    .advisors(spec -> spec.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();

chatMemory.add(conversationId, List.of(
    new AssistantMessage(answer)
));
```

Ở đây cùng một yêu cầu vừa được service chủ động ghi, vừa nằm trong phạm vi xử lý của memory Advisor. Tùy implementation và chính sách cửa sổ, lịch sử có thể chứa thông tin lặp, lệch thứ tự hoặc bị đẩy những message có ích ra khỏi cửa sổ nhanh hơn.

Các hậu quả thường gặp:

- Mô hình nhìn thấy nhiều bản của cùng một câu hỏi, tạo prompt dài và dễ nhiễu ngữ cảnh.
- Giới hạn `maxMessages` bị tiêu tốn bởi message trùng.
- Khó biết một message xuất phát từ request thật, bước import, retry hay một Advisor khác.
- Tính phí token cao hơn và kết quả kiểm thử không ổn định.

**Nguyên tắc triển khai:** một luồng chat tiêu chuẩn nên có **một nơi chịu trách nhiệm ghi cặp message của lượt đó**. Nếu dùng memory Advisor để quản lý hội thoại, đừng tự ghi lại cùng các message mà Advisor đang quản lý.

### 7.1. Có được kết hợp hai cách trong một hệ thống không?

**Có, nếu mỗi thao tác có trách nhiệm riêng và được thiết kế có chủ đích.** Ví dụ:

1. Trước khi bắt đầu hội thoại, hệ thống đã kiểm chứng và nhập một số message lịch sử bằng `ChatMemory.add(...)`.
2. Các lượt hỏi đáp mới dùng `MessageChatMemoryAdvisor`, để Advisor tự đọc những message ban đầu và ghi các lượt tiếp theo.
3. Khi người dùng yêu cầu xóa lịch sử, backend gọi `ChatMemory.clear(...)` sau khi kiểm tra quyền.

Đây là kết hợp hợp lý vì các lượt mới **không bị ghi thủ công lần nữa**. Nhưng thao tác import vẫn phải kiểm tra role, thứ tự, độ tin cậy, mức nhạy cảm và tính idempotent: nếu job import chạy hai lần, không nên tạo hai bản sao lịch sử. Nếu message được tạo ra từ tài liệu hoặc nội dung người dùng cung cấp, không nâng chúng thành `SystemMessage` chỉ để “ưu tiên” hơn.

### 7.2. Hai Advisor có thể cùng chèn lịch sử không?

Có thể xảy ra khi cấu hình memory Advisor mặc định rồi thêm một Advisor khác hoặc mã ứng dụng tự nối history vào prompt. Cần biết chính xác thứ tự và trách nhiệm của mỗi thành phần; việc “có nhiều Advisor hơn” không tự làm memory chính xác hơn.

Nếu cần cả hội thoại gần đây và bộ nhớ ngữ nghĩa trong `VectorStore`, hãy phân định nguồn và phạm vi: message history phục vụ diễn tiến lượt chat, còn truy xuất ngữ nghĩa lấy các sự kiện/đoạn liên quan theo câu hỏi. Quan sát prompt để loại bỏ trùng lặp và lọc kết quả theo quyền.

## 8. Conversation ID và quyền truy cập áp dụng cho cả hai cách

Hai người dùng có thể cùng hỏi “Tôi đã nói gì ở lượt trước?”. Nếu họ có chung conversation ID, kho memory có thể trả về cùng một nhóm message. Advisor chỉ tự động hóa việc đọc/ghi; **nó không tự động bảo đảm cuộc hội thoại thuộc đúng người dùng hiện tại**.

Ví dụ phân vùng:

| Chủ sở hữu | Conversation ID | Truy xuất hợp lệ |
| --- | --- | --- |
| Người dùng A | `conv-A-01` | Chỉ các lượt của A trong cuộc hội thoại này |
| Người dùng A | `conv-A-02` | Một cuộc hội thoại độc lập khác của A |
| Người dùng B | `conv-B-01` | Chỉ dữ liệu được B phép truy cập |

Ở backend, dùng định danh đã xác thực để truy vấn quyền sở hữu conversation ID trước mỗi hành động `get`, `add`, `clear` hoặc gọi Advisor bằng ID đó. Một đoạn code nhận `conversationId` trực tiếp từ query parameter và không kiểm tra quyền là chưa đủ an toàn.

Trong hệ thống đa tenant, khóa hội thoại và bộ lọc truy xuất cần bảo đảm cách ly tenant. Nếu dùng vector store, filter theo tenant/người dùng phải được áp dụng ở tầng truy vấn dữ liệu, không giao cho LLM quyết định sau khi đã nhận tài liệu.

### 8.1. Xóa theo yêu cầu người dùng

Với cả hai cách, ứng dụng có thể cần API:

```java
public void clearConversation(String conversationId) {
    // Trước đó: xác thực và kiểm tra người gọi sở hữu conversationId.
    chatMemory.clear(conversationId);
}
```

Đây chỉ là xóa thông qua `ChatMemory`. Nếu hệ thống còn lưu bản ghi audit, media, bản trích xuất, embedding hoặc bản sao lưu, cần chính sách xóa riêng, có thể gồm thời gian giữ bắt buộc theo quy định phù hợp. Không hứa người dùng rằng mọi dữ liệu đã được xóa ở mọi nơi chỉ vì lời gọi `clear` trả về thành công.

## 9. Giới hạn cửa sổ, token và chi phí

Giả sử `MessageWindowChatMemory` có `maxMessages(6)`. Mỗi lượt hỏi đáp thường có ít nhất hai message: một user message và một assistant message. Sau nhiều lượt, các message cũ có thể không còn nằm trong cửa sổ được memory giữ/lấy.

| Tình huống | Tác động có thể có |
| --- | --- |
| Ghi trực tiếp đủ một cặp user + assistant | Hai message mới được thêm theo chính sách memory |
| Advisor tự ghi cặp user + assistant | Memory được cập nhật theo luồng Advisor, không cần mã tự ghi |
| Ứng dụng tự ghi **thêm** cùng cặp trong khi Advisor cũng ghi | Cửa sổ nhanh đầy bởi các bản ghi lặp, có thể mất ngữ cảnh hữu ích |
| Một message chứa nhiều trang văn bản | Vẫn có thể chỉ tính là một message, nhưng chiếm rất nhiều token |
| Truy xuất vector store chèn thêm tài liệu | Tăng context và chi phí dù số message trong window không đổi |

**Cửa sổ message không phải cửa sổ token.** Nếu giới hạn context của model hoặc chi phí là mục tiêu, cần đo toàn bộ đầu vào: system prompt, lịch sử từ memory, câu hỏi hiện tại, kết quả công cụ, tài liệu được truy xuất và nội dung đa phương thức nếu có. Không nên giải quyết mọi vấn đề bằng cách tăng `maxMessages`.

Ở luồng trực tiếp, ứng dụng có thể lọc/biên tập message trước khi ghép vào prompt; ở luồng Advisor, cần hiểu cấu hình Advisor, memory và các cơ chế kiểm soát context hiện có. Dù chọn cách nào, hãy ghi nhận lượng dữ liệu đã gửi thật sự, tránh suy luận chi phí từ số bản ghi.

## 10. Đồng thời, lỗi ghi và tính nhất quán

Memory là dữ liệu **có trạng thái**. Một conversation có thể nhận hai request gần như đồng thời hoặc một request bị retry sau khi model đã trả lời. Cả hai cách đều phải đối mặt với vấn đề này.

### 10.1. Hai request cùng một conversation

Ví dụ:

```text
T1: đọc lịch sử hiện tại []
T2: đọc lịch sử hiện tại []
T1: model trả lời A1, lưu [U1, A1]
T2: model trả lời A2, lưu [U2, A2]
```

T2 không nhìn thấy U1/A1 khi sinh A2 vì cả hai đã đọc cùng một lịch sử cũ. Việc repository có thể ghi được cả bốn message không tự giải quyết sự sai lệch ngữ cảnh.

Nếu bài toán yêu cầu thứ tự tuyệt đối trong từng cuộc hội thoại, bạn có thể cần hàng đợi theo conversation ID, khóa/phiên bản lạc quan hoặc chiến lược tuần tự hóa các lượt. Nếu cố triển khai với nhiều instance, cơ chế kiểm soát cạnh tranh cũng phải hoạt động xuyên instance.

### 10.2. Model thành công nhưng ghi memory thất bại

Ở cách ghi trực tiếp, điểm lỗi hiện rõ vì bạn gọi `memory.add`; có thể quyết định phản hồi lỗi, retry ghi an toàn hoặc đánh dấu lượt chưa được commit. Ở cách Advisor, cần quan sát và xử lý lỗi từ pipeline; không giả định mọi thất bại đều được tự động retry hay rollback.

Một số kịch bản phải tính đến:

- Model trả lời nhưng repository không ghi được.
- Message của user được ghi nhưng assistant response chưa được ghi, tùy thứ tự lưu của triển khai.
- Request bị retry sau timeout và dữ liệu có nguy cơ được lưu nhiều lần.
- Ứng dụng restart giữa chừng, hoặc backend in-memory làm mất dữ liệu.
- Luồng streaming bị ngắt giữa chừng, nên quy tắc xác định “một response hoàn chỉnh” cần được kiểm tra theo Advisor cụ thể.

Với yêu cầu nghiêm ngặt, hãy thiết kế ID cho lượt xử lý, trạng thái giao dịch, tính idempotent và quan sát được lỗi. Không tự nhận `ChatMemory` hay Advisor là một transaction manager bao phủ lời gọi LLM và database.

## 11. Các tình huống quyết định dùng cách nào

| Tình huống | Hướng lựa chọn | Giải thích |
| --- | --- | --- |
| Chatbot nội bộ hỏi đáp nhiều lượt | Advisor + `ChatMemory` | Tự động xử lý vòng đời lịch sử cho request qua `ChatClient` |
| Dịch vụ import hội thoại cũ | Ghi trực tiếp sau kiểm tra dữ liệu | Không cần gọi model cho từng message đã có |
| Luồng tư vấn cần bước phê duyệt trước khi lưu | Ghi trực tiếp hoặc mở rộng pipeline có kiểm soát | Nghiệp vụ quyết định bản ghi cuối cùng |
| Xóa hội thoại theo quyền người dùng | Gọi trực tiếp `clear` ở tầng quản lý | Đây là thao tác quản trị, độc lập với lượt gọi model |
| Cần chuẩn hóa, kiểm duyệt nội dung trước khi lưu | Thiết kế chính sách ghi rõ ràng; cân nhắc ghi trực tiếp nếu Advisor mặc định không phù hợp | Tránh lưu mọi message mà không xem xét |
| Chỉ cần nhớ câu hỏi và phản hồi giữa hai lần gọi chat | Advisor | Ít mã quản lý trạng thái hơn |
| Truy xuất ký ức cũ theo ngữ nghĩa | Bổ sung cơ chế `VectorStore` thích hợp | Không được mặc định rằng `ChatMemory.add` tự tạo embedding |

Không có một lựa chọn “luôn đúng” cho mọi hệ thống. Hãy chọn dựa trên điểm cần kiểm soát: **quy trình chat tiêu chuẩn** thường phù hợp với Advisor; **nghiệp vụ có quyết định ghi đặc thù** có thể cần thao tác trực tiếp. Có thể kết hợp chúng nếu tránh ghi trùng và định rõ ranh giới.

## 12. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Khả năng cần kiểm tra | Cách xác minh |
| --- | --- | --- |
| `add` thành công nhưng model không nhớ | Client không có Advisor và service không tự ghép history | Kiểm tra message thực sự gửi tới model |
| `get` trả về rỗng ở lượt sau | Sai conversation ID, repository khác, lưu thất bại hoặc đã bị xóa/cắt cửa sổ | So ID và instance memory/repository, quan sát trạng thái sau mỗi lượt |
| Lịch sử lặp cặp user/assistant | Service ghi thủ công trong khi Advisor cũng ghi | Tìm mọi lời gọi `add` và danh sách Advisor gắn vào client |
| Các cuộc hội thoại bị trộn | Dùng ID chung/mặc định hoặc thiếu phân quyền | Thử hai người dùng và hai ID khác nhau; kiểm tra ACL |
| Restart làm mất memory | Repository chỉ lưu trong RAM | Chuyển persistence phù hợp, thử restart và readback |
| Lượt sau nhớ không đủ | `maxMessages` quá nhỏ, ngữ cảnh dài hoặc thiếu thông tin liên quan | Quan sát history, đo token và nội dung prompt |
| Câu trả lời có vẻ đúng nhưng kho memory trống | Model đang suy đoán hoặc có ngữ cảnh khác | Kiểm tra `chatMemory.get(id)` và dữ liệu gửi tới model |
| Dùng Advisor mà vẫn phải tự lưu media/embedding | Repository/Advisor chưa đảm nhận các tài nguyên ngoài message | Thiết kế object store, indexing và xóa dữ liệu liên quan |
| Kết quả lệch khi hai request chạy cùng lúc | Read/write cùng conversation xảy ra song song | Thử các lượt đồng thời, kiểm tra thứ tự thực thi |

Khi debug, kiểm tra **ba sự thật độc lập**: (1) repository đang giữ message gì, (2) prompt/model thực sự nhận message gì, (3) phản hồi của model là gì. Chỉ nhìn câu trả lời của LLM không đủ để xác nhận memory đang hoạt động.

## 13. Bốn bài thực hành theo cấp độ

### Bài A — Phân biệt lưu và đưa ngữ cảnh vào model

1. Tạo `MessageWindowChatMemory` với repository trong RAM.
2. Gọi `chatMemory.add("lab-A", List.of(new UserMessage("Tôi dùng Java")))`.
3. Gọi một `ChatClient` không có Advisor với câu hỏi “Tôi dùng ngôn ngữ nào?”.
4. Thực hiện lời gọi thứ hai nhưng lấy lịch sử qua `get("lab-A")` và chèn vào prompt.
5. So sánh dữ liệu thực sự được gửi trong hai lời gọi, thay vì chỉ nhìn câu trả lời.

**Tiêu chí đạt:** bạn chứng minh được ghi memory không tự khiến mọi lời gọi model nhìn thấy nội dung đó.

### Bài B — So sánh luồng thủ công và Advisor

1. Dùng `ManualConversationService` với ID `manual-01`: gửi “Tên tôi là Lan” rồi “Tôi tên gì?”.
2. Dùng `AdvisedConversationService` với ID `advisor-01` và hai câu hỏi tương tự.
3. Quan sát `memory.get(id)`, số message được lưu và role của từng message.
4. Chỉ ra đoạn code nào chịu trách nhiệm đọc/ghi ở từng luồng.

**Tiêu chí đạt:** bạn giải thích được vì sao API phía ứng dụng ngắn hơn khi dùng Advisor, dù hai luồng có thể dùng cùng loại repository.

### Bài C — Tái hiện lỗi ghi trùng

Trong môi trường thử nghiệm, cấu hình Advisor rồi chủ động gọi `add` cho câu hỏi hiện tại trước lời gọi và câu trả lời sau lời gọi. Đọc history để kiểm tra số message và thứ tự, so với trường hợp chỉ có Advisor. Sau đó bỏ bước ghi thủ công cho cùng lượt và chạy lại.

**Tiêu chí đạt:** nhận diện được đoạn code tạo dữ liệu trùng và giải thích tác động đến cửa sổ message/token. Không dùng lịch sử thử nghiệm chứa dữ liệu cá nhân thật.

### Bài D — Phân quyền, restart và xử lý lỗi

1. Tạo hai chủ sở hữu A và B với conversation ID riêng; yêu cầu của B cố truy cập ID thuộc A phải bị backend từ chối.
2. Dùng một repository bền vững được hỗ trợ, ghi memory rồi restart và đọc lại.
3. Mô phỏng lỗi ghi hoặc một request retry; quan sát trạng thái trước/sau và xác định chính sách xử lý.
4. Xóa cuộc hội thoại bằng `clear` sau khi kiểm tra quyền; nếu có dữ liệu vector/media đi kèm, kiểm tra quy trình xóa bổ sung.

**Tiêu chí đạt:** dữ liệu được lưu đúng nơi, đúng người, tồn tại theo chính sách và không sinh bản ghi trùng ngoài ý muốn khi xảy ra lỗi.

## 14. Câu hỏi ôn tập

1. Vì sao gọi `ChatMemory.add(...)` chưa đủ để một `ChatClient` bất kỳ nhớ lịch sử?
2. Gọi `ChatMemory.get(...)` và truyền kết quả vào `.messages(...)` khác gì so với cấu hình `MessageChatMemoryAdvisor`?
3. Vai trò của `ChatMemoryRepository` có thay đổi khi chuyển từ ghi thủ công sang Advisor không?
4. Vì sao không nên tự gọi `add` cho cùng lượt chat khi memory Advisor cũng phụ trách lượt ấy?
5. Có thể kết hợp nhập lịch sử bằng `add` với các lượt chat mới dùng Advisor không? Điều kiện là gì?
6. `maxMessages(12)` giới hạn message, lượt hội thoại hay token?
7. Vì sao Advisor không thể thay thế kiểm tra quyền sở hữu conversation ID?
8. Nếu model đã trả lời nhưng repository chưa ghi thành công, hai cách có thể cần xử lý lỗi thế nào?
9. Tại sao memory Advisor thông thường không đồng nghĩa với bộ nhớ ngữ nghĩa trong `VectorStore`?
10. Muốn xác minh tính đúng đắn, bạn cần quan sát những gì ngoài câu trả lời của model?

**Điểm cần ghi nhớ:** `ChatMemory.add/get/clear` là **API thao tác bộ nhớ**; `MessageChatMemoryAdvisor` là **cơ chế tích hợp bộ nhớ vào vòng đời gọi `ChatClient`**. Chọn một nơi chịu trách nhiệm ghi mỗi lượt chat, truyền đúng conversation ID, kiểm tra quyền ở backend và đo cả dữ liệu đã lưu lẫn ngữ cảnh đã gửi tới model. Hai cách cùng cần chính sách lưu trữ, bảo mật, kiểm soát chi phí và xử lý nhất quán khi gặp lỗi.
