# Xử lý yêu cầu vượt cửa sổ ngữ cảnh hoặc đầu ra bị cắt

Mỗi model có giới hạn lượng thông tin có thể xử lý trong một lần gọi, thường được biểu diễn bằng cửa sổ ngữ cảnh (context window) và tính theo token. Khi tổng nội dung đầu vào quá lớn, provider có thể từ chối request. Ngược lại, nếu ngân sách token dành cho phần sinh đầu ra quá thấp, model có thể dừng giữa câu, giữa JSON hoặc trước khi hoàn thành tác vụ.

Trong Spring AI, `Prompt` mang các message và options đến `ChatModel`; `ChatClient` cung cấp API fluent để xây dựng cùng thực hiện request. Ứng dụng cần quản lý cả ngân sách đầu vào lẫn đầu ra, nhận diện lỗi vượt giới hạn và kiểm tra trạng thái kết thúc trước khi sử dụng response. Không nên coi một chuỗi văn bản có vẻ hoàn chỉnh là bằng chứng rằng model đã hoàn thành tác vụ.

## 1. Cửa sổ ngữ cảnh và ngân sách token

Context window là lượng token tối đa mà model có thể xử lý trong một request hoặc một lượt tương tác theo cách tính của provider. Nó thường bao gồm nhiều thành phần, không chỉ câu hỏi hiện tại:

- System message và developer instruction.
- User message hiện tại.
- Lịch sử hội thoại được đưa vào request.
- Nội dung retrieval/RAG, tài liệu, trích dẫn và metadata.
- Tool definitions, schema tham số và kết quả tool đã gọi.
- Nội dung đa phương thức như ảnh, audio hoặc video theo cách provider quy đổi.
- Phần token dành cho model sinh câu trả lời.

Một cách lập ngân sách khái niệm:

\[
T_{input} + T_{reserved\_output} + T_{overhead} \leq T_{context}
\]

Trong đó:

- `T_input` là lượng token của toàn bộ message, tool schema và dữ liệu đầu vào.
- `T_reserved_output` là ngân sách tối đa dự kiến cho phần model sinh.
- `T_overhead` là phần dự phòng cho cách provider đóng gói request, metadata hoặc các thành phần không dễ ước lượng chính xác.
- `T_context` là giới hạn của model/deployment đang được gọi.

Ví dụ, nếu model có context window 32.000 token, không nên dùng toàn bộ 32.000 token cho input rồi kỳ vọng model vẫn sinh được câu trả lời. Ứng dụng cần dành chỗ cho output và một khoảng dự phòng.

## 2. Phân biệt context window với giới hạn output

Hai giới hạn này liên quan nhưng khác nhau:

| Giới hạn | Áp dụng cho | Triệu chứng khi vượt |
| --- | --- | --- |
| Context window | Tổng input và phần output được cấp phát theo quy tắc của model/provider | Provider từ chối request vì prompt/context quá dài hoặc model không thể tiếp tục trong giới hạn |
| Output token limit | Số token tối đa model được phép sinh trong response | Response kết thúc sớm, có thể giữa câu hoặc cấu trúc |
| Giới hạn request/payload | Kích thước body, file, số ảnh hoặc giới hạn transport | HTTP/API từ chối request dù token count có thể chưa vượt context window |

Tăng giới hạn output không giải quyết được request đã vượt context window. Tương tự, chuyển sang model có context window lớn hơn không tự động giải quyết giới hạn payload hoặc giới hạn độ dài riêng của provider.

## 3. Vì sao request vượt cửa sổ ngữ cảnh?

Các nguyên nhân phổ biến:

