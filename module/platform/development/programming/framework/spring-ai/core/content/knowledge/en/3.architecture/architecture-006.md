# Tách cấu hình kỹ thuật khỏi nghiệp vụ sử dụng AI

Một ứng dụng Spring Boot dùng Spring AI thường phải quyết định nhiều vấn đề kỹ thuật: kết nối tới provider nào, dùng model nào, lấy thông tin xác thực ở đâu, đặt giới hạn token ra sao, gửi request qua HTTP client nào và xử lý timeout như thế nào. Cùng lúc đó, ứng dụng còn có các quy tắc nghiệp vụ: tài liệu nào được phép tóm tắt, bản tóm tắt cần ngôn ngữ gì, nội dung nào phải được giữ lại và kết quả cần đáp ứng tiêu chí nào.

Nếu trộn hai nhóm quyết định này vào cùng một lớp, việc đổi provider có thể buộc phải sửa logic nghiệp vụ. Ngược lại, thay đổi quy tắc nghiệp vụ có thể vô tình làm thay đổi cách kết nối model hoặc cấu hình vận hành. Spring AI cung cấp các abstraction như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse` để xây dựng ranh giới rõ ràng giữa ứng dụng và mô hình. Bài học này trình bày cách đặt cấu hình kỹ thuật ở tầng phù hợp, giữ quy tắc nghiệp vụ trong ứng dụng và kiểm thử hai phần độc lập.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt cấu hình vận hành AI với quy tắc nghiệp vụ sử dụng AI.
- Tổ chức cấu hình Spring Boot theo môi trường mà không ghi bí mật vào mã nguồn.
- Dùng `@ConfigurationProperties` để gom nhóm và kiểm tra cấu hình.
- Đặt `ChatClient` và `ChatModel` ở tầng tích hợp, giữ tầng nghiệp vụ phụ thuộc vào interface của ứng dụng.
- Chọn provider/model qua cấu hình hoặc wiring của Spring thay vì viết tên provider trong logic nghiệp vụ.
- Kiểm thử use case bằng fake port và kiểm thử adapter với Spring AI/provider riêng.

## 1. Hai nhóm quyết định khác nhau

### Cấu hình kỹ thuật

Cấu hình kỹ thuật mô tả cách ứng dụng kết nối và vận hành mô hình. Những giá trị này thường thay đổi theo môi trường triển khai, nhà cung cấp, loại model hoặc yêu cầu vận hành.

Ví dụ:

- Provider và model đang được sử dụng.
- API key, endpoint, base URL và thông tin xác thực.
- Timeout kết nối, timeout đọc, retry, giới hạn đồng thời và rate limit.
- Giới hạn token đầu ra, temperature và các tham số sinh nội dung.
- Cấu hình HTTP client, proxy, TLS, connection pool và telemetry.
- Cờ bật/tắt một adapter hoặc một tính năng tích hợp theo môi trường.

Các giá trị này thuộc cấu hình ứng dụng hoặc tầng hạ tầng. Chúng không nên được rải rác trong controller, service nghiệp vụ hay entity.

### Nghiệp vụ sử dụng AI

Nghiệp vụ mô tả ứng dụng muốn giải quyết vấn đề gì và kết quả phải đáp ứng điều kiện nào. Những quy tắc này phải nhất quán với sản phẩm, dữ liệu và chính sách của tổ chức, dù provider hoặc model có thay đổi.

Ví dụ với chức năng tóm tắt tài liệu:

- Người dùng phải có quyền xem tài liệu trước khi yêu cầu tóm tắt.
- Chỉ tài liệu ở trạng thái được phép xử lý mới được đưa vào use case.
- Bản tóm tắt phải dùng ngôn ngữ được chọn và giữ lại các mốc thời gian quan trọng.
- Kết quả phải có độ dài phù hợp với màn hình và loại tài liệu.
- Nếu mô hình bỏ sót trường bắt buộc hoặc trả về nội dung không hợp lệ, ứng dụng phải từ chối hoặc yêu cầu xử lý lại theo chính sách.

Những quy tắc như quyền truy cập, điều kiện đủ tư cách, giá tiền, trạng thái đơn hàng hoặc phê duyệt phải được kiểm tra bằng logic ứng dụng/domain. Không giao quyền quyết định cuối cùng cho văn bản do LLM sinh ra.

### Bảng phân loại

| Câu hỏi | Nhóm phù hợp | Ví dụ |
|---|---|---|
| Gọi provider nào? | Cấu hình kỹ thuật | OpenAI, Ollama hoặc provider khác |
| Dùng model nào? | Cấu hình kỹ thuật | Tên model được triển khai trong môi trường |
| API key lấy ở đâu? | Quản lý bí mật/hạ tầng | Environment variable hoặc secret manager |
| Request được phép chờ bao lâu? | Cấu hình kỹ thuật | Timeout của HTTP client hoặc provider adapter |
| Tài liệu nào được phép tóm tắt? | Nghiệp vụ | Kiểm tra quyền và trạng thái tài liệu |
| Bản tóm tắt cần giữ thông tin nào? | Nghiệp vụ | Giữ kết luận, ngày tháng và hành động cần làm |
| Người dùng có được xem kết quả không? | Nghiệp vụ/bảo mật ứng dụng | Kiểm tra quyền ở backend |
| Kết quả model có hợp lệ không? | Nghiệp vụ và kiểm soát đầu ra | Kiểm tra schema, độ dài và ràng buộc domain |

Một tham số có thể ảnh hưởng cả hai phía. Ví dụ, `maxOutputTokens` là giới hạn kỹ thuật của request; còn yêu cầu “bản tóm tắt không quá năm ý” là hợp đồng nghiệp vụ. Có thể dùng giới hạn token để kiểm soát chi phí và độ dài, nhưng không thể coi nó là cách bảo đảm chính xác số ý mà nghiệp vụ yêu cầu.

## 2. Ranh giới kiến trúc nên có

Một cách tổ chức phù hợp là để tầng nghiệp vụ gọi một cổng (port) do ứng dụng định nghĩa. Adapter ở tầng hạ tầng triển khai cổng đó bằng Spring AI. Cấu hình provider và model được Spring Boot nạp khi khởi động rồi truyền vào adapter qua dependency injection.

```mermaid
flowchart TD
    C[REST Controller] --> U[Use case nghiệp vụ]
    U --> P[DocumentSummaryPort]
    P -. được triển khai bởi .-> A[Spring AI Adapter]
    A --> CC[ChatClient]
    CC --> CM[ChatModel]
    CM --> API[Provider API]
    CFG[Spring Boot configuration] --> PROP[AiRuntimeProperties]
    PROP --> A
    PCFG[Provider-specific properties and secrets] --> CM
