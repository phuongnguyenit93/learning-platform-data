# Sử dụng điểm truy cập tương thích OpenAI và kiểm tra mức tương thích

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích ý nghĩa của một API tương thích OpenAI và giới hạn của tuyên bố tương thích.
- Cấu hình Spring AI OpenAI integration để gọi một endpoint do nhà cung cấp khác vận hành.
- Phân biệt base URL, đường dẫn endpoint, model ID và thông tin xác thực.
- Kiểm tra các khả năng như chat completion, streaming, tool calling, structured output và đa phương thức.
- Chẩn đoán lỗi giao thức, xác thực, giới hạn dịch vụ và khác biệt giữa các provider.

## 1. API tương thích OpenAI là gì?

Nhiều dịch vụ AI và máy chủ mô hình tự triển khai cung cấp endpoint theo định dạng request/response tương tự OpenAI. Ứng dụng đã dùng một client hỗ trợ giao thức này có thể kết nối đến endpoint đó bằng cách thay đổi địa chỉ dịch vụ, model ID và thông tin xác thực.

Trong Spring AI, OpenAI integration cung cấp adapter để chuyển yêu cầu từ abstraction như `ChatModel` hoặc `ChatClient` sang định dạng API mà endpoint tương thích OpenAI hiểu. Vì vậy, ứng dụng có thể dùng cùng cách gọi ở tầng nghiệp vụ trong khi thay đổi đích kết nối theo môi trường.

Tuy nhiên, cụm từ **OpenAI-compatible** không phải chứng nhận rằng mọi tính năng đều giống hệt. Một endpoint có thể chỉ hỗ trợ chat completions cơ bản, nhưng chưa hỗ trợ streaming, tool calling, JSON schema, hình ảnh hoặc metadata usage. Một số dịch vụ chỉ tương thích với một phần schema, hoặc có quy tắc riêng về model ID, header và giới hạn request.

Điểm cần xác minh là hợp đồng API thực tế mà endpoint triển khai, không chỉ tên gọi “compatible” trên trang giới thiệu.

## 2. Các thành phần của một lần gọi

Một request chat completion theo giao thức OpenAI thường có các thành phần sau:

| Thành phần | Ý nghĩa |
| --- | --- |
| Base URL | Địa chỉ gốc của dịch vụ, ví dụ máy chủ cục bộ hoặc gateway do nhà cung cấp công bố. |
| Endpoint path | Đường dẫn API cụ thể, thường là `/v1/chat/completions` đối với Chat Completions API. |
| Authentication | Thông tin xác thực, thường được gửi qua header `Authorization: Bearer ...`; một số dịch vụ có cơ chế riêng. |
| Model ID | Tên hoặc mã định danh model mà endpoint yêu cầu trong request. |
| Messages | Danh sách thông điệp với vai trò như `system`, `user` và `assistant`. |
| Options | Các tham số sinh như `temperature`, `top_p`, giới hạn token hoặc chế độ phản hồi có cấu trúc nếu được hỗ trợ. |

Luồng xử lý tổng quát:

```mermaid
sequenceDiagram
    participant App as Ứng dụng Spring Boot
    participant AI as Spring AI OpenAI adapter
    participant EP as OpenAI-compatible endpoint
    participant Model as Model được chọn
    App->>AI: ChatClient / ChatModel request
    AI->>AI: Chuyển Prompt và options thành request
    AI->>EP: HTTP request + authentication
    EP->>Model: Chuyển request đến model
    Model-->>EP: Nội dung sinh và metadata
    EP-->>AI: Response theo schema tương thích
    AI-->>App: ChatResponse / nội dung
```

Spring AI chịu trách nhiệm ánh xạ API ở phía ứng dụng. Endpoint chịu trách nhiệm xác thực, định tuyến đến model và trả kết quả. Nếu một phía hiểu khác schema hoặc semantics của phía kia, request có thể bị từ chối hoặc kết quả có thể thiếu thông tin.

## 3. Cấu hình endpoint tương thích bằng Spring AI

Để dùng OpenAI integration với dịch vụ khác, trước hết thêm starter OpenAI tương ứng với phiên bản Spring AI của dự án. Tên artifact có thể thay đổi theo dòng phiên bản; hãy dùng dependency management/BOM tương thích với Spring Boot và Spring AI đang sử dụng.

Ví dụ cấu hình trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      base-url: ${AI_BASE_URL}
      api-key: ${AI_API_KEY}
      chat:
        options:
          model: ${AI_MODEL}
          temperature: 0.2
