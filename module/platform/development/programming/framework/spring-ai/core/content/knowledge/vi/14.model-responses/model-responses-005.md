# Số token đầu vào, đầu ra và tổng mức sử dụng

Khi ứng dụng Spring AI gửi một `Prompt` tới mô hình, provider có thể trả về metadata cho biết request đã sử dụng bao nhiêu token. Ba con số thường được quan tâm là token đầu vào (*prompt/input tokens*), token đầu ra (*completion/output tokens*) và tổng token (*total tokens*). Chúng giúp ứng dụng theo dõi ngân sách context, phân tích chi phí, phát hiện prompt phình to và so sánh mức sử dụng giữa các tác vụ hoặc model.

Spring AI biểu diễn kết quả qua `ChatResponse`. Khi provider và adapter hỗ trợ, phần metadata của response có thể cung cấp `Usage` để đọc số token. Các số liệu này là dữ liệu do provider báo về sau khi xử lý request; chúng hữu ích cho quan sát và hiệu chỉnh ước lượng, nhưng không thay thế việc kiểm soát kích thước prompt trước khi gửi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt token đầu vào, token đầu ra và tổng token.
- Xác định những thành phần nào trong request tiêu thụ token.
- Đọc usage metadata từ `ChatResponse` trong Spring AI.
- Xử lý an toàn khi provider không trả usage hoặc chỉ trả một phần metadata.
- Phân biệt token usage thực tế với giới hạn token được cấu hình.
- Ước lượng chi phí và theo dõi mức sử dụng theo request, model và tác vụ.
- Hiểu những lưu ý riêng khi dùng streaming, tool calling và đa phương thức.
- Kiểm thử và quan sát token usage mà không làm lộ dữ liệu prompt.

## 1. Token là đơn vị tính của model

Token là đơn vị mà model dùng để biểu diễn nội dung đầu vào và đầu ra. Một token có thể tương ứng với một từ ngắn, một phần của từ, dấu câu hoặc một chuỗi ký tự. Vì cách chia token phụ thuộc tokenizer của model, số ký tự hoặc số từ không thể chuyển đổi chính xác thành số token bằng một tỷ lệ cố định.

Ví dụ, một đoạn tiếng Việt, một đoạn tiếng Anh, mã Java và một JSON có cùng số ký tự có thể có số token khác nhau. Tên riêng, URL, UUID, dấu câu, từ ghép và ký hiệu trong mã nguồn cũng ảnh hưởng cách token hóa.

Vì vậy:

- Không dùng số ký tự làm số token thực tế.
- Không giả định hai model khác nhau có cùng tokenizer.
- Không giả định đổi phiên bản model mà usage sẽ giữ nguyên.
- Dùng số liệu do provider báo để hiệu chỉnh bộ ước lượng của ứng dụng.

Nếu cần dự đoán trước request có vừa context window hay không, ứng dụng có thể dùng tokenizer phù hợp với model hoặc một bộ ước lượng bảo thủ. Usage metadata sau response là cơ sở tốt để so sánh ước lượng với mức sử dụng thực tế.

## 2. Ba con số cần phân biệt

### Token đầu vào (prompt/input tokens)

Token đầu vào là lượng token provider tính cho phần request được gửi tới model. Trong Spring AI, metadata thường gọi trường này là `promptTokens`. Tùy provider, phần đầu vào có thể bao gồm:

- System message và các chỉ dẫn nền.
- User message và câu hỏi hiện tại.
- Lịch sử hội thoại được gửi lại trong request.
- Nội dung từ `PromptTemplate` sau khi điền tham số.
- Các đoạn tài liệu được truy xuất trong luồng RAG.
- Định nghĩa tool, tên tool và schema tham số.
- Kết quả tool được đưa lại vào hội thoại.
- Nội dung media hoặc biểu diễn nội bộ của ảnh, âm thanh và dữ liệu đa phương thức.
- Phần cấu trúc hoặc overhead do API/provider tính vào request.

Do đó, chỉ đo độ dài câu hỏi của người dùng sẽ đánh giá thiếu token đầu vào. Một prompt ngắn có thể tiêu thụ nhiều token nếu system instruction, lịch sử hoặc tool schema dài.

### Token đầu ra (completion/output tokens)

Token đầu ra là lượng token model sinh ra trong response. Trong metadata Spring AI, trường thường gặp là `completionTokens`.

Nội dung đầu ra có thể gồm:

