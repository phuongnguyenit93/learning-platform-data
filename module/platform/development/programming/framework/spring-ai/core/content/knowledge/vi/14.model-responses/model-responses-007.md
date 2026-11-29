# Xử lý nội dung rỗng, từ chối trả lời và kết quả phi văn bản

Khi gọi mô hình qua Spring AI, ứng dụng thường bắt đầu bằng cách lấy chuỗi từ `ChatResponse` hoặc `ChatClient`. Tuy nhiên, không phải mọi phản hồi hợp lệ đều chứa văn bản có thể hiển thị cho người dùng. Model có thể trả về nội dung rỗng, từ chối yêu cầu, yêu cầu gọi tool, reasoning, media hoặc một khối dữ liệu mà Spring AI chưa chuẩn hóa.

Với Spring AI 2.1, nội dung message được biểu diễn bằng danh sách có thứ tự các `MessagePart`. `AssistantMessage.getText()` chỉ là cách xem phần văn bản trong danh sách đó. Vì vậy, kiểm tra chuỗi rỗng không đủ để kết luận lần gọi thất bại. Ứng dụng cần xem cả `Generation`, finish reason, message parts và metadata trước khi quyết định hiển thị, thực thi tool, chuyển đổi dữ liệu hay báo lỗi.

## 1. Vì sao response có thể không chứa văn bản?

Một response không có văn bản có thể đến từ nhiều tình huống khác nhau:

| Tình huống | Dấu hiệu có thể gặp | Cách hiểu |
| --- | --- | --- |
| Model yêu cầu gọi tool | Không có text nhưng có `ToolCallPart` | Đây là bước trung gian của luồng tool calling |
| Model trả media | Có `MediaPart`, không có text | Kết quả là ảnh, audio, video hoặc tài liệu |
| Model trả reasoning riêng | Có `ReasoningPart`, text answer chưa xuất hiện | Đây có thể là một phần của quá trình sinh hoặc response theo chế độ reasoning |
| Safety filter chặn | Nội dung rỗng hoặc bị cắt, finish category là `FILTERED` | Provider hoặc model từ chối hay chặn nội dung |
| Output bị giới hạn | Nội dung có thể bị cắt, category là `TRUNCATED` | Model chạm giới hạn token hoặc độ dài |
| Provider không trả nội dung | Không có text hoặc part hữu ích | Cần kiểm tra metadata, trạng thái response và cấu hình |
| Integration có phần chưa chuẩn hóa | Có `UnknownPart` | Provider trả một loại block đặc thù |

Các trường hợp này cần cách xử lý khác nhau. Nếu mọi response rỗng đều bị xem là lỗi chung, ứng dụng có thể bỏ qua tool call hợp lệ, mất file media hoặc không phân biệt được một lần từ chối với một lần gọi provider thất bại.

## 2. Hiểu đúng getText() trong Spring AI 2.1

Từ Spring AI 2.1, `AssistantMessage`, `UserMessage` và `ToolResponseMessage` lưu nội dung dưới dạng danh sách có thứ tự các `MessagePart`. Những part thường gặp gồm:

| Kiểu part | Nội dung |
| --- | --- |
| `TextPart` | Một đoạn văn bản |
| `ReasoningPart` | Reasoning hoặc summary do provider trả về; có thể kèm cờ redacted và payload riêng |
| `ToolCallPart` | Yêu cầu gọi tool của assistant |
| `ToolResultPart` | Kết quả tool, có thể gồm nhiều loại content part |
| `MediaPart` | Media như ảnh, audio, video hoặc tài liệu |
| `UnknownPart` | Block riêng của provider được giữ dưới dạng dữ liệu thô |

Các accessor quen thuộc là những cách xem các part tương ứng:

- `getText()` ghép các `TextPart` theo thứ tự.
- `getMedia()` lấy các `MediaPart`.
- `getToolCalls()` lấy các tool call hoàn chỉnh.
- `getReasoning()` lấy các `ReasoningPart`.
- `getParts()` trả danh sách part theo thứ tự gốc.

Một message có part nhưng không có `TextPart` sẽ có `getText()` là chuỗi rỗng. `getText()` chỉ là `null` khi message không có part nào. Do đó, các trường hợp sau đều có thể cho kết quả text rỗng nhưng ý nghĩa rất khác nhau:

1. Assistant message chỉ chứa tool call.
2. Assistant message chỉ chứa media.
3. Assistant message chỉ chứa reasoning hoặc unknown part.
4. Message không có part.

Đừng dùng riêng `text == null` hoặc `text.isBlank()` để kết luận model không trả kết quả.

## 3. Kiểm tra toàn bộ ChatResponse trước khi sử dụng

`ChatResponse` chứa danh sách `Generation`. Mỗi generation đại diện cho một phương án đầu ra và có metadata riêng. Ứng dụng nên kiểm tra response, từng generation và output message trước khi lấy text.

Ví dụ đọc response theo hướng phòng thủ:

~~~java
ChatResponse response = chatClient.prompt()
    .user("Hãy kiểm tra đơn hàng ORD-2048.")
    .call()
    .chatResponse();

if (response == null || response.getResults().isEmpty()) {
    throw new IllegalStateException("Model không trả về generation.");
}

for (Generation generation : response.getResults()) {
    ChatGenerationMetadata metadata = generation.getMetadata();
    AssistantMessage output = generation.getOutput();

    if (metadata != null) {
        FinishReasonCategory category = metadata.getFinishReasonCategory();
        String rawReason = metadata.getFinishReason();
        // Ghi nhận category và rawReason vào telemetry đã loại bỏ dữ liệu nhạy cảm.
    }

    if (output == null) {
        // Ghi nhận generation không có assistant output.
        continue;
    }

    String text = output.getText();
    List<AssistantMessage.ToolCall> toolCalls = output.getToolCalls();
    List<Media> media = output.getMedia();
    List<ReasoningPart> reasoning = output.getReasoning();

    // Phân loại output trước khi quyết định xử lý.
}
~~~

Đây là khung minh họa; phần xử lý thực tế nên được tách thành các nhánh rõ ràng cho refusal, tool call, media và văn bản. Nếu ứng dụng chỉ cần một generation, có thể dùng `getResult()` sau khi đã xác minh danh sách kết quả không rỗng. Nếu provider trả nhiều candidate, hãy xác định chính sách chọn candidate thay vì mặc định bỏ qua các generation còn lại.

## 4. Dùng FinishReasonCategory để hiểu vì sao model dừng

Spring AI 2.1 chuẩn hóa finish reason thành `FinishReasonCategory`, đồng thời giữ raw finish reason theo tên provider:

| Category | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| `COMPLETED` | Model đã hoàn tất câu trả lời | Kiểm tra các part và sử dụng kết quả |
| `TRUNCATED` | Kết quả bị cắt bởi giới hạn độ dài hoặc token | Xem xét tăng giới hạn hoặc yêu cầu tiếp tục có kiểm soát |
| `TOOL_CALL` | Model yêu cầu gọi tool | Xác thực và xử lý tool call |
| `FILTERED` | Safety filter chặn hoặc model từ chối | Xử lý như một refusal/filter event |
| `OTHER` | Lý do provider riêng hoặc Spring AI chưa phân loại | Kiểm tra raw finish reason và metadata |
| `UNSPECIFIED` | Provider không cung cấp lý do | Dựa thêm vào part và trạng thái response |

Đọc category và raw reason từ metadata của generation:

~~~java
ChatGenerationMetadata metadata = generation.getMetadata();

if (metadata != null) {
    FinishReasonCategory category = metadata.getFinishReasonCategory();
    String providerReason = metadata.getFinishReason();

    if (category == FinishReasonCategory.FILTERED) {
        // Xử lý refusal hoặc safety filter.
    }
    else if (category == FinishReasonCategory.TRUNCATED) {
        // Đánh dấu kết quả chưa hoàn chỉnh.
    }
    else if (category == FinishReasonCategory.TOOL_CALL) {
        // Chuyển sang luồng xử lý công cụ.
    }
}
~~~

Tên raw finish reason có thể là `stop`, `end_turn`, `content_filter`, `refusal`, `SAFETY`, `length` hoặc một giá trị riêng của provider. Không nên viết logic chỉ dựa trên một chuỗi raw reason nếu ứng dụng hỗ trợ nhiều integration. Dùng category để phân loại chung, sau đó giữ raw reason để chẩn đoán.