1. **Lịch sử hội thoại tăng dần:** mỗi lượt đều gửi lại quá nhiều message cũ.
2. **Retrieval trả quá nhiều đoạn:** top-k lớn, đoạn dài, nội dung trùng hoặc ít liên quan.
3. **Tài liệu nguyên khối:** gửi toàn bộ PDF, log, mã nguồn hoặc báo cáo vào một prompt.
4. **Tool schema cồng kềnh:** đăng ký nhiều công cụ không cần thiết hoặc mô tả tham số quá dài.
5. **Nội dung đa phương thức:** ảnh độ phân giải cao, nhiều frame video hoặc audio dài có thể tiêu thụ ngân sách lớn.
6. **Lặp context:** cùng một dữ liệu xuất hiện trong system prompt, memory, retrieval và user message.
7. **Model/deployment khác nhau:** cấu hình được tính cho model có context lớn nhưng request lại được route sang model nhỏ hơn.

Không thể ước lượng token chính xác chỉ bằng số ký tự hoặc số từ. Tokenizer có thể chia mã nguồn, tiếng Việt, URL, JSON và dữ liệu đa phương thức theo cách khác nhau.

## 4. Nhận diện lỗi context overflow

Khi input vượt giới hạn, provider thường trả lỗi trước khi có nội dung model sinh. Một số API dùng HTTP 400 hoặc mã lỗi riêng với thông điệp như context length exceeded, prompt too long hoặc maximum context length. Tên exception và cấu trúc error response phụ thuộc provider integration cùng phiên bản Spring AI.

Ứng dụng nên phân loại lỗi theo thông tin provider trả về:

| Dấu hiệu | Diễn giải có thể có | Hướng xử lý |
| --- | --- | --- |
| Context length exceeded / prompt too long | Tổng input không phù hợp với context window | Giảm input, memory hoặc retrieval rồi thử lại có giới hạn |
| Payload too large | Request body/media vượt giới hạn truyền tải | Giảm kích thước file, số media hoặc chia tác vụ |
| Invalid max tokens | Giá trị output limit không hợp lệ hoặc vượt mức cho phép | Kiểm tra options theo model/provider |
| Rate limit / quota | Vượt tốc độ hoặc quota | Backoff, xếp hàng hoặc trả trạng thái có thể thử lại |
| Timeout | Provider xử lý quá lâu hoặc mạng chậm | Điều chỉnh timeout và kích thước tác vụ; chỉ retry khi phù hợp |

Không bắt mọi HTTP 400 rồi coi là context overflow. Request có thể sai model ID, tham số hoặc schema. Hãy dựa vào mã lỗi/response đã chuẩn hóa của integration, giữ nguyên nguyên nhân gốc trong log nội bộ và trả thông báo an toàn cho client.

## 5. Ước lượng token trước khi gọi model

Ước lượng trước giúp ứng dụng phát hiện request có nguy cơ vượt giới hạn trước khi gửi đến provider. Nên dùng tokenizer phù hợp với model đích hoặc bộ ước lượng do integration cung cấp.

Spring AI có abstraction `TokenCountEstimator` trong các phiên bản cung cấp tokenizer. Có thể đặt nó sau một service để ước lượng nội dung đã chuẩn bị:

```java
import org.springframework.ai.tokenizer.TokenCountEstimator;
import org.springframework.stereotype.Component;

@Component
class PromptBudgetService {

    private final TokenCountEstimator tokenCountEstimator;

    PromptBudgetService(TokenCountEstimator tokenCountEstimator) {
        this.tokenCountEstimator = tokenCountEstimator;
    }

    int estimateTextTokens(String text) {
        return tokenCountEstimator.estimate(text);
    }
}
```

Ví dụ minh họa cách dùng abstraction; implementation cụ thể và cách cấu hình tokenizer phụ thuộc phiên bản Spring AI. Nếu ứng dụng dùng nhiều model/provider, không nên dùng một estimator duy nhất cho mọi model khi tokenizer khác nhau. Hãy gắn estimator với model hoặc route tương ứng.

Đối với prompt nhiều message, cần ước lượng toàn bộ nội dung sau khi đã ghép system instruction, lịch sử, retrieval và tool definitions. Ước lượng chỉ trên câu hỏi người dùng sẽ đánh giá thiếu ngân sách thực tế.