- Văn bản trả lời.
- JSON hoặc structured output.
- Nội dung của assistant message yêu cầu gọi tool.
- Các phần nội dung khác do model sinh theo API.

Một số provider có cách tính riêng cho reasoning tokens, cached tokens, audio tokens hoặc các loại token phụ trợ. Có provider trả thêm thông tin chi tiết, có provider chỉ trả số tổng. Hãy đọc định nghĩa usage của provider đang dùng thay vì mặc định mọi loại token đều được tính giống nhau.

### Tổng token (total tokens)

Tổng token thường biểu diễn tổng mức sử dụng đầu vào và đầu ra của một lần gọi. Với cách tính phổ biến:

\[
T_{total} = T_{prompt} + T_{completion}
\]

Trong đó:

- `T_prompt`: token đầu vào.
- `T_completion`: token đầu ra.
- `T_total`: tổng token do provider báo.

Tuy nhiên, khi provider có các nhóm token chi tiết như cached input, reasoning hoặc media, cách phân rã và trường tổng có thể có ngữ nghĩa riêng. Hãy ưu tiên metadata provider trả về và không tự cộng thêm các trường con nếu chúng đã nằm trong `totalTokens`.

### Bảng so sánh

| Chỉ số | Câu hỏi được trả lời | Ứng dụng |
|---|---|---|
| Prompt/input tokens | Request đã đưa vào bao nhiêu token? | Theo dõi độ dài prompt, history và RAG context |
| Completion/output tokens | Model đã sinh bao nhiêu token? | Theo dõi độ dài câu trả lời và output budget |
| Total tokens | Một lần gọi đã sử dụng tổng cộng bao nhiêu token? | Theo dõi usage tổng và ước lượng chi phí |

## 3. Token usage và context window không giống nhau

Context window là giới hạn lượng ngữ cảnh mà model có thể xử lý trong một lần gọi. Token usage là lượng token thực tế được provider ghi nhận cho request đã thực hiện.

Một request có thể dành ngân sách cho đầu vào và đầu ra như sau:

\[
T_{input} + T_{output\_budget} + T_{safety} \leq C
\]

Trong đó `C` là giới hạn context áp dụng cho model/API, `T_output_budget` là phần chỗ dự kiến dành cho câu trả lời và `T_safety` là khoảng dự phòng do ứng dụng chọn. Các provider có thể áp dụng thêm giới hạn input và output riêng.

Ví dụ, nếu model có context window 16.000 token và ứng dụng dự kiến dành 1.500 token cho đầu ra cùng 500 token dự phòng, ngân sách đầu vào tối đa theo phép tính này là 14.000 token. Đây chỉ là ví dụ số học; cần kiểm tra giới hạn input/output riêng của provider trước khi triển khai.

Một request thực tế có thể chỉ dùng 600 token đầu ra dù giới hạn cho phép 1.500. Khi đó usage đầu ra là lượng thực tế được báo, còn `maxTokens` hoặc output limit là trần cho phép model sinh.

## 4. Đọc usage metadata từ `ChatResponse`

Khi provider hỗ trợ usage và adapter chuyển metadata vào Spring AI, có thể đọc số token từ `ChatResponse` sau khi gọi model.

Ví dụ với `ChatClient`:

```java
ChatResponse response = chatClient.prompt()
    .system("Trả lời ngắn gọn bằng tiếng Việt.")
    .user("Giải thích ChatModel trong Spring AI.")
    .call()
    .chatResponse();

var metadata = response.getMetadata();
var usage = metadata == null ? null : metadata.getUsage();

if (usage != null) {
    log.info(
        "AI token usage: prompt={}, completion={}, total={}",
        usage.getPromptTokens(),
        usage.getCompletionTokens(),
        usage.getTotalTokens()
    );
} else {
    log.info("AI token usage is unavailable for this response");
}
```

Các phương thức `getUsage()`, `getPromptTokens()`, `getCompletionTokens()` và `getTotalTokens()` là API usage phổ biến của Spring AI. Cần đối chiếu phiên bản Spring AI và provider starter của dự án vì kiểu metadata hoặc trường chi tiết có thể thay đổi. Không phải provider nào cũng trả đủ ba con số.

### Vì sao cần lấy `ChatResponse`?

Nếu chỉ gọi `.call().content()`, ứng dụng nhận phần văn bản nội dung. Khi cần usage, finish reason hoặc metadata khác, hãy lấy `.call().chatResponse()` để giữ toàn bộ response.

