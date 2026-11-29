# Thông tin mô hình, mã yêu cầu và metadata của nhà cung cấp

Khi nhận kết quả từ Spring AI, phần văn bản do mô hình sinh ra chỉ là một phần của response. Ứng dụng còn có thể cần biết model nào đã xử lý request, provider trả về mã định danh nào, lần sinh kết thúc vì lý do gì và đã sử dụng bao nhiêu token. Những thông tin này giúp truy vết lỗi, phân tích chi phí, đánh giá chất lượng và giải thích sự khác nhau giữa các lần gọi.

Spring AI biểu diễn kết quả chat bằng `ChatResponse`. Response có thể chứa một hoặc nhiều generation cùng metadata ở cấp response và cấp generation. Provider integration ánh xạ một phần thông tin từ API riêng sang cấu trúc chung; các trường còn lại có thể khác nhau hoặc không được cung cấp. Vì vậy, cần phân biệt metadata chuẩn của Spring AI với header và dữ liệu đặc thù của từng nhà cung cấp.

## 1. Nội dung và metadata của một response

Một response thường có các thành phần sau:

| Thành phần | Nội dung | Mục đích sử dụng |
| --- | --- | --- |
| Generation | Nội dung được model sinh ra | Đọc văn bản hoặc output có cấu trúc |
| Generation metadata | Thông tin gắn với một generation, ví dụ finish reason | Biết lượt sinh kết thúc như thế nào |
| Response metadata | Thông tin chung của response như ID, model và usage nếu provider trả về | Truy vết, phân tích model và chi phí |
| Provider-specific metadata | Trường riêng của provider hoặc thông tin từ HTTP response headers | Điều tra sự cố và khai thác tính năng riêng khi cần |

Với `ChatClient`, ứng dụng có thể lấy response đầy đủ qua `.call().chatResponse()`. Khi gọi `ChatModel` trực tiếp, phương thức `call(prompt)` trả về `ChatResponse`:

```java
ChatResponse response = chatModel.call(prompt);
```

Nếu chỉ gọi `.content()`, ứng dụng nhận phần văn bản thuận tiện để hiển thị hoặc xử lý đơn giản, nhưng không giữ toàn bộ metadata trong biến kết quả. Khi cần theo dõi model, usage hoặc finish reason, hãy giữ `ChatResponse`.

## 2. Đọc model và response ID

Metadata chung của response có thể cung cấp ID và tên model do provider trả về:

```java
ChatResponse response = chatModel.call(prompt);

var responseMetadata = response.getMetadata();
String responseId = responseMetadata.getId();
String returnedModel = responseMetadata.getModel();

System.out.println("Response ID: " + responseId);
System.out.println("Model reported: " + returnedModel);
```

`responseId` là định danh response mà integration nhận được từ provider nếu API cung cấp và implementation ánh xạ trường đó. `returnedModel` là tên model được báo trong metadata; có thể không phải một phiên bản bất biến. Một số provider không trả đủ các trường này, nên ứng dụng phải chấp nhận giá trị thiếu.

Nên phân biệt model được yêu cầu với model được báo trong response:

- **Requested model:** giá trị ứng dụng cấu hình trong `ChatOptions`, alias hoặc deployment name.
- **Returned model:** giá trị provider trả về trong metadata, nếu có.

Hai giá trị có thể khác nhau vì alias được phân giải, deployment trỏ đến một model cụ thể hoặc provider chuẩn hóa tên. Hãy lưu cả hai nếu cần kiểm toán cấu hình và truy vết thay đổi. Với Azure hoặc dịch vụ deployment, tên deployment do ứng dụng gửi không nhất thiết giống tên model mà response báo.

## 3. Phân biệt các loại mã định danh

Từ “request ID” thường được dùng chung cho nhiều mã khác nhau. Trong hệ thống thực tế, cần phân biệt ít nhất bốn loại:

| Mã định danh | Ai tạo? | Phạm vi và mục đích |
| --- | --- | --- |
| Application correlation ID | Ứng dụng hoặc API gateway | Liên kết request nghiệp vụ với các lần gọi AI, database và tool liên quan |
| Provider HTTP request ID | Provider/gateway ở tầng HTTP | Giúp tra cứu một request cụ thể trong log hoặc hệ thống hỗ trợ của provider |
| Response ID | Provider/model API | Định danh response trong body, nếu API trả về; có thể được Spring AI ánh xạ vào metadata |
| Trace ID / span ID | Hệ thống tracing | Liên kết các span trong một trace phân tán và đo thời gian từng công đoạn |