```

Trong luồng này:

- Controller tiếp nhận request và chuyển thành lệnh nghiệp vụ.
- Use case kiểm tra quyền, trạng thái và điều kiện nghiệp vụ trước khi gọi AI.
- `DocumentSummaryPort` là interface mà use case cần để yêu cầu tạo bản tóm tắt.
- Spring AI adapter chuyển yêu cầu của ứng dụng thành `Prompt`, gọi `ChatClient` hoặc `ChatModel`, rồi chuyển kết quả về kiểu dữ liệu mà ứng dụng hiểu.
- Spring Boot cấu hình provider, model và các tham số vận hành cho adapter.

Tầng nghiệp vụ không cần biết request được gửi bằng HTTP tới nhà cung cấp nào. Adapter cũng không nên tự quyết định quyền truy cập tài liệu hoặc trạng thái nghiệp vụ thay cho use case.

## 3. Tổ chức cấu hình Spring Boot

### Dùng `application.yml` cho giá trị mặc định

Spring Boot có thể nạp cấu hình từ `application.yml`, file theo profile, biến môi trường và nguồn cấu hình ngoài. Hãy gom các thuộc tính riêng của ứng dụng dưới một prefix có ý nghĩa, chẳng hạn `app.ai.runtime`, và để thuộc tính của provider dưới namespace do Spring AI starter quy định.

Ví dụ cấu hình chung:

```yaml
app:
  ai:
    runtime:
      model: ${AI_MODEL:default-chat-model}
      temperature: ${AI_TEMPERATURE:0.2}
      max-output-tokens: ${AI_MAX_OUTPUT_TOKENS:700}
      max-input-characters: ${AI_MAX_INPUT_CHARACTERS:30000}