Tương tự, khi dùng `ChatModel` trực tiếp:

```java
Prompt prompt = new Prompt(List.of(
    new SystemMessage("Trả lời ngắn gọn."),
    new UserMessage("Token usage là gì?")
));

ChatResponse response = chatModel.call(prompt);
var metadata = response == null ? null : response.getMetadata();
var usage = metadata == null ? null : metadata.getUsage();
```

Nên kiểm tra null và khả năng metadata vắng mặt như ví dụ trước, đặc biệt khi ứng dụng hỗ trợ nhiều provider.

## 5. Chuẩn hóa usage thành dữ liệu của ứng dụng

Không nên để mọi tầng ứng dụng phụ thuộc trực tiếp vào kiểu `Usage` của Spring AI nếu chỉ cần ba chỉ số cơ bản. Có thể chuyển chúng sang record riêng:

```java
public record TokenUsage(
    Integer inputTokens,
    Integer outputTokens,
    Integer totalTokens,
    boolean reportedByProvider
) {}
```

Hàm ánh xạ:

```java
private TokenUsage toTokenUsage(ChatResponse response) {
    if (response == null || response.getMetadata() == null) {
        return new TokenUsage(null, null, null, false);
    }

    var usage = response.getMetadata().getUsage();
    if (usage == null) {
        return new TokenUsage(null, null, null, false);
    }

    return new TokenUsage(
        usage.getPromptTokens(),
        usage.getCompletionTokens(),
        usage.getTotalTokens(),
        true
    );
}
```

Ví dụ này thể hiện cách giữ riêng trường hợp provider không báo usage. Không thay giá trị thiếu bằng `0`, vì số 0 có nghĩa provider thực sự báo không sử dụng token, còn `null`/`reportedByProvider=false` có nghĩa không có dữ liệu.

Trong hệ thống nhiều provider, có thể mở rộng record để lưu thêm cached input tokens, reasoning tokens hoặc media usage nếu các tác vụ cần và adapter cung cấp. Giữ nguyên định nghĩa của từng trường; không gộp các loại token khác nhau vào một con số tùy tiện.

## 6. Những thành phần làm tăng token đầu vào

### System và user prompt

System instruction dài, nhiều quy tắc lặp hoặc ví dụ few-shot đều tiêu thụ token. User message cũng tiêu thụ token theo độ dài và cách token hóa. Hãy giữ chỉ dẫn rõ ràng, loại bỏ phần trùng lặp và chỉ đưa dữ liệu cần thiết.

### Lịch sử hội thoại

Nếu ứng dụng gửi lại lịch sử trong mỗi lượt, các message cũ có thể được tính lại trong prompt tokens của request mới. Một cuộc hội thoại dài vì thế có thể làm input usage tăng dần dù câu hỏi mới rất ngắn.

Các cách kiểm soát gồm cửa sổ trượt, tóm tắt lịch sử, lưu trạng thái nghiệp vụ có cấu trúc và chỉ nạp các message còn liên quan. Giới hạn số message không bảo đảm giới hạn token vì mỗi message có thể dài khác nhau.

### Dữ liệu truy xuất (RAG)

Các đoạn tài liệu được chèn vào prompt thường chiếm nhiều token. Truy xuất quá nhiều đoạn, lặp nội dung hoặc đưa metadata không cần thiết sẽ làm input usage tăng mà không chắc cải thiện chất lượng.

Hãy lọc theo mức liên quan, loại trùng lặp, giới hạn ngân sách cho context và giữ nguồn tham chiếu cần thiết. Nếu tài liệu dài, chia thành chunk và chọn đoạn phù hợp thay vì đưa toàn bộ tài liệu vào một request.

### Tool definitions và kết quả tool

Mô tả tool, schema tham số và kết quả tool có thể được gửi cùng prompt. Tool schema quá dài hoặc kết quả truy vấn lớn làm tăng token đầu vào. Mỗi vòng tool calling tiếp theo có thể gửi lại một phần lịch sử và kết quả trước đó.

Chỉ cung cấp tool cần thiết cho tác vụ, viết mô tả ngắn gọn và lọc kết quả ở backend trước khi đưa lại model.

### Media và đa phương thức

Ảnh, âm thanh và video có thể được tính bằng token hoặc đơn vị riêng theo model/provider. Số byte của file không cho biết trực tiếp số token media. Độ phân giải, crop, frame, thời lượng và phương thức mã hóa có thể ảnh hưởng usage.

