# Bảo toàn metadata cần thiết cho chẩn đoán và tính chi phí

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot tích hợp mô hình AI qua các API như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`. Khi một lần gọi mô hình hoàn tất, ứng dụng thường quan tâm đến phần nội dung để trả lời người dùng. Tuy nhiên, `ChatResponse` còn mang metadata như mã phản hồi, tên model, mức sử dụng token và thông tin kết thúc generation nếu provider cung cấp.

Metadata giúp đội phát triển trả lời những câu hỏi vận hành quan trọng: request nào đã gọi provider, model nào xử lý, mất bao lâu, đã dùng bao nhiêu token, vì sao generation kết thúc và chi phí ước tính là bao nhiêu. Nếu chuyển `ChatResponse` thành một chuỗi quá sớm rồi loại bỏ metadata, ứng dụng sẽ mất nhiều dữ kiện hữu ích cho chẩn đoán, tối ưu ngân sách và theo dõi chất lượng.

Sau bài học, người học có thể:

- Phân biệt nội dung phản hồi với metadata cấp response và cấp generation.
- Giữ `ChatResponse` đủ lâu để trích xuất dữ liệu vận hành cần thiết.
- Ghi nhận token usage, model, response ID, finish reason và thời gian xử lý.
- Ước tính chi phí theo bảng giá của provider mà không nhầm số token với số tiền thực tế.
- Thiết kế log, metric và trace có correlation ID, bảo vệ dữ liệu nhạy cảm.
- Xử lý trường hợp metadata thiếu, streaming, retry và nhiều vòng tool calling.

## 1. Vì sao cần bảo toàn metadata?

Một câu trả lời như `"Đơn hàng đang được vận chuyển"` không cho biết request đã sử dụng model nào, có bị giới hạn token hay không, hoặc đã tiêu tốn bao nhiêu tài nguyên. Nếu chỉ lưu chuỗi đó, đội vận hành khó phân tích các vấn đề như:

- Một model mới có làm tăng token đầu ra hoặc độ trễ không?
- Một tính năng đang tiêu thụ bao nhiêu token đầu vào và đầu ra?
- Vì sao một số phản hồi bị cắt giữa câu hoặc JSON không hoàn chỉnh?
- Request nào gặp lỗi, retry bao nhiêu lần và lần gọi provider nào phát sinh chi phí?
- Chi phí theo người dùng, tính năng hoặc môi trường đang thay đổi như thế nào?

Metadata không tự chứng minh nội dung AI là đúng. Nó cung cấp thông tin về quá trình gọi và cách provider báo cáo kết quả. Để đánh giá chất lượng, ứng dụng vẫn cần validator, nguồn dữ liệu có thẩm quyền và bộ kiểm thử/evaluation.

## 2. Phân biệt response, generation và nội dung assistant

Spring AI biểu diễn phản hồi chat theo nhiều lớp:

| Thành phần | Chứa thông tin gì? | Ví dụ |
|---|---|---|
| `ChatResponse` | Phản hồi tổng thể của một lần gọi, gồm danh sách generation và metadata cấp response. | Response ID, model, usage token nếu provider cung cấp. |
| `Generation` | Một phương án kết quả được tạo ra. | Nội dung assistant và metadata của lần sinh đó. |
| `AssistantMessage` | Nội dung message do assistant tạo. | Văn bản trả lời hoặc thông tin tool call. |
| `ChatResponseMetadata` | Metadata tổng thể gắn với response. | ID, model, usage và dữ liệu provider hỗ trợ. |
| `ChatGenerationMetadata` | Metadata gắn với một generation. | Finish reason hoặc thông tin kết thúc riêng của generation. |

Một `ChatResponse` có thể chứa một hoặc nhiều `Generation`. Metadata cấp response thường phù hợp để ghi nhận usage tổng thể của lần gọi; metadata generation giúp hiểu từng phương án đã kết thúc như thế nào. Không nên nhầm metadata của generation với nội dung assistant, hoặc giả định mọi trường đều có ở mọi provider.

```mermaid
flowchart TD
    A[ChatModel.call Prompt] --> B[ChatResponse]
    B --> C[ChatResponseMetadata]
    C --> D[Response ID / Model / Usage]
    B --> E[Generation list]
    E --> F[Generation 1..N]
    F --> G[AssistantMessage]
    F --> H[ChatGenerationMetadata]
    H --> I[Finish reason / provider details]
