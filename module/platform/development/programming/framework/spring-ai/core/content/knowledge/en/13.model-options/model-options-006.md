# Chuỗi dừng và điều kiện kết thúc câu trả lời

Một lần sinh nội dung có thể kết thúc vì mô hình đã hoàn thành câu trả lời, gặp chuỗi dừng do ứng dụng cấu hình, chạm giới hạn token, yêu cầu gọi công cụ hoặc gặp điều kiện dừng do provider áp dụng. Các trường hợp này có ý nghĩa khác nhau đối với ứng dụng. Nếu chỉ đọc phần văn bản trả về mà không xem xét lý do kết thúc, service có thể nhầm một câu trả lời bị cắt cụt với kết quả hoàn chỉnh.

Spring AI cho phép truyền các tùy chọn của lần gọi qua `ChatOptions` trong `Prompt`. Với provider hỗ trợ, ứng dụng có thể cấu hình stop sequence và giới hạn đầu ra cho một tác vụ. Sau khi nhận `ChatResponse`, ứng dụng nên kiểm tra nội dung cùng metadata kết thúc nếu provider cung cấp.

## 1. Các cách một lần sinh có thể kết thúc

Một request chat có thể kết thúc theo nhiều cách:

| Điều kiện | Ý nghĩa | Tác động với ứng dụng |
| --- | --- | --- |
| Model kết thúc lượt sinh | Model quyết định đã hoàn tất nội dung theo ngữ cảnh | Có thể xử lý kết quả, nhưng vẫn cần kiểm tra nội dung và quy tắc nghiệp vụ |
| Stop sequence được khớp | Model phát ra một chuỗi nằm trong danh sách dừng | Phần sinh dừng tại vị trí đó; nội dung sau chuỗi dừng không được tạo trong lượt này |
| Đạt giới hạn token đầu ra | Provider dừng vì đã dùng hết ngân sách token cho response | Kết quả có thể chưa hoàn chỉnh, ví dụ JSON hoặc câu đang viết dở |
| Model yêu cầu tool call | Model kết thúc message để đề nghị ứng dụng thực hiện một công cụ | Ứng dụng cần xử lý tool call và có thể gửi kết quả công cụ trong lượt tiếp theo |
| Provider từ chối hoặc áp dụng bộ lọc | Provider/model dừng hoặc giới hạn nội dung theo chính sách | Cần xử lý trạng thái từ chối hoặc bộ lọc theo API cụ thể |
| Ứng dụng hủy hoặc timeout | Request bị ngắt ở tầng ứng dụng, mạng hoặc client | Không được coi phần nội dung nhận được là response hoàn chỉnh |

Tên finish reason và mức chi tiết metadata khác nhau giữa provider. Ví dụ, API có thể trả các giá trị như `stop`, `length`, `tool_calls` hoặc một lý do liên quan đến bộ lọc; đây không phải tập giá trị chuẩn chung cho mọi integration.

## 2. Stop sequence là gì?

Stop sequence là một hoặc nhiều chuỗi văn bản mà provider được yêu cầu dùng làm điều kiện dừng khi model sinh ra chúng. Khi một chuỗi trong danh sách được khớp, quá trình sinh có thể dừng tại vị trí đó. Tùy API, chuỗi dừng có thể không xuất hiện trong phần nội dung trả về.

Ví dụ, một ứng dụng yêu cầu model viết phần giải thích và dừng trước tiêu đề `### NEXT`:

```text
Hãy giải thích ngắn gọn khái niệm dependency injection.
Sau phần giải thích, nếu cần viết phần tiếp theo, hãy bắt đầu bằng marker ### NEXT.
```

Nếu ứng dụng cấu hình `### NEXT` làm stop sequence và model phát ra marker đó, provider có thể kết thúc lượt sinh tại marker. Ứng dụng nhận phần trước marker để xử lý.

Stop sequence hữu ích khi cần:

- Kết thúc phần sinh tại một marker đã thỏa thuận giữa prompt và ứng dụng.
- Giới hạn nội dung trong một vùng hoặc một định dạng đơn giản.
- Dừng phần sinh trước khi model chuyển sang một mục khác trong mẫu đầu ra.
- Tạo ranh giới kết thúc cho một định dạng văn bản có quy ước rõ ràng.

