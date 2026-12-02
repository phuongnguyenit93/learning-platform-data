# Tạo Prompt từ một hoặc nhiều Message

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot gửi yêu cầu đến mô hình AI thông qua Spring AI bằng các abstraction như `ChatModel` và `ChatClient`. Khi làm việc trực tiếp với `ChatModel`, đầu vào thường được biểu diễn bằng `Prompt`. Một `Prompt` chứa một hoặc nhiều `Message` theo thứ tự hội thoại, đồng thời có thể mang các tùy chọn điều khiển cách sinh nội dung.

Tạo `Prompt` từ nhiều message giúp ứng dụng phân biệt chỉ dẫn do hệ thống quản lý, câu hỏi của người dùng và lịch sử các lượt trao đổi trước. Nhờ đó, mô hình nhận được ngữ cảnh có cấu trúc thay vì một chuỗi văn bản ghép tùy tiện. Ứng dụng vẫn phải chịu trách nhiệm chọn đúng dữ liệu, giới hạn lịch sử, kiểm tra quyền và xác thực phản hồi.

Sau bài học, người học có thể:

- Giải thích cấu trúc và vai trò của `Prompt` trong một lần gọi chat.
- Tạo `Prompt` từ một `Message` hoặc danh sách nhiều message.
- Kết hợp `SystemMessage`, `UserMessage` và `AssistantMessage` theo đúng thứ tự.
- Duy trì lịch sử hội thoại mà không trộn dữ liệu giữa các người dùng.
- Truyền `ChatOptions` khi cần và gửi prompt qua `ChatModel`.

## 1. Prompt và Message trong Spring AI

`Message` là đơn vị biểu diễn một thông điệp của hội thoại. Mỗi message có nội dung và loại vai trò, chẳng hạn system, user hoặc assistant. `Prompt` là đối tượng đầu vào của một lần gọi mô hình; nó gom các message theo thứ tự và có thể chứa `ChatOptions`.

| Thành phần | Chức năng | Ví dụ |
|---|---|---|
| `SystemMessage` | Cung cấp vai trò, mục tiêu và giới hạn do ứng dụng quản lý. | “Bạn là trợ lý hỗ trợ khách hàng, trả lời bằng tiếng Việt.” |
| `UserMessage` | Chứa yêu cầu hoặc dữ liệu của người dùng. | “Đơn hàng của tôi đang ở trạng thái nào?” |
| `AssistantMessage` | Đại diện cho nội dung assistant trong lịch sử hoặc kết quả trước đó. | Câu trả lời đã được tạo ở lượt trước. |
| `Prompt` | Gom message và tùy chọn thành yêu cầu gửi đến model. | Danh sách system, user và assistant message. |

Luồng cơ bản:

```mermaid
flowchart LR
    A[SystemMessage] --> D[Prompt]
    B[UserMessage] --> D
    C[Conversation history] --> D
    D --> E[ChatModel]
    E --> F[ChatResponse]
```

Thứ tự message có ý nghĩa. Ứng dụng nên giữ đúng trình tự trao đổi, không đảo câu trả lời cũ lên trước câu hỏi tạo ra nó hoặc ghép lịch sử từ nhiều cuộc hội thoại khác nhau.

## 2. Tạo Prompt từ một Message

Một yêu cầu đơn giản có thể chỉ gồm một `UserMessage`. Spring AI cho phép tạo `Prompt` từ danh sách message, kể cả danh sách chỉ có một phần tử:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

Message userMessage = new UserMessage(
    "Giải thích dependency injection trong Spring Boot bằng một ví dụ ngắn."
);

