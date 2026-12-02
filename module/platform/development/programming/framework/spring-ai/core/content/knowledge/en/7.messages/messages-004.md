# AssistantMessage và kết quả do mô hình tạo ra

Trong Spring AI, `AssistantMessage` biểu diễn một message có vai trò assistant trong hội thoại. Đối tượng này có thể là câu trả lời đã được mô hình tạo ra ở lượt trước và được đưa lại vào lịch sử, hoặc là nội dung assistant vừa được tạo trong response hiện tại. Khi gọi model, `AssistantMessage` thường xuất hiện bên trong `Generation`, còn `Generation` nằm trong `ChatResponse`.

Phân biệt các lớp dữ liệu này giúp ứng dụng đọc đúng kết quả, lưu lịch sử hội thoại đúng vai trò, xử lý trường hợp mô hình yêu cầu gọi tool và tránh coi mọi response là một chuỗi văn bản đơn giản. Trong Spring AI Core, đây là phần quan trọng của luồng `Prompt` → `ChatModel` → `ChatResponse`.

## 1. AssistantMessage là gì?

Một cuộc hội thoại với mô hình chat được tạo từ nhiều message. Mỗi message mang một vai trò cho biết nội dung đến từ đâu và được dùng như thế nào trong ngữ cảnh:

| Kiểu message | Vai trò trong hội thoại |
| --- | --- |
| `SystemMessage` | Đặt nhiệm vụ, nguyên tắc và giới hạn chung cho assistant |
| `UserMessage` | Chứa câu hỏi hoặc dữ liệu đầu vào từ người dùng hay ứng dụng |
| `AssistantMessage` | Chứa nội dung assistant đã nói hoặc kết quả assistant vừa sinh |
| `ToolResponseMessage` | Chứa kết quả trả về từ công cụ sau một lần gọi tool |

Ở API message parts mới, kết quả tool cũng có thể được biểu diễn bằng `ToolResultPart` trong danh sách part của message. Khi làm việc với phiên bản hoặc provider cụ thể, hãy dùng kiểu dữ liệu mà integration đó trả về và giữ nguyên quan hệ giữa tool call với kết quả tương ứng.

`AssistantMessage` biểu diễn vai trò assistant, không phải một loại model riêng và cũng không phải toàn bộ response của provider. Nó là một phần tử trong danh sách message được dùng để tạo prompt hoặc được trả về trong một generation.

Trong Spring AI 2.1, nội dung message được biểu diễn bằng danh sách có thứ tự các `MessagePart`. Với `AssistantMessage`, các part có thể là `TextPart`, `ReasoningPart`, `ToolCallPart`, `ToolResultPart`, `MediaPart` hoặc `UnknownPart`. Các accessor quen thuộc như `getText()`, `getToolCalls()` và `getReasoning()` là những cách xem các loại part tương ứng. Ở các phiên bản cũ hơn, cấu trúc message có thể đơn giản hơn; hãy kiểm tra tài liệu theo dependency của dự án.

Ví dụ tạo một message assistant:

```java
AssistantMessage previousAnswer = new AssistantMessage(
    "Dependency injection giúp Spring quản lý và cung cấp dependency cho bean."
);
```

Message này có thể được đưa vào lịch sử để model hiểu nội dung assistant đã trả lời ở lượt trước. Trong một lượt gọi mới, model có thể tạo ra một `AssistantMessage` khác. Hai đối tượng có cùng vai trò nhưng thuộc hai thời điểm khác nhau của cuộc hội thoại.

## 2. Đặt AssistantMessage trong lịch sử hội thoại

Để mô hình hiểu ngữ cảnh nhiều lượt, ứng dụng gửi các message trước đó cùng câu hỏi hiện tại. Message cần được giữ đúng thứ tự và vai trò.

```java
List<Message> conversation = List.of(
    new SystemMessage("Bạn là trợ lý Java. Trả lời bằng tiếng Việt."),
    new UserMessage("Dependency injection là gì?"),
    new AssistantMessage(
        "Dependency injection là cách cung cấp dependency từ bên ngoài vào một đối tượng."
    ),
    new UserMessage("Spring hỗ trợ cơ chế này như thế nào?")
);

Prompt prompt = new Prompt(conversation);
ChatResponse response = chatModel.call(prompt);
```

Trong prompt trên:

