# Nhà cung cấp

## Đặc điểm cấu hình khi tích hợp Anthropic, Gemini hoặc Azure OpenAI

Spring AI cung cấp các abstraction chung như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`, nhưng mỗi nhà cung cấp có cách xác thực, địa chỉ kết nối, định danh model và tập tùy chọn riêng. Khi chuyển từ Anthropic sang Gemini hoặc Azure OpenAI, phần lớn luồng nghiệp vụ có thể tiếp tục dùng `ChatClient`; phần cần xem xét kỹ là starter, cấu hình kết nối và các tính năng đặc thù của model.

Ba tích hợp trong bài có các điểm khác biệt quan trọng:

| Nhà cung cấp | Cách xác thực thường gặp | Định danh cần cấu hình | Điểm cần chú ý |
| --- | --- | --- | --- |
| Anthropic Claude | API key của Anthropic | Model ID Claude | Giới hạn token đầu ra, tùy chọn thinking, prompt caching và hỗ trợ media phụ thuộc model |
| Google Gemini | Gemini Developer API key hoặc Google Cloud credentials qua Vertex AI | Model ID Gemini, và project/location khi dùng Vertex AI | Hai chế độ kết nối có cách xác thực và phạm vi tính năng khác nhau; model có thể hỗ trợ đa phương thức |
| Azure OpenAI / Microsoft Foundry | Azure API key hoặc Microsoft Entra ID | Deployment name và endpoint của resource | Deployment name có thể khác model được triển khai; cách tích hợp Spring AI thay đổi giữa nhánh 1.x và 2.x |

```mermaid
flowchart TD
    A[Ứng dụng Spring Boot] --> B[Chọn provider và release Spring AI]
    B --> C{Nhà cung cấp?}
    C -->|Anthropic| D[API key + Claude model ID]
    C -->|Gemini| E[Developer API key hoặc Vertex AI credentials]
    C -->|Azure OpenAI| F[Azure endpoint + deployment + API key hoặc Entra]
    D --> G[Provider starter và auto-configuration]
    E --> G
    F --> H{Spring AI version?}
    H -->|1.x| I[Azure OpenAI starter riêng]
    H -->|2.0.0-M5 trở lên| J[OpenAI module với Microsoft Foundry]
    I --> G
    J --> G
    G --> K[ChatModel]
    K --> L[ChatClient]
    L --> M[Prompt và tùy chọn theo tác vụ]
    M --> N[Provider API]
    N --> O[ChatResponse]
```

### 1. Xác định phiên bản Spring AI trước khi cấu hình

Tên starter, property prefix và cấu trúc tùy chọn đã thay đổi qua các release train. Một cấu hình đúng với Spring AI 1.0 có thể không còn đúng với Spring AI 2.x. Vì vậy, trước khi copy dependency hoặc `application.yml`, hãy kiểm tra tài liệu của đúng phiên bản đang dùng.

Các ví dụ trong bài phân biệt hai thế hệ cấu hình:

- **Spring AI 2.1.x:** dùng starter hiện hành và các property đã được làm phẳng theo tài liệu của nhánh 2.x.
- **Spring AI 1.x:** chỉ dùng ví dụ legacy khi duy trì ứng dụng ở nhánh 1.x, đặc biệt với Azure OpenAI.

Spring AI cung cấp BOM để đồng bộ phiên bản các artifact. Import BOM của release train đã chọn rồi khai báo starter mà không gắn một version riêng lẻ cho từng starter. Không trộn starter của các release train khác nhau.

| Provider trong Spring AI 2.1.x | Starter Maven |
| --- | --- |
| Anthropic | `org.springframework.ai:spring-ai-starter-model-anthropic` |
| Google GenAI (Gemini) | `org.springframework.ai:spring-ai-starter-model-google-genai` |
| OpenAI module dùng cho Azure / Microsoft Foundry | `org.springframework.ai:spring-ai-starter-model-openai` |

Từ Spring AI `2.0.0-M5`, module `spring-ai-azure-openai` và starter `spring-ai-starter-model-azure-openai` đã bị loại bỏ. Ứng dụng dùng Azure OpenAI hoặc Microsoft Foundry cần chuyển sang OpenAI module. Các dự án Spring AI 1.x vẫn có thể gặp starter Azure riêng trong tài liệu của đúng release đó.

### 2. Tích hợp Anthropic Claude

Spring AI tích hợp Claude qua Anthropic Java SDK. Ứng dụng cần một API key được tạo trong Anthropic Console. Với Spring AI 2.1.x, starter là `spring-ai-starter-model-anthropic` và nhóm property kết nối bắt đầu bằng `spring.ai.anthropic`.

Ví dụ `application-anthropic.yml`:

```yaml
spring:
  ai:
    anthropic:
      api-key: ${ANTHROPIC_API_KEY}
      timeout: 60s
      max-retries: 2
      chat:
        model: claude-sonnet-4-6
        max-tokens: 4096
