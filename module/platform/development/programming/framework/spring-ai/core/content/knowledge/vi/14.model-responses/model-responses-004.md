# Lý do kết thúc và phát hiện đầu ra bị cắt ngắn

Một lời gọi model hoàn tất về mặt kỹ thuật chưa chắc đã tạo ra câu trả lời đầy đủ. Mô hình có thể dừng vì đã trả lời xong, chạm giới hạn token đầu ra, gặp stop sequence, chuyển sang yêu cầu gọi công cụ hoặc bị provider kết thúc vì một chính sách khác. Nếu ứng dụng chỉ lấy chuỗi văn bản rồi hiển thị, người dùng có thể không biết câu trả lời đã bị cắt giữa chừng.

Spring AI cung cấp metadata trong kết quả chat để ứng dụng kiểm tra lý do kết thúc (finish reason). Kết hợp metadata này với giới hạn token đã cấu hình, usage và kiểm tra cấu trúc nội dung, ứng dụng có thể phát hiện nhiều trường hợp đầu ra không hoàn chỉnh và chọn cách xử lý phù hợp.

Bài học này hướng dẫn đọc finish reason từ `Generation`, phân biệt các kiểu kết thúc, nhận biết truncation trong cả chế độ `call()` và streaming, khắc phục đầu ra bị cắt ngắn và kiểm thử hành vi đó trong ứng dụng Spring Boot.

Sau bài học, bạn có thể:

- Giải thích finish reason và vị trí metadata trong `ChatResponse`.
- Đọc finish reason từ `ChatGenerationMetadata`.
- Phân biệt kết thúc bình thường, chạm giới hạn token, tool call và kết thúc do chính sách.
- Phát hiện đầu ra có khả năng bị cắt ngắn bằng metadata và kiểm tra nội dung.
- Phân biệt model truncation với lỗi mạng hoặc hủy streaming.
- Điều chỉnh giới hạn output, chia nhỏ tác vụ và tiếp tục sinh có kiểm soát.
- Ghi log và kiểm thử trường hợp kết quả không hoàn chỉnh.

## 1. Finish reason là gì?

Finish reason là thông tin cho biết vì sao model hoặc provider kết thúc một lần sinh. Spring AI có thể đưa thông tin này vào metadata của từng `Generation`, thường thông qua `ChatGenerationMetadata`.

Một cấu trúc phản hồi khái quát:

~~~text
ChatResponse
├── results: List<Generation>
│   └── Generation
│       ├── output: AssistantMessage
│       └── metadata: ChatGenerationMetadata
│           └── finishReason
└── metadata: ChatResponseMetadata
    └── usage, model và thông tin cấp response
~~~

Finish reason gắn với một generation/candidate vì mỗi phương án có thể kết thúc theo cách riêng. Usage thường thuộc metadata cấp response. Khi có nhiều generation, không nên lấy finish reason của candidate đầu tiên rồi áp dụng cho tất cả candidate còn lại.

Không có một danh sách finish reason thống nhất cho mọi provider. Tên và cách diễn giải phụ thuộc API của dịch vụ, model và phiên bản integration. Spring AI cung cấp điểm truy cập chung, nhưng ứng dụng vẫn cần biết các giá trị mà provider đang dùng trả về.

## 2. Các lý do kết thúc thường gặp

Các tên dưới đây là những giá trị hoặc cách diễn đạt thường gặp ở API model; chúng chỉ mang tính minh họa, không phải enum dùng chung cho tất cả provider:

| Nhóm lý do | Ví dụ giá trị thô từ provider | Ý nghĩa có thể có |
|---|---|---|
| Kết thúc bình thường | `stop`, `end_turn`, `completed` | Model đã kết thúc lượt sinh theo điều kiện thông thường. |
| Chạm giới hạn đầu ra | `length`, `max_tokens`, `MAX_TOKENS` | Model dừng vì đạt giới hạn token đầu ra hoặc giới hạn tương ứng. |
| Yêu cầu gọi công cụ | `tool_calls`, `function_call` | Model kết thúc phần sinh hiện tại để yêu cầu ứng dụng thực thi công cụ. |
| Bộ lọc/chính sách | `content_filter`, `safety`, `refusal` | Provider kết thúc hoặc giới hạn nội dung theo chính sách an toàn. |
| Khác/không xác định | `other`, giá trị riêng của provider hoặc `null` | Không đủ thông tin để kết luận từ finish reason. |

