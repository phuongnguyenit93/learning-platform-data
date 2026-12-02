# Cấu trúc ChatResponse, danh sách Generation và kết quả chính

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao kết quả từ `ChatModel` là một `ChatResponse` thay vì chỉ là chuỗi văn bản.
- Nhận biết metadata ở cấp response và metadata ở cấp từng `Generation`.
- Đọc danh sách `Generation`, nội dung `AssistantMessage` và kết quả chính bằng `getResult()`.
- Phân biệt kết quả chính với toàn bộ các candidate được trả về.
- Xử lý response rỗng, tool call, finish reason và usage theo khả năng của provider.
- Viết service và kiểm thử dựa trên cấu trúc phản hồi thay vì giả định mọi lần gọi chỉ có một đoạn text.

## Vì sao cần hiểu cấu trúc `ChatResponse`?

Khi gọi một mô hình chat, ứng dụng thường quan tâm đến nội dung câu trả lời. Tuy nhiên, phản hồi còn có thể chứa nhiều candidate, thông tin model đã sử dụng, usage token, lý do kết thúc, metadata của từng generation hoặc dữ liệu phục vụ tool calling.

Nếu chỉ lấy một chuỗi văn bản ngay sau lời gọi, ứng dụng sẽ bỏ qua những thông tin có ích cho việc kiểm soát chất lượng, chi phí và vận hành. Ví dụ, câu trả lời có thể bị dừng do chạm giới hạn token; một response có thể có nhiều candidate; hoặc assistant có thể yêu cầu gọi tool thay vì trả lời trực tiếp cho người dùng.

Spring AI biểu diễn kết quả chat bằng `ChatResponse`. Đây là đối tượng phản hồi ở cấp cao, chứa danh sách các `Generation` và metadata chung của response. Mỗi `Generation` đại diện cho một kết quả được sinh ra, thường mang một `AssistantMessage` cùng metadata riêng.

## Cấu trúc tổng quát của ChatResponse

Có thể hình dung cấu trúc như sau:

```mermaid
flowchart TD
    A[ChatResponse] --> B[results: List<Generation>]
    A --> C[ChatResponseMetadata]
    B --> D[Generation 0]
    B --> E[Generation 1]
    B --> F[Generation n]
    D --> G[AssistantMessage output]
    D --> H[Generation metadata]
    E --> I[AssistantMessage output]
    E --> J[Generation metadata]
    C --> K[Model, ID, usage và metadata chung]
```

Các thành phần chính:

| Thành phần | Vai trò | Nội dung thường gặp |
|---|---|---|
| `ChatResponse` | Đại diện cho phản hồi của một lần gọi chat model. | Danh sách generation và metadata cấp response. |
| `getResults()` | Trả về danh sách các generation. | Một hoặc nhiều `Generation`, tùy request và provider. |
| `getResult()` | Truy cập generation đầu tiên như kết quả chính tiện dụng. | Một `Generation` hoặc không có kết quả nếu danh sách rỗng, tùy cách triển khai phiên bản. |
| `Generation` | Đại diện cho một kết quả được sinh. | `AssistantMessage` và metadata riêng của generation. |
| `getOutput()` | Lấy nội dung assistant của generation. | Text, tool call hoặc dữ liệu đầu ra khác mà API hỗ trợ. |
| `getMetadata()` | Lấy metadata. | Ở cấp response có thông tin model/usage; ở cấp generation có thể có finish reason hoặc metadata provider. |

Tên lớp và package thường dùng trong Spring AI:

- `org.springframework.ai.chat.model.ChatResponse`
- `org.springframework.ai.chat.model.Generation`
- `org.springframework.ai.chat.messages.AssistantMessage`
- `org.springframework.ai.chat.metadata.ChatResponseMetadata`
- `org.springframework.ai.chat.metadata.ChatGenerationMetadata`

API có thể thay đổi giữa các release. Khi triển khai, hãy đối chiếu package và accessor với phiên bản Spring AI mà dự án đang dùng.

## `ChatResponse`: lớp bao ngoài phản hồi

`ChatResponse` là kết quả trả về từ lời gọi `ChatModel`. Nó chứa danh sách generation cùng metadata chung do adapter/provider cung cấp.

Ví dụ gọi trực tiếp:

```java
Prompt prompt = new Prompt(
    new UserMessage("Giải thích ngắn gọn Spring Bean là gì.")
);

ChatResponse response = chatModel.call(prompt);
```

Đến đây, `response` chưa phải nội dung text. Muốn đọc câu trả lời, ứng dụng cần truy cập generation và output tương ứng. Muốn theo dõi model hoặc usage, ứng dụng đọc metadata ở cấp response.