```

Các biến có ý nghĩa:

- `AI_BASE_URL`: base URL do nhà cung cấp endpoint công bố.
- `AI_API_KEY`: credential được endpoint yêu cầu. Một số máy chủ cục bộ cho phép giá trị giả hoặc không yêu cầu key; chỉ cấu hình như vậy khi tài liệu endpoint xác nhận.
- `AI_MODEL`: model ID tồn tại trên dịch vụ đích. Tên model của một provider không nhất thiết dùng được ở provider khác.
- `temperature`: ví dụ về một tùy chọn sinh; endpoint có thể bỏ qua hoặc không hỗ trợ tùy chọn này.

Với OpenAI integration, đường dẫn chat completions thường được adapter quản lý riêng với base URL. Hãy xem tài liệu đúng phiên bản Spring AI và endpoint để biết path mặc định hoặc property tùy chỉnh path nếu dịch vụ dùng đường dẫn khác. Không ghép lặp `/v1` vào base URL khi adapter cũng tự thêm phần đó; URL cuối cùng phải trỏ đúng endpoint mà nhà cung cấp công bố.

Ví dụ, một máy chủ phát triển có thể công bố base URL `http://localhost:1234` và hỗ trợ đường dẫn `/v1/chat/completions`. Một gateway khác có thể công bố base URL và path riêng. Đây chỉ là ví dụ minh họa cấu trúc; luôn dùng địa chỉ và path chính xác của dịch vụ đang triển khai.

Đối với OpenAI chính thức, base URL mặc định thường đã được tích hợp trong thư viện. Khi chuyển sang endpoint khác, chỉ ghi đè base URL khi cần. Không đưa API key thật vào file YAML được commit lên repository; dùng secret manager, biến môi trường hoặc file secret được mount.

## 4. Xác minh endpoint bằng một request cơ bản

Trước khi kiểm tra tích hợp Spring AI, cần xác nhận endpoint có thể nhận một request chat completion đơn giản. Có thể dùng công cụ HTTP hoặc `curl` theo mẫu sau:

```bash
curl "$AI_BASE_URL/v1/chat/completions" \
  -H "Authorization: Bearer $AI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "example-model",
    "messages": [
      {"role": "user", "content": "Trả lời bằng một câu ngắn."}
    ]
  }'
```

Thay `example-model`, base URL và đường dẫn bằng thông tin do endpoint cung cấp. Nếu endpoint không yêu cầu Bearer token, hãy làm theo cơ chế xác thực của nó thay vì gửi một credential tùy ý. Tránh lưu API key trong lịch sử shell hoặc chia sẻ request chứa bí mật.

Với một response chat completion phổ biến, cần kiểm tra ít nhất:

- HTTP status thành công.
- JSON response có danh sách `choices` phù hợp.
- Nội dung trả về nằm trong message của choice được chọn.
- Nếu có `usage`, các trường token usage có kiểu dữ liệu và ý nghĩa như mong đợi.
- Model được phản hồi là model mà endpoint thực sự sử dụng, nếu dịch vụ cung cấp trường này.

Một request thành công chỉ chứng minh luồng chat cơ bản hoạt động. Nó chưa chứng minh streaming, tool calling, JSON mode hoặc hình ảnh cũng tương thích.

## 5. Gọi endpoint từ ChatClient

