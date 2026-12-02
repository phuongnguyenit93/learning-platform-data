# Chạy thử với mô hình cục bộ

Spring AI có thể gọi mô hình AI chạy ngay trên máy phát triển hoặc trong mạng nội bộ. Cách thực hành thuận tiện là dùng **Ollama** làm runtime cục bộ: Ollama tải và quản lý model, mở API HTTP trên máy, còn ứng dụng Spring Boot kết nối qua Spring AI Ollama starter. Nhờ vậy, ta có thể thử `ChatModel` và `ChatClient` mà không cần API key của một dịch vụ AI cloud.

Bài này hướng dẫn chạy một model hội thoại cục bộ, kiểm tra runtime độc lập, kết nối từ Spring Boot, gửi prompt, quan sát lỗi thường gặp và xác định giới hạn khi đưa cấu hình local vào môi trường dùng chung. Ví dụ dùng `llama3.2`; có thể thay bằng model khác mà Ollama hỗ trợ nếu máy đủ tài nguyên.

## 1. Kiến trúc của lần chạy thử

Trong bài thực hành, có ba thành phần:

- **Model**: bộ trọng số đã tải về, ví dụ `llama3.2`. Kích thước, lượng RAM/VRAM và khả năng của model phụ thuộc biến thể và lượng tử hóa.
- **Ollama**: runtime quản lý model và cung cấp API HTTP. Mặc định API local thường lắng nghe tại `http://localhost:11434`.
- **Ứng dụng Spring Boot**: dùng Spring AI Ollama integration để chuyển `ChatClient` hoặc `ChatModel` thành request gửi tới Ollama.

```mermaid
flowchart LR
    U[Client / người phát triển] --> APP[Ứng dụng Spring Boot]
    APP --> SA[Spring AI ChatClient / ChatModel]
    SA --> HTTP[HTTP API localhost:11434]
    HTTP --> O[Ollama runtime]
    O --> M[Model cục bộ]
    M --> O
    O --> HTTP
    HTTP --> SA
    SA --> APP
    APP --> U
```

Model cục bộ ở đây có nghĩa là model được suy luận bởi runtime trên máy hoặc máy chủ mà ta kiểm soát. Đây không phải là huấn luyện model từ đầu. Việc tải model lần đầu vẫn có thể cần kết nối Internet; sau khi tải xong, lời gọi suy luận có thể chạy trong môi trường không kết nối dịch vụ AI cloud.

## 2. Chuẩn bị môi trường

### 2.1. Cài Ollama