```

## 3. Không làm mất metadata khi đọc kết quả

Với `ChatClient`, lời gọi `.content()` thuận tiện khi tầng nghiệp vụ chỉ cần văn bản:

```java
String answer = chatClient.prompt()
    .user(question)
    .call()
    .content();
```

Nhưng nếu ứng dụng cần usage, response ID, model hoặc finish reason, hãy lấy `ChatResponse`:

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
    .user(question)
    .call()
    .chatResponse();
```

Hoặc khi gọi trực tiếp `ChatModel`:

```java
ChatResponse response = chatModel.call(prompt);
```

Giữ `ChatResponse` ở tầng tích hợp hoặc tầng ứng dụng chịu trách nhiệm quan sát. Sau khi đã trích xuất metadata cần thiết, có thể chuyển nội dung và dữ liệu chẩn đoán sang DTO riêng để các tầng phía trên không phải phụ thuộc sâu vào API provider. Tránh chỉ trả về `String` từ tầng gọi model nếu những tầng vận hành phía sau cần dữ liệu usage hoặc trạng thái.

## 4. Đọc metadata cấp ChatResponse

`ChatResponse.getMetadata()` trả về metadata tổng thể của phản hồi. Các trường phổ biến có thể gồm ID của response, tên model và usage. Ví dụ:

```java
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatModel.call(prompt);

ChatResponseMetadata metadata = response.getMetadata();
String responseId = metadata != null ? metadata.getId() : null;
String modelName = metadata != null ? metadata.getModel() : null;

Usage usage = metadata != null ? metadata.getUsage() : null;
Integer promptTokens = usage != null ? usage.getPromptTokens() : null;
Integer generationTokens = usage != null ? usage.getGenerationTokens() : null;
Integer totalTokens = usage != null ? usage.getTotalTokens() : null;
```

Các giá trị token có thể không có nếu provider không trả usage, request chưa hoàn tất hoặc implementation không hỗ trợ trường tương ứng. Giữ trạng thái `null`/không xác định khi thiếu dữ liệu; không tự đổi thành `0`, vì số 0 có nghĩa là provider đã báo không sử dụng token, còn `null` có nghĩa là ứng dụng chưa biết.

`modelName` là tên model được metadata báo lại nếu có. Ứng dụng vẫn nên ghi nhận provider theo cấu hình của mình, bởi `ChatResponseMetadata` không nhất thiết chứa tên nhà cung cấp dưới dạng một trường chuẩn hóa. Nếu dùng nhiều provider, hãy lưu cả provider key do ứng dụng quản lý và model name do response báo lại.

Tên getter và chi tiết metadata có thể khác theo phiên bản Spring AI hoặc provider starter. Khi nâng cấp dependency, hãy đối chiếu API của phiên bản thực tế và xử lý trường không được hỗ trợ một cách an toàn.

## 5. Đọc metadata cấp Generation

`Generation` chứa output message và metadata của phương án sinh tương ứng. Finish reason cho biết vì sao model kết thúc generation, nếu provider cung cấp. Một số lý do thường gặp là kết thúc tự nhiên, chạm giới hạn token, yêu cầu gọi công cụ hoặc bị bộ lọc nội dung chặn. Tên và tập giá trị cụ thể phụ thuộc provider.

```java
import org.springframework.ai.chat.metadata.ChatGenerationMetadata;
import org.springframework.ai.chat.model.Generation;

Generation generation = response.getResult();

if (generation != null) {
    String answer = generation.getOutput().getText();
    ChatGenerationMetadata generationMetadata = generation.getMetadata();

    String finishReason = generationMetadata != null
        && generationMetadata.getFinishReason() != null
            ? generationMetadata.getFinishReason().toString()
            : null;
}
```

Nếu cần xử lý nhiều generation, duyệt `response.getResults()` và ghi nhận trạng thái từng phương án. Không giả định danh sách luôn có phần tử hoặc mọi output đều là văn bản. Với tool calling, assistant message có thể chứa thông tin lời gọi công cụ; backend phải kiểm tra tham số và quyền trước khi thực thi.

