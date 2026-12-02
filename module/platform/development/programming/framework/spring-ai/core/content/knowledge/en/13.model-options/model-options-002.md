# Tùy chọn mô hình

## Chọn mô hình cho từng yêu cầu

Một ứng dụng Spring AI có thể cần nhiều model cho những loại công việc khác nhau. Câu hỏi ngắn và thường gặp có thể dùng model nhanh, chi phí thấp; tác vụ phân tích phức tạp có thể cần model có năng lực suy luận cao hơn; yêu cầu xử lý hình ảnh hoặc âm thanh cần model hỗ trợ đúng loại dữ liệu. Chọn model phù hợp cho từng request giúp cân bằng chất lượng, độ trễ, chi phí và khả năng của ứng dụng.

Spring AI cung cấp `ChatOptions` để truyền các tùy chọn cho lần gọi model. Với một provider, ứng dụng có thể ghi đè model ID theo từng request bằng options tương ứng. Nếu cần chuyển giữa các provider hoặc các `ChatModel` khác nhau, ứng dụng phải chọn đúng client/model đã được cấu hình. Trường `model` trong options không tự chuyển request sang một nhà cung cấp khác.

```mermaid
flowchart TD
    A[Nhận yêu cầu] --> B[Phân loại tác vụ và dữ liệu]
    B --> C[Đọc chính sách chọn model ở server]
    C --> D{Cùng provider?}
    D -->|Có| E[Chọn model ID qua ChatOptions]
    D -->|Không| F[Chọn ChatClient/ChatModel đã cấu hình]
    E --> G[Kiểm tra capability, giới hạn và quyền]
    F --> G
    G --> H[Tạo request với options]
    H --> I[ChatModel / provider]
    I --> J[Đánh giá response và metadata]
    J --> K[Trả kết quả]
```

### 1. Phân biệt provider, model và deployment

Trước khi chọn model, cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Provider | Dịch vụ hoặc nền tảng cung cấp API mô hình | OpenAI, Anthropic, Google Vertex AI |
| Model | Mô hình cụ thể có năng lực, giới hạn và mức giá riêng | Một model chat nhanh hoặc một model suy luận |
| Deployment | Tên triển khai của model trong một nền tảng quản lý deployment | Deployment name trong Azure OpenAI/Microsoft Foundry |

Một `ChatModel` implementation được cấu hình với provider, endpoint, thông tin xác thực và các mặc định. Model ID trong options thường chọn model thuộc provider đó. Ví dụ, đặt `model("model-a")` trong `OpenAiChatOptions` không làm Spring AI chuyển request sang Anthropic; nó yêu cầu OpenAI integration gọi model có ID tương ứng.

Với nền tảng dùng deployment, trường được gửi có thể là deployment name thay vì tên model nền. Cần kiểm tra tài liệu của provider starter và tài nguyên đã triển khai để không nhầm hai giá trị này.

### 2. Chọn model theo đặc điểm của request

Không nên chọn model chỉ dựa trên tên hoặc mức giá. Hãy phân loại request theo những yêu cầu thực tế:

| Loại tác vụ | Nhu cầu chính | Tiêu chí chọn model |
| --- | --- | --- |
| Hỏi đáp ngắn, phân loại, trích xuất đơn giản | Độ trễ thấp, chi phí thấp | Model nhanh, đủ chất lượng và hỗ trợ output cần thiết |
| Tóm tắt tài liệu dài | Context window phù hợp, giữ được thông tin quan trọng | Giới hạn context, chất lượng tóm tắt, token cost |
| Lập luận hoặc phân tích nhiều bước | Độ chính xác và năng lực suy luận | Model có năng lực phù hợp, giới hạn thời gian và ngân sách |
| Structured output | Tuân thủ schema | Hỗ trợ JSON mode hoặc structured output theo provider/model |
| Tool calling | Tạo tool call đúng schema và chọn công cụ phù hợp | Hỗ trợ tool calling, định dạng tham số và vòng điều phối |
| Ảnh, âm thanh hoặc video | Nhận đúng modality | Model và API hỗ trợ loại media, giới hạn kích thước và định dạng |
| Streaming | Phản hồi từng phần | Provider/model hỗ trợ streaming với hành vi phù hợp |

Một model có thể hỗ trợ chat văn bản nhưng không hỗ trợ ảnh, audio hoặc tool calling. Một model có context window lớn cũng chưa chắc là lựa chọn tốt nhất cho request ngắn. Capability cần được xác định theo model ID, provider API và phiên bản Spring AI đang dùng.

### 3. Ghi nhận chính sách chọn model ở phía ứng dụng

Nên biểu diễn quyết định chọn model bằng một chính sách rõ ràng, thay vì để controller tự ghép tên model từ input của người dùng. Ví dụ:

```java
public enum TaskKind {
    QUICK_ANSWER,
    DOCUMENT_SUMMARY,
    COMPLEX_ANALYSIS,
    IMAGE_QUESTION
}

public record ModelProfile(
    String modelId,
    int maxInputCharacters,
    boolean supportsImages,
    boolean supportsTools
) {}
```

`ModelProfile` là kiểu dữ liệu thuộc ứng dụng, dùng để lưu những đặc tính mà chính sách định tuyến cần biết. Các giới hạn trong profile phải được xác minh từ tài liệu và cấu hình model thực tế; không suy đoán capability chỉ từ tên model.

Ví dụ một bảng chính sách:

| TaskKind | Profile được chọn | Lý do |
| --- | --- | --- |
| `QUICK_ANSWER` | `fastProfile` | Tối ưu độ trễ cho câu hỏi đơn giản |
| `DOCUMENT_SUMMARY` | `longContextProfile` | Có context window phù hợp tài liệu |
| `COMPLEX_ANALYSIS` | `reasoningProfile` | Dành ngân sách cho tác vụ phân tích khó |
| `IMAGE_QUESTION` | `visionProfile` | Chỉ chọn model đã xác nhận hỗ trợ ảnh |

Định tuyến nên dựa trên loại tác vụ, modality, độ dài và yêu cầu sản phẩm đã được kiểm tra. Không cho client gửi bất kỳ model ID nào rồi chuyển thẳng vào `ChatOptions`: điều đó có thể cho phép gọi model ngoài allowlist, vượt ngân sách hoặc sử dụng model không phù hợp dữ liệu.

### 4. Ghi đè model cho từng request trong cùng một provider

Khi ứng dụng dùng một provider nhưng muốn chọn model khác nhau cho từng request, có thể đặt model trong options của request. Ví dụ với OpenAI integration:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

String answer = chatClient.prompt()
    .options(OpenAiChatOptions.builder()
        .model("gpt-4o-mini")
        .temperature(0.2)
        .build())
    .user(question)
    .call()
    .content();
```

Trong ví dụ, `chatClient` đã được cấu hình với OpenAI `ChatModel`; `model(...)` chọn model ID được provider hỗ trợ cho lần gọi này. Hãy thay model ID bằng model đã được cấp quyền trong tài khoản và xác nhận nó hỗ trợ các tùy chọn đang dùng. Tên builder method và options cụ thể có thể thay đổi giữa các release train; đối chiếu API của phiên bản Spring AI trong dự án.

Có thể đặt mặc định ở client builder rồi ghi đè một số giá trị trong request:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OpenAiClientDefaults {

    @Bean
    ChatClient defaultOpenAiClient(ChatClient.Builder builder) {
        return builder
            .defaultOptions(OpenAiChatOptions.builder()
                .model("gpt-4o-mini")
                .temperature(0.2)
                .build())
            .build();
    }
}
```

Default options hữu ích khi phần lớn request dùng cùng model. Khi một tác vụ cần model khác, truyền options riêng qua `.options(...)`. Cần xác minh quy tắc kết hợp giữa default options và request options của release đang dùng; các giá trị được đặt ở request phải thể hiện rõ ý định của lần gọi đó.

### 5. Chọn giữa nhiều ChatModel hoặc provider

