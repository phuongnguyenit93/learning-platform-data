# Tạo lịch sử hội thoại tường minh bằng danh sách Message

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Tạo một danh sách `Message` có thứ tự để biểu diễn toàn bộ ngữ cảnh của một lượt chat.
- Kết hợp system message, lịch sử user/assistant và câu hỏi hiện tại thành một `Prompt`.
- Cập nhật lịch sử sau khi nhận phản hồi từ `ChatModel`.
- Lưu, tải và giới hạn lịch sử hội thoại theo conversation ID và người dùng.
- Tránh gửi trùng message, trộn dữ liệu giữa các hội thoại hoặc vượt giới hạn context window.

## Vì sao cần tạo lịch sử tường minh?

Một chat model thường xử lý các message được gửi trong request hiện tại. Nếu người dùng hỏi “Interface là gì?” rồi tiếp tục “Cho ví dụ với Payment”, model cần nhìn thấy câu hỏi trước và câu trả lời trước để hiểu từ “Payment” đang nối tiếp chủ đề nào.

Ứng dụng có thể tự xây dựng ngữ cảnh bằng một danh sách `Message`, sau đó truyền danh sách đó vào `Prompt`. Cách làm này gọi là quản lý lịch sử tường minh: code ứng dụng quyết định message nào được giữ, thứ tự ra sao, khi nào được lưu và phần nào được gửi cho model ở lượt tiếp theo.

Spring AI cung cấp abstraction `Message`, các kiểu message cụ thể và `Prompt`. Framework giúp chuẩn hóa dữ liệu gửi đến model; ứng dụng vẫn chịu trách nhiệm quản lý conversation, lưu trữ, phân quyền, giới hạn ngữ cảnh và xử lý đồng thời.

## Cấu trúc của một lịch sử hội thoại

Một lịch sử đơn giản thường gồm các message theo thứ tự:

```text
system: Bạn là trợ lý Java. Trả lời bằng tiếng Việt.
user: Interface trong Java là gì?
assistant: Interface định nghĩa một hợp đồng mà lớp có thể triển khai.
user: Cho ví dụ với Payment.
assistant: Có thể định nghĩa interface Payment với phương thức pay()...
```

Trong Spring AI, các kiểu thường dùng là:

| Kiểu | Nội dung |
|---|---|
| `SystemMessage` | Chỉ dẫn nền do ứng dụng thiết lập. |
| `UserMessage` | Câu hỏi hoặc dữ liệu đầu vào của người dùng. |
| `AssistantMessage` | Phản hồi assistant từ lượt trước. |
| `ToolResponseMessage` | Kết quả trả về từ công cụ trong một luồng tool calling. |

Các kiểu này triển khai abstraction `Message`. Danh sách message phải giữ đúng trình tự hội thoại. Một câu trả lời assistant cần đứng sau user message mà nó trả lời; tool response cần nằm sau assistant tool call tương ứng theo giao thức của provider.

## Tạo `Prompt` từ danh sách `Message`

Ví dụ đơn giản với lịch sử được tạo trong code:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> messages = new ArrayList<>();
messages.add(new SystemMessage(
    "Bạn là trợ lý Java. Trả lời bằng tiếng Việt và đưa ví dụ ngắn."
));
messages.add(new UserMessage("Interface trong Java là gì?"));
messages.add(new AssistantMessage(
    "Interface định nghĩa một hợp đồng mà lớp có thể triển khai."
));
messages.add(new UserMessage("Cho ví dụ với Payment."));

Prompt prompt = new Prompt(messages);
ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

`Prompt` nhận danh sách `Message`, còn `ChatModel.call(...)` gửi prompt đến model được cấu hình. Đầu ra văn bản được lấy từ kết quả của `ChatResponse`. Các import và constructor trên thuộc API Spring AI; kiểm tra package tương ứng nếu dự án dùng một release khác.

Trong ví dụ này, danh sách chứa một system message, một lượt user/assistant đã hoàn tất và câu hỏi mới nhất. Model có đủ ngữ cảnh để trả lời tiếp nối.

## Quy trình cập nhật lịch sử sau mỗi lượt

Một lượt hội thoại thành công thường có bốn bước:

1. Tải lịch sử đã lưu của conversation và kiểm tra người dùng có quyền truy cập.
2. Tạo danh sách message gửi đi: system message, lịch sử đã chọn và user message hiện tại.
3. Gọi model, nhận phản hồi assistant.
4. Thêm user message và assistant message mới vào lịch sử, sau đó lưu lại.