Một response thành công cũng không bảo đảm có text để hiển thị. Model có thể trả tool call, response có thể không có generation, hoặc provider có thể trả nội dung không phù hợp với kỳ vọng của tác vụ. Vì vậy, cần kiểm tra cấu trúc trước khi sử dụng.

## `Generation`: một kết quả được sinh

`Generation` là một phần tử trong danh sách `ChatResponse.getResults()`. Mỗi generation thường chứa:

- **Output:** một `AssistantMessage` do model tạo ra.
- **Metadata:** thông tin gắn với lần sinh đó, chẳng hạn finish reason hoặc dữ liệu provider cung cấp.

Ví dụ đọc generation đầu tiên:

```java
Generation generation = response.getResult();
AssistantMessage output = generation.getOutput();
String answer = output.getText();
```

`getResult()` là accessor tiện dụng để lấy generation đầu tiên. Nếu ứng dụng cần duyệt tất cả candidate, hãy dùng `getResults()`.

Không nên coi `Generation` là một token hay một đoạn chunk của streaming. Một generation là một candidate/kết quả được sinh trong response đồng bộ. Chunk streaming là đơn vị dữ liệu đến theo thời gian trong một luồng, có vòng đời và API xử lý riêng.

## Kết quả chính và `getResult()`

Trong trường hợp thông thường chỉ có một generation, `getResult()` giúp lấy kết quả mà không cần truy cập danh sách bằng index:

```java
ChatResponse response = chatModel.call(prompt);

if (response.getResults().isEmpty()) {
    throw new IllegalStateException("Model không trả về generation nào");
}

Generation primaryGeneration = response.getResult();
AssistantMessage primaryOutput = primaryGeneration.getOutput();
String answer = primaryOutput.getText();
```

Ở đây, “kết quả chính” có nghĩa là generation đầu tiên theo thứ tự response và là kết quả mà API tiện dụng `getResult()` trả về. Không nên diễn giải nó thành “candidate tốt nhất” theo chất lượng hoặc độ đúng. Nếu provider trả nhiều candidate, thứ tự không tự chứng minh candidate đầu tiên là candidate phù hợp nhất với nghiệp vụ.

Khi ứng dụng chỉ cần nội dung văn bản, có thể lấy `getText()` sau khi đã kiểm tra output. Nếu response có tool call hoặc kiểu output khác, `getText()` có thể rỗng hoặc không chứa nội dung mà ứng dụng mong đợi. Hãy kiểm tra cả metadata/tool call khi use case có sử dụng công cụ.

## Danh sách nhiều Generation

Một số API/provider cho phép yêu cầu nhiều candidate trong một lần gọi, thường qua tùy chọn tương tự `n`. Khi được hỗ trợ và cấu hình phù hợp, `ChatResponse.getResults()` có thể chứa nhiều `Generation`.

```java
List<Generation> generations = response.getResults();

for (int i = 0; i < generations.size(); i++) {
    Generation generation = generations.get(i);
    AssistantMessage output = generation.getOutput();

    System.out.println("Candidate " + i + ": " + output.getText());
}
```

Danh sách có thể chứa một phần tử nếu provider/model không hỗ trợ nhiều candidate, hoặc request chỉ yêu cầu một kết quả. Không giả định tất cả adapter đều hỗ trợ `n` hay trả đúng số candidate được yêu cầu.

Nếu ứng dụng thực sự cần chọn một candidate trong nhiều kết quả, hãy xác định tiêu chí lựa chọn rõ ràng. Ví dụ, với output có cấu trúc, có thể parse từng candidate rồi kiểm tra schema, enum và các điều kiện nghiệp vụ. Nếu nhiều candidate đều hợp lệ, có thể chọn theo quy tắc do ứng dụng định nghĩa hoặc đưa cho người dùng lựa chọn.

Không chọn candidate chỉ dựa trên độ dài hoặc một đánh giá tự sinh không được kiểm chứng. Với tác vụ quan trọng, việc chọn candidate vẫn cần validation bằng dữ liệu và quy tắc có thẩm quyền.

## Output là `AssistantMessage`

`Generation.getOutput()` trả về message của assistant. Đối với câu trả lời văn bản, nội dung thường được đọc qua `getText()`:

```java
AssistantMessage assistantMessage = response.getResult().getOutput();
String text = assistantMessage.getText();
```

Tuy nhiên, assistant message có thể mang thêm thông tin như tool call hoặc metadata tùy API và provider. Vì vậy, không nên giả định mọi assistant message đều là một đoạn text hoàn chỉnh để hiển thị trực tiếp.

Với tool calling, model có thể trả về một yêu cầu gọi công cụ. Ứng dụng cần nhận diện tool call, kiểm tra quyền và tham số, thực thi callback hoặc service tương ứng, rồi gửi kết quả tool trở lại vòng hội thoại. Tool call là yêu cầu do assistant tạo, chưa phải kết quả thực thi.