1. `SystemMessage` đặt vai trò và quy tắc cho assistant.
2. `UserMessage` đầu tiên là câu hỏi trước đó.
3. `AssistantMessage` là câu trả lời đã có trong lịch sử.
4. `UserMessage` cuối cùng là yêu cầu hiện tại cần model xử lý.

Model có thể dựa vào câu hỏi và câu trả lời trước để hiểu đại từ, thông tin đã trao đổi hoặc yêu cầu tiếp nối. Nếu bỏ message assistant trước đó, model có thể không biết câu trả lời cũ mà người dùng đang nhắc đến.

Ứng dụng phải tự quản lý lịch sử theo conversation hoặc session. Cần giới hạn số message và tổng token, rút gọn hoặc tóm tắt lịch sử khi cần, đồng thời bảo đảm không trộn message của các người dùng khác nhau. Không nhận một danh sách message có vai trò tùy ý từ client rồi đưa thẳng vào model; server cần xác định nguồn và quyền của từng phần lịch sử.

## 3. Quan hệ giữa AssistantMessage, Generation và ChatResponse

Khi model trả lời, Spring AI biểu diễn kết quả qua các lớp lồng nhau:

```mermaid
flowchart TD
    A[ChatModel.call Prompt] --> B[ChatResponse]
    B --> C[Danh sách Generation]
    C --> D[Generation]
    D --> E[AssistantMessage output]
    E --> F[Văn bản assistant]
    E --> G[Tool calls nếu có]
    D --> H[Generation metadata]
    B --> I[Response metadata]
```

Các thành phần có vai trò riêng:

- **`AssistantMessage`:** nội dung assistant sinh ra. Trong API message parts, nó có thể chứa nhiều phần theo thứ tự như văn bản, reasoning do provider cung cấp, tool call, media hoặc dữ liệu đặc thù.
- **`Generation`:** đại diện cho một phương án đầu ra được model sinh, gồm output message và metadata của phương án đó.
- **`ChatResponse`:** bao bọc danh sách generation cùng metadata ở cấp response, chẳng hạn thông tin usage hoặc dữ liệu do provider cung cấp.

Ví dụ đọc kết quả thông dụng:

```java
ChatResponse response = chatModel.call(prompt);

Generation generation = response.getResult();
AssistantMessage assistantMessage = generation.getOutput();
String answer = assistantMessage.getText();
```

`getResult()` là cách lấy generation đại diện đầu tiên khi ứng dụng chỉ cần một kết quả. Nếu cần xem tất cả phương án, hãy đọc danh sách kết quả của `ChatResponse`:

```java
for (Generation candidate : response.getResults()) {
    AssistantMessage output = candidate.getOutput();
    System.out.println(output.getText());
}
```

Số lượng generation thực tế phụ thuộc cấu hình và khả năng của provider. Nhiều API mặc định chỉ trả một phương án. Không giả định mọi provider đều hỗ trợ sinh nhiều candidate hoặc trả cùng loại metadata.

## 4. Đọc AssistantMessage từ ChatClient

Nếu ứng dụng sử dụng `ChatClient`, có thể yêu cầu trả về `ChatResponse` thay vì chỉ lấy chuỗi văn bản:

```java
ChatResponse response = chatClient.prompt()
    .user("Giải thích sự khác nhau giữa List và Set trong Java.")
    .call()
    .chatResponse();

AssistantMessage assistantMessage = response.getResult().getOutput();
String answer = assistantMessage.getText();
```

Khi chỉ cần văn bản, `.content()` là cách gọi ngắn gọn:

```java
String answer = chatClient.prompt()
    .user("Nêu ba đặc điểm của Spring Boot.")
    .call()
    .content();
```

Hai cách tiếp cận phục vụ hai nhu cầu khác nhau. `.content()` tiện khi chỉ cần phần văn bản. `.chatResponse()` cho phép kiểm tra `AssistantMessage`, generation và metadata trước khi ánh xạ sang domain hoặc lưu trữ.

Khi đọc kết quả, không nên giả định mọi response đều có text khác rỗng. Model có thể trả về tool call, refusal, nội dung bị giới hạn hoặc một kết quả đặc biệt theo provider. Ứng dụng cần kiểm tra response và output trước khi xử lý tiếp.

## 5. AssistantMessage có thể chứa tool call

