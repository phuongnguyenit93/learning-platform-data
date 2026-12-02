# Chẩn đoán kết quả rỗng, đầu ra bị cắt và chuyển đổi thất bại

Trong module **SPRING_AI_CORE**, ứng dụng Spring Boot thường nhận phản hồi từ mô hình qua `ChatModel`, `ChatClient`, `ChatResponse` và các output converter. Một lời gọi không ném exception chưa chắc đã tạo ra kết quả có thể sử dụng: nội dung có thể rỗng, model có thể dừng vì chạm giới hạn token, response có thể chỉ chứa tool call hoặc provider có thể trả nội dung không đúng định dạng mà ứng dụng mong đợi.

Ba nhóm sự cố cần phân biệt là **kết quả rỗng**, **đầu ra bị cắt** và **chuyển đổi thất bại**. Mỗi nhóm có nguyên nhân và cách khắc phục khác nhau. Kết quả rỗng cần kiểm tra response, finish reason và nhánh xử lý của ứng dụng; đầu ra bị cắt cần xem giới hạn sinh và trạng thái kết thúc; chuyển đổi thất bại cần kiểm tra nội dung thô, schema và quy tắc ánh xạ sang kiểu Java.

Sau bài học, người học có thể:

- Đọc nội dung, metadata và finish reason trong `ChatResponse`.
- Phân biệt nội dung rỗng với refusal, tool call, lỗi provider và stream bị hủy.
- Nhận diện đầu ra bị cắt do giới hạn token hoặc giới hạn của endpoint.
- Phân biệt kết thúc bình thường với kết thúc do `length` hoặc content filter.
- Chẩn đoán lỗi JSON, schema mismatch và DTO conversion.
- Xây dựng validation và fallback an toàn khi kết quả không sử dụng được.
- Ghi nhận chẩn đoán mà không làm lộ prompt hoặc dữ liệu nhạy cảm.
- Kiểm thử các trường hợp rỗng, truncated, malformed và conversion failure.

## 1. Ba nhóm sự cố và cách tiếp cận

| Nhóm | Biểu hiện | Câu hỏi đầu tiên |
|---|---|---|
| Kết quả rỗng | `content()` là `null`, chuỗi rỗng hoặc chỉ có whitespace; stream không phát nội dung. | Response có generation không? Finish reason là gì? Có refusal hoặc tool call không? |
| Đầu ra bị cắt | Câu trả lời dừng giữa câu, JSON thiếu dấu đóng hoặc danh sách chưa hoàn tất. | Model dừng vì `length`, output token budget hay giới hạn endpoint? |
| Chuyển đổi thất bại | Có nội dung nhưng `.entity(...)`, output converter hoặc Jackson không thể tạo DTO. | Nội dung thô có đúng định dạng/schema và kiểu dữ liệu không? |

Không xử lý cả ba bằng cách retry nguyên request. Retry có thể tạo thêm chi phí và kết quả khác; nếu nguyên nhân là prompt quá dài, max output quá thấp hoặc schema không tương thích thì retry cùng cấu hình thường lặp lại lỗi.

## 2. Đọc ChatResponse thay vì chỉ lấy content

`ChatClient.call().content()` thuận tiện khi ứng dụng chỉ cần chuỗi cuối. Khi cần chẩn đoán, hãy đọc `ChatResponse` để xem generation và metadata. Với `ChatModel`, phản hồi có thể được lấy trực tiếp từ `call(Prompt)`:

```java
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

public void inspectResponse(ChatModel chatModel, String question) {
    ChatResponse response = chatModel.call(new Prompt(question));

    if (response == null || response.getResult() == null) {
        throw new EmptyAiResponseException("Model không trả generation");
    }

    AssistantMessage output = response.getResult().getOutput();
    String text = output == null ? null : output.getText();
    String finishReason = response.getMetadata() == null
        ? null
        : response.getMetadata().getFinishReason();

    // Ghi nhận trạng thái đã chuẩn hóa; không ghi toàn bộ prompt/response.
    inspectTextAndFinishReason(text, finishReason);
}
```

`EmptyAiResponseException` và `inspectTextAndFinishReason(...)` là thành phần do ứng dụng định nghĩa. API metadata cụ thể có thể bổ sung hoặc khác đi theo phiên bản Spring AI/provider integration; hãy kiểm tra đúng dependency đang dùng. Trong các API Spring AI hiện hành, `ChatResponse` cung cấp generation và metadata, còn `AssistantMessage` chứa nội dung assistant cùng thông tin như tool calls khi có.