Với tác vụ đa phương thức, hãy đọc metadata chi tiết do provider trả về nếu có. Không ước lượng chi phí ảnh hoặc âm thanh chỉ từ số ký tự của prompt văn bản.

## 7. Những yếu tố làm tăng token đầu ra

Đầu ra dài làm tăng completion tokens. Các yếu tố thường gặp:

- Yêu cầu giải thích chi tiết hoặc nhiều ví dụ.
- Danh sách có nhiều phần tử.
- JSON có nhiều trường hoặc cấu trúc lồng nhau.
- Nội dung được sinh qua nhiều bước hoặc nhiều lần gọi tool.
- Giới hạn output được đặt quá rộng so với nhu cầu.

Để kiểm soát output usage:

- Xác định độ dài và cấu trúc đầu ra cần thiết.
- Giới hạn số phần tử, số ý hoặc độ dài trường khi phù hợp.
- Chọn output token limit theo tác vụ.
- Chia báo cáo dài thành các phần nếu một response quá lớn.
- Kiểm tra finish reason để phát hiện nội dung có thể bị cắt.

Output limit chỉ đặt mức tối đa; nó không buộc model phải sinh đúng số token đó. Một tác vụ phân loại có thể chỉ dùng vài token dù giới hạn là 100.

## 8. Ước lượng và đối chiếu usage

Ứng dụng có thể ước lượng input tokens trước khi gửi để từ chối hoặc rút gọn request quá lớn. Sau khi nhận response, so sánh ước lượng với usage provider báo:

\[
\Delta T = T_{reported} - T_{estimated}
\]

Nếu chênh lệch thường xuyên lớn, bộ ước lượng có thể đang bỏ sót system message, history, tool schema, media hoặc overhead của provider. Hãy hiệu chỉnh theo model và loại tác vụ.

Không dùng một hệ số chuyển đổi ký tự sang token chung cho mọi ngôn ngữ và model. Nếu không có tokenizer chính xác, bộ ước lượng nên bảo thủ và có safety margin. Usage provider báo sau request là dữ liệu để cải thiện ước lượng ở các lần gọi sau.

### Một ví dụ theo dõi usage

Giả sử một request báo:

| Chỉ số | Số token |
|---|---:|
| Prompt/input tokens | 1.240 |
| Completion/output tokens | 360 |
| Total tokens | 1.600 |

Trong trường hợp cách tính của provider là tổng input cộng output, `1.240 + 360 = 1.600`. Ứng dụng có thể lưu ba chỉ số cùng provider, model, tác vụ và thời điểm để phân tích xu hướng. Các số liệu này chỉ minh họa, không đại diện cho usage mặc định của Spring AI.

## 9. Ước lượng chi phí từ token usage

Nếu provider tính giá theo một triệu token, có thể ước lượng chi phí cơ bản như sau:

\[
Cost = \frac{T_{input}}{1{,}000{,}000}P_{input}
      + \frac{T_{output}}{1{,}000{,}000}P_{output}
\]

Trong đó:

- `P_input`: giá cho một triệu token đầu vào.
- `P_output`: giá cho một triệu token đầu ra.
- `T_input`, `T_output`: số token được tính phí theo định nghĩa của provider.

Nếu provider có giá riêng cho cached input, reasoning, ảnh, âm thanh hoặc model cụ thể, cần thêm các thành phần tương ứng theo bảng giá và usage chi tiết của provider. Công thức trên chỉ là mô hình cơ bản; không thay thế hóa đơn thực tế. Giá, đơn vị tiền tệ, thuế và chính sách tính phí có thể thay đổi.

Không nhân `totalTokens` với một đơn giá duy nhất nếu input và output có giá khác nhau. Hãy giữ input/output tách biệt để tính đúng chi phí.

## 10. Theo dõi usage trong ứng dụng Spring Boot

Một thành phần theo dõi có thể nhận `TokenUsage` đã chuẩn hóa và lưu cùng metadata request:

```java
public record AiUsageEvent(
    String requestId,
    String taskType,
    String provider,
    String model,
    TokenUsage usage
) {}
```

Khi service gọi model:

1. Tạo request ID để liên kết log và trace.
2. Ghi nhận provider, model và loại tác vụ đã chọn.
3. Gửi prompt qua `ChatClient` hoặc `ChatModel`.
4. Đọc usage từ `ChatResponse` nếu có.
5. Chuẩn hóa dữ liệu thành `TokenUsage`.
6. Gửi event tới metrics, log cấu trúc hoặc hệ thống analytics.

