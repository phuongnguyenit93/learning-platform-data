# Kết nối mô hình cục bộ qua Ollama

Spring AI hỗ trợ kết nối tới **Ollama**, một runtime có thể tải và chạy mô hình ngôn ngữ trên máy phát triển hoặc máy chủ do tổ chức quản lý. Với integration này, ứng dụng Spring Boot gọi model local qua API HTTP của Ollama nhưng vẫn sử dụng các abstraction quen thuộc như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`.

Ollama đóng vai trò provider/runtime: nó quản lý model, nhận request, thực thi suy luận và trả kết quả. Spring AI cung cấp adapter `OllamaChatModel` để chuyển đổi giữa API Java và giao thức Ollama. Việc tích hợp theo cách này giúp ứng dụng tận dụng model cục bộ mà không phải tự xây dựng HTTP client, serialization và mapping response.

Bài này tập trung vào ranh giới tích hợp provider, cấu hình Spring AI, tùy chọn riêng của Ollama, các tính năng được hỗ trợ và cách vận hành. Ví dụ cấu hình sử dụng Spring AI 2.1.0 theo tài liệu hiện hành. Spring AI đã thay đổi tên starter và một số property qua các phiên bản; hãy kiểm tra đúng release train trong dự án trước khi sao chép cấu hình.

## 1. Ollama nằm ở đâu trong kiến trúc Spring AI?

Một ứng dụng thường có bốn phần:

- **Model**: model cụ thể như `llama3.2`, `qwen3` hoặc một model vision được Ollama hỗ trợ.
- **Ollama runtime**: tải model, quản lý bộ nhớ và thực thi suy luận.
- **Spring AI Ollama integration**: cung cấp `OllamaChatModel`, chuyển `Prompt` và options thành request của Ollama, rồi ánh xạ kết quả về `ChatResponse`.
- **Ứng dụng Spring Boot**: điều phối prompt, dữ liệu, quyền truy cập và xử lý kết quả theo nghiệp vụ.

```mermaid
flowchart LR
    A[Spring Boot service] --> B[ChatClient hoặc ChatModel]
    B --> C[OllamaChatModel]
    C -->|HTTP request| D[Ollama API]
    D --> E[Model local]
    E --> D
    D -->|HTTP response / stream| C
    C -->|ChatResponse / Flux| B
    B --> A
```

`OllamaChatModel` triển khai abstraction `ChatModel` và `StreamingChatModel`. Do đó, mã nghiệp vụ có thể dùng API Spring AI tiêu chuẩn trong khi adapter xử lý khác biệt của Ollama. Runtime Ollama thường cung cấp API tại `http://localhost:11434`; có thể thay địa chỉ này khi runtime chạy trên máy khác hoặc trong một mạng nội bộ.

Model được tải riêng vào Ollama. Thêm dependency Spring AI không tự cài Ollama và cũng không đảm bảo model đã tồn tại. Cần chuẩn bị runtime và model trước, hoặc chủ động cấu hình chiến lược tự tải model khi khởi động.

## 2. Chuẩn bị Ollama và model

Cài Ollama từ [trang tải chính thức](https://ollama.com/download), sau đó kiểm tra CLI:

```bash
ollama --version
```

Tải model hội thoại mẫu:

```bash
ollama pull llama3.2
ollama list
```

Tên model và tag phải khớp với tên được khai báo trong Spring AI. Có thể chạy thử trực tiếp:

```bash
ollama run llama3.2
```

Nếu CLI trả lời được, runtime đã có thể nạp model và thực hiện suy luận. Tuy nhiên, ứng dụng Spring Boot vẫn cần kiểm tra địa chỉ mạng mà nó nhìn thấy. Ví dụ, `localhost` trong container là chính container đó, không phải máy host đang chạy Ollama.

Để xác minh API runtime, gửi request tới endpoint tags:

```bash
curl http://localhost:11434/api/tags
```

Kết quả liệt kê model có sẵn. Nếu endpoint không phản hồi, hãy kiểm tra tiến trình Ollama, cổng lắng nghe và firewall trước khi xem xét cấu hình Spring AI.

## 3. Thêm Ollama integration vào Spring Boot

### 3.1. Khai báo dependency

Với Spring AI 2.1.x, dùng starter sau và quản lý phiên bản bằng Spring AI BOM:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-ollama</artifactId>
    </dependency>
</dependencies>
```

Trong đó `${spring-ai.version}` phải là phiên bản tương thích với Spring Boot mà dự án sử dụng. Nếu dự án đang ở release train cũ, tên starter hoặc cấu trúc property có thể khác. Không trộn artifact từ nhiều phiên bản Spring AI.

Với Gradle, dependency starter tương ứng là:

```kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-ollama")
}
```

Starter cung cấp auto-configuration để Spring Boot tạo các bean kết nối Ollama. Nếu muốn tự cấu hình adapter, có thể dùng dependency `spring-ai-ollama` và khởi tạo `OllamaChatModel` thủ công; cách này phù hợp với trường hợp cần kiểm soát client hoặc cấu hình bean riêng.

### 3.2. Cấu hình kết nối và model

Với cấu hình Spring AI 2.1.x, property cơ bản có dạng:

```yaml
spring:
  ai:
    model:
      chat: ollama
    ollama:
      base-url: http://localhost:11434
      chat:
        model: llama3.2
        temperature: 0.2
        keep-alive: 10m