Các mã này không thể thay thế cho nhau. Một correlation ID của ứng dụng có thể gắn với nhiều lần gọi model; một trace có thể chứa nhiều span; response ID thường đại diện cho một response; provider request ID có thể nằm trong HTTP header và khác ID trong response body.

Ví dụ, một request hỗ trợ khách hàng có thể truy xuất tài liệu, gọi model, thực hiện tool tra cứu đơn hàng rồi gọi model lần nữa. Correlation ID của request nghiệp vụ giúp liên kết toàn bộ chuỗi đó. Mỗi lần gọi model có thể có response ID và provider request ID riêng.

Không tự tạo correlation ID rồi ghi nhãn nó là provider request ID. Nếu cần gửi yêu cầu hỗ trợ cho provider, hãy lấy đúng mã provider trả về và giữ tên header hoặc trường nguồn gốc của nó.

## 4. Đọc token usage

Khi provider trả usage, metadata có thể cho biết số token đầu vào và đầu ra:

```java
var usage = response.getMetadata().getUsage();

if (usage != null) {
    var promptTokens = usage.getPromptTokens();
    var completionTokens = usage.getCompletionTokens();
    var totalTokens = usage.getTotalTokens();

    System.out.println("Prompt tokens: " + promptTokens);
    System.out.println("Completion tokens: " + completionTokens);
    System.out.println("Total tokens: " + totalTokens);
}
```

Tên và kiểu dữ liệu cụ thể của các trường usage phụ thuộc phiên bản Spring AI. Một số provider không trả usage trong mọi chế độ hoặc chỉ trả khi bật tùy chọn tương ứng. Vì vậy, luôn xử lý trường hợp usage không có.

Thông thường:

- **Prompt/input tokens** phản ánh lượng token dùng để xử lý phần đầu vào, có thể bao gồm system message, lịch sử hội thoại và ngữ cảnh retrieval.
- **Completion/output tokens** phản ánh lượng token sinh ra trong response.
- **Total tokens** là tổng theo cách tính của provider.

Đừng chỉ nhìn số ký tự để ước tính token. Tokenizer của model có thể chia văn bản, mã nguồn, ngôn ngữ và dữ liệu đa phương thức theo cách khác nhau. Với hình ảnh, âm thanh hoặc video, usage có thể có thành phần riêng và không thể suy ra chỉ từ độ dài văn bản.

## 5. Từ usage đến chi phí

Usage là dữ liệu đầu vào để ước tính chi phí, nhưng không nhất thiết là hóa đơn cuối cùng. Mỗi model/provider có bảng giá, cách tính token và các loại usage khác nhau. Một phép tính đơn giản có thể có dạng:

\[
\text{Chi phí ước tính} =
\text{input tokens} \times \text{đơn giá input} +
\text{output tokens} \times \text{đơn giá output}
\]

Đây chỉ là mô hình minh họa. Khi tính chi phí thực tế, cần xét model và phiên bản, cache token, reasoning token, loại media, vùng dịch vụ, batch hoặc các khoản phí khác nếu provider áp dụng. Không dùng một đơn giá chung cho tất cả model.

Trong hội thoại nhiều lượt, prompt của lần gọi sau có thể chứa lịch sử đã gửi ở những lần trước. Vì vậy, tổng prompt tokens qua các lượt có thể lớn hơn nhiều so với số ký tự người dùng vừa nhập ở lượt hiện tại.

## 6. Đọc finish reason và metadata của generation

Response metadata cho biết thông tin chung; generation metadata có thể cho biết lý do một generation kết thúc. Ví dụ:

```java
var generations = response.getResults();

for (var generation : generations) {
    String text = generation.getOutput().getText();
    String finishReason = generation.getMetadata().getFinishReason();

    // Kiểm tra nội dung và diễn giải finishReason theo provider.
}
```

Finish reason có thể chỉ ra model đã kết thúc bình thường, chạm giới hạn token hoặc yêu cầu tool call. Tên giá trị khác nhau theo API; ví dụ `stop`, `length` và `tool_calls` là cách gọi thường gặp ở một số provider, không phải enum chuẩn áp dụng cho tất cả.