Một phản hồi assistant không phải lúc nào cũng là câu văn dành cho người dùng. Khi tool calling được bật và model quyết định cần công cụ, `AssistantMessage` có thể chứa yêu cầu gọi một hoặc nhiều tool. Trong cấu trúc message parts, yêu cầu này được biểu diễn bằng `ToolCallPart`, còn `getToolCalls()` cung cấp các tool call hoàn chỉnh.

Ví dụ về mặt ý nghĩa:

```text
UserMessage:
  "Kiểm tra trạng thái đơn hàng ORD-1024"

AssistantMessage:
  tool call: getOrderStatus({"orderId":"ORD-1024"})

ToolResponseMessage:
  kết quả: {"status":"SHIPPED"}

AssistantMessage:
  "Đơn hàng ORD-1024 đang được vận chuyển."
```

Điểm quan trọng là tool call vẫn do assistant tạo ra. Nó thể hiện ý định yêu cầu công cụ thực hiện một thao tác. Kết quả công cụ được biểu diễn bằng `ToolResponseMessage` hoặc `ToolResultPart` tùy cấu trúc API và provider. Sau khi nhận kết quả tool, model có thể tiếp tục sinh một `AssistantMessage` để diễn giải kết quả cho người dùng.

Ví dụ đọc các tool call đã hoàn chỉnh:

```java
AssistantMessage assistantMessage = response.getResult().getOutput();

for (AssistantMessage.ToolCall toolCall : assistantMessage.getToolCalls()) {
    System.out.println("Tool: " + toolCall.name());
    System.out.println("Arguments: " + toolCall.arguments());
}
```

Ứng dụng cần phân biệt tool call hoàn chỉnh với dữ liệu delta trong streaming. Một phần `ToolCallPart` đang được phát dần chưa phải lời gọi có thể thực thi.

Trong Spring AI, `AssistantMessage` có thể mang danh sách tool call bên cạnh văn bản. Vì vậy, khi ứng dụng xử lý response ở mức thấp, hãy kiểm tra cả nội dung và tool call. Một response không có text chưa chắc là thất bại nếu nó đang yêu cầu gọi tool.

Không thực thi tên tool hoặc tham số do model đề xuất mà không kiểm tra. Server phải xác định tool có được phép dùng trong tác vụ hay không, xác thực danh tính người dùng, kiểm tra quyền trên tài nguyên, validate tham số và giới hạn side effect. Với thao tác như thanh toán, xóa dữ liệu hoặc gửi thông tin ra ngoài, cần bước xác nhận phù hợp.

## 6. Văn bản assistant và metadata

`AssistantMessage` cung cấp phần nội dung assistant. `Generation` và `ChatResponse` cung cấp thêm ngữ cảnh về cách kết quả được sinh hoặc thông tin mà provider trả về.

Tùy integration, metadata có thể chứa:

- Model hoặc thông tin định danh lượt sinh.
- Finish reason cho biết vì sao lượt sinh kết thúc.
- Usage như số token đầu vào và đầu ra.
- Thông tin bổ sung riêng của provider.

Metadata hữu ích cho quan sát chi phí, chẩn đoán lỗi, phát hiện trường hợp bị giới hạn token và so sánh hành vi giữa các model. Tuy nhiên, tên trường và mức độ đầy đủ có thể khác nhau. Không viết logic nghiệp vụ phụ thuộc vào một metadata riêng nếu chưa có adapter chuẩn hóa.

Ví dụ lấy generation và kiểm tra output trước khi dùng:

```java
ChatResponse response = chatModel.call(prompt);

if (response == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Model không trả về generation.");
}

Generation generation = response.getResult();
AssistantMessage output = generation.getOutput();

if (output == null) {
    throw new IllegalStateException("Generation không có assistant output.");
}

String text = output.getText();
if (text == null || text.isBlank()) {
    // Kiểm tra tool calls, refusal hoặc trạng thái đặc biệt trước khi kết luận lỗi.
}
```

Đây là khung kiểm tra minh họa. Ứng dụng nên thay phần xử lý trạng thái đặc biệt bằng logic cụ thể cho provider và nghiệp vụ. Không ghi toàn bộ response hoặc prompt vào log nếu chúng chứa dữ liệu riêng tư.

## 7. Lưu và khôi phục lịch sử assistant

