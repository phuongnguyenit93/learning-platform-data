# Gọi mô hình qua DashScope từ ứng dụng Java

> **Chương:** AI và machine learning  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Bối cảnh:** Xây dựng ứng dụng Java/Spring Boot gọi mô hình trên Alibaba Cloud Model Studio (DashScope), sau đó triển khai an toàn trên ECS hoặc Container Service for Kubernetes (ACK).

## 1. Vì sao ứng dụng Java cần DashScope?

Trong các ứng dụng nghiệp vụ, nhu cầu AI thường xuất hiện ở những bước đã có dữ liệu: tóm tắt phiếu hỗ trợ khách hàng, phân loại yêu cầu, trích xuất thông tin từ tài liệu, hỗ trợ tìm kiếm kiến thức, tạo mô tả sản phẩm hoặc giải thích cảnh báo hệ thống. Ứng dụng Java tiếp nhận HTTP request, kiểm tra quyền và dữ liệu đầu vào, gọi mô hình thông qua API, rồi kiểm tra và trả kết quả về cho người dùng.

**DashScope** là giao diện gọi mô hình của Alibaba Cloud Model Studio. Người học module **CLOUD_PROVIDERS_ALIBABA** đã tiếp cận nền tảng Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container và giám sát; ở đây ta nối các thành phần đó với khả năng suy luận (inference) của mô hình. Ví dụ: backend Spring Boot chạy trên ACK đọc nội dung phiếu hỗ trợ từ cơ sở dữ liệu, gọi Qwen qua HTTPS, lưu bản nháp câu trả lời và ghi nhận lượng token tiêu thụ.

Bài học tập trung vào **gọi mô hình đã được cung cấp qua API**; đây không phải hướng dẫn tự huấn luyện mô hình hoặc tạo cụm GPU. Sau khi học, bạn có thể:

1. Phân biệt giao thức DashScope native và giao thức OpenAI-compatible của Model Studio.
2. Tạo API Key đúng workspace/region, cấu hình endpoint và gọi thử bằng HTTP.
3. Tích hợp Java 17 và Spring Boot với mô hình Qwen, đọc nội dung và token usage.
4. Hiểu streaming, hội thoại nhiều lượt, kết quả có cấu trúc và giới hạn API.
5. Thiết kế timeout, retry, bảo mật khóa, quan sát, kiểm soát chi phí và triển khai lên Alibaba Cloud.

~~~mermaid
flowchart LR
    U["Người dùng / client"] --> API["Spring Boot REST API"]
    API --> VAL["Xác thực, kiểm tra dữ liệu, quota"]
    VAL --> GW["DashScope gateway (Java)"]
    GW -->|"HTTPS + API Key"| MS["Alibaba Cloud Model Studio / Qwen"]
    MS -->|"answer + usage + request id"| GW
    GW --> OBS["Metrics / logs / tracing"]
    GW --> API
    API --> U
~~~

**Điểm cần nhớ:** mô hình trả về nội dung do AI sinh ra, có thể sai hoặc thay đổi giữa các lần gọi. Ứng dụng phải xác thực đầu vào, giới hạn chi phí, kiểm tra đầu ra, và quyết định có cho phép nội dung đó tác động tới nghiệp vụ hay không.

## 2. Hai giao thức gọi mô hình từ Java

Model Studio cung cấp hai cách tích hợp phổ biến. Cả hai đều thực hiện yêu cầu qua HTTPS nhưng **đường dẫn API và cấu trúc payload khác nhau**.

| Tiêu chí | OpenAI-compatible Chat Completions | DashScope native |
|---|---|---|
| Đường dẫn cơ bản | /compatible-mode/v1/chat/completions | /api/v1/services/aigc/text-generation/generation (với API text tương ứng) |
| Đầu vào hội thoại | messages với role/content ở cấp đầu | model, input.messages, parameters tùy thao tác |
| Thư viện Java | java.net.http, Spring RestClient hoặc SDK tương thích | DashScope Java SDK hoặc HTTP client |
| Đầu ra | choices[].message.content, usage | output.choices, usage theo cấu trúc native |
| Streaming | stream=true, nhận sự kiện SSE | Java SDK streamCall hoặc header/parameter streaming native |
| Nên chọn khi | Ứng dụng muốn giao diện chat phổ biến, dễ thay đổi client | Cần tính năng đặc thù DashScope hoặc ví dụ native theo tài liệu Model Studio |

Trong bài, ví dụ **Spring Boot chính** sử dụng OpenAI-compatible vì cấu trúc đơn giản, dễ quan sát và không cần SDK AI chuyên biệt. Phần sau có ví dụ **DashScope Java SDK native** để bạn biết cách chuyển hướng khi cần tính năng của giao thức đó.

**Không ghép lẫn URL:** nếu dùng API compatible, URL phải kết thúc bằng /compatible-mode/v1 trước khi thêm /chat/completions. Nếu dùng native SDK, base URL kết thúc bằng /api/v1. Gửi payload của giao thức này sang endpoint của giao thức kia thường dẫn đến 400 hoặc 404.

### 2.1. Endpoint theo region và workspace

Với endpoint workspace-specific của Model Studio, URL tham chiếu gồm:

| Region | Base URL cho OpenAI-compatible |
|---|---|
| Singapore | https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1 |
| China (Beijing) | https://{WorkspaceId}.cn-beijing.maas.aliyuncs.com/compatible-mode/v1 |
| US (Virginia) | https://{WorkspaceId}.us-east-1.maas.aliyuncs.com/compatible-mode/v1 |
| Hong Kong (China) | https://{WorkspaceId}.cn-hongkong.maas.aliyuncs.com/compatible-mode/v1 |
| Japan (Tokyo) | https://{WorkspaceId}.ap-northeast-1.maas.aliyuncs.com/compatible-mode/v1 |