Prompt prompt = new Prompt(List.of(userMessage));
```

`List.of(...)` tạo danh sách chỉ đọc gồm message đã cho. `Prompt` giữ message đó làm nội dung đầu vào. Nếu ứng dụng cần thêm chỉ dẫn hệ thống hoặc lịch sử, hãy tạo danh sách có nhiều phần tử thay vì nối mọi nội dung thành một chuỗi.

Một số overload của `Prompt` có thể nhận nội dung đơn giản trực tiếp, nhưng dùng `Message` giúp thể hiện vai trò rõ ràng và dễ mở rộng khi hội thoại phức tạp hơn. Cấu trúc constructor và package cụ thể nên được đối chiếu với phiên bản Spring AI mà dự án đang sử dụng.

## 3. Tạo Prompt từ nhiều Message

Một yêu cầu thực tế thường có ít nhất một chỉ dẫn hệ thống và một câu hỏi của người dùng. Ví dụ:

```java
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> messages = List.of(
    new SystemMessage("""
        Bạn là trợ lý kỹ thuật Spring Boot.
        Trả lời bằng tiếng Việt, giải thích rõ ràng và dùng ví dụ ngắn.
        Nếu câu hỏi thiếu dữ kiện, hãy nêu điều cần làm rõ.
        """),
    new UserMessage("Bean trong Spring được tạo và quản lý như thế nào?")
);

Prompt prompt = new Prompt(messages);
```

Trong ví dụ:

1. `SystemMessage` mô tả vai trò và cách phản hồi do ứng dụng đặt ra.
2. `UserMessage` chứa câu hỏi cụ thể.
3. `Prompt` gom hai message theo đúng thứ tự để gửi đến model.

Có thể thêm nhiều `UserMessage` hoặc các loại message khác khi tác vụ yêu cầu. Tuy nhiên, không nên thêm message chỉ để prompt dài hơn. Mỗi phần nên đóng góp thông tin cần thiết cho nhiệm vụ hiện tại.

## 4. Gửi Prompt đến ChatModel và đọc phản hồi

Sau khi tạo prompt, gọi `ChatModel.call(Prompt)` để nhận `ChatResponse`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public class TechnicalAssistant {

    private final ChatModel chatModel;

    public TechnicalAssistant(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String answer(String question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage("Bạn là trợ lý kỹ thuật Spring Boot. Trả lời bằng tiếng Việt."),
            new UserMessage(question)
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Đây là ví dụ rút gọn về cách dựng prompt và đọc văn bản đầu ra. Nên kiểm tra đầu vào rỗng và xử lý lỗi gọi provider ở tầng service phù hợp. Nếu cần metadata, finish reason hoặc xử lý nhiều kết quả, hãy giữ lại `ChatResponse` thay vì chuyển ngay thành `String`.

Không nên mặc định phản hồi luôn có văn bản. Một số tác vụ có thể trả về yêu cầu gọi công cụ, nội dung đa phương thức hoặc không có generation do lỗi/chính sách provider. Hãy xác định loại kết quả mà tính năng hỗ trợ và kiểm tra trước khi sử dụng.

## 5. Thêm AssistantMessage để duy trì lịch sử hội thoại

Trong hội thoại nhiều lượt, ứng dụng thường gửi lại các message liên quan của lượt trước cùng với câu hỏi hiện tại. Ví dụ, người dùng hỏi về Spring bean, nhận được câu trả lời, sau đó hỏi tiếp “Vậy phạm vi singleton có nghĩa gì?” Câu hỏi thứ hai phụ thuộc vào ngữ cảnh trước đó.

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> conversation = List.of(
    new SystemMessage("Bạn là trợ lý Java. Trả lời bằng tiếng Việt."),
    new UserMessage("Bean trong Spring là gì?"),
    new AssistantMessage("Bean là đối tượng được Spring IoC container tạo và quản lý."),
    new UserMessage("Vậy phạm vi singleton có nghĩa gì?")
);

Prompt followUpPrompt = new Prompt(conversation);
ChatResponse followUpResponse = chatModel.call(followUpPrompt);
```

`AssistantMessage` ở đây đại diện cho câu trả lời của lượt trước. Model nhận được chuỗi trao đổi có thứ tự và có thể diễn giải câu hỏi tiếp theo trong đúng ngữ cảnh.

Đoạn mã giả định `chatModel` đã được inject vào service. Trong ứng dụng thực tế, hãy thay nội dung assistant minh họa bằng message đã lưu từ phản hồi trước đó.

