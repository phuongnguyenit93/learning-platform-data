# Message và vai trò của từng thông điệp trong hội thoại

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao hội thoại với mô hình chat được biểu diễn bằng danh sách message thay vì một chuỗi văn bản đơn giản.
- Phân biệt vai trò `system`, `user`, `assistant` và `tool` trong một lượt hội thoại.
- Tạo message và prompt bằng các kiểu dữ liệu Spring AI như `SystemMessage`, `UserMessage`, `AssistantMessage` và `Prompt`.
- Tổ chức lịch sử hội thoại nhiều lượt, quản lý ngữ cảnh và tránh nhầm lẫn giữa message của assistant với kết quả công cụ.
- Áp dụng nguyên tắc an toàn khi đưa dữ liệu người dùng và kết quả tool vào prompt.

## Message là gì?

Trong ứng dụng chat AI, một message là một đơn vị thông tin được gửi đến mô hình hoặc được mô hình trả về. Message thường có phần nội dung và một vai trò (role) cho biết ai tạo ra nội dung đó. Tùy loại message và provider, nó còn có thể chứa metadata, thông tin media hoặc dữ liệu phục vụ gọi công cụ.

Một cuộc hội thoại thường là một chuỗi message theo thứ tự thời gian. Ví dụ:

```text
system: Bạn là trợ lý Java, hãy giải thích dễ hiểu.
user: Interface trong Java là gì?
assistant: Interface định nghĩa một hợp đồng mà lớp có thể triển khai...
user: Cho tôi một ví dụ ngắn.
assistant: Ví dụ, interface Payable có phương thức calculateAmount()...
```

Vai trò giúp mô hình hiểu nguồn gốc và mục đích của từng phần nội dung. Nếu ghép tất cả thành một chuỗi không có cấu trúc, ứng dụng sẽ khó phân biệt chỉ dẫn của hệ thống, yêu cầu người dùng, câu trả lời trước đó và kết quả từ công cụ.

Trong Spring AI, các message được biểu diễn bằng những kiểu dữ liệu trong package `org.springframework.ai.chat.messages`. Một `Prompt` có thể chứa danh sách message và tùy chọn gọi model. `ChatModel` nhận prompt và trả về `ChatResponse`.

## Các vai trò message cơ bản

Các vai trò thường gặp trong hội thoại chat gồm `system`, `user`, `assistant` và `tool`. Spring AI có các kiểu message tương ứng. Tên role trong giao thức provider có thể khác hoặc được ánh xạ tùy adapter, nhưng ý nghĩa tổng quát như sau.

| Vai trò | Ý nghĩa | Ví dụ nội dung |
|---|---|---|
| `system` | Chỉ dẫn nền do ứng dụng thiết lập để định hướng cách model phản hồi. | “Bạn là trợ lý hỗ trợ Java. Trả lời bằng tiếng Việt và nêu ví dụ.” |
| `user` | Yêu cầu, câu hỏi hoặc dữ liệu do người dùng cung cấp. | “Giải thích sự khác nhau giữa List và Set.” |
| `assistant` | Nội dung do model tạo ra trong lượt trước hoặc nội dung assistant được đưa vào ngữ cảnh. | “List giữ thứ tự phần tử và có thể chứa phần tử trùng lặp...” |
| `tool` | Kết quả được trả về từ một công cụ mà assistant đã yêu cầu gọi. | “Đơn hàng A102 có trạng thái SHIPPED.” |

Một số provider có thêm role hoặc quy tắc riêng, chẳng hạn `developer`, hoặc cách biểu diễn tool call khác. Không nên giả định mọi API đều dùng cùng một tập role nội bộ. Spring AI và adapter sẽ ánh xạ kiểu message của framework sang định dạng mà provider hỗ trợ.

### System message

System message chứa chỉ dẫn nền do ứng dụng kiểm soát. Nó thường xác định vai trò, phong cách trả lời, phạm vi nhiệm vụ hoặc định dạng mong muốn.

Ví dụ:

```java
SystemMessage systemMessage = new SystemMessage("""
    Bạn là trợ lý kỹ thuật Java.
    Trả lời bằng tiếng Việt, giải thích thuật ngữ trước khi dùng.
    Nếu thiếu dữ kiện, hãy nói rõ điều chưa biết.
    """);
```

System message phù hợp cho những chỉ dẫn dùng chung của một tác vụ. Có thể đặt nó trong từng prompt hoặc cấu hình mặc định bằng `ChatClient.Builder.defaultSystem(...)`.