Stop sequence không phải bộ phân tích cú pháp, không xác minh cấu trúc và không bảo đảm nội dung trước marker đã đầy đủ.

## 3. Cấu hình stop sequence cho một lần gọi

Với provider có hỗ trợ, có thể đặt danh sách chuỗi dừng trong options riêng của request. Ví dụ dùng OpenAI integration của Spring AI:

```java
import java.util.List;

import org.springframework.ai.chat.prompt.ChatOptions;
import org.springframework.ai.openai.OpenAiChatOptions;

ChatOptions options = OpenAiChatOptions.builder()
        .model("gpt-4o-mini")
        .maxTokens(300)
        .stop(List.of("### NEXT", "<END_ANSWER>"))
        .build();
```

Tên builder method và kiểu dữ liệu chính xác cần đối chiếu phiên bản starter đang dùng. Một số provider hoặc phiên bản có thể dùng tên thuộc tính khác, không hỗ trợ stop sequence, hoặc giới hạn số lượng/độ dài chuỗi dừng. Model ID trong ví dụ chỉ mang tính minh họa.

Gắn options vào `Prompt` rồi gọi `ChatModel`:

```java
import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;

Prompt prompt = new Prompt(
        List.of(
                new SystemMessage("Trả lời bằng một đoạn ngắn. Không viết phần tiếp theo sau marker kết thúc."),
                new UserMessage("Giải thích dependency injection trong Spring.")
        ),
        options
);

ChatResponse response = chatModel.call(prompt);
String answer = response.getResult().getOutput().getText();
```

Options đi cùng prompt này. Lời gọi khác có thể sử dụng danh sách stop sequence khác mà không cần thay đổi cấu hình mặc định của bean dùng chung.

## 4. Phân biệt stop sequence với giới hạn token

Stop sequence và giới hạn token đều có thể làm lượt sinh dừng sớm, nhưng chúng hoạt động theo hai điều kiện khác nhau:

| Thuộc tính | Stop sequence | Giới hạn token đầu ra |
| --- | --- | --- |
| Điều kiện dừng | Model sinh ra một chuỗi được cấu hình | Đã sử dụng hết ngân sách token cho response |
| Mục tiêu | Dừng tại marker nội dung | Giới hạn độ dài, tài nguyên và chi phí |
| Kết quả | Thường dừng gần ranh giới marker | Có thể dừng giữa câu, JSON hoặc cấu trúc |
| Cách xử lý | Kiểm tra marker và phần nội dung trước nó | Kiểm tra lý do kết thúc và phát hiện đầu ra có thể bị cắt |

Không nên dùng `maxTokens` như một cách thay thế stop sequence. Nếu giới hạn quá thấp, model có thể chưa hoàn thành câu trả lời. Ngược lại, stop sequence không đặt ra ngân sách token tối đa nếu marker không xuất hiện.

## 5. Kiểm tra lý do kết thúc trong ChatResponse

Khi provider cung cấp finish reason, metadata của generation trong `ChatResponse` có thể giúp phân biệt một response kết thúc bình thường với response dừng do giới hạn hoặc tool call.

```java
ChatResponse response = chatModel.call(prompt);

String content = response.getResult().getOutput().getText();
String finishReason = response.getResult().getMetadata().getFinishReason();

// Ánh xạ finishReason theo các giá trị provider thực sự trả về.
// Chỉ coi response là hoàn chỉnh sau khi kiểm tra nội dung và trạng thái.
```

API metadata và kiểu finish reason có thể khác theo phiên bản Spring AI/provider. Có provider không trả lý do kết thúc hoặc không phân biệt rõ kết thúc tự nhiên với stop sequence. Vì vậy, hãy coi metadata là tín hiệu hỗ trợ quyết định, không phải bằng chứng duy nhất về tính đầy đủ.

Một quy trình xử lý có thể là:

1. Kiểm tra response và generation có tồn tại không.
2. Lấy nội dung và metadata kết thúc nếu có.
3. Nếu kết thúc do giới hạn token, đánh dấu kết quả có thể bị cắt và quyết định có cần tiếp tục hoặc yêu cầu tạo lại không.
4. Nếu model yêu cầu tool call, chuyển sang quy trình xác thực và thực thi tool; không coi tool call là câu trả lời cuối cho người dùng.
5. Nếu kết thúc do stop sequence, kiểm tra phần nội dung trước marker có đáp ứng hợp đồng đầu ra không.
6. Chỉ chuyển kết quả sang bước nghiệp vụ sau khi kiểm tra schema, dữ kiện và quyền.

## 6. Stop sequence có thể làm hỏng cấu trúc đầu ra

Stop sequence được khớp theo nội dung được sinh, không hiểu ngữ nghĩa của tài liệu. Nếu chọn một chuỗi quá phổ biến, model có thể dùng chuỗi đó hợp lệ trong câu trả lời và bị dừng ngoài ý muốn.

Ví dụ, đặt dấu chấm (`.`) làm stop sequence có thể khiến câu trả lời dừng ngay sau câu đầu tiên. Đặt `}` làm stop sequence có thể cắt JSON tại dấu ngoặc đóng đầu tiên, dù đối tượng còn các trường khác. Dùng dấu xuống dòng cũng có thể cắt danh sách hoặc đoạn văn quá sớm.

Khi chọn marker:

- Dùng chuỗi đặc biệt, ít có khả năng xuất hiện trong nội dung bình thường.
- Đưa quy ước marker vào prompt để model biết khi nào nên phát ra nó.
- Kiểm tra marker không xung đột với JSON, Markdown, mã nguồn hoặc dữ liệu người dùng.
- Xác thực kết quả sau khi dừng; không giả định nội dung trước marker đã đúng định dạng.
- Kiểm thử cả trường hợp marker xuất hiện tự nhiên trong nội dung.

Nếu cần JSON hoàn chỉnh, hãy dùng structured output hoặc chế độ định dạng có cấu trúc được provider/model hỗ trợ và xác thực JSON/schema. Không dùng một stop sequence tùy tiện để thay thế cơ chế structured output.

## 7. Kết thúc lượt assistant và tool calling

Trong một luồng tool calling, model có thể kết thúc message hiện tại bằng yêu cầu gọi công cụ. Đây là kết thúc một lượt sinh, nhưng chưa chắc là câu trả lời cuối cùng cho người dùng.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Model as ChatModel/provider
    participant Tool as Tool callback
    App->>Model: Prompt + tool definitions
    Model-->>App: Tool call request
    App->>Tool: Kiểm tra quyền và thực thi
    Tool-->>App: Tool result
    App->>Model: Gửi tool result trong prompt tiếp theo
    Model-->>App: Câu trả lời cuối
```

Ứng dụng cần phân biệt trạng thái “model muốn gọi tool” với “model đã trả lời xong”. Chỉ thực thi tool đã đăng ký, xác thực tham số và quyền của người dùng ở backend. Với tool có tác động, cần xác nhận nghiệp vụ và idempotency trước khi chạy.

## 8. Hành vi trong streaming

Khi dùng streaming, ứng dụng nhận nội dung theo từng phần. Stop sequence có thể làm provider ngừng phát thêm chunk, nhưng ứng dụng vẫn cần chờ tín hiệu kết thúc của luồng để biết request đã hoàn tất hay gặp lỗi.

Không nên chỉ dựa vào việc “không còn chunk mới” để kết luận model đã kết thúc bình thường. Hãy xử lý:

- Tín hiệu hoàn tất của publisher/stream.
- Lỗi phát sinh giữa luồng.
- Hủy subscription do client ngắt kết nối.
- Metadata kết thúc cuối cùng nếu integration cung cấp.

Nếu đầu ra là JSON hoặc nội dung cần xác thực toàn bộ, hãy tích lũy response hoàn chỉnh, kiểm tra trạng thái kết thúc và parse/validate trước khi thực hiện hành động. Nếu giao diện hiển thị dần, cần phân biệt nội dung đang tạo với kết quả đã hoàn tất.

## 9. Hủy request, timeout và lỗi không phải stop sequence

Có một số điều kiện khiến ứng dụng ngừng nhận kết quả nhưng không phải model tự dừng theo stop sequence:

- Timeout ở HTTP client hoặc gateway.
- Người dùng đóng kết nối hoặc ứng dụng hủy subscription.
- Mạng bị ngắt hoặc provider trả lỗi.
- Ứng dụng chủ động hủy vì vượt ngân sách thời gian hoặc token.

Trong các trường hợp này, response có thể chưa hoàn chỉnh. Không ghép phần nội dung đã nhận rồi lưu như câu trả lời hoàn tất nếu chưa có tín hiệu kết thúc hợp lệ và bước xác thực. Cần ghi nhận loại lỗi, correlation ID và trạng thái hủy để điều tra.

Retry cũng cần được cân nhắc. Một lần gọi lại có thể sinh nội dung khác và phát sinh chi phí mới. Chỉ retry lỗi tạm thời phù hợp, giới hạn số lần và không lặp tool có tác động nếu chưa bảo đảm idempotency.

## 10. Cấu hình mặc định và cấu hình theo request

Một số starter cho phép cấu hình stop sequence mặc định ở cấp provider qua application properties. Ví dụ minh họa với OpenAI integration:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          stop:
            - "<END_ANSWER>"
```