```

Các giá trị mặc định ở trên chỉ là ví dụ cho một ứng dụng. Model, giới hạn token và giới hạn đầu vào phải được chọn theo model/provider thực tế, chi phí dự kiến và tác vụ cần thực hiện. Không nên sao chép các con số minh họa vào production mà không đánh giá.

Thuộc tính của provider được cấu hình riêng theo starter đang dùng. Ví dụ, một ứng dụng dùng OpenAI có thể đặt API key trong cấu hình tương ứng:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Tên và cấu trúc property cụ thể phụ thuộc phiên bản Spring AI và provider starter. Hãy đối chiếu tài liệu của phiên bản dự án đang dùng. Không cần đặt lại một giá trị trong `app.ai.runtime` và trong namespace provider nếu hai giá trị đó không có mục đích khác nhau; tránh tạo hai nguồn sự thật cho cùng một tham số.

### Tách cấu hình theo môi trường

Một ứng dụng thường có cấu hình khác nhau cho local, test, staging và production. Có thể dùng profile của Spring Boot:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-test.yml
  application-staging.yml
  application-prod.yml
```

`application.yml` chứa các giá trị chung và cấu hình an toàn mặc định. File theo profile chứa phần khác biệt của môi trường tương ứng. Ví dụ, môi trường local có thể dùng model chạy trên máy phát triển, trong khi production dùng endpoint được quản trị tập trung.

Kích hoạt profile qua biến môi trường hoặc cấu hình triển khai:

```bash
SPRING_PROFILES_ACTIVE=local
```

Không nên dùng profile để thay đổi quy tắc nghiệp vụ cốt lõi. Nếu production có chính sách phê duyệt khác local, đó là quyết định sản phẩm cần được biểu diễn và kiểm thử rõ ràng, không nên ẩn trong một nhánh cấu hình model.

### Không lưu bí mật trong repository

API key, mật khẩu, token truy cập và chứng thư riêng không nên được commit vào `application.yml`, Docker image hoặc log. Thay vào đó, lấy chúng từ biến môi trường, secret manager của nền tảng triển khai hoặc cơ chế quản lý bí mật tương đương.

Ví dụ tham chiếu biến môi trường:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Trong local, nhà phát triển có thể cấp biến môi trường bằng IDE hoặc công cụ quản lý secret cục bộ. Trong production, hệ thống triển khai cấp secret cho tiến trình ứng dụng. Không ghi giá trị secret ra log khi kiểm tra cấu hình và không trả nó trong endpoint health hoặc thông tin chẩn đoán.

Nếu một cấu hình bắt buộc bị thiếu, ứng dụng nên thất bại khi khởi động hoặc đánh dấu adapter không sẵn sàng theo thiết kế. Tránh tự thay bằng một API key giả hoặc một model mặc định không được phê duyệt, vì lỗi có thể chỉ xuất hiện khi người dùng gọi tính năng.

## 4. Gom và kiểm tra thuộc tính bằng `@ConfigurationProperties`

Không nên rải nhiều `@Value` trong các lớp nghiệp vụ và adapter. `@ConfigurationProperties` gom thuộc tính cùng nhóm thành một kiểu dữ liệu, giúp kiểm tra đầu vào và truyền dependency rõ ràng.

Ví dụ với Java record:

```java
@ConfigurationProperties(prefix = "app.ai.runtime")
@Validated
public record AiRuntimeProperties(
    @NotBlank String model,
    @DecimalMin("0.0") @DecimalMax("2.0") double temperature,
    @Positive int maxOutputTokens,
    @Positive int maxInputCharacters
) {}
```

