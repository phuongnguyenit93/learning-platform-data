# ChatOptions chung và tùy chọn riêng của nhà cung cấp

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vai trò của `ChatOptions` trong việc cấu hình một lần gọi chat model.
- Nhận biết các tham số thường dùng như model, temperature, top-p, giới hạn token và stop sequence.
- Phân biệt thuộc tính có tính khái quát với phần mở rộng riêng của provider.
- Truyền options vào `ChatModel` hoặc `ChatClient`, đặt mặc định và ghi đè theo request.
- Chọn tham số dựa trên yêu cầu tác vụ, khả năng model, chi phí và độ trễ.
- Kiểm tra cấu hình và tránh giả định rằng mọi provider diễn giải tham số giống nhau.

## Vì sao cần cấu hình ChatOptions?

Một ứng dụng Spring AI có thể dùng cùng một model cho nhiều loại công việc. Tác vụ phân loại ticket cần kết quả ngắn, ít biến thiên và có giới hạn đầu ra. Tác vụ tạo ý tưởng có thể cần câu trả lời đa dạng hơn. Tác vụ tóm tắt tài liệu dài cần giới hạn số token đầu ra để kiểm soát chi phí và thời gian phản hồi.

Nếu chỉ gửi prompt mà không điều chỉnh options, ứng dụng sẽ phụ thuộc vào mặc định của model hoặc provider. Những mặc định đó có thể không phù hợp với từng use case. `ChatOptions` cung cấp cách biểu diễn các tham số điều khiển một lần gọi chat model; provider adapter chuyển các giá trị được hỗ trợ sang request của dịch vụ tương ứng.

Options ảnh hưởng cách model được chọn hoặc cách nội dung được sinh ra. Chúng không thay thế prompt, dữ liệu đầu vào, validation hay quy tắc nghiệp vụ. Đặt temperature thấp không bảo đảm câu trả lời đúng; đặt giới hạn token không bảo đảm model đã bao quát đủ thông tin.

## `ChatOptions` là gì?

`ChatOptions` là abstraction của Spring AI cho các tùy chọn dùng khi gọi chat model. Nó giúp API chung có thể nhận cấu hình theo một kiểu thống nhất, trong khi implementation của từng provider có thể bổ sung thuộc tính riêng.

Ví dụ, code có thể giữ options trong kiểu abstraction:

```java
ChatOptions options = OpenAiChatOptions.builder()
    .temperature(0.2)
    .maxTokens(400)
    .build();
```

Trong ví dụ, biến có kiểu `ChatOptions`, còn đối tượng thực tế là `OpenAiChatOptions`. Đây là cách kết hợp abstraction chung với implementation cụ thể của provider. Các package và builder method cần khớp với release Spring AI đang dùng.

Có thể hiểu cấu trúc theo ba phần:

| Phần | Vai trò |
|---|---|
| `ChatOptions` | Hợp đồng tùy chọn mà API chat model của Spring AI có thể nhận. |
| Provider-specific options | Kiểu mở rộng cho tham số và tính năng riêng của provider. |
| Provider adapter | Chuyển options thành tham số request theo API của dịch vụ. |

Không phải thuộc tính nào cũng có trên mọi provider. Một tham số có trong lớp options chung vẫn có thể bị bỏ qua, không được hỗ trợ hoặc có ý nghĩa khác tùy model và adapter. Cần kiểm tra tài liệu của provider đang dùng.

## Các tham số thường gặp

### Model

`model` xác định model hoặc alias model mà provider sẽ sử dụng. Ví dụ một provider có thể cung cấp model nhanh cho tác vụ đơn giản và model lớn hơn cho tác vụ phân tích.

Tên model thường là định danh do provider quy định. Nó không phải một tên chuẩn dùng chung cho mọi nhà cung cấp. Model ID có thể thay đổi theo tài khoản, khu vực, phiên bản hoặc chính sách provider.

Khi chọn model, cần xem xét:

- Năng lực ngôn ngữ và chất lượng trên dữ liệu thực tế.
- Hỗ trợ streaming, structured output, tool calling và modality cần dùng.
- Context window và giới hạn đầu ra.
- Độ trễ, quota và chi phí.
- Điều khoản lưu trữ và xử lý dữ liệu.