Nếu response có nhiều generation, không nên mặc định chỉ có một kết quả. Hãy đọc `getResults()` khi use case cần xử lý tất cả candidate; chỉ dùng `getResult()` khi chủ đích là lấy generation đầu tiên theo hợp đồng API.

Không coi finish reason là bằng chứng duy nhất rằng nội dung đã đúng. Một response kết thúc bình thường vẫn có thể sai dữ kiện, thiếu trường hoặc vi phạm quy tắc nghiệp vụ. Một response dừng do stop sequence cũng có thể là hợp lệ nếu ứng dụng đã định nghĩa rõ marker kết thúc.

## 7. Metadata chuẩn và metadata riêng của provider

Spring AI chuẩn hóa một số trường phổ biến để ứng dụng có thể làm việc qua abstraction chung. Tuy nhiên, provider có thể trả thêm dữ liệu riêng như thông tin lọc nội dung, rate limit, cache usage, fingerprint của model, chi tiết tool hoặc mã hỗ trợ.

Không nên giả định mọi trường đặc thù đều có mặt trong `ChatResponseMetadata` hoặc có cùng tên giữa các starter. Một số dữ liệu có thể được ánh xạ vào metadata mở rộng; một số chỉ có ở HTTP response headers hoặc kiểu response riêng của provider; một số có thể không được integration hiện tại công khai.

Khi cần một trường đặc thù:

1. Xác định trường đó đến từ response body hay HTTP header.
2. Kiểm tra provider integration và phiên bản Spring AI có giữ lại trường đó không.
3. Ưu tiên abstraction chung nếu trường đã được chuẩn hóa.
4. Nếu cần API riêng, cô lập phần phụ thuộc provider ở adapter hoặc lớp tích hợp riêng.
5. Khi trường không có, xử lý như dữ liệu tùy chọn; không làm hỏng luồng nghiệp vụ chính.

Ví dụ, một số provider trả request ID trong header như `x-request-id`. Không thể suy ra header này luôn có trong `ChatResponse.getMetadata().getId()`. Nếu integration không đưa header vào metadata, cần dùng cơ chế quan sát HTTP client hoặc hook/interceptor được hỗ trợ bởi cấu hình provider để thu thập nó. Tránh viết code phụ thuộc vào chi tiết nội bộ không được API công khai bảo đảm.

## 8. Ghi nhận metadata an toàn trong ứng dụng

Một bản ghi phục vụ quan sát có thể lưu các trường sau:

| Trường | Ví dụ nội dung | Lưu ý |
| --- | --- | --- |
| Correlation ID | ID của request nghiệp vụ | Tạo ở tầng ứng dụng và truyền xuyên suốt luồng xử lý |
| Provider | Tên integration | Ví dụ OpenAI hoặc Azure OpenAI |
| Requested model/deployment | Giá trị cấu hình đã dùng | Lưu alias và đích cấu hình nếu cần |
| Returned model | Tên model provider báo về | Có thể vắng mặt hoặc không phải snapshot cố định |
| Response ID | ID từ response body | Không đồng nhất với HTTP request ID |
| Provider request ID | ID từ header hoặc metadata provider | Lưu kèm tên trường/header và nguồn thu thập |
| Usage | Prompt, completion và total tokens | Có thể thiếu hoặc có thêm loại token riêng |
| Finish reason | Lý do kết thúc generation | Chuẩn hóa để phân tích nhưng vẫn giữ giá trị gốc nếu cần |
| Latency và status | Thời gian, trạng thái thành công/lỗi | Liên kết với trace/span nếu có |

Không ghi API key, access token, cookie, system prompt nhạy cảm hoặc toàn bộ dữ liệu người dùng vào log thông thường. Prompt và response có thể chứa thông tin cá nhân, dữ liệu khách hàng hoặc bí mật kinh doanh. Nếu cần lưu nội dung để điều tra, phải có mục đích, phân quyền, khử nhạy cảm và thời hạn lưu rõ ràng.

Nên dùng structured logging hoặc telemetry có schema thống nhất thay vì ghép tất cả thành một chuỗi log tự do. Cần kiểm soát cardinality của metric: response ID, request ID và correlation ID phù hợp làm thuộc tính log/trace, thường không phù hợp làm label metric vì mỗi giá trị có thể duy nhất.

## 9. Kết hợp metadata với tracing