Một số provider dùng chuỗi khác, thay đổi tên theo phiên bản hoặc không trả trường này trong một số trường hợp. Hãy ghi nhận giá trị thô và đối chiếu tài liệu provider đang cấu hình.

**Kết thúc bình thường không đồng nghĩa với câu trả lời đúng.** Tương tự, finish reason báo giới hạn token là dấu hiệu mạnh của truncation nhưng vẫn cần xem output và yêu cầu của tác vụ để quyết định cách khôi phục.

### 2.1. Danh mục chuẩn hóa trong các phiên bản Spring AI có hỗ trợ

Ở các phiên bản Spring AI cung cấp `FinishReasonCategory`, ứng dụng có thể đọc cả raw finish reason của provider và category đã được chuẩn hóa:

| `FinishReasonCategory` | Ý nghĩa |
|---|---|
| `COMPLETED` | Model hoàn tất lượt trả lời theo cách thông thường. |
| `TRUNCATED` | Đầu ra bị dừng do giới hạn độ dài hoặc token. |
| `TOOL_CALL` | Model yêu cầu ứng dụng gọi công cụ. |
| `FILTERED` | Bộ lọc an toàn dừng nội dung hoặc model từ chối yêu cầu. |
| `OTHER` | Lý do riêng hoặc chưa được Spring AI ánh xạ sang nhóm phổ biến. |
| `UNSPECIFIED` | Provider không cung cấp lý do hoặc không thể xác định. |

Ví dụ:

~~~java
ChatResponse response = chatClient.prompt()
    .user("Tóm tắt tài liệu theo các mục bắt buộc.")
    .call()
    .chatResponse();

Generation generation = response.getResult();
ChatGenerationMetadata metadata = generation.getMetadata();

String rawReason = metadata.getFinishReason();
FinishReasonCategory category = metadata.getFinishReasonCategory();

if (category == FinishReasonCategory.TRUNCATED) {
    // Kiểm tra nội dung và chọn chiến lược khôi phục.
}
~~~

Có thể kiểm tra toàn bộ response bằng `response.hasFinishReasonCategory(...)` nếu phiên bản đang dùng cung cấp API này. Category chuẩn hóa giúp giảm việc tự ánh xạ chuỗi ở từng ứng dụng. Vẫn nên giữ raw reason để truy vết và phục vụ trường hợp provider bổ sung giá trị mới.

Không suy ra category chỉ từ raw string nếu Spring AI đã cung cấp category. Một số provider có thêm thông tin ngoài finish reason: ví dụ refusal có thể được báo qua metadata riêng dù raw reason trông giống kết thúc bình thường; một số provider cũng có thể trả raw stop khi thực tế đang yêu cầu tool. Adapter của Spring AI có thể dùng toàn bộ response để phân loại chính xác hơn.

Nếu phiên bản Spring AI của dự án chưa có `FinishReasonCategory`, hãy dùng raw finish reason và một lớp ánh xạ riêng như phần 7. Luôn xác minh API có trong dependency thực tế trước khi áp dụng ví dụ.

## 3. Đọc finish reason từ ChatResponse

Khi gọi `ChatModel`, ứng dụng nhận `ChatResponse`, lấy một `Generation` rồi đọc metadata:

~~~java
ChatResponse response = chatModel.call(prompt);

if (response == null || response.getResult() == null) {
    throw new IllegalStateException("Model không trả về generation");
}

Generation generation = response.getResult();
ChatGenerationMetadata metadata = generation.getMetadata();

String finishReason = metadata == null
    ? null
    : metadata.getFinishReason();

AssistantMessage output = generation.getOutput();
String text = output == null ? null : output.getText();

log.info("Model finish reason: {}", finishReason);
~~~

`getResult()` là cách tiện lợi để lấy generation đầu tiên. Nếu ứng dụng cần xử lý tất cả candidate, hãy duyệt `response.getResults()` và đọc metadata riêng của từng generation.