Đăng ký quét cấu hình ở lớp ứng dụng:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class LearningApplication {
    public static void main(String[] args) {
        SpringApplication.run(LearningApplication.class, args);
    }
}
```

Các annotation validation trong ví dụ yêu cầu dependency Bean Validation phù hợp. Giới hạn `temperature` trong khoảng trên chỉ minh họa cho nhiều provider; giá trị hợp lệ và ý nghĩa của tham số phải theo adapter/model cụ thể. Nếu mỗi provider có miền giá trị khác nhau, hãy kiểm tra ở lớp cấu hình provider thay vì áp đặt một giả định chung sai lệch.

Ưu điểm của cách tổ chức này:

- Có một nơi tập trung để xem các tham số vận hành AI của ứng dụng.
- Có thể kiểm tra cấu hình ngay khi khởi động.
- Có thể inject một đối tượng bất biến vào adapter.
- Dễ viết test cho giá trị mặc định và các trường hợp cấu hình không hợp lệ.
- Hạn chế việc lớp nghiệp vụ biết tên biến môi trường hoặc property key.

Không đưa quy tắc domain vào `AiRuntimeProperties`. Ví dụ, danh sách loại tài liệu được phép tóm tắt hoặc điều kiện người dùng đủ quyền thuộc chính sách nghiệp vụ. Việc gom mọi thứ có chữ “AI” vào một properties class sẽ làm ranh giới mờ đi.

## 5. Đặt `ChatClient` và `ChatModel` trong adapter

Spring AI cung cấp `ChatModel` để làm việc với model và `ChatClient` để xây dựng lời gọi thuận tiện. Các abstraction này phù hợp ở tầng tích hợp. Nếu controller hoặc domain service trực tiếp phụ thuộc vào `ChatClient`, việc đổi cách gọi model có thể lan sang nhiều lớp.

### Định nghĩa port ở tầng ứng dụng

Ví dụ một interface nhỏ:

```java
public interface DocumentSummaryPort {
    String summarize(SummaryRequest request);
}
```

`SummaryRequest` có thể chứa nội dung đã được use case kiểm tra, ngôn ngữ đích và giới hạn số ý theo yêu cầu sản phẩm. Nó không nên chứa `Prompt`, `ChatOptions`, `ChatResponse` hoặc kiểu dữ liệu riêng của một provider.

Use case sử dụng port:

```java
@Service
public class SummarizeDocumentUseCase {
    private final DocumentRepository documents;
    private final DocumentSummaryPort summaryPort;

    public SummarizeDocumentUseCase(
            DocumentRepository documents,
            DocumentSummaryPort summaryPort) {
        this.documents = documents;
        this.summaryPort = summaryPort;
    }