```

Ý nghĩa các property:

| Property | Ý nghĩa |
|---|---|
| `spring.ai.model.chat` | Chọn integration chat mặc định đang được bật; đặt `ollama` để dùng Ollama chat auto-configuration |
| `spring.ai.ollama.base-url` | Base URL của Ollama API |
| `spring.ai.ollama.chat.model` | Tên model mặc định cho chat |
| `spring.ai.ollama.chat.temperature` | Mức độ ngẫu nhiên khi sinh nội dung |
| `spring.ai.ollama.chat.keep-alive` | Thời gian giữ model trong bộ nhớ sau request |

Trong cấu hình 2.1.x, `model` và các request parameter như `keep-alive` nằm trực tiếp dưới `spring.ai.ollama.chat`; các tùy chọn sampling như `temperature`, `top-k`, `top-p`, `num-ctx` cũng nằm trong nhóm property chat. Một số hướng dẫn cũ dùng dạng `spring.ai.ollama.chat.options.model` hoặc `spring.ai.ollama.chat.options.temperature`. Không trộn hai dạng cấu hình; dùng đúng tài liệu của phiên bản đã import.

Property `spring.ai.model.chat` cho phép chọn model integration được auto-configure. Nếu ứng dụng cần nhiều provider hoặc nhiều model cùng lúc, cần đọc hướng dẫn cấu hình multi-model của đúng phiên bản thay vì giả định một property mặc định có thể tự định tuyến mọi request.

### 3.3. Chọn địa chỉ runtime theo môi trường

Khi Spring Boot và Ollama chạy trên cùng máy, `http://localhost:11434` thường là đủ. Khi triển khai trong container hoặc máy chủ riêng, base URL phải trỏ tới địa chỉ mà tiến trình Spring Boot truy cập được.

| Cách chạy | Base URL thường dùng |
|---|---|
| Spring Boot và Ollama cùng máy | `http://localhost:11434` |
| Spring Boot trong Docker Desktop, Ollama trên host | `http://host.docker.internal:11434` nếu môi trường hỗ trợ tên này |
| Cả hai trong cùng Docker Compose network | `http://ollama:11434` nếu service được đặt tên `ollama` |
| Ollama trên máy chủ nội bộ | `http://ollama.internal:11434` hoặc hostname nội bộ thực tế |

Không nên giả định DNS, routing và firewall giống nhau giữa máy cá nhân, CI và production. Kiểm tra kết nối từ chính network namespace của ứng dụng.

## 4. Gọi Ollama qua ChatModel và ChatClient

### 4.1. Dùng ChatClient cho logic nghiệp vụ

