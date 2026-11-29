# Chuyển đổi giữa mô hình cục bộ và nhà cung cấp từ xa

Trong bài thực hành này, bạn xây dựng một ứng dụng Spring Boot có thể chạy cùng một chức năng chat với hai lựa chọn: mô hình chạy cục bộ bằng Ollama và mô hình hosted qua OpenAI API. Bạn sẽ chuyển đổi bằng Spring profile và cấu hình, giữ nguyên service nghiệp vụ sử dụng `ChatClient`.

Sau bài lab, bạn có thể giải thích khác biệt giữa chạy local và remote, cấu hình từng provider, chọn provider khi khởi động ứng dụng, kiểm tra request thực tế và đánh giá trade-off về quyền riêng tư, latency, tài nguyên máy và chi phí. Bài dùng Spring AI 2.1.0; hãy chọn phiên bản Spring Boot tương thích theo bảng tương thích của dự án.

## 1. Kết quả cần đạt

Ứng dụng có một endpoint `POST /api/chat`. Khi chạy với profile `local`, request được gửi tới Ollama trên máy hoặc mạng nội bộ. Khi chạy với profile `remote`, cùng endpoint gửi request tới OpenAI. Controller và service không cần biết provider đang được chọn.

```mermaid
flowchart TD
    A[POST /api/chat] --> B[ChatService]
    B --> C[ChatClient]
    C --> D{Spring profile}
    D -->|local| E[OllamaChatModel]
    D -->|remote| F[OpenAiChatModel]
    E --> G[Local Ollama runtime]
    F --> H[OpenAI API]
    G --> I[Chat response]
    H --> I
    I --> J[JSON response]
```

Trong lab, chỉ một chat model được auto-configure trong mỗi lần chạy. Đây là cách chuyển provider ở cấp môi trường/deployment. Nếu ứng dụng cần gọi cả local lẫn remote trong cùng một tiến trình hoặc chọn model theo từng request, xem phần mở rộng ở cuối bài.

## 2. Chuẩn bị môi trường

Bạn cần:

- JDK và Maven Wrapper của project Spring Boot.
- Spring AI BOM 2.1.0 cùng Spring Boot version tương thích.
- Ollama đã cài trên máy để chạy model cục bộ.
- Một API key OpenAI hợp lệ cho profile remote.
- Terminal có thể chạy ứng dụng trên cổng `8080`.

Kiểm tra Java và Maven Wrapper:

```bash
java -version
./mvnw -version
```

Trên Windows PowerShell, dùng `java -version` và `./mvnw.cmd -version`.

### 2.1. Chuẩn bị Ollama

Cài Ollama từ trang chính thức, khởi động dịch vụ và tải model phù hợp với phần cứng. Ví dụ:

```bash
ollama pull llama3.2
ollama list
```

Kiểm tra Ollama đang lắng nghe tại `http://localhost:11434`. Nếu ứng dụng chạy trong Docker container, `localhost` bên trong container là chính container đó; cần dùng hostname của service Ollama hoặc địa chỉ host phù hợp với môi trường.

Model local cần đủ RAM/VRAM và context window cho prompt. Model lớn hơn có thể cho kết quả tốt hơn ở một số tác vụ nhưng khởi động chậm, dùng nhiều tài nguyên và có thể không chạy được trên máy cấu hình thấp.

### 2.2. Chuẩn bị provider từ xa

Tạo API key trong trang quản trị OpenAI và lưu bằng biến môi trường `OPENAI_API_KEY`. Không commit key vào Git, không ghi key trong `application-remote.yml` và không gửi key từ trình duyệt tới backend như một phần của request chat.

Remote API cần kết nối Internet và có thể tính phí theo usage. Chỉ gửi dữ liệu đã được phép xử lý bởi provider bên ngoài; với dữ liệu nội bộ hoặc dữ liệu cá nhân, áp dụng quy tắc phân loại, giảm thiểu và che thông tin trước khi gửi.

## 3. Thêm dependency cho cả hai provider

