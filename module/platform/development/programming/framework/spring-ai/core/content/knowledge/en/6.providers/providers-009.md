# Đổi nhà cung cấp và xác định phần cấu hình phải kiểm thử lại

Spring AI giúp ứng dụng Spring Boot gọi nhiều mô hình thông qua các abstraction như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`. Nhờ vậy, ứng dụng có thể thay nhà cung cấp (provider) mà không phải viết lại toàn bộ luồng nghiệp vụ. Tuy nhiên, việc đổi provider không chỉ là thay API key hoặc tên model. Mỗi provider có thể khác nhau về endpoint, xác thực, tên model, giới hạn token, tham số sinh nội dung, streaming, structured output, tool calling, đa phương thức và cách trả lỗi.

Khi chuyển provider, cần xác định cấu hình nào là chung, cấu hình nào thuộc riêng adapter và hành vi nào phải được xác minh lại. Bài học này trình bày cách lập kế hoạch chuyển đổi, tổ chức cấu hình Spring AI và xây dựng bộ kiểm thử để phát hiện khác biệt trước khi triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao thay provider có thể làm thay đổi hành vi dù vẫn dùng `ChatClient`.
- Phân loại cấu hình chung của ứng dụng và cấu hình riêng của provider.
- Đánh giá khả năng tương thích của model đích với use case hiện tại.
- Chuyển adapter/provider có kiểm soát bằng cấu hình và dependency injection.
- Xác định các kiểm thử cần chạy lại cho prompt, token, streaming, structured output, tool và media.
- Xử lý khác biệt về lỗi, retry, bảo mật, usage, chi phí và độ trễ.
- Triển khai chuyển đổi theo giai đoạn và có phương án rollback.

## 1. Vì sao đổi provider không chỉ là thay một URL?

Provider là hệ thống cung cấp API hoặc runtime để ứng dụng gửi prompt và nhận kết quả. Một provider có thể vận hành model của riêng mình, lưu trữ model từ bên thứ ba hoặc cung cấp gateway định tuyến tới nhiều model. Model là thành phần tạo đầu ra; provider còn quyết định cách xác thực, định tuyến request, biểu diễn option và trả metadata.

Spring AI chuẩn hóa một phần giao diện thông qua `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`. Những abstraction này giảm phụ thuộc trực tiếp vào API HTTP của từng nhà cung cấp, nhưng không thể làm cho mọi provider có cùng tính năng hoặc cùng ngữ nghĩa.

Ví dụ, hai provider có thể cùng nhận một prompt văn bản nhưng khác nhau ở:

- Cách khai báo model: model ID, deployment name hay alias.
- Cách cấu hình base URL, API key, project, region và header.
- Tên option hoặc miền giá trị cho temperature, top-p, token limit và stop sequence.
- Cách tính token đầu vào, token đầu ra và giới hạn context window.
- Khả năng streaming, tool calling, structured output và multimodal.
- Cách trả finish reason, usage metadata, request ID và lỗi.
- Rate limit, quota, timeout, retry-after, giá và độ trễ.

Do đó, một request vẫn biên dịch và chạy được sau khi thay adapter chưa chứng minh hai provider tương đương về hành vi.

## 2. Phân loại cấu hình trước khi chuyển đổi

Trước khi thay provider, hãy lập danh sách toàn bộ cấu hình liên quan đến tính năng AI. Chia chúng thành ba nhóm.

| Nhóm | Ví dụ | Cách quản lý |
|---|---|---|
| Cấu hình ứng dụng dùng chung | Ngôn ngữ đầu ra, số ý tóm tắt, giới hạn nghiệp vụ, chính sách retry tổng thể | Properties hoặc policy của ứng dụng, không gắn với tên provider |
| Cấu hình riêng provider | API key, base URL, region, project ID, deployment name, header, HTTP client | Namespace cấu hình của provider starter hoặc adapter riêng |
| Cấu hình riêng model/use case | Model ID, context budget, output limit, hỗ trợ tool/media, temperature được chấp nhận | Cấu hình theo model và tác vụ, có kiểm tra tương thích |

Không nên tạo một `AiProperties` duy nhất chứa tất cả mọi thứ nếu các giá trị có vòng đời và quy tắc khác nhau. Một lớp cấu hình chung có thể quản lý mã provider được chọn và chính sách ứng dụng; phần xác thực và endpoint thuộc cấu hình adapter tương ứng.

Ví dụ cấu hình ứng dụng độc lập với provider:

```yaml
app:
  ai:
    provider: ${AI_PROVIDER:openai}
    tasks:
      summary:
        max-output-tokens: 700
        max-input-characters: 30000
        temperature: 0.2
      classification:
        max-output-tokens: 120
        temperature: 0.0