Với structured output, nội dung assistant có thể chứa JSON hoặc cấu trúc mà converter chuyển sang kiểu Java. Sau khi chuyển đổi, ứng dụng vẫn phải kiểm tra dữ liệu. `AssistantMessage` chỉ là lớp biểu diễn output, không xác nhận rằng dữ liệu hợp lệ về mặt nghiệp vụ.

## Metadata ở cấp ChatResponse

`ChatResponse.getMetadata()` trả về metadata chung của response. Tùy provider và phiên bản adapter, metadata có thể chứa:

- ID của response hoặc request từ provider.
- Model thực tế được sử dụng.
- Thông tin usage như token đầu vào, token đầu ra và tổng token.
- Thông tin rate limit hoặc metadata khác nếu provider cung cấp.

Ví dụ đọc metadata:

```java
ChatResponseMetadata metadata = response.getMetadata();

String responseId = metadata.getId();
String modelName = metadata.getModel();
Usage usage = metadata.getUsage();
```

Các trường có thể vắng mặt hoặc không được provider hỗ trợ. Không nên giả định `usage` luôn có giá trị, nhất là với streaming hoặc adapter chưa ánh xạ đầy đủ metadata. Tên accessor của `Usage` cũng có thể khác giữa các phiên bản; hãy kiểm tra API release đang dùng trước khi ghi metric token.

Metadata hữu ích cho quan sát vận hành. Ví dụ, response ID giúp liên kết log ứng dụng với thông tin hỗ trợ từ provider; model name giúp xác định model thực tế; usage hỗ trợ ước lượng chi phí. Tránh log toàn bộ prompt hoặc dữ liệu người dùng chỉ để ghi nhận metadata.

## Metadata ở cấp Generation

Mỗi generation có thể có metadata riêng. Một thông tin quan trọng là finish reason: lý do model dừng sinh nội dung.

Ví dụ truy cập theo API metadata của phiên bản đang dùng:

```java
ChatGenerationMetadata generationMetadata =
    response.getResult().getMetadata();

String finishReason = generationMetadata.getFinishReason();
```

Các giá trị finish reason phụ thuộc provider. Những trường hợp thường gặp gồm:

| Ý nghĩa | Diễn giải |
|---|---|
| Hoàn tất bình thường | Model kết thúc câu trả lời theo điều kiện thông thường. |
| Chạm giới hạn | Đầu ra có thể bị cắt do giới hạn token hoặc giới hạn dịch vụ. |
| Yêu cầu gọi tool | Model kết thúc lượt để ứng dụng thực thi công cụ. |
| Bị lọc hoặc từ chối | Provider/model áp dụng chính sách an toàn hoặc bộ lọc nội dung. |
| Khác hoặc không rõ | Adapter không cung cấp lý do hoặc provider có mã riêng. |

Không nên so sánh finish reason bằng một tập chuỗi cố định rồi giả định mọi provider dùng cùng giá trị. Hãy ánh xạ mã provider thành trạng thái nội bộ nếu ứng dụng cần logic nhất quán giữa nhiều model.

Nếu finish reason cho biết đầu ra bị giới hạn, ứng dụng có thể thông báo kết quả chưa đầy đủ hoặc đề nghị chia nhỏ tác vụ. Không nên âm thầm sử dụng một bản tóm tắt bị cắt như thể đã hoàn thành.

## Đọc nội dung và metadata một cách an toàn

Một service có thể tách việc lấy text khỏi việc kiểm tra response:

```java
public String extractPrimaryText(ChatResponse response) {
    if (response == null || response.getResults().isEmpty()) {
        throw new AiEmptyResponseException("Model không trả về kết quả");
    }

    Generation generation = response.getResult();
    if (generation == null || generation.getOutput() == null) {
        throw new AiEmptyResponseException("Generation không có assistant output");
    }

    String text = generation.getOutput().getText();
    if (text == null || text.isBlank()) {
        throw new AiEmptyResponseException("Model không trả về nội dung văn bản");
    }

    return text;
}
```

`AiEmptyResponseException` là exception do ứng dụng định nghĩa. Đoạn code minh họa cách kiểm tra null/rỗng trước khi dùng text. Với tác vụ hỗ trợ tool calling hoặc multimodal, không nên coi output không có text là lỗi ngay lập tức; hãy phân loại output theo loại nội dung mà use case mong đợi.

Lời gọi provider cũng có thể thất bại bằng exception do timeout, lỗi xác thực, rate limit hoặc lỗi mạng. Những lỗi này thường được xử lý ở tầng service/resilience; không phải tất cả đều được biểu diễn thành một `ChatResponse` có trạng thái lỗi.