Tên property và cách ánh xạ cần xác minh với phiên bản starter cụ thể. Cấu hình mặc định phù hợp khi mọi request của client cùng dùng một quy ước kết thúc. Nếu từng tác vụ có hợp đồng khác nhau, nên đặt options ở cấp `Prompt` cho request đó.

Không thay đổi một options object dùng chung theo từng request trong ứng dụng đa luồng. Hãy tạo options riêng cho prompt và kiểm tra chính sách cho phép sử dụng marker nào ở từng tác vụ.

## 11. Kiểm thử điều kiện kết thúc

Kiểm thử nên xác minh cả nội dung lẫn trạng thái kết thúc. Các trường hợp quan trọng gồm:

1. Model kết thúc bình thường và nội dung đáp ứng yêu cầu.
2. Stop sequence được phát ra và phần nội dung trước marker hợp lệ.
3. Marker xuất hiện tự nhiên trong câu trả lời và làm dừng sớm.
4. Đạt giới hạn token khi JSON hoặc câu trả lời chưa hoàn chỉnh.
5. Model trả tool call và ứng dụng chuyển sang đúng vòng xử lý tool.
6. Provider từ chối hoặc áp dụng bộ lọc nội dung.
7. Timeout, lỗi mạng và hủy streaming không bị nhầm với kết thúc bình thường.
8. Provider không trả finish reason và ứng dụng vẫn xử lý response an toàn.

Unit test có thể dùng mock `ChatModel` để tạo `ChatResponse` với các trạng thái khác nhau. Integration test với provider thật nên dùng model được hỗ trợ, giới hạn chi phí và xác nhận hành vi stop sequence trong môi trường kiểm soát. Do model có tính không tất định, hãy kiểm tra bất biến như không có nội dung sau marker, JSON parse được và không thực hiện nghiệp vụ khi response bị cắt; tránh so sánh nguyên văn toàn bộ câu trả lời.

## 12. Tự kiểm tra

1. Stop sequence khác giới hạn token đầu ra ở điều kiện dừng nào?
2. Vì sao stop sequence không thể thay thế structured output khi cần JSON hợp lệ?
3. Finish reason `tool_calls` có nghĩa là model đã trả lời xong người dùng chưa?
4. Vì sao `finishReason` cần được diễn giải theo provider thay vì coi là một enum chung?
5. Những trường hợp nào làm ứng dụng ngừng nhận nội dung nhưng không phải model gặp stop sequence?
6. Cần kiểm thử những gì để phát hiện câu trả lời bị cắt cụt?

Chuỗi dừng là một công cụ điều khiển điểm kết thúc nội dung, còn finish reason giúp ứng dụng hiểu vì sao lượt sinh kết thúc. Hãy cấu hình marker phù hợp với định dạng, kiểm tra metadata nếu có, phân biệt tool call với câu trả lời cuối và luôn xác thực kết quả trước khi sử dụng trong nghiệp vụ.
