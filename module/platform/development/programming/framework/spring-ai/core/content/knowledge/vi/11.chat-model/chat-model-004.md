# Đọc Generation và AssistantMessage từ kết quả

Khi gọi mô hình bằng Spring AI, kết quả không chỉ là một chuỗi văn bản. API chat trả về một cấu trúc phản hồi có thể chứa một hoặc nhiều phương án sinh, nội dung assistant, metadata của lần sinh và metadata tổng thể như usage. Hiểu cấu trúc này giúp ứng dụng đọc đúng câu trả lời, nhận biết tool call, theo dõi lý do kết thúc và quan sát việc sử dụng token.

Hai thành phần quan trọng là **Generation** và **AssistantMessage**. Generation đại diện cho một phương án được model sinh ra, bao gồm output cùng metadata của phương án đó. AssistantMessage là thông điệp do assistant tạo ra; nó có thể chứa văn bản, tool call hoặc nội dung khác mà provider hỗ trợ.

Bài học này hướng dẫn đọc ChatResponse từ ChatModel và ChatClient, phân biệt metadata ở từng cấp, xử lý nhiều generation, nhận diện tool call và kiểm tra phản hồi trong ứng dụng Spring Boot.

Sau bài học, bạn có thể:

- Phân biệt ChatResponse, Generation và AssistantMessage.
- Lấy danh sách generation và đọc output của một candidate.
- Đọc nội dung văn bản từ AssistantMessage.
- Phân biệt metadata cấp response với metadata cấp generation.
- Nhận biết phản hồi chứa tool call thay vì câu trả lời văn bản thông thường.
- Chọn API phù hợp giữa content() và chatResponse().
- Xử lý kết quả streaming và kiểm thử mà không phụ thuộc chuỗi đầu ra cố định.

## 1. Cấu trúc phản hồi của Spring AI

Khi gọi một ChatModel, ứng dụng thường nhận về một ChatResponse. Có thể hình dung cấu trúc tổng quát:

~~~text
ChatResponse
├── results: List<Generation>
│   ├── Generation 1
│   │   ├── output: AssistantMessage
│   │   └── metadata: metadata của candidate
│   └── Generation 2 (nếu model/provider trả về)
│       ├── output: AssistantMessage
│       └── metadata: metadata của candidate
└── metadata: metadata cấp response
    └── usage, model hoặc thông tin provider hỗ trợ
~~~

Các kiểu dữ liệu có vai trò riêng:

| Kiểu | Vai trò | Nội dung cần quan tâm |
|---|---|---|
| `ChatResponse` | Kết quả tổng thể của một lần gọi chat. | Danh sách generation và metadata cấp response. |
| `Generation` | Một phương án/candidate do model sinh ra. | Assistant output và metadata gắn với candidate đó. |
| `AssistantMessage` | Message do assistant tạo ra trong candidate. | Văn bản, tool call và metadata message nếu có. |
| `ChatResponseMetadata` | Metadata của toàn bộ response. | Usage, model hoặc dữ liệu provider trả về. |
| `ChatGenerationMetadata` | Metadata của một generation. | Finish reason và thông tin liên quan đến lần sinh. |

Một request thường chỉ trả về một generation. Tuy nhiên, một số model/provider có thể hỗ trợ nhiều candidate trong cùng response. Không nên giả định mọi provider đều hỗ trợ nhiều candidate hoặc mọi candidate đều có đủ metadata.

## 2. Đọc kết quả trực tiếp từ ChatModel

API cấp thấp nhận một Prompt và trả về ChatResponse:

~~~java
Prompt prompt = new Prompt(
    new UserMessage("Giải thích ChatModel trong Spring AI.")
);

ChatResponse response = chatModel.call(prompt);
~~~

Để lấy generation đầu tiên và đọc nội dung:

~~~java
List<Generation> generations = response.getResults();

if (generations.isEmpty()) {
    throw new IllegalStateException(
        "Model không trả về generation nào"
    );
}