Token estimator cũng chỉ là ước lượng. Provider có thể thêm overhead, tính media theo quy tắc riêng hoặc dùng tokenizer khác phiên bản. Vì vậy, cần giữ khoảng dự phòng và theo dõi lỗi thực tế.

## 6. Lập ngân sách theo model và tác vụ

Không dùng một giới hạn chung cho mọi model. Có thể duy trì cấu hình theo model/deployment và use case:

```java
record ModelBudget(
        int contextLimit,
        int reservedOutputTokens,
        int safetyMarginTokens) {

    int maxInputTokens() {
        return contextLimit - reservedOutputTokens - safetyMarginTokens;
    }
}
```

Ví dụ, một tác vụ phân loại ngắn có thể dành ít token cho output; tác vụ tổng hợp báo cáo cần output lớn hơn. Ngân sách cần được điều chỉnh theo giới hạn model thực tế, độ dài câu trả lời mong muốn và độ biến thiên của prompt.

Khi tính `maxInputTokens`, cần bảo đảm giá trị dương và từ chối cấu hình không hợp lệ. Không lấy context limit từ một hằng số toàn cục nếu hệ thống có thể định tuyến đến nhiều model.

## 7. Giảm context trước khi gọi model

Khi request gần hoặc vượt ngân sách, giảm dữ liệu theo mức độ liên quan và tính cần thiết:

1. Loại bỏ message trùng, metadata không cần thiết và phần lịch sử ngoài phạm vi tác vụ.
2. Giữ system instruction và các quy tắc an toàn bắt buộc; không cắt tùy tiện phần đầu prompt.
3. Giữ câu hỏi hiện tại cùng những lượt hội thoại gần nhất cần cho ý nghĩa.
4. Tóm tắt lịch sử cũ thành bản tóm tắt có giới hạn, giữ các quyết định và dữ kiện quan trọng.
5. Giảm số đoạn retrieval, lọc theo quyền và mức liên quan, loại đoạn trùng.
6. Chỉ đưa trường dữ liệu nghiệp vụ cần thiết; không serialize toàn bộ entity/database record.
7. Chỉ cung cấp tool mà tác vụ hiện tại cần, với mô tả và schema vừa đủ.
8. Giảm hoặc biến đổi media theo capability của model, ví dụ chọn frame video hoặc crop vùng ảnh liên quan.

Không cắt ngắn ngẫu nhiên chuỗi prompt theo số ký tự. Cách đó có thể xóa mất dấu phân cách, nội dung quan trọng hoặc phần cuối JSON, đồng thời không bảo đảm giảm token theo tỷ lệ dự kiến.

## 8. Quản lý lịch sử hội thoại và ChatMemory

Nếu dùng `ChatMemory`, hãy đặt giới hạn theo số message hoặc ngân sách token. Một chiến lược thực tế là giữ system instruction ở cấu hình client, giữ một cửa sổ message gần nhất và lưu tóm tắt các lượt cũ trong memory riêng.

Ví dụ logic khái niệm:

```java
List<Message> selectConversationContext(
        List<Message> history,
        int maxHistoryTokens,
        TokenCountEstimator estimator) {

    List<Message> selected = new ArrayList<>();
    int usedTokens = 0;

    for (int i = history.size() - 1; i >= 0; i--) {
        Message message = history.get(i);
        int messageTokens = estimator.estimate(message.getText());

        if (usedTokens + messageTokens > maxHistoryTokens) {
            break;
        }

        selected.add(0, message);
        usedTokens += messageTokens;
    }

    return selected;
}
```

Đây là mã minh họa thuật toán, cần bổ sung import, cách lấy nội dung phù hợp với từng loại `Message`, và xử lý các cặp assistant/tool message. Không được cắt giữa một chu trình tool call và tool result nếu model/provider yêu cầu chúng đi cùng nhau. Cũng cần giữ đúng ranh giới role và conversation/tenant.

Trong hệ thống production, nên tính token trên toàn bộ message đã chuẩn bị, không chỉ `message.getText()`, vì message có thể chứa media hoặc metadata. Nếu dùng summary, cần version hóa và có thể truy về nguồn để xác minh các dữ kiện quan trọng.