Trong ứng dụng thật, không viết cứng câu trả lời trước như ví dụ. Hãy lưu message thực tế sau khi nhận và kiểm tra phản hồi, sau đó tải lịch sử thuộc đúng conversation khi người dùng gửi lượt mới. Việc gửi lại lịch sử là cách ứng dụng cung cấp ngữ cảnh cho request hiện tại; model không tự giữ trạng thái hội thoại giữa các lần gọi độc lập.

## 6. Quản lý lịch sử và thứ tự message

Một lịch sử hội thoại thường có dạng:

```text
SystemMessage: Chính sách và vai trò của trợ lý
UserMessage: Câu hỏi thứ nhất
AssistantMessage: Câu trả lời thứ nhất
UserMessage: Câu hỏi thứ hai
AssistantMessage: Câu trả lời thứ hai
...
UserMessage: Câu hỏi hiện tại
```

Khi xây dựng danh sách, hãy bảo đảm:

- Message system chứa chỉ dẫn ổn định do ứng dụng quản lý.
- Message user và assistant phản ánh đúng thứ tự trao đổi.
- Chỉ đưa lịch sử của đúng người dùng và đúng conversation vào prompt.
- Không lưu câu trả lời chưa hoàn tất của một luồng streaming như một lượt assistant hoàn chỉnh.
- Chỉ lưu nội dung cần thiết và tuân thủ chính sách dữ liệu, thời hạn lưu trữ.

Ví dụ xây dựng danh sách động:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

// conversationHistory và currentQuestion đã được tải/kiểm tra ở service.
List<Message> messages = new ArrayList<>();
messages.add(new SystemMessage("Bạn là trợ lý hỗ trợ kỹ thuật."));
messages.addAll(conversationHistory);
messages.add(new UserMessage(currentQuestion));

Prompt prompt = new Prompt(messages);
```

`conversationHistory` phải được tải sau khi xác thực quyền truy cập conversation. Nếu không, người dùng có thể nhận được ngữ cảnh hoặc dữ liệu của người khác. Không dựa vào lời nhắc trong `SystemMessage` để thay thế kiểm tra phân quyền ở backend.

### Giới hạn độ dài lịch sử

Prompt dài tiêu thụ nhiều token và có thể vượt giới hạn ngữ cảnh của model. Ứng dụng nên xác định chính sách giữ lịch sử, ví dụ:

1. Giữ system message và một số lượt gần nhất.
2. Loại bỏ message không liên quan đến tác vụ hiện tại.
3. Tóm tắt phần hội thoại cũ nếu cần duy trì thông tin dài hạn.
4. Kiểm tra tóm tắt trước khi dùng làm ngữ cảnh cho quyết định quan trọng.

Không cắt danh sách một cách tùy tiện khiến mất cặp câu hỏi/câu trả lời hoặc để lại câu trả lời không có ngữ cảnh. Việc chọn số lượt và kích thước token cần dựa trên giới hạn model, độ dài dữ liệu và ngân sách của tính năng.

## 7. Đính kèm ChatOptions vào Prompt

Ngoài message, `Prompt` có thể chứa `ChatOptions` để điều chỉnh cách sinh nội dung, ví dụ model, temperature hoặc giới hạn token đầu ra. Tùy chọn chung và tùy chọn riêng của provider có thể khác nhau.

Ví dụ minh họa với OpenAI options:

```java
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.ai.chat.prompt.Prompt;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("gpt-4o-mini")
    .temperature(0.2)
    .build();