```

Đặt `ANTHROPIC_API_KEY` trong môi trường chạy hoặc secret store. Không commit API key vào repository. `model` là tên model Claude được Anthropic hỗ trợ; nó không phải deployment name do ứng dụng tự tạo. Kiểm tra danh sách model và quyền truy cập của tài khoản trước khi triển khai.

Các cấu hình Anthropic đáng chú ý:

| Property | Vai trò |
| --- | --- |
| `spring.ai.anthropic.api-key` | API key dùng xác thực với Anthropic |
| `spring.ai.anthropic.base-url` | Base URL khi cần endpoint tương thích hoặc gateway riêng |
| `spring.ai.anthropic.timeout` | Timeout mặc định của HTTP client được tạo lúc khởi động |
| `spring.ai.anthropic.max-retries` | Số lần retry tối đa ở client |
| `spring.ai.anthropic.chat.model` | Claude model ID |
| `spring.ai.anthropic.chat.max-tokens` | Giới hạn token đầu ra |
| `spring.ai.anthropic.chat.inference-geo` | Khu vực xử lý được hỗ trợ như `us` hoặc `eu`, nếu cần kiểm soát nơi xử lý dữ liệu |
| `spring.ai.anthropic.chat.cache-options.*` | Cấu hình prompt caching theo khả năng của Anthropic |

Một điểm khác biệt cần nhớ ở Spring AI 2.1.x là các tùy chọn `temperature`, `top-p` và `top-k` của Anthropic đã bị deprecated và bị bỏ qua. Không nên copy các property này từ ví dụ cũ; nếu chúng còn trong cấu hình, SDK có thể ghi cảnh báo và không áp dụng giá trị.

Claude có thể hỗ trợ extended thinking, prompt caching, tool calling, ảnh và PDF tùy model/API. Structured output theo JSON Schema trong tích hợp hiện hành yêu cầu model hỗ trợ tính năng đó, tài liệu Spring AI nêu Claude Sonnet 4.6 hoặc mới hơn; schema object cần khai báo `additionalProperties: false`. Kiểm tra điều kiện của model trước khi bật tính năng thay vì cho rằng mọi Claude model đều có cùng khả năng.

Ví dụ sử dụng API chung sau khi Spring Boot đã tạo `ChatClient.Builder`:

```java
@Service
public class ClaudeAssistant {

    private final ChatClient chatClient;

    public ClaudeAssistant(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Bạn là trợ lý kỹ thuật. Trả lời rõ ràng bằng tiếng Việt.")
            .user(question)
            .call()
            .content();
    }
}
```

Đoạn service dùng abstraction chung. Model Claude cụ thể được chọn qua starter và cấu hình Spring Boot. Nếu ứng dụng cần nhiều provider cùng lúc, hãy tạo model/client riêng có tên rõ ràng và inject đúng bean thay vì giả định một `ChatClient.Builder` mặc định sẽ tự chọn model mong muốn.

### 3. Tích hợp Google Gemini qua Google GenAI

Spring AI hiện hành tích hợp Gemini qua Google GenAI. Tích hợp này hỗ trợ hai cách kết nối:

- **Gemini Developer API:** dùng API key từ Google AI Studio; phù hợp cho phát triển nhanh và thử nghiệm.
- **Vertex AI:** dùng Google Cloud project, location và Google Cloud credentials; phù hợp khi ứng dụng chạy trong môi trường Google Cloud hoặc cần tích hợp với hạ tầng IAM của tổ chức.

Hai chế độ dùng cùng starter `spring-ai-starter-model-google-genai`, nhưng không dùng chung cách xác thực. Khi cung cấp `spring.ai.google.genai.api-key`, client sử dụng Gemini Developer API. Khi dùng Vertex AI, cấu hình `project-id`, `location` và credentials.

Ví dụ cấu hình Gemini Developer API trong `application-gemini.yml`:

```yaml
spring:
  ai:
    google:
      genai:
        api-key: ${GEMINI_API_KEY}
        chat:
          model: gemini-2.5-flash
          temperature: 0.5
          max-output-tokens: 2048