Metadata có thể chứa model, usage, finish reason và định danh response tùy provider. Không giả định mọi provider đều trả đủ trường hoặc dùng cùng chuỗi finish reason. Adapter nên chuẩn hóa những giá trị đã biết và giữ trạng thái `UNKNOWN` khi không nhận diện được.

## 3. Phân biệt rỗng, whitespace và không có generation

Một response có thể rỗng theo nhiều cách:

- Không có `ChatResponse` hoặc không có generation.
- Generation tồn tại nhưng output/message không có.
- Nội dung là `null`.
- Nội dung là chuỗi `""`.
- Nội dung chỉ chứa khoảng trắng hoặc xuống dòng.
- Assistant không phát text vì response chứa tool call hoặc một loại nội dung khác.

Không nên gộp các trường hợp này thành một phép kiểm tra `content == null`. Với câu trả lời văn bản thông thường, có thể kiểm tra như sau:

```java
public boolean hasVisibleText(String content) {
    return content != null && !content.isBlank();
}
```

`String.isBlank()` xem chuỗi rỗng hoặc chỉ có whitespace là không có nội dung hiển thị. Nếu ứng dụng xử lý code, bảng hoặc dữ liệu mà whitespace có ý nghĩa, hãy dùng quy tắc kiểm tra phù hợp thay vì loại bỏ nó một cách mặc định.

Nếu nội dung rỗng nhưng có tool call, đó có thể là một bước hợp lệ trong vòng đời tool calling. Nếu ứng dụng chỉ mong chờ câu trả lời văn bản cuối mà nhận tool call chưa được xử lý, cần kiểm tra cấu hình tool và cách gọi API. Không tự trả một chuỗi rỗng như thể tác vụ đã thành công.

## 4. Kiểm tra finish reason

Finish reason cho biết lý do generation kết thúc, nếu provider cung cấp. Một số giá trị thường gặp:

| Finish reason thường gặp | Ý nghĩa khái quát | Hướng chẩn đoán |
|---|---|---|
| `stop` | Model kết thúc theo điều kiện dừng bình thường. | Kiểm tra nội dung có thực sự đầy đủ theo yêu cầu không. |
| `length` | Generation dừng do chạm giới hạn token/độ dài. | Kiểm tra output token budget và độ dài câu trả lời. |
| `content_filter` | Nội dung bị dừng hoặc lọc theo chính sách provider. | Kiểm tra policy và phản hồi an toàn; không retry để né bộ lọc. |
| `tool_calls` / tương tự | Model kết thúc lượt bằng yêu cầu gọi công cụ. | Xác minh tool call được xử lý và có lượt model tiếp theo nếu cần. |
| Không có/không nhận diện | Provider không trả hoặc adapter không ánh xạ được. | Ghi `UNKNOWN`; không suy đoán kết quả hoàn tất. |

Tên và ý nghĩa finish reason là đặc thù provider/model. Ví dụ trên là các khái niệm thường gặp, không phải enum chuẩn chung bảo đảm có ở mọi adapter. Nên chuẩn hóa bằng một enum nội bộ như `STOP`, `LENGTH`, `CONTENT_FILTER`, `TOOL_CALLS`, `UNKNOWN`, đồng thời lưu raw reason đã được lọc để hỗ trợ điều tra.

Một response có finish reason `stop` vẫn có thể không đáp ứng yêu cầu nghiệp vụ, ví dụ model trả một câu ngắn nhưng bỏ sót trường bắt buộc. Ngược lại, `tool_calls` không có nghĩa model thất bại; đó có thể là một bước trung gian. Luôn xét finish reason cùng output type và mục tiêu của tác vụ.

## 5. Kết quả rỗng: quy trình chẩn đoán

Khi ứng dụng nhận kết quả rỗng, kiểm tra theo thứ tự:

1. **Request đã thực sự được gửi chưa?** Xác minh service có gọi model hay đã trả về sớm do validation, cache hoặc policy.
2. **Có response và generation không?** Kiểm tra `ChatResponse`, số generation và output.
3. **Có text không?** Phân biệt `null`, empty và blank.
4. **Có tool call/refusal hoặc loại output khác không?** Text có thể không phải phần duy nhất của response.
5. **Finish reason là gì?** Kiểm tra `content_filter`, `tool_calls`, `length` hoặc trạng thái không xác định.
6. **Có stream bị cancel hoặc lỗi trước chunk đầu không?** Kiểm tra signal và trạng thái kết nối client.
7. **Có bước mapping nào làm mất nội dung không?** Kiểm tra converter, filter, trim hoặc code lấy sai generation.