## 9. Giảm dữ liệu RAG và tài liệu dài

RAG không có nghĩa là đưa mọi đoạn tìm được vào prompt. Một pipeline truy xuất có thể:

- Lọc tài liệu theo tenant, quyền và trạng thái trước khi xếp hạng.
- Chọn top-k phù hợp với ngân sách thay vì cố định số lượng lớn.
- Dùng reranker để ưu tiên đoạn liên quan hơn.
- Loại các đoạn trùng hoặc chồng lấn nhiều.
- Cắt đoạn theo ranh giới ngữ nghĩa và giới hạn token, không cắt giữa câu hoặc bảng nếu có thể.
- Giữ metadata nguồn như document ID, version và vị trí để trích dẫn.
- Tóm tắt tài liệu dài theo từng phần rồi tổng hợp, đồng thời giữ nguồn gốc của từng kết luận.

Với báo cáo, hợp đồng hoặc mã nguồn lớn, có thể dùng quy trình map-reduce: xử lý từng chunk trong request riêng, tạo bản tóm tắt có cấu trúc, rồi tổng hợp các bản tóm tắt. Cần kiểm tra rằng bước tổng hợp không làm mất điều kiện ngoại lệ hoặc chi tiết quan trọng.

## 10. Dành ngân sách cho output

Ngay cả khi input nằm trong context window, model vẫn có thể bị cắt nếu giới hạn output quá thấp. Khi cấu hình options cho request, hãy đặt ngân sách output dựa trên loại tác vụ:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String answer = chatClient.prompt()
        .options(OpenAiChatOptions.builder()
                .maxTokens(1200)
                .build())
        .system("Tóm tắt tài liệu theo các mục chính, nêu rõ giới hạn và kết luận.")
        .user(documentContext)
        .call()
        .content();
```

`maxTokens` trong ví dụ là tùy chọn provider-specific và tên/ý nghĩa chính xác có thể khác theo phiên bản Spring AI cùng API. Một số model/provider dùng trường như `maxCompletionTokens` hoặc giới hạn khác. Hãy kiểm tra model đích và không giả định options có cùng tên trên mọi integration.

Không đặt output limit quá thấp cho tác vụ cần JSON dài, báo cáo nhiều phần hoặc câu trả lời có nhiều trường. Ngược lại, giới hạn quá cao có thể tăng chi phí và độ trễ. Hãy chọn ngân sách theo hợp đồng đầu ra, rồi kiểm tra finish reason.

## 11. Phát hiện đầu ra bị cắt qua finish reason

Khi cần biết vì sao model dừng, giữ `ChatResponse` thay vì chỉ lấy chuỗi qua `.content()`:

```java
import org.springframework.ai.chat.model.ChatResponse;

ChatResponse response = chatClient.prompt()
        .user(question)
        .call()
        .chatResponse();

String content = response.getResult().getOutput().getText();
String finishReason = response.getResult()
        .getMetadata()
        .getFinishReason();