Sơ đồ luồng:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Chat Service
    participant R as Conversation Repository
    participant M as ChatModel
    U->>S: Gửi câu hỏi mới
    S->>R: Tải lịch sử conversation
    R-->>S: Các message đã lưu
    S->>S: Ghép system + history + user mới
    S->>M: call(Prompt)
    M-->>S: ChatResponse
    S->>S: Tạo assistant message
    S->>R: Lưu user mới + assistant mới
    S-->>U: Trả câu trả lời
```

Thứ tự này tránh lưu câu trả lời chưa tồn tại. Nếu lời gọi model thất bại, ứng dụng cần quyết định có ghi nhận user message với trạng thái lỗi để phục vụ điều tra hay không; không được thêm một assistant message giả như thể model đã trả lời thành công.

## Ví dụ service quản lý lịch sử tường minh

Đầu tiên, định nghĩa một repository abstraction. Ví dụ chỉ mô tả hợp đồng cần thiết; implementation có thể dùng JPA, JDBC, Redis hoặc một kho lưu trữ phù hợp.

```java
public interface ConversationRepository {

    List<Message> loadMessages(String conversationId, String userId);

    void appendMessages(
        String conversationId,
        String userId,
        List<Message> newMessages
    );
}
```

Service sử dụng `ChatModel` để tạo prompt từ lịch sử:

```java
@Service
public class ConversationService {

    private final ChatModel chatModel;
    private final ConversationRepository repository;

    public ConversationService(
        ChatModel chatModel,
        ConversationRepository repository
    ) {
        this.chatModel = chatModel;
        this.repository = repository;
    }