Finish reason là tín hiệu chẩn đoán, không phải phép kiểm tra nội dung. Ví dụ, generation kết thúc bình thường vẫn có thể chứa thông tin sai; ngược lại, kết thúc do giới hạn token có thể khiến câu trả lời chưa đầy đủ dù phần văn bản đã nhận nghe có vẻ hợp lý.

## 6. Thiết kế DTO chẩn đoán độc lập với provider

Không nên truyền toàn bộ object response xuyên qua mọi tầng ứng dụng. Hãy chuyển những trường cần theo dõi sang một DTO nhỏ, ổn định theo nhu cầu sản phẩm:

```java
public record AiCallDiagnostics(
    String traceId,
    String provider,
    String responseId,
    String model,
    Integer promptTokens,
    Integer generationTokens,
    Integer totalTokens,
    String finishReason,
    long durationMs,
    String outcome
) {}
```

DTO có thể chứa `null` cho trường provider không cung cấp. `traceId` do ứng dụng tạo để nối log và trace của cùng một tác vụ; `responseId` là ID do provider trả về nếu có. Hai ID có mục đích khác nhau: trace ID giúp liên kết các bước nội bộ, còn response ID giúp tra cứu lần gọi ở phía provider khi dịch vụ hỗ trợ.

Ví dụ ánh xạ từ `ChatResponse`:

```java
import org.springframework.ai.chat.metadata.ChatGenerationMetadata;
import org.springframework.ai.chat.metadata.ChatResponseMetadata;
import org.springframework.ai.chat.metadata.Usage;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.model.Generation;

AiCallDiagnostics toDiagnostics(
        String traceId,
        String provider,
        ChatResponse response,
        long durationMs) {

    ChatResponseMetadata responseMetadata = response.getMetadata();
    Usage usage = responseMetadata != null ? responseMetadata.getUsage() : null;
    Generation generation = response.getResult();
    ChatGenerationMetadata generationMetadata = generation != null
        ? generation.getMetadata()
        : null;

    String finishReason = generationMetadata != null
        && generationMetadata.getFinishReason() != null
            ? generationMetadata.getFinishReason().toString()
            : null;

    return new AiCallDiagnostics(
        traceId,
        provider,
        responseMetadata != null ? responseMetadata.getId() : null,
        responseMetadata != null ? responseMetadata.getModel() : null,
        usage != null ? usage.getPromptTokens() : null,
        usage != null ? usage.getGenerationTokens() : null,
        usage != null ? usage.getTotalTokens() : null,
        finishReason,
        durationMs,
        "SUCCESS"
    );
}
```

Đây là ví dụ ánh xạ cho một generation mặc định. Nếu request có nhiều generation, cần ghi nhận thêm số lượng và trạng thái của từng generation hoặc lưu metadata cần thiết theo từng phần tử. DTO cũng có thể bổ sung phiên bản prompt, loại tính năng, môi trường và số lần thử. Không đưa nội dung prompt/response vào DTO chẩn đoán nếu không thực sự cần.

## 7. Đo thời gian và ghi nhận cả lỗi

Thời gian nên được đo ở tầng ứng dụng bằng đồng hồ đơn điệu như `System.nanoTime()`, không lấy timestamp wall-clock trừ nhau để tính duration. Cần ghi nhận cả request thành công lẫn thất bại; nếu chỉ log response thành công, dashboard sẽ bỏ qua những lần gọi lỗi.

```java
long started = System.nanoTime();
try {
    ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();

    long durationMs = (System.nanoTime() - started) / 1_000_000;
    AiCallDiagnostics diagnostics = toDiagnostics(
        traceId, "openai", response, durationMs
    );
    diagnosticsSink.record(diagnostics);

    return response.getResult().getOutput().getText();
}
catch (RuntimeException exception) {
    long durationMs = (System.nanoTime() - started) / 1_000_000;
    diagnosticsSink.recordFailure(
        traceId, "openai", durationMs, classify(exception)
    );
    throw exception;
}
```

`diagnosticsSink` và `classify(...)` đại diện cho thành phần ghi nhận do ứng dụng định nghĩa. Phân loại lỗi nên giữ mã lỗi/nhóm lỗi hữu ích như timeout, rate limit, authentication, invalid request hoặc provider unavailable, đồng thời loại bỏ header, credential và payload nhạy cảm khỏi thông tin ghi log.