Thay **{WorkspaceId}** bằng ID thực của workspace trên Model Studio. Tùy thời điểm và region, danh sách model và endpoint được hỗ trợ có thể khác nhau; hãy đối chiếu tài liệu đang áp dụng ở workspace của bạn. Một số tên miền DashScope cũ vẫn có thể hoạt động, nhưng tài liệu Model Studio khuyến nghị dùng endpoint workspace-specific. Với Frankfurt (Germany), tài liệu API cũng có endpoint dạng eu-central-1.maas.aliyuncs.com; kiểm tra khả năng hỗ trợ model trước khi chọn.

**API Key gắn với region.** Khóa được tạo ở Singapore không dùng tùy ý với endpoint Beijing. Nếu workspace là workspace phụ, model còn phải được cấp quyền gọi trong workspace đó. Địa chỉ region, quyền model và danh sách model cần được kiểm tra cùng nhau.

### 2.2. Chọn model

Ví dụ dùng **qwen-plus** là tên model minh họa phổ biến cho tác vụ văn bản. Hãy xác nhận model hiện được hỗ trợ trong region, workspace và giao thức bạn chọn, vì tên model, bản phát hành, cửa sổ ngữ cảnh, hỗ trợ streaming hoặc tính năng đặc biệt có thể thay đổi.

Các nhóm nhu cầu:

- Trả lời, phân loại, tóm tắt văn bản: một model ngôn ngữ hỗ trợ text/chat, chẳng hạn Qwen.
- Ảnh và tài liệu nhiều phương thức: model có khả năng vision và cấu trúc content tương ứng.
- Trích xuất dữ liệu nghiêm ngặt: model có hỗ trợ structured output, cùng xác minh JSON Schema ở phía Java.
- Ứng dụng cần độ trễ thấp hoặc chi phí thấp: benchmark các model phù hợp trong chính workload, không kết luận chỉ từ tên model.

Không giả định mọi model trên Model Studio đều hỗ trợ cả hai giao thức hoặc mọi tham số giống nhau.

## 3. Chuẩn bị tài khoản, khóa và môi trường

### 3.1. Điều kiện ban đầu

Cần có tài khoản Alibaba Cloud với quyền truy cập Model Studio, workspace đã kích hoạt, khả năng thanh toán/quota và một API Key được tạo trong **đúng region**. Đây là **Model Studio API Key** dạng một chuỗi bí mật, khác với cặp RAM AccessKeyId/AccessKeySecret dùng để gọi Alibaba Cloud OpenAPI.

Các bước thiết lập:

1. Chọn region của Model Studio phù hợp với yêu cầu triển khai, quyền dữ liệu, khả năng model và độ trễ mạng.
2. Tại Model Studio, mở trang quản lý API Key; chọn workspace và tạo khóa có quyền cần thiết.
3. Lưu khóa vào nơi quản lý secret. Không đưa khóa vào source, Dockerfile, URL, repository, ảnh chụp màn hình hay log.
4. Lấy Workspace ID và cấu hình base URL workspace-specific cho cùng region.
5. Chọn model còn được hỗ trợ và kiểm tra quota, chính sách giá và yêu cầu truy cập mạng.

Các biến môi trường sử dụng trong bài:

| Biến | Giá trị mẫu | Vai trò |
|---|---|---|
| DASHSCOPE_API_KEY | Giá trị secret lấy từ Model Studio | Authorization Bearer |
| DASHSCOPE_BASE_URL | https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1 | Base URL cho compatible API |
| DASHSCOPE_MODEL | qwen-plus | Model để gọi |
| DASHSCOPE_NATIVE_BASE_URL | https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/api/v1 | Chỉ cho ví dụ native Java SDK |

Với môi trường phát triển, đưa biến vào cấu hình chạy của IDE hoặc secret của terminal; với môi trường ECS/ACK, cấu hình từ secret manager hay Kubernetes Secret. Đừng lưu giá trị khóa thật vào application.yml hoặc commit file .env lên Git.

### 3.2. Kiểm tra API bằng curl

Ví dụ sau giả định bạn đã khai báo **DASHSCOPE_API_KEY** và **DASHSCOPE_BASE_URL** trong shell. Dùng cú pháp Bash/Linux/macOS; PowerShell cần cách tham chiếu biến khác.

~~~bash
curl --request POST \
  --url "$DASHSCOPE_BASE_URL/chat/completions" \
  --header "Authorization: Bearer $DASHSCOPE_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "model": "qwen-plus",
    "messages": [
      {"role": "system", "content": "Bạn là trợ lý kỹ thuật. Trả lời ngắn gọn bằng tiếng Việt."},
      {"role": "user", "content": "Giải thích vai trò của VPC trên Alibaba Cloud trong hai câu."}
    ],
    "stream": false
  }'
~~~

Đây là **yêu cầu có thể phát sinh chi phí** theo chính sách Model Studio, ngay cả khi chỉ dùng thử. Nếu shell dùng Windows PowerShell, có thể dùng Invoke-RestMethod với Body là JSON và header Authorization lấy từ biến môi trường; PowerShell 5.1 còn dùng tên curl như alias của Invoke-WebRequest nên cần phân biệt với curl.exe.

Phản hồi HTTP 200 thường có dạng rút gọn sau (nội dung và số token chỉ minh họa):

~~~json
{
  "id": "chatcmpl-example",
  "model": "qwen-plus",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "VPC tạo mạng riêng ảo để cô lập và quản lý tài nguyên ..."
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 48,
    "completion_tokens": 29,
    "total_tokens": 77
  }
}
~~~