Trong project Maven, import Spring AI BOM và thêm hai starter. BOM quản lý phiên bản module để tránh lệch version giữa các thành phần Spring AI.

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>2.1.0</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-ollama</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
```

Nếu project đã import Spring AI BOM hoặc có Spring Boot dependency management, không thêm một BOM thứ hai. Chỉ thêm hai starter vào `dependencies` hiện có. Với Gradle, cấu hình tương đương:

```groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:2.1.0")
    implementation "org.springframework.boot:spring-boot-starter-web"
    implementation "org.springframework.ai:spring-ai-starter-model-ollama"
    implementation "org.springframework.ai:spring-ai-starter-model-openai"
}
```

Hai starter cùng nằm trên classpath, nhưng cấu hình profile sẽ quyết định provider chat nào được bật trong lần chạy hiện tại.

## 4. Cấu hình profile local và remote

Tạo ba file cấu hình trong `src/main/resources`.

### 4.1. `application.yml`

File chung đặt profile mặc định là `local`:

```yaml
spring:
  application:
    name: provider-switch-lab
  profiles:
    default: local

server:
  port: 8080
```

### 4.2. `application-local.yml`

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
      init:
        pull-model-strategy: never
```

`spring.ai.model.chat: ollama` chọn auto-configuration của Ollama. `base-url` trỏ đến server Ollama; `chat.model` là tên model đã tải. `pull-model-strategy: never` yêu cầu bạn chuẩn bị model trước khi khởi động, giúp tránh thời gian tải model bất ngờ khi ứng dụng startup.

### 4.3. `application-remote.yml`

```yaml
spring:
  ai:
    model:
      chat: openai
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        model: gpt-5-mini
```

`spring.ai.model.chat: openai` chọn OpenAI chat auto-configuration. API key được lấy từ biến môi trường. Model ID là cấu hình ví dụ; hãy thay bằng model mà project và tài khoản của bạn được phép sử dụng. Không thêm `temperature` một cách tùy tiện: một số model reasoning không hỗ trợ tham số này.

Nếu `OPENAI_API_KEY` chưa được đặt, placeholder `${OPENAI_API_KEY}` không thể được phân giải và ứng dụng sẽ báo lỗi cấu hình. Hãy cung cấp secret trước khi khởi động profile `remote`; không thay bằng một key giả để chạy request thật.

> Trong Spring AI 2.1, việc bật/tắt chat auto-configuration được điều khiển bằng `spring.ai.model.chat`. Các property `spring.ai.ollama.chat.enabled` và `spring.ai.openai.chat.enabled` đã bị loại bỏ; không dùng chúng trong cấu hình mới.

## 5. Viết service chỉ phụ thuộc ChatClient

Tạo `ChatClient` từ builder do Spring AI auto-configure cung cấp. Vì mỗi profile chỉ kích hoạt một `ChatModel`, builder sẽ được gắn với model tương ứng.

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChatConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder
                .defaultSystem("Bạn là trợ lý kỹ thuật. Trả lời bằng tiếng Việt, rõ ràng và chính xác.")
                .build();
    }
}
```

Service không import `OllamaChatModel`, `OpenAiChatModel` hoặc options class riêng của provider:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class ChatService {

    private final ChatClient chatClient;

    public ChatService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String message) {
        return chatClient.prompt()
                .user(message)
                .call()
                .content();
    }
}
```

Đây là điểm chính của bài lab: cùng một lời gọi `chatClient.prompt()` sẽ đi tới model do Spring profile và `spring.ai.model.chat` chọn. Nếu service bắt đầu kiểm tra `if (provider == "ollama")` để dựng prompt riêng, hãy xem lại vì sao khác biệt đó cần nằm ở tầng nghiệp vụ.

## 6. Tạo endpoint để thử cả hai chế độ

Tạo request record:

```java
public record ChatRequest(String message) {
}
```

Tạo controller:

```java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/chat")
public class ChatController {

    private final ChatService chatService;

    public ChatController(ChatService chatService) {
        this.chatService = chatService;
    }

    @PostMapping
    public ChatReply chat(@RequestBody ChatRequest request) {
        if (request.message() == null || request.message().isBlank()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "message không được để trống");
        }

        return new ChatReply(chatService.answer(request.message()));
    }

    public record ChatReply(String answer) {
    }
}
```

Endpoint trả cùng một JSON contract dù model đang chạy local hay remote. Trong ứng dụng thật, bổ sung authentication, giới hạn kích thước request, rate limit và validation theo nghiệp vụ.

