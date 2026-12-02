# Nhóm cấu hình kết nối, mô hình, suy luận và khả năng được bật

Một ứng dụng Spring AI cần cấu hình nhiều khía cạnh trước khi gọi mô hình: kết nối đến dịch vụ AI, xác thực, lựa chọn provider và model, tham số sinh nội dung, cùng những khả năng mà ứng dụng dự định sử dụng. Gom các giá trị này thành những nhóm rõ ràng giúp cấu hình dễ đọc, dễ thay đổi theo môi trường và dễ kiểm tra khi có sự cố.

Spring AI cung cấp property và auto-configuration cho từng provider. Tên property, cấu trúc và tính năng hỗ trợ phụ thuộc starter cùng phiên bản đang dùng. Ngoài cấu hình provider, ứng dụng thường cần một lớp cấu hình riêng cho chính sách nghiệp vụ như giới hạn đầu vào, số lần retry hoặc việc cho phép dùng streaming. Hai lớp cấu hình này có liên quan nhưng không thay thế nhau.

## 1. Bốn nhóm cấu hình chính

Có thể tổ chức cấu hình theo bốn nhóm sau:

| Nhóm | Nội dung | Ví dụ |
|---|---|---|
| Kết nối (connection) | Địa chỉ dịch vụ, xác thực, timeout và tùy chọn giao vận | Base URL, API key, connect timeout, read timeout |
| Mô hình (model) | Provider, model ID và endpoint/API version liên quan | Provider được chọn, tên model chat, model dùng cho tác vụ phân loại |
| Suy luận (inference) | Tham số ảnh hưởng đến cách model tạo phản hồi | Temperature, top-p, giới hạn token đầu ra, stop sequence |
| Khả năng được bật (capabilities) | Các tính năng ứng dụng được phép sử dụng và các điều kiện cần có | Streaming, structured output, multimodal input, tool calling |

Luồng cấu hình tổng quát:

```mermaid
flowchart TD
    A[application.yml / profiles / environment] --> B[Binding và kiểm tra cấu hình]
    B --> C[Connection]
    B --> D[Model]
    B --> E[Inference]
    B --> F[Capabilities]
    C --> G[Provider starter / auto-configuration]
    D --> G
    E --> G
    F --> H[Chính sách và kiểm tra ở tầng ứng dụng]
    G --> I[ChatModel / ChatClient]
    H --> I
    I --> J[Request đến model]
```

Nhóm connection và model thường gắn trực tiếp với provider starter. Nhóm inference có thể gồm option chung của Spring AI và option riêng của provider. Nhóm capabilities cần được đối chiếu với khả năng thực tế của model, sau đó mới quyết định tính năng nào được mở trong ứng dụng.

## 2. Phân biệt cấu hình của provider và cấu hình của ứng dụng

Một hệ thống thường có hai lớp cấu hình:

1. **Cấu hình tích hợp provider:** dùng property mà Spring AI starter nhận diện để tạo client, xác thực và gọi model. Ví dụ, starter của một provider có thể định nghĩa property riêng cho API key, model và chat options.
2. **Cấu hình chính sách ứng dụng:** do dự án tự định nghĩa để giới hạn cách sử dụng AI. Ví dụ, giới hạn độ dài câu hỏi, bật/tắt streaming theo môi trường, cho phép loại media nào hoặc giới hạn số lần retry.

Không nên đặt property tự tạo dưới prefix của Spring AI rồi kỳ vọng starter tự hiểu. Nếu dùng prefix riêng như `app.ai`, ứng dụng phải khai báo binding và chuyển các giá trị cần thiết sang builder hoặc API Spring AI tương ứng.