Không để client truyền tùy ý model ID rồi chuyển thẳng vào request. Hãy ánh xạ loại tác vụ sang danh sách model được phép ở phía server.

### Temperature

`temperature` điều chỉnh mức ngẫu nhiên trong quá trình lấy mẫu ở những model hỗ trợ tham số này. Giá trị thấp thường tạo đầu ra ít biến thiên hơn; giá trị cao thường tạo nội dung đa dạng hơn.

Ví dụ minh họa:

```java
OpenAiChatOptions preciseOptions = OpenAiChatOptions.builder()
    .temperature(0.1)
    .build();

OpenAiChatOptions creativeOptions = OpenAiChatOptions.builder()
    .temperature(0.8)
    .build();
```

Các con số trên chỉ minh họa hai cấu hình khác nhau, không phải ngưỡng đúng cho mọi model. Khoảng giá trị hợp lệ và ý nghĩa thực tế do provider/model quy định. Một số model suy luận hoặc model chuyên biệt có thể không hỗ trợ temperature hoặc có quy tắc riêng.

Temperature thấp không biến model thành hệ thống xác định tuyệt đối. Kết quả vẫn có thể thay đổi theo phiên bản model, backend, dữ liệu, thời điểm và các yếu tố sampling khác.

### Top-p

`topP` (nucleus sampling) giới hạn tập token được xét dựa trên tổng xác suất tích lũy. Thay đổi top-p có thể ảnh hưởng độ đa dạng của đầu ra.

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
    .temperature(0.3)
    .topP(0.9)
    .build();
```

Không nên tùy tiện điều chỉnh đồng thời temperature và top-p mà không có đánh giá. Nhiều hướng dẫn provider khuyến nghị chỉ điều chỉnh một trong hai để dễ hiểu tác động. Không phải model nào cũng hỗ trợ top-p hoặc có cùng khoảng giá trị.

### Giới hạn token đầu ra

Giới hạn token đầu ra giúp kiểm soát độ dài phản hồi, chi phí và thời gian xử lý. Trong các API hoặc model khác nhau, tên tham số có thể là `maxTokens`, `maxCompletionTokens` hoặc một biến thể khác.

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
    .maxTokens(500)
    .build();
```

Đây là giới hạn tối đa theo khả năng API, không phải yêu cầu model phải sinh đủ số token đó. Model có thể dừng sớm khi hoàn thành câu trả lời, gặp stop sequence hoặc chạm giới hạn khác. Một số model tách token suy luận và token hiển thị hoặc áp dụng tham số giới hạn riêng.

### Stop sequences

Stop sequence là một hoặc nhiều chuỗi mà provider có thể dùng làm điều kiện dừng sinh nội dung. Tính năng này hữu ích trong một số định dạng đầu ra hoặc giao thức nối tiếp, nhưng không phải model/provider nào cũng hỗ trợ giống nhau.

Hãy dùng stop sequence thận trọng. Nếu chuỗi dừng có thể xuất hiện tự nhiên trong nội dung cần trả về, model có thể dừng quá sớm và tạo kết quả bị cắt.

### Top-k

`topK` giới hạn số token có xác suất cao nhất được cân nhắc ở mỗi bước lấy mẫu. Tham số này phổ biến trong một số model hoặc runtime, nhưng không phải là tùy chọn được mọi provider cung cấp.

Không nên giả định `topK` luôn được chuyển đi chỉ vì abstraction hoặc một lớp options có thuộc tính tương ứng. Kiểm tra adapter và tài liệu model cụ thể.

### Frequency penalty và presence penalty

Một số provider, chẳng hạn API OpenAI tương thích, có các tham số penalty để điều chỉnh xu hướng lặp lại token hoặc chủ đề:

- `frequencyPenalty` điều chỉnh dựa trên tần suất token đã xuất hiện.
- `presencePenalty` điều chỉnh dựa trên việc token/chủ đề đã xuất hiện hay chưa.

Đây là tham số phụ thuộc provider. Không nên dùng chúng như giải pháp thay thế cho prompt rõ ràng hoặc kiểm tra nội dung trùng lặp trong code. Giá trị hợp lệ và tác động cần được xác minh theo tài liệu provider.

## Tùy chọn chung và phần mở rộng riêng của provider