```

Một số provider dùng finish reason như `length` khi response dừng do giới hạn token; giá trị cụ thể khác nhau giữa API. `stop` thường biểu thị lượt sinh kết thúc theo điều kiện bình thường hoặc stop sequence, nhưng cần diễn giải theo provider. Có provider không trả finish reason hoặc integration không ánh xạ đầy đủ metadata.

Ứng dụng nên:

1. Kiểm tra response, result và metadata có tồn tại không.
2. Đọc finish reason nếu provider cung cấp.
3. Nếu lý do cho biết chạm giới hạn, đánh dấu response chưa hoàn chỉnh.
4. Nếu finish reason không có, dùng thêm validation theo hợp đồng đầu ra và trạng thái hoàn tất của transport.
5. Không coi nội dung có dấu chấm cuối câu hoặc JSON gần đủ là bằng chứng hoàn chỉnh.

## 12. Xử lý structured output bị cắt

Đầu ra JSON hoặc DTO đặc biệt nhạy với truncation. Nếu model dừng giữa JSON, parser có thể báo thiếu dấu ngoặc, chuỗi chưa đóng hoặc trường chưa hoàn tất.

Quy trình xử lý:

- Kiểm tra finish reason và lỗi provider trước khi parse.
- Nếu response bị cắt, không lưu DTO một phần như dữ liệu hợp lệ.
- Xác định nguyên nhân: output budget thấp, context không đủ chỗ, stop sequence không phù hợp hay lỗi transport.
- Tăng ngân sách output nếu context còn đủ chỗ; nếu không, giảm input hoặc chia tác vụ.
- Chỉ yêu cầu model tạo lại phần cấu trúc hoàn chỉnh khi có hợp đồng rõ ràng và không tạo side effect.
- Parse lại toàn bộ output và chạy schema/domain validation.

Không nên nối chuỗi “continue” vào JSON dở dang một cách mù quáng. Model có thể lặp lại trường, thay đổi dấu ngoặc hoặc tạo cấu trúc không nhất quán. Với tác vụ quan trọng, yêu cầu tạo lại response hoàn chỉnh theo schema thường dễ kiểm chứng hơn. Nếu cần continuation, phải xác định rõ điểm tiếp nối, giữ nguyên phần trước và xác thực toàn bộ JSON cuối cùng.

## 13. Xử lý streaming bị ngắt hoặc không hoàn chỉnh

Với `.stream()`, ứng dụng có thể nhận nhiều chunk trước khi provider báo lỗi hoặc kết thúc do giới hạn token. Việc đã nhận một số chunk không có nghĩa response hoàn chỉnh.

Khi tích lũy nội dung:

```java
Mono<String> completeAnswer = chatClient.prompt()
        .user(question)
        .stream()
        .content()
        .collect(StringBuilder::new, (builder, chunk) -> builder.append(chunk))
        .map(StringBuilder::toString);