Tải và cài Ollama theo hệ điều hành từ [trang chủ Ollama](https://ollama.com/download). Sau khi cài đặt, mở terminal mới và kiểm tra CLI:

```powershell
ollama --version
```

Trên Windows và macOS, ứng dụng Ollama có thể tự khởi chạy runtime nền sau khi đăng nhập. Trên Linux hoặc môi trường cài đặt thủ công, có thể cần khởi động dịch vụ bằng:

```bash
ollama serve
```

Nếu runtime đã chạy, lệnh `ollama serve` có thể báo cổng đang được sử dụng. Khi đó hãy kiểm tra ứng dụng/dịch vụ hiện có trước khi khởi chạy thêm một tiến trình.

### 2.2. Kiểm tra tài nguyên máy

Trước khi tải model, kiểm tra RAM, dung lượng ổ đĩa và GPU/VRAM nếu có. Model lớn hoặc context dài cần nhiều bộ nhớ hơn; nếu không đủ tài nguyên, runtime có thể chạy chậm, chuyển sang CPU hoặc không nạp được model.

Khi chọn model thử nghiệm, ưu tiên một biến thể nhỏ phù hợp với máy. Tên tag có thể chỉ rõ phiên bản hoặc lượng tử hóa; hãy xem thông tin model trên thư viện Ollama và kiểm tra giấy phép sử dụng trước khi đưa vào sản phẩm.

### 2.3. Tải model

Tải ví dụ `llama3.2`:

```powershell
ollama pull llama3.2
```

Lệnh tải model về máy và có thể mất thời gian tùy kích thước cùng tốc độ mạng. Kiểm tra model đã có:

```powershell
ollama list
```

Có thể mở phiên hội thoại trực tiếp để xác nhận model chạy được:

```powershell
ollama run llama3.2
```

Nhập một câu hỏi, quan sát câu trả lời rồi dùng `/bye` để thoát phiên tương tác. Nếu lệnh `ollama run` phải tải model trước khi chạy thì hãy đợi quá trình tải hoàn tất.

## 3. Xác minh Ollama trước khi cấu hình Spring Boot

Nên kiểm tra runtime độc lập trước. Như vậy, nếu ứng dụng không kết nối được, ta biết vấn đề có thể nằm ở cấu hình Spring AI hoặc mạng giữa hai tiến trình.

### 3.1. Kiểm tra API tags

Trong PowerShell:

```powershell
Invoke-RestMethod -Method Get -Uri 'http://localhost:11434/api/tags'
```

Response JSON liệt kê các model mà Ollama nhận diện. Nếu không kết nối được, kiểm tra Ollama có đang chạy hay không và địa chỉ/cổng có đúng không.

### 3.2. Gửi một chat request trực tiếp

Có thể kiểm tra API chat mà không qua Spring AI:

```powershell
$body = @{
    model = 'llama3.2'
    messages = @(
        @{ role = 'user'; content = 'Hãy giải thích Spring AI trong hai câu.' }
    )
    stream = $false
} | ConvertTo-Json -Depth 5

Invoke-RestMethod -Method Post `
    -Uri 'http://localhost:11434/api/chat' `
    -ContentType 'application/json' `
    -Body $body
```

Khi thành công, response có nội dung message do model sinh ra và thông tin trạng thái/usage tùy phiên bản runtime. Đặt `stream` thành `false` để nhận một response JSON hoàn chỉnh, thuận tiện cho lần kiểm tra đầu tiên.

Nếu API tags hoạt động nhưng API chat báo không tìm thấy model, hãy đối chiếu tên model trong `ollama list` với trường `model` của request. Tên model phải khớp cả tag nếu model được tải với tag cụ thể.

## 4. Thêm Spring AI Ollama vào ứng dụng

### 4.1. Khai báo dependency

Dùng Spring AI BOM để đồng bộ phiên bản các module Spring AI. Ví dụ Maven:

```xml
<properties>
    <spring-ai.version>YOUR_SPRING_AI_VERSION</spring-ai.version>
</properties>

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

Thay `YOUR_SPRING_AI_VERSION` bằng phiên bản Spring AI tương thích với phiên bản Spring Boot của dự án. Nên dùng Spring Initializr hoặc bảng tương thích trong tài liệu Spring AI để chọn release train; không trộn starter của các phiên bản khác nhau. Một số dự án cũ dùng tên starter khác, vì vậy hãy theo đúng hướng dẫn của phiên bản đang quản lý trong build.

Nếu dự án dùng Gradle, dependency tương ứng thường được khai báo như sau sau khi đã import BOM bằng dependency management phù hợp:

```kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-model-ollama")
}
```

### 4.2. Cấu hình địa chỉ và model

Trong `application.yml`:

```yaml
spring:
  ai:
    ollama:
      base-url: http://localhost:11434
      chat:
        options:
          model: llama3.2
          temperature: 0.2
```

Ý nghĩa:

- `spring.ai.ollama.base-url` là địa chỉ runtime Ollama mà ứng dụng gọi.
- `spring.ai.ollama.chat.options.model` chọn model đã được tải và có thể chạy trên runtime.
- `temperature` là tùy chọn sinh nội dung; model/runtime có thể hỗ trợ các options khác nhau.

Tên model trong cấu hình Spring AI phải trùng với model Ollama đã tải. Nếu thay model, cập nhật cấu hình và xác minh model đó hỗ trợ tác vụ chat.

Đối với bài thực hành, `localhost` phù hợp khi Spring Boot và Ollama chạy trên cùng máy. Nếu ứng dụng chạy trong Docker container, `localhost` bên trong container trỏ về chính container đó. Khi Ollama chạy trên máy host, thường cần dùng `host.docker.internal` trên Docker Desktop; nếu cả hai chạy trong cùng Docker Compose network, dùng tên service Ollama làm host. Kiểm tra network và cấu hình DNS của môi trường thực tế.

## 5. Tạo lời gọi đầu tiên từ Spring Boot

### 5.1. Tạo service dùng ChatClient

Khi starter đã được nạp và auto-configuration tạo `ChatModel`, Spring AI có thể cung cấp `ChatClient.Builder`. Ta tạo một client và dùng nó trong service:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class LocalAssistantService {

    private final ChatClient chatClient;

    public LocalAssistantService(ChatClient.Builder builder) {
        this.chatClient = builder
            .defaultSystem("Bạn là trợ lý kỹ thuật. Trả lời bằng tiếng Việt, rõ ràng và súc tích.")
            .build();
    }

    public String ask(String question) {
        return chatClient.prompt()
            .user(question)
            .call()
            .content();
    }
}
```

`ChatClient` là API Java phía ứng dụng. Khi gọi `.call()`, client sử dụng `ChatModel` được cấu hình bởi Ollama integration. Provider integration chuyển prompt thành request HTTP tới Ollama và chuyển response về kiểu dữ liệu Spring AI.

### 5.2. Tạo REST endpoint để thử

Có thể thêm controller đơn giản để gửi câu hỏi từ HTTP client:

```java
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/local-ai")
public class LocalAssistantController {

    private final LocalAssistantService assistant;

    public LocalAssistantController(LocalAssistantService assistant) {
        this.assistant = assistant;
    }

    @PostMapping
    public AnswerResponse ask(@RequestBody AskRequest request) {
        return new AnswerResponse(assistant.ask(request.question()));
    }

    public record AskRequest(String question) { }
    public record AnswerResponse(String answer) { }
}
```

Ví dụ request khi ứng dụng đang chạy ở cổng 8080:

```powershell
$body = @{ question = 'Model cục bộ khác API cloud ở điểm nào?' } | ConvertTo-Json

Invoke-RestMethod -Method Post `
    -Uri 'http://localhost:8080/api/local-ai' `
    -ContentType 'application/json' `
    -Body $body
```

Response sẽ có trường `answer` chứa nội dung do model cục bộ sinh ra. Lần gọi đầu tiên có thể chậm hơn do runtime cần nạp model vào bộ nhớ; các lần sau có thể nhanh hơn nếu model vẫn được giữ trong bộ nhớ.

### 5.3. Gọi ChatModel trực tiếp khi cần response đầy đủ

Khi muốn đọc metadata thay vì chỉ lấy text, có thể inject `ChatModel` và làm việc với `Prompt` cùng `ChatResponse`:

```java
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class LocalModelDiagnostics {

    private final ChatModel chatModel;

    public LocalModelDiagnostics(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public ChatResponse inspect(String question) {
        return chatModel.call(new Prompt(question));
    }
}
```

Giữ `ChatResponse` cho phép kiểm tra generation và metadata mà provider trả về, chẳng hạn usage hoặc finish reason nếu có. Những trường này có thể thiếu hoặc khác nhau theo model và phiên bản integration. `ChatClient` thuận tiện cho luồng nghiệp vụ thông thường; `ChatModel` phù hợp khi cần thao tác ở mức thấp hơn.

## 6. Streaming với model cục bộ

Một số model và phiên bản Ollama integration hỗ trợ streaming. Với Spring AI, có thể dùng API streaming của `ChatClient` để nhận các phần nội dung dần dần:

```java
import reactor.core.publisher.Flux;

public Flux<String> streamAnswer(String question) {
    return chatClient.prompt()
        .user(question)
        .stream()
        .content();
}
```

Ứng dụng web có thể trả `Flux<String>` qua một endpoint streaming như Server-Sent Events, tùy cấu hình WebFlux hoặc MVC được dự án sử dụng. Hãy xác minh provider, model và starter đều hỗ trợ streaming trong phiên bản đang cài. Nếu chỉ cần kiểm tra tích hợp ban đầu, dùng `.call()` trước sẽ dễ chẩn đoán hơn.

Các chunk là phần nội dung chưa hoàn chỉnh. Chỉ xử lý kết quả cuối cùng sau khi luồng kết thúc; không thực thi tool call hoặc thay đổi dữ liệu nghiệp vụ dựa trên một phần output chưa được xác minh.

## 7. Cấu hình theo môi trường

Không nên buộc mọi môi trường dùng cùng một địa chỉ hoặc model. Có thể đặt cấu hình local trong file `application-local-ai.yml`:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_MODEL:llama3.2}
          temperature: 0.2