    public Summary execute(DocumentId id, UserId userId) {
        Document document = documents.getRequired(id);
        document.requireReadableBy(userId);
        document.requireSummarizable();

        String content = summaryPort.summarize(
            new SummaryRequest(document.text(), "vi", 5)
        );

        return Summary.fromGeneratedContent(document.id(), content);
    }
}
```

Các phương thức domain trong ví dụ biểu diễn quy tắc của ứng dụng. Điểm quan trọng là use case thực hiện kiểm tra trước khi gọi AI và chuyển đầu ra qua bước tạo đối tượng nghiệp vụ có xác thực. Nội dung LLM sinh ra vẫn là dữ liệu bên ngoài, cần được kiểm tra theo hợp đồng của `Summary`.

### Adapter triển khai bằng Spring AI

Adapter ánh xạ port sang `ChatClient`:

```java
@Component
public class SpringAiDocumentSummaryAdapter
        implements DocumentSummaryPort {

    private static final String SYSTEM_PROMPT = """
        Bạn là trợ lý tóm tắt tài liệu.
        Chỉ sử dụng dữ kiện trong nội dung được cung cấp.
        Nếu tài liệu không nêu một dữ kiện, không tự suy đoán.
        """;

    private static final String USER_PROMPT = """
        Tóm tắt tài liệu bằng ngôn ngữ {language}.
        Trình bày tối đa {maxBullets} ý và giữ lại các mốc quan trọng.

        Nội dung tài liệu:
        {source}
        """;

    private final ChatClient chatClient;
    private final AiRuntimeProperties runtime;

    public SpringAiDocumentSummaryAdapter(
            ChatClient chatClient,
            AiRuntimeProperties runtime) {
        this.chatClient = chatClient;
        this.runtime = runtime;
    }

    @Override
    public String summarize(SummaryRequest request) {
        ChatOptions options = ChatOptions.builder()
            .model(runtime.model())
            .temperature(runtime.temperature())
            .maxTokens(runtime.maxOutputTokens())
            .build();

        return chatClient.prompt()
            .system(SYSTEM_PROMPT)
            .user(user -> user.text(USER_PROMPT)
                .param("language", request.language())
                .param("maxBullets", request.maxBullets())
                .param("source", request.source()))
            .options(options)
            .call()
            .content();
    }
}
```

Đây là ví dụ minh họa cho Spring AI có `ChatOptions` hỗ trợ các tùy chọn tương ứng. Tên phương thức hoặc cách đặt giới hạn token có thể thay đổi theo phiên bản Spring AI và provider. Nếu adapter không hỗ trợ một tùy chọn, cần dùng option riêng của provider hoặc cấu hình ở tầng HTTP/provider tương ứng.

Trong thiết kế này, các tham số model, temperature và giới hạn đầu ra đến từ cấu hình runtime. Nội dung prompt mô tả cách ứng dụng muốn thực hiện tác vụ tóm tắt và được quản lý cùng mã nguồn như một phần chính sách sản phẩm. Việc thay đổi prompt cần được review và kiểm thử như thay đổi hành vi ứng dụng; không nên để một giá trị môi trường tùy ý âm thầm thay thế chỉ dẫn nghiệp vụ.

### Cấu hình bean `ChatClient`

Nếu Spring AI starter tự cấu hình `ChatModel`, có thể inject builder do Spring Boot cung cấp và tạo `ChatClient` dùng trong adapter:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Khi ứng dụng chỉ có một `ChatModel` được cấu hình, builder có thể sử dụng model đó. Khi có nhiều provider hoặc nhiều model, phải xác định rõ bean nào được dùng bằng cấu hình có điều kiện, `@Qualifier` hoặc bean `@Primary` phù hợp. Đừng dựa vào thứ tự khởi tạo bean để chọn model.

## 6. Chọn provider mà không sửa nghiệp vụ

### Một provider cho mỗi deployment

Với ứng dụng chỉ dùng một provider trong mỗi môi trường, cách đơn giản là dùng starter tương ứng và cấu hình property theo profile hoặc môi trường triển khai. Use case vẫn gọi `DocumentSummaryPort`; Spring inject adapter được kích hoạt cho deployment đó.

Ví dụ, profile `local` có thể cấu hình một model cục bộ, còn `prod` dùng provider được tổ chức phê duyệt. Phần thay đổi nằm ở cấu hình và wiring. Controller, use case và domain model tiếp tục làm việc qua cùng interface.

### Nhiều provider trong cùng một ứng dụng

Nếu một tiến trình cần nhiều provider, hãy khai báo rõ mục đích của từng bean. Có thể dùng `@Qualifier` để chọn `ChatModel` phù hợp hoặc tạo adapter riêng cho từng tác vụ. Nếu muốn chọn theo property, dùng `@ConditionalOnProperty` hoặc cơ chế cấu hình có điều kiện tương đương để chỉ tạo adapter phù hợp.

Ví dụ cấu trúc:

```text
DocumentSummaryPort
  ├── OpenAiDocumentSummaryAdapter
  └── LocalDocumentSummaryAdapter

AiProviderConfiguration
  ├── openaiChatModel
  └── localChatModel