Các nguyên nhân thường gặp:

- Provider trả response hợp lệ nhưng không có text cho loại tác vụ đó.
- Model từ chối hoặc lọc nội dung theo policy.
- Ứng dụng chỉ đọc text trong khi model trả tool call.
- Client ngắt kết nối khiến subscriber hủy stream.
- Adapter/provider gặp lỗi và ứng dụng nuốt exception rồi trả chuỗi mặc định rỗng.
- Code lấy nhầm `result` hoặc không xử lý trường hợp có nhiều generations.

Không dùng `orElse("")` hoặc `content == null ? "" : content` để che lỗi mà không ghi nhận trạng thái. Một chuỗi rỗng có thể làm hệ thống downstream hiểu nhầm rằng AI đã trả lời thành công.

## 6. Đầu ra bị cắt do giới hạn token

Một model có giới hạn context và giới hạn token đầu ra. Nếu generation chạm `max output tokens`, provider có thể kết thúc với finish reason tương ứng `length`. Nội dung có thể dừng giữa câu, giữa một phần JSON hoặc trước khi hoàn thành danh sách.

Các nguyên nhân phổ biến:

- Output token limit đặt quá thấp so với yêu cầu.
- Prompt yêu cầu quá nhiều nội dung, ví dụ giải thích nhiều chủ đề hoặc tạo danh sách dài.
- Model phải trả lời kèm nhiều trích dẫn, bảng hoặc structured data.
- Context đầu vào lớn làm giảm phần ngân sách còn lại trong giới hạn context tổng.
- Model/provider áp dụng giới hạn output riêng dù ứng dụng yêu cầu giá trị cao hơn.

Không phải mọi response ngắn đều là truncation. Nếu finish reason là `stop`, model có thể đã chủ động kết thúc. Nếu response kết thúc ở `length`, đó là tín hiệu rõ hơn cho việc generation bị giới hạn, nhưng ứng dụng vẫn cần kiểm tra nội dung và metadata.

## 7. Cách xử lý khi finish reason là length

Khi output bị cắt, hãy chọn hành động theo loại nội dung:

- Tăng output token budget nếu model/provider cho phép và request vẫn nằm trong context/cost budget.
- Yêu cầu model trả lời ngắn hơn hoặc chia kết quả thành các phần có giới hạn.
- Với tài liệu dài, xử lý theo chunk/map-reduce hoặc RAG thay vì yêu cầu một response khổng lồ.
- Với JSON/DTO, không parse hoặc lưu response chưa hoàn chỉnh như một đối tượng hợp lệ.
- Có thể yêu cầu tiếp tục từ điểm dừng nếu giao thức và ứng dụng quản lý được phần đã nhận; cần kiểm tra overlap và tránh lặp nội dung.
- Trả trạng thái “đầu ra chưa hoàn tất” nếu không thể phục hồi an toàn trong cùng request.

Không tăng `maxTokens` vô hạn. Cần tính giới hạn context, ngân sách tenant, chi phí, deadline và khả năng provider. Tên option cụ thể như `maxTokens`, `maxCompletionTokens` hoặc thuộc tính riêng khác phụ thuộc model/provider/version; hãy dùng options được adapter đang triển khai hỗ trợ.

## 8. Phát hiện truncation trong ứng dụng

Có thể chuẩn hóa finish reason và nội dung thành kết quả nội bộ:

```java
public enum GenerationEnd {
    STOP,
    LENGTH,
    CONTENT_FILTER,
    TOOL_CALLS,
    UNKNOWN
}

public record TextGenerationResult(
    String text,
    GenerationEnd end,
    boolean complete
) {}
```

`GenerationEnd` và `TextGenerationResult` là kiểu do ứng dụng định nghĩa. Adapter ánh xạ raw finish reason của provider vào enum. Một policy đơn giản cho tác vụ cần văn bản hoàn chỉnh:

```java
public TextGenerationResult validateTextResult(
        String text, GenerationEnd end) {

    if (end == GenerationEnd.LENGTH) {
        return new TextGenerationResult(text, end, false);
    }

    if (end == GenerationEnd.CONTENT_FILTER) {
        return new TextGenerationResult(null, end, false);
    }

    if (text == null || text.isBlank()) {
        return new TextGenerationResult(text, end, false);
    }

    return new TextGenerationResult(text, end, end == GenerationEnd.STOP);
}
```

Ví dụ coi `STOP` là điều kiện hoàn tất cho tác vụ text đơn giản. Trong thực tế, provider có thể không trả finish reason hoặc dùng giá trị khác; khi đó `UNKNOWN` không nên tự động được coi là complete nếu hợp đồng nghiệp vụ yêu cầu xác nhận. Với tool calling, cần một policy riêng để xử lý `TOOL_CALLS` và lượt hội thoại tiếp theo.

## 9. Đầu ra streaming bị rỗng hoặc bị ngắt

Với `ChatClient.stream().content()`, ứng dụng nhận `Flux<String>` thay vì một chuỗi hoàn chỉnh. Cần phân biệt:

- Publisher hoàn tất nhưng không phát chunk nào.
- Publisher phát chunk rỗng/whitespace.
- Publisher phát một phần nội dung rồi lỗi.
- Client hủy subscription trước khi model hoàn tất.
- Publisher hoàn tất bình thường sau khi phát đủ nội dung.

Ví dụ ghi nhận trạng thái stream:

```java
import java.util.concurrent.atomic.AtomicBoolean;

import org.springframework.ai.chat.client.ChatClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.SignalType;

public Flux<String> streamAnswer(ChatClient chatClient, String question) {
    return Flux.defer(() -> {
        AtomicBoolean hasText = new AtomicBoolean();

        return chatClient.prompt()
            .user(question)
            .stream()
            .content()
            .doOnNext(chunk -> {
                if (chunk != null && !chunk.isEmpty()) {
                    hasText.set(true);
                }
            })
            .doFinally(signal -> {
                if (signal == SignalType.ON_COMPLETE && !hasText.get()) {
                    recordEmptyStream();
                }
                else if (signal == SignalType.ON_ERROR) {
                    recordStreamError();
                }
                else if (signal == SignalType.CANCEL) {
                    recordStreamCancellation();
                }
            });
    });
}
```

`recordEmptyStream`, `recordStreamError` và `recordStreamCancellation` là hàm ghi nhận do ứng dụng định nghĩa. Đoạn mã minh họa không xác định finish reason vì `Flux<String>` chỉ phát content; nếu cần metadata kết thúc, dùng API streaming response/metadata phù hợp với phiên bản adapter hoặc ghi nhận ở tầng provider. Không suy ra stream hoàn tất chỉ vì client đã nhận một chunk.

Nếu client disconnect, `CANCEL` có thể được truyền ngược qua reactive pipeline tùy server/adapter. Cần kiểm thử propagation trong cấu hình thực tế. Không ghi cancellation thành provider error hoặc completion thành công.

## 10. Chuyển đổi thất bại: phân biệt lỗi parse và lỗi validation

Structured output thường có hai giai đoạn:

1. **Parse/conversion:** chuyển nội dung model trả về thành đối tượng Java.
2. **Validation:** kiểm tra đối tượng đã tạo có đáp ứng hợp đồng dữ liệu và quy tắc nghiệp vụ hay không.

Ví dụ, JSON có thể parse thành `OrderSummary`, nhưng `total` âm hoặc `status` không hợp lệ. Đó là lỗi validation/nghiệp vụ, không phải lỗi JSON parse.

| Loại lỗi | Ví dụ | Nơi xử lý |
|---|---|---|
| Malformed JSON | Thiếu dấu `}`, dấu nháy không khớp. | JSON parser/converter. |
| Wrong root type | Model trả array trong khi DTO yêu cầu object. | Converter/schema. |
| Missing required field | Không có `orderId`. | Bean Validation hoặc schema validation. |
| Wrong value type | `total` là chuỗi thay vì số. | Deserializer/type mapping. |
| Unknown enum | `status` không nằm trong enum Java. | Deserializer hoặc validation. |
| Domain violation | `quantity` âm hoặc ngày kết thúc trước ngày bắt đầu. | Domain/service validation. |
| Incomplete JSON | Response bị cắt giữa object. | Kiểm tra finish reason trước khi parse; không sửa chữa tùy tiện. |