Không ghi nguyên văn prompt, API key, Authorization header hoặc dữ liệu cá nhân chỉ để theo dõi token. Có thể ghi kích thước ước lượng, số message, số đoạn RAG, token usage và mã phiên bản prompt đã được lọc.

### Theo dõi theo chiều nào?

Các chiều phân tích hữu ích gồm:

- Provider và model.
- Tên tác vụ hoặc nhóm tính năng.
- Prompt version.
- Môi trường triển khai.
- Khoảng thời gian.
- Trạng thái thành công, lỗi hoặc bị cắt.

Tránh dùng user ID, conversation ID, prompt text hoặc request ID làm nhãn metric có cardinality cao. Những định danh này phù hợp hơn với log/trace có kiểm soát.

## 11. Lưu ý khi dùng streaming

Với lời gọi đồng bộ, ứng dụng thường nhận một `ChatResponse` sau khi model hoàn tất. Với streaming, ứng dụng nhận nhiều phần response. Metadata usage có thể chỉ xuất hiện ở chunk cuối, được gửi riêng hoặc không được provider hỗ trợ trong stream.

Nếu cần usage khi streaming, hãy giữ response metadata thay vì chỉ lấy text content:

```java
Flux<ChatResponse> responseStream = chatClient.prompt()
    .user("Giải thích ngắn gọn cách Spring AI gọi ChatModel.")
    .stream()
    .chatResponse();
```

Sau đó, ứng dụng có thể quan sát từng chunk và ghi nhận usage khi metadata được cung cấp. API streaming và vị trí usage cuối stream phụ thuộc phiên bản Spring AI/provider; cần kiểm thử adapter đang dùng.

Không cộng `promptTokens` từ mọi chunk nếu provider lặp lại cùng usage metadata trên mỗi chunk, vì có thể đếm trùng. Cũng không giả định cộng completion token của từng chunk luôn bằng tổng provider báo nếu có reasoning, media hoặc metadata cuối stream. Ưu tiên usage tổng hợp mà provider gửi ở vị trí được tài liệu hóa.

Nếu ứng dụng chỉ gọi `.stream().content()`, metadata có thể không còn trong luồng text mà caller nhận được. Hãy dùng luồng `ChatResponse` khi usage là yêu cầu quan sát.

## 12. Tool calling và nhiều lần gọi model

Một quy trình có tool có thể tạo ra nhiều lần gọi model:

1. Gửi prompt cùng tool definitions.
2. Model trả assistant message yêu cầu gọi tool.
3. Backend kiểm tra quyền và thực thi tool.
4. Đưa kết quả tool vào prompt tiếp theo.
5. Gọi model lần nữa để tạo câu trả lời cuối.

Mỗi lần gọi có thể có usage riêng. Nếu muốn tính tổng cho toàn bộ tác vụ, hãy cộng usage của các lần gọi đã được xác định là độc lập, tránh cộng trùng metadata lặp hoặc retry bị ghi nhận hai lần. Ghi request ID hoặc operation ID để liên kết các lượt trong cùng một tác vụ.

Kết quả tool lớn có thể làm input usage ở lượt sau tăng mạnh. Nên lọc hoặc tổng hợp dữ liệu ở backend trước khi đưa lại model.

## 13. Xử lý khi usage metadata thiếu hoặc bất thường

Không phải mọi response đều có usage. Một số provider không cung cấp số liệu ở một endpoint, một chế độ streaming hoặc một loại model. Một số adapter có thể chỉ ánh xạ một phần metadata.

Ứng dụng nên phân biệt các trường hợp:

- **Usage có đầy đủ**: lưu prompt, completion và total theo metadata provider.
- **Usage có một phần**: lưu các trường có sẵn và đánh dấu phần còn thiếu.
- **Usage không được cung cấp**: đánh dấu `reportedByProvider=false`; có thể giữ ước lượng riêng.
- **Usage không nhất quán**: ghi nhận để kiểm tra adapter/provider; không tự sửa dữ liệu gốc trong log.

Nếu `totalTokens` khác tổng hai trường prompt/completion, đừng lập tức coi response lỗi. Kiểm tra định nghĩa của provider, các nhóm token phụ trợ và cách adapter ánh xạ. Có thể lưu cả số liệu gốc và giá trị suy ra, nhưng phải gắn nhãn nguồn rõ ràng.