```

`collect(...)` chỉ phát chuỗi sau khi publisher hoàn tất thành công. Nếu luồng phát lỗi, `Mono` kết thúc bằng lỗi. Tuy nhiên, việc publisher hoàn tất không phải lúc nào cũng đủ để xác nhận model không bị giới hạn token; cần kiểm tra metadata cuối nếu integration cung cấp.

Nếu giao diện đã hiển thị một phần nội dung trước khi phát hiện truncation, hãy gửi trạng thái chưa hoàn tất hoặc thông báo có thể thử lại. Không lưu nội dung dở dang như câu trả lời cuối. Nếu client hủy subscription, phân biệt cancellation với kết thúc bình thường.

## 14. Retry và chiến lược phục hồi

Không phải lỗi nào cũng nên retry giống nhau:

| Tình huống | Có nên retry? | Hành động |
| --- | --- | --- |
| Context overflow | Không retry nguyên request | Giảm context, chọn model phù hợp hoặc chia tác vụ rồi thử lại có giới hạn |
| Output bị cắt do token limit | Có thể, sau khi điều chỉnh | Tăng output budget nếu còn context; nếu không, rút gọn input/chia tác vụ |
| Payload media quá lớn | Không retry nguyên payload | Resize, giảm số media hoặc xử lý theo phần |
| Rate limit | Có thể | Backoff, giới hạn số lần và tôn trọng retry-after nếu provider trả về |
| Lỗi mạng/5xx tạm thời | Có thể | Retry có giới hạn, timeout và jitter |
| Sai model/options/schema | Không retry nguyên request | Sửa cấu hình hoặc request trước khi gọi lại |
| JSON parse lỗi nhưng finish reason bình thường | Không mặc định retry | Kiểm tra prompt, format và converter; có thể yêu cầu tạo lại có giới hạn |

Retry có thể tạo output khác và phát sinh thêm chi phí. Với request có tool call hoặc side effect, cần idempotency và xác minh trạng thái trước khi thực hiện lại. Không tự động gửi lại một tool call chỉ vì response cuối bị cắt.

## 15. Chọn model có context lớn hơn

Nếu tác vụ thực sự cần xử lý nhiều dữ liệu trong một lần, có thể route sang model có context window lớn hơn. Tuy nhiên, cần cân nhắc:

- Provider và deployment có hỗ trợ model đó không.
- Giá input/output, latency và quota.
- Model có hỗ trợ modality, tool calling và structured output cần thiết không.
- Dữ liệu có được phép gửi đến provider/region đó không.
- Chất lượng trên tác vụ thực tế có đạt yêu cầu không.

Model context lớn không thay thế việc giảm dữ liệu thừa. Gửi toàn bộ lịch sử hoặc tài liệu không cần thiết vẫn làm tăng chi phí, độ trễ và nguy cơ lộ dữ liệu.

## 16. Quan sát và cảnh báo

Để điều tra lỗi context và truncation, nên ghi nhận metadata theo từng request:

- Provider, model/deployment và phiên bản cấu hình.
- Ước lượng input tokens, output budget và safety margin.
- Số message, số đoạn retrieval, số tool definition và số media.
- Finish reason, usage thực tế nếu provider trả về và trạng thái parse/validation.
- Mã lỗi provider, HTTP status, correlation ID và thời gian xử lý.
- Số lần giảm context, retry hoặc chuyển model.

Không log toàn bộ prompt, tài liệu hoặc transcript nhạy cảm theo mặc định. Có thể ghi độ dài, nguồn ID và số lượng thay vì nội dung. Theo dõi tỷ lệ context overflow, tỷ lệ response kết thúc do token limit, tỷ lệ structured output parse thất bại và p95 latency để phát hiện xu hướng.

## 17. Kiểm thử context budget và truncation

Unit test nên kiểm tra logic ngân sách và xử lý response với metadata giả lập:

1. Prompt nằm trong ngân sách được gửi đến model.
2. Prompt vượt ngưỡng bị rút gọn hoặc từ chối trước khi gọi provider.
3. Lịch sử được giới hạn nhưng system instruction và cặp tool call/result vẫn nguyên vẹn.
4. Retrieval loại đoạn trùng và tuân thủ quyền trước khi tính token.
5. Output limit được chọn theo tác vụ và context còn lại.
6. Finish reason báo token limit khiến response không được đánh dấu hoàn chỉnh.
7. Structured output bị cắt không được lưu.
8. Streaming lỗi hoặc cancellation không tạo bản ghi hoàn tất.
9. Context overflow không retry cùng prompt không thay đổi.
10. Fallback model tuân thủ chính sách dữ liệu và capability.

Integration test nên dùng request có độ dài tăng dần trong môi trường kiểm soát để xác định giới hạn thực tế của model/deployment. Không dùng một con số context cố định cho mọi model hoặc mọi phiên bản provider.

## 18. Tự kiểm tra

1. Context window bao gồm những thành phần nào ngoài câu hỏi hiện tại?
2. Khác biệt giữa context overflow và output token limit là gì?
3. Vì sao đếm ký tự không đủ để dự đoán số token?
4. Những cách nào giảm context mà vẫn giữ system instruction và dữ kiện quan trọng?
5. Vì sao cần giữ `ChatResponse` để kiểm tra finish reason?
6. Nên xử lý JSON bị cắt như thế nào trước khi lưu dữ liệu?
7. Vì sao retry nguyên request khi gặp context overflow thường không có ích?
8. Khi streaming bị ngắt sau một số chunk, ứng dụng nên báo và lưu trạng thái ra sao?

Xử lý context overflow và truncation cần quản lý ngân sách từ trước khi gọi model, giảm dữ liệu theo mức liên quan, dành đủ token cho output và kiểm tra trạng thái kết thúc. Khi response không hoàn chỉnh, hãy giữ nó ở trạng thái chưa hoàn tất, điều chỉnh nguyên nhân rồi mới thử lại hoặc chia tác vụ; không đưa dữ liệu dở dang vào quy trình nghiệp vụ.