Nếu model cần chọn thuộc các provider khác nhau, hãy cấu hình nhiều `ChatModel`/`ChatClient` riêng và định tuyến giữa chúng ở tầng ứng dụng. Ví dụ sau giả định `fastModel` và `reasoningModel` là hai bean `ChatModel` đã được cấu hình độc lập bằng provider starter và qualifier:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ModelClientConfiguration {

    @Bean("fastClient")
    ChatClient fastClient(@Qualifier("fastModel") ChatModel model) {
        return ChatClient.create(model);
    }

    @Bean("reasoningClient")
    ChatClient reasoningClient(@Qualifier("reasoningModel") ChatModel model) {
        return ChatClient.create(model);
    }
}
```

Một service có thể chọn client theo task:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class ModelRoutingService {

    private final ChatClient fastClient;
    private final ChatClient reasoningClient;

    public ModelRoutingService(
            @Qualifier("fastClient") ChatClient fastClient,
            @Qualifier("reasoningClient") ChatClient reasoningClient) {
        this.fastClient = fastClient;
        this.reasoningClient = reasoningClient;
    }

    public String answer(TaskKind task, String question) {
        ChatClient selected = switch (task) {
            case QUICK_ANSWER -> fastClient;
            case COMPLEX_ANALYSIS -> reasoningClient;
            default -> throw new IllegalArgumentException(
                "Task chưa có chính sách chọn model: " + task);
        };

        return selected.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

Tên bean trong ví dụ là tên do ứng dụng tự khai báo, không phải tên bean mặc định của mọi provider starter. Khi cấu hình thực tế, tạo `ChatModel` tương ứng và dùng `@Qualifier` để tránh inject nhầm. Nếu hai client dùng cùng provider nhưng model khác nhau, có thể cấu hình model mặc định riêng cho từng client hoặc truyền options theo request.

### 6. Đặt tiêu chí và giới hạn cho từng profile

Một profile nên mô tả cả khả năng và giới hạn, không chỉ tên model. Các tiêu chí có thể bao gồm:

- Model ID hoặc deployment name đã được allowlist.
- Provider và vùng xử lý dữ liệu được phép.
- Modality hỗ trợ: text, image, audio hoặc video.
- Hỗ trợ tool calling, structured output và streaming.
- Context window và giới hạn token đầu vào/đầu ra.
- Ngân sách chi phí cho request hoặc người dùng.
- Timeout, rate limit và mức độ sẵn sàng.
- Yêu cầu bảo mật hoặc dữ liệu không được gửi ra ngoài một vùng nhất định.

Ví dụ profile cho một tác vụ hình ảnh cần kiểm tra `supportsImages` trước khi gọi. Nếu model không hỗ trợ ảnh, ứng dụng phải từ chối hoặc chuyển sang quy trình có model phù hợp. Không nên xóa ảnh khỏi request rồi tiếp tục như thể model đã xử lý hình ảnh.

Với dữ liệu nhạy cảm, chính sách chọn model còn phải xét vị trí xử lý, điều khoản lưu trữ, quyền sử dụng dữ liệu và cấu hình retention của provider. Model có điểm benchmark cao hơn không mặc nhiên được phép nhận dữ liệu của mọi người dùng.

### 7. Kết hợp model selection với ChatOptions

Sau khi chọn profile, ứng dụng có thể đặt model và các tùy chọn phù hợp cho request. Ví dụ:

```java
import org.springframework.ai.openai.OpenAiChatOptions;

OpenAiChatOptions options = OpenAiChatOptions.builder()
    .model(profile.modelId())
    .temperature(0.1)
    .build();

String answer = chatClient.prompt()
    .options(options)
    .system("Trả lời dựa trên dữ liệu được cung cấp; nêu rõ nếu thiếu căn cứ.")
    .user(question)
    .call()
    .content();
