# Thực hiện lời gọi đầu tiên và xác nhận kết nối

Sau khi thêm Spring AI vào ứng dụng Spring Boot, bước kiểm tra quan trọng nhất là gửi một yêu cầu hội thoại thật đến model đã cấu hình và nhận được phản hồi hợp lệ. Việc ứng dụng khởi động thành công chỉ chứng minh Spring context và các bean cần thiết có thể được tạo; nó chưa chứng minh API key đúng, endpoint truy cập được, model tồn tại hoặc provider chấp nhận request.

Bài học này thiết lập một lời gọi đầu tiên qua `ChatClient`, chỉ ra cách gọi cấp thấp hơn bằng `ChatModel`, và hướng dẫn xác nhận kết nối với provider từ xa hoặc runtime cục bộ. Các ví dụ dùng phong cách API của Spring AI 1.x. Tên starter, property và package cần được đối chiếu với phiên bản Spring AI tương thích với Spring Boot mà dự án đang sử dụng.

## 1. Chuẩn bị trước khi gọi model

Trước khi viết code, cần xác định bốn thông tin:

1. **Provider hoặc runtime:** ví dụ dịch vụ OpenAI từ xa hoặc Ollama chạy trong môi trường do đội ngũ quản lý.
2. **Model ID:** tên model mà tài khoản hoặc runtime thực sự có quyền sử dụng.
3. **Thông tin xác thực:** API key, token hoặc cơ chế xác thực phù hợp với provider.
4. **Địa chỉ endpoint và mạng:** ứng dụng có thể kết nối tới endpoint qua DNS, proxy, firewall và TLS hay không.

Không phải mọi model đều hỗ trợ cùng năng lực. Với lời gọi đầu tiên, hãy chọn model hội thoại có hỗ trợ văn bản và dùng prompt đơn giản. Các năng lực như streaming, tool calling, JSON schema hoặc hình ảnh có thể được kiểm tra ở các bài tiếp theo.

## 2. Thêm dependency Spring AI

Spring AI cung cấp starter riêng cho từng provider. Dùng Spring AI BOM để quản lý phiên bản các module đồng bộ thay vì tự chọn phiên bản độc lập cho từng dependency.

Ví dụ Maven cho ứng dụng sử dụng OpenAI:

```xml
<properties>
    <spring-ai.version>1.0.0</spring-ai.version>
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
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
```

`1.0.0` ở đây là phiên bản minh họa cho dòng Spring AI 1.x. Hãy chọn bản Spring AI được hỗ trợ bởi phiên bản Spring Boot của dự án và kiểm tra hướng dẫn migration nếu nâng cấp từ milestone hoặc release train cũ. Một số bản cũ dùng tên artifact khác, nên không sao chép dependency giữa các phiên bản mà không kiểm tra.

Nếu sử dụng Ollama, thay starter OpenAI bằng starter tương ứng:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
```

Chỉ thêm những starter cần thiết cho ứng dụng. Nếu có nhiều provider cùng tạo bean `ChatModel`, cần xác định rõ bean nào được inject hoặc giới hạn cấu hình bằng profile. Không để việc chọn model phụ thuộc vào thứ tự khởi tạo bean.

## 3. Cấu hình provider từ xa

Với OpenAI starter, cấu hình API key và model trong `application.yml`:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Các placeholder buộc môi trường triển khai cung cấp giá trị. Nếu thiếu biến, Spring Boot có thể báo lỗi khi nạp cấu hình hoặc khi khởi tạo thành phần cần dùng giá trị đó, tùy cách property được bind. Không ghi API key trực tiếp vào file cấu hình được commit, mã nguồn, ảnh container hoặc log.

Đặt biến môi trường trước khi chạy ứng dụng. Ví dụ trong PowerShell:

```powershell
$env:OPENAI_API_KEY = "<api-key-cua-ban>"
$env:OPENAI_CHAT_MODEL = "<model-id-duoc-cap-quyen>"
./mvnw spring-boot:run
```

Trong shell kiểu Bash:

```bash
export OPENAI_API_KEY="<api-key-cua-ban>"
export OPENAI_CHAT_MODEL="<model-id-duoc-cap-quyen>"
./mvnw spring-boot:run
```

Thay placeholder bằng giá trị được cấp qua kênh quản lý secret của tổ chức. Lệnh gán biến theo cách trên chỉ áp dụng cho phiên shell hiện tại. Với môi trường triển khai, nên dùng secret manager hoặc cơ chế inject secret của nền tảng; tránh đưa key vào tham số dòng lệnh được ghi lại trong lịch sử hoặc pipeline log.

## 4. Cấu hình runtime cục bộ với Ollama

Nếu muốn chạy model trong môi trường do tổ chức quản lý, có thể dùng Ollama làm ví dụ về runtime cung cấp HTTP API. Cần cài và khởi động Ollama, sau đó tải model tương thích với tài nguyên máy.

```bash
ollama pull llama3.2
ollama serve
```

Thông thường API của Ollama lắng nghe tại `http://localhost:11434`. Cấu hình Spring AI:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