Việc phân loại rõ giúp ứng dụng biết nên điều chỉnh prompt/schema, tăng token budget, sửa parser hay từ chối dữ liệu.

## 11. Chẩn đoán lỗi JSON và DTO conversion

Với tác vụ cần JSON, có thể lấy chuỗi thô trước rồi parse tường minh để dễ tách lỗi:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

public OrderSummary parseOrderSummary(
        String rawContent,
        ObjectMapper objectMapper) {

    if (rawContent == null || rawContent.isBlank()) {
        throw new EmptyAiResponseException("Không có nội dung JSON");
    }

    try {
        OrderSummary result = objectMapper.readValue(
            rawContent, OrderSummary.class
        );
        validateOrderSummary(result);
        return result;
    }
    catch (JsonProcessingException exception) {
        throw new AiOutputConversionException(
            "Nội dung model không phải JSON hợp lệ", exception
        );
    }
}
```

`OrderSummary`, `validateOrderSummary`, `EmptyAiResponseException` và `AiOutputConversionException` là kiểu/hàm do ứng dụng định nghĩa. `JsonProcessingException` là exception của Jackson. Trong ví dụ, validation domain được gọi sau parse; cần để lỗi validation có loại riêng thay vì gộp chung vào `JsonProcessingException`.

Nếu dùng `ChatClient.call().entity(OrderSummary.class)`, Spring AI thực hiện bước chuyển đổi theo cấu hình converter của response spec. Cách này ngắn gọn, nhưng khi cần chẩn đoán chi tiết, có thể lấy `.content()` hoặc `ChatResponse` trước, kiểm tra finish reason, sau đó parse và validate tường minh. Không giữ raw response nhạy cảm trong log chỉ để debug.

## 12. JSON code fence và văn bản ngoài schema

Một số model có thể trả JSON nằm trong Markdown code fence:

```text
```json
{"orderId":"ORD-1001","status":"SHIPPED"}
```
```

Nếu parser mong JSON thuần, phần fence hoặc lời dẫn như “Đây là JSON:” có thể làm parse thất bại. Cách tốt nhất là cấu hình prompt/provider để yêu cầu đúng định dạng và dùng structured output native khi provider hỗ trợ.

Không xóa mọi đoạn text bằng regex rộng rồi parse phần còn lại như dữ liệu đáng tin cậy. Nếu ứng dụng cho phép chuẩn hóa code fence, hãy chỉ chấp nhận một wrapper rõ ràng, kiểm tra nội dung bên trong và vẫn chạy schema/domain validation. Với tác vụ quan trọng, nên từ chối format ngoài hợp đồng và ghi nhận conversion failure để điều chỉnh prompt.

## 13. Schema mismatch và kiểu dữ liệu

Schema Java và schema model cần thống nhất về:

- Tên field và quy tắc đặt tên.
- Required/optional và nullable.
- Kiểu số nguyên, số thập phân và đơn vị.
- Enum values và cách viết hoa/thường.
- Ngày giờ, timezone và format.
- Danh sách, object lồng nhau và giới hạn số phần tử.
- Trường bổ sung không nằm trong DTO.

Ví dụ, model có thể trả `"amount": "1.250,50"` trong khi DTO mong `BigDecimal`. Chuỗi đó còn phụ thuộc locale và dấu phân cách; không nên để deserializer tự đoán. Hãy xác định format tiền tệ/decimal trong schema, dùng kiểu dữ liệu rõ ràng và kiểm tra đơn vị.

Với enum, nên cung cấp tập giá trị hợp lệ trong prompt/schema nếu có thể. Tuy nhiên, không tin model luôn tuân thủ; parser và validator phải từ chối giá trị ngoài tập. Tránh ánh xạ một giá trị không nhận diện thành enum mặc định nếu điều đó có thể làm sai nghiệp vụ.

## 14. Dùng structured output đúng cách

Structured output có thể dựa trên output converter hướng dẫn model hoặc chế độ schema native của provider. Native constrained output có thể giảm lỗi định dạng nhưng vẫn không đảm bảo giá trị đúng về mặt sự thật hoặc nghiệp vụ.

Các bước nên thực hiện:

1. Định nghĩa DTO/schema tối thiểu, không có trường thừa.
2. Ghi rõ field bắt buộc, kiểu dữ liệu, enum và giới hạn.
3. Dùng `.entity(...)` hoặc output converter tương ứng với phiên bản Spring AI.
4. Kiểm tra finish reason và dấu hiệu truncation trước khi xem kết quả là hoàn chỉnh.
5. Chạy Bean Validation và domain validation.
6. Chỉ sau khi hợp lệ mới lưu hoặc thực hiện hành động.

Nếu model/provider không hỗ trợ một số ràng buộc JSON Schema, adapter có thể từ chối cấu hình hoặc dùng converter khác. Không giả định mọi keyword schema đều được provider hỗ trợ như nhau.

## 15. Fallback khi kết quả không sử dụng được

Fallback cần phù hợp với nguyên nhân:

| Nguyên nhân | Fallback phù hợp |
|---|---|
| Nội dung rỗng không rõ lý do | Ghi nhận lỗi, thử lại có giới hạn nếu request an toàn và còn deadline; nếu không, trả lỗi tạm thời. |
| Finish reason `length` | Tăng ngân sách output trong giới hạn, rút gọn yêu cầu hoặc chia tác vụ. |
| Content filter/refusal | Trả thông báo an toàn hoặc hướng dẫn hợp lệ; không retry để né filter. |
| Tool call chưa được xử lý | Chuyển vào tool execution flow hoặc trả lỗi capability; không xem tool call là text cuối. |
| JSON malformed | Có thể yêu cầu sửa định dạng một lần với output/schema được giữ rõ; giới hạn retry và chi phí. |
| Domain validation thất bại | Từ chối kết quả, yêu cầu làm rõ hoặc chuyển review; không tự sửa giá trị quan trọng. |
| Stream bị cancel | Đánh dấu request gián đoạn; không lưu partial output như kết quả hoàn chỉnh. |

Một “repair prompt” có thể yêu cầu model chuẩn hóa JSON sai, nhưng đây vẫn là một lần gọi model mới, có chi phí và có thể tạo dữ liệu khác. Không dùng repair tự động để hợp thức hóa thông tin quan trọng như số tiền, quyền truy cập, trạng thái thanh toán hoặc dữ liệu pháp lý nếu chưa có xác minh từ nguồn có thẩm quyền.

## 16. Ghi log và quan sát phục vụ chẩn đoán

Nên ghi metadata có cấu trúc:

- Correlation ID và attempt ID.
- Provider, model và phiên bản integration nếu biết.
- Finish reason đã chuẩn hóa và raw reason đã được lọc.
- Có/không có generation, có/không có text, text length theo ký tự hoặc token estimate.
- Token usage input/output nếu provider cung cấp.
- Conversion outcome: success, malformed, schema mismatch hoặc validation failure.
- Stream outcome: complete, empty, error hoặc cancel.
- Thời gian model call, TTFC nếu streaming và thời gian tổng.

Không ghi toàn bộ prompt, câu trả lời, file upload, API key hoặc raw provider body vào log phổ thông. Nếu cần lưu mẫu phục vụ điều tra, hãy che dữ liệu nhạy cảm, giới hạn quyền truy cập và thời gian lưu. Tránh dùng request ID hoặc nội dung prompt làm metric label vì cardinality cao.

## 17. Kiểm thử kết quả rỗng, truncated và conversion failure

Các kiểm thử quan trọng có thể tách khỏi provider thật:

| Nhóm | Trường hợp | Điều cần xác minh |
|---|---|---|
| Empty response | Không có response/generation/output. | Service không trả thành công với chuỗi rỗng. |
| Empty text | `null`, `""`, whitespace. | Phân loại theo quy tắc của tác vụ. |
| Finish reason | `stop`, `length`, content filter, tool calls, unknown. | Ánh xạ đúng trạng thái và fallback. |
| Truncation | JSON bị cắt giữa object hoặc câu dừng giữa chừng. | Không parse/lưu như kết quả hoàn chỉnh. |
| Malformed JSON | Dấu nháy hoặc ngoặc sai. | Báo conversion failure có phân loại. |
| Schema mismatch | Thiếu field, sai kiểu, enum lạ. | Parser/validator từ chối theo hợp đồng. |
| Domain validation | Số âm, ID không tồn tại, quan hệ ngày sai. | Không thực hiện side effect. |
| Streaming | Empty, error trước/sau chunk, cancel. | Phân biệt outcome và không lưu partial output như complete. |
| Fallback | Retry/repair hết giới hạn hoặc hết deadline. | Trả lỗi ổn định, không lặp vô hạn. |

Ví dụ test parser với Jackson:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class OrderSummaryParserTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void rejectsMalformedJson() {
        String malformed = "{\"orderId\":\"ORD-1\",\"status\":\"SHIPPED\"";

        assertThatThrownBy(() -> mapper.readValue(
            malformed, OrderSummary.class
        )).isInstanceOf(com.fasterxml.jackson.core.JsonProcessingException.class);
    }
}
```