```

Ví dụ này biểu diễn policy theo tác vụ. Tên provider, model ID và các giới hạn cụ thể phải được kiểm tra với adapter/model được chọn. Không được giả định rằng mọi model chấp nhận cùng miền giá trị hoặc cùng tên option.

Phần cấu hình riêng của provider có thể nằm trong profile hoặc secret/config manager. Ví dụ minh họa cho hai provider:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY:}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
```

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

Đây là các ví dụ theo namespace của từng starter; property chính xác và default có thể thay đổi theo phiên bản Spring AI. Không bật đồng thời nhiều cấu hình provider nếu ứng dụng không có chủ đích sử dụng nhiều model. API key thật phải được cấp qua secret manager hoặc biến môi trường; chuỗi rỗng trong ví dụ chỉ thể hiện vị trí placeholder, không phải credential hợp lệ.

## 3. Xác định hợp đồng mà use case cần

Trước khi chọn provider đích, hãy mô tả điều mà ứng dụng yêu cầu ở mức nghiệp vụ. Ví dụ, một tính năng phân loại ticket có thể yêu cầu:

- Nhận văn bản tiếng Việt và tiếng Anh.
- Trả về một trong các nhãn được cho phép.
- Sinh JSON theo schema đã định nghĩa.
- Không cần tool calling hoặc ảnh.
- Phản hồi trong thời gian tối đa mà sản phẩm chấp nhận.
- Không gửi dữ liệu chứa thông tin định danh tới endpoint ngoài danh sách được phê duyệt.

Hợp đồng này là cơ sở đánh giá provider. Nó giúp tránh chọn model chỉ dựa trên tên, benchmark tổng quát hoặc giá mỗi token.

Nên tách interface nghiệp vụ khỏi kiểu dữ liệu của Spring AI:

```java
public interface TicketClassifier {
    Classification classify(TicketContent content);
}
```

Use case phụ thuộc vào `TicketClassifier`. Adapter triển khai interface này bằng `ChatClient` hoặc `ChatModel`. Khi chuyển provider, có thể thay adapter hoặc wiring của Spring mà không buộc controller và domain service phụ thuộc vào SDK riêng của nhà cung cấp.

Không đưa `ChatResponse`, `Prompt`, `ChatOptions` hoặc kiểu request của một provider vào domain model. Adapter chịu trách nhiệm chuyển đổi giữa hợp đồng ứng dụng và API Spring AI/provider.

## 4. Lập ma trận tương thích

Hãy so sánh provider hiện tại và provider đích dựa trên từng use case thực tế. Một bảng như sau có thể dùng trong review chuyển đổi:

| Khả năng | Câu hỏi phải xác minh | Kiểm thử cần có |
|---|---|---|
| Chat cơ bản | Model nhận system/user message và trả kết quả như mong muốn? | Prompt mẫu, ngôn ngữ, nội dung rỗng và lỗi provider |
| Prompt template | Placeholder, role và cách ghép message có được giữ đúng? | Kiểm tra prompt sau khi render hoặc request gửi đi |
| Token/context | Context window và output limit có đủ cho request? | Request gần ngưỡng, usage và trường hợp vượt giới hạn |
| Generation options | Temperature, top-p, stop và token limit có tương đương? | Kiểm tra option được truyền và hành vi đầu ra |
| Streaming | Có hỗ trợ stream và cách kết thúc/error event ra sao? | Stream bình thường, ngắt giữa chừng và hủy request |
| Structured output | Có hỗ trợ JSON/schema hoặc cơ chế chuyển đổi tương ứng? | Parse, schema validation và trường thiếu/sai kiểu |
| Tool calling | Model có chọn tool và truyền arguments hợp lệ? | Tool được chọn, schema arguments và vòng gọi nhiều bước |
| Đa phương thức | Hỗ trợ loại media, định dạng và giới hạn nào? | Ảnh/âm thanh/video theo đúng tác vụ cần dùng |
| Metadata | Có trả usage, finish reason và request ID? | Kiểm tra metadata có mặt hoặc vắng mặt an toàn |
| Vận hành | Timeout, quota, rate limit và retry-after hoạt động thế nào? | Lỗi 401/403/404/429/5xx, timeout và backoff |
| Bảo mật | Dữ liệu đi qua endpoint nào và được xử lý theo chính sách gì? | Kiểm tra cấu hình endpoint, secret và log đã lọc |