## 7. Chạy với model cục bộ

Đảm bảo Ollama đang chạy và model đã có trong danh sách:

```bash
ollama list
```

Nếu chưa có `llama3.2`, tải model:

```bash
ollama pull llama3.2
```

Khởi động ứng dụng với profile local:

```bash
./mvnw spring-boot:run -Dspring-boot.run.profiles=local
```

Trên Windows:

```powershell
./mvnw.cmd spring-boot:run -Dspring-boot.run.profiles=local
```

Gửi request:

```bash
curl -X POST http://localhost:8080/api/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Giải thích dependency injection trong Spring Boot bằng một ví dụ ngắn."}'
```

Bạn cũng có thể mở một terminal khác và chạy `ollama ps` để xem model nào đang được nạp. Lần gọi đầu tiên có thể chậm hơn vì runtime phải nạp weights vào RAM/VRAM; các request sau có thể nhanh hơn khi model vẫn còn trong bộ nhớ.

## 8. Chạy với provider từ xa

Đặt API key vào môi trường trước khi khởi động. Ví dụ trên macOS/Linux:

```bash
export OPENAI_API_KEY="your-api-key"
./mvnw spring-boot:run -Dspring-boot.run.profiles=remote
```

Trên Windows PowerShell:

```powershell
$env:OPENAI_API_KEY = "your-api-key"
./mvnw.cmd spring-boot:run -Dspring-boot.run.profiles=remote
```

Gửi lại đúng request ở bước trước. Controller, service và JSON contract vẫn giữ nguyên. Khác biệt nằm ở profile, model, endpoint và credential.

Sau khi hoàn tất, xóa biến môi trường khỏi phiên terminal nếu không cần dùng tiếp:

```powershell
Remove-Item Env:OPENAI_API_KEY -ErrorAction SilentlyContinue
```

Không in giá trị API key ra log hoặc đưa nó vào screenshot, commit hay ticket hỗ trợ.

## 9. Chuyển provider mà không sửa code

Bạn có thể chuyển bằng một trong các cách sau:

| Cách chạy | Profile được chọn | Chat model |
|---|---|---|
| Không truyền profile, dùng `spring.profiles.default` | `local` | Ollama |
| `-Dspring-boot.run.profiles=local` | `local` | Ollama |
| `-Dspring-boot.run.profiles=remote` | `remote` | OpenAI |
| `SPRING_PROFILES_ACTIVE=remote` | `remote` | OpenAI |

Profile được xác định khi ứng dụng khởi động. Sau khi đổi profile, cần restart ứng dụng để Spring tạo application context với `ChatModel` tương ứng. Không thay đổi `spring.ai.model.chat` trong một request rồi mong auto-configuration tạo lại bean ngay lập tức.

Nếu cấu hình qua môi trường/container, có thể đặt `SPRING_PROFILES_ACTIVE=remote` và `OPENAI_API_KEY` trong secret/environment của deployment. Với môi trường local, dùng `SPRING_PROFILES_ACTIVE=local` và địa chỉ Ollama có thể truy cập từ network namespace của ứng dụng.

## 10. So sánh hai chế độ bằng cùng một bộ prompt

Chạy cùng một tập prompt ở local và remote, ví dụ:

1. Giải thích một khái niệm Spring bằng 5 câu.
2. Chuyển một đoạn mô tả thành danh sách JSON gồm `title`, `summary`, `tags`.
3. Tìm lỗi trong một đoạn Java nhỏ và đề xuất cách sửa.
4. Trả lời câu hỏi chỉ dựa trên context được cung cấp.

Ghi lại các chỉ số sau:

| Chỉ số | Cách quan sát |
|---|---|
| Time to first response | Thời gian từ lúc gửi request đến khi nhận response đầu tiên |
| Total latency | Tổng thời gian xử lý request |
| Output quality | Độ chính xác, đầy đủ, bám sát yêu cầu và khả năng làm theo format |
| Resource usage local | RAM, VRAM, CPU/GPU và thời gian nạp model |
| Network dependency | Có cần Internet, latency mạng và khả năng truy cập endpoint |
| API usage/cost | Token usage và chi phí từ provider từ xa |
| Privacy boundary | Dữ liệu nào rời khỏi máy/mạng nội bộ |