Một request nghiệp vụ có thể gồm nhiều bước. Tracing giúp quan sát thời gian và quan hệ cha/con giữa các bước:

```mermaid
flowchart TD
    A[HTTP request] --> B[Application span\ncorrelation ID]
    B --> C[Retrieval span]
    B --> D[ChatModel call span]
    D --> E[Provider HTTP request]
    B --> F[Tool callback span]
    B --> G[Response validation span]
```

Correlation ID giúp tìm toàn bộ log liên quan; trace ID liên kết các span; provider request ID giúp đối chiếu với hệ thống provider. Nếu có retry, mỗi lần thử nên có span hoặc attempt riêng nhưng vẫn nằm trong trace/correlation của request nghiệp vụ.

Metadata của model và usage bổ sung thông tin cho span hoặc log tương ứng. Tránh đưa các ID có cardinality cao vào metric label. Cũng không nên đặt prompt đầy đủ hoặc nội dung response vào trace attributes nếu chưa có chính sách dữ liệu phù hợp.

## 10. Metadata trong streaming

Với streaming, dữ liệu thường đến theo nhiều chunk. Các chunk trung gian có thể chỉ chứa phần nội dung và không mang usage hoặc finish reason. Một số provider chỉ gửi usage ở chunk cuối khi bật tùy chọn tương ứng; một số integration có thể không chuyển tiếp đầy đủ metadata cuối.

Vì vậy:

- Không cộng usage của mọi chunk nếu provider lặp lại metadata tổng ở nhiều chunk.
- Không kết luận finish reason từ chunk đầu hoặc chunk giữa.
- Theo dõi tín hiệu hoàn tất, lỗi và hủy subscription riêng biệt.
- Nếu cần báo cáo chi phí, dùng usage cuối cùng do provider cung cấp hoặc cơ chế thống kê được tài liệu hóa.
- Nếu metadata không có, đánh dấu là unavailable thay vì tự suy ra con số chính xác.

Nếu ứng dụng cần `ChatResponse` cuối cùng có metadata đầy đủ, hãy kiểm tra khả năng của API streaming trong đúng phiên bản provider đang dùng và thiết kế bước tổng hợp response phù hợp.

## 11. Kiểm thử và xử lý metadata thiếu

Không phải mọi provider đều trả đủ metadata trong mọi tình huống. Unit test nên xác minh ứng dụng hoạt động an toàn khi:

1. Response có ID và model.
2. Response thiếu ID hoặc tên model.
3. Usage có đủ prompt/completion/total tokens.
4. Usage không được provider cung cấp.
5. Generation không có finish reason hoặc trả giá trị chưa được biết.
6. Response có nhiều generation.
7. Provider request ID chỉ xuất hiện trong HTTP header.
8. Streaming kết thúc nhưng không có usage cuối.

Khi metadata thiếu, ứng dụng vẫn có thể trả nội dung nếu nội dung hợp lệ và tác vụ cho phép. Đối với tác vụ cần kiểm toán hoặc kiểm soát ngân sách chặt, có thể đánh dấu request là thiếu telemetry, phát cảnh báo hoặc chuyển sang provider/configuration có metadata cần thiết. Không tự gán giá trị mặc định như model ID hoặc token count giả rồi lưu như dữ liệu thực.

## 12. Tự kiểm tra

1. `ChatResponse` khác nội dung trả về từ `.content()` ở khả năng truy cập thông tin nào?
2. Requested model và returned model có thể khác nhau trong những tình huống nào?
3. Vì sao response ID không nhất thiết là provider HTTP request ID?
4. Correlation ID và trace ID giúp điều tra các lần gọi AI ra sao?
5. Usage gồm những loại token nào và vì sao usage không luôn bằng hóa đơn cuối cùng?
6. Vì sao không nên cộng token usage của mọi chunk streaming một cách máy móc?
7. Khi provider không trả metadata cần thiết, ứng dụng nên xử lý như thế nào?

Metadata giúp giải thích một lần gọi mô hình đã diễn ra như thế nào: model nào được báo, response nào được tạo, lượng token và lý do kết thúc nếu có. Hãy phân biệt các loại ID, giữ cả cấu hình yêu cầu lẫn thông tin provider xác nhận, xử lý trường thiếu một cách tường minh và lưu vết mà không làm lộ dữ liệu nhạy cảm.