`ChatResponse.hasFinishReasonCategory(...)` cho phép kiểm tra xem response có generation nào kết thúc trong category được chỉ định. Khi response có nhiều generation, cần đọc metadata của từng generation nếu muốn quyết định candidate nào được sử dụng.

## 5. Xử lý model từ chối trả lời

Refusal có thể được biểu diễn theo nhiều cách:

- Model trả một câu từ chối bằng văn bản.
- Provider đánh dấu refusal bằng metadata riêng.
- Safety filter chặn nội dung và trả response rỗng hoặc bị cắt.
- Guardrail advisor của ứng dụng tạo một refusal trước hoặc sau lời gọi model.

Không nên chỉ tìm các cụm từ như “Tôi không thể hỗ trợ” trong text. Một refusal có thể không có text hoặc có một marker riêng. Ngược lại, câu trả lời có chứa từ “không thể” chưa chắc là refusal.

### 5.1. Nhận biết refusal qua finish category

Với response có `FinishReasonCategory.FILTERED`, ứng dụng nên chuyển sang nhánh refusal/filter. Có thể ghi lại raw finish reason, provider/model, request id và mã tương quan để phục vụ quan sát.

~~~java
if (metadata != null
        && metadata.getFinishReasonCategory() == FinishReasonCategory.FILTERED) {
    String reason = metadata.getFinishReason();
    String refusalText = output.getText();

    // Trả thông báo phù hợp với chính sách sản phẩm.
    // Không parse refusal như dữ liệu nghiệp vụ được yêu cầu.
}
~~~

OpenAI Chat Completions có thể đánh dấu refusal bằng trường riêng dù finish reason thô là `stop`; Spring AI phân loại generation đó thành `FILTERED`. Vị trí metadata phụ thuộc integration: `OpenAiChatModel` và `OpenAiResponsesChatModel` không nhất thiết lưu refusal ở cùng đối tượng. Hãy dùng accessor/category và tài liệu của đúng model API, không giả định mọi provider dùng cùng metadata key.

### 5.2. Refusal từ Guardrail Advisor

Guardrail có thể từ chối request trước khi kết quả được dùng như câu trả lời của model. Trong Spring AI 2.1, refusal do guardrail có thể được đánh dấu bằng `GuardrailRefusal`; `GuardrailRefusal.isRefusal(chatResponse)` giúp phân biệt response refusal với câu trả lời thông thường.

Khi dùng `ChatClient.entity(...)`, một refusal hoặc response bị filter không chuyển đổi được thành DTO sẽ tạo `ContentFilteredException`. Refusal của guardrail có thể xuất hiện dưới dạng `GuardrailRefusalException`, là lớp con của `ContentFilteredException`.

~~~java
try {
    SupportDecision decision = chatClient.prompt()
        .user("Đánh giá yêu cầu hỗ trợ này.")
        .call()
        .entity(SupportDecision.class);
}
catch (ContentFilteredException ex) {
    String finishReason = ex.getFinishReason();
    String returnedText = ex.getText();

    // Chuyển sang trạng thái bị từ chối hoặc bị lọc.
    // Không coi đây là lỗi deserialize thông thường.
}
~~~

`entity(...)` ném `ContentFilteredException` khi generation thuộc category `FILTERED` và text rỗng hoặc không chuyển đổi được. Nếu response filtered vẫn chuyển đổi thành công, entity có thể được trả về như bình thường.

Nếu cần lấy cả response và entity mà không ném exception trong trường hợp filtered, có thể dùng `responseEntity(...)`; khi đó entity là `null` và ứng dụng kiểm tra finish reason từ response. Các phương thức `content()`, `chatResponse()` và streaming trả response theo dữ liệu provider đã gửi.

### 5.3. Không retry refusal như lỗi mạng

Refusal thường là quyết định nội dung hoặc chính sách, không phải lỗi tạm thời. Retry cùng prompt nhiều lần có thể tạo thêm chi phí và không giải quyết được nguyên nhân. Chỉ thử lại khi ứng dụng đã sửa đầu vào hợp lệ, chọn luồng xử lý khác hoặc có chính sách cho phép. Không tự động biến đổi prompt để né safety filter.

## 6. Nhận diện tool call khi text rỗng

Một response chỉ có `ToolCallPart` là bước hợp lệ trong quy trình tool calling. Model đang yêu cầu ứng dụng thực hiện một thao tác, chẳng hạn tra cứu đơn hàng hoặc lấy dữ liệu tồn kho.