Generation generation = generations.get(0);
AssistantMessage assistantMessage = generation.getOutput();
String text = assistantMessage.getText();
~~~

`getResults()` trả về danh sách candidate trong response. Ứng dụng nên kiểm tra danh sách rỗng trước khi truy cập phần tử đầu tiên. `Generation.getOutput()` trả về AssistantMessage; `AssistantMessage.getText()` lấy phần văn bản của message.

Một số ví dụ ngắn dùng `response.getResult()` để lấy candidate đầu tiên. Đây là cách tiện dụng khi ứng dụng chỉ cần một phương án; nếu cần kiểm soát danh sách hoặc xử lý response rỗng, hãy đọc `getResults()` và kiểm tra rõ ràng.

Không nên gọi `toString()` trên ChatResponse rồi dùng chuỗi đó làm câu trả lời. `toString()` phục vụ biểu diễn/debug object, không phải API lấy nội dung assistant.

## 3. Đọc kết quả qua ChatClient

ChatClient cung cấp API fluent cấp cao. Khi chỉ cần nội dung văn bản, có thể dùng `content()`:

~~~java
String answer = chatClient.prompt()
    .system("Bạn là trợ lý kỹ thuật Spring.")
    .user("Generation trong Spring AI là gì?")
    .call()
    .content();
~~~

`content()` phù hợp với trường hợp đơn giản chỉ cần phần text. Nếu cần Generation, AssistantMessage, usage hoặc finish reason, hãy lấy ChatResponse:

~~~java
ChatResponse response = chatClient.prompt()
    .system("Bạn là trợ lý kỹ thuật Spring.")
    .user("Generation trong Spring AI là gì?")
    .call()
    .chatResponse();

Generation generation = response.getResult();
if (generation == null) {
    throw new IllegalStateException("Không có generation");
}

AssistantMessage output = generation.getOutput();
String answer = output.getText();
~~~

`call().chatResponse()` giữ lại cấu trúc phản hồi đầy đủ hơn `call().content()`. Hãy chọn API theo nhu cầu: hiển thị một đoạn văn bản thì content thường đủ; quan sát metadata, kiểm tra tool call hoặc xử lý nhiều candidate thì cần ChatResponse.

## 4. Generation đại diện cho một candidate

Generation gắn một output assistant với metadata của lần sinh đó. Nếu model trả về nhiều candidate, mỗi Generation tương ứng với một phương án:

~~~java
ChatResponse response = chatModel.call(prompt);

for (int i = 0; i < response.getResults().size(); i++) {
    Generation candidate = response.getResults().get(i);
    AssistantMessage output = candidate.getOutput();

    System.out.printf(
        "Candidate %d: %s%n",
        i + 1,
        output.getText()
    );
}
~~~

Thứ tự trong danh sách là thứ tự provider trả về. Không mặc định candidate đầu tiên luôn có chất lượng cao nhất, cũng không xem chỉ số danh sách là điểm confidence. Nếu ứng dụng cần chọn một candidate theo tiêu chí nghiệp vụ, hãy xác định tiêu chí và đánh giá riêng.

Nhiều provider chỉ trả một candidate hoặc giới hạn cách yêu cầu số lượng candidate. Nếu cần nhiều phương án, hãy kiểm tra tính năng và tham số của provider/model cụ thể. Không giả định tham số `n` hoặc tùy chọn tương tự có cùng ý nghĩa và khả năng hỗ trợ ở mọi integration.

## 5. Đọc AssistantMessage

AssistantMessage biểu diễn message do assistant tạo ra. Phần thường được hiển thị cho người dùng là văn bản:

~~~java
AssistantMessage output = generation.getOutput();
String text = output.getText();
~~~

Tuy nhiên, không phải AssistantMessage nào cũng là câu trả lời cuối cùng dạng văn bản. Message có thể chứa:

- Văn bản assistant.
- Một hoặc nhiều tool call mà model yêu cầu ứng dụng thực thi.
- Metadata hoặc phần nội dung đa phương thức tùy model/provider.