```

Ví dụ này áp dụng khi profile thuộc OpenAI provider. Nếu profile trỏ đến Anthropic, Gemini hoặc provider khác, cần dùng `ChatOptions`/options class tương ứng và client được cấu hình cho provider đó. Không truyền `OpenAiChatOptions` sang một `ChatModel` khác với kỳ vọng các trường riêng sẽ tự chuyển đổi.

Các giá trị như `temperature`, token limit, top-p và thinking không có ý nghĩa giống nhau ở mọi model. Chính sách nên chỉ đặt options mà profile cho phép; tránh copy một bộ options cố định cho tất cả provider.

### 8. Dự phòng khi model không khả dụng

Fallback có thể tăng khả năng sẵn sàng, nhưng chỉ nên chuyển sang model dự phòng khi model đó đáp ứng cùng yêu cầu dữ liệu và chức năng. Trước khi fallback, cần kiểm tra:

1. Lỗi có thể phục hồi hay không, ví dụ timeout hoặc rate limit tạm thời.
2. Model dự phòng có hỗ trợ modality, tool, schema và context cần thiết không.
3. Provider dự phòng có được phép xử lý cùng loại dữ liệu không.
4. Ngân sách và giới hạn gọi model có còn phù hợp không.
5. Có nguy cơ request đã được xử lý ở provider đầu tiên nhưng response bị mất, dẫn đến gọi lặp và phát sinh chi phí hay không.

Không tự động fallback khi credential sai, request không hợp lệ hoặc người dùng không có quyền. Với tác vụ có tác động bên ngoài, không được thực thi lại mù quáng chỉ vì lần gọi model trước timeout; cần kiểm tra trạng thái và tính idempotent của thao tác.

Fallback nên có số lần giới hạn, timeout và log rõ model được chọn cùng lý do chuyển đổi. Nếu model dự phòng có chất lượng hoặc khả năng thấp hơn, ứng dụng cần quyết định liệu có thể trả kết quả với giới hạn được nêu hay phải báo dịch vụ tạm thời không khả dụng.

### 9. Theo dõi quyết định chọn model

Để giải thích chất lượng, độ trễ và chi phí, nên ghi nhận metadata của quyết định định tuyến:

| Trường quan sát | Mục đích |
| --- | --- |
| Task kind | Biết loại tác vụ đã kích hoạt chính sách nào |
| Provider và model/deployment | Xác định nơi request được gửi |
| Lý do chọn profile | Phân tích vì sao chọn model nhanh, model suy luận hoặc model đa phương thức |
| Thời gian đến response đầu tiên và tổng thời gian | Đo độ trễ, đặc biệt với streaming |
| Token usage và chi phí ước tính | Kiểm soát ngân sách khi provider trả metadata phù hợp |
| Fallback và lỗi | Theo dõi tính sẵn sàng và nguyên nhân chuyển model |
| Kết quả kiểm tra capability | Biết request có phù hợp model được chọn không |

Không ghi API key, nội dung prompt đầy đủ hoặc dữ liệu nhạy cảm vào log chỉ để theo dõi routing. Dùng correlation ID và metadata đã được lọc. Khi provider không trả usage, đánh dấu dữ liệu thiếu thay vì tự giả định token usage bằng 0.

### 10. Kiểm thử chính sách chọn model

Tách chính sách định tuyến khỏi lời gọi provider để có thể kiểm thử bằng dữ liệu cố định. Các trường hợp nên có:

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Câu hỏi ngắn, tác vụ đơn giản | Chọn profile nhanh theo chính sách |
| Phân tích phức tạp | Chọn profile có năng lực phù hợp |
| Request chứa ảnh | Chỉ chọn profile hỗ trợ image input |
| Model ID không nằm trong allowlist | Từ chối hoặc dùng lựa chọn mặc định đã được phê duyệt |
| Provider không khả dụng | Fallback đúng điều kiện hoặc trả lỗi có kiểm soát |
| Provider dự phòng không được phép nhận dữ liệu | Không fallback sang provider đó |
| Request vượt giới hạn context | Từ chối hoặc rút gọn theo chính sách trước khi gọi |
| Model trả lỗi xác thực | Không retry/fallback vô hạn để che lỗi cấu hình |

Unit test nên kiểm tra profile/client được chọn mà không gọi mạng. Integration test có thể xác minh mỗi client thực sự kết nối đúng provider và model trong môi trường kiểm thử, với chi phí và timeout được giới hạn. Vì đầu ra LLM không tất định, test routing nên tập trung vào quyết định model và hợp đồng response, không so sánh nguyên văn câu trả lời.

### 11. Những lỗi thường gặp khi chọn model

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Model không tồn tại | Sai model ID hoặc deployment name | Đối chiếu danh sách model/deployment được cấp quyền |
| Request gửi đến sai provider | Cho rằng `options.model` có thể đổi provider | Chọn `ChatClient`/`ChatModel` tương ứng ở tầng routing |
| Model không hỗ trợ ảnh hoặc tool | Chính sách chỉ xét tên model, không xét capability | Dùng profile capability và kiểm tra trước khi gửi |
| Một số request dùng sai temperature hoặc token limit | Options mặc định và options request chưa được quản lý rõ | Xác định mặc định, giá trị override và provider support |
| Chi phí tăng bất ngờ | Cho phép client tự chọn model hoặc fallback lặp | Allowlist model, đặt ngân sách và giới hạn retry |
| Fallback làm lộ dữ liệu sang vùng khác | Không kiểm tra chính sách dữ liệu giữa các provider | Ràng buộc provider theo phân loại dữ liệu và khu vực |
| Không xác định được model đã trả lời | Không ghi nhận metadata định tuyến | Ghi model/provider cùng correlation ID và lý do chọn |

### 12. Checklist trước khi gửi request

- [ ] Đã phân loại tác vụ và modality của request.
- [ ] Model được chọn nằm trong allowlist do server quản lý.
- [ ] Đã phân biệt model ID với provider và deployment name.
- [ ] Nếu đổi provider, đã chọn đúng `ChatModel`/`ChatClient` đã cấu hình.
- [ ] Model hỗ trợ context, tool, structured output và media cần thiết.
- [ ] Options được chọn theo khả năng của model cụ thể.
- [ ] Giới hạn token, timeout, rate limit và ngân sách đã được kiểm tra.
- [ ] Chính sách dữ liệu cho phép gửi request đến provider đã chọn.
- [ ] Fallback có điều kiện, giới hạn và kiểm tra quyền tương đương.
- [ ] Metadata định tuyến được ghi nhận mà không làm lộ dữ liệu nhạy cảm.

### Tóm tắt

Chọn model cho từng request bằng cách phân loại tác vụ, kiểm tra capability và áp dụng chính sách routing ở phía server. Trong cùng một provider, có thể ghi đè model ID qua options của request; khi chuyển giữa provider hoặc các `ChatModel` khác nhau, hãy chọn `ChatClient`/`ChatModel` tương ứng. Model selection phải xét chất lượng, độ trễ, chi phí, context, modality và quyền xử lý dữ liệu. Allowlist, fallback có kiểm soát, quan sát metadata và kiểm thử chính sách giúp việc định tuyến model an toàn, dễ giải thích và có thể vận hành.