Với `ChatClient`, có thể lấy response đầy đủ thay vì chỉ lấy text:

~~~java
ChatResponse response = chatClient.prompt()
    .user("Giải thích cách phát hiện output bị cắt ngắn.")
    .call()
    .chatResponse();

Generation generation = response.getResult();
String finishReason = generation == null
    || generation.getMetadata() == null
        ? null
        : generation.getMetadata().getFinishReason();
~~~

Khi chỉ gọi `call().content()`, ứng dụng nhận phần text thuận tiện nhưng không giữ cấu trúc ChatResponse để kiểm tra finish reason. Nếu logic nghiệp vụ cần xác định kết quả hoàn chỉnh hay chưa, hãy dùng `chatResponse()` hoặc API tương đương của phiên bản Spring AI đang sử dụng.

## 4. Phân biệt finish reason với usage và giới hạn output

Finish reason cho biết nguyên nhân kết thúc theo báo cáo của provider. Usage cho biết lượng token đã sử dụng. Giới hạn output là cấu hình ứng dụng hoặc provider đặt cho request. Ba thông tin này bổ trợ cho nhau:

| Thông tin | Nguồn | Cách sử dụng |
|---|---|---|
| Finish reason | Metadata của generation | Nhận biết model báo dừng do giới hạn, stop sequence, tool call hoặc chính sách. |
| Completion/output tokens | Usage metadata của response | So sánh mức sử dụng với giới hạn output đã cấu hình. |
| Max output tokens | Cấu hình request/model/provider | Biết ngưỡng mà model có thể chạm tới. |
| Context window | Đặc tả model/provider | Xác định tổng ngân sách cho prompt và output. |

Ví dụ đọc usage khi provider có trả:

~~~java
ChatResponseMetadata responseMetadata = response.getMetadata();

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

Không phải provider nào cũng trả usage đầy đủ. Một số trường có thể là `null`, được cập nhật ở event cuối của streaming hoặc có cách tính riêng. Ứng dụng cần xử lý metadata thiếu mà không giả định rằng số token bằng không.

Khi completion token bằng đúng giới hạn đã cấu hình, đây là dấu hiệu đáng kiểm tra. Tuy nhiên, không phải mọi lần dùng hết đúng số token đều chứng minh nội dung bị cắt; cần kết hợp finish reason và kiểm tra nội dung.

## 5. Đầu ra bị cắt ngắn là gì?

Truncation xảy ra khi nội dung được sinh dừng trước khi hoàn tất yêu cầu. Có thể chia thành hai nhóm:

- **Model-side truncation:** model dừng do giới hạn output token, stop sequence hoặc quy tắc của provider.
- **Transport/application interruption:** luồng bị mất do timeout, lỗi mạng, client disconnect, ứng dụng hủy subscription hoặc giới hạn ở tầng HTTP.

Hai trường hợp này có cách khắc phục khác nhau. Nếu provider báo `length`, cần xem lại ngân sách token hoặc phạm vi tác vụ. Nếu stream phát lỗi mạng giữa chừng, cần điều tra kết nối, timeout và cancellation. Không nên gộp mọi trường hợp nội dung ngắn thành “model bị cắt”.

Ví dụ đầu ra có thể bị cắt:

~~~text
Yêu cầu: Liệt kê và giải thích 10 bước triển khai.

Đầu ra:
1. Phân tích yêu cầu...
2. Chuẩn bị môi trường...
3. Cấu hình dependency...
4. Xây dựng service...
5. Viết kiểm thử...
~~~

Nếu model dừng sau bước 5 dù yêu cầu có 10 bước, ứng dụng cần kiểm tra finish reason, usage và trạng thái luồng trước khi coi đây là câu trả lời hoàn chỉnh.

## 6. Các dấu hiệu nhận biết output có thể chưa hoàn chỉnh

Không nên chỉ dựa vào việc câu cuối thiếu dấu chấm. Cần kết hợp các dấu hiệu:

| Dấu hiệu | Mức ý nghĩa | Cách xác minh |
|---|---|---|
| Finish reason cho biết đạt giới hạn | Mạnh | Đối chiếu giá trị thô với tài liệu provider. |
| Completion token chạm max output đã cấu hình | Mạnh nhưng chưa đủ | Kiểm tra thêm finish reason và nội dung. |
| JSON/XML/code block chưa đóng hoặc parse thất bại | Mạnh với đầu ra có cấu trúc | Parse, validate schema hoặc biên dịch trong môi trường kiểm thử an toàn. |
| Danh sách/bảng dừng giữa chừng dù có số lượng yêu cầu | Có ích | Kiểm tra số mục và yêu cầu ban đầu. |
| Câu cuối dừng giữa câu hoặc giữa đoạn code | Có ích nhưng mang tính heuristic | Đối chiếu finish reason, usage và cấu trúc. |
| Luồng phát error/cancel thay vì complete | Rõ ràng về transport | Kiểm tra lỗi Reactor, mạng và client disconnect. |

Một câu trả lời có thể kết thúc bằng dấu chấm nhưng vẫn thiếu phần quan trọng. Ngược lại, một đoạn văn kết thúc không có dấu chấm chưa chắc bị cắt. Cách đáng tin cậy hơn là kiểm tra điều kiện hoàn thành cụ thể của tác vụ.

Ví dụ:

- Tác vụ yêu cầu 5 trường JSON: xác minh đủ 5 trường, đúng kiểu và parse được.
- Tác vụ yêu cầu 10 mục: đếm mục và xác nhận không thiếu phần kết.
- Tác vụ yêu cầu giải thích kèm ví dụ: kiểm tra cả phần giải thích lẫn ví dụ.
- Tác vụ tạo code: kiểm tra cấu trúc, compile và test trong môi trường phù hợp.
- Tác vụ hỏi đáp theo tài liệu: xác minh các kết luận và trích dẫn đều có căn cứ.

## 7. Ánh xạ raw finish reason khi chưa có category chuẩn hóa

Với phiên bản chưa cung cấp `FinishReasonCategory`, tên finish reason phụ thuộc provider nên việc diễn giải cần được tập trung vào một lớp riêng thay vì rải các chuỗi so sánh trong toàn ứng dụng. Nếu phiên bản đã có category chuẩn hóa, ưu tiên dùng category do Spring AI/provider integration cung cấp.

Ví dụ minh họa:

~~~java
public enum GenerationEndStatus {
    NORMAL,
    OUTPUT_LIMIT,
    TOOL_HANDOFF,
    POLICY_STOP,
    UNKNOWN
}

public class FinishReasonClassifier {

    public GenerationEndStatus classify(String rawReason) {
        if (rawReason == null || rawReason.isBlank()) {
            return GenerationEndStatus.UNKNOWN;
        }

        String reason = rawReason.trim().toLowerCase(Locale.ROOT);

        return switch (reason) {
            case "stop", "end_turn", "completed" ->
                GenerationEndStatus.NORMAL;
            case "length", "max_tokens", "max_output_tokens" ->
                GenerationEndStatus.OUTPUT_LIMIT;
            case "tool_calls", "function_call" ->
                GenerationEndStatus.TOOL_HANDOFF;
            case "content_filter", "safety", "refusal" ->
                GenerationEndStatus.POLICY_STOP;
            default -> GenerationEndStatus.UNKNOWN;
        };
    }
}
~~~

Đây là bảng ánh xạ tương thích minh họa, không phải danh sách đầy đủ hay chuẩn chung. Hãy bổ sung giá trị thực tế từ provider đang dùng và giữ lại raw finish reason để điều tra khi provider thêm giá trị mới. Không biến `UNKNOWN` thành `NORMAL`; thiếu metadata không chứng minh rằng câu trả lời hoàn chỉnh. Việc tự ánh xạ chuỗi cũng có thể bỏ sót thông tin provider-specific như refusal metadata hoặc tool call được nhận diện từ cấu trúc response.

## 8. Quy trình phát hiện kết quả bị cắt ngắn

Một quy trình kiểm tra có thể gồm:

1. Xác nhận response và generation tồn tại.
2. Đọc raw finish reason của từng generation.
3. Đọc usage và so sánh với giới hạn output của request nếu có.
4. Kiểm tra nội dung theo yêu cầu của tác vụ.
5. Với JSON/DTO, parse và validate schema.
6. Với danh sách hoặc cấu trúc có số lượng, xác nhận đủ mục.
7. Với streaming, phân biệt `onComplete`, `onError` và `cancel`.
8. Gán trạng thái kết quả như `COMPLETE`, `TRUNCATED`, `TOOL_PENDING`, `POLICY_STOP` hoặc `INTERRUPTED`.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Nhận ChatResponse hoặc stream"] --> B["Kiểm tra Generation/output"]
    B --> C["Đọc finish reason và usage"]
    C --> D{"Có dấu hiệu chạm giới hạn?"}
    D -->|Có| E["Kiểm tra nội dung và yêu cầu"]
    D -->|Không / không rõ| F["Kiểm tra cấu trúc và điều kiện hoàn thành"]
    E --> G{"Nội dung thiếu hoặc lỗi cấu trúc?"}
    F --> G
    G -->|Có| H["Đánh dấu TRUNCATED hoặc INCOMPLETE"]
    G -->|Không| I["Đánh giá trạng thái kết thúc khác"]
    I --> J["COMPLETE / TOOL_PENDING / POLICY_STOP / UNKNOWN"]
    H --> K["Chọn cách khôi phục phù hợp"]
~~~

Việc phân loại phải phù hợp với nghiệp vụ. Ví dụ, `TOOL_HANDOFF` không phải truncation: model đang yêu cầu ứng dụng thực thi công cụ. `POLICY_STOP` cũng cần được xử lý theo chính sách, không phải tăng token để cố vượt qua bộ lọc.

## 9. Khắc phục khi model chạm giới hạn output

Khi finish reason cho biết output chạm giới hạn, có một số hướng xử lý:

### 9.1. Tăng giới hạn output phù hợp

Nếu tác vụ thực sự cần câu trả lời dài hơn, tăng giới hạn output trong chat options hoặc cấu hình provider. Tên tham số và mức tối đa phụ thuộc integration và model.

Không tăng vô hạn. Cần kiểm tra:

- Model có hỗ trợ mức output mới không?
- Tổng input token và output token có nằm trong context window không?
- Chi phí và thời gian phản hồi có chấp nhận được không?
- Provider có giới hạn riêng theo tài khoản hoặc deployment không?

### 9.2. Giảm context không cần thiết

Nếu tổng context gần chạm giới hạn, hãy loại bỏ tài liệu trùng, lịch sử ít liên quan và phần mô tả không cần thiết. Giữ lại các dữ kiện, điều kiện và ngoại lệ có ảnh hưởng đến kết luận.

Giảm input có thể tạo thêm ngân sách cho output trong giới hạn context tổng. Tuy nhiên, không cắt mất bằng chứng cần thiết chỉ để câu trả lời dài hơn.

### 9.3. Chia tác vụ thành các phần nhỏ

Thay vì yêu cầu “viết toàn bộ tài liệu triển khai”, có thể chia thành các phần có tiêu chí hoàn thành rõ ràng: kiến trúc, cấu hình, service, kiểm thử và vận hành. Với danh sách dài, dùng phân trang hoặc yêu cầu một nhóm mục mỗi lần.

Chia nhỏ giúp giới hạn độ dài mỗi lần sinh và dễ xác minh hơn. Ứng dụng cần giữ trạng thái các phần đã hoàn thành để tránh bỏ sót hoặc lặp nội dung.

### 9.4. Tiếp tục sinh có kiểm soát

Có thể gửi phần output trước đó cùng chỉ dẫn yêu cầu tiếp tục từ vị trí dừng. Cần:

- Lưu nội dung đã nhận và điểm kết thúc gần nhất.
- Nêu rõ không lặp lại phần đã hoàn thành.
- Cung cấp lại các ràng buộc và nguồn cần thiết.
- Kiểm tra phần nối tiếp có khớp logic và không mâu thuẫn.
- Xác minh toàn bộ kết quả sau khi ghép.