Đọc kết quả từ **choices[0].message.content**, không lấy trực tiếp toàn bộ body làm câu trả lời. Sử dụng **usage** để theo dõi tiêu thụ token và **finish_reason** để phát hiện dừng vì giới hạn độ dài hoặc tool calling. Không bảo đảm mọi model luôn trả đủ cùng một tập trường; luôn xử lý trường thiếu/null.

## 4. Tích hợp với Spring Boot bằng RestClient

Đây là ví dụ nghiệp vụ: REST API của ứng dụng nhận prompt từ client, gọi qwen-plus, trả text và token usage. Chọn **Java 17 trở lên, Spring Boot 3.2+** để có RestClient, sử dụng Maven dependency management của Spring Boot. Không cần cấu hình AWS/Aliyun RAM AccessKey cho request này vì Model Studio xác thực bằng API Key riêng.

### 4.1. Dependency

Một dự án Spring Boot thông thường cần các starter:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

Ví dụ này giả định dự án đã có Spring Boot parent/BOM quản lý version. Starter web cung cấp Jackson để giải mã JSON về JsonNode.

### 4.2. Viết gateway gọi model

Tạo lớp **QwenService.java** trong package của ứng dụng:

~~~java
package com.example.ai;

import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class QwenService {

    private final RestClient restClient;
    private final URI chatCompletions;
    private final String model;

    public QwenService(RestClient.Builder builder) {
        String baseUrl = requiredEnv("DASHSCOPE_BASE_URL");
        if (!baseUrl.startsWith("https://")
                || !baseUrl.endsWith("/compatible-mode/v1")) {
            throw new IllegalArgumentException("DASHSCOPE_BASE_URL không hợp lệ");
        }

        this.chatCompletions = URI.create(baseUrl + "/chat/completions");
        this.model = System.getenv()
                .getOrDefault("DASHSCOPE_MODEL", "qwen-plus");

        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(httpClient);
        factory.setReadTimeout(Duration.ofSeconds(45));

        this.restClient = builder
                .requestFactory(factory)
                .defaultHeader(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer " + requiredEnv("DASHSCOPE_API_KEY"))
                .build();
    }

    public Answer ask(String prompt) {
        if (prompt == null || prompt.isBlank()) {
            throw new IllegalArgumentException("Prompt không được rỗng");
        }

        Map<String, Object> body = Map.of(
                "model", model,
                "messages", List.of(
                        Map.of(
                                "role", "system",
                                "content", "Bạn là trợ lý kỹ thuật. "
                                        + "Trả lời chính xác bằng tiếng Việt."),
                        Map.of("role", "user", "content", prompt)),
                "stream", false
        );

        JsonNode root = restClient.post()
                .uri(chatCompletions)
                .contentType(MediaType.APPLICATION_JSON)
                .body(body)
                .retrieve()
                .body(JsonNode.class);

        if (root == null) {
            throw new IllegalStateException("Phản hồi model rỗng");
        }

        String answer = root.path("choices")
                .path(0)
                .path("message")
                .path("content")
                .asText(null);

        if (answer == null || answer.isBlank()) {
            throw new IllegalStateException(
                    "Không có nội dung trả lời trong choices[0]");
        }

        JsonNode usage = root.path("usage");
        return new Answer(
                answer,
                root.path("model").asText(model),
                usage.path("prompt_tokens").asInt(-1),
                usage.path("completion_tokens").asInt(-1)
        );
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Thiếu biến môi trường " + name);
        }
        return value;
    }

    public record Answer(
            String text,
            String model,
            int promptTokens,
            int completionTokens) {
    }
}
~~~

Điểm thiết kế:

- RestClient gọi **POST**, mã hóa Map thành JSON và đọc JSON trả về bằng Jackson.
- URL, tên model và khóa được lấy từ môi trường để thay đổi theo workspace mà không phải build lại ứng dụng.
- Timeout kết nối 5 giây và timeout đọc 45 giây là **giá trị minh họa**: đo P95/P99 thực tế rồi chọn SLO/timeout phù hợp.
- Lớp có phản hồi rõ ràng khi thiếu nội dung trả lời, không giả định luôn có một choice hợp lệ.
- Số token bằng -1 biểu thị usage không có trong phản hồi; không diễn giải -1 thành số token đã tiêu thụ.
- Mẫu chỉ xử lý **text và non-streaming**. Model có tool call, phản hồi reasoning hoặc nội dung đa phương thức cần một cấu trúc xử lý riêng.

Để tăng độ bền trong production, cần phân loại lỗi HTTP và áp dụng retry ở tầng gateway, như phần 8. Việc giữ API Key trong bộ nhớ tiến trình cần được kết hợp với cơ chế luân chuyển secret/restart khi khóa thay đổi.

### 4.3. Mở endpoint cho ứng dụng

Tạo lớp **AiController.java**:

~~~java
package com.example.ai;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/ai")
public class AiController {

    private final QwenService qwenService;

    public AiController(QwenService qwenService) {
        this.qwenService = qwenService;
    }

    @PostMapping("/chat")
    public QwenService.Answer chat(
            @Valid @RequestBody ChatRequest request) {
        return qwenService.ask(request.prompt());
    }

    public record ChatRequest(
            @NotBlank @Size(max = 4000) String prompt) {
    }
}
~~~

Nếu lớp chính **@SpringBootApplication** ở package com.example hoặc com.example.ai (hoặc cấu hình component scan bao phủ chúng), Spring Boot tự phát hiện service và controller.

Gọi thử HTTP API của ứng dụng:

~~~bash
curl --request POST \
  --url "http://localhost:8080/api/ai/chat" \
  --header "Content-Type: application/json" \
  --data '{"prompt":"Tóm tắt ba lợi ích của Alibaba Cloud OSS."}'