Nên ghi nhận một logical request ID ở cấp tính năng và một attempt ID cho từng lần gọi provider. Nếu ứng dụng retry, mỗi attempt có thể tiêu thụ token và phát sinh chi phí riêng. Việc lưu số lần thử và trạng thái cuối giúp phân biệt một yêu cầu nghiệp vụ với nhiều lần gọi API.

## 8. Dùng usage để ước tính chi phí

Token usage là đầu vào để ước tính chi phí, nhưng không phải chi phí trực tiếp. Provider thường có mức giá riêng cho token đầu vào và đầu ra; một số model còn có giá riêng cho cached input, reasoning token, batch, media hoặc các đơn vị sử dụng khác. Giá còn thay đổi theo model, khu vực, hợp đồng và thời điểm.

Một công thức đơn giản cho model chỉ tính giá theo token đầu vào và đầu ra là:

\[
\text{EstimatedCost} =
\frac{\text{PromptTokens} \times \text{InputRatePerMillion}
+ \text{GenerationTokens} \times \text{OutputRatePerMillion}}{1,000,000}
\]

Ví dụ Java dùng `BigDecimal` để tránh sai số số thực:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal estimateCost(
        Integer promptTokens,
        Integer generationTokens,
        BigDecimal inputRatePerMillion,
        BigDecimal outputRatePerMillion) {

    if (promptTokens == null || generationTokens == null) {
        return null; // Usage chưa đầy đủ nên chưa thể ước tính.
    }

    BigDecimal inputCost = BigDecimal.valueOf(promptTokens)
        .multiply(inputRatePerMillion);
    BigDecimal outputCost = BigDecimal.valueOf(generationTokens)
        .multiply(outputRatePerMillion);

    return inputCost.add(outputCost)
        .divide(BigDecimal.valueOf(1_000_000), 8, RoundingMode.HALF_UP);
}
```

Trong ví dụ, `inputRatePerMillion` và `outputRatePerMillion` là mức giá cho một triệu token, cùng đơn vị tiền tệ. `generationTokens` là tên usage tổng quát của Spring AI cho token được sinh; khi tính giá, nó tương ứng với nhóm token đầu ra mà provider tính phí. Giá phải được lấy từ bảng giá được quản lý riêng, gắn với model và thời điểm hiệu lực. Hàm này chỉ là ước tính đơn giản; nếu provider tính riêng cached token, reasoning token, hình ảnh, âm thanh hoặc phí công cụ, cần mở rộng mô hình giá tương ứng.

Không nhân `totalTokens` với một mức giá duy nhất nếu provider có giá đầu vào và đầu ra khác nhau. Cũng không giả định `totalTokens` luôn bằng phép cộng hai trường trong mọi API, vì provider có thể phân loại token hoặc usage theo cách riêng. Khi có nhiều loại usage, dùng dữ liệu chi tiết mà provider cung cấp và giữ rõ nguồn tính toán.

## 9. Theo dõi nhiều vòng gọi, retry và tool calling

Một tác vụ nghiệp vụ có thể tạo ra nhiều lần gọi model:

- Ứng dụng gọi model lần đầu để phân tích câu hỏi.
- Model đề xuất gọi công cụ; backend xác thực rồi thực thi.
- Ứng dụng gửi kết quả công cụ trở lại model.
- Model tạo câu trả lời cuối.
- Nếu có lỗi tạm thời, ứng dụng có thể retry một hoặc nhiều attempt.

Mỗi lần gọi provider nên có một bản ghi usage/diagnostics riêng. Ở cấp logical request, có thể tổng hợp token và chi phí của tất cả attempt đã thực sự gửi đến provider. Không tính một lần gọi tool nội bộ như thể nó không có chi phí model; đồng thời không tính response tool từ hệ thống của ứng dụng thành token model nếu provider không tính nó theo cách đó.

Với nhiều generation trong cùng một `ChatResponse`, hãy dùng usage cấp response theo hợp đồng của provider nếu đó là usage tổng hợp. Không tự cộng usage cấp response với usage của từng generation nếu chúng mô tả cùng một lần gọi, vì có thể đếm trùng. Khi provider không giải thích rõ phạm vi usage, lưu dữ liệu thô và đánh dấu cách tổng hợp là chưa xác định.

## 10. Metadata trong streaming

Với streaming, ứng dụng nhận nhiều chunk thay vì một `ChatResponse` hoàn chỉnh duy nhất. Chunk đầu có thể chứa nội dung nhưng chưa có usage cuối cùng; metadata usage có thể chỉ xuất hiện ở sự kiện cuối hoặc không được provider gửi trong chế độ streaming.

```java
Flux<ChatResponse> responseStream = chatClient.prompt()
    .user(question)
    .stream()
    .chatResponse();