Ví dụ sau minh họa property của một provider cụ thể. Đây là ví dụ cho starter OpenAI; hãy kiểm tra tên property với phiên bản Spring AI của dự án trước khi áp dụng:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
```

API key được lấy từ biến môi trường. Giá trị model mặc định chỉ là ví dụ; model ID phải được provider hỗ trợ trong tài khoản và endpoint đang dùng. Các provider khác có prefix và cấu trúc property riêng, vì vậy không thể thay `openai` bằng tên provider khác mà giữ nguyên toàn bộ cấu hình.

Ví dụ cấu hình chính sách do ứng dụng sở hữu:

```yaml
app:
  ai:
    provider: ${AI_PROVIDER:openai}
    model: ${AI_MODEL:}
    connection:
      connect-timeout: 3s
      response-timeout: 60s
    inference:
      temperature: 0.2
      max-output-tokens: 800
    capabilities:
      streaming: true
      structured-output: true
      multimodal-input: false
      tool-calling: false
    limits:
      max-input-characters: 12000
      max-retries: 2
```

Các property dưới `app.ai` không được Spring AI tự động ánh xạ. Dự án cần bind chúng vào lớp cấu hình của mình, kiểm tra giá trị và dùng chúng để xây dựng client hoặc thực thi chính sách tại tầng service. Ví dụ này minh họa cách phân nhóm, không phải schema cấu hình mặc định của Spring AI.

## 3. Nhóm kết nối: endpoint, xác thực và timeout

Nhóm connection xác định ứng dụng kết nối đến đâu và sử dụng thông tin xác thực nào.

### 3.1. Endpoint và địa chỉ dịch vụ

Các giá trị thường gặp:

- Base URL hoặc endpoint do provider chỉ định.
- API version hoặc deployment/region nếu dịch vụ yêu cầu.
- Proxy hoặc cấu hình mạng trong môi trường doanh nghiệp.
- Tùy chọn TLS/certificate nếu hạ tầng có yêu cầu đặc biệt.

Chỉ ghi đè base URL khi có lý do rõ ràng, chẳng hạn dùng endpoint tương thích, gateway nội bộ hoặc dịch vụ triển khai riêng. Sai endpoint có thể gây lỗi DNS, 404 hoặc lỗi xác thực khó phân biệt nếu log không đủ thông tin.

### 3.2. Credential và secret

API key, access token và thông tin xác thực phải được quản lý như secret:

- Dùng biến môi trường, secret manager hoặc cơ chế cấp phát secret của nền tảng triển khai.
- Không commit giá trị thật vào Git, không đưa key vào prompt, log hoặc thông báo lỗi.
- Tách credential theo local, test, staging và production; chỉ cấp quyền tối thiểu cần thiết.
- Có quy trình luân chuyển và thu hồi key khi bị lộ hoặc hết hạn.
- Không dùng chung key production trong unit test hay ví dụ tài liệu.

Placeholder `${OPENAI_API_KEY}` giúp Spring Boot đọc giá trị từ môi trường. Nếu biến bắt buộc chưa được đặt, ứng dụng nên thất bại khi khởi động hoặc khi tạo client với thông báo cấu hình rõ ràng, thay vì âm thầm dùng một credential mặc định không an toàn.

### 3.3. Timeout và giới hạn kết nối

Phân biệt timeout kết nối với timeout chờ phản hồi. Kết nối có thể thành công nhưng model mất nhiều thời gian để sinh kết quả. Với streaming, thời gian chờ phản hồi đầu tiên và thời gian giữa các chunk cũng cần được xem xét riêng.

Giá trị timeout phải dựa trên yêu cầu sản phẩm và đo đạc thực tế. Timeout quá ngắn gây lỗi giả khi model phản hồi chậm; timeout quá dài khiến request chiếm tài nguyên và người dùng chờ lâu. Nếu provider starter cho phép cấu hình HTTP client, hãy đặt timeout tại đúng tầng client và kiểm tra cách nó tương tác với timeout của controller hoặc gateway.

### 3.4. Retry ở tầng giao vận

Không phải lỗi nào cũng nên retry. Lỗi xác thực, request sai hoặc model không hỗ trợ tính năng thường cần sửa cấu hình/request. Lỗi tạm thời như timeout hoặc 5xx có thể retry có giới hạn với backoff và jitter. Rate limit phải tuân theo hướng dẫn của provider và quota thực tế.

Tránh cấu hình retry đồng thời ở nhiều tầng mà không tính tổng số lần gọi. Nếu HTTP client retry ba lần và service cũng retry ba lần, một thao tác có thể tạo nhiều request hơn dự kiến và tăng chi phí. Với streaming hoặc tool có side effect, cần đánh giá khả năng request đã được xử lý trước khi kết nối bị ngắt.

## 4. Nhóm mô hình: provider, model ID và mục đích sử dụng

Provider là dịch vụ cung cấp API; model ID xác định mô hình cụ thể được gọi. Hai model cùng provider có thể có giới hạn context, chất lượng, giá và khả năng khác nhau.

Khi cấu hình model, cần ghi rõ:

- Provider và model ID cho tác vụ chat.
- Endpoint, deployment hoặc region nếu provider yêu cầu.
- Model riêng cho tác vụ khác nếu ứng dụng dùng embedding, reranking hoặc các năng lực AI khác.
- Phiên bản hoặc tên model ổn định nếu provider cung cấp cơ chế pin phiên bản.
- Các capability bắt buộc mà model phải đáp ứng.

Không dùng tên hiển thị thân thiện thay cho model ID nếu API yêu cầu ID chính xác. Không giả định model ID tồn tại ở mọi region hoặc tài khoản. Khi đổi model, cần kiểm tra lại giới hạn context, option được hỗ trợ, streaming, structured output và media.

### 4.1. Một model mặc định

Ứng dụng đơn giản có thể cấu hình một model mặc định rồi inject `ChatModel` hoặc tạo `ChatClient` từ builder được auto-configure:

```java
@Configuration
class AiConfiguration {
    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Đoạn code giả định Spring đã tạo builder dựa trên starter và cấu hình provider. Nếu bean chưa được tạo, hãy kiểm tra dependency, property và điều kiện auto-configuration.

### 4.2. Nhiều model hoặc nhiều provider

Khi có nhiều model, cần lựa chọn rõ ràng bằng cấu hình và bean có tên/qualifier. Có thể tạo các client theo mục đích như `classificationChatClient` và `answerChatClient`. Mỗi client cần gắn với đúng model và option đã được kiểm tra.

Không chọn model bằng cách dựa vào thứ tự bean. Dùng `@Qualifier` hoặc cấu hình tường minh để tránh inject nhầm khi ứng dụng có nhiều implementation cùng kiểu. Chỉ tạo nhiều client khi có mục đích nghiệp vụ hoặc vận hành cụ thể, vì mỗi client có thể có credential, quota và chi phí khác nhau.

## 5. Nhóm suy luận: tham số điều khiển đầu ra

Inference options ảnh hưởng cách model tạo phản hồi. Các tham số thường gặp gồm:

| Tham số | Ý nghĩa khái quát | Điều cần lưu ý |
|---|---|---|
| `temperature` | Điều chỉnh mức độ đa dạng trong lựa chọn token | Không phải model nào cũng hỗ trợ cùng phạm vi; giá trị thấp không bảo đảm đầu ra giống hệt |
| `topP` | Giới hạn tập token theo xác suất tích lũy | Cách kết hợp với temperature có thể phụ thuộc model |
| `maxTokens` hoặc giới hạn output tương đương | Giới hạn lượng nội dung model có thể sinh | Tên property và ý nghĩa input/output token thay đổi theo API/version |
| `stop` sequences | Các chuỗi có thể kết thúc việc sinh | Model có thể không hỗ trợ hoặc xử lý khác nhau |
| `seed` | Có thể hỗ trợ tái lập gần đúng trong một số hệ thống | Không bảo đảm kết quả hoàn toàn xác định qua model/version/hạ tầng |
| `responseFormat` hoặc JSON mode | Hướng model trả về cấu trúc cụ thể | Mức hỗ trợ schema và bảo đảm định dạng khác nhau |

Chỉ cấu hình option mà model đích hỗ trợ. Một property được bind thành công chưa chứng minh provider đã áp dụng nó. Kiểm tra request/response, tài liệu và integration test để xác nhận hành vi.

### 5.1. Chọn tham số theo mục tiêu

- Tác vụ phân loại hoặc trích xuất thường ưu tiên đầu ra ngắn, định dạng ổn định và giới hạn token hợp lý.
- Tác vụ giải thích hoặc viết nội dung có thể cần độ đa dạng cao hơn, nhưng vẫn phải có tiêu chí chất lượng.
- Tác vụ cần JSON cần cấu hình response format phù hợp nếu model hỗ trợ, sau đó vẫn parse và validate.
- Tác vụ streaming cần tính đến độ dài đầu ra và thời gian phản hồi đầu tiên.

Không tối ưu tham số bằng một câu hỏi duy nhất. Dùng bộ input đại diện, chạy nhiều lần và đánh giá tính đúng, độ ổn định, độ dài, latency cùng chi phí. Ghi lại model ID và phiên bản cấu hình để kết quả có thể so sánh.

## 6. Nhóm capability: tính năng được phép sử dụng

Capability config biểu thị tính năng ứng dụng muốn bật. Nó không tự thêm tính năng vào model hoặc provider. Ví dụ, đặt `streaming: true` trong `app.ai` chỉ có nghĩa ứng dụng cho phép gọi đường streaming; endpoint và model vẫn phải hỗ trợ streaming, starter phải có implementation tương ứng và service phải xử lý luồng đúng cách.

### 6.1. Streaming

Khi bật streaming, ứng dụng có thể dùng API streaming của `ChatClient` hoặc `ChatModel` và xử lý kết quả dạng `Flux`. Cần kiểm tra:

- Model và endpoint có hỗ trợ streaming không.
- Gateway/proxy có cho phép phản hồi dạng stream không.
- Ứng dụng xử lý hủy subscription, client ngắt kết nối và lỗi giữa luồng như thế nào.
- Giới hạn thời gian, số kết nối đồng thời và kích thước đầu ra.

Nếu capability không được hỗ trợ, nên từ chối yêu cầu hoặc dùng đường đồng bộ theo chính sách sản phẩm đã xác định. Không tự chuyển sang chế độ khác mà không thông báo hoặc không kiểm tra trải nghiệm người dùng.

### 6.2. Structured output

Ứng dụng có thể cho phép ánh xạ kết quả vào DTO/record qua API của Spring AI. Tuy nhiên, mức bảo đảm phụ thuộc model, provider và cơ chế structured output được sử dụng. Luôn validate kết quả sau ánh xạ, kiểm tra trường bắt buộc, giới hạn độ dài và quy tắc nghiệp vụ.

Capability này nên gắn với schema hoặc DTO cụ thể của từng tác vụ. Chỉ bật cờ toàn cục không có nghĩa mọi prompt đều trả về cùng một schema.

### 6.3. Multimodal input

Nếu ứng dụng nhận ảnh, âm thanh hoặc media khác, cần khai báo rõ loại dữ liệu được phép và kiểm tra model hỗ trợ. Cấu hình nên có giới hạn dung lượng, loại MIME, thời lượng hoặc số lượng phần tử. Tầng tiếp nhận file cần xác minh nội dung và quyền truy cập trước khi gửi đi.

Không bật multimodal chỉ vì API message có kiểu `Media`. Khả năng thực tế phụ thuộc model, endpoint, provider integration và định dạng media. Test từng loại media trong môi trường đích.

### 6.4. Tool calling

Tool calling cho phép model đề xuất lời gọi công cụ theo schema. Cấu hình bật tính năng cần đi kèm danh sách tool được phép, giới hạn số vòng lặp, kiểm tra đối số và kiểm tra quyền trước khi thực thi. Cờ `tool-calling: true` không cấp quyền cho model thực hiện mọi hành động mà ứng dụng có thể làm.

Không cung cấp tool có side effect nếu chưa có xác thực người dùng và quy tắc idempotency phù hợp. Các hành động như thanh toán, xóa dữ liệu hoặc thay đổi quyền cần kiểm soát riêng ở tầng nghiệp vụ.

## 7. Ví dụ tổ chức cấu hình theo môi trường

Một cách tổ chức là giữ cấu hình mặc định không chứa secret trong `application.yml`, sau đó override theo profile hoặc biến môi trường.

```yaml
# application.yml: giá trị chung và chính sách mặc định
app:
  ai:
    provider: ${AI_PROVIDER:openai}
    model: ${AI_MODEL:}
    connection:
      connect-timeout: 3s
      response-timeout: 60s
    inference:
      temperature: 0.2
      max-output-tokens: 800
    capabilities:
      streaming: false
      structured-output: true
      multimodal-input: false
      tool-calling: false
    limits:
      max-input-characters: 12000
      max-retries: 1
```

Profile local có thể bật streaming để phát triển giao diện:

```yaml
# application-local.yml
app:
  ai:
    capabilities:
      streaming: true
```

Production có thể override model, endpoint và giới hạn qua biến môi trường/secret manager. Không commit API key thật vào file profile. Hạn chế capability ở production theo nhu cầu và chính sách dữ liệu của ứng dụng.

### 7.1. Thứ tự ưu tiên cấu hình

Spring Boot hỗ trợ nhiều nguồn property như file cấu hình, profile, biến môi trường, system property và command-line argument. Thứ tự ưu tiên cụ thể phụ thuộc cách ứng dụng khởi chạy; khi có giá trị khác nhau, nguồn có độ ưu tiên cao hơn sẽ ghi đè nguồn thấp hơn.

Khi điều tra cấu hình sai, kiểm tra profile đang active, tên biến môi trường, placeholder, nguồn cấu hình ngoài và giá trị cuối cùng được bind. Không log secret khi in cấu hình để debug. Có thể log provider/model ID và các cờ capability đã được làm sạch, nhưng phải loại bỏ credential và dữ liệu nhạy cảm.

## 8. Bind và xác thực cấu hình trong Spring Boot

Với cấu hình do ứng dụng sở hữu, nên gom property liên quan vào một lớp `@ConfigurationProperties` thay vì đọc biến môi trường rải rác trong service. Có thể dùng Bean Validation để phát hiện giá trị sai ngay khi khởi động.

Ví dụ rút gọn:

```java
@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiApplicationProperties(
        @NotBlank String provider,
        String model,
        @Valid Connection connection,
        @Valid Inference inference,
        @Valid Capabilities capabilities,
        @Valid Limits limits) {

    public record Connection(
            @NotNull Duration connectTimeout,
            @NotNull Duration responseTimeout) {}

    public record Inference(
            @DecimalMin("0.0") @DecimalMax("2.0") Double temperature,
            @Positive Integer maxOutputTokens) {}

    public record Capabilities(
            boolean streaming,
            boolean structuredOutput,
            boolean multimodalInput,
            boolean toolCalling) {}

    public record Limits(
            @Positive Integer maxInputCharacters,
            @Min(0) Integer maxRetries) {}
}
```

Để dùng ví dụ, dự án cần bật configuration properties scanning hoặc đăng ký class bằng `@EnableConfigurationProperties(AiApplicationProperties.class)`, đồng thời có dependency validation phù hợp. Các annotation và ràng buộc cần điều chỉnh theo phiên bản Spring Boot và quy tắc sản phẩm. Nếu `temperature` có miền giá trị khác theo model, không áp một giới hạn cứng cho mọi provider; hãy kiểm tra theo model đang chọn.

Kiểm tra cấu hình nên bao gồm:

- Property bắt buộc có giá trị và không phải chuỗi rỗng.
- Timeout và giới hạn token/input là số dương hợp lý.
- Số lần retry nằm trong giới hạn cho phép.
- Capability bật phải được hỗ trợ bởi model và endpoint đang chọn.
- Model ID và provider khớp với starter/credential được cấu hình.

Nếu một capability bắt buộc nhưng model không hỗ trợ, nên fail fast khi khởi động hoặc khi dựng client, kèm thông báo cấu hình có thể hành động. Tránh chờ đến request production đầu tiên mới phát hiện sai khác.

## 9. Kết hợp cấu hình với `ChatClient` và `ChatModel`

Sau khi property được bind và xác thực, cấu hình provider starter sẽ tạo `ChatModel`. `ChatClient` có thể được xây dựng từ builder auto-configure hoặc từ model được chọn rõ ràng.

```java
@Configuration
class ChatClientConfiguration {
    @Bean
    ChatClient helpChatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("Bạn là trợ lý hỗ trợ kỹ thuật. Trả lời rõ ràng và nêu rõ khi thiếu dữ kiện.")
                .build();
    }
}
```

Đoạn code minh họa cấu hình mặc định ở cấp client. Không đưa secret vào system message hoặc prompt. Các inference option có thể được cấu hình ở provider starter, trên builder hoặc ở từng request tùy API phiên bản. Khi cần thay đổi option theo tác vụ, hãy xác định phạm vi ưu tiên và tránh để cấu hình ở request vô tình ghi đè chính sách chung.

Ví dụ gọi client:

```java
String answer = helpChatClient.prompt()
        .user("Giải thích constructor injection trong Spring.")
        .call()
        .content();
```

Nếu ứng dụng bật streaming, service nên dùng `.stream()` ở nhánh xử lý tương ứng và kiểm tra capability trước khi gọi. Nếu dùng structured output, hãy ánh xạ vào DTO và validate kết quả. Không nên để controller tự quyết định provider hoặc model bằng chuỗi tùy ý từ request người dùng.

## 10. Quản lý thay đổi cấu hình và tương thích

Thay đổi cấu hình có thể làm thay đổi chất lượng, latency, chi phí, định dạng kết quả hoặc nơi dữ liệu được xử lý. Trước khi thay model/provider hoặc bật capability mới, cần:

1. Xác nhận phiên bản JDK, Spring Boot, Spring AI và provider starter tương thích.
2. Kiểm tra tên property và miền giá trị trong tài liệu đúng phiên bản.
3. Xác minh bean được tạo đúng và client trỏ đến model mong muốn.
4. Chạy kiểm thử kết nối và một request nhỏ ở môi trường phù hợp.
5. Kiểm tra riêng streaming, structured output, media hoặc tool calling nếu bật.
6. Chạy bộ input đánh giá và so sánh chất lượng, latency, usage và chi phí.
7. Xem lại credential, quyền truy cập, vùng dữ liệu và chính sách lưu trữ.
8. Ghi nhận thay đổi cấu hình và chuẩn bị khả năng quay lại giá trị trước nếu kết quả không đạt.

Không thay nhiều nhóm cùng lúc nếu cần xác định nguyên nhân của thay đổi đầu ra. Ghi lại model ID, prompt version, inference options và capability flags cùng thời điểm triển khai để có thể điều tra khi kết quả thay đổi.

## 11. Kiểm thử cấu hình

Kiểm thử cấu hình giúp phát hiện lỗi trước khi ứng dụng nhận request thật:

- **Binding test:** xác minh YAML/biến môi trường được bind đúng vào `@ConfigurationProperties`.
- **Validation test:** kiểm tra ứng dụng từ chối timeout âm, model rỗng hoặc giới hạn không hợp lệ.
- **Context test:** khởi động Spring context với profile và bean provider dự kiến; phát hiện bean thiếu/trùng.
- **Capability test:** xác minh model thực tế hỗ trợ các tính năng ứng dụng bật.
- **Integration test:** gọi provider thật có kiểm soát để kiểm tra credential, endpoint, request và response.

Unit test không nên cần API key hoặc mạng. Có thể dùng fake/mock `ChatModel` hoặc interface nghiệp vụ để kiểm tra logic service. Integration test với provider thật nên được tách khỏi test mặc định, dùng secret được quản lý và quota giới hạn.

Đầu ra model không tất định. Với inference options, đánh giá nhiều lần trên cùng bộ input và tiêu chí; không kết luận chỉ từ một response. Với cấu hình quan trọng, lưu kết quả đánh giá theo model/version và prompt version để phát hiện suy giảm sau nâng cấp.

## 12. Quan sát cấu hình đang chạy

Trong môi trường vận hành, cần biết ứng dụng đang dùng provider/model nào và các giới hạn nào đang áp dụng. Có thể quan sát:

- Provider, model ID, profile và phiên bản cấu hình.
- Trạng thái kết nối, timeout, lỗi xác thực, rate limit và số lần retry.
- Inference options không nhạy cảm có ảnh hưởng đến hành vi.
- Capability flags đang bật và kết quả kiểm tra hỗ trợ.
- Độ trễ, thời gian nhận chunk đầu tiên, usage metadata và chi phí nếu có.
- Tỷ lệ lỗi parse/validation và số request cần fallback hoặc người xem lại.

Không ghi API key, access token, prompt chứa dữ liệu nhạy cảm hoặc response riêng tư vào log. Khi in cấu hình để debug, dùng bản đã loại bỏ secret. Không giả định usage metadata luôn có; nếu provider không trả trường đó, biểu diễn là không có dữ liệu thay vì tự gán zero.

## 13. Bài thực hành: cấu hình bốn nhóm cho một dịch vụ hỗ trợ

Xây dựng service nhận câu hỏi kỹ thuật và trả lời bằng Spring AI. Tổ chức cấu hình theo bốn nhóm:

1. **Connection:** endpoint từ cấu hình môi trường, credential lấy từ secret, connect timeout và response timeout.
2. **Model:** chọn provider/model ID bằng property, kiểm tra model tồn tại và starter tương ứng đã được thêm.
3. **Inference:** đặt temperature và giới hạn đầu ra phù hợp với câu trả lời kỹ thuật ngắn.
4. **Capabilities:** bật structured output nếu service cần phân loại câu hỏi; bật streaming chỉ khi giao diện cần hiển thị từng phần và model hỗ trợ; tắt tool calling nếu chưa có công cụ cần thiết.

Sau đó thử các tình huống: thiếu API key, sai model ID, timeout, rate limit, capability không được hỗ trợ, structured output không hợp lệ và client hủy streaming. Với mỗi trường hợp, ghi nhận lỗi mong đợi, log cần thiết và cách service phản hồi.

Bài tập hoàn thành khi ứng dụng xác thực cấu hình trước khi xử lý request, dùng đúng provider/model, giới hạn đầu vào và đầu ra, xử lý capability theo khả năng thực tế và không để secret xuất hiện trong log hoặc Git.

## 14. Checklist tự đánh giá

- [ ] Tôi phân biệt được property của provider starter và property do ứng dụng tự định nghĩa.
- [ ] Tôi biết cấu hình endpoint, credential và timeout cho môi trường cần dùng.
- [ ] Tôi chọn đúng provider/model ID và xử lý rõ trường hợp nhiều model.
- [ ] Tôi hiểu temperature, top-p, giới hạn đầu ra và các option phụ thuộc model.
- [ ] Tôi phân biệt capability flag của ứng dụng với tính năng thực tế model hỗ trợ.
- [ ] Tôi biết cấu hình streaming, structured output, multimodal input và tool calling theo nhu cầu.
- [ ] Tôi bind và validate cấu hình bằng cơ chế Spring Boot phù hợp.
- [ ] Tôi tách profile và secret theo môi trường, không commit credential.
- [ ] Tôi có binding, validation, context và integration test phù hợp.
- [ ] Tôi quan sát được provider/model và trạng thái capability mà không làm lộ dữ liệu nhạy cảm.

Khi hoàn thành checklist, người học có thể tổ chức cấu hình Spring AI theo nhóm có trách nhiệm rõ ràng, xác định được giá trị nào thuộc provider và giá trị nào thuộc chính sách ứng dụng, đồng thời kiểm tra khả năng thực tế trước khi bật tính năng trong môi trường triển khai.