Vì vậy, không nên chỉ kiểm tra `getText()` rồi giả định đó là toàn bộ ý nghĩa của message. Với luồng tool calling, ứng dụng cần đọc và xử lý tool call theo API Spring AI, xác thực tham số và quyền trước khi thực thi, sau đó gửi kết quả tool trở lại model theo đúng giao thức.

Ví dụ kiểm tra message có tool call:

~~~java
AssistantMessage assistant = generation.getOutput();

String text = assistant.getText();
var toolCalls = assistant.getToolCalls();

if (toolCalls != null && !toolCalls.isEmpty()) {
    // Chuyển các tool call sang luồng xử lý công cụ.
    // Xác thực tên tool, tham số và quyền trước khi thực thi.
} else if (text != null && !text.isBlank()) {
    // Xử lý phần văn bản assistant.
}
~~~

Kiểu dữ liệu cụ thể của tool call và cách truy cập có thể thay đổi theo phiên bản Spring AI. Hãy dùng kiểu và API được cung cấp trong phiên bản dependency của dự án. Đoạn code trên minh họa cách phân nhánh, không phải một bộ thực thi tool hoàn chỉnh.

## 6. Phân biệt metadata của response và generation

Spring AI cung cấp metadata ở hai cấp:

**Metadata cấp response** thuộc ChatResponse và mô tả toàn bộ lần gọi. Tùy provider, nó có thể chứa usage, model hoặc các thông tin phản hồi khác.

**Metadata cấp generation** thuộc từng Generation và mô tả candidate đó. Một thông tin thường hữu ích là finish reason — lý do model kết thúc lần sinh.

Ví dụ đọc metadata:

~~~java
ChatResponse response = chatModel.call(prompt);

ChatResponseMetadata responseMetadata = response.getMetadata();
Generation generation = response.getResult();

if (generation != null) {
    ChatGenerationMetadata generationMetadata =
        generation.getMetadata();

    if (generationMetadata != null) {
        String finishReason =
            generationMetadata.getFinishReason();
        log.debug("Generation finish reason: {}", finishReason);
    }
}

if (responseMetadata != null && responseMetadata.getUsage() != null) {
    Usage usage = responseMetadata.getUsage();
    log.info(
        "Token usage: prompt={}, completion={}, total={}",
        usage.getPromptTokens(),
        usage.getCompletionTokens(),
        usage.getTotalTokens()
    );
}
~~~

Các import và kiểu metadata được dùng trong ví dụ thuộc API Spring AI; nếu phiên bản dự án có thay đổi chữ ký hoặc tên kiểu, hãy đối chiếu dependency đang dùng. Provider có thể không trả về một số trường, vì vậy ứng dụng cần chấp nhận giá trị null hoặc thông tin usage không đầy đủ.

Finish reason có thể giúp phân biệt model dừng tự nhiên, chạm giới hạn token hoặc kết thúc do một điều kiện khác mà provider báo cáo. Giá trị và cách diễn giải cụ thể phụ thuộc integration. Không dùng một finish reason duy nhất làm bằng chứng rằng nội dung đã đầy đủ hoặc đúng sự thật.

## 7. Dùng metadata để quan sát request

Usage metadata hữu ích cho việc theo dõi chi phí và tối ưu prompt. Các trường thường gặp:

| Trường | Ý nghĩa |
|---|---|
| Prompt tokens | Token đầu vào mà provider tính cho request. |
| Completion/generation tokens | Token được model sinh ra. |
| Total tokens | Tổng token được báo cáo. |
| Finish reason | Lý do candidate kết thúc theo báo cáo của provider. |
| Model | Model được provider báo cáo, nếu có. |

Tên trường, độ sẵn có và cách tính có thể khác giữa provider. Có trường hợp provider không trả usage trong streaming hoặc chỉ trả metadata đầy đủ ở event cuối.