Không nên chỉ gửi câu “continue” mà không có ngữ cảnh. Model có thể lặp lại, đổi cách diễn đạt hoặc tạo nội dung không khớp phần trước. Với dữ liệu có cấu trúc, ưu tiên sinh theo từng phần độc lập có schema và khóa định danh.

## 10. Xử lý riêng JSON, DTO và code

Đầu ra có cấu trúc cần được xác minh bằng parser hoặc validator, không chỉ bằng finish reason.

Ví dụ JSON:

~~~java
try {
    OrderSummary summary = objectMapper.readValue(
        generatedJson,
        OrderSummary.class
    );
    validateOrderSummary(summary);
} catch (JsonProcessingException ex) {
    // Đánh dấu output không hợp lệ hoặc chưa hoàn chỉnh.
    throw new IncompleteModelOutputException(
        "Không thể phân tích JSON do model tạo", ex
    );
}
~~~

Nếu JSON parse thất bại, có thể do truncation, định dạng sai hoặc nội dung ngoài JSON. Không tự động xóa phần đầu/cuối cho đến khi parse được nếu thao tác đó có thể che giấu lỗi hoặc thay đổi ý nghĩa.

Với code, compile/test là bước xác minh mạnh hơn kiểm tra dấu ngoặc. Chạy code do model sinh cần sandbox và giới hạn quyền phù hợp; không thực thi trực tiếp trong tiến trình production chỉ vì model báo đã hoàn tất.

Với structured output của Spring AI, ánh xạ thành DTO giúp kiểm tra kiểu dữ liệu nhưng không bảo đảm mọi trường đã có ý nghĩa đúng. Hãy kiểm tra trường bắt buộc, miền giá trị, quan hệ giữa các trường và quy tắc nghiệp vụ sau khi chuyển đổi.

## 11. Phát hiện truncation trong streaming

Khi dùng `stream().content()` hoặc `stream().chatResponse()`, ứng dụng nhận nhiều phần tử trước khi luồng kết thúc. Cần phân biệt ba tín hiệu:

- **Complete:** luồng kết thúc bình thường ở tầng reactive.
- **Error:** luồng kết thúc do lỗi.
- **Cancel:** subscription bị hủy, thường do client ngắt kết nối hoặc ứng dụng dừng xử lý.

`onComplete` chỉ cho biết luồng reactive đã hoàn tất; nó không chứng minh model đã trả lời đầy đủ về mặt ngữ nghĩa. Hãy kiểm tra finish reason và category nếu provider cung cấp, cùng với nội dung đã tích lũy.

Ví dụ khung xử lý event và trạng thái:

~~~java
public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .chatResponse()
        .handle((response, sink) -> {
            Generation generation = response.getResult();
            if (generation == null || generation.getOutput() == null) {
                return;
            }

            String text = generation.getOutput().getText();
            if (text != null && !text.isEmpty()) {
                sink.next(text);
            }

            // Nếu cần finish reason, thu thập metadata theo event
            // và xác định event cuối theo contract của provider.
        });
}
~~~

Đoạn code minh họa cách lấy text từ event. Việc xác định event cuối và đọc finish reason cần theo contract của integration/provider; không nên giả định mọi event đều có metadata kết thúc. Với các phiên bản có `FinishReasonCategory`, category trên từng chunk phản ánh nội dung chunk đó. Một số provider phân tán refusal hoặc tool call qua nhiều chunk, nên category của chunk cuối không nhất thiết đại diện cho toàn bộ response đã ghép. Nếu cần quyết định trên toàn bộ generation, hãy dùng cơ chế tổng hợp response được integration hỗ trợ hoặc chọn chế độ không streaming khi nghiệp vụ bắt buộc cần kiểm tra kết quả hoàn chỉnh trước khi hiển thị.

Nếu client disconnect, không được đánh dấu câu trả lời là hoàn chỉnh chỉ vì ứng dụng đã nhận được một số chunk. Lưu trạng thái `CANCELLED` hoặc `INTERRUPTED` và giữ thông tin rằng nội dung là partial.

## 12. Không nhầm truncation với các kiểu kết thúc khác