Ví dụ kiểm tra tool call:

~~~java
AssistantMessage output = generation.getOutput();

if (!output.getToolCalls().isEmpty()) {
    for (AssistantMessage.ToolCall toolCall : output.getToolCalls()) {
        String toolName = toolCall.name();
        String arguments = toolCall.arguments();

        // Kiểm tra tool có nằm trong allowlist.
        // Parse và validate arguments.
        // Kiểm tra quyền của người dùng trước khi thực thi.
    }
}
~~~

Tool call là yêu cầu do assistant tạo ra, chưa phải kết quả tool và chưa phải câu trả lời cuối cùng. Sau khi thực thi tool, ứng dụng cần gửi kết quả theo đúng vai trò tool result để model có thể tạo phản hồi tiếp theo.

Trong Spring AI 2.1, gọi trực tiếp `ChatModel` không tự thực thi tool loop; caller chịu trách nhiệm xử lý tool call và gửi lượt tiếp theo. `ChatClient` có thể sử dụng `ToolCallingAdvisor` để điều phối vòng gọi công cụ. Dù dùng cách nào, server phải kiểm tra danh tính, quyền, tên tool, arguments và side effect. Không thực thi một phần tool call đang được stream.

## 7. Xử lý kết quả phi văn bản

### 7.1. MediaPart: ảnh, audio, video và tài liệu

Một số model có thể trả media thay vì văn bản, hoặc trả media xen kẽ với text. Spring AI biểu diễn nội dung này bằng `MediaPart`, bên trong chứa đối tượng `Media`. Ứng dụng có thể đọc các media qua `AssistantMessage.getMedia()` hoặc duyệt `getParts()` để giữ đúng thứ tự giữa text và media.

Ví dụ phân loại part:

~~~java
AssistantMessage output = generation.getOutput();

for (MessagePart part : output.getParts()) {
    if (part instanceof TextPart textPart) {
        String text = textPart.text();
        // Chuyển text qua luồng hiển thị văn bản.
    }
    else if (part instanceof MediaPart mediaPart) {
        Media media = mediaPart.media();
        // Xử lý theo MIME type và loại media.
    }
    else if (part instanceof ToolCallPart toolCallPart) {
        // Đưa tool call vào bộ điều phối đã xác thực.
    }
    else if (part instanceof ReasoningPart reasoningPart) {
        // Chỉ xử lý summary/metadata được phép sử dụng.
    }
    else if (part instanceof UnknownPart unknownPart) {
        // Giữ dữ liệu theo chính sách provider; không hiển thị trực tiếp.
    }
}
~~~

Media cần được xử lý theo MIME type và chính sách sản phẩm:

- Ảnh có thể được lưu hoặc chuyển đến thành phần hiển thị ảnh.
- Audio có thể cần phát qua player hoặc chuyển đến pipeline xử lý âm thanh.
- Video hoặc tài liệu có thể cần lưu trữ, trích xuất hoặc chuyển đến viewer phù hợp.
- File lớn cần giới hạn dung lượng, xác thực MIME thực tế và kiểm soát thời gian lưu.

Không giả định mọi provider trả cùng định dạng media hoặc cùng cách truy cập dữ liệu. Hãy kiểm tra model có hỗ trợ modality đó không, giới hạn payload và cách integration biểu diễn nội dung. Khi ghi media ra file hoặc đưa lên storage, dùng tên file do ứng dụng tạo và không tin tên file hoặc URL do model trả về.

### 7.2. ReasoningPart

Một số model trả phần reasoning hoặc summary reasoning riêng với câu trả lời. Spring AI 2.1 biểu diễn nội dung này bằng `ReasoningPart`, có thể chứa text, summary, cờ redacted và payload riêng của provider.

Reasoning không phải mặc định là câu trả lời dành cho người dùng. Không đưa nội dung reasoning nội bộ vào giao diện, log hoặc hệ thống phân tích tùy tiện. Nếu provider cung cấp summary được phép sử dụng, hãy áp dụng chính sách hiển thị và lưu trữ riêng. Một `ReasoningPart` bị redacted có thể không có text nhưng vẫn mang payload cần thiết để replay hội thoại với đúng provider.