```

Khi xử lý luồng:

- Phân biệt metadata của chunk với usage tổng hợp của toàn request.
- Không cộng token usage của từng chunk nếu provider lặp lại giá trị tích lũy ở mỗi chunk.
- Chỉ chốt usage khi luồng hoàn tất bình thường và provider đã cung cấp metadata cuối cùng.
- Nếu stream bị hủy hoặc lỗi, ghi trạng thái chưa hoàn tất; usage thực tế có thể thiếu hoặc chỉ được provider báo sau.
- Nếu không có usage streaming, đánh dấu chi phí là chưa xác định hoặc dùng ước tính riêng có ghi rõ phương pháp.

Streaming có thể cải thiện trải nghiệm hiển thị, nhưng làm phức tạp việc đo lường. Cần kiểm tra hành vi cụ thể của provider, đặc biệt là cách bật usage trong sự kiện cuối và cách biểu diễn finish reason.

## 11. Log, metric và trace

Ba loại dữ liệu quan sát có mục đích khác nhau:

| Loại | Dùng để làm gì? | Trường phù hợp |
|---|---|---|
| Log sự kiện | Điều tra một request hoặc lỗi cụ thể. | Trace ID, attempt ID, provider, model, response ID, finish reason, outcome. |
| Metric | Theo dõi xu hướng và cảnh báo ở quy mô hệ thống. | Số request, tỷ lệ lỗi, độ trễ, prompt/completion token, chi phí ước tính. |
| Trace | Xem các bước và thời gian của một luồng xử lý xuyên nhiều service. | Span gọi model, truy xuất dữ liệu, tool call, retry và thời gian từng bước. |

Spring AI có thể tích hợp với cơ chế observation của hệ sinh thái Micrometer để quan sát lời gọi client/model khi được cấu hình. Metric, tag và mức metadata được ghi nhận phụ thuộc phiên bản, provider và cấu hình instrumentation. Không giả định mọi trường đều tự động xuất hiện; hãy kiểm tra observation thực tế trong môi trường chạy.

Nên dùng tag có số lượng giá trị hữu hạn như provider, model, môi trường và tên tính năng. Không dùng user ID, email, prompt text hoặc response text làm tag metric vì sẽ tạo cardinality cao và có thể làm lộ dữ liệu. Các định danh chi tiết nên nằm trong log/tracing có kiểm soát quyền truy cập.

## 12. Bảo vệ dữ liệu khi ghi metadata

Metadata thường ít nhạy cảm hơn nội dung prompt, nhưng không phải lúc nào cũng vô hại. Response ID, model, tenant, correlation ID hoặc tool name có thể tiết lộ thông tin vận hành. Prompt và response thường có thể chứa thông tin cá nhân, dữ liệu khách hàng, mã đơn hàng hoặc bí mật nội bộ.

Thực hành phù hợp:

- Ưu tiên ghi metadata cần thiết thay vì toàn bộ request/response.
- Không ghi API key, Authorization header, cookie, token phiên hoặc credential vào log.
- Che hoặc loại bỏ PII và dữ liệu nghiệp vụ nhạy cảm khỏi log.
- Giới hạn quyền đọc log, trace và dashboard theo vai trò.
- Đặt thời hạn lưu trữ và chính sách xóa theo nhu cầu vận hành.
- Không dùng prompt hoặc response thô làm metric label.
- Nếu cần lưu mẫu nội dung để đánh giá chất lượng, dùng dữ liệu đã ẩn danh và quy trình được phê duyệt.

Không cần ghi lại toàn bộ system prompt để chứng minh phiên bản đã dùng. Có thể ghi prompt key, prompt version hoặc hash của mẫu cùng request ID. Nếu cần tái tạo request để điều tra, hãy lưu các tham chiếu dữ liệu và phiên bản cấu hình ở nơi có kiểm soát, không sao chép bí mật vào log phổ thông.

## 13. Kiểm thử việc bảo toàn metadata

Unit test có thể dùng `ChatModel` giả hoặc mock để trả `ChatResponse` có metadata đã định trước. Kiểm thử nên xác minh ứng dụng:

- Trích xuất đúng response ID, model, usage và finish reason khi có.
- Chấp nhận metadata hoặc usage vắng mặt mà không biến chúng thành số 0 giả.
- Ghi nhận lỗi provider mà không làm lộ credential.
- Tính chi phí bằng đúng bảng giá, đúng model và đúng đơn vị token.
- Không đếm trùng usage khi có nhiều generation hoặc streaming chunk.
- Gắn cùng trace ID cho các bước trong một logical request và ID riêng cho mỗi attempt.

Integration test với provider thật giúp kiểm tra metadata mà provider thực sự trả về. Test này nên dùng credential riêng, giới hạn chi phí và không mặc định chạy trong mọi vòng build nếu phụ thuộc dịch vụ bên ngoài. Vì metadata có thể khác theo model/provider, cần có bộ test đại diện cho từng integration đang hỗ trợ.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Dashboard không có token usage | Service chỉ lấy `.content()` hoặc provider không trả usage. | Giữ `ChatResponse`, kiểm tra `getMetadata().getUsage()` và ghi nhận trường thiếu. |
| Token usage bằng 0 dù request đã chạy | Ứng dụng đổi giá trị null thành 0 hoặc provider chưa báo usage. | Phân biệt unknown với zero và kiểm tra response cuối. |
| Không biết model nào xử lý request | Chỉ ghi provider cấu hình mà không ghi model response. | Ghi cả provider key của ứng dụng và model name trong response metadata nếu có. |
| Không xác định được vì sao output bị cắt | Không lưu generation metadata hoặc finish reason. | Trích xuất metadata của generation và giữ nguyên giá trị provider trả về. |
| Chi phí ước tính sai | Dùng một mức giá cho mọi token, model hoặc provider. | Áp dụng bảng giá theo model, loại token và thời điểm hiệu lực. |
| Chi phí bị đếm hai lần | Cộng usage response-level với usage của generation/chunk vốn đã nằm trong tổng. | Xác định phạm vi mỗi trường usage và chỉ tổng hợp một lần. |
| Thiếu dữ liệu khi streaming | Usage chỉ có ở sự kiện cuối hoặc không được bật. | Xử lý metadata cuối luồng và đánh dấu chi phí chưa xác định khi thiếu. |
| Log làm lộ dữ liệu | Ghi prompt, response hoặc header xác thực đầy đủ. | Chỉ ghi metadata tối thiểu, che dữ liệu và giới hạn quyền truy cập. |

## 15. Checklist bảo toàn metadata

- [ ] Tầng gọi model giữ `ChatResponse` khi cần chẩn đoán hoặc tính chi phí.
- [ ] Metadata cấp response và cấp generation được phân biệt.
- [ ] Response ID, provider, model và trace ID được ghi nhận khi có.
- [ ] Prompt, generation và total token được lưu riêng; trường thiếu vẫn là unknown.
- [ ] Finish reason được ghi nhận nếu provider hỗ trợ.
- [ ] Đo duration và trạng thái cho cả thành công lẫn thất bại.
- [ ] Retry và tool round có attempt/call record riêng để tổng hợp đúng.
- [ ] Streaming chỉ chốt usage khi có metadata cuối và luồng hoàn tất.
- [ ] Ước tính chi phí dùng bảng giá theo model, loại token, tiền tệ và thời điểm.
- [ ] Không cộng trùng usage giữa response, generation và chunk.
- [ ] Log không chứa secret hoặc nội dung nhạy cảm không cần thiết.
- [ ] Metric tag có cardinality thấp; dữ liệu chi tiết nằm trong log/trace được bảo vệ.
- [ ] Unit test bao phủ trường hợp metadata thiếu, lỗi provider và tính chi phí.

Bảo toàn metadata giúp ứng dụng Spring AI hiểu được quá trình gọi mô hình thay vì chỉ giữ phần văn bản trả lời. Khi lưu response ID, model, usage, finish reason, duration và trạng thái một cách có kiểm soát, đội phát triển có thể chẩn đoán lỗi, theo dõi chất lượng và ước tính chi phí đáng tin cậy hơn mà vẫn bảo vệ dữ liệu người dùng.