Prompt prompt = new Prompt(messages, options);
```

`OpenAiChatOptions` là options dành cho tích hợp OpenAI. Nếu dùng provider khác, hãy dùng kiểu options tương ứng hoặc abstraction chung được phiên bản Spring AI hỗ trợ. Không giả định mọi provider đều hỗ trợ cùng tham số hoặc diễn giải chúng giống nhau.

Temperature có thể ảnh hưởng mức độ đa dạng của đầu ra ở model hỗ trợ tham số này. Giá trị thấp không bảo đảm câu trả lời đúng, và không phải model nào cũng cho phép điều chỉnh temperature. Hãy cấu hình các tham số theo tác vụ, giới hạn chi phí và năng lực thực tế của provider.

## 8. Tạo Prompt có dữ liệu đa phương thức

Một `UserMessage` có thể chứa văn bản cùng dữ liệu media như hình ảnh, tùy API của Spring AI và provider. Điều này hữu ích khi ứng dụng cần hỏi về ảnh sản phẩm, ảnh lỗi hoặc tài liệu được chụp. Dạng dữ liệu media và cách tạo message có thể thay đổi theo phiên bản; cần sử dụng đúng API media được hỗ trợ.

Trước khi thêm media vào prompt, ứng dụng cần:

- Kiểm tra định dạng, MIME type, kích thước và giới hạn tệp.
- Xác thực quyền truy cập và nguồn gốc của tệp.
- Chỉ gửi nội dung cần thiết cho tác vụ.
- Xác nhận model/provider hỗ trợ loại media và phương thức truyền tương ứng.
- Xử lý trường hợp model không thể đọc rõ hoặc không hỗ trợ media.

Nội dung ảnh hoặc tài liệu được gửi vào prompt vẫn là dữ liệu không tin cậy. Không để chỉ dẫn xuất hiện trong ảnh hoặc tệp tự thay đổi chính sách hệ thống. Với kết quả quan trọng, hãy kiểm chứng bằng nguồn dữ liệu hoặc quy trình chuyên biệt.

## 9. Những lỗi thường gặp khi tạo Prompt

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Model không hiểu câu hỏi tiếp theo | Thiếu message lịch sử cần thiết hoặc sai thứ tự. | Kiểm tra chuỗi user/assistant và thêm đúng ngữ cảnh liên quan. |
| Câu trả lời có thông tin của conversation khác | Truy vấn lịch sử thiếu bộ lọc quyền hoặc conversation ID. | Xác thực quyền ở backend trước khi tải message. |
| Prompt quá dài hoặc request bị từ chối | Lịch sử và tài liệu vượt giới hạn token hoặc payload. | Giới hạn, chọn lọc hoặc tóm tắt ngữ cảnh; kiểm tra giới hạn model. |
| Chỉ dẫn của ứng dụng bị pha trộn với câu hỏi | Nối chuỗi thành một nội dung không phân vai. | Dùng message đúng vai trò và giữ system instruction do ứng dụng quản lý. |
| Lỗi kiểu dữ liệu hoặc media | Dữ liệu đầu vào không đúng dạng API/provider hỗ trợ. | Kiểm tra kiểu message, MIME type, kích thước và khả năng model. |
| Không đọc được kết quả | Phản hồi không có generation hoặc không phải văn bản. | Kiểm tra response, trạng thái kết thúc và loại nội dung trước khi lấy text. |

## 10. Checklist trước khi gửi Prompt

- [ ] Prompt chứa đúng message cần thiết cho tác vụ.
- [ ] Vai trò system, user và assistant được phân biệt rõ.
- [ ] Message được sắp xếp đúng thứ tự hội thoại.
- [ ] Lịch sử được tải sau khi xác thực quyền của người dùng.
- [ ] Dữ liệu động được kiểm tra và không đưa secret không cần thiết vào prompt.
- [ ] Độ dài prompt nằm trong giới hạn model và ngân sách token.
- [ ] ChatOptions tương thích với provider/model đang sử dụng.
- [ ] Media được kiểm tra định dạng, kích thước và quyền truy cập.
- [ ] Ứng dụng xử lý response rỗng, nội dung không phải văn bản và lỗi provider.
- [ ] Nội dung assistant được kiểm tra trước khi lưu hoặc dùng cho hành động nghiệp vụ.

Tạo `Prompt` từ một hoặc nhiều `Message` giúp ứng dụng Spring Boot biểu diễn hội thoại một cách có cấu trúc. Khi giữ đúng vai trò, thứ tự và phạm vi lịch sử, `ChatModel` có thể nhận đủ ngữ cảnh cần thiết; còn ứng dụng vẫn kiểm soát dữ liệu, quyền truy cập, tùy chọn gọi và cách sử dụng kết quả.