Spring AI cung cấp abstraction chung để các API có thể nhận một kiểu options thống nhất. Mỗi provider có thể mở rộng kiểu này để biểu diễn những tính năng riêng.

| Nhu cầu | Ví dụ thuộc tính | Phạm vi |
|---|---|---|
| Chọn model | `model` | Có khái niệm tương tự ở nhiều provider, nhưng ID không dùng chung. |
| Điều khiển sampling | `temperature`, `topP`, `topK` | Có thể hỗ trợ khác nhau giữa model/provider. |
| Giới hạn đầu ra | `maxTokens` hoặc biến thể | Tên và cách tính token phụ thuộc API/model. |
| Điều kiện dừng | `stopSequences` | Chỉ dùng khi endpoint/model hỗ trợ. |
| Điều chỉnh lặp lại | `frequencyPenalty`, `presencePenalty` | Phụ thuộc provider. |
| JSON/schema mode | response format hoặc JSON schema | API và mức hỗ trợ khác nhau. |
| Tool behavior | tool choice, parallel tool calls | Phụ thuộc giao thức tool của provider. |
| Metadata và log probabilities | logprobs, seed, metadata | Tính năng mở rộng của từng API. |

Ví dụ provider-specific options với OpenAI:

```java
OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model("<model-id-duoc-phep>")
    .temperature(0.2)
    .maxTokens(500)
    .build();
```

`OpenAiChatOptions` là lớp dành cho adapter OpenAI. Nếu dùng Anthropic, Vertex AI, Azure OpenAI, Ollama hoặc provider khác, hãy dùng kiểu options tương ứng. Không chuyển một đối tượng options cụ thể của OpenAI sang model khác và mong đợi mọi trường được diễn giải tương đương.

## Truyền options khi gọi `ChatModel`

Có thể tạo options từ lớp provider rồi gán vào biến kiểu `ChatOptions`, sau đó đưa vào lời gọi model thông qua `Prompt` theo API của phiên bản đang dùng. Ví dụ dưới đây minh họa ý tưởng kết hợp prompt và options:

```java
ChatOptions options = OpenAiChatOptions.builder()
    .temperature(0.2)
    .maxTokens(400)
    .build();

Prompt prompt = new Prompt(
    List.of(new UserMessage("Giải thích ngắn gọn Spring Bean là gì.")),
    options
);

ChatResponse response = chatModel.call(prompt);
```

`Prompt` có các constructor nhận message và options trong những phiên bản Spring AI tương ứng. Kiểm tra chữ ký constructor của release dự án; nếu khác, hãy dùng cách truyền options được API `ChatModel`/`Prompt` của phiên bản đó công bố.

## Đặt options mặc định cho `ChatClient`

Nếu nhiều request qua cùng một client cần dùng chung tham số, có thể đặt options mặc định khi tạo client:

```java
@Configuration
public class AiConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
            .defaultOptions(OpenAiChatOptions.builder()
                .temperature(0.2)
                .maxTokens(600)
                .build())
            .build();
    }
}
```

Các request qua client này sẽ sử dụng cấu hình mặc định theo cơ chế của Spring AI và adapter. Đây là nơi phù hợp để đặt giới hạn chung cho một use case. Nếu nhiều use case có yêu cầu khác nhau, nên tạo client riêng hoặc dùng options ở cấp request.

## Ghi đè options theo từng request

Khi một request cần tham số khác với mặc định, có thể truyền `.options(...)` trong fluent API:

```java
String summary = chatClient.prompt()
    .options(OpenAiChatOptions.builder()
        .temperature(0.1)
        .maxTokens(300)
        .build())
    .user("Tóm tắt nội dung sau thành các ý chính: " + documentText)
    .call()
    .content();
```

Ví dụ khác cho tác vụ tạo ý tưởng:

```java
String ideas = chatClient.prompt()
    .options(OpenAiChatOptions.builder()
        .temperature(0.8)
        .maxTokens(700)
        .build())
    .user("Đề xuất năm ý tưởng cho ứng dụng học Java.")
    .call()
    .content();
```