System message không phải ranh giới bảo mật. Người dùng có thể gửi nội dung cố gắng làm model bỏ qua chỉ dẫn hoặc tiết lộ ngữ cảnh. Ứng dụng vẫn phải kiểm tra quyền, lọc dữ liệu và kiểm soát mọi thao tác ở phía server.

### User message

User message chứa nội dung người dùng gửi đến ứng dụng: câu hỏi, yêu cầu, văn bản hoặc dữ liệu media được hỗ trợ. Đây thường là phần thay đổi theo từng request.

```java
UserMessage userMessage = new UserMessage(
    "Hãy giải thích dependency injection trong Spring bằng một ví dụ Java."
);
```

Không nên mặc định mọi nội dung trong user message đều là chỉ dẫn đáng tin cậy. Văn bản được tải lên, trích xuất từ tài liệu hoặc lấy từ hệ thống bên ngoài cũng cần được xem là dữ liệu không đáng tin cậy.

Với mô hình đa phương thức, user message có thể chứa văn bản cùng media như hình ảnh. Việc gửi media chỉ hoạt động nếu model, provider endpoint và adapter Spring AI đều hỗ trợ loại dữ liệu đó.

### Assistant message

Assistant message là nội dung do mô hình chat tạo ra. Trong hội thoại nhiều lượt, ứng dụng thường gửi lại những assistant message trước đó để model hiểu câu trả lời đã đưa ra và tiếp tục đúng mạch trao đổi.

```java
AssistantMessage previousAnswer = new AssistantMessage(
    "Dependency injection là cách cung cấp dependency cho một đối tượng từ bên ngoài thay vì tự tạo chúng bên trong."
);
```

Assistant message trong lịch sử là dữ liệu ngữ cảnh. Ứng dụng không nên tự tạo một câu trả lời giả rồi đưa vào lịch sử như thể model đã nói điều đó, trừ khi đang cố ý xây dựng một ví dụ hoặc kịch bản đã được kiểm soát.

Assistant message cũng có thể chứa thông tin yêu cầu gọi tool. Trong trường hợp này, nội dung của assistant không nhất thiết là câu trả lời cuối cùng cho người dùng; nó có thể là chỉ thị có cấu trúc yêu cầu ứng dụng chạy một công cụ.

### Tool message

Tool message chứa kết quả trả về từ công cụ mà ứng dụng đã thực thi theo yêu cầu của assistant. Ví dụ, assistant yêu cầu tra cứu trạng thái đơn hàng, ứng dụng gọi service nghiệp vụ hoặc database, sau đó đưa kết quả công cụ vào hội thoại.

Điểm cần phân biệt:

- Assistant tạo ra yêu cầu gọi tool và các tham số.
- Ứng dụng kiểm tra yêu cầu, xác thực quyền và thực thi hàm tương ứng.
- Tool message mang kết quả thực tế từ lần thực thi đó trở lại hội thoại.
- Model có thể đọc kết quả tool và tạo câu trả lời cuối cùng.

Tool message không phải nội dung người dùng tự khẳng định và cũng không phải câu trả lời do model tự sinh. Ứng dụng phải bảo đảm kết quả đúng với công cụ đã chạy và không giả mạo nguồn dữ liệu.

## Message trong Spring AI

Spring AI cung cấp các kiểu message cơ bản:

| Kiểu Java | Vai trò thường tương ứng | Mục đích |
|---|---|---|
| `SystemMessage` | `system` | Chỉ dẫn nền của ứng dụng. |
| `UserMessage` | `user` | Câu hỏi hoặc dữ liệu đầu vào. |
| `AssistantMessage` | `assistant` | Nội dung assistant, có thể bao gồm thông tin tool call tùy API. |
| `ToolResponseMessage` | `tool` | Phản hồi từ một hoặc nhiều tool. |

Các lớp này triển khai abstraction `Message`. `Message` cho phép `Prompt` làm việc với danh sách message mà không cần biết chi tiết từng kiểu cụ thể.

Ví dụ tạo prompt với các vai trò:

```java
import java.util.List;

import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.prompt.Prompt;

List<Message> messages = List.of(
    new SystemMessage("Bạn là trợ lý Java. Trả lời ngắn gọn bằng tiếng Việt."),
    new UserMessage("Interface trong Java dùng để làm gì?"),
    new AssistantMessage("Interface định nghĩa một hợp đồng mà lớp có thể triển khai."),
    new UserMessage("Cho tôi một ví dụ về interface Payment.")
);

Prompt prompt = new Prompt(messages);
ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Danh sách được giữ đúng thứ tự hội thoại: chỉ dẫn hệ thống, câu hỏi đầu tiên, câu trả lời trước đó và câu hỏi tiếp theo. Model có thể dựa trên chuỗi message này để tạo câu trả lời tiếp nối.

Tên package và constructor có thể thay đổi giữa các dòng phiên bản Spring AI. Hãy dùng API của release mà dự án đang khai báo; nguyên tắc là xây dựng một danh sách `Message` rồi truyền vào `Prompt`.

## Dùng `ChatClient` để tạo message dễ đọc

Với tác vụ đơn giản, `ChatClient` cho phép khai báo vai trò ngay trên fluent API:

```java
String answer = chatClient.prompt()
    .system("Bạn là trợ lý Java. Trả lời bằng tiếng Việt và có ví dụ.")
    .user("Sự khác nhau giữa ArrayList và LinkedList là gì?")
    .call()
    .content();
```

API này giúp tạo system và user message mà không cần khởi tạo từng đối tượng message bằng tay. Khi cần kiểm soát toàn bộ danh sách message, bao gồm lịch sử nhiều lượt, có thể tạo `Prompt` từ các đối tượng `Message` và gọi `ChatModel` trực tiếp, hoặc dùng API message của `ChatClient` được cung cấp trong phiên bản đang sử dụng.

Có thể đặt system message mặc định cho một client:

```java
@Bean
ChatClient chatClient(ChatClient.Builder builder) {
    return builder
        .defaultSystem("Bạn là trợ lý kỹ thuật. Luôn trả lời bằng tiếng Việt.")
        .build();
}
```

Mỗi request qua client này sẽ dùng chỉ dẫn mặc định theo cơ chế của Spring AI. Nếu tác vụ cần thêm chỉ dẫn riêng, hãy kết hợp có chủ đích để tránh các system message mâu thuẫn.

## Hội thoại nhiều lượt và lịch sử message

Một request chat thường chứa các message cần thiết cho lượt suy luận hiện tại. Model không tự động nhớ các request HTTP trước đó chỉ vì ứng dụng đã gọi nó nhiều lần. Để tiếp tục một hội thoại, ứng dụng thường phải lưu và gửi lại lịch sử có liên quan.

Ví dụ một cuộc hội thoại ba lượt:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng Spring Boot
    participant M as Chat Model
    U->>A: Hỏi “Interface là gì?”
    A->>M: system + user(message 1)
    M-->>A: assistant(message 1)
    A-->>U: Câu trả lời 1
    U->>A: Hỏi “Cho ví dụ Payment”
    A->>M: system + user 1 + assistant 1 + user 2
    M-->>A: assistant(message 2)
    A-->>U: Câu trả lời 2
    U->>A: Hỏi “Nếu có nhiều phương thức thì sao?”
    A->>M: Lịch sử đã chọn + user 3
    M-->>A: assistant(message 3)
    A-->>U: Câu trả lời 3
```

Ở lượt thứ hai, ứng dụng gửi lại câu hỏi đầu tiên và câu trả lời trước đó để model hiểu từ “Payment” đang nói đến chủ đề nào. Nếu chỉ gửi câu hỏi thứ hai, model có thể không biết ngữ cảnh.

Trong ứng dụng thực tế, không nên lưu toàn bộ lịch sử vô hạn rồi gửi lại mọi lần. Mỗi message tiêu thụ token và làm tăng chi phí, độ trễ. Khi hội thoại dài, ứng dụng có thể:

- Giữ một số lượt gần nhất.
- Tóm tắt phần hội thoại cũ thành một message ngữ cảnh.
- Lưu dữ kiện quan trọng vào kho dữ liệu riêng và truy xuất khi cần.
- Loại bỏ nội dung hết hạn hoặc không còn liên quan.

Spring AI có các abstraction liên quan đến chat memory và advisor ở những phiên bản hỗ trợ. Chúng giúp kết nối lịch sử với lời gọi model; ứng dụng vẫn cần quyết định nơi lưu, cách phân tách người dùng/tenant, thời hạn lưu và nội dung được phép đưa trở lại prompt.

## Vai trò và thứ tự message