Không so sánh chất lượng chỉ bằng một câu trả lời. LLM có đầu ra không tất định; hãy dùng nhiều prompt đại diện và rubric đánh giá cố định. Khi so sánh latency, chạy nhiều lượt, phân biệt lần đầu nạp model với các lượt đã warm-up, và ghi rõ model ID cùng cấu hình.

## 11. Kiểm tra model và provider thực sự được chọn

Có thể quan sát profile đang hoạt động bằng Spring Boot Actuator hoặc log cấu hình ở startup. Nếu thêm Actuator, chỉ expose endpoint cần thiết và bảo vệ endpoint quản trị.

Một cách đơn giản trong lab là log profile và provider selector, không log secret:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration
public class ProviderStartupInfo {

    private static final Logger log =
            LoggerFactory.getLogger(ProviderStartupInfo.class);

    @Bean
    ApplicationRunner logProvider(Environment environment,
            @Value("${spring.ai.model.chat}") String chatProvider) {
        return args -> {
            String[] profiles = environment.getActiveProfiles();
            if (profiles.length == 0) {
                profiles = environment.getDefaultProfiles();
            }
            log.info("AI chat provider={}, selectedProfiles={}",
                    chatProvider, String.join(",", profiles));
        };
    }
}
```

Đoạn code xét cả active profile và default profile: khi `local` được dùng qua `spring.profiles.default`, `Environment.getActiveProfiles()` có thể rỗng. Đây là thông tin cấu hình, không phải bằng chứng provider đã xử lý thành công request. Hãy gửi một request smoke test và kiểm tra log/metrics của provider tương ứng. Không log prompt, response hoặc API key chỉ để xác nhận kết nối.

Khi cần so sánh usage, lấy `ChatResponse` thay vì chỉ lấy chuỗi nội dung:

```java
var response = chatClient.prompt()
        .user(message)
        .call()
        .chatResponse();

var metadata = response.getMetadata();
var usage = metadata == null ? null : metadata.getUsage();
if (usage != null) {
    log.info("promptTokens={} completionTokens={} totalTokens={}",
            usage.getPromptTokens(),
            usage.getCompletionTokens(),
            usage.getTotalTokens());
}
```

Usage phụ thuộc khả năng adapter/provider; trường hợp không có dữ liệu phải được ghi nhận là unavailable, không mặc định bằng 0. Với local model, chi phí token API có thể không áp dụng, nhưng vẫn nên đo thời gian và tài nguyên phần cứng.

## 12. Kiểm thử cấu hình theo profile

Có thể viết một context test cho mỗi profile để phát hiện lỗi cấu hình hoặc bean không được tạo. Test này không cần gọi model thật:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("local")
class LocalProviderContextTest {

    @Autowired
    ChatClient chatClient;

    @Test
    void createsChatClientForLocalProfile() {
        assertThat(chatClient).isNotNull();
    }
}
```

Tạo test tương tự với `@ActiveProfiles("remote")`. Test remote có thể cần khai báo `OPENAI_API_KEY` trong môi trường test hoặc test property. Không đưa key thật vào source code. Context test chỉ xác nhận wiring; nó không chứng minh Ollama đang chạy hoặc API key có quyền gọi model.

Để xác nhận kết nối thật, chạy smoke test tách biệt theo profile và đánh dấu rõ đây là integration test có thể tiêu thụ tài nguyên hoặc phát sinh chi phí:

- Local: gọi model Ollama đã tải, kiểm tra response không rỗng.
- Remote: gọi model hosted bằng key của môi trường CI được cấp quyền, giới hạn output ngắn và theo dõi usage.
- Failure path: tắt Ollama hoặc dùng endpoint/key không hợp lệ trong môi trường test riêng để kiểm tra thông báo lỗi.