Nếu ứng dụng và Ollama chạy trong hai container riêng, `localhost` bên trong container ứng dụng trỏ về chính container ứng dụng. Khi đó, hãy dùng hostname của service Ollama trong cùng network, ví dụ `http://ollama:11434`, và bảo đảm cổng được truy cập theo chính sách mạng. Model phải được tải trong runtime mà ứng dụng đang gọi; model có trên máy phát triển không có nghĩa nó đã tồn tại trên máy chủ khác.

## 5. Tạo lời gọi đầu tiên bằng ChatClient

`ChatClient` là API fluent phù hợp cho phần lớn luồng hội thoại trong ứng dụng. Starter provider thường tự cấu hình `ChatClient.Builder` dựa trên `ChatModel` được tạo từ cấu hình. Có thể inject builder vào service và tạo client:

```java
package com.example.ai;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AiChatService {

    private final ChatClient chatClient;

    public AiChatService(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String ask(String message) {
        return chatClient.prompt()
            .system("Bạn là trợ lý kỹ thuật. Trả lời ngắn gọn bằng tiếng Việt.")
            .user(message)
            .call()
            .content();
    }
}
```

Chuỗi thao tác thể hiện rõ từng bước:

- `prompt()` bắt đầu xây dựng yêu cầu.
- `system(...)` đặt chỉ dẫn hệ thống cho lần gọi.
- `user(...)` thêm nội dung người dùng.
- `call()` thực hiện lời gọi đồng bộ tới model.
- `content()` lấy phần nội dung văn bản của phản hồi.

Lời gọi `call()` có thể chờ mạng và model xử lý trong một khoảng thời gian đáng kể. Không nên gọi nó trên luồng xử lý nhạy cảm với độ trễ nếu chưa thiết kế timeout, giới hạn đồng thời và cơ chế xử lý lỗi phù hợp.

### 5.1. Tạo endpoint kiểm tra trong môi trường phát triển

Để kiểm tra từ bên ngoài ứng dụng, có thể tạo một endpoint POST nhỏ. Giữ endpoint này sau cơ chế xác thực phù hợp và chỉ bật trong môi trường phát triển hoặc môi trường kiểm thử.

```java
package com.example.ai;

public record ChatRequest(String message) {
}
```

```java
package com.example.ai;

public record ChatReply(String content) {
}
```

```java
package com.example.ai;

import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/ai")
public class AiChatController {

    private final AiChatService aiChatService;

    public AiChatController(AiChatService aiChatService) {
        this.aiChatService = aiChatService;
    }

    @PostMapping("/chat")
    public ChatReply chat(@RequestBody ChatRequest request) {
        if (request.message() == null || request.message().isBlank()) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "message must not be blank");
        }

        return new ChatReply(aiChatService.ask(request.message()));
    }
}
```

Gửi request thử bằng curl:

```bash
curl -X POST http://localhost:8080/api/ai/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Hãy trả lời đúng một từ: READY"}'
```

Nếu kết nối và cấu hình đúng, response JSON sẽ chứa trường `content` với nội dung do model sinh. Không nên kiểm tra bằng cách yêu cầu nội dung phải bằng chính xác `READY` trong mọi tình huống; model có thể thêm dấu câu hoặc diễn đạt khác. Với smoke test, chỉ cần xác nhận response có nội dung không rỗng và request hoàn tất thành công.

Endpoint minh họa này chưa phải API sản phẩm hoàn chỉnh. Trước khi triển khai, cần bổ sung xác thực, phân quyền, giới hạn kích thước request, rate limit, timeout và xử lý lỗi thống nhất. Không để người dùng ẩn danh sử dụng endpoint tạo chi phí từ provider.