Không nên dùng usage do model tự viết trong nội dung text. Hãy đọc metadata có cấu trúc từ ChatResponse. Đồng thời, không log prompt hoặc AssistantMessage đầy đủ nếu chúng chứa dữ liệu cá nhân, thông tin khách hàng hay bí mật. Nên ghi request ID, model, usage, finish reason và các mã định danh đã được khử nhạy cảm.

## 8. Xử lý trường hợp không có text hoặc response bất thường

Một response hợp lệ không nhất thiết có phần text không rỗng. Ví dụ, model có thể trả về tool call; provider có thể trả candidate không có văn bản; hoặc response có metadata nhưng danh sách generation trống.

Ứng dụng nên kiểm tra theo từng lớp:

1. ChatResponse có tồn tại không?
2. Danh sách Generation có phần tử không?
3. Generation có AssistantMessage output không?
4. AssistantMessage có text, tool call hoặc nội dung khác cần xử lý không?
5. Metadata có trường cần thiết không, và provider có hỗ trợ trường đó không?
6. Finish reason có cho thấy output bị giới hạn hoặc kết thúc bất thường không?

Ví dụ một hàm lấy text có kiểm tra:

~~~java
public Optional<String> extractAssistantText(ChatResponse response) {
    if (response == null || response.getResults().isEmpty()) {
        return Optional.empty();
    }

    AssistantMessage output = response.getResults()
        .get(0)
        .getOutput();

    if (output == null || output.getText() == null
            || output.getText().isBlank()) {
        return Optional.empty();
    }

    return Optional.of(output.getText());
}
~~~

Hàm trên chỉ lấy văn bản của candidate đầu tiên. Nếu ứng dụng hỗ trợ tool calling hoặc nhiều candidate, cần mở rộng logic để xử lý những trường hợp đó thay vì coi `Optional.empty()` luôn là lỗi provider.

## 9. Generation trong streaming

Với streaming, model trả kết quả theo từng phần thay vì đợi toàn bộ câu trả lời. ChatClient có thể phát nội dung text:

~~~java
Flux<String> content = chatClient.prompt()
    .user("Giải thích cách hoạt động của ChatModel.")
    .stream()
    .content();
~~~

Nếu cần nhận ChatResponse theo từng event:

~~~java
Flux<ChatResponse> responses = chatClient.prompt()
    .user("Giải thích cách hoạt động của ChatModel.")
    .stream()
    .chatResponse();
~~~

Mỗi event có thể chứa một phần output. Không nên giả định mỗi event là một câu hoàn chỉnh hoặc đều có metadata đầy đủ. Khi cần lưu toàn bộ câu trả lời, ứng dụng có thể tích lũy các phần text theo thứ tự và xử lý trạng thái kết thúc của luồng.

Streaming cũng có thể kết thúc bằng lỗi sau khi đã phát một số chunk. Phần nội dung đã nhận được chưa chắc là câu trả lời hoàn chỉnh; giao diện cần thể hiện trạng thái phù hợp và backend nên phân biệt hoàn thành với lỗi giữa chừng.

## 10. Lỗi thường gặp khi đọc kết quả

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Gọi `getResults().get(0)` bị lỗi | Danh sách generation rỗng. | Kiểm tra danh sách trước khi truy cập. |
| Nội dung lấy ra rỗng | AssistantMessage chứa tool call hoặc output không phải text. | Kiểm tra tool calls và kiểu nội dung trước khi kết luận lỗi. |
| Chỉ thấy một candidate | Provider/model chỉ trả một generation hoặc cấu hình không yêu cầu nhiều candidate. | Kiểm tra tính năng của provider và tham số được hỗ trợ. |
| Usage bằng null hoặc thiếu trường | Provider không trả usage hoặc metadata không có ở event hiện tại. | Xem metadata có sẵn và không giả định mọi provider giống nhau. |
| Không hiểu finish reason | Giá trị do provider định nghĩa hoặc khác nhau giữa integration. | Ghi nhận giá trị thô và tra tài liệu provider đang dùng. |
| Streaming có nội dung nhưng không hoàn tất | Luồng bị ngắt hoặc lỗi sau một số chunk. | Theo dõi trạng thái hoàn tất và lỗi của Flux. |