## 13. Xử lý các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Không tìm thấy model Ollama | Model chưa được pull hoặc tên trong YAML sai | Chạy `ollama list`, `ollama pull` và đối chiếu chính xác model ID |
| Connection refused tới `localhost:11434` | Ollama chưa chạy hoặc app ở container khác network | Khởi động Ollama và sửa base URL theo network topology |
| Remote trả 401/403 | API key sai, hết hiệu lực hoặc thiếu quyền | Kiểm tra secret và project permissions; không fallback sang local để che lỗi auth |
| Remote trả 429 | Vượt rate limit/quota | Giảm concurrency, kiểm tra quota và retry theo `Retry-After` nếu có |
| Startup báo không resolve được `ChatModel` | Không có provider nào được bật hoặc cấu hình `spring.ai.model.chat` sai | Kiểm tra profile active và selector value |
| Có nhiều `ChatModel` bean gây ambiguity | Nhiều auto-configuration cùng hoạt động hoặc tự tạo bean không có `@Primary` | Với lab này chỉ bật một provider; nếu cần chạy đồng thời, cấu hình nhiều model rõ ràng |
| Ứng dụng chạy local dù muốn remote | Profile remote chưa được kích hoạt hoặc biến môi trường sai | Kiểm tra `SPRING_PROFILES_ACTIVE` và startup log |
| Câu trả lời khác nhau nhiều | Model, tokenizer, prompt handling và sampling khác nhau | Dùng cùng rubric, ghi model ID/options và không kỳ vọng output giống hệt |
| Local trả lời chậm ở request đầu | Model phải nạp vào RAM/VRAM hoặc máy thiếu tài nguyên | Warm-up, chọn model nhỏ hơn hoặc tăng tài nguyên phù hợp |
| Remote hoạt động nhưng local không | Provider có capability hoặc behavior khác nhau | Kiểm tra capability model, giới hạn context và option riêng của Ollama |

## 14. Bài tập mở rộng

### Bài tập A — Chuyển profile bằng biến môi trường

1. Chạy local mà không truyền profile, xác nhận `local` là default.
2. Chạy remote bằng `SPRING_PROFILES_ACTIVE=remote`.
3. Giữ nguyên request và so sánh kết quả.
4. Ghi lại model ID, latency và usage cho mỗi lượt.

**Tiêu chí hoàn thành:** cùng endpoint chạy được với cả hai provider; không thay đổi controller/service khi chuyển profile.

### Bài tập B — Thêm lựa chọn model vào cấu hình

Thay tên model local trong `application-local.yml` bằng một model Ollama khác đã pull. Thay model remote bằng model ID khác mà tài khoản được phép gọi. Chạy lại cùng bộ prompt và ghi nhận thay đổi về latency, chất lượng và lỗi capability.

**Tiêu chí hoàn thành:** model được chọn hoàn toàn bằng cấu hình; ứng dụng báo lỗi rõ nếu model không tồn tại hoặc provider không hỗ trợ request.

### Bài tập C — Tạo bảng đánh giá

Lập bảng với tối thiểu 10 prompt đại diện. Chấm từng output theo rubric 1–5 cho tính đúng, đầy đủ, tuân thủ format và bám sát nguồn. Ghi latency và chi phí remote. Tính điểm trung bình và xem các trường hợp local/remote có khác biệt đáng kể.

**Tiêu chí hoàn thành:** có dữ liệu lặp lại được để quyết định tác vụ nào phù hợp với local và tác vụ nào cần provider từ xa.

## 15. Khi nào nên chạy local, remote hoặc cả hai?

| Tiêu chí | Local với Ollama | Remote provider |
|---|---|---|
| Dữ liệu nhạy cảm | Có thể giữ trong máy/mạng nội bộ nếu toàn bộ pipeline local | Phải đánh giá dữ liệu được gửi tới provider và điều khoản xử lý |
| Hạ tầng | Cần RAM/VRAM, lưu model và quản trị runtime | Cần Internet, credential và quota |
| Khởi động | Có thể tốn thời gian nạp model | Không cần tải weights về ứng dụng |
| Latency | Phụ thuộc phần cứng, kích thước model và tải local | Phụ thuộc mạng, provider và hàng đợi dịch vụ |
| Chất lượng | Phụ thuộc model local và tài nguyên máy | Có thể chọn model hosted lớn hơn hoặc chuyên biệt |
| Chi phí | Hạ tầng và điện năng; không nhất thiết miễn phí | API usage, quota, tier và chi phí dịch vụ |
| Vận hành | Tự quản lý model, phiên bản, dung lượng và cập nhật | Quản lý key, quota, availability và thay đổi API |