## 6. Gọi cấp thấp bằng ChatModel và đọc ChatResponse

Khi cần truy cập trực tiếp phản hồi và metadata, có thể inject `ChatModel`. `Prompt` đóng gói message gửi đi; `ChatResponse` chứa kết quả và thông tin phản hồi do provider hỗ trợ.

```java
package com.example.ai;

import java.util.List;

import org.springframework.ai.chat.messages.SystemMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.chat.model.ChatResponse;
import org.springframework.ai.chat.prompt.Prompt;
import org.springframework.stereotype.Service;

@Service
public class LowLevelAiChatService {

    private final ChatModel chatModel;

    public LowLevelAiChatService(ChatModel chatModel) {
        this.chatModel = chatModel;
    }

    public String ask(String question) {
        Prompt prompt = new Prompt(List.of(
            new SystemMessage("Trả lời bằng tiếng Việt."),
            new UserMessage(question)
        ));

        ChatResponse response = chatModel.call(prompt);
        return response.getResult().getOutput().getText();
    }
}
```

Trong ví dụ này, ứng dụng tự tạo message và `Prompt`, sau đó gọi `ChatModel.call(...)`. Khi cần quan sát metadata, có thể giữ lại `ChatResponse` và đọc phần metadata tương ứng với API của phiên bản đang dùng. Một số provider không trả đủ usage hoặc thông tin kết thúc; không được giả định mọi trường đều có mặt.

`ChatClient` và `ChatModel` thường dùng chung model được Spring AI cấu hình. Chọn `ChatClient` khi muốn code ngắn gọn và dễ ghép template, advisor hoặc chuyển đổi kết quả. Chọn `ChatModel` khi cần kiểm soát trực tiếp `Prompt`, `ChatResponse` hoặc xử lý ở mức thấp hơn.

## 7. Xác nhận kết nối đúng cách

Một lần gọi thành công đến model đã kiểm tra được nhiều thành phần cùng lúc: ứng dụng đã nạp cấu hình, bean model được tạo, thông tin xác thực được chấp nhận, endpoint truy cập được, model có thể xử lý request và response được adapter chuyển đổi thành công.

Hãy kiểm tra theo thứ tự:

1. **Ứng dụng khởi động:** Spring Boot nạp đúng profile và tạo được bean `ChatClient.Builder` hoặc `ChatModel`.
2. **Cấu hình đã được cung cấp:** biến môi trường có mặt trong đúng tiến trình chạy ứng dụng; model ID và endpoint đúng với provider.
3. **Endpoint có thể truy cập:** DNS, proxy, firewall, TLS và mạng container cho phép kết nối.
4. **Request thực tế hoàn tất:** gọi endpoint thử hoặc integration test và nhận response không rỗng.
5. **Phản hồi được ứng dụng xử lý:** controller trả đúng HTTP status và response body, không làm lộ secret hoặc nội dung nội bộ ngoài dự kiến.

Không nên xem health check của ứng dụng là bằng chứng tuyệt đối rằng model sẵn sàng. Liveness thường chỉ nên xác nhận tiến trình còn sống. Readiness có thể kiểm tra dependency theo chính sách vận hành, nhưng việc gọi model ở mỗi lần health check có thể tốn chi phí, tiêu thụ quota hoặc làm tăng tải. Nếu cần probe model, hãy dùng kiểm tra riêng với tần suất giới hạn và timeout ngắn.

### 7.1. Smoke test có kiểm soát

Có thể tạo một integration test chỉ chạy khi môi trường đã cấu hình credential. Ví dụ:

```java
package com.example.ai;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Tag("integration")
@EnabledIfEnvironmentVariable(named = "OPENAI_API_KEY", matches = ".+")
class AiChatServiceIT {

    @Autowired
    private AiChatService aiChatService;

    @Test
    void shouldReachConfiguredModel() {
        String answer = aiChatService.ask("Trả lời ngắn gọn bằng tiếng Việt.");

        assertThat(answer).isNotBlank();
    }
}
```