```

Không nên để use case có câu lệnh kiểu `if (provider.equals("openai"))` hoặc tự khởi tạo client theo tên provider. Việc lựa chọn adapter thuộc composition root/cấu hình hạ tầng. Nếu một tác vụ cần model khác tác vụ khác, có thể định nghĩa port riêng theo khả năng nghiệp vụ, ví dụ `DocumentSummaryPort` và `EmbeddingIndexPort`, rồi nối từng port với adapter phù hợp.

### Chuyển provider cần đánh giá hành vi

Hai provider có thể khác nhau về context window, cách tính token, giới hạn output, hỗ trợ tool, định dạng structured output, streaming, media, finish reason và metadata usage. Đổi property model không bảo đảm mọi hành vi còn nguyên vẹn.

Trước khi chuyển provider, hãy kiểm tra:

- API và tính năng cần dùng có được hỗ trợ không.
- Prompt có cần điều chỉnh vì khác biệt tokenizer hoặc cách diễn giải không.
- Giới hạn token, timeout, rate limit và chi phí có phù hợp không.
- Structured output và tool calling có đáp ứng hợp đồng của ứng dụng không.
- Log, metric và lỗi trả về có đủ thông tin để vận hành không.
- Bộ integration test có xác nhận được hành vi quan trọng không.

Fallback sang provider thứ hai nên có chính sách rõ ràng: loại lỗi nào được phép fallback, request nào được retry, có nguy cơ gửi dữ liệu nhạy cảm sang hệ thống khác hay không và kết quả của hai provider có tương đương cho tác vụ đó không. Không tự động gửi lại mọi lỗi sang provider khác mà không xem xét quyền riêng tư, chi phí và tính nhất quán.

## 7. Phân biệt prompt, tham số model và quy tắc domain

Ba loại quyết định này thường bị trộn lẫn:

| Loại | Ví dụ | Nơi quản lý phù hợp |
|---|---|---|
| Prompt/policy của tác vụ | “Tóm tắt bằng tiếng Việt, giữ mốc thời gian” | Template hoặc prompt resource được version cùng ứng dụng |
| Tham số sinh nội dung | Temperature, model, output token limit | Cấu hình runtime hoặc `ChatOptions` do adapter tạo |
| Quy tắc domain | Người dùng có quyền đọc tài liệu hay không | Domain service/use case và kiểm soát truy cập |

Prompt có thể chứa yêu cầu nghiệp vụ về cách trình bày kết quả, nhưng không thay thế logic domain có thể xác định bằng chương trình. Ví dụ, prompt có thể yêu cầu model phân loại mức độ ưu tiên, nhưng ứng dụng vẫn phải kiểm tra quyền, giới hạn và quy tắc phê duyệt trước khi thực hiện hành động dựa trên phân loại đó.

Nếu prompt cần thay đổi theo phiên bản, hãy quản lý nó như một tài sản có version. Có thể lưu trong resource file, gắn mã phiên bản vào metadata hoặc dùng hệ thống prompt registry có kiểm soát. Nên ghi nhận prompt version cùng model và provider trong telemetry để có thể phân tích thay đổi chất lượng.

Tránh đặt toàn bộ prompt dài trong biến môi trường. Environment variable phù hợp cho cấu hình triển khai và bí mật; prompt là hành vi sản phẩm cần review, diff, test và rollback có kiểm soát. Một số tổ chức có thể chọn prompt registry ngoài repository, nhưng khi đó vẫn cần quyền chỉnh sửa, versioning, phê duyệt và khả năng tái tạo request.

## 8. Timeout, retry và xử lý lỗi ở đúng tầng

Timeout kết nối, timeout đọc, connection pool và retry của HTTP client là cấu hình kỹ thuật. Chúng nên được đặt ở provider adapter hoặc client transport. Chính sách nghiệp vụ khi AI không sẵn sàng thuộc use case: có cho phép người dùng thử lại, có thể dùng dữ liệu đã lưu hay phải dừng quy trình.

Không phải lỗi nào cũng nên retry:

- Lỗi tạm thời như một số lỗi mạng hoặc rate limit có thể retry theo backoff và giới hạn số lần.
- Lỗi xác thực hoặc cấu hình sai cần được báo rõ và xử lý cấu hình; retry liên tục không giúp ích.
- Lỗi vượt giới hạn ngữ cảnh cần rút gọn prompt hoặc chia tác vụ trước khi thử lại.
- Lỗi nội dung/đầu ra không hợp lệ cần xác thực và có thể yêu cầu sinh lại theo chính sách giới hạn.
- Lỗi nghiệp vụ như người dùng không có quyền phải dừng, không chuyển thành retry model.

Đặt retry ở một tầng có chủ đích để tránh nhân số lần gọi. Nếu HTTP client retry, adapter retry và use case cũng retry, một request có thể tạo ra nhiều lần gọi ngoài dự kiến. Hãy xác định ngân sách retry tổng thể, timeout tổng và cách truyền correlation ID qua các lần gọi.

## 9. Bảo mật và quyền riêng tư

Tách cấu hình khỏi nghiệp vụ cũng giúp kiểm soát dữ liệu đi ra ngoài. Provider, endpoint và chính sách truyền dữ liệu phải được quản lý ở tầng hạ tầng; quyền xử lý dữ liệu phải được kiểm tra trong ứng dụng.

Các nguyên tắc quan trọng:

- Chỉ gửi phần dữ liệu cần thiết cho tác vụ; loại bỏ trường nhạy cảm không cần thiết trước khi tạo prompt.
- Kiểm tra quyền của người dùng trước khi truy xuất tài liệu và trước khi trả kết quả.
- Quản lý API key bằng secret manager hoặc cơ chế tương đương; xoay vòng và thu hồi khi cần.
- Không ghi prompt đầy đủ, token bí mật hoặc dữ liệu cá nhân vào log mặc định.
- Coi nội dung người dùng và tài liệu truy xuất là dữ liệu không đáng tin cậy; giữ ranh giới với system prompt.
- Xác thực output và tool arguments ở phía server; không thực thi chỉ vì model đề xuất.
- Nếu có fallback provider, đánh giá nơi dữ liệu sẽ được gửi và điều kiện xử lý của provider đó.

Một cấu hình `provider=trusted` không tự tạo ra bảo đảm bảo mật. Ứng dụng vẫn phải thực thi quyền truy cập, lọc dữ liệu và xác thực đầu ra bằng logic riêng.

## 10. Kiểm thử hai phần độc lập

Tách interface giúp kiểm thử nghiệp vụ mà không cần gọi model thật. Điều này đặc biệt hữu ích vì kết quả LLM có tính không tất định: cùng một prompt có thể tạo cách diễn đạt hoặc độ dài khác nhau.

### Unit test cho use case

Trong unit test, thay `DocumentSummaryPort` bằng fake hoặc mock. Kiểm tra use case có xác thực quyền, kiểm tra trạng thái và gọi port với dữ liệu đã được chuẩn bị đúng hay không. Kết quả fake nên cố định để kiểm tra quy tắc nghiệp vụ, không phụ thuộc provider.

Ví dụ ý tưởng:

```java
class FakeDocumentSummaryPort implements DocumentSummaryPort {
    private SummaryRequest lastRequest;