~~~

Lúc này luồng dữ liệu đi qua hai HTTP request khác nhau: **client → API Spring Boot → Model Studio**. Trong môi trường thật, bắt buộc xác thực người dùng trước khi cho phép gọi endpoint AI, giới hạn số lần gọi và không để công khai một proxy AI vô hạn.

### 4.4. Xử lý lỗi upstream tại biên API

RestClient mặc định ném **RestClientResponseException** đối với nhiều lỗi HTTP 4xx/5xx. Controller không nên gửi nguyên thông báo upstream hoặc toàn bộ request đến client, vì có thể lộ cấu hình hay nội dung nhạy cảm.

Ví dụ một response an toàn, dùng cho bước đầu:

~~~java
package com.example.ai;

import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.client.RestClientResponseException;

@RestControllerAdvice
public class AiErrorHandler {

    @ExceptionHandler(RestClientResponseException.class)
    public ResponseEntity<Map<String, String>> upstreamError(
            RestClientResponseException exception) {
        // Production: ghi status, requestId và traceId bằng logger an toàn.
        // Không log khóa và prompt nguyên văn.
        return ResponseEntity.status(HttpStatus.BAD_GATEWAY)
                .body(Map.of("error", "MODEL_UPSTREAM_ERROR"));
    }
}
~~~

Ví dụ trên chủ ý tối giản và **quy về HTTP 502** cho mọi lỗi HTTP do Model Studio trả ra. Bản production nên ánh xạ 429 thành lỗi giới hạn tần suất của chính hệ thống, 503 thành lỗi tạm thời, 400 thành lỗi cấu hình hoặc đầu vào tùy tình huống; ngoài ra cần xử lý timeout và lỗi mạng.

## 5. Gọi bằng DashScope Java SDK native

Nếu cần gọi native API hoặc sử dụng tính năng dành riêng cho DashScope, chọn **DashScope SDK for Java** với dependency Maven **com.alibaba:dashscope-sdk-java** theo phiên bản được tài liệu Model Studio hiện hành hỗ trợ. Khóa API vẫn là **DASHSCOPE_API_KEY**, nhưng endpoint SDK native phải ở dạng **.../api/v1** thay vì **.../compatible-mode/v1**.

Ví dụ sau là một file Java độc lập (giả định đã thêm SDK đúng phiên bản vào Maven). Hàm main gọi đồng bộ một lượt chat:

~~~java
import com.alibaba.dashscope.aigc.generation.Generation;
import com.alibaba.dashscope.aigc.generation.GenerationParam;
import com.alibaba.dashscope.aigc.generation.GenerationResult;
import com.alibaba.dashscope.common.Message;
import com.alibaba.dashscope.common.Role;
import com.alibaba.dashscope.protocol.Protocol;
import java.util.List;

public class DashScopeNativeExample {

    public static void main(String[] args) throws Exception {
        // Ví dụ base URL trong env:
        // https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/api/v1
        String nativeBase = System.getenv("DASHSCOPE_NATIVE_BASE_URL");
        String apiKey = System.getenv("DASHSCOPE_API_KEY");
        if (nativeBase == null || apiKey == null) {
            throw new IllegalStateException("Thiếu cấu hình DashScope");
        }

        Generation generation =
                new Generation(Protocol.HTTP.getValue(), nativeBase);

        Message system = Message.builder()
                .role(Role.SYSTEM.getValue())
                .content("Trả lời ngắn gọn bằng tiếng Việt.")
                .build();

        Message user = Message.builder()
                .role(Role.USER.getValue())
                .content("ACK dùng để làm gì trên Alibaba Cloud?")
                .build();

        GenerationParam param = GenerationParam.builder()
                .apiKey(apiKey)
                .model("qwen-plus")
                .messages(List.of(system, user))
                .resultFormat(GenerationParam.ResultFormat.MESSAGE)
                .build();

        GenerationResult result = generation.call(param);
        String answer = result.getOutput()
                .getChoices().get(0)
                .getMessage().getContent();

        System.out.println(answer);
    }
}
~~~

**So sánh với ví dụ RestClient:** Java SDK cung cấp kiểu dữ liệu như GenerationParam, Message và GenerationResult. Ví dụ native này dùng model hỗ trợ text-generation; một số model đa phương thức yêu cầu lớp **MultiModalConversation** và endpoint khác. Không chuyển model tùy ý mà giữ nguyên lớp request khi tài liệu model đòi hỏi giao thức đa phương thức.

Đối với tính năng từ SDK phụ thuộc phiên bản, hãy kiểm tra API và dependency thực tế; tránh sao chép ví dụ của một model khác mà không đối chiếu hỗ trợ.

## 6. Streaming: trả từng phần nội dung

Khi mô hình sinh câu trả lời dài, chờ toàn bộ response có thể làm trải nghiệm chậm. Streaming cho phép client thấy phần văn bản đang được tạo, ví dụ chatbot hỗ trợ nội bộ.

Với **OpenAI-compatible**, đặt:

~~~json
{
  "model": "qwen-plus",
  "messages": [
    {
      "role": "user",
      "content": "Giải thích sự khác nhau giữa ECS và ACK."
    }
  ],
  "stream": true,
  "stream_options": {
    "include_usage": true
  }
}
~~~

HTTP response sẽ sử dụng các sự kiện kiểu Server-Sent Events (SSE). Các dòng có thể bắt đầu bằng **data:** chứa JSON với delta nội dung; cuối luồng thường có **data: [DONE]**. Nếu bật include_usage và model/giao thức hỗ trợ, usage có thể nằm ở chunk cuối. Không được giả định mỗi TCP packet là một câu hoàn chỉnh, và không ghép lẫn **message.content** non-streaming với **delta.content** streaming.