Đánh dấu từng khả năng là `required`, `optional` hoặc `unused` đối với use case. Nếu một khả năng bắt buộc không được provider đích hỗ trợ, cần đổi thiết kế hoặc chọn provider khác trước khi chuyển. Không cần kiểm thử mọi tính năng mà ứng dụng không sử dụng, nhưng cần lưu lại lý do cho các mục được đánh dấu `unused`.

## 5. Chuyển provider qua cấu hình và dependency injection

### Một provider cho mỗi môi trường triển khai

Nếu mỗi deployment chỉ dùng một provider, có thể chọn starter và cấu hình tương ứng qua profile hoặc biến môi trường. Ứng dụng inject `ChatModel` được auto-configure, sau đó tạo `ChatClient` dùng trong adapter.

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Khi đổi starter/profile, Spring AI có thể tạo `ChatModel` khác nhưng phần use case vẫn dùng cùng interface ứng dụng. Tuy vậy, cần xác nhận bean wiring, property binding và hành vi của provider mới trong môi trường thử nghiệm.

### Nhiều provider trong cùng tiến trình

Nếu ứng dụng cần nhiều provider cùng lúc, khai báo bean và adapter một cách tường minh. Dùng `@Qualifier`, `@Primary` hoặc cấu hình có điều kiện để tránh Spring inject nhầm model. Có thể tạo adapter riêng cho từng tác vụ hoặc một factory có danh sách provider được phê duyệt.

Không để controller nhận tên provider tùy ý rồi tự chọn bean hoặc khởi tạo client. Hãy ánh xạ mã tác vụ hoặc policy đã được backend kiểm soát sang adapter/model phù hợp. Cách chọn này cần có log model/provider thực tế và kiểm thử cho từng nhánh cấu hình.

### Ví dụ adapter với `ChatClient`

```java
@Component
public class SpringAiTicketClassifier implements TicketClassifier {
    private final ChatClient chatClient;

    public SpringAiTicketClassifier(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    @Override
    public Classification classify(TicketContent content) {
        String answer = chatClient.prompt()
            .system("Phân loại ticket theo danh sách nhãn được cung cấp.")
            .user(content.value())
            .call()
            .content();

        return Classification.parseAndValidate(answer);
    }
}
```

Đây là ví dụ rút gọn. Với structured output, adapter có thể dùng cơ chế chuyển đổi sang kiểu dữ liệu có cấu trúc của Spring AI hoặc parse và xác thực theo schema riêng. Dù dùng cách nào, ứng dụng vẫn phải kiểm tra nhãn nằm trong tập giá trị nghiệp vụ cho phép. Không xem câu trả lời tự do của model là quyết định đã được xác thực.

## 6. Các cấu hình phải kiểm tra lại sau khi đổi provider

### API key, endpoint và model ID

Đây là nhóm cần xác nhận đầu tiên:

- API key mới có quyền gọi model và project/region được chọn không?
- Endpoint có đúng base URL mà starter yêu cầu không?
- Có cần deployment name thay cho model ID không?
- Có proxy, gateway, TLS hoặc header riêng cần cấu hình không?
- Secret có được nạp đúng môi trường và không bị ghi vào log không?

Không tái sử dụng key hoặc endpoint của provider cũ nếu provider mới yêu cầu thông tin khác. Nếu có gateway tương thích API, vẫn cần xác minh gateway hỗ trợ các path và tính năng mà adapter gửi.

### Tham số sinh nội dung

Kiểm tra lại temperature, top-p, frequency/presence penalty, stop sequence, seed (nếu hỗ trợ), output token limit và các option riêng khác. Một số provider bỏ qua option không hỗ trợ; một số trả lỗi; một số dùng giá trị mặc định khác. Giá trị số giống nhau cũng không bảo đảm kết quả có cùng mức ngẫu nhiên hoặc phong cách.

Không nên sao chép toàn bộ `ChatOptions` của provider cũ sang provider mới. Hãy lập bảng ánh xạ:

| Ý định của ứng dụng | Provider cũ | Provider mới | Hành động |
|---|---|---|---|
| Giới hạn độ dài | Option A | Option B hoặc không hỗ trợ | Xác minh ngữ nghĩa và đơn vị |
| Điều chỉnh độ ngẫu nhiên | Option C | Option D | Đánh giá bằng tập prompt mẫu |
| Kết thúc theo chuỗi | Có/không | Có/không | Kiểm thử output và stop behavior |
| Chọn model | Model ID | Deployment/alias | Kiểm tra quyền và model thực tế |