### 7.3. UnknownPart

`UnknownPart` giữ một block dữ liệu mà Spring AI chưa có kiểu chuẩn tương ứng. Ví dụ provider có thể trả server-side tool result, executable code, citation block hoặc một loại nội dung mới.

Ứng dụng nên:

1. Nhận diện rằng response có dữ liệu chưa chuẩn hóa.
2. Không ép block đó thành văn bản người dùng.
3. Không thực thi nội dung raw JSON hoặc code.
4. Chỉ lưu hoặc replay nếu integration và nghiệp vụ yêu cầu.
5. Giữ payload riêng của provider đúng ranh giới, tránh chuyển nó sang provider khác như thể dữ liệu portable.

`UnknownPart` giúp không làm mất dữ liệu provider trả về, nhưng không có nghĩa ứng dụng hiểu hoặc có thể sử dụng an toàn dữ liệu đó.

## 8. Xử lý streaming khi chunk không có text

Trong streaming, các chunk có thể lần lượt chứa text, reasoning, media hoặc tool call. Một chunk không có text không nhất thiết là lỗi. Đặc biệt trong Spring AI 2.1, chunk có thể chứa `ReasoningPart` hoặc `ToolCallPart` partial; `getText()` trên chunk có thể là chuỗi rỗng dù luồng vẫn đang diễn ra bình thường.

Khi xử lý stream:

- Phân loại part thay vì giả định mọi chunk là text.
- Không hiển thị reasoning hoặc raw provider payload cho người dùng.
- Không thực thi tool call khi mới nhận delta tên hoặc arguments.
- Theo dõi lỗi giữa luồng, hủy subscription và trạng thái hoàn tất.
- Tổng hợp các part cần thiết trước khi lưu một message hoàn chỉnh.

Spring AI cung cấp `MessageAggregator` để ghép các part partial thành message hoàn chỉnh. Với `ChatClient`, `.stream().content()` chỉ đưa các phần văn bản ra; các chunk chỉ có reasoning hoặc tool call không tạo text chunk. Nếu ứng dụng cần xử lý media, tool call hoặc metadata, hãy dùng luồng `ChatResponse` và kiểm tra các part.

Không dùng số chunk hoặc độ dài text chunk để kết luận model đã hoàn tất. Kết quả cuối cùng cần dựa trên tín hiệu hoàn tất của stream và metadata tương ứng. Một refusal có thể được provider phân tán qua nhiều chunk, nên category trên một chunk đơn lẻ không luôn đại diện cho toàn bộ lượt gọi.

## 9. Xây dựng trạng thái kết quả ở tầng ứng dụng

Một ứng dụng thường cần trạng thái ổn định hơn các chuỗi finish reason riêng provider. Có thể ánh xạ response thành các trạng thái nghiệp vụ:

| Trạng thái ứng dụng | Điều kiện gợi ý | Hành động |
| --- | --- | --- |
| `ANSWERED` | Có text hợp lệ và generation hoàn tất | Kiểm tra rồi hiển thị/lưu |
| `TOOL_REQUESTED` | Có tool call hoàn chỉnh hoặc category `TOOL_CALL` | Chuyển cho tool dispatcher |
| `MEDIA_RETURNED` | Có media part được hỗ trợ | Chuyển đến media handler |
| `REFUSED` | Category `FILTERED` hoặc refusal guardrail đã xác định | Trả thông báo chính sách |
| `TRUNCATED` | Category `TRUNCATED` | Đánh dấu chưa hoàn chỉnh hoặc tiếp tục theo chính sách |
| `NON_TEXT_RESULT` | Có reasoning/unknown/part khác nhưng không có text hiển thị | Chuyển đến handler tương ứng hoặc lưu có kiểm soát |
| `EMPTY_UNCLASSIFIED` | Không có text, part hữu ích hoặc category giải thích | Ghi nhận bất thường và kiểm tra provider |
| `FAILED` | Lời gọi ném exception do mạng, timeout, cấu hình hoặc provider | Xử lý lỗi kỹ thuật |

Không nhất thiết phải dùng đúng tên enum này; đây là ví dụ về cách tách trạng thái nghiệp vụ khỏi chi tiết provider. Một response có thể chứa nhiều loại part, ví dụ text cùng tool call hoặc text cùng media. Khi đó, trạng thái cần hỗ trợ tổ hợp thay vì ép mọi response vào một nhánh duy nhất.