Khi starter và cấu hình đã được nạp, Spring Boot có thể cung cấp `ChatModel` cùng `ChatClient.Builder` phù hợp. Mã nghiệp vụ sử dụng API Spring AI mà không cần tự xây HTTP request cho từng provider.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class EndpointAssistant {

    private final ChatClient chatClient;

    public EndpointAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
                .system("Trả lời ngắn gọn và chỉ sử dụng thông tin có căn cứ.")
                .user(question)
                .call()
                .content();
    }
}
```

Nếu endpoint trả response đúng định dạng mà adapter hỗ trợ, `ChatClient` có thể xử lý response và trả nội dung. Nếu nhận lỗi 404, 400 hoặc lỗi parse response, hãy xác định URL cuối cùng, schema request và response thực tế trước khi thay đổi mã nghiệp vụ.

Để quan sát metadata ngoài nội dung, có thể dùng API của Spring AI trả về `ChatResponse` thay vì chỉ lấy `.content()`. Các trường metadata khả dụng phụ thuộc adapter và endpoint; không giả định mọi provider đều trả đầy đủ usage, finish reason hoặc model ID.

## 6. Kiểm tra mức tương thích theo từng khả năng

Nên đánh giá endpoint theo từng tính năng mà ứng dụng thực sự sử dụng. Ma trận dưới đây là danh sách kiểm tra, không phải cam kết rằng mọi endpoint đều hỗ trợ các tính năng đó.

| Khả năng | Điều cần xác minh | Rủi ro khi không tương thích |
| --- | --- | --- |
| Chat completions cơ bản | Nhận `messages`, `model` và trả `choices[].message`. | Request bị từ chối hoặc response không parse được. |
| System/developer messages | Hỗ trợ các role mà adapter gửi và quy tắc thứ tự thông điệp. | Chỉ dẫn bị bỏ qua, chuyển đổi hoặc từ chối. |
| Generation options | `temperature`, `top_p`, giới hạn output token, stop sequences. | Tham số bị bỏ qua, đổi tên hoặc trả lỗi validation. |
| Streaming | Trả Server-Sent Events theo định dạng chunk mà adapter hiểu. | Không nhận được token từng phần hoặc stream kết thúc lỗi. |
| Tool/function calling | Hỗ trợ schema tools, tool choice và cấu trúc tool call trong response. | Model chỉ trả văn bản thay vì yêu cầu gọi công cụ. |
| Structured output | Hỗ trợ JSON mode hoặc JSON schema ở đúng mức adapter sử dụng. | JSON sai cấu trúc hoặc tham số format bị từ chối. |
| Multimodal | Hỗ trợ content parts như text và image, cùng định dạng ảnh được yêu cầu. | Request chứa ảnh bị từ chối hoặc phần ảnh bị bỏ qua. |
| Usage và finish reason | Trả metadata token usage, finish reason và các trường liên quan. | Thiếu số liệu theo dõi chi phí hoặc trạng thái hoàn tất. |
| Embeddings | Có endpoint embeddings và schema riêng nếu ứng dụng cần vector. | Chat endpoint hoạt động nhưng luồng embedding không dùng được. |

Một endpoint chỉ hỗ trợ chat completions không mặc nhiên hỗ trợ embeddings. Tương tự, hỗ trợ ảnh không đồng nghĩa hỗ trợ audio hoặc video. Cần kiểm tra riêng từng loại dữ liệu và API.

## 7. Streaming và định dạng Server-Sent Events

Với streaming, endpoint thường trả các chunk theo giao thức Server-Sent Events (SSE). Mỗi chunk chứa một phần nội dung được sinh; stream thường kết thúc bằng một marker kết thúc theo giao thức. Một số máy chủ có thể gửi chunk theo cấu trúc khác hoặc chỉ hỗ trợ response hoàn chỉnh.

Ví dụ sử dụng API streaming của `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class StreamingAssistant {

    private final ChatClient chatClient;

    public StreamingAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public Flux<String> stream(String question) {
        return chatClient.prompt()
                .user(question)
                .stream()
                .content();
    }
}
```

Đoạn mã minh họa API reactive của Spring AI; ứng dụng cần có dependency reactive phù hợp trong classpath. Để xác nhận tương thích, hãy kiểm tra rằng endpoint bật chế độ stream, trả content type phù hợp, gửi chunk đúng schema và kết thúc luồng bình thường. Cũng cần thử trường hợp client ngắt kết nối, timeout và lỗi xuất hiện giữa stream.

Không phải mọi gateway đều chuyển tiếp SSE nguyên vẹn. Một proxy có thể buffer toàn bộ response, làm mất lợi ích hiển thị từng phần dù endpoint phía sau có hỗ trợ streaming. Vì vậy, hãy thử qua đúng tuyến mạng mà ứng dụng production sẽ sử dụng.

## 8. Tool calling và structured output

### Tool calling

Tool calling yêu cầu endpoint hiểu cấu trúc khai báo công cụ và trả về thông tin công cụ mà model muốn gọi. Các trường thường gặp trong giao thức tương thích OpenAI gồm `tools`, `tool_choice` và `tool_calls` trong response. Khác biệt nhỏ về JSON schema, loại tham số hoặc cách trả kết quả có thể khiến adapter không xử lý được.

Khi kiểm thử, hãy dùng một công cụ không gây tác động, chẳng hạn hàm tra cứu mã sản phẩm giả lập. Xác nhận model phát ra đúng tên tool, đối số có thể parse và ứng dụng chỉ thực thi tool sau khi kiểm tra quyền cũng như dữ liệu đầu vào. Không đánh đồng việc endpoint trả được một object `tool_calls` với việc toàn bộ vòng lặp tool calling đã hoạt động.

### Structured output

Structured output có thể dựa trên hướng dẫn trong prompt, JSON mode hoặc JSON schema. Những cơ chế này có mức ràng buộc khác nhau:

- Chỉ yêu cầu “trả JSON” trong prompt không bảo đảm JSON hợp lệ.
- JSON mode có thể bảo đảm cú pháp JSON nhưng không nhất thiết bảo đảm đúng schema nghiệp vụ.
- JSON schema hoặc constrained output có thể ràng buộc cấu trúc mạnh hơn, nhưng endpoint phải hỗ trợ đúng dạng request mà adapter gửi.

Khi đổi provider, hãy kiểm tra khả năng hỗ trợ response format. Luôn parse và validate kết quả ở phía ứng dụng; không tin dữ liệu do model sinh chỉ vì response có vẻ đúng cấu trúc.

## 9. Đa phương thức và các giới hạn riêng

Một số endpoint tương thích OpenAI cho phép message content chứa nhiều phần, ví dụ văn bản và `image_url`. Nhưng khả năng này phụ thuộc model, endpoint và cách dịch vụ lưu trữ hoặc nhận dữ liệu ảnh. Có dịch vụ chỉ chấp nhận URL ảnh công khai, dịch vụ khác hỗ trợ data URL hoặc payload theo giới hạn riêng.

Khi kiểm thử hình ảnh, cần xác minh:

- Model được chọn thực sự hỗ trợ vision.
- Endpoint chấp nhận cấu trúc content parts mà adapter gửi.
- URL hoặc dữ liệu ảnh có thể truy cập từ phía dịch vụ.
- Giới hạn kích thước, định dạng và số ảnh phù hợp.
- Chính sách dữ liệu của provider cho phép gửi loại ảnh đang xử lý.

Không suy ra hỗ trợ audio, video hoặc embeddings từ việc endpoint nhận được hình ảnh. Các loại dữ liệu này thường có endpoint, payload và giới hạn riêng. Nếu ứng dụng cần nhiều modality, hãy lập ma trận riêng cho từng luồng API.

## 10. Model ID, tham số và khác biệt hành vi

Ngay cả khi hai endpoint nhận cùng schema, kết quả có thể khác do chúng sử dụng model khác nhau hoặc diễn giải tham số khác nhau. Model ID có thể là tên model công khai, alias, tên deployment hoặc định danh nội bộ của gateway.

Những khác biệt thường gặp:

- Model ID hợp lệ ở một dịch vụ nhưng không tồn tại ở dịch vụ khác.
- Một số tham số như `temperature`, `top_p`, `seed`, stop sequences hoặc giới hạn token không được hỗ trợ đồng đều.
- Giới hạn context window, output token, kích thước request và rate limit khác nhau.
- Cách tính usage, finish reason và thông tin model trả về có thể khác.
- Cùng một tham số có thể được diễn giải khác nhau hoặc bị gateway bỏ qua.

Không nên giả định cùng một prompt và cùng một giá trị `temperature` sẽ tạo ra kết quả giống nhau giữa các provider. Nếu cần chuyển provider, hãy kiểm thử chất lượng đầu ra bằng tập prompt đại diện và tiêu chí đánh giá của ứng dụng.

## 11. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| HTTP 401 hoặc 403 | API key sai, thiếu quyền, header xác thực khác hoặc credential chưa được cấp cho model. | Kiểm tra cơ chế auth của endpoint và quyền của key; không ghi key vào log. |
| HTTP 404 | Sai base URL, path bị ghép lặp hoặc endpoint không cung cấp Chat Completions API. | Kiểm tra URL cuối cùng và tài liệu path của dịch vụ. |
| HTTP 400 | Request có field, role, option hoặc content part không được hỗ trợ. | So sánh payload với schema endpoint; loại từng option để xác định field gây lỗi. |
| HTTP 429 | Vượt rate limit, quota hoặc giới hạn đồng thời. | Kiểm tra quota, retry policy, backoff và giới hạn concurrency. |
| HTTP 5xx hoặc timeout | Provider, gateway, mạng hoặc model backend gặp sự cố. | Kiểm tra health/status, timeout và correlation ID nếu có. |
| Response không parse được | Schema response khác kỳ vọng hoặc proxy đã biến đổi payload. | Ghi log đã che dữ liệu nhạy cảm, kiểm tra cấu trúc response và phiên bản adapter. |
| Streaming không phát chunk | Endpoint không hỗ trợ SSE hoặc proxy buffer response. | Gọi thử trực tiếp, kiểm tra content type và cấu hình proxy. |
| Tool call hoặc JSON không đúng | Endpoint chỉ hỗ trợ một phần tính năng hoặc model không tuân thủ định dạng. | Kiểm tra capability cụ thể, schema và validate đầu ra. |

Khi chẩn đoán, hãy ghi nhận provider, model ID, endpoint path, HTTP status, thời gian phản hồi và request ID nếu dịch vụ cung cấp. Che API key, header xác thực, dữ liệu cá nhân và nội dung prompt nhạy cảm trước khi lưu log hoặc chia sẻ sự cố.

Retry chỉ phù hợp với lỗi tạm thời như một số trường hợp 429 hoặc 5xx. Không lặp lại vô hạn với lỗi 400, 401 hay 403. Với thao tác có side effect thông qua tool calling, cần thiết kế idempotency và kiểm soát việc thực thi lại.

## 12. Quy trình đánh giá một endpoint mới

Trước khi đưa endpoint vào môi trường dùng thật, có thể đi theo quy trình sau:

1. **Đọc hợp đồng API:** xác nhận base URL, path, auth, model ID, schema request/response và giới hạn dịch vụ.
2. **Kiểm tra chat cơ bản:** gửi một message đơn giản, xác nhận response có thể parse.
3. **Kiểm tra options:** thử các tham số mà ứng dụng thực sự sử dụng và quan sát lỗi khi tham số không được hỗ trợ.
4. **Kiểm tra streaming:** xác nhận SSE, thứ tự chunk, kết thúc luồng, timeout và hành vi qua proxy.
5. **Kiểm tra tính năng nâng cao:** tool calling, structured output, image hoặc embeddings theo đúng nhu cầu.
6. **Kiểm tra giới hạn vận hành:** quota, rate limit, concurrency, timeout, kích thước request và chi phí.
7. **Kiểm thử chất lượng:** chạy tập prompt đại diện, so sánh độ chính xác, định dạng, độ ổn định và độ trễ.
8. **Kiểm tra bảo mật:** xác minh TLS, cách lưu credential, chính sách lưu trữ dữ liệu và log đã che thông tin nhạy cảm.

Kết quả đánh giá nên ghi rõ tính năng nào đã được kiểm thử, model và phiên bản nào được dùng, ngày kiểm thử, giới hạn đã biết và các hành vi chưa xác minh. Khi provider thay đổi model hoặc gateway nâng phiên bản, cần chạy lại những kiểm thử có liên quan.

## 13. Ghi nhớ

OpenAI-compatible thường có nghĩa endpoint hiểu một phần giao thức request/response của OpenAI, đặc biệt là chat completions. Spring AI có thể sử dụng OpenAI integration để kết nối endpoint đó bằng base URL, credential và model ID phù hợp. Khả năng tương thích cần được xác minh theo từng tính năng như streaming, tool calling, structured output, đa phương thức và usage.

Một request chat cơ bản thành công chưa chứng minh toàn bộ API tương thích. Hãy kiểm tra đúng URL và schema, đánh giá giới hạn của model, kiểm thử qua gateway thực tế, xử lý lỗi theo loại và bảo vệ credential cùng dữ liệu người dùng. Việc thay đổi endpoint chỉ nên được xem là hoàn tất khi các luồng nghiệp vụ mà ứng dụng cần đã được kiểm thử.

## Câu hỏi tự kiểm tra

1. “OpenAI-compatible” có bảo đảm endpoint hỗ trợ mọi tính năng của OpenAI API không? Vì sao?
2. Base URL, endpoint path và model ID khác nhau như thế nào?
3. Vì sao một request chat completion thành công chưa đủ chứng minh streaming hoặc tool calling hoạt động?
4. Cần xác minh những gì khi endpoint nhận message có hình ảnh?
5. Khi gặp HTTP 404 hoặc response parse error, nên kiểm tra những thành phần nào trước?
6. Vì sao cần kiểm thử chất lượng đầu ra sau khi chuyển sang provider tương thích OpenAI khác?