Một hệ thống chat thường lưu message để khôi phục hội thoại khi người dùng quay lại. Có thể lưu mỗi message với các thuộc tính như:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Conversation ID | Định danh cuộc hội thoại |
| Message ID | Định danh message |
| Role | System, user, assistant hoặc tool |
| Content | Nội dung văn bản hoặc dữ liệu đã chuẩn hóa |
| Created at | Thời điểm message được tạo |
| Model/provider | Nguồn tạo response, nếu cần audit |
| Metadata | Thông tin bổ sung đã được chọn lọc và chuẩn hóa |

Khi ghi nhận kết quả model, lưu `AssistantMessage` với role assistant và giữ thứ tự tương ứng trong conversation. Khi khôi phục prompt, tái tạo các message theo đúng vai trò. Với tool calling, cần giữ liên kết giữa assistant tool call và kết quả tool tương ứng; không biến kết quả tool thành message assistant vì sẽ làm sai ngữ nghĩa hội thoại.

Không nhất thiết phải lưu toàn bộ metadata thô của provider. Hãy chọn trường phục vụ audit, chi phí và điều tra lỗi, đồng thời áp dụng thời hạn lưu trữ và quyền truy cập. Nếu nội dung assistant có thể chứa dữ liệu nhạy cảm, cần bảo vệ dữ liệu ở tầng lưu trữ như các dữ liệu nghiệp vụ khác.

## 8. AssistantMessage trong streaming

Khi gọi model theo streaming, kết quả được phát ra thành nhiều phần. Ở mức `StreamingChatModel`, ứng dụng thường nhận `Flux<ChatResponse>`; ở `ChatClient`, có thể chọn nhận nội dung hoặc response theo luồng.

Ví dụ:

```java
Flux<ChatResponse> stream = chatModel.stream(prompt);

return stream.map(response -> {
    Generation generation = response.getResult();
    AssistantMessage output = generation.getOutput();
    return output.getText();
});
```

Trong streaming, không phải mọi chunk đều có đầy đủ metadata hoặc cấu trúc như response cuối cùng. Một số chunk có thể mang nội dung rỗng nhưng chứa thông tin điều khiển hoặc metadata. Cần kiểm tra null và xử lý theo giao thức của provider trước khi chuyển tiếp. Từ Spring AI 2.1, chunk có thể mang các `MessagePart` được đánh dấu chỉ số và trạng thái partial; `MessageAggregator` được `ChatClient` và advisors sử dụng để ghép các phần thành message hoàn chỉnh.

Không lưu từng chunk thành một message assistant độc lập nếu ứng dụng muốn khôi phục một câu trả lời hoàn chỉnh. Thông thường, ứng dụng phát chunk cho giao diện trong khi sinh, rồi tổng hợp hoặc lưu nội dung hoàn chỉnh khi luồng kết thúc thành công. Nếu luồng bị hủy hoặc lỗi giữa chừng, cần ghi nhận trạng thái chưa hoàn tất.

Tool call qua streaming có thể được chia thành nhiều phần. Một `ToolCallPart` partial chỉ là delta của tên hoặc arguments, không phải tool call hoàn chỉnh; `getToolCalls()` bỏ qua phần partial này. Không thực thi tool khi mới nhận một mảnh tên hoặc tham số. Chỉ xử lý khi model phát ra tool call hoàn chỉnh và ứng dụng đã kiểm tra tính hợp lệ, quyền truy cập.

## 9. Kiểm tra và sử dụng đầu ra assistant an toàn

Nội dung trong `AssistantMessage` do model sinh ra nên được xem là dữ liệu bên ngoài cần xác thực. Vai trò assistant không bảo đảm câu trả lời đúng, an toàn hoặc tuân thủ quy tắc nghiệp vụ.

Trước khi sử dụng đầu ra:

1. Kiểm tra response có generation và output hợp lệ.
2. Kiểm tra trạng thái kết thúc, refusal hoặc giới hạn nếu provider cung cấp metadata.
3. Nếu cần DTO, parse và validate schema, trường bắt buộc, miền giá trị và quan hệ giữa các trường.
4. Nếu có tool call, xác thực tool, quyền, tham số và side effect ở server.
5. Escape nội dung khi hiển thị trong HTML và kiểm tra URL hoặc dữ liệu có thể gây hành động.
6. Chỉ lưu metadata cần thiết và bảo vệ nội dung hội thoại theo chính sách dữ liệu.