    public String ask(
        String conversationId,
        String authenticatedUserId,
        String question
    ) {
        List<Message> history = repository.loadMessages(
            conversationId,
            authenticatedUserId
        );

        List<Message> promptMessages = new ArrayList<>();
        promptMessages.add(new SystemMessage(
            "Bạn là trợ lý Java. Trả lời bằng tiếng Việt, rõ ràng và có ví dụ."
        ));
        promptMessages.addAll(history);
        promptMessages.add(new UserMessage(question));

        ChatResponse response = chatModel.call(new Prompt(promptMessages));
        String answer = response.getResult().getOutput().getText();

        repository.appendMessages(
            conversationId,
            authenticatedUserId,
            List.of(new UserMessage(question), new AssistantMessage(answer))
        );

        return answer;
    }
}
```

Các import thường cần có trong ví dụ: `java.util.ArrayList`, `java.util.List`, `org.springframework.ai.chat.model.ChatModel`, `org.springframework.ai.chat.messages.Message`, `SystemMessage`, `UserMessage`, `AssistantMessage`, `org.springframework.ai.chat.prompt.Prompt` và `org.springframework.ai.chat.model.ChatResponse`.

Đây là skeleton để minh họa luồng. Trong ứng dụng thật, cần kiểm tra conversation tồn tại, xác thực quyền sở hữu, validate độ dài câu hỏi, xử lý lỗi provider và đảm bảo thao tác append có tính nhất quán. `authenticatedUserId` phải lấy từ security context của server, không tin một giá trị user ID tùy ý trong request body.

## Không đưa system message vào lịch sử đã lưu nếu không cần

Một cách tổ chức dễ quản lý là lưu các lượt hội thoại do người dùng và assistant tạo ra, còn system message được ghép từ cấu hình khi xây dựng prompt. Khi đó repository chỉ lưu nội dung theo từng conversation, còn ứng dụng có thể thay đổi chỉ dẫn nền theo phiên bản prompt mà không phải sửa toàn bộ lịch sử.

Ví dụ:

```java
List<Message> promptMessages = new ArrayList<>();
promptMessages.add(systemMessageForCurrentVersion());
promptMessages.addAll(conversationHistory);
promptMessages.add(new UserMessage(question));
```

Nếu nghiệp vụ cần tái hiện chính xác request cũ, có thể lưu thêm prompt version hoặc system message version dưới dạng metadata. Không nên lưu system message mặc định ở nhiều nơi rồi vô tình gửi trùng hoặc dùng lẫn các phiên bản khác nhau.

## Lưu lịch sử thành dữ liệu bền vững

Danh sách `Message` trong bộ nhớ chỉ tồn tại trong vòng đời xử lý hiện tại. Nếu muốn người dùng mở lại conversation sau khi restart ứng dụng hoặc chuyển sang instance khác, cần lưu lịch sử vào kho dữ liệu.

Một cấu trúc dữ liệu quan hệ đơn giản có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `conversation_id` | Định danh hội thoại. |
| `user_id` | Chủ sở hữu hoặc tenant được phép truy cập. |
| `sequence_no` | Thứ tự message trong conversation. |
| `role` | Vai trò message, ví dụ `USER`, `ASSISTANT`, `TOOL`. |
| `content` | Nội dung văn bản hoặc payload đã chuẩn hóa. |
| `metadata` | Metadata cần thiết, chẳng hạn tool call ID hoặc loại media. |
| `created_at` | Thời điểm tạo message. |

Khi đọc, truy vấn theo `conversation_id` và sắp xếp tăng dần theo `sequence_no`. Không dựa vào thứ tự vật lý của bản ghi hoặc timestamp có thể trùng nhau để tái tạo lịch sử.

Với message đa phương thức, không nhất thiết lưu toàn bộ binary trong cột `content`. Có thể lưu object storage reference cùng MIME type, checksum và metadata, sau đó kiểm tra quyền truy cập trước khi tải media vào prompt. Tránh lưu URL công khai hoặc tham chiếu không có kiểm soát.

## Chọn phần lịch sử cần gửi

Không phải toàn bộ message đã lưu đều cần gửi trong mỗi request. Tổng số token của system message, lịch sử, dữ liệu retrieval và câu hỏi mới phải nằm trong giới hạn của model/provider, đồng thời chừa chỗ cho đầu ra.

Một chính sách đơn giản là giữ lại N lượt gần nhất. Tuy nhiên, cần cắt theo cặp lượt hoàn chỉnh thay vì lấy N message bất kỳ. Nếu chỉ giữ assistant message mà bỏ user message trước đó, ngữ cảnh có thể trở nên khó hiểu.

Ví dụ chọn các message gần nhất theo cặp user/assistant:

```java
List<Message> selectRecentTurns(List<Message> history, int maxMessages) {
    if (history.size() <= maxMessages) {
        return List.copyOf(history);
    }

    int start = history.size() - maxMessages;
    if (start % 2 != 0) {
        start++;
    }
    return List.copyOf(history.subList(start, history.size()));
}
```

Đoạn mã chỉ là minh họa cho lịch sử đơn giản gồm các cặp user/assistant và giả định `maxMessages` được chọn phù hợp. Không dùng trực tiếp cho lịch sử có tool call, media, system/developer message hoặc message chưa hoàn tất, vì một lượt có thể gồm nhiều message liên quan. Với ứng dụng thật, hãy lưu ranh giới lượt (turn ID) hoặc cấu trúc sự kiện để chọn trọn vẹn các lượt.

Các chiến lược phổ biến khác:

- **Giới hạn theo token:** ước lượng token của từng message và chỉ giữ phần vừa ngân sách context.
- **Tóm tắt:** chuyển phần hội thoại cũ thành một bản tóm tắt có cấu trúc, giữ các dữ kiện cần thiết và nguồn gốc.
- **Retrieval:** lưu các dữ kiện hoặc tài liệu riêng rồi tìm phần liên quan đến câu hỏi hiện tại.
- **Chính sách kết hợp:** giữ một số lượt gần nhất, thêm bản tóm tắt và kết quả retrieval có giới hạn.

Đếm ký tự không tương đương đếm token. Tiếng Việt, mã nguồn và nội dung đa phương thức có thể tiêu thụ token khác nhau. Dùng tokenizer/ước lượng phù hợp với model hoặc giới hạn bảo thủ và xử lý trường hợp provider từ chối do context quá dài.

## Xử lý tool message trong lịch sử

Nếu hội thoại có tool calling, lịch sử không chỉ gồm các cặp user/assistant. Một chuỗi logic có thể là:

```text
user: Đơn hàng A102 đang ở đâu?
assistant: tool call findOrderStatus(orderId="A102")
tool: {"orderId":"A102","status":"IN_TRANSIT"}
assistant: Đơn hàng A102 đang trên đường giao.
```

Trong request tiếp theo, nếu cần giữ ngữ cảnh tool, phải giữ assistant tool call cùng tool response tương ứng và các định danh cần thiết. Không chuyển tool call thành một `AssistantMessage` chỉ chứa câu mô tả tự do rồi mong provider hiểu đó là lời gọi công cụ. Cấu trúc tool call thực tế được biểu diễn bằng metadata/đối tượng riêng theo API Spring AI và giao thức provider.

Khi lưu tool message, cần ghi nhận công cụ nào đã chạy, kết quả nào được trả về và định danh liên kết. Không cho phép client gửi lại tool result tùy ý rồi xem đó là kết quả đã được server xác minh.

## Đồng thời và tính nhất quán của conversation

Hai request có thể đến cùng một conversation gần như đồng thời. Nếu cả hai cùng tải một lịch sử cũ rồi lần lượt ghi kết quả, request ghi sau có thể làm mất lượt của request trước hoặc tạo thứ tự không phản ánh thực tế.

Một số cách xử lý:

- Dùng optimistic locking với version của conversation; nếu version thay đổi, tải lại lịch sử và xử lý lại theo chính sách.
- Dùng transaction và sequence number tăng đơn điệu để bảo đảm thứ tự append.
- Khóa theo conversation trong thời gian xử lý nếu yêu cầu nghiệp vụ cần tuần tự tuyệt đối; đặt timeout cho khóa.
- Gắn request ID/idempotency key để tránh lưu trùng khi client retry.
- Quy định rõ một conversation có cho phép nhiều lượt song song hay không.

Không giữ transaction database mở trong suốt thời gian chờ model nếu thời gian gọi provider dài. Có thể tải snapshot cùng version, gọi model ngoài transaction, rồi append bằng optimistic check. Nếu version đã thay đổi, ứng dụng cần quyết định có retry, trả conflict hoặc yêu cầu client gửi lại.

## Bảo mật khi tải và lưu lịch sử

Lịch sử hội thoại có thể chứa dữ liệu cá nhân, thông tin nội bộ và kết quả tool. Cần áp dụng các quy tắc:

- Kiểm tra quyền sở hữu conversation trên mỗi lần tải hoặc append; conversation ID không phải bằng chứng xác thực.
- Phân tách dữ liệu theo user/tenant trong truy vấn, cache và object storage.
- Validate role và nguồn gốc message khi đọc dữ liệu đã lưu; không tin nội dung do client tự gửi như lịch sử đã xác thực.
- Đặt thời hạn lưu, chính sách xóa và quyền truy cập phù hợp.
- Che hoặc loại bỏ thông tin nhạy cảm trước khi gửi message đến provider.
- Không lưu API key, secret hoặc thông tin xác thực trong nội dung hội thoại.
- Tránh log toàn bộ lịch sử; dùng ID và metadata đã giảm nhạy cảm để điều tra sự cố.

System message có thể định hướng cách model xử lý dữ liệu nhưng không thay thế kiểm soát truy cập. Ứng dụng phải bảo đảm chỉ đưa vào prompt những dữ liệu người dùng hiện tại được phép xem.

## Kiểm thử quản lý lịch sử

Các bài kiểm thử quan trọng gồm:

1. **Thứ tự message:** system message đứng đúng vị trí; lịch sử giữ thứ tự; user hiện tại nằm cuối prompt.
2. **Cập nhật lượt:** sau khi model trả lời thành công, lưu đúng một user message và một assistant message.
3. **Lỗi provider:** khi model lỗi, không lưu một assistant response giả; kiểm tra chính sách ghi nhận request thất bại.
4. **Cô lập hội thoại:** user A không thể tải hoặc append lịch sử của user B.
5. **Giới hạn ngữ cảnh:** lịch sử dài được cắt theo lượt hoàn chỉnh hoặc tóm tắt đúng chính sách.
6. **Tool flow:** assistant tool call và tool response giữ đúng quan hệ, thứ tự và metadata.
7. **Đồng thời:** hai request trên cùng conversation không làm mất message hoặc tạo thứ tự sai.
8. **Khôi phục:** sau khi restart ứng dụng, lịch sử được đọc lại theo đúng thứ tự từ repository.

Unit test có thể mock `ChatModel` và `ConversationRepository` để kiểm tra prompt cùng các message được append. Integration test với database kiểm tra sequence, transaction và optimistic locking. Không cần gọi model thật cho mọi test; dành provider integration test cho một profile riêng.

## Ghi nhớ

- Lịch sử tường minh là danh sách `Message` do ứng dụng xây dựng, sắp xếp và truyền vào `Prompt`.
- Mỗi lượt thành công thường thêm một `UserMessage` và một `AssistantMessage` vào lịch sử.
- Có thể ghép system message từ cấu hình khi tạo prompt và chỉ lưu phần hội thoại cần thiết.
- Lưu lịch sử bền vững cần conversation ID, chủ sở hữu, thứ tự message và metadata đủ để tái tạo tool/media flow.
- Chọn lịch sử theo turn và ngân sách token; không cắt tùy tiện làm vỡ cặp user/assistant hoặc tool call/result.
- Kiểm tra quyền truy cập, xử lý request đồng thời và kiểm thử khôi phục trước khi dùng lịch sử trong môi trường thật.