```

Ví dụ cấu hình Vertex AI:

```yaml
spring:
  ai:
    google:
      genai:
        project-id: ${GOOGLE_CLOUD_PROJECT}
        location: ${GOOGLE_CLOUD_LOCATION}
        chat:
          model: gemini-2.5-flash
          temperature: 0.5
          max-output-tokens: 2048
```

Trong môi trường phát triển, có thể đăng nhập Google Cloud và thiết lập Application Default Credentials bằng `gcloud auth application-default login`. Khi triển khai, ưu tiên workload identity hoặc cơ chế credentials của môi trường chạy; tránh phân phối file service-account key nếu nền tảng có cách xác thực không cần key. `location` phải là khu vực mà model và tính năng đang chọn được hỗ trợ.

Các property Gemini thường dùng:

| Property | Vai trò |
| --- | --- |
| `spring.ai.google.genai.api-key` | API key cho Gemini Developer API |
| `spring.ai.google.genai.project-id` | Google Cloud project khi dùng Vertex AI |
| `spring.ai.google.genai.location` | Google Cloud region/location cho Vertex AI |
| `spring.ai.google.genai.credentials-uri` | URI tới credentials khi cần chỉ định rõ nguồn credentials |
| `spring.ai.google.genai.chat.model` | Gemini model ID |
| `spring.ai.google.genai.chat.temperature` | Mức biến thiên đầu ra; phạm vi được tài liệu hiện hành mô tả là 0.0 đến 1.0 |
| `spring.ai.google.genai.chat.top-k` / `top-p` | Tham số sampling được model hỗ trợ |
| `spring.ai.google.genai.chat.max-output-tokens` | Giới hạn token đầu ra |
| `spring.ai.google.genai.chat.response-mime-type` | Định dạng MIME đầu ra, ví dụ `text/plain` hoặc `application/json` |
| `spring.ai.google.genai.chat.safety-settings` | Ngưỡng và danh mục bộ lọc an toàn của Google GenAI |

Gemini được thiết kế cho các tác vụ đa phương thức. Tùy model và API, prompt có thể chứa văn bản, hình ảnh, âm thanh, video hoặc PDF. Hãy kiểm tra định dạng media, giới hạn kích thước, model ID và region hỗ trợ trước khi gửi dữ liệu.

Gemini cũng có các tùy chọn riêng như `thinking-budget` hoặc `thinking-level`. Đây là hai cách cấu hình theo các thế hệ model khác nhau và không được kết hợp tùy ý trong cùng request. Ví dụ, tài liệu hiện hành phân biệt thinking budget cho một số model Gemini 2.5 và thinking level cho các model Gemini 3.x. Luôn đối chiếu model ID đang sử dụng trước khi thiết lập.

Google Search grounding là công cụ phía máy chủ có thể bật qua `google-search-retrieval`. Tài liệu Spring AI hiện hành nêu tính năng quan sát server-side tool invocation chỉ hỗ trợ với Gemini Developer API, không hỗ trợ Vertex AI. Không nên nhầm tính năng này với tool callback do ứng dụng Java đăng ký và thực thi.

### 4. Tích hợp Azure OpenAI và Microsoft Foundry

Azure OpenAI sử dụng endpoint của resource Azure và một deployment đã được tạo trong Azure AI Foundry/Azure Portal. Cần phân biệt hai tên:

- **Model name:** model nền được chọn khi tạo deployment, ví dụ một model thuộc họ GPT.
- **Deployment name:** tên deployment mà ứng dụng dùng khi gửi request. Tên này do người quản trị resource đặt và có thể khác model name.

Nếu cấu hình nhầm model name vào vị trí cần deployment name, request có thể nhận lỗi không tìm thấy deployment dù model đã được triển khai.

#### Cấu hình cho Spring AI 1.x

Ở nhánh Spring AI 1.x có starter Azure OpenAI riêng. Ví dụ với cấu hình API key:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-azure-openai</artifactId>
</dependency>
```