Test trên xác minh parser từ chối JSON bị cắt; `OrderSummary` là DTO do ứng dụng định nghĩa. Bổ sung test cho JSON hợp lệ nhưng thiếu trường hoặc vi phạm domain để xác minh giai đoạn validation riêng biệt.

Với `ChatResponse`, có thể tạo fixture/mocks cho response có generation rỗng, finish reason `length` hoặc tool call. Không cần gọi model thật để kiểm tra logic phân loại. Integration test với provider thật chỉ dùng để xác nhận adapter ánh xạ metadata và finish reason đúng với phiên bản đang triển khai.

## 18. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `.content()` trả null hoặc rỗng | Không có text generation, output khác dạng hoặc adapter không ánh xạ nội dung. | Kiểm tra `ChatResponse`, generation, tool calls và finish reason. |
| Model trả câu trả lời dở dang | Output token limit hoặc provider cắt response. | Kiểm tra `length`, token budget và giới hạn endpoint. |
| JSON parse thất bại | JSON malformed, code fence hoặc lời dẫn ngoài schema. | Kiểm tra raw content đã được bảo vệ, prompt/schema và parser. |
| DTO tạo được nhưng dữ liệu vô lý | Parse thành công nhưng domain validation thiếu. | Chạy Bean Validation và kiểm tra nguồn dữ liệu có thẩm quyền. |
| Stream đóng mà không có nội dung | Publisher empty, cancellation hoặc lỗi bị nuốt. | Ghi nhận complete/error/cancel riêng và kiểm tra signal. |
| Retry vẫn trả kết quả lỗi | Nguyên nhân cấu hình/prompt/schema không thay đổi. | Sửa nguyên nhân; không retry vô hạn. |
| Tool call bị coi là câu trả lời cuối | Ứng dụng chỉ đọc text. | Xử lý tool calling lifecycle và model follow-up. |
| Finish reason không có | Provider không trả hoặc adapter không ánh xạ. | Ghi `UNKNOWN`; dùng các tín hiệu khác và không khẳng định hoàn tất. |