## 11. Kiểm thử Generation và AssistantMessage

Nên kiểm thử riêng cấu trúc phản hồi và chất lượng ngôn ngữ.

Với unit test, có thể mock ChatModel hoặc tạo ChatResponse mẫu để xác minh:

- Ứng dụng xử lý danh sách generation rỗng.
- Ứng dụng đọc text từ AssistantMessage đúng cách.
- Ứng dụng không bỏ qua tool call khi text rỗng.
- Metadata thiếu không làm ứng dụng lỗi ngoài dự kiến.
- Nhiều candidate được duyệt theo đúng chính sách lựa chọn.
- Finish reason được ghi nhận và xử lý phù hợp.

Ví dụ kiểm tra output:

~~~java
AssistantMessage assistant = new AssistantMessage(
    "Spring AI cung cấp ChatModel để gọi mô hình chat."
);
Generation generation = new Generation(assistant);
ChatResponse response = new ChatResponse(List.of(generation));

assertThat(response.getResults()).hasSize(1);
assertThat(response.getResults().get(0).getOutput().getText())
    .contains("ChatModel");
~~~

Đoạn code tạo response mẫu mang tính minh họa; constructor và metadata builder có thể khác theo phiên bản Spring AI. Trong test của dự án, dùng constructor hoặc factory thực tế được cung cấp bởi dependency hiện tại.

Với integration test gọi provider thật, không nên yêu cầu output text phải bằng tuyệt đối một chuỗi cố định. Hãy kiểm tra thuộc tính có ý nghĩa như nội dung không rỗng, định dạng hợp lệ, tool call đúng schema, hoặc câu trả lời chứa các ý bắt buộc. Lưu model, prompt và cấu hình cùng kết quả để có thể điều tra khi hành vi thay đổi.

## 12. Bài tập thực hành

Tạo một service Spring Boot dùng ChatModel và ChatClient:

1. Gọi `ChatModel.call(Prompt)` và nhận ChatResponse.
2. Đọc danh sách Generation, kiểm tra response rỗng và lấy AssistantMessage.
3. Hiển thị text từ AssistantMessage khi có.
4. Đọc metadata cấp response và generation nếu provider cung cấp.
5. Ghi nhận usage và finish reason mà không log nội dung nhạy cảm.
6. Thử một cấu hình có tool calling và xác định cách nhận biết AssistantMessage chứa tool call.
7. Dùng ChatClient `chatResponse()` để so sánh với `content()`.
8. Thử streaming và phân biệt event trung gian với trạng thái hoàn thành.
9. Viết unit test cho response rỗng, text rỗng, metadata thiếu và nhiều candidate.

Sau bài tập, hãy lập bảng ghi rõ dữ liệu nào đến từ ChatResponse, Generation, AssistantMessage và provider metadata. Điều này giúp tránh nhầm nội dung trả lời với thông tin vận hành.

## 13. Những điểm cần nhớ

- ChatResponse là kết quả tổng thể và chứa danh sách Generation.
- Generation đại diện cho một candidate, gồm AssistantMessage output và metadata riêng.
- AssistantMessage chứa nội dung do assistant tạo; nó có thể là text hoặc tool call.
- `getResults()` cho phép duyệt các candidate; kiểm tra danh sách trước khi lấy phần tử.
- `ChatClient.call().content()` thuận tiện khi chỉ cần text; `chatResponse()` dùng khi cần cấu trúc đầy đủ.
- Metadata cấp response và generation có phạm vi khác nhau; trường thực tế phụ thuộc provider.
- Streaming phát kết quả từng phần; một chunk chưa chắc là câu trả lời hoàn chỉnh.
- Kiểm thử cấu trúc và metadata riêng với đánh giá chất lượng nội dung vì output không tất định.