Không dùng nội dung assistant để cấp quyền truy cập, xác nhận thanh toán hoặc thay đổi dữ liệu nhạy cảm nếu không có bước xác thực độc lập. Với câu trả lời quan trọng, có thể yêu cầu nguồn tham chiếu, kiểm tra bằng dữ liệu hệ thống hoặc chuyển người vận hành xem xét.

## 10. Kiểm thử AssistantMessage và kết quả model

Unit test nên tập trung vào cấu trúc message và cách service xử lý response. Có thể tạo message giả lập mà không cần gọi model thật:

```java
AssistantMessage assistantMessage = new AssistantMessage(
    "Spring quản lý bean thông qua ApplicationContext."
);

Generation generation = new Generation(assistantMessage);
ChatResponse response = new ChatResponse(List.of(generation));
```

Ví dụ này minh họa việc dựng response cho test; constructor và kiểu metadata có thể thay đổi theo phiên bản Spring AI. Service có thể được kiểm tra với các trường hợp:

- Response có một generation và assistant text hợp lệ.
- Response có nhiều generation và ứng dụng chọn candidate theo chính sách.
- Response rỗng hoặc output không có nội dung.
- Assistant message có tool call nhưng không có văn bản.
- Provider trả refusal hoặc finish reason đặc biệt.
- Streaming kết thúc bình thường, bị hủy hoặc phát sinh lỗi sau một số chunk.
- Lịch sử hội thoại khôi phục đúng vai trò và thứ tự.

Không nên assert một câu trả lời AI tự do phải khớp chính xác từng ký tự trong unit test. Hãy kiểm tra việc truyền message, trạng thái, schema và quy tắc nghiệp vụ. Chất lượng câu trả lời nên được đánh giá riêng bằng tập dữ liệu đại diện và rubric.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| `AssistantMessage` chính là toàn bộ `ChatResponse` | Nó là output message nằm trong một `Generation` của response |
| Mọi `AssistantMessage` đều do model vừa sinh | Message cũng có thể là lịch sử assistant được ứng dụng đưa vào prompt |
| Assistant message luôn có văn bản | Nó có thể chứa tool call hoặc trạng thái đầu ra khác |
| Tool call là kết quả tool | Tool call là yêu cầu do assistant tạo; kết quả được biểu diễn bằng tool response |
| `getResult()` chứa mọi candidate | Nó lấy generation đại diện; dùng danh sách results khi cần nhiều candidate |
| Nội dung assistant luôn đúng | Đầu ra cần validate và kiểm tra theo quy tắc nghiệp vụ |
| Một chunk streaming là câu trả lời hoàn chỉnh | Chunk là phần dữ liệu trong quá trình sinh, có thể chưa hoàn chỉnh |

## 12. Tóm tắt luồng dữ liệu

```mermaid
sequenceDiagram
    participant A as Application
    participant M as ChatModel
    participant L as Model provider
    A->>M: Prompt(System, User, Assistant history)
    M->>L: Chat request
    L-->>M: Generated assistant output
    M-->>A: ChatResponse
    Note over A: ChatResponse chứa Generation
    Note over A: Generation chứa AssistantMessage và metadata
    A->>A: Validate, lưu lịch sử hoặc xử lý tool call
```

Luồng dữ liệu cốt lõi là: ứng dụng xây dựng `Prompt` từ các message có vai trò rõ ràng; model tạo output assistant; Spring AI đặt output vào `Generation`; `ChatResponse` bao bọc các generation và metadata. Ứng dụng đọc `AssistantMessage`, xác thực nội dung và quyết định cách lưu hoặc sử dụng kết quả.

## 13. Tài liệu tham khảo

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): abstraction `ChatModel`, `Prompt`, `ChatResponse` và generation.
- [Spring AI Reference — Prompt API](https://docs.spring.io/spring-ai/reference/api/prompt.html): các kiểu message và cách tổ chức prompt.
- [Spring AI Reference — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): lấy nội dung, `ChatResponse` và sử dụng `ChatClient`.
- [Spring AI Reference — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): luồng assistant yêu cầu tool và xử lý kết quả công cụ.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi của message parts và streaming trong các phiên bản mới.

Tên package, constructor và một số accessor có thể thay đổi giữa các phiên bản Spring AI. Khi triển khai, hãy đối chiếu Javadoc và tài liệu của phiên bản dependency đang dùng.