Các tên A/B/C/D chỉ là chỗ điền trong quá trình migration, không phải tên option của Spring AI.

### Token và context window

Tokenizer có thể khác nhau giữa model. Cùng một prompt có thể tiêu thụ số token khác nhau, nhất là với tiếng Việt, mã nguồn, JSON, tên riêng và nội dung đa phương thức. Context window, giới hạn input và giới hạn output cũng có thể khác.

Hãy kiểm tra lại:

- Ngân sách system prompt, câu hỏi, lịch sử, RAG context và tool schema.
- Số token thực tế mà provider báo sau request, nếu có.
- Output limit và phần dự phòng dành cho câu trả lời.
- Hành vi khi request vượt giới hạn hoặc đầu ra bị cắt.
- Cách tính token hoặc đơn vị media của provider mới.

Không dùng số ký tự làm bảo đảm request nằm trong giới hạn token. Nếu không có tokenizer phù hợp, hãy dùng ước lượng bảo thủ và safety margin, rồi hiệu chỉnh bằng usage thực tế.

### Prompt và message roles

Provider có thể diễn giải system instruction, developer message hoặc role khác nhau. Có provider hỗ trợ một số role hoặc thứ tự message theo cách riêng. Khi đổi adapter, kiểm tra prompt sau khi template được render, thứ tự message, cách escape placeholder và cách xử lý nội dung không đáng tin cậy.

Đặc biệt, không đưa API key hoặc bí mật vào prompt. Nếu prompt có dữ liệu truy xuất, vẫn phải giữ ranh giới giữa system instruction và nội dung tài liệu. Đừng giả định model mới sẽ tuân thủ prompt giống model cũ; đánh giá lại các trường hợp prompt injection và đầu ra không hợp lệ.

## 7. Kiểm thử lại streaming, structured output, tool và media

### Streaming

Kiểm tra provider mới có hỗ trợ streaming qua adapter đang dùng không, dữ liệu được phát theo dạng nào, và lỗi được biểu diễn ra sao. Test ít nhất các trường hợp:

- Stream kết thúc bình thường và ứng dụng ghép nội dung đúng.
- Provider ngắt stream hoặc phát lỗi sau một số chunk.
- Người dùng hủy request và ứng dụng giải phóng tài nguyên.
- Giới hạn đầu ra làm nội dung dừng giữa chừng.
- Metadata hoàn tất hoặc finish reason được xử lý an toàn khi vắng mặt.

Streaming chỉ thay đổi cách nhận nội dung; nó không loại bỏ giới hạn token hoặc chi phí sinh đầu ra.

### Structured output

Nếu ứng dụng yêu cầu JSON hoặc ánh xạ sang Java record/POJO, hãy xác minh provider mới hỗ trợ JSON mode, schema-constrained output hoặc cơ chế tương đương mà ứng dụng cần. Các provider có thể khác nhau về cách truyền schema và mức độ tuân thủ schema.

Test các trường hợp JSON hợp lệ, thiếu trường, sai kiểu, giá trị ngoài enum, chuỗi bị cắt và nội dung giải thích nằm ngoài JSON. Luôn xác thực kết quả bằng schema và quy tắc nghiệp vụ ở backend. Việc parse thành công chưa chứng minh nội dung đúng.

### Tool calling

Kiểm tra provider mới có hỗ trợ tool calling, schema tham số, lựa chọn nhiều tool và vòng gọi nhiều bước không. Một số model có thể trả arguments ở định dạng khác hoặc không chọn tool trong cùng prompt mà provider cũ thường chọn.

Test cả trường hợp model gọi đúng tool, gọi tool không phù hợp, arguments không hợp lệ, không gọi tool khi không cần và tool trả lỗi. Backend phải xác thực quyền và tham số trước khi thực thi; model không được tự cấp quyền.

### Đa phương thức

Nếu use case gửi ảnh, âm thanh hoặc video, xác minh model/provider mới hỗ trợ đúng loại media, MIME type, kích thước, độ phân giải, thời lượng và cách truyền dữ liệu. Không giả định mọi model chat đều nhận media. Kiểm tra cách tính chi phí và token media, vì usage có thể không giống request văn bản.