```yaml
spring:
  ai:
    azure:
      openai:
        api-key: ${AZURE_OPENAI_API_KEY}
        endpoint: ${AZURE_OPENAI_ENDPOINT}
        chat:
          options:
            deployment-name: ${AZURE_OPENAI_DEPLOYMENT}
```

`endpoint` là endpoint của resource Azure, còn `deployment-name` là tên deployment đã tạo. Các property trong ví dụ thuộc cách cấu hình của starter Azure OpenAI 1.x; không dùng nguyên prefix này cho Spring AI 2.x.

Spring AI 1.x cũng hỗ trợ Microsoft Entra ID ở các cấu hình tương ứng. Với cơ chế xác thực không dùng key, cung cấp endpoint và để Azure credential chain lấy token theo môi trường đã cấu hình. Kiểm tra hướng dẫn của đúng minor release và Azure Identity version vì cách tự động tạo credential có thể khác giữa các phiên bản.

#### Cấu hình cho Spring AI 2.0.2 trở lên

Từ Spring AI `2.0.0-M5`, module Azure OpenAI riêng được gộp vào OpenAI module. Với Spring AI 2.x, dùng starter OpenAI:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Ví dụ tạo model Microsoft Foundry bằng API key với `OpenAiChatOptions`:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.openai.OpenAiChatModel;
import org.springframework.ai.openai.OpenAiChatOptions;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class FoundryConfiguration {

    @Bean
    ChatModel foundryChatModel(
            @Value("${AZURE_OPENAI_ENDPOINT}") String endpoint,
            @Value("${AZURE_OPENAI_DEPLOYMENT}") String deployment,
            @Value("${AZURE_OPENAI_API_KEY}") String apiKey) {

        OpenAiChatOptions options = OpenAiChatOptions.builder()
            .baseUrl(endpoint)
            .apiKey(apiKey)
            .deploymentName(deployment)
            .microsoftFoundry(true)
            .build();

        return OpenAiChatModel.builder()
            .options(options)
            .build();
    }
}
```

Các kiểu `OpenAiChatModel` và `OpenAiChatOptions` thuộc package `org.springframework.ai.openai`. Đoạn cấu hình minh họa cách đặt endpoint, API key, deployment name và bật chế độ Microsoft Foundry theo API của Spring AI 2.x. Khi dùng Spring Boot auto-configuration thay cho bean tự tạo, đối chiếu property được hỗ trợ trong đúng minor release.

Có thể dùng Microsoft Entra ID thay API key. Từ Spring AI 2.0.2, `AzureOpenAiCredentials` chuyển Azure `TokenCredential` thành credential mà OpenAI Java SDK sử dụng:

```java
import com.azure.core.credential.TokenCredential;
import com.azure.identity.DefaultAzureCredentialBuilder;
import org.springframework.ai.openai.setup.AzureOpenAiCredentials;

@Configuration
public class FoundryIdentityConfiguration {

    @Bean
    TokenCredential azureTokenCredential() {
        return new DefaultAzureCredentialBuilder().build();
    }

    @Bean
    ChatModel foundryChatModel(
            @Value("${AZURE_OPENAI_ENDPOINT}") String endpoint,
            @Value("${AZURE_OPENAI_DEPLOYMENT}") String deployment,
            TokenCredential azureTokenCredential) {

        OpenAiChatOptions options = OpenAiChatOptions.builder()
            .baseUrl(endpoint)
            .deploymentName(deployment)
            .microsoftFoundry(true)
            .credential(AzureOpenAiCredentials.from(azureTokenCredential))
            .build();

        return OpenAiChatModel.builder()
            .options(options)
            .build();
    }
}
```

Với cách này, thêm dependency `com.azure:azure-identity` được BOM hoặc dependency management của dự án quản lý. Trong môi trường local, `DefaultAzureCredential` có thể dùng phiên đăng nhập Azure CLI; khi chạy trên Azure, nên dùng managed identity và cấp role tối thiểu cần thiết cho resource. Không cấu hình đồng thời API key và credential Entra nếu không có mục đích rõ ràng.

Các điểm cần kiểm tra riêng với Azure:

- Endpoint phải thuộc đúng resource và đúng cloud environment.
- Deployment name phải khớp chính xác tên deployment trong Azure.
- Model, API version, khu vực và quota phải được Azure resource hỗ trợ.
- Tài khoản hoặc managed identity phải có quyền gọi deployment.
- Nếu dùng Entra ID, kiểm tra role assignment, tenant và token audience theo hướng dẫn Azure.
- Nếu nâng từ Spring AI 1.x lên 2.x, thay starter, model class và property prefix theo hướng dẫn migration; không chỉ đổi version BOM.

### 5. Dùng ChatClient và tùy chọn theo từng provider

Sau khi cấu hình provider, application service có thể tiếp tục sử dụng `ChatClient` cho luồng chat thông thường:

```java
String answer = chatClient.prompt()
    .system("Trả lời bằng tiếng Việt, nêu rõ giới hạn nếu thiếu dữ liệu.")
    .user(question)
    .call()
    .content();