Một danh sách message phải phản ánh đúng diễn tiến hội thoại. Một thứ tự thường gặp là system message ở đầu, sau đó là các cặp user/assistant theo thời gian. Khi có tool call, chuỗi message có thể bao gồm assistant message yêu cầu tool, tool message trả kết quả và assistant message tiếp theo.

```text
system: Bạn là trợ lý tra cứu đơn hàng.
user: Đơn hàng A102 đang ở đâu?
assistant: Yêu cầu gọi tool findOrderStatus(orderId="A102").
tool: {"orderId":"A102","status":"IN_TRANSIT"}
assistant: Đơn hàng A102 đang trên đường giao.
```

Đây là mô tả logic. Trong giao thức thực tế, tool call thường là dữ liệu có cấu trúc gắn với assistant message, còn tool response chứa định danh liên kết tới lần gọi tương ứng. Không nên biểu diễn tool call chỉ bằng một câu văn tự do nếu đang tích hợp tool calling thật.

Không tự ý đảo thứ tự các message hoặc tách một tool response khỏi tool call tương ứng. Một số provider yêu cầu cặp tool call/tool result phải khớp ID và đúng thứ tự; adapter Spring AI sẽ chuyển đổi theo yêu cầu giao thức của provider.

## Tool call không đồng nghĩa với tool message

Tool calling là một vòng tương tác giữa model và ứng dụng. Có thể mô tả theo các bước:

1. Ứng dụng gửi system/user message và danh sách công cụ được phép sử dụng.
2. Model trả về assistant message chứa yêu cầu gọi một tool cùng tham số.
3. Spring AI/provider adapter nhận dạng yêu cầu đó và điều phối callback theo cấu hình.
4. Ứng dụng xác thực người dùng, kiểm tra quyền, kiểm tra tham số và thực thi công cụ.
5. Kết quả thực thi được đưa trở lại hội thoại dưới dạng tool response.
6. Model đọc kết quả và tạo assistant message tiếp theo.

Trong Spring AI, tùy phiên bản và cách đăng ký tool, việc thực thi callback có thể được framework điều phối. Dù dùng cơ chế tự động hay tự điều phối, quyền thực thi vẫn phải được kiểm tra trong code ứng dụng.

Ví dụ nghiệp vụ: người dùng hỏi trạng thái đơn hàng. Model có thể đề xuất `findOrderStatus("A102")`; ứng dụng phải xác minh người dùng được phép xem đơn hàng đó trước khi truy vấn. Không cho model tự quyết định người dùng có quyền hay không.

## Message đa phương thức

Nội dung message không phải lúc nào cũng là văn bản thuần. Với model đa phương thức, user message có thể kết hợp văn bản với media như ảnh hoặc dữ liệu âm thanh trong các trường hợp được provider hỗ trợ.

Ví dụ về ý tưởng message:

```text
user:
  text: “Hãy đọc tổng tiền trên hóa đơn.”
  media:
    - type: image/png
      data: <nội dung ảnh hoặc tham chiếu media>
```

Trong Spring AI, `UserMessage` có thể mang danh sách `Media` theo API của phiên bản tương ứng. Ứng dụng cần xác minh MIME type, kích thước, nguồn file và quyền sử dụng; provider/model cần hỗ trợ modality đó. Không nên đưa đường dẫn file nội bộ hoặc dữ liệu nhạy cảm vào message mà không kiểm soát.

## Những lỗi thường gặp khi làm việc với message

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gửi mỗi user message trong mọi request dù cần ngữ cảnh trước đó | Model không hiểu tham chiếu như “nó”, “ý trên” hoặc câu hỏi nối tiếp. | Gửi lại lịch sử phù hợp hoặc tóm tắt ngữ cảnh. |
| Đưa câu trả lời do ứng dụng tự tạo vào vai trò assistant mà không phân biệt nguồn | Model có thể xem nội dung đó như lời nói trước đây của chính nó. | Chỉ dùng assistant role cho nội dung assistant thực sự hoặc kịch bản được kiểm soát. |
| Đưa dữ liệu người dùng vào system message | Nội dung không đáng tin cậy có thể bị xem như chỉ dẫn nền. | Giữ system message do ứng dụng quản lý; đặt dữ liệu người dùng trong user message hoặc vùng dữ liệu riêng. |
| Nhầm assistant tool call với kết quả tool | Ứng dụng có thể bỏ qua bước thực thi hoặc dùng dữ liệu chưa được xác minh. | Phân biệt tool call, callback thực thi và tool response. |
| Gửi lịch sử không giới hạn | Vượt context window, tăng chi phí và độ trễ. | Giới hạn lượt, tóm tắt hoặc retrieval. |
| Giả định mọi provider ánh xạ role giống nhau | Request có thể bị từ chối hoặc thay đổi ý nghĩa. | Kiểm tra tài liệu adapter và chạy integration test với provider thực tế. |
| Dùng role để phân quyền | Người dùng có thể tìm cách thao túng prompt hoặc nội dung lịch sử. | Thực thi authorization trong service/backend trước khi truy cập dữ liệu hoặc chạy tool. |