Khi starter đã được thêm và auto-configuration tạo `ChatModel`, có thể inject `ChatClient.Builder` để tạo client:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class LocalKnowledgeService {

    private final ChatClient chatClient;

    public LocalKnowledgeService(ChatClient.Builder builder) {
        this.chatClient = builder
            .defaultSystem("Bạn là trợ lý kỹ thuật. Trả lời bằng tiếng Việt và nêu rõ khi thiếu dữ kiện.")
            .build();
    }

    public String answer(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

`ChatClient` là API cấp cao phía ứng dụng. Nó xây dựng lời gọi chat, sau đó sử dụng `ChatModel` đã được cấu hình với Ollama. Adapter thực hiện giao tiếp HTTP và chuyển response của Ollama thành kiểu dữ liệu Spring AI.

### 4.2. Dùng ChatModel khi cần kiểm soát request/response

Nếu cần truy cập metadata hoặc truyền options cụ thể của Ollama, inject `ChatModel` và tạo `Prompt` trực tiếp:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class LocalModelService {

    private final ChatModel chatModel;

    public LocalModelService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse ask(String question) {
        return chatModel.call(new Prompt(question));
    }
}
```

`ChatResponse` chứa generation và metadata do integration cung cấp. Metadata có thể gồm usage hoặc finish reason; mức độ đầy đủ phụ thuộc model và phiên bản Ollama. Nếu chỉ cần nội dung, `ChatClient.call().content()` là cách ngắn gọn; nếu cần chẩn đoán hoặc xử lý tiếp, hãy giữ lại response đầy đủ.

## 5. Tùy chọn riêng của Ollama

Spring AI cung cấp `OllamaChatOptions` cho các tham số đặc thù của Ollama. Ngoài các tùy chọn chung như temperature, Ollama có thể hỗ trợ context size, số token dự đoán, top-k, top-p, seed, keep-alive, format và chế độ thinking. Khả năng thực tế phụ thuộc phiên bản Ollama và model đang chạy.

### 5.1. Tùy chỉnh theo từng request

Có thể ghi đè model hoặc temperature cho một request bằng options riêng:

```java
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.ai.ollama.api.OllamaChatOptions;

Prompt prompt = new Prompt(
    "Tạo ba tiêu đề ngắn cho bài viết về Spring AI.",
    OllamaChatOptions.builder()
        .model("llama3.2")
        .temperature(0.4)
        .build()
);

ChatResponse response = chatModel.call(prompt);
```

Tên package và API builder cần được đối chiếu với phiên bản đang sử dụng. `OllamaChatOptions` là kiểu chuyên biệt cho chat; không dùng lớp options cũ đã deprecated nếu release hiện tại cung cấp kiểu chuyên biệt mới.

Khi gọi trực tiếp `ChatModel.call(Prompt)`, options đặt trong `Prompt` có thể được dùng như bộ options đầy đủ thay thế options khởi tạo model. Nếu muốn sử dụng cấu hình mặc định của model, hãy để options của `Prompt` là `null`. Với `ChatClient`, có thể dùng các customizer theo request để thay đổi từng phần cấu hình.

### 5.2. Điều chỉnh context và thời gian giữ model

Hai tùy chọn ảnh hưởng trực tiếp tới trải nghiệm vận hành là context size và keep-alive:

- **Context size (`num-ctx`)**: quyết định lượng ngữ cảnh model có thể xử lý trong một lần gọi. Context lớn hơn có thể cần nhiều RAM/VRAM hơn.
- **Keep-alive**: quy định model được giữ trong bộ nhớ bao lâu sau request. Thời gian dài giúp giảm độ trễ nạp model cho request tiếp theo nhưng giữ lại tài nguyên.
- **`num-predict`**: giới hạn số token được sinh. Giới hạn phù hợp giúp kiểm soát độ dài output và thời gian xử lý.
- **`seed`**: có thể giúp lặp lại đầu ra trong một số điều kiện; không đảm bảo kết quả hoàn toàn giống nhau giữa các phiên bản model/runtime.

Không tăng context, số token hay thời gian giữ model một cách tùy tiện. Đo RAM/VRAM, latency và tải thực tế rồi mới điều chỉnh.

### 5.3. Tự tải model khi khởi động

Spring AI có thể tự pull model khi khởi động. Các chiến lược thường dùng:

| Chiến lược | Hành vi |
|---|---|
| `never` | Không tự tải model; mặc định phù hợp khi model đã được chuẩn bị trước |
| `when_missing` | Chỉ tải nếu runtime chưa có model |
| `always` | Luôn pull model khi khởi động |

Ví dụ:

```yaml
spring:
  ai:
    ollama:
      init:
        pull-model-strategy: when_missing
        timeout: 5m
        max-retries: 1
        chat:
          additional-models:
            - qwen2.5
```

Ứng dụng có thể chưa hoàn tất khởi động cho đến khi model sẵn sàng. Việc tải model lớn làm startup chậm và phụ thuộc Internet. Với production, nên chuẩn bị và kiểm tra model trước khi triển khai, sau đó dùng chiến lược `never` để quá trình khởi động không bất ngờ tải dữ liệu lớn.

## 6. Các tính năng Ollama có thể cung cấp

Không phải mọi model Ollama đều hỗ trợ tất cả tính năng. Luôn xác minh khả năng của model, runtime và phiên bản Spring AI.

### 6.1. Structured output

Ollama hỗ trợ response format `json` và JSON Schema. Với JSON Schema, ứng dụng có thể yêu cầu cấu trúc rõ ràng hơn:

```java
String schema = """
    {
      "type": "object",
      "properties": {
        "category": { "type": "string" },
        "priority": { "type": "string" }
      },
      "required": ["category", "priority"],
      "additionalProperties": false
    }
    """;

Prompt prompt = new Prompt(
    "Phân loại yêu cầu: Tôi không thể đăng nhập vào tài khoản.",
    OllamaChatOptions.builder()
        .model("llama3.2")
        .outputSchema(schema)
        .build()
);

ChatResponse response = chatModel.call(prompt);
String json = response.getResult().getOutput().getText();
```

`.format("json")` yêu cầu JSON nhưng không nhất thiết cố định schema. `.outputSchema(schema)` cung cấp cấu trúc dự kiến. Dù model được ràng buộc định dạng, ứng dụng vẫn phải parse, validate và kiểm tra giá trị trước khi lưu hoặc thực thi.

### 6.2. Tool calling

`OllamaChatModel` có thể hỗ trợ tool calling: model trả về yêu cầu gọi một công cụ, sau đó Spring AI điều phối callback đã đăng ký và đưa kết quả công cụ trở lại hội thoại. Model không tự thực thi mã Java hoặc tự truy cập hệ thống.

Tool calling yêu cầu phiên bản Ollama đủ mới và model đã được huấn luyện/hỗ trợ chức năng này. Tài liệu Spring AI hiện hành nêu Ollama 0.2.8 trở lên cho tool calling và 0.4.6 trở lên khi dùng streaming. Kiểm tra phiên bản runtime thực tế trước khi bật.

Chỉ đăng ký các tool mà nghiệp vụ cho phép. Kiểm tra tham số, quyền người dùng và tác động trước khi chạy hành động như hủy đơn, hoàn tiền hoặc thay đổi tài khoản. Không coi một tool call do model đề xuất là lệnh đã được xác thực.

### 6.3. Đầu vào đa phương thức

Một số model Ollama hỗ trợ hình ảnh cùng văn bản, ví dụ các model thuộc họ LLaVA. Spring AI biểu diễn media qua `Media` trong message. Có thể gửi nội dung văn bản cùng ảnh khi model và integration hỗ trợ.

```java
import org.springframework.ai.chat.messages.Media;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.core.io.ClassPathResource;
import org.springframework.util.MimeTypeUtils;

var image = new ClassPathResource("/sample.png");
var userMessage = new UserMessage(
    "Mô tả các đối tượng nhìn thấy trong ảnh.",
    new Media(MimeTypeUtils.IMAGE_PNG, image)
);
var prompt = new Prompt(
    userMessage,
    OllamaChatOptions.builder().model("llava").build()
);
ChatResponse response = chatModel.call(prompt);
```

Đây là ví dụ minh họa cho model vision. Model văn bản thông thường như một số biến thể Llama không tự động hiểu ảnh. Kiểm tra loại media, kích thước ảnh và giới hạn model trước khi gửi dữ liệu thật.

### 6.4. Thinking mode

Một số model suy luận có thể hỗ trợ chế độ thinking và trả thêm metadata liên quan đến quá trình suy luận. Spring AI cung cấp tùy chọn để bật hoặc tắt chế độ này với model phù hợp. Đây là tính năng phụ thuộc model, không phải thuộc tính chung của mọi model Ollama.

Nếu ứng dụng cần chế độ này, chỉ xử lý metadata theo mục đích kỹ thuật đã xác định. Không mặc định hiển thị nội dung suy luận thô cho người dùng; hãy phân biệt thông tin chẩn đoán nội bộ với câu trả lời cuối cùng.

### 6.5. Streaming

Ollama hỗ trợ streaming response; Spring AI có thể chuyển thành `Flux<ChatResponse>` hoặc chuỗi nội dung qua `ChatClient`:

```java
Flux<String> chunks = chatClient.prompt()
    .user("Giải thích sự khác nhau giữa ChatModel và ChatClient.")
    .stream()
    .content();
```

Mỗi phần tử là một phần của kết quả. Client có thể hiển thị dần, nhưng cần xử lý lỗi giữa luồng, hủy subscription và kết thúc luồng. Không parse hoặc thực thi dữ liệu có cấu trúc trước khi nhận đủ nội dung và xác thực.

## 7. Dùng Ollama qua OpenAI-compatible API

Ngoài native Ollama integration, Ollama còn cung cấp endpoint tương thích một phần với API OpenAI. Khi cần thử một client Spring AI OpenAI với runtime Ollama, có thể cấu hình base URL trỏ tới endpoint tương thích `/v1` và chọn model do Ollama phục vụ.

Cách này có ích khi ứng dụng đã được viết quanh OpenAI client hoặc muốn thử tính di động của giao thức. Tuy nhiên, tương thích API không đồng nghĩa mọi tính năng OpenAI đều được Ollama hỗ trợ. Một số options riêng của Ollama cần được truyền qua cơ chế mở rộng như `extraBody`; metadata và tool calling cũng cần kiểm thử theo model.

Khi mục tiêu là dùng các tham số native của Ollama như `keep-alive`, `format`, `think`, `num-ctx` hoặc các options riêng khác, native Ollama integration thường biểu đạt rõ hơn và ít phải ánh xạ thủ công.

## 8. Lỗi thường gặp khi kết nối provider

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Connection refused | Ollama chưa chạy, sai base URL hoặc cổng bị chặn | Kiểm tra tiến trình và gọi `/api/tags` từ môi trường ứng dụng |
| Model not found | Model chưa được pull hoặc sai tên/tag | Kiểm tra `ollama list` và property model |
| Không có `ChatModel` bean | Thiếu starter, sai BOM hoặc auto-configuration chat bị tắt | Kiểm tra dependency và `spring.ai.model.chat` |
| Startup bị treo lâu | Đang tự pull model lớn hoặc runtime chưa sẵn sàng | Kiểm tra `spring.ai.ollama.init.*`, timeout và chiến lược pull |
| Request timeout | Model nạp lạnh, model quá lớn hoặc mạng chậm | Đo thời gian cold start, kiểm tra tài nguyên và điều chỉnh timeout hợp lý |
| Options không có hiệu lực | Sai property prefix hoặc model không hỗ trợ | Kiểm tra phiên bản Spring AI, tên property và khả năng model |
| Structured output sai schema | Model không hỗ trợ schema hoặc schema chưa phù hợp | Dùng model hỗ trợ, giảm schema phức tạp và validate response |
| Tool calling không chạy | Ollama/model không hỗ trợ hoặc callback chưa được đăng ký | Kiểm tra phiên bản runtime, model và cấu hình tool |

Nên chẩn đoán từ dưới lên:

1. Kiểm tra Ollama đang chạy và model có trong danh sách.
2. Gửi một request native trực tiếp tới Ollama API.
3. Xác minh Spring Boot truy cập đúng base URL trong network namespace của nó.
4. Kiểm tra dependency, property prefix, model name và auto-configuration.
5. Sau khi request đã thành công, mới đánh giá prompt, options và chất lượng đầu ra.

Retry chỉ phù hợp với lỗi tạm thời như timeout hoặc quá tải, cần có giới hạn và backoff. Không retry vô hạn cho lỗi sai model, sai cấu hình hoặc thiếu dependency.

## 9. Bảo mật và vận hành

Ollama local giúp kiểm soát nơi thực hiện suy luận, nhưng không tự động cung cấp xác thực người dùng hoặc bảo vệ endpoint trước truy cập trái phép.

- Giữ Ollama API trên loopback hoặc mạng riêng được kiểm soát. Không công khai cổng runtime trực tiếp ra Internet.
- Nếu cần truy cập qua mạng, đặt sau gateway hoặc reverse proxy có xác thực, TLS, giới hạn tốc độ và network policy phù hợp.
- Quản lý model như một dependency: ghi nhận tên/tag, nguồn tải, checksum nếu quy trình yêu cầu, giấy phép và phiên bản runtime.
- Chuẩn bị model trước khi triển khai. Tránh để production tự pull model lớn trong lúc khởi động.
- Kiểm soát quyền trước khi đưa tài liệu hoặc dữ liệu người dùng vào prompt; model local vẫn có thể sinh nội dung sai hoặc làm lộ dữ liệu trong context.
- Giới hạn request size, context, số token, concurrency và thời gian xử lý để tránh cạn tài nguyên.
- Không ghi API request/response đầy đủ nếu chứa dữ liệu nhạy cảm. Log metadata cần thiết như model, latency, token usage và mã lỗi sau khi đã loại bỏ thông tin nhạy cảm.

Theo dõi RAM, VRAM, CPU, dung lượng model, thời gian nạp model, latency, số request đồng thời và tỷ lệ lỗi. Với máy phát triển, một model chạy tốt cho một người dùng có thể không đáp ứng tải đồng thời trong môi trường dùng chung.

## 10. Kiểm thử integration Ollama

Nên tách unit test nghiệp vụ khỏi test cần runtime thật:

- **Unit test**: mock `ChatModel` hoặc interface ứng dụng bọc quanh nó để kiểm tra prompt, validation, fallback và xử lý lỗi.
- **Integration test**: khởi chạy Ollama riêng, bảo đảm model đã sẵn sàng, rồi kiểm tra bean, base URL, request/response mapping và options.
- **Evaluation test**: chạy tập câu hỏi đại diện và chấm theo tiêu chí nghiệp vụ như tính đúng dữ kiện, cấu trúc, an toàn và khả năng từ chối khi thiếu thông tin.
- **Resilience test**: mô phỏng Ollama dừng, model không tồn tại, timeout, response rỗng và giới hạn tài nguyên.

Có thể dùng Testcontainers hoặc một dịch vụ Ollama riêng trong pipeline nếu môi trường CI hỗ trợ. Không để unit test mặc định phụ thuộc vào Ollama đang cài trên máy lập trình viên.

Model có tính không tất định. Kết quả có thể thay đổi theo sampling, model tag, runtime và phần cứng. Vì vậy, test nên kiểm tra các điều kiện có ý nghĩa như response không rỗng, JSON hợp lệ, trường bắt buộc tồn tại và quy tắc nghiệp vụ được giữ nguyên, thay vì so sánh toàn bộ câu trả lời với một chuỗi cố định.

## 11. Khi nào nên chọn Ollama?

Ollama phù hợp cho phát triển, thử nghiệm, demo, suy luận nội bộ hoặc môi trường cần kiểm soát nơi dữ liệu được xử lý. Lựa chọn này đặc biệt hữu ích khi model và tải phù hợp với tài nguyên mà nhóm có thể cấp phát.

Khi chọn Ollama, cần tự chịu trách nhiệm chuẩn bị phần cứng, cập nhật runtime, quản lý model, bảo vệ endpoint, theo dõi tài nguyên và thiết kế khả năng phục hồi. Nếu cần throughput cao, SLA, model chuyên biệt hoặc vận hành phân tán, hãy so sánh với provider cloud và đánh giá trên bộ dữ liệu nghiệp vụ thực tế.

Một abstraction `ChatModel` thống nhất giúp thay đổi integration ở tầng ứng dụng, nhưng không đảm bảo mọi model/provider có cùng chất lượng hoặc hỗ trợ cùng tính năng. Trước khi chuyển provider, hãy kiểm tra lại prompt, options, structured output, tool calling, media, metadata, latency và chi phí.

## 12. Tự kiểm tra kiến thức

1. Trong kiến trúc Spring AI, Ollama là model, provider/runtime hay API Java? Vai trò của `OllamaChatModel` là gì?
2. Property nào cấu hình địa chỉ Ollama và property nào chọn model chat trong Spring AI 2.1.x?
3. Vì sao không nên dùng property prefix của Spring AI 1.x và 2.x lẫn lộn?
4. Khi nào nên dùng `OllamaChatOptions` thay cho `ChatOptions` portable?
5. `keep-alive`, `num-ctx` và `num-predict` tác động tới những khía cạnh vận hành nào?
6. Phân biệt JSON mode và JSON Schema mode. Vì sao vẫn phải validate kết quả ở ứng dụng?
7. Model có thể yêu cầu tool call nhưng vì sao ứng dụng vẫn phải kiểm tra quyền trước khi thực thi?
8. Vì sao chạy model local không đồng nghĩa endpoint tự động an toàn hoặc hệ thống hoàn toàn offline?

## Kết luận

Tích hợp Ollama với Spring AI bằng cách thêm Ollama starter, cấu hình base URL và model, sau đó gọi qua `ChatClient` hoặc `ChatModel`. `OllamaChatModel` đảm nhiệm việc chuyển đổi request/response giữa abstraction Spring AI và API Ollama. Các tùy chọn như context, keep-alive, structured output, tool calling, media và streaming giúp khai thác khả năng runtime, nhưng phải được kiểm tra theo phiên bản Ollama và model. Việc vận hành an toàn còn đòi hỏi chuẩn bị model, kiểm soát endpoint, quản lý tài nguyên và kiểm thử trên tải thực tế.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
- [Ollama – Documentation](https://docs.ollama.com/)
- [Ollama – API](https://docs.ollama.com/api)
- [Ollama – Model library](https://ollama.com/library)