Với DashScope Java SDK native, cách gọi streaming là **streamCall**. Ví dụ tiếp nối Generation và Message của phần trước:

~~~java
import com.alibaba.dashscope.aigc.generation.Generation;
import com.alibaba.dashscope.aigc.generation.GenerationParam;
import com.alibaba.dashscope.aigc.generation.GenerationResult;
import com.alibaba.dashscope.common.Message;
import com.alibaba.dashscope.common.Role;
import com.alibaba.dashscope.protocol.Protocol;
import io.reactivex.Flowable;
import java.util.List;

public class DashScopeStreamExample {

    public static void main(String[] args) throws Exception {
        Generation generation = new Generation(
                Protocol.HTTP.getValue(),
                System.getenv("DASHSCOPE_NATIVE_BASE_URL")
        );

        Message user = Message.builder()
                .role(Role.USER.getValue())
                .content("Hãy giới thiệu OSS cho người mới học cloud.")
                .build();

        GenerationParam param = GenerationParam.builder()
                .apiKey(System.getenv("DASHSCOPE_API_KEY"))
                .model("qwen-plus")
                .messages(List.of(user))
                .resultFormat(GenerationParam.ResultFormat.MESSAGE)
                .incrementalOutput(true)
                .build();

        Flowable<GenerationResult> chunks =
                generation.streamCall(param);

        chunks.blockingForEach(chunk -> {
            if (chunk.getOutput() == null
                    || chunk.getOutput().getChoices() == null
                    || chunk.getOutput().getChoices().isEmpty()) {
                return;
            }
            String delta = chunk.getOutput()
                    .getChoices().get(0)
                    .getMessage().getContent();
            if (delta != null) {
                System.out.print(delta);
            }
        });
    }
}
~~~

Đặt **incrementalOutput(true)** để xử lý từng phần mới sinh. Nếu một API trả văn bản tích lũy từ đầu câu ở mỗi chunk, việc nối chuỗi tất cả các chunk sẽ gây trùng lặp. Cần kiểm chứng ngữ nghĩa streaming của đúng SDK/model đang dùng.

Trong Spring Boot, có thể chuyển các chunk thành **SseEmitter** hoặc ứng dụng reactive **Flux**. Bổ sung cancellation khi client ngắt kết nối, giới hạn thời gian toàn luồng, xử lý backpressure và không log toàn bộ token. Streaming giúp cải thiện **time to first token**, nhưng không có nghĩa tổng thời gian sinh hoặc lượng token được tính phí sẽ giảm.

## 7. Hội thoại nhiều lượt, context và structured output

### 7.1. Mô hình không tự nhớ hội thoại của ứng dụng

Chat Completions thông thường là các request riêng biệt. Để hỏi tiếp, backend phải gửi **các lượt trước** trong messages, sau đó thêm câu hỏi mới. Ví dụ:

~~~json
{
  "model": "qwen-plus",
  "messages": [
    {
      "role": "system",
      "content": "Bạn là trợ lý giải thích dịch vụ Alibaba Cloud."
    },
    {
      "role": "user",
      "content": "RDS là gì?"
    },
    {
      "role": "assistant",
      "content": "RDS là dịch vụ cơ sở dữ liệu được quản lý..."
    },
    {
      "role": "user",
      "content": "Vậy khi nào nên kết hợp RDS với ACK?"
    }
  ]
}
~~~

Trong ứng dụng Java, quản lý conversationId thuộc người dùng đã xác thực, lưu lịch sử tại DB/Redis theo yêu cầu lưu trữ và quyền truy cập. Giới hạn số lượt, tổng token và thời hạn giữ dữ liệu; khi dài, tóm tắt bối cảnh cũ bằng phương pháp có kiểm soát thay vì gửi vô hạn lịch sử. Việc gửi lại lịch sử làm tăng lượng input token và chi phí.

Không tin lịch sử từ client chỉ vì có trường role=system hoặc assistant: client có thể giả mạo thông điệp để vượt quy định. Backend cần sở hữu system instruction và xác minh quyền truy cập từng conversationId.

### 7.2. Kết quả JSON có cấu trúc

Ví dụ nghiệp vụ cần phân loại một phiếu hỗ trợ thành category, priority và shortSummary. Có thể yêu cầu model xuất JSON nhưng **JSON nhìn hợp lệ chưa bảo đảm đúng schema nghiệp vụ**.

Ví dụ payload cho model hỗ trợ chế độ JSON object:

~~~json
{
  "model": "qwen-plus",
  "messages": [
    {
      "role": "system",
      "content": "Chỉ trả JSON object với ba trường category, priority, shortSummary. Không thêm văn bản ngoài JSON."
    },
    {
      "role": "user",
      "content": "Không thể đăng nhập ứng dụng từ sáng nay."
    }
  ],
  "response_format": {
    "type": "json_object"
  }
}
~~~

Chế độ JSON object yêu cầu prompt nêu rõ phải trả JSON. Kiểm tra tài liệu model vì không phải model nào cũng hỗ trợ cùng response_format; những model hỗ trợ JSON Schema có thể cung cấp kiểm soát chặt hơn.

Phía Java phải parse JSON bằng Jackson, dùng record hoặc DTO, rồi **validate**:

- category thuộc tập giá trị cho phép, ví dụ ACCOUNT, BILLING, TECHNICAL.
- priority chỉ thuộc LOW, MEDIUM, HIGH.
- shortSummary không rỗng và không vượt giới hạn ký tự.
- Dữ liệu không chứa thao tác hoặc đường dẫn nguy hiểm được thực thi tự động.