Không biến usage thiếu thành số 0. Nếu cần dashboard, hãy hiển thị số request có usage và số request không có usage riêng để tránh làm sai tổng thống kê.

## 14. Kiểm thử token usage

### Unit test cho ánh xạ metadata

Kiểm tra các trường hợp:

- Usage đầy đủ với prompt, completion và total.
- Metadata hoặc usage là null.
- Chỉ có một vài trường usage.
- Response không có nội dung nhưng có usage.
- Nội dung thành công nhưng provider không báo usage.
- Các trường chi tiết bổ sung không làm tổng bị cộng trùng.

### Integration test provider

Với provider test có hỗ trợ usage, gửi prompt ngắn và xác nhận adapter ánh xạ metadata. Không nên khẳng định một prompt luôn có đúng một con số token cố định qua mọi phiên bản model hoặc tokenizer. Kiểm tra usage có mặt, giá trị không âm và cách ánh xạ trường thay vì phụ thuộc vào số tuyệt đối nếu con số đó có thể thay đổi.

### Kiểm thử ngân sách

Tạo input gần giới hạn, có lịch sử, RAG context và tool schema. Kiểm tra ứng dụng ước lượng và rút gọn trước khi gửi. Sau response, so sánh usage thực tế với ước lượng để đo độ lệch.

### Kiểm thử chi phí và quan sát

Dùng usage giả lập để xác nhận công thức tính chi phí, phân biệt input/output rate và xử lý cached tokens nếu có. Kiểm tra log/metric không chứa prompt đầy đủ, secret hoặc định danh có cardinality cao.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Coi số ký tự là số token | Ước lượng sai, dễ vượt context | Dùng tokenizer phù hợp hoặc ước lượng bảo thủ |
| Chỉ tính câu hỏi user | Bỏ sót system, history, RAG và tools | Tính toàn bộ request |
| Nhầm output limit với output usage | Báo cáo sai mức model thực sự sinh | Phân biệt trần cấu hình và số token provider báo |
| Coi usage thiếu là 0 | Làm sai thống kê và chi phí | Dùng null/trạng thái unavailable |
| Cộng usage mọi stream chunk | Có thể đếm trùng | Dùng metadata tổng hợp đúng vị trí |
| Dùng một đơn giá cho total tokens | Sai khi input/output có giá khác nhau | Tính riêng input và output |
| Ghi prompt vào log để debug token | Rủi ro lộ dữ liệu | Ghi usage, kích thước và mã phiên bản đã lọc |
| So sánh token giữa các model mà không xét tokenizer | Kết luận sai về độ dài và chi phí | Phân tích theo từng model/provider |

## 16. Quy trình áp dụng trong tính năng Spring AI

Khi cần theo dõi token usage cho một tính năng, có thể thực hiện theo thứ tự:

1. Xác định provider/model và kiểm tra adapter có trả usage hay không.
2. Dựng prompt từ system, user, history, RAG và tools theo ngân sách.
3. Gọi model và lấy `ChatResponse` thay vì chỉ lấy text nếu cần metadata.
4. Đọc `getUsage()` và kiểm tra trường hợp null hoặc thiếu trường.
5. Ánh xạ sang DTO usage của ứng dụng, giữ rõ nguồn provider hay ước lượng.
6. Ghi usage cùng provider, model, task type và request ID đã được quản lý.
7. Tính chi phí bằng giá input/output tương ứng nếu cần.
8. Với streaming, xác định nơi provider gửi usage cuối và tránh cộng trùng chunk.
9. Với tool calling, tổng hợp usage của từng lần gọi trong một operation có kiểm soát.
10. Dùng dữ liệu thực tế để hiệu chỉnh token estimator và prompt budget.

## Kết luận

Token đầu vào đo lượng nội dung request được gửi tới model; token đầu ra đo lượng nội dung model sinh; tổng token biểu diễn mức sử dụng của lần gọi theo định nghĩa provider. Trong Spring AI, các số liệu này có thể được đọc từ usage metadata của `ChatResponse` khi provider và adapter hỗ trợ.

Hãy lấy `ChatResponse` khi cần quan sát usage, xử lý rõ metadata thiếu, tách input và output khi tính chi phí, và tính cả system prompt, lịch sử, RAG, tool schema cùng media trong ngân sách. Usage thực tế giúp hiệu chỉnh ước lượng và theo dõi vận hành; ứng dụng vẫn cần kiểm soát prompt trước khi gửi và bảo vệ dữ liệu trong log.