## 10. Ví dụ một bộ phân loại response đơn giản

Có thể bắt đầu bằng một hàm phân loại để tránh rải logic kiểm tra text rỗng trong nhiều service. Vì một message có thể chứa text cùng media hoặc tool call, ví dụ dưới đây trả về nhiều nhãn thay vì ép response vào một loại duy nhất:

~~~java
enum ModelOutputKind {
    TEXT,
    TOOL_CALL,
    MEDIA,
    FILTERED,
    TRUNCATED,
    OTHER_NON_TEXT,
    EMPTY
}

EnumSet<ModelOutputKind> classify(Generation generation) {
    EnumSet<ModelOutputKind> kinds = EnumSet.noneOf(ModelOutputKind.class);
    ChatGenerationMetadata metadata = generation.getMetadata();
    AssistantMessage output = generation.getOutput();

    if (metadata != null) {
        FinishReasonCategory category = metadata.getFinishReasonCategory();
        if (category == FinishReasonCategory.FILTERED) {
            kinds.add(ModelOutputKind.FILTERED);
        }
        if (category == FinishReasonCategory.TRUNCATED) {
            kinds.add(ModelOutputKind.TRUNCATED);
        }
        if (category == FinishReasonCategory.TOOL_CALL) {
            kinds.add(ModelOutputKind.TOOL_CALL);
        }
    }

    if (output == null) {
        if (kinds.isEmpty()) {
            kinds.add(ModelOutputKind.EMPTY);
        }
        return kinds;
    }

    if (output.getText() != null && !output.getText().isBlank()) {
        kinds.add(ModelOutputKind.TEXT);
    }
    if (!output.getToolCalls().isEmpty()) {
        kinds.add(ModelOutputKind.TOOL_CALL);
    }
    if (!output.getMedia().isEmpty()) {
        kinds.add(ModelOutputKind.MEDIA);
    }
    if (!output.getReasoning().isEmpty()
            || output.getParts().stream().anyMatch(part ->
                part instanceof UnknownPart || part instanceof ToolResultPart)) {
        kinds.add(ModelOutputKind.OTHER_NON_TEXT);
    }
    if (kinds.isEmpty()) {
        kinds.add(ModelOutputKind.EMPTY);
    }
    return kinds;
}
~~~

Đây chỉ là bộ phân loại khởi đầu. Ví dụ cần import `EnumSet`; ứng dụng production có thể mở rộng thêm các nhãn riêng và quy tắc ưu tiên của domain. Cũng cần phân biệt response không có generation với generation có output rỗng. Không dùng enum ví dụ này thay cho finish reason và metadata gốc.

## 11. Kiểm thử các trường hợp đặc biệt

Unit test không cần gọi model thật để kiểm tra logic phân loại. Có thể dựng các `Generation` và `ChatResponse` giả lập với những tình huống đại diện:

- Generation có text thông thường và finish category `COMPLETED`.
- Generation không có text nhưng có tool call.
- Generation không có text nhưng có media part.
- Generation có reasoning hoặc unknown part nhưng không có text.
- Generation có text rỗng và category `FILTERED`.
- Generation có text bị cắt và category `TRUNCATED`.
- Response không có generation.
- Response có nhiều generation với category khác nhau.
- Streaming có chunk chỉ chứa reasoning, tool-call delta hoặc media.

Với `ChatClient.entity(...)`, kiểm tra cả trường hợp response bị filter và converter không thể chuyển text thành DTO. Xác minh ứng dụng bắt `ContentFilteredException` và không coi nó là lỗi JSON thông thường. Nếu dùng `responseEntity(...)`, kiểm tra entity null và vẫn đọc được response metadata.

Evaluation test với provider thật nên dùng prompt đại diện, kiểm tra refusal, output rỗng và media theo khả năng model. Không khẳng định một prompt luôn trả cùng text; thay vào đó kiểm tra category, loại part, schema, trạng thái và hành vi của ứng dụng.

## 12. Quan sát và log an toàn

Khi điều tra response rỗng hoặc phi văn bản, nên ghi nhận những dữ liệu vận hành cần thiết:

- Provider, model id và phiên bản cấu hình.
- Request/correlation id nếu provider cung cấp.
- Finish reason raw và finish category.
- Số generation và loại message part.
- Token usage, latency và trạng thái hoàn tất.
- Nhóm exception nếu lời gọi thất bại.

Tránh ghi toàn bộ prompt, response refusal, media payload, reasoning hoặc `UnknownPart` vào log mặc định. Các nội dung này có thể chứa dữ liệu cá nhân, bí mật hoặc payload cần được replay nguyên vẹn. Nếu cần lưu để điều tra, hãy giới hạn quyền truy cập, che dữ liệu nhạy cảm và đặt thời hạn lưu.

## 13. Những lỗi thường gặp

| Cách xử lý sai | Vì sao sai | Cách làm phù hợp |
| --- | --- | --- |
| Text rỗng nghĩa là model thất bại | Có thể là tool call, media hoặc reasoning | Đọc message parts và finish category |
| Mọi finish reason `stop` đều là hoàn tất | Một số provider dùng `stop` cho refusal hoặc tool call | Dùng category do integration phân loại |
| Parse refusal thành DTO | Refusal không phải entity được yêu cầu | Kiểm tra `FILTERED` trước khi chuyển đổi |
| Retry mọi response rỗng | Refusal và tool call không phải lỗi tạm thời | Phân loại response trước khi retry |
| Chỉ đọc `getText()` | Bỏ qua media, tool call, reasoning và unknown block | Duyệt `getParts()` khi cần xử lý đầy đủ |
| Hiển thị mọi part cho người dùng | Reasoning và raw provider block không phải nội dung UI | Chọn loại part được phép hiển thị |
| Thực thi tool call ngay khi nhận chunk | Chunk có thể chỉ là delta chưa hoàn chỉnh | Chờ tool call hoàn chỉnh, validate và kiểm tra quyền |
| Coi UnknownPart là JSON nghiệp vụ | Đây là payload provider-specific chưa được hiểu | Giữ nguyên hoặc bỏ qua theo chính sách |

## 14. Quy trình xử lý response đề xuất

Khi nhận kết quả từ `ChatModel` hoặc `ChatClient`, có thể đi theo thứ tự:

1. Phân biệt exception kỹ thuật với response được provider trả về.
2. Kiểm tra `ChatResponse` có generation hay không.
3. Với từng generation, đọc `FinishReasonCategory` và raw finish reason.
4. Kiểm tra `AssistantMessage` và duyệt các `MessagePart`.
5. Xử lý `FILTERED`, tool call, media và truncated trước khi coi text là câu trả lời hoàn chỉnh.
6. Validate text hoặc DTO theo quy tắc nghiệp vụ.
7. Lưu metadata cần thiết và log đã loại bỏ dữ liệu nhạy cảm.
8. Trả trạng thái rõ ràng cho tầng giao diện hoặc workflow.

Với cách tiếp cận này, nội dung rỗng không còn là một lỗi mơ hồ. Ứng dụng có thể phân biệt refusal, yêu cầu tool, media output, kết quả chưa hoàn chỉnh và response bất thường; từ đó xử lý từng tình huống theo đúng ngữ nghĩa của Spring AI và provider.

## 15. Tài liệu tham khảo

- [Spring AI Reference — Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html): `ChatResponse`, `Generation`, message parts và các accessor của `AssistantMessage`.
- [Spring AI Reference — ChatClient Responses and Streaming](https://docs.spring.io/spring-ai/reference/api/chatclient.html): finish reason categories, xử lý response bị filter, `ContentFilteredException`, `entity()` và `responseEntity()`.
- [Spring AI Reference — Guardrails](https://docs.spring.io/spring-ai/reference/resilience/guardrails.html): guardrail refusal, `GuardrailRefusal` và `GuardrailRefusalException`.
- [Spring AI Reference — OpenAI Responses API](https://docs.spring.io/spring-ai/reference/api/chat/openai-responses-chat.html): refusal, reasoning, media và unknown output items.
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): thay đổi message parts và streaming trong Spring AI 2.1.

Các chi tiết về `MessagePart`, finish category và xử lý `ContentFilteredException` trong bài dựa trên Spring AI 2.1.0. Với dòng 1.x hoặc phiên bản khác, hãy kiểm tra Javadoc và upgrade notes vì cấu trúc message, metadata và cách phân loại response có thể khác.