| Hiện tượng | Dấu hiệu | Cách xử lý |
|---|---|---|
| Kết thúc bình thường | Finish reason thông thường và nội dung đạt tiêu chí tác vụ. | Chấp nhận sau validation. |
| Chạm giới hạn output | Finish reason giới hạn, usage gần/bằng max output, nội dung có thể thiếu. | Điều chỉnh ngân sách, chia nhỏ hoặc tiếp tục có kiểm soát. |
| Stop sequence | Model dừng tại chuỗi kết thúc đã cấu hình. | Kiểm tra stop sequence có được dùng có chủ đích không. |
| Tool handoff | Assistant message chứa tool call, finish reason báo tool. | Xác thực và thực thi tool, sau đó tiếp tục hội thoại nếu cần. |
| Policy/refusal | Provider báo content filter/safety/refusal. | Xử lý theo chính sách; không cố vượt bộ lọc bằng cách tăng token. |
| Transport error | Flux báo lỗi, timeout hoặc mất kết nối. | Điều tra mạng/provider; phân loại output đã nhận là partial. |
| Client cancellation | Subscription bị cancel. | Dừng xử lý, giải phóng tài nguyên và đánh dấu cancelled. |

Stop sequence có thể kết thúc model một cách có chủ đích nhưng vẫn làm nội dung thiếu nếu ứng dụng cấu hình sai chuỗi dừng. Vì vậy, hãy xem lại cả prompt và chat options, không chỉ finish reason.

## 13. Quan sát và ghi log

Để điều tra các trường hợp bị cắt, nên ghi nhận metadata đủ để tái dựng request:

- Request ID và conversation ID đã được bảo vệ.
- Provider, model/deployment và phiên bản cấu hình.
- Prompt/template version.
- Output token limit đã gửi.
- Raw finish reason và trạng thái phân loại nội bộ.
- Prompt/completion token usage nếu có.
- Trạng thái `COMPLETE`, `TRUNCATED`, `TOOL_PENDING`, `POLICY_STOP`, `ERROR` hoặc `CANCELLED`.
- Thời gian phản hồi và trạng thái kết thúc của stream.

Không ghi API key, access token hoặc toàn bộ dữ liệu nhạy cảm vào log. Nếu cần giữ một phần nội dung để điều tra, áp dụng che dữ liệu, phân quyền và thời hạn lưu giữ.

Một số chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Output-limit rate | Tỷ lệ generation kết thúc do chạm giới hạn. |
| Incomplete-output rate | Tỷ lệ kết quả không vượt qua kiểm tra hoàn chỉnh. |
| Finish-reason distribution | Phân bố các lý do kết thúc theo model/provider. |
| Average completion tokens | Số token đầu ra trung bình. |
| Retry/continuation rate | Tỷ lệ request cần sinh tiếp hoặc chạy lại. |
| Stream interruption rate | Tỷ lệ luồng lỗi hoặc bị hủy trước khi hoàn tất. |

Nếu output-limit rate tăng đột ngột sau khi đổi model hoặc prompt, hãy kiểm tra cấu hình giới hạn, độ dài context và thay đổi hành vi của provider.

## 14. Kiểm thử phát hiện output bị cắt ngắn

Unit test nên bao gồm:

- Finish reason thông thường.
- Finish reason báo giới hạn token.
- Finish reason không xác định hoặc metadata null.
- Completion token bằng giới hạn cấu hình.
- JSON không parse được hoặc thiếu trường bắt buộc.
- Tool call được phân loại là handoff thay vì truncation.
- Stream hoàn tất, lỗi giữa chừng và bị hủy.

Ví dụ kiểm thử bộ phân loại:

~~~java
class FinishReasonClassifierTest {

    private final FinishReasonClassifier classifier =
        new FinishReasonClassifier();

    @Test
    void identifiesOutputLimit() {
        assertThat(classifier.classify("length"))
            .isEqualTo(GenerationEndStatus.OUTPUT_LIMIT);
    }

    @Test
    void keepsUnknownReasonUnknown() {
        assertThat(classifier.classify(null))
            .isEqualTo(GenerationEndStatus.UNKNOWN);
    }
}
~~~