```

Chạy ứng dụng với profile tương ứng, ví dụ:

```powershell
.\mvnw spring-boot:run -Dspring-boot.run.profiles=local-ai
```

Hoặc đặt biến môi trường `OLLAMA_BASE_URL` và `OLLAMA_MODEL` trong môi trường chạy. Cách này giúp chuyển giữa các model hoặc runtime mà không sửa mã nguồn.

Trong triển khai thật, cần xác định rõ profile nào được phép dùng runtime local, runtime nội bộ hay provider cloud. Tránh để cấu hình local vô tình được kích hoạt ở môi trường production.

## 8. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Connection refused tới `localhost:11434` | Ollama chưa chạy hoặc sai host/port | Kiểm tra tiến trình Ollama và gọi `/api/tags` trực tiếp |
| Model not found | Chưa tải model hoặc sai tag | Chạy `ollama list`, sau đó `ollama pull` đúng tên |
| Spring Boot không tạo được `ChatModel` | Thiếu starter, dependency không đồng bộ hoặc auto-configuration không kích hoạt | Kiểm tra dependency tree, BOM và log khởi động |
| Gọi được Ollama bằng CLI nhưng ứng dụng timeout | Sai `base-url`, khác network namespace hoặc model tải chậm | Gọi API từ cùng môi trường chạy ứng dụng; tăng timeout phù hợp và đo thời gian nạp model |
| Model phản hồi rất chậm | Model quá lớn, thiếu RAM/VRAM, chạy CPU hoặc context dài | Thử model nhỏ hơn, giảm context và kiểm tra tài nguyên |
| Output không đúng kỳ vọng | Prompt chưa rõ, model không phù hợp hoặc cấu hình sampling | Thử prompt có ràng buộc cụ thể và đánh giá bằng bộ câu hỏi đại diện |
| Một số options không có tác dụng | Model hoặc Ollama không hỗ trợ tùy chọn đó | Đối chiếu options với tài liệu model/runtime và kiểm thử từng tham số |

Khi chẩn đoán, đi theo thứ tự: kiểm tra model bằng CLI, kiểm tra Ollama HTTP API, kiểm tra kết nối từ môi trường Spring Boot, sau đó mới kiểm tra cấu hình Spring AI và prompt. Cách chia lớp này giúp xác định điểm lỗi nhanh hơn.

Không retry liên tục khi runtime chưa sẵn sàng hoặc model không tồn tại. Với lỗi tạm thời, dùng retry có giới hạn và backoff; với lỗi cấu hình, sửa nguyên nhân trước.

## 9. Bảo mật và giới hạn khi chạy local

Chạy model trên máy riêng có thể giúp kiểm soát nơi xử lý prompt, nhưng không tự động làm hệ thống an toàn hoặc đáp ứng mọi yêu cầu dữ liệu.

- Giữ API Ollama trên loopback hoặc mạng nội bộ tin cậy. Không mở cổng runtime trực tiếp ra Internet nếu chưa có lớp xác thực, phân quyền và kiểm soát mạng phù hợp.
- Kiểm tra nguồn tải, giấy phép, phiên bản và nguồn gốc model trước khi sử dụng trong tổ chức hoặc phân phối sản phẩm.
- Không ghi prompt, response hoặc dữ liệu cá nhân vào log nếu không cần thiết; áp dụng che dữ liệu và thời hạn lưu phù hợp.
- Kiểm tra quyền người dùng trước khi lấy dữ liệu đưa vào prompt. Model local vẫn có thể tạo nội dung sai hoặc làm lộ dữ liệu được cung cấp trong context.
- Kiểm tra output và structured data theo schema cùng quy tắc nghiệp vụ trước khi lưu hoặc thực thi.
- Theo dõi RAM, VRAM, CPU, dung lượng đĩa, latency và số request đồng thời. Một máy cá nhân có thể không đáp ứng tải nhiều người dùng.

Cần phân biệt **local inference** với **hoàn toàn offline**. Tải model, cập nhật runtime hoặc lấy dependency Maven/Gradle có thể cần Internet. Nếu yêu cầu môi trường cách ly mạng, hãy chuẩn bị model, dependency, giấy phép và quy trình cập nhật trước khi ngắt kết nối.

## 10. Kiểm thử tích hợp

Không nên phụ thuộc vào Ollama đang chạy trong mọi unit test. Chia kiểm thử thành các lớp:

- **Unit test service**: mock `ChatModel` hoặc lớp bao nghiệp vụ để kiểm tra prompt, validation, xử lý lỗi và fallback.
- **Integration test với Ollama**: dùng profile riêng và runtime kiểm thử để xác minh starter, endpoint, model name và ánh xạ response.
- **Evaluation test**: chạy một tập câu hỏi đại diện, đánh giá tính đúng dữ kiện, ngôn ngữ, cấu trúc và độ an toàn thay vì so sánh chính xác từng từ.
- **Resilience test**: mô phỏng runtime dừng, timeout, model không tồn tại và response không hợp lệ.

Một bài test tích hợp có thể được bật có điều kiện bằng biến môi trường hoặc profile riêng để CI không vô tình phụ thuộc vào model đã cài trên máy lập trình viên. Nếu CI cần chạy test này, pipeline phải chủ động khởi tạo Ollama và tải model đã chọn.

Đầu ra model có tính không tất định. Kể cả cùng prompt và model, câu trả lời có thể khác nhau do sampling, phiên bản model hoặc runtime. Nên kiểm tra các tiêu chí như response không rỗng, schema hợp lệ, chứa dữ kiện bắt buộc và không vi phạm quy tắc nghiệp vụ.

## 11. Khi nào nên dùng model cục bộ?

Model local hữu ích khi cần học cách tích hợp, phát triển offline sau khi đã chuẩn bị tài nguyên, thử prompt với dữ liệu mẫu hoặc kiểm soát môi trường suy luận. Nó cũng có thể phù hợp với hệ thống nội bộ nếu tổ chức có đủ năng lực vận hành và model đáp ứng chất lượng.

Cần cân nhắc provider cloud khi cần model lớn hơn, năng lực chuyên biệt, throughput cao, SLA hoặc hạ tầng vận hành mà nhóm không muốn tự quản lý. Có thể thiết kế service nghiệp vụ phụ thuộc abstraction Spring AI để thay provider qua cấu hình/integration, nhưng phải đánh giá lại tính năng, chất lượng, chi phí, chính sách dữ liệu và cách xử lý lỗi.

## 12. Checklist hoàn thành bài thực hành

- [ ] Cài Ollama và xác nhận CLI hoạt động.
- [ ] Tải một model phù hợp tài nguyên máy.
- [ ] Chạy model bằng `ollama run` và nhận được câu trả lời.
- [ ] Gọi thành công `GET /api/tags` và `POST /api/chat` của Ollama.
- [ ] Thêm Spring AI Ollama starter và BOM tương thích.
- [ ] Cấu hình đúng base URL và model name.
- [ ] Gọi được model qua `ChatClient` từ service Spring Boot.
- [ ] Kiểm tra response, lỗi kết nối và thời gian phản hồi.
- [ ] Xác nhận cấu hình local không bị bật nhầm trong môi trường khác.

## Tự kiểm tra kiến thức

1. Ollama đảm nhiệm vai trò nào trong kiến trúc và model cục bộ nằm ở đâu?
2. Vì sao nên kiểm tra `/api/tags` và `/api/chat` trước khi chạy ứng dụng Spring Boot?
3. `spring.ai.ollama.base-url` và `spring.ai.ollama.chat.options.model` cấu hình hai thông tin gì?
4. Vì sao `localhost` có thể không trỏ tới máy host khi ứng dụng chạy trong Docker?
5. Khi CLI gọi được model nhưng Spring Boot timeout, bạn sẽ kiểm tra theo thứ tự nào?
6. Chạy local có đồng nghĩa hệ thống hoàn toàn offline và dữ liệu tự động an toàn không? Giải thích.

## Kết luận

Để chạy thử Spring AI với model cục bộ, hãy chuẩn bị Ollama, tải model phù hợp, xác minh API runtime, sau đó cấu hình Spring AI Ollama starter và gọi qua `ChatClient` hoặc `ChatModel`. Việc kiểm tra từng lớp giúp tách lỗi runtime, model, network và ứng dụng. Khi mở rộng từ máy phát triển sang môi trường dùng chung, cần đánh giá tài nguyên, bảo mật, giấy phép, tải đồng thời và chất lượng đầu ra.

## Tài liệu tham khảo

- [Ollama – Download](https://ollama.com/download)
- [Ollama – Documentation](https://docs.ollama.com/)
- [Ollama – API](https://docs.ollama.com/api)
- [Ollama – Model library](https://ollama.com/library)
- [Spring AI – Ollama Chat](https://docs.spring.io/spring-ai/reference/api/chat/ollama-chat.html)
- [Spring AI – Chat Model API](https://docs.spring.io/spring-ai/reference/api/chatmodel.html)