Options ở cấp request giúp mỗi tác vụ điều chỉnh cách sinh nội dung. Cần kiểm tra quy tắc kết hợp giữa `defaultOptions` và `.options(...)` trong phiên bản Spring AI đang dùng. Không giả định mọi adapter đều merge các trường chưa khai báo giống nhau; nếu thuộc tính quan trọng, hãy cấu hình tường minh và kiểm thử request thực tế.

## Ánh xạ lựa chọn nghiệp vụ sang options

Không nên để client gửi trực tiếp mọi tham số kỹ thuật. Hãy cung cấp lựa chọn nghiệp vụ hữu hạn rồi ánh xạ sang options ở server.

```java
public enum ResponseMode {
    CONCISE,
    CREATIVE
}
```

```java
private OpenAiChatOptions optionsFor(ResponseMode mode) {
    ResponseMode selected = mode == null ? ResponseMode.CONCISE : mode;

    return switch (selected) {
        case CONCISE -> OpenAiChatOptions.builder()
            .temperature(0.1)
            .maxTokens(300)
            .build();
        case CREATIVE -> OpenAiChatOptions.builder()
            .temperature(0.8)
            .maxTokens(700)
            .build();
    };
}
```

Service có thể gọi:

```java
String answer = chatClient.prompt()
    .options(optionsFor(responseMode))
    .user(question)
    .call()
    .content();
```

Server kiểm soát được model, giới hạn token và các tham số được phép. Nếu cần chọn model theo tác vụ, hãy thêm mapping model ID trong cấu hình nội bộ và kiểm tra quyền trước khi dùng. Không chấp nhận model ID, endpoint, quota hoặc giới hạn token tùy ý từ request công khai.

## Cấu hình theo môi trường

Các giá trị nền có thể đặt trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
          temperature: 0.2