Ví dụ trên kiểm tra logic ánh xạ do ứng dụng định nghĩa. Hãy bổ sung các giá trị raw thực tế từ provider trong integration test hoặc fixture của dự án.

Với model thật, không yêu cầu câu trả lời phải kết thúc ở một vị trí văn bản cố định. Hãy kiểm tra finish reason, cấu trúc, các điều kiện hoàn thành và trạng thái stream. Lưu kết quả kiểm thử cùng model, prompt version và giới hạn token để so sánh khi nâng cấp.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Câu trả lời dừng giữa chừng nhưng ứng dụng vẫn báo thành công | Chỉ kiểm tra HTTP/Flux complete, bỏ qua finish reason và validation. | Phân loại kết quả và kiểm tra tiêu chí hoàn thành. |
| Không đọc được finish reason | Chỉ lấy `content()` hoặc provider không trả metadata. | Dùng `chatResponse()` và kiểm tra khả năng provider. |
| Finish reason null bị coi là normal | Code mặc định giá trị thiếu thành thành công. | Dùng trạng thái UNKNOWN và kiểm tra thêm nội dung. |
| Tăng max output nhưng vẫn bị cắt | Chạm giới hạn model/provider hoặc tổng context window. | Kiểm tra mức tối đa và giảm input context. |
| Retry làm nội dung lặp | Gửi lại toàn bộ request sau khi đã phát một phần. | Dùng continuation có điểm nối rõ hoặc thay thế attempt cũ. |
| JSON parse lỗi nhưng vẫn lưu dữ liệu | Không validate trước khi ghi. | Parse, validate schema và chỉ lưu khi hợp lệ. |
| Stream complete nhưng câu trả lời thiếu | Complete ở tầng transport không đảm bảo đầy đủ ngữ nghĩa. | Kiểm tra finish reason và điều kiện nghiệp vụ. |

## 16. Bài tập thực hành

Xây dựng service sinh bản tóm tắt tài liệu có giới hạn độ dài:

1. Tạo prompt yêu cầu model trả về bản tóm tắt theo các mục bắt buộc.
2. Cấu hình output token limit phù hợp với model/provider.
3. Gọi `ChatClient.call().chatResponse()` để lấy response đầy đủ.
4. Đọc finish reason, usage và nội dung generation.
5. Xác định trạng thái `COMPLETE`, `TRUNCATED`, `POLICY_STOP` hoặc `UNKNOWN`.
6. Kiểm tra các mục bắt buộc trong bản tóm tắt.
7. Khi bị cắt, thử giảm context không liên quan hoặc chia tài liệu thành nhiều phần.
8. Thử chiến lược tiếp tục sinh và kiểm tra phần ghép không bị lặp.
9. Viết test cho finish reason null, output limit, JSON lỗi và stream bị hủy.

Ghi lại finish reason thô, token usage, độ dài nội dung và kết quả validation. So sánh khi thay đổi output limit và kích thước context để hiểu tác động của từng cấu hình.

## 17. Những điểm cần nhớ

- Finish reason cho biết vì sao một generation kết thúc theo thông tin provider cung cấp.
- Đọc raw finish reason và category từ metadata của Generation nếu phiên bản Spring AI hỗ trợ; usage thường nằm ở metadata cấp ChatResponse.
- Giá trị finish reason phụ thuộc provider, không có danh sách chuỗi thống nhất cho mọi model.
- Chạm giới hạn token là dấu hiệu mạnh của truncation; vẫn cần kiểm tra nội dung và yêu cầu tác vụ.
- Flux complete không chứng minh câu trả lời đầy đủ về mặt ngữ nghĩa.
- Phân biệt output limit, stop sequence, tool handoff, policy stop, transport error và cancellation.
- Khắc phục bằng điều chỉnh ngân sách, lọc context, chia nhỏ tác vụ hoặc tiếp tục sinh có kiểm soát.
- Validate JSON, DTO, danh sách và code trước khi coi kết quả là hoàn chỉnh.
- Ghi nhận raw finish reason, usage, model, prompt version và trạng thái kết quả để quan sát đầu ra không tất định.