Local phù hợp khi cần kiểm soát dữ liệu, thử nghiệm offline hoặc chạy tác vụ có thể đáp ứng bằng model vừa phải. Remote phù hợp khi cần model hosted, không muốn vận hành weights hoặc cần năng lực mà phần cứng local chưa đáp ứng. Một hệ thống có thể kết hợp cả hai, nhưng quyết định route phải dựa trên phân loại dữ liệu, capability, chi phí và SLA.

## 16. Mở rộng: dùng đồng thời local và remote trong một tiến trình

Profile ở bài lab chọn một provider khi khởi động. Nếu yêu cầu nghiệp vụ cần gọi cả hai trong cùng một JVM, cần khai báo nhiều `ChatModel`/`ChatClient` bean có tên rõ ràng và inject bằng `@Qualifier`. Khi tạo client từ model khác loại, dùng `ChatClientBuilderConfigurer` để giữ các customizer và observability của Spring AI; không tạo builder một cách tùy tiện rồi vô tình bỏ qua cấu hình quan sát.

Khi có nhiều `ChatModel` bean, auto-configured `ChatClient.Builder` có thể gặp ambiguity vì không biết model nào là mặc định. Cần chọn `@Primary` hoặc định nghĩa builder/client tường minh. Hãy tham khảo hướng dẫn “Working with Multiple Chat Models” của Spring AI 2.1.0 trước khi chuyển từ mô hình profile đơn-provider sang multi-client.

Nếu chọn provider theo từng request, không cho người dùng gửi bean name hoặc URL tùy ý. Dùng enum/allowlist do backend quản lý, xác thực quyền truy cập và chỉ route tới model đã cấu hình. Không chuyển dữ liệu nhạy cảm sang remote chỉ vì client yêu cầu.

## 17. Checklist hoàn thành bài lab

- [ ] Đã thêm Ollama và OpenAI starter dưới cùng Spring AI BOM.
- [ ] Đã chuẩn bị model local trong Ollama và xác nhận server truy cập được.
- [ ] Đã lưu OpenAI API key trong biến môi trường/secret.
- [ ] Đã tạo `application-local.yml` và `application-remote.yml`.
- [ ] Đã dùng `spring.ai.model.chat` để chọn provider.
- [ ] Đã tạo một `ChatClient` và service dùng chung cho cả hai profile.
- [ ] Đã gọi cùng endpoint khi chạy local và remote.
- [ ] Đã xác nhận active profile/provider trong startup log.
- [ ] Đã ghi nhận latency, chất lượng, usage và tài nguyên.
- [ ] Đã kiểm tra lỗi model không tồn tại, kết nối, credential và quota.
- [ ] Đã không commit hoặc log API key.
- [ ] Đã đánh giá dữ liệu nào được phép gửi đến provider từ xa.
- [ ] Đã hiểu rằng đổi profile yêu cầu restart ứng dụng.

## Tài liệu tham khảo

- [Spring AI 2.1.0 – Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI 2.1.0 – OpenAI Chat](https://docs.spring.io/spring-ai/reference/api/chat/openai-chat.html)
- [Spring AI 2.1.0 – ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI 2.1.0 – Working with Multiple Chat Models](https://docs.spring.io/spring-ai/reference/api/chatclient.html#working-with-multiple-chat-models)
- [Spring AI 2.1.0 – Project Setup and BOM](https://docs.spring.io/spring-ai/reference/getting-started.html)
- [Ollama – Download and Model Library](https://ollama.com/)

## Kết luận

Bạn đã xây dựng một ứng dụng Spring AI có thể chuyển giữa Ollama cục bộ và OpenAI từ xa bằng Spring profile. `ChatClient` giữ nguyên ở tầng nghiệp vụ, còn `spring.ai.model.chat` cùng các property riêng của provider quyết định model nào được auto-configure khi ứng dụng khởi động. Khi chọn local hay remote, hãy cân nhắc quyền riêng tư, phần cứng, latency, capability và chi phí. Nếu cần dùng đồng thời nhiều model, chuyển sang cấu hình nhiều `ChatModel` và `ChatClient` bean có tên rõ ràng, đồng thời giữ observability và kiểm soát routing ở backend.