    @Override
    public String summarize(SummaryRequest request) {
        this.lastRequest = request;
        return "Tóm tắt mẫu";
    }

    SummaryRequest lastRequest() {
        return lastRequest;
    }
}
```

Các ca kiểm thử có thể xác nhận:

- Người không có quyền không thể gọi AI để xử lý tài liệu.
- Tài liệu không ở trạng thái phù hợp bị từ chối trước khi gọi port.
- Use case gửi đúng nội dung và ngôn ngữ yêu cầu.
- Đầu ra được kiểm tra trước khi lưu hoặc trả cho người dùng.
- Lỗi từ port được chuyển thành trạng thái nghiệp vụ có thể xử lý.

### Kiểm thử adapter

Adapter test kiểm tra cách chuyển `SummaryRequest` thành prompt, gắn options và ánh xạ response. Có thể mock `ChatModel` hoặc thành phần Spring AI phù hợp với cấu trúc adapter. Kiểm tra các tham số kỹ thuật được áp dụng và response rỗng/lỗi được xử lý đúng.

### Integration test với provider

Integration test xác nhận cấu hình thật, model, authentication, streaming hoặc structured output khi cần. Nên chạy có kiểm soát, giới hạn chi phí và tránh đưa dữ liệu production nhạy cảm vào môi trường test. Không nên so sánh toàn bộ văn bản sinh ra với một chuỗi cố định; thay vào đó kiểm tra schema, điều kiện bắt buộc, độ dài, trạng thái hoàn tất và các thuộc tính đầu ra quan trọng.

### Kiểm thử cấu hình

Kiểm tra ứng dụng khởi động với cấu hình hợp lệ, thất bại rõ ràng khi thiếu property bắt buộc, và chọn đúng adapter khi đổi profile hoặc provider property. Nếu có nhiều `ChatModel`, cần kiểm thử rõ bean nào được inject vào adapter nào.

## 11. Quan sát và vận hành

Để vận hành tính năng AI, nên ghi nhận provider, model, phiên bản prompt, thời gian xử lý, token usage nếu provider cung cấp, trạng thái hoàn tất, loại lỗi và số lần retry. Các chỉ số này giúp phân biệt lỗi cấu hình, lỗi mạng, vượt giới hạn model và lỗi nghiệp vụ.

Không đưa API key, prompt đầy đủ hoặc dữ liệu người dùng nhạy cảm vào log chỉ để phục vụ quan sát. Có thể log mã request, mã phiên bản prompt, kích thước đầu vào, số lượng tài liệu tham chiếu và usage metadata đã được lọc. Tránh dùng user ID hoặc giá trị có độ biến thiên cao làm nhãn metric.

Khi đổi model hoặc provider, so sánh chất lượng kết quả, độ trễ, chi phí và tỷ lệ lỗi trên cùng một bộ dữ liệu đánh giá đã được phép sử dụng. Một model nhanh hơn có thể không phù hợp nếu làm giảm chất lượng ở một quy trình nghiệp vụ quan trọng. Hãy triển khai thay đổi cấu hình theo từng giai đoạn, có khả năng rollback và có tiêu chí dừng rõ ràng.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách điều chỉnh |
|---|---|---|
| Gọi `ChatClient` trực tiếp từ controller | Controller phụ thuộc framework và provider | Chuyển lời gọi vào adapter sau một port của ứng dụng |
| Hard-code model và API key trong Java | Khó đổi môi trường, dễ lộ bí mật | Dùng property và secret injection |
| Đưa quy tắc quyền vào prompt | Model có thể diễn giải sai hoặc bỏ qua | Kiểm tra quyền bằng backend trước khi gọi AI |
| Dùng environment variable để thay prompt không kiểm soát | Hành vi sản phẩm khó review và tái tạo | Version prompt như tài sản ứng dụng |
| Có nhiều `ChatModel` nhưng không dùng qualifier | Bean được inject có thể không rõ ràng | Dùng điều kiện, qualifier hoặc primary rõ ràng |
| Retry ở nhiều tầng | Gọi model nhiều lần, tăng chi phí và độ trễ | Xác định một chính sách retry tổng thể |
| Test nghiệp vụ bằng model thật | Test chậm, tốn phí và không ổn định | Fake port cho unit test; dành integration test cho adapter |
| Đổi provider chỉ bằng sửa tên model | Có thể khác giới hạn, option và hành vi | Chạy bộ kiểm thử tương thích và đánh giá chất lượng |

## 13. Quy trình triển khai một tính năng AI có ranh giới rõ ràng

Khi xây dựng một tính năng Spring AI mới, có thể thực hiện theo thứ tự sau:

1. Viết rõ mục tiêu và hợp đồng nghiệp vụ của tính năng: đầu vào, đầu ra, quyền và điều kiện từ chối.
2. Xác định phần nào phải được xử lý bằng logic domain và phần nào phù hợp để mô hình hỗ trợ.
3. Định nghĩa port ở tầng ứng dụng bằng kiểu dữ liệu của ứng dụng, không dùng kiểu Spring AI.
4. Tạo adapter triển khai port bằng `ChatClient` hoặc `ChatModel`.
5. Đưa provider, model, endpoint, credential, timeout và giới hạn vận hành vào cấu hình phù hợp.
6. Quản lý prompt như chính sách/tài sản của ứng dụng, có version và kiểm thử.
7. Kiểm tra cấu hình lúc khởi động và chọn bean một cách tường minh.
8. Viết unit test cho use case bằng fake port, adapter test cho ánh xạ request/response và integration test cho provider.
9. Bổ sung telemetry đã lọc dữ liệu nhạy cảm, theo dõi usage, lỗi và độ trễ.
10. Đánh giá thay đổi model/provider bằng bộ dữ liệu thử nghiệm trước khi rollout.

## Kết luận

Tách cấu hình kỹ thuật khỏi nghiệp vụ giúp ứng dụng Spring Boot dùng Spring AI dễ thay đổi, kiểm thử và vận hành hơn. Cấu hình kỹ thuật quyết định cách kết nối và giới hạn hoạt động của model; nghiệp vụ quyết định khi nào được gọi AI, dữ liệu nào được phép gửi và kết quả nào được chấp nhận.

Hãy để use case phụ thuộc vào port của ứng dụng, để adapter triển khai port bằng `ChatClient` hoặc `ChatModel`, và để Spring Boot cung cấp cấu hình provider qua dependency injection. Prompt được quản lý như chính sách sản phẩm có version; quyền truy cập và quy tắc domain vẫn được xác thực trong ứng dụng. Với ranh giới này, có thể thay provider hoặc model mà không làm lan thay đổi kỹ thuật vào logic nghiệp vụ.