Nếu ứng dụng dùng embedding hoặc vector store, đây là đường đi riêng cần đánh giá. Đổi chat provider không nhất thiết buộc đổi embedding model; nhưng nếu đổi embedding model, cần kiểm tra kích thước vector, metric, phân bố vector và tính tương thích với dữ liệu đã index. Không trộn vector sinh từ các embedding model không tương thích trong cùng một chỉ mục nếu chưa có kế hoạch tái tạo index.

## 8. Xử lý lỗi, retry và metadata

Mã HTTP tương tự không nhất thiết có cùng ý nghĩa chi tiết giữa các provider. Hãy chuẩn hóa lỗi ở adapter thành loại lỗi của ứng dụng, chẳng hạn `AuthenticationFailure`, `RateLimitExceeded`, `ProviderUnavailable`, `InvalidModelConfiguration`, `ContextLimitExceeded` hoặc `InvalidModelOutput`.

| Nhóm lỗi | Kiểm tra sau khi chuyển provider |
|---|---|
| Xác thực/quyền | Cách truyền credential, project, scope và region |
| Model/endpoint | Model ID, deployment name, base URL và API path |
| Rate limit/quota | Header retry-after, quota theo phút/ngày và billing |
| Lỗi tạm thời | Phân biệt 5xx, timeout, connection reset và lỗi không retry được |
| Context/output limit | Cách provider báo vượt giới hạn và finish reason khi bị cắt |
| Nội dung không hợp lệ | Parse/schema failure và cách adapter biểu diễn response |

Chỉ retry lỗi có khả năng hồi phục, có backoff và giới hạn số lần. Không retry vô hạn lỗi xác thực, model không tồn tại hoặc request vượt context window mà không thay đổi request. Cần tránh retry đồng thời ở HTTP client, adapter và use case khiến số lần gọi bị nhân lên.

Kiểm tra metadata của `ChatResponse`, đặc biệt usage, finish reason và request ID. Có provider trả đầy đủ, có provider không trả một số trường hoặc chỉ trả ở chế độ đồng bộ. Code cần xử lý metadata vắng mặt mà không làm request thành công bị coi là thất bại.

## 9. Bảo mật và quyền riêng tư khi chuyển provider

Chuyển provider có thể làm thay đổi nơi dữ liệu được gửi, vùng xử lý, thời gian lưu trữ, điều khoản sử dụng và các cơ chế kiểm soát truy cập. Trước khi chuyển dữ liệu production, cần xác minh provider đích được phép xử lý loại dữ liệu đó theo chính sách tổ chức và yêu cầu pháp lý áp dụng.

Các điểm cần rà soát:

- Secret mới được cấp riêng, quyền tối thiểu và có quy trình xoay vòng.
- Endpoint đích nằm trong allowlist và sử dụng TLS hợp lệ.
- Dữ liệu nhạy cảm được giảm thiểu hoặc che trước khi gửi.
- Log, trace và metric không ghi API key, Authorization header hoặc prompt chứa dữ liệu cá nhân không cần thiết.
- Fallback không vô tình gửi cùng dữ liệu tới provider chưa được phê duyệt.
- Tool arguments và output được xác thực tại backend trước khi dùng.

Không xem provider mới là tương đương về quyền riêng tư chỉ vì nó cung cấp API tương thích. Chính sách xử lý dữ liệu phải được đánh giá độc lập với khả năng kỹ thuật.

## 10. So sánh chất lượng, chi phí và độ trễ

Provider mới có thể tạo nội dung khác dù prompt giống nhau. Đầu ra LLM không tất định; so sánh một vài câu trả lời đơn lẻ không đủ để kết luận provider nào tốt hơn.

Hãy chuẩn bị tập đánh giá đại diện cho tác vụ thật, bao gồm:

- Prompt thông thường và prompt dài gần giới hạn.
- Tiếng Việt, tiếng Anh, mã nguồn và dữ liệu có ký hiệu đặc biệt nếu ứng dụng xử lý chúng.
- Trường hợp thiếu dữ liệu, dữ liệu mơ hồ và nội dung gây nhiễu.
- Structured output, tool call hoặc media nếu là yêu cầu bắt buộc.
- Các trường hợp lỗi và phục hồi.

Đo các chỉ số phù hợp:

- Tỷ lệ hoàn thành và tỷ lệ đầu ra hợp lệ.
- Chất lượng theo tiêu chí nghiệp vụ hoặc đánh giá có người kiểm tra.
- Token đầu vào/đầu ra, chi phí ước lượng và số lần retry.
- Thời gian phản hồi trung vị và các percentile cao.
- Tỷ lệ lỗi, rate limit và timeout.