## 19. Checklist chẩn đoán

- [ ] Có phân biệt response rỗng với không có generation và output không phải text.
- [ ] Có đọc `ChatResponse` metadata khi cần chẩn đoán.
- [ ] Finish reason được chuẩn hóa theo provider và có trạng thái unknown.
- [ ] `length` được xử lý như dấu hiệu output có thể bị cắt.
- [ ] Không xem content filter/refusal là lỗi có thể retry để né chính sách.
- [ ] Tool call được phân biệt với text answer cuối.
- [ ] Stream complete, empty, error và cancel được ghi nhận riêng.
- [ ] Không parse hoặc lưu partial JSON như một DTO hoàn chỉnh.
- [ ] Conversion failure được phân biệt với schema/domain validation failure.
- [ ] Có kiểm tra kiểu, enum, required fields, đơn vị và miền giá trị.
- [ ] Retry/repair có giới hạn, deadline và kiểm soát chi phí.
- [ ] Không thực hiện side effect từ dữ liệu chưa được validate.
- [ ] Log giữ metadata chẩn đoán nhưng không làm lộ prompt/response nhạy cảm.
- [ ] Có unit test cho empty, truncated, malformed, schema mismatch và cancellation.
- [ ] Integration test xác minh finish reason/metadata của provider thực tế.

Kết quả rỗng, đầu ra bị cắt và chuyển đổi thất bại là ba dạng sự cố khác nhau. Khi đọc cả nội dung lẫn metadata trong `ChatResponse`, phân biệt finish reason, kiểm tra cấu trúc trước khi parse và validate DTO trước khi dùng, ứng dụng Spring AI có thể đưa ra chẩn đoán chính xác, tránh lưu dữ liệu chưa hoàn chỉnh và xử lý fallback an toàn hơn.