Khi model trả JSON sai, hãy trả lỗi có kiểm soát hoặc dùng một số lần sửa lỗi giới hạn; không cố đoán rồi ghi dữ liệu quan trọng vào DB.

### 7.3. Function/tool calling

Một số model hỗ trợ trả yêu cầu gọi công cụ (tool_calls). Đây là **đề xuất hành động** của mô hình, chưa phải lệnh đã được thực thi. Backend Java mới là bên kiểm tra quyền và chạy tool thật. Ví dụ model muốn tra trạng thái một đơn hàng:

1. Backend khai báo tool chỉ đọc **getOrderStatus(orderId)**.
2. Model trả tool_calls kèm tên và đối số.
3. Backend xác nhận user có quyền với orderId, validate đối số và gọi dịch vụ đơn hàng.
4. Backend thêm kết quả tool vào hội thoại và gọi model tiếp để diễn giải cho người dùng.

Cần allowlist tên tool, ràng buộc đối số, timeout, audit và cơ chế xác nhận riêng đối với hành động có tác dụng phụ. Không xây một tool tùy ý thực thi câu lệnh shell hoặc SQL do mô hình tạo ra.

## 8. Xử lý lỗi, timeout và retry có kiểm soát

Lỗi từ Model Studio có thể đến từ dữ liệu đầu vào, endpoint, API Key, quota hoặc mạng. Phân loại nguyên nhân trước khi retry:

| HTTP / dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| 400 | JSON/parameter không hợp lệ, model không hỗ trợ tham số | Sửa request; không retry tự động nếu request không đổi |
| 401 | API Key sai/hết hiệu lực hoặc khác region | Kiểm tra secret, endpoint và region; không retry mù |
| 403 | Workspace/model permission hoặc IP whitelist không cho phép | Kiểm tra quyền và nguồn egress; không retry nếu cấu hình chưa đổi |
| 404 | Sai đường dẫn, workspace hoặc định danh model | Kiểm tra base URL native/compatible và model |
| 429 | Vượt rate limit hoặc quota/billing | Phân biệt loại lỗi, giảm tốc, backoff và xử lý quota |
| 500/502/503 | Tạm lỗi service upstream hoặc gateway | Retry có giới hạn nếu an toàn và còn deadline |
| Connect timeout, read timeout | DNS, TLS, mạng hoặc inference lâu | Quan sát độ trễ, xử lý cancellation và deadline end-to-end |
| HTTP 200 nhưng choices không dùng được | Nội dung trả về rỗng, tool_calls, giới hạn output | Phân biệt loại response, kiểm tra finish_reason, schema |

**Chính sách retry đề xuất:**

- Chỉ retry có điều kiện với lỗi có thể hồi phục, thường là **429 tạm thời hoặc 5xx**, trong số lần giới hạn (ví dụ tối đa 2 lần thử lại).
- Dùng exponential backoff + jitter; nếu có Retry-After thì xử lý theo quy tắc của API.
- Giới hạn tổng thời gian của toàn request để tránh request vào hàng đợi quá lâu.
- Lưu ý timeout có thể xảy ra sau khi model đã xử lý yêu cầu; retry đôi khi dẫn tới **phát sinh chi phí thêm** hoặc câu trả lời khác. Đặc biệt cẩn thận nếu luồng AI có tác dụng phụ.
- Nếu hệ thống bị 429 kéo dài, giảm concurrency, có thể đưa request vào hàng đợi hoặc trả thông báo giới hạn; không tạo bão retry.

Ví dụ pseudo-code:

~~~text
deadline = now + 60 seconds
for attempt in 1..3:
    if deadline_exceeded(): return TIMEOUT
    result = call_model_with_timeout(remaining_deadline)
    if result.success: return result
    if not result.retryable: return safe_error(result)
    if attempt < 3: sleep(backoff_with_jitter(attempt))
return UPSTREAM_UNAVAILABLE
~~~

Không sao chép pseudo-code thành Java nguyên văn. Với ứng dụng có lưu lượng lớn, thêm **bulkhead/concurrency limit**, circuit breaker, request queue và cách xử lý graceful degradation. Một phụ thuộc AI tạm thời bị lỗi không nhất thiết phải khiến liveness của Pod Spring Boot thất bại và bị ACK restart.

## 9. Bảo mật và triển khai trên Alibaba Cloud

### 9.1. Cô lập API Key

Bất kỳ ai có khóa và quyền tương ứng đều có thể gọi dịch vụ, tạo chi phí và truy cập các capability được cấp. Nguyên tắc:

- Chỉ backend Java gọi Model Studio; không nhúng khóa trong JavaScript frontend, ứng dụng mobile hoặc link download.
- Dùng workspace riêng hoặc phân quyền hẹp cho ứng dụng, kết hợp chính sách quản lý API Key và hạn mức gọi phù hợp.
- Lưu khóa trong Alibaba Cloud KMS/Secrets Manager hoặc cơ chế secret được quản trị; trên ACK tiêm vào container thông qua Kubernetes Secret đã được cấp quyền truy cập.
- Xoay vòng khóa định kỳ hoặc khi nghi ngờ lộ; cập nhật ứng dụng qua cơ chế rollout/refresh được kiểm soát.
- Không log header Authorization, payload nhạy cảm, full model response chứa PII hoặc secret.