```

Khi cần tính năng riêng, dùng options class tương ứng như `AnthropicChatOptions`, `GoogleGenAiChatOptions` hoặc `OpenAiChatOptions`. Các options này không hoàn toàn thay thế lẫn nhau. Ví dụ `thinking-budget` của Gemini không phải thuộc tính chung cho Anthropic hoặc Azure; `inference-geo` của Anthropic cũng không có ý nghĩa đối với Gemini.

Với các phiên bản Spring AI mới, `ChatClient` nhận builder options để ghi đè một phần cấu hình mặc định theo request. Ví dụ với Gemini:

```java
String answer = chatClient.prompt()
    .user(question)
    .options(GoogleGenAiChatOptions.builder()
        .temperature(0.3)
        .maxOutputTokens(1200))
    .call()
    .content();
```

Tên method và cách dùng builder có thể thay đổi theo release. Khi gọi trực tiếp `ChatModel.call(Prompt)`, hãy cung cấp options hoàn chỉnh đúng kiểu provider nếu prompt có options; không giả định model sẽ tự merge từng trường với mặc định như cách `ChatClient` thực hiện.

Nếu ứng dụng cần chạy nhiều provider trong cùng một process, tạo từng `ChatModel` và `ChatClient` có định danh riêng, rồi inject qua `@Qualifier`. Cấu hình profile là cách đơn giản khi mỗi môi trường chỉ cần một provider. Với nhiều provider đồng thời, tránh phụ thuộc vào bean mặc định không có định danh rõ ràng.

### 6. So sánh khả năng và lựa chọn provider

| Tiêu chí | Anthropic Claude | Google Gemini | Azure OpenAI / Microsoft Foundry |
| --- | --- | --- | --- |
| Nơi quản lý credential | Anthropic Console | Google AI Studio hoặc Google Cloud IAM | Azure resource hoặc Microsoft Entra ID |
| Định danh gọi model | Claude model ID | Gemini model ID | Deployment name (cùng endpoint resource) |
| Dữ liệu đa phương thức | Ảnh và PDF theo model/API | Ảnh, audio, video, PDF theo model/API | Phụ thuộc model được deploy và API hỗ trợ |
| Điều khiển model | Max tokens, thinking, cache, service tier và tùy chọn riêng | Temperature, top-k/top-p, thinking, safety settings và tùy chọn riêng | Token limit, response format, tool calling và tùy chọn của model OpenAI |
| Xác thực không dùng API key | Không phải luồng cấu hình tiêu chuẩn của Anthropic API trong ví dụ này | Vertex AI với Google Cloud credentials | Microsoft Entra ID và managed identity |
| Vấn đề dễ nhầm | Dùng property sampling đã bị deprecated ở release mới | Nhầm Developer API key với Vertex AI credentials hoặc region | Nhầm model name với deployment name; dùng starter Azure cũ trong Spring AI 2.x |

Không có provider nào luôn phù hợp nhất cho mọi ứng dụng. Hãy chọn theo model và tính năng thực tế, vị trí dữ liệu, phương thức xác thực, chính sách doanh nghiệp, khu vực triển khai, chi phí, giới hạn tốc độ và khả năng vận hành. Nếu cần chuyển provider, kiểm thử lại những tính năng dùng options riêng vì abstraction chung không đảm bảo hành vi hoàn toàn giống nhau.

### 7. Kiểm thử cấu hình trước khi đưa vào môi trường dùng thật

Sau khi cấu hình, kiểm tra theo từng lớp:

1. **Dependency:** starter và BOM thuộc cùng release train; không còn artifact legacy bị trộn với module mới.
2. **Credential:** secret có mặt trong đúng runtime environment; không ghi key ra log.
3. **Connection:** endpoint, project/location hoặc deployment name trỏ đúng resource.
4. **Model:** model ID/deployment tồn tại, được cấp quyền và hỗ trợ các tính năng ứng dụng yêu cầu.
5. **Options:** token limit, temperature, thinking, JSON mode và tool choice được model hiện tại hỗ trợ.
6. **Response:** kiểm tra nội dung, metadata, token usage, trạng thái kết thúc và lỗi provider.
7. **Resilience:** timeout và retry có giới hạn; không retry lỗi xác thực hoặc request không hợp lệ một cách vô hạn.

Có thể viết kiểm thử context để xác nhận bean provider được tạo mà không gọi mạng. Với smoke test tích hợp, gửi một prompt ngắn đến tài khoản/model dành cho kiểm thử và kiểm soát chi phí. Không dùng assertion yêu cầu nội dung văn bản phải giống hệt giữa các lần chạy; kiểm tra hợp đồng như response không rỗng, schema hợp lệ hoặc metadata cần thiết.

Không nên đưa API key thật vào file test hoặc log CI. Dùng secret của pipeline, profile kiểm thử riêng hoặc mock `ChatModel` để kiểm tra logic ứng dụng mà không cần gọi dịch vụ bên ngoài trong mỗi lần build.

### 8. Lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `401` hoặc `403` | API key sai, credential hết hạn hoặc thiếu role | Kiểm tra secret, tenant, quyền và phương thức xác thực |
| `404` hoặc model/deployment not found | Sai model ID, deployment name, endpoint hoặc region | Đối chiếu resource và model deployment trong portal/provider console |
| `400` do option không hợp lệ | Gửi tham số không hỗ trợ cho model hoặc API version | Bỏ tùy chọn không hỗ trợ và đối chiếu docs của model cụ thể |
| Gemini không xác thực được | Đang dùng API key trong chế độ Vertex AI hoặc thiếu project/location | Chọn đúng Developer API hoặc Vertex AI và cấu hình credentials tương ứng |
| Claude cảnh báo về temperature/top-p/top-k | Cấu hình được sao chép từ release cũ | Xóa các property deprecated trong Spring AI 2.1.x |
| Azure starter không resolve trong Spring AI 2.x | Starter Azure OpenAI riêng đã bị loại bỏ | Dùng OpenAI starter và cấu hình Microsoft Foundry theo release mới |
| Azure trả deployment not found | Dùng model name thay cho deployment name | Dùng đúng tên deployment đã tạo trên Azure |
| Không tìm thấy bean `ChatModel` hoặc `ChatClient` | Thiếu starter, auto-configuration không match hoặc có nhiều model | Kiểm tra dependency, condition report, bean và qualifier |

### 9. Tài liệu tham khảo theo provider

Tên artifact, property và khả năng model có thể tiếp tục thay đổi. Khi cập nhật dependency, hãy mở tài liệu cùng release train với dự án:

- [Spring AI Anthropic Chat](https://docs.spring.io/spring-ai/reference/api/chat/anthropic-chat.html)
- [Spring AI Google GenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/google-genai-chat.html)
- [Spring AI OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI Azure OpenAI integration note](https://docs.spring.io/spring-ai/reference/api/chat/azure-openai-chat.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Spring AI 1.0 Azure OpenAI configuration](https://docs.spring.io/spring-ai/reference/1.0/api/chat/azure-openai-chat.html)
- [AzureOpenAiCredentials API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/openai/setup/AzureOpenAiCredentials.html)

### Tóm tắt

Anthropic dùng API key và Claude model ID; Gemini cho phép chọn giữa Gemini Developer API key và Vertex AI với Google Cloud credentials; Azure OpenAI cần endpoint, deployment name và API key hoặc Microsoft Entra ID. Spring AI giữ API chat chung để application service dễ thay đổi provider, nhưng starter, property prefix, xác thực và model options vẫn mang tính riêng của từng nhà cung cấp. Đặc biệt, cần nhận diện thay đổi Azure OpenAI từ Spring AI 2.0.0-M5 để chọn đúng module và không dùng nhầm cấu hình 1.x trong dự án 2.x.