So sánh trên cùng tập dữ liệu và cùng tiêu chí. Nếu model có tham số ngẫu nhiên, chạy nhiều lần hoặc dùng cấu hình phù hợp với mục tiêu đánh giá. Không chọn provider chỉ dựa trên giá mỗi token; chi phí thực tế còn phụ thuộc độ dài prompt, số lần thử lại, media, latency và chất lượng đầu ra.

## 11. Triển khai chuyển đổi theo giai đoạn

Một quy trình chuyển provider có thể thực hiện như sau:

```mermaid
flowchart TD
    A[Định nghĩa hợp đồng use case] --> B[Lập ma trận tương thích]
    B --> C[Chuẩn bị cấu hình và secret mới]
    C --> D[Kiểm thử adapter và bean wiring]
    D --> E[Chạy bộ kiểm thử chức năng và tích hợp]
    E --> F[Đánh giá chất lượng, chi phí và latency]
    F --> G{Đạt tiêu chí?}
    G -- Không --> H[Điều chỉnh hoặc giữ provider hiện tại]
    G -- Có --> I[Canary hoặc rollout từng phần]
    I --> J[Theo dõi lỗi và usage]
    J --> K{Ổn định?}
    K -- Không --> L[Rollback cấu hình]
    K -- Có --> M[Hoàn tất chuyển đổi]
```

Nên giữ provider cũ sẵn sàng trong giai đoạn canary nếu chi phí và kiến trúc cho phép. Theo dõi tỷ lệ lỗi, độ trễ, token usage và chất lượng đầu ra của nhóm request chuyển sang provider mới. Xác định trước ngưỡng dừng rollout và người có quyền quyết định rollback.

Rollback cũng cần được kiểm thử. Giữ secret, endpoint và model config cũ theo quy trình quản lý bí mật; không để cấu hình cũ hết hiệu lực trước khi xác nhận provider mới ổn định. Nếu đã thay đổi dữ liệu hoặc schema phụ thuộc model, cần có kế hoạch khôi phục tương ứng.

## 12. Checklist cấu hình và kiểm thử lại

Trước khi hoàn tất migration, có thể dùng checklist sau:

- [ ] Provider starter và phiên bản Spring AI đúng với dependency của ứng dụng.
- [ ] API key, project, region và quyền truy cập đã được xác minh.
- [ ] Base URL, path, proxy, TLS và gateway hoạt động đúng.
- [ ] Model ID hoặc deployment name đúng và có quyền sử dụng.
- [ ] Các option sinh nội dung đã được ánh xạ; option không hỗ trợ được xử lý rõ ràng.
- [ ] Context window, input/output token limit và safety margin đã được tính lại.
- [ ] Prompt template, message roles và cách escape dữ liệu đã được kiểm tra.
- [ ] Streaming hoàn tất, lỗi giữa chừng và cancellation đã được kiểm thử.
- [ ] Structured output được xác thực với schema và quy tắc nghiệp vụ.
- [ ] Tool calling và quyền thực thi tool đã được kiểm tra nếu use case sử dụng.
- [ ] Ảnh, âm thanh, video và embedding đã được kiểm tra nếu use case sử dụng.
- [ ] Lỗi xác thực, quota, rate limit, timeout và context limit được chuẩn hóa.
- [ ] Usage metadata, finish reason và request ID được xử lý khi có hoặc không có.
- [ ] Secret, endpoint, dữ liệu gửi đi và log đáp ứng yêu cầu bảo mật.
- [ ] Bộ đánh giá chất lượng, chi phí và latency đạt tiêu chí chấp nhận.
- [ ] Canary, theo dõi và rollback đã sẵn sàng.

## Kết luận

Spring AI giúp giảm phụ thuộc vào API riêng của từng nhà cung cấp, nhưng không xóa bỏ khác biệt giữa provider và model. Khi chuyển đổi, hãy bắt đầu từ hợp đồng nghiệp vụ, phân loại cấu hình chung và cấu hình riêng provider, lập ma trận tương thích rồi kiểm thử lại đúng những khả năng ứng dụng đang dùng.

Các phần thường cần xác minh gồm API key, endpoint, model ID, generation options, token budget, prompt roles, streaming, structured output, tool calling, media, metadata, lỗi, retry, bảo mật, chi phí và độ trễ. Chuyển đổi theo giai đoạn với tiêu chí chấp nhận và phương án rollback giúp phát hiện khác biệt sớm, bảo vệ dữ liệu và giữ tính năng Spring AI ổn định.