Một phần cấu hình container trong ACK:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-ai-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-ai-api
  template:
    metadata:
      labels:
        app: java-ai-api
    spec:
      containers:
        - name: app
          image: example-registry/java-ai-api:1.0.0
          ports:
            - containerPort: 8080
          env:
            - name: DASHSCOPE_API_KEY
              valueFrom:
                secretKeyRef:
                  name: model-studio-credentials
                  key: api-key
            - name: DASHSCOPE_BASE_URL
              value: "https://{WorkspaceId}.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
            - name: DASHSCOPE_MODEL
              value: "qwen-plus"
          resources:
            requests:
              cpu: "250m"
              memory: "512Mi"
            limits:
              cpu: "1"
              memory: "1Gi"
~~~

Các giá trị image, WorkspaceId và resources chỉ minh họa. Secret **model-studio-credentials** phải được tạo trước bởi quy trình quản lý secrets của cluster; không lưu khóa thật trong manifest hoặc Git. Với mạng VPC riêng, đảm bảo ứng dụng có đường ra HTTPS tới domain đúng region (NAT/egress, DNS, firewall, network policy theo kiến trúc), và kiểm tra TLS certificate.

### 9.2. Kiểm soát dữ liệu vào/ra và prompt injection

Prompt có thể chứa dữ liệu cá nhân, nội dung nội bộ, file OSS hoặc văn bản do người dùng chưa xác thực cung cấp. Trước khi gửi model:

- Chỉ truyền phần dữ liệu cần để thực hiện tác vụ; cân nhắc ẩn danh/masking PII và xử lý quy định lưu trữ dữ liệu theo region.
- Áp dụng xác thực người dùng, phân quyền đối với nguồn dữ liệu và hạn chế lấy tài liệu xuyên tenant.
- Coi tài liệu tra cứu, trang web, nội dung từ OSS và lời người dùng là **dữ liệu không tin cậy**. Không cho chúng ghi đè quy tắc hệ thống hoặc chỉ đạo công cụ chạy thao tác đặc quyền.
- Quét/lọc đầu ra theo chính sách ứng dụng; yêu cầu xác minh của con người với nghiệp vụ có hậu quả đáng kể.
- Không dùng phản hồi AI làm SQL, lệnh shell, biểu thức quyền truy cập hoặc URL tải dữ liệu mà không kiểm chứng.

### 9.3. Liveness và readiness của service AI

Spring Boot có thể bật Actuator health endpoints để ACK kiểm tra liveness/readiness. Không thêm ping Model Studio vào **liveness**: sự cố mạng hay quota bên ngoài không chứng tỏ JVM bị kẹt. Readiness nên phản ánh khả năng phục vụ theo contract ứng dụng; nếu model tạm lỗi, có thể trả lỗi nghiệp vụ có kiểm soát hoặc fallback thay vì khiến toàn bộ replica bị loại khỏi Service đồng loạt.

## 10. Quan sát hiệu năng và kiểm soát chi phí

Việc gọi model làm phát sinh độ trễ và chi phí biến đổi. Theo dõi ít nhất các metric sau, tách theo model, region, loại tính năng và endpoint nội bộ.

| Metric | Cách sử dụng |
|---|---|
| requests_total theo status | Phân biệt tỷ lệ thành công, 4xx, 429, 5xx |
| inference_latency_ms P50/P95/P99 | Kiểm tra SLO, chọn timeout, đánh giá độ trễ vùng |
| time_to_first_token_ms (streaming) | Cải thiện trải nghiệm chatbot |
| prompt_tokens / completion_tokens | Ước tính chi phí và phát hiện prompt quá dài |
| in_flight_requests / queue_depth | Phát hiện quá tải và giới hạn concurrency |
| retry_count và timeout_count | Nhận biết quota hoặc upstream bất ổn |
| response_schema_failure | Theo dõi độ tin cậy của structured output |
| fallback_count / user_feedback | Đánh giá chất lượng nghiệp vụ khi model lỗi |

Chi phí không chỉ là số request. Một request có lịch sử chat dài có thể tốn nhiều input token hơn nhiều request ngắn. Giá, cache token, output token, mức hỗ trợ model và giới hạn tốc độ thay đổi theo region/model/gói sử dụng; tính dự toán theo **bảng giá hiện hành** của Model Studio.

Ví dụ vận hành: nếu mỗi ngày có 20.000 lượt gọi, và mỗi lượt trung bình có 1.200 input token cùng 300 output token thì lượng token dự kiến là:

~~~text
Input tokens/ngày  = 20.000 × 1.200 = 24.000.000
Output tokens/ngày = 20.000 ×   300 =  6.000.000
Tổng/ngày          = 30.000.000 tokens
~~~

Đây là ví dụ tính toán, **chưa phải chi phí tiền**, vì giá theo loại token và model có thể khác nhau. Khi ước tính ngân sách, áp dụng giá thực tế và tính thêm retry, nội dung hội thoại cũ, cache, prompt hệ thống và tốc độ tăng trưởng.

Theo dõi request ID từ response/error header hoặc body nếu API cung cấp để đối chiếu ticket hỗ trợ; không tự giả định một trường request ID cố định cho mọi giao thức. Với Alibaba Cloud, có thể kết hợp logs/metrics trên ARMS, CloudMonitor và hệ thống tracing hiện có. Giữ dữ liệu log theo chính sách retention, xóa thông tin nhạy cảm và không lưu payload đầy đủ theo mặc định.

## 11. Bài thực hành: trợ lý phân loại phiếu hỗ trợ trên ACK

**Bài toán:** một hệ thống quản lý phiếu hỗ trợ sử dụng Spring Boot chạy trên Alibaba ACK. Sau khi nhận mô tả từ người dùng, backend gửi nội dung tới Model Studio để gợi ý category, priority và shortSummary cho nhân viên kiểm tra trước khi lưu.

### Bước 1 — Chuẩn bị quyền và endpoint