## Dùng ChatClient khi cần ChatResponse đầy đủ

`ChatClient` có thể trả nội dung đơn giản bằng `.content()`. Khi cần metadata hoặc toàn bộ danh sách generation, dùng `.chatResponse()`:

```java
ChatResponse response = chatClient.prompt()
    .user("Nêu ba điểm cần chú ý khi dùng Spring Bean.")
    .call()
    .chatResponse();

if (response.getResults().isEmpty()) {
    throw new AiEmptyResponseException("Không có generation");
}

String answer = response.getResult().getOutput().getText();
String model = response.getMetadata().getModel();
```

`.content()` thuận tiện khi chỉ cần nội dung chính. `.chatResponse()` phù hợp khi service cần usage, model, response ID, finish reason hoặc nhiều candidate. Chọn API theo dữ liệu mà tầng nghiệp vụ thực sự cần.

## Sự khác nhau giữa response đồng bộ và streaming

`ChatResponse` thường được xử lý sau khi lời gọi đồng bộ hoàn tất. Với streaming, ứng dụng nhận các phần kết quả theo thời gian qua luồng reactive, ví dụ `Flux` từ `ChatClient.stream()` hoặc `ChatModel.stream()`.

Không nên nhầm danh sách `Generation` trong một response hoàn chỉnh với danh sách chunk của một stream. Một chunk có thể chỉ chứa một phần nội dung; metadata và usage có thể chỉ xuất hiện ở event cuối hoặc không được provider hỗ trợ. Nếu cần tổng hợp thành response cuối, phải dùng cơ chế streaming phù hợp với phiên bản Spring AI.

## Kiểm thử ChatResponse

Unit test có thể tạo hoặc mock `ChatResponse` với các generation mẫu để kiểm tra cách service xử lý:

- Response có một generation với text hợp lệ.
- Response có nhiều generation và service chọn đúng candidate theo chính sách.
- Response không có generation.
- Generation không có output hoặc text rỗng.
- Output chứa tool call thay vì câu trả lời văn bản.
- Metadata không có usage hoặc model ID.
- Finish reason cho biết nội dung bị giới hạn hoặc model yêu cầu gọi tool.
- Provider ném exception do timeout, rate limit hoặc lỗi xác thực.

Ví dụ kiểm thử không nên so sánh nguyên văn câu trả lời do model sinh trong integration test. Thay vào đó, kiểm tra cấu trúc response, trạng thái finish, trường bắt buộc và tiêu chí nghiệp vụ. Với unit test, dùng fixture response cố định để kiểm tra logic xử lý của ứng dụng.

Khi cần xác minh metadata thực tế, chạy integration test riêng với provider/model đang triển khai. Metadata có thể khác nhau theo adapter, nên fixture của một provider không đại diện cho tất cả provider.

## Quan sát và xử lý lỗi trong môi trường thật

Các trường metadata có thể hỗ trợ ghi nhận:

- Provider và model thực tế.
- Response ID hoặc request ID.
- Token usage và chi phí ước tính nếu có đủ dữ liệu.
- Finish reason và số lượng generation.
- Thời gian xử lý, loại lỗi và số lần retry.

Kết hợp các trường này với request ID nội bộ để theo dõi một lời gọi qua controller, service và provider. Không ghi API key, header xác thực hoặc toàn bộ dữ liệu nhạy cảm vào log.

Nếu response không có generation, ứng dụng cần xử lý theo use case: thử lại có giới hạn khi lỗi có thể tạm thời, chuyển review khi dữ liệu không đủ hoặc trả lỗi phù hợp. Nếu provider trả lỗi kỹ thuật bằng exception, hãy phân loại lỗi trước khi quyết định retry. Không retry vô hạn và không chuyển lỗi nội bộ nguyên văn cho người dùng.

## Ghi nhớ

- `ChatResponse` là đối tượng phản hồi gồm danh sách `Generation` và metadata chung.
- `Generation` chứa `AssistantMessage` output cùng metadata riêng của kết quả được sinh.
- `getResults()` trả danh sách candidate; `getResult()` là cách tiện dụng để lấy generation đầu tiên.
- Kết quả chính không đồng nghĩa candidate tốt nhất; nếu có nhiều candidate, ứng dụng cần tiêu chí chọn rõ ràng.
- `AssistantMessage.getText()` lấy nội dung văn bản khi output thực sự là text; tool call và output khác cần được xử lý theo loại.
- Metadata cấp response có thể chứa model, ID và usage; metadata cấp generation có thể chứa finish reason.
- Kiểm tra response rỗng, output rỗng, metadata vắng mặt và exception provider trước khi dùng kết quả trong nghiệp vụ.