Đây là kiểm thử tích hợp thực sự: nó gửi request đến provider và có thể phát sinh chi phí hoặc tiêu thụ quota. Hãy gắn tag riêng, chạy có chủ đích trong môi trường phù hợp và không đưa API key vào source control. Khi kiểm thử model cục bộ, dùng điều kiện môi trường tương ứng và bảo đảm runtime đã chạy cùng model cần thiết.

## 8. Đọc lỗi khi kết nối thất bại

Khi request không thành công, hãy phân loại lỗi theo tầng thay vì chỉ tăng timeout hoặc đổi model ngẫu nhiên.

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Không tạo được bean `ChatModel` hoặc `ChatClient.Builder` | Thiếu starter, lệch phiên bản, auto-configuration không được kích hoạt hoặc nhiều bean xung đột | Kiểm tra dependency tree, BOM, profile và thông báo khởi động |
| Thiếu API key hoặc lỗi xác thực `401` | Biến môi trường chưa được truyền vào tiến trình, key sai hoặc đã hết hiệu lực | Kiểm tra tên biến và secret injection; không in giá trị key ra log |
| Lỗi quyền `403` | Tài khoản hoặc key không có quyền dùng model/project/endpoint | Kiểm tra quyền của tài khoản và chính sách provider |
| Model không tồn tại hoặc không được hỗ trợ | Model ID sai, chưa được cấp quyền hoặc không khả dụng ở endpoint đó | Đối chiếu model ID và quyền sử dụng với provider |
| `429` hoặc lỗi quota | Vượt giới hạn tốc độ, hạn mức hoặc số dư | Kiểm tra quota, giới hạn đồng thời và chính sách retry |
| Timeout, DNS hoặc lỗi TLS | Endpoint sai, mạng bị chặn, proxy hoặc chứng chỉ không hợp lệ | Kiểm tra URL, DNS, proxy, firewall và trust store từ môi trường chạy ứng dụng |
| Ollama không phản hồi | Runtime chưa chạy, sai base URL hoặc model chưa được tải | Kiểm tra tiến trình, endpoint và danh sách model trong đúng runtime |
| Response rỗng hoặc lỗi chuyển đổi | Provider trả nội dung khác dự kiến, model bị giới hạn hoặc adapter không tương thích | Ghi nhận status và metadata an toàn; kiểm tra model, token limit và phiên bản starter |

Một số nguyên tắc xử lý lỗi:

- Không retry lỗi xác thực, lỗi cấu hình hoặc model ID không hợp lệ theo vòng lặp vô hạn.
- Với lỗi tạm thời như giới hạn tốc độ hoặc dịch vụ bận, chỉ retry có giới hạn và dùng backoff; tôn trọng thông tin retry từ provider nếu có.
- Đặt timeout phù hợp và giới hạn số request đồng thời để một provider chậm không làm cạn thread hoặc hàng đợi của ứng dụng.
- Trả lỗi đã chuẩn hóa cho client; không trả nguyên stack trace, API key, header xác thực hoặc response nội bộ của provider.
- Ghi log correlation ID, provider, model, thời gian, loại lỗi và status cần thiết; che prompt, dữ liệu cá nhân và secret.

## 9. Checklist trước khi coi kết nối đã sẵn sàng

- [ ] Phiên bản Spring Boot và Spring AI tương thích; starter được quản lý bằng BOM.
- [ ] Đã chọn đúng provider/runtime và model ID có quyền sử dụng.
- [ ] Credential được inject qua biến môi trường hoặc secret manager, không nằm trong mã nguồn.
- [ ] Endpoint truy cập được từ chính môi trường chạy ứng dụng.
- [ ] Một lời gọi thật qua `ChatClient` hoặc `ChatModel` trả về nội dung hợp lệ.
- [ ] Ứng dụng có timeout, giới hạn tải và cách xử lý lỗi provider.
- [ ] Endpoint kiểm tra được bảo vệ và không tạo chi phí ngoài dự kiến.
- [ ] Log và telemetry không làm lộ credential hoặc dữ liệu nhạy cảm.

Khi các bước này hoàn tất, ứng dụng đã có đường kết nối cơ bản đến model. Đây là nền tảng để tiếp tục xây dựng prompt template, streaming, structured output, đa phương thức và các luồng AI phức tạp hơn. Mỗi năng lực bổ sung cần được kiểm tra riêng vì một kết nối hội thoại văn bản thành công chưa chứng minh provider hỗ trợ tất cả tính năng.