Chọn region Singapore hoặc region được phép sử dụng trong bài lab, tạo API Key đúng workspace, xác minh qwen-plus hoặc model văn bản thay thế được hỗ trợ. Cấu hình **DASHSCOPE_API_KEY**, **DASHSCOPE_BASE_URL** và **DASHSCOPE_MODEL** ngoài source.

### Bước 2 — Kiểm tra HTTP

Thực hiện curl từ máy phát triển hoặc môi trường được phép. Kiểm tra HTTP status, choices, finish_reason và usage. Nếu lỗi, xem bảng ở phần 8 trước khi sửa mã Java.

### Bước 3 — Tích hợp Spring Boot

Thêm dependency, lớp QwenService và AiController. Gửi prompt có nội dung một phiếu hỗ trợ. Ghi nhận model, số token và độ trễ; tránh log nguyên nội dung phiếu trong môi trường thật.

### Bước 4 — Ràng buộc kết quả

Chuyển request sang structured JSON nếu model hỗ trợ. Parse category/priority/shortSummary và validate enum, độ dài. Nếu kết quả không hợp lệ, trả lỗi hoặc tạo bản nháp cần người kiểm tra; không ghi tự động thông tin nghiệp vụ từ text chưa được xác minh.

### Bước 5 — Kiểm thử trạng thái lỗi

Thử các tình huống trong môi trường lab: model không tồn tại (400/404 tùy API), thiếu khóa (không khởi động ứng dụng hoặc nhận 401), giới hạn quota (429), giả lập timeout mạng, prompt rỗng (validation 400 của API ứng dụng), phản hồi không đúng schema. Xác minh client chỉ nhận thông báo an toàn và service có giới hạn retry.

### Bước 6 — Đưa lên ACK và quan sát

Triển khai image qua registry được phép, cấp secret, cấu hình egress, thiết lập requests/limits và theo dõi metrics. Kiểm tra health probes của service. Đo P95 latency, token consumption và error rate dưới tải vừa phải. So sánh với cùng tác vụ chạy cục bộ và ghi nhận các yếu tố khác biệt như mạng/region và concurrency.

### Bước 7 — Nghiệm thu

Bài lab được coi là hoàn thành khi:

- Java gọi được model từ đúng endpoint, với API Key của cùng region/workspace.
- Backend trả văn bản, model ID và token usage mà không để lộ API Key.
- Client không thể tự thêm role=system hoặc xem conversation của người dùng khác.
- Timeout, lỗi 429/5xx, response rỗng và output sai cấu trúc đều có hướng xử lý xác định.
- Deployment ACK lấy khóa từ secret, kết nối HTTPS được và có metrics phục vụ theo dõi chi phí.
- Nhân viên kiểm tra/duyệt kết quả AI trước khi dùng cho thay đổi nghiệp vụ quan trọng.

## 12. Các sai lầm thường gặp và câu hỏi tự kiểm tra

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Dùng key Singapore với endpoint Beijing | 401, khó tìm nguyên nhân | Chọn cùng region khi tạo key và chọn endpoint |
| Dùng native payload với compatible URL | 400/404 | Phân biệt giao thức và base path |
| Hard-code API Key trong Java hoặc frontend | Rò rỉ khóa, phát sinh chi phí trái phép | Secret manager, chỉ backend truy cập |
| Gửi lịch sử chat vô hạn | Độ trễ/chi phí tăng, vượt context | Cắt/tóm tắt lịch sử có chủ đích |
| Coi câu trả lời AI luôn đúng | Sai dữ liệu nghiệp vụ | Validate, giới hạn quyền, human review |
| Retry 429 không có backoff | Tăng tải và lỗi | Retry hữu hạn, jitter, rate/concurrency limit |
| Cho model chạy tool mà không xác minh quyền | Truy cập dữ liệu trái phép hoặc hành động ngoài ý muốn | Tool allowlist và kiểm tra quyền server-side |
| Kiểm tra Model Studio trong liveness | Restart storm khi upstream chập chờn | Chỉ kiểm tra tình trạng tiến trình ở liveness |

Hãy tự trả lời:

1. Vì sao chỉ thay model name khi chuyển từ giao thức native sang compatible là chưa đủ?
2. Hai người dùng cùng gửi một prompt nhưng được trả kết quả khác nhau: ứng dụng nên kiểm tra những gì trước khi coi đây là lỗi?
3. Nếu API Key hợp lệ nhưng gọi endpoint khác region, điều gì có thể xảy ra?
4. Nếu một request bị timeout, việc retry ngay lập tức có thể làm tăng chi phí như thế nào?
5. Với một tác vụ tóm tắt tài liệu OSS, cần làm gì để tài liệu người dùng không thể đưa ra chỉ thị vượt quyền cho backend?
6. Trong streaming, tại sao không được cộng dồn tất cả sự kiện nếu server trả văn bản tích lũy thay vì delta?

## Tài liệu tham khảo

- [Alibaba Cloud Model Studio – Obtain an API Key](https://www.alibabacloud.com/help/en/model-studio/get-api-key): API Key theo region/workspace, phân quyền và giới hạn.
- [Alibaba Cloud Model Studio – OpenAI-compatible Chat](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/qwen-api-via-openai-chat-completions): endpoint, request, response, streaming và lỗi.
- [Alibaba Cloud Model Studio – DashScope API Reference](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/qwen-api-via-dashscope): giao thức native và ví dụ Java SDK.
- [Alibaba Cloud Model Studio – Multi-turn Conversations](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/multi-round-conversation): truyền lịch sử hội thoại và Java SDK.
- [Alibaba Cloud Model Studio – Streaming Output](https://docs.modelstudio.console.alibabacloud.com/en/model-studio/stream): luồng trả token và usage.
- [Spring Framework – REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient cho các ứng dụng Spring.