## Bảo mật và quyền riêng tư của lịch sử hội thoại

Lịch sử message có thể chứa câu hỏi cá nhân, thông tin khách hàng, dữ liệu nội bộ hoặc kết quả từ công cụ. Khi lưu và gửi lại lịch sử, ứng dụng cần:

- Gắn hội thoại với người dùng hoặc tenant đã xác thực; không dùng conversation ID do client cung cấp mà không kiểm tra quyền sở hữu.
- Chỉ lấy những message cần thiết cho request hiện tại.
- Xác định thời hạn lưu và cơ chế xóa dữ liệu theo chính sách của hệ thống.
- Che hoặc loại bỏ thông tin nhạy cảm trước khi gửi đến provider nếu không cần thiết.
- Không đưa API key, secret hoặc thông tin xác thực vào message.
- Tránh ghi toàn bộ nội dung message vào log; dùng request ID và metadata phù hợp để quan sát.
- Xem cả nội dung tool result và tài liệu được truy xuất là dữ liệu không đáng tin cậy, cần kiểm tra trước khi đưa vào quy trình nghiệp vụ.

System message có thể nhắc model không tiết lộ dữ liệu, nhưng ứng dụng phải ngăn dữ liệu trái quyền xuất hiện trong context ngay từ đầu. Không đưa dữ liệu của tenant khác vào prompt rồi trông chờ model tự che giấu.

## Kiểm thử message và lịch sử hội thoại

Kiểm thử nên tập trung vào cấu trúc và hành vi mà ứng dụng kiểm soát:

1. **Kiểm tra role:** xác minh system, user và assistant message được tạo đúng loại và đúng thứ tự.
2. **Kiểm tra lịch sử:** xác minh lượt trước được tải đúng hội thoại, đúng người dùng và đúng giới hạn số lượt.
3. **Kiểm tra tool flow:** xác minh tool call được liên kết với callback phù hợp, quyền được kiểm tra và tool result được đưa về đúng lượt.
4. **Kiểm tra media:** xác minh MIME type, kích thước và loại model được chọn phù hợp với media.
5. **Kiểm tra context:** xác minh lịch sử quá dài được cắt/tóm tắt theo chính sách và không vượt giới hạn cấu hình.
6. **Integration test:** dùng provider thật trong môi trường kiểm thử để xác minh adapter ánh xạ role và tool message đúng cách.

Unit test có thể mock `ChatModel` hoặc thành phần tạo prompt để xác minh danh sách message mà không gọi mạng. Với nội dung do model sinh, tránh so sánh chuỗi tuyệt đối; hãy đánh giá các thuộc tính cần thiết và kiểm tra lỗi theo loại.

## Ghi nhớ

- Message là đơn vị nội dung có role; danh sách message theo thứ tự tạo nên ngữ cảnh hội thoại.
- `system` chứa chỉ dẫn nền, `user` chứa yêu cầu/dữ liệu đầu vào, `assistant` chứa nội dung do model tạo và `tool` chứa kết quả công cụ.
- Spring AI biểu diễn message bằng các kiểu như `SystemMessage`, `UserMessage`, `AssistantMessage` và `ToolResponseMessage`; `Prompt` có thể chứa danh sách `Message`.
- Hội thoại nhiều lượt cần lịch sử được lưu và gửi lại có chọn lọc; model không tự động nhớ các request trước.
- Tool call là yêu cầu do assistant tạo; ứng dụng thực thi sau khi kiểm tra quyền; tool message mang kết quả thực tế.
- Role và system prompt không phải cơ chế bảo mật. Ứng dụng chịu trách nhiệm phân quyền, bảo vệ lịch sử và xác thực dữ liệu trước khi sử dụng.