```

Các tham số provider-specific khác có thể được cấu hình qua property nếu starter và phiên bản hỗ trợ. Hãy tra tài liệu cấu hình của đúng release thay vì tự suy đoán tên property.

Với chính sách do ứng dụng định nghĩa, có thể dùng `@ConfigurationProperties` để quản lý model theo tác vụ, giới hạn token hoặc mode mặc định. Cách này giúp tách cấu hình nội bộ khỏi namespace của provider và dễ xác thực khi khởi động.

API key phải được cấp qua biến môi trường hoặc secret manager. Không đưa secret vào options do client gửi, prompt, log hoặc repository.

## Chọn options theo mục tiêu tác vụ

Không có một bộ tham số tối ưu cho mọi use case. Có thể bắt đầu với các hướng sau rồi đánh giá trên dữ liệu thật:

| Tác vụ | Hướng cấu hình thử nghiệm | Điều cần đánh giá |
|---|---|---|
| Phân loại | Temperature thấp, đầu ra ngắn, schema/enum rõ ràng. | Độ chính xác nhãn, tỷ lệ cần review và lỗi cấu trúc. |
| Trích xuất dữ liệu | Giới hạn đầu ra phù hợp schema, dùng JSON mode nếu được hỗ trợ. | Trường thiếu, sai kiểu và giá trị bịa. |
| Tóm tắt | Giới hạn token theo độ dài mong muốn, temperature vừa/thấp. | Độ bao phủ ý chính và thông tin bị bỏ sót. |
| Sáng tạo nội dung | Có thể thử temperature cao hơn và giới hạn đầu ra rõ ràng. | Mức đa dạng, tính phù hợp và nội dung không mong muốn. |
| Hội thoại hỗ trợ | Cấu hình ổn định, context đủ cho lịch sử và giới hạn token. | Độ trễ, tính nhất quán và chi phí trên mỗi phiên. |

Đây là điểm khởi đầu, không phải công thức cố định. Model khác nhau có thể phản ứng rất khác với cùng một giá trị. Hãy lưu lại model ID, prompt version, options và bộ dữ liệu đánh giá để có thể so sánh.

## Phân biệt model options với các cấu hình khác

Không phải mọi cấu hình liên quan đến AI đều là `ChatOptions`:

| Cấu hình | Ví dụ | Thường thuộc lớp nào |
|---|---|---|
| Sampling và generation | temperature, top-p, max tokens | Chat options/model request. |
| Chỉ dẫn nội dung | system message, prompt template | Prompt/message. |
| Xác thực | API key, token | Provider client/configuration và secret management. |
| Kết nối | base URL, proxy, TLS | HTTP client/provider configuration. |
| Timeout và retry | connect/read timeout, retry policy | Transport hoặc resilience layer. |
| Lịch sử hội thoại | message history, memory | Ứng dụng, repository hoặc advisor. |
| Quyền truy cập | user/tenant permission | Security và business layer. |

Phân biệt các lớp giúp đặt cấu hình đúng chỗ. Ví dụ, `maxTokens` giới hạn độ dài đầu ra của model, còn timeout giới hạn thời gian ứng dụng chờ phản hồi. Tăng timeout không làm model sinh thêm token; tăng token limit cũng không khắc phục kết nối mạng chậm.

## Kiểm thử và quan sát options

Kiểm thử cần xác minh cả việc ánh xạ cấu hình lẫn hành vi đầu ra:

1. **Unit test options factory:** mode `CONCISE` và `CREATIVE` tạo đúng giá trị cấu hình dự kiến.
2. **Test giới hạn:** request không thể chọn model ngoài allowlist hoặc vượt trần token.
3. **Test defaults:** client mặc định dùng đúng model/options theo môi trường.
4. **Test request override:** request đặc biệt chỉ thay đổi những thuộc tính được cho phép.
5. **Integration test:** kiểm tra adapter gửi tham số phù hợp đến provider thật hoặc mock transport ở mức thích hợp.
6. **Evaluation:** so sánh chất lượng, độ trễ và usage qua nhiều lần chạy trên bộ dữ liệu đại diện.

Với model có đầu ra không tất định, không dùng một câu trả lời cố định để kết luận temperature hoặc top-p hoạt động đúng. Kiểm tra cấu hình request, sau đó đánh giá phân bố chất lượng trên nhiều mẫu. Ghi nhận provider, model, options, thời gian xử lý và token usage nếu có.

Tránh log toàn bộ prompt hoặc dữ liệu nhạy cảm chỉ để quan sát options. Thông tin như model ID, tham số sampling, request ID, độ trễ và usage thường đủ để phân tích vận hành.

## Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Provider báo tham số không hợp lệ | Giá trị ngoài phạm vi hoặc model không hỗ trợ option. | Kiểm tra tài liệu model/provider và validate trước khi gửi. |
| Đổi temperature nhưng kết quả không khác rõ | Model ít nhạy với tham số, sampling khác hoặc bộ thử quá nhỏ. | Đánh giá nhiều mẫu và xác minh tham số thực sự được truyền. |
| Đầu ra bị cắt | Chạm giới hạn token, stop sequence hoặc giới hạn provider. | Kiểm tra finish reason/metadata, điều chỉnh ngân sách và prompt. |
| Model ID không được chấp nhận | Sai tên, không có quyền hoặc model không khả dụng ở endpoint. | Dùng model ID đã xác minh trong cấu hình. |
| Tùy chọn provider-specific bị bỏ qua | Adapter hoặc phiên bản hiện tại không ánh xạ thuộc tính đó. | Kiểm tra hỗ trợ của adapter và integration test. |
| Chi phí tăng ngoài dự kiến | Token limit cao, prompt/context dài hoặc model đắt hơn. | Đặt trần ở server, theo dõi usage và chọn model theo tác vụ. |

## Ghi nhớ

- `ChatOptions` là abstraction cho các tham số của một lần gọi chat; provider có thể mở rộng bằng options riêng.
- Temperature, top-p, top-k, giới hạn token và stop sequence ảnh hưởng cách sinh nội dung nhưng mức hỗ trợ khác nhau giữa model/provider.
- `OpenAiChatOptions` chỉ dành cho adapter OpenAI; dùng kiểu options phù hợp với provider đang tích hợp.
- Có thể đặt mặc định trong `ChatClient.Builder.defaultOptions(...)` và truyền options riêng bằng `.options(...)` cho request.
- Không giả định quy tắc merge hoặc ý nghĩa tham số giống nhau giữa các adapter; kiểm tra tài liệu và test trên đúng model.
- Ánh xạ lựa chọn nghiệp vụ sang options được phép ở server, đặt giới hạn chi phí và không nhận secret từ client.
- Timeout, retry, API key, prompt và quyền truy cập thuộc các lớp cấu hình khác, không phải tất cả đều là `ChatOptions`.
