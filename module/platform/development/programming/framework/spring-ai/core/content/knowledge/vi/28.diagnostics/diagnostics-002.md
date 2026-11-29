# Chẩn đoán sai API key, địa chỉ dịch vụ hoặc tên mô hình

Khi ứng dụng Spring Boot gọi model qua Spring AI nhưng request thất bại, ba nguyên nhân thường gặp là credential không hợp lệ, endpoint trỏ sai dịch vụ hoặc model/deployment name không tồn tại trong tài khoản đang dùng. Những lỗi này có thể trông giống nhau ở giao diện người dùng, nhưng cách khắc phục khác nhau. Cần xác định request đã đến được provider chưa, provider từ chối ở bước nào và cấu hình thực tế mà ứng dụng đã nạp là gì.

Spring AI cung cấp các abstraction như ChatModel và ChatClient để ứng dụng gọi model theo một API thống nhất. Tuy nhiên, API key, base URL, model ID, deployment name, region và quyền truy cập vẫn do provider quy định. Bài này hướng dẫn kiểm tra các lớp cấu hình và kết nối theo thứ tự, đồng thời tránh làm lộ secret trong log hoặc khi chia sẻ lỗi.

## 1. Nhận diện ba nhóm cấu hình

Một lời gọi model cần ít nhất ba thông tin:

| Thành phần | Vai trò | Ví dụ lỗi |
|---|---|---|
| API key / credential | Xác thực project, organization hoặc resource | 401, 403, invalid credential |
| Base URL / endpoint | Chỉ đến API host, deployment hoặc region đúng | DNS error, TLS error, 404 route, 405 |
| Model ID / deployment name | Chọn model mà credential và endpoint được phép dùng | model not found, deployment not found, model unavailable |

Ngoài ba giá trị này, request còn phụ thuộc provider, phiên bản API, model options, quota và network policy. Không nên thay đổi cả key, URL và model cùng lúc vì sẽ khó biết thay đổi nào đã giải quyết vấn đề.

## 2. Bắt đầu từ thông báo lỗi

Hãy lưu lại status code, provider error code, request ID và thời điểm xảy ra lỗi. Xóa hoặc che API key, Authorization header, prompt nhạy cảm và thông tin tài khoản trước khi chia sẻ log.

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra đầu tiên |
|---|---|---|
| 401 Unauthorized | Key thiếu, sai, hết hạn, bị thu hồi hoặc không được gửi | Xác minh secret mà tiến trình đang đọc |
| 403 Forbidden | Key được nhận diện nhưng không có quyền, project/resource sai hoặc policy chặn | Kiểm tra scope, project, region và quyền model |
| 404 Not Found | Sai path/endpoint, model ID hoặc deployment name | Kiểm tra URL đầy đủ và tên model |
| 400 Bad Request | Body không hợp lệ, model/options không hỗ trợ | Đọc provider error code và request parameters |
| 405 Method Not Allowed | Gọi nhầm route hoặc HTTP method | Kiểm tra endpoint path và method |
| 429 Too Many Requests | Rate limit, quota hoặc billing limit | Kiểm tra usage, quota và Retry-After |
| 5xx | Provider/gateway gặp lỗi hoặc endpoint trung gian lỗi | Kiểm tra request ID, status và tình trạng dịch vụ |
| UnknownHost / DNS | Hostname sai hoặc DNS/network không phân giải được | Kiểm tra hostname, DNS và egress |
| Connect timeout | Firewall, route mạng, proxy hoặc endpoint không phản hồi | Kiểm tra outbound connectivity và timeout |
| SSLHandshakeException | TLS interception, truststore hoặc chứng chỉ | Kiểm tra certificate chain và cấu hình TLS |

Status code chỉ là dấu hiệu ban đầu. Provider có thể trả cùng một mã HTTP cho nhiều nguyên nhân, hoặc mã khác nhau cho cùng một loại lỗi. Hãy đọc cả error type/code trong response body và tài liệu provider.

## 3. Kiểm tra cấu hình mà Spring Boot thực sự nạp

Một giá trị đúng trong file YAML không có nghĩa tiến trình đang dùng giá trị đó. Spring Boot có nhiều nguồn cấu hình và thứ tự ưu tiên. Biến môi trường, command-line argument, profile, external config hoặc secret injection có thể ghi đè giá trị trong application.yaml.

Các câu hỏi cần trả lời:

1. Profile nào đang active?
2. Ứng dụng chạy trong IDE, container, Kubernetes hay máy chủ?
3. API key có được inject vào đúng process không?
4. Có biến môi trường trùng tên nhưng giá trị cũ không?
5. Có file cấu hình external hoặc command-line argument ghi đè không?
6. Có nhiều ChatModel/ChatClient hoặc nhiều provider bean khiến ứng dụng inject nhầm bean không?

Đừng chỉ kiểm tra file cấu hình trong repository. Hãy kiểm tra cấu hình ở runtime và nguồn secret của đúng môi trường đang lỗi.

## 4. Cấu hình provider trong application.yaml

Ví dụ với OpenAI starter của Spring AI:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
~~~

Trong ví dụ này:

- OPENAI_API_KEY được lấy từ secret hoặc environment variable.
- OPENAI_BASE_URL là host API đã được chọn; giá trị mặc định là host dịch vụ OpenAI.
- OPENAI_CHAT_MODEL là model ID mà tài khoản được phép sử dụng.

Tên property cụ thể phụ thuộc provider starter và phiên bản Spring AI. Với provider khác, namespace, endpoint và cách chọn model có thể hoàn toàn khác. Không sao chép cấu hình OpenAI sang Azure OpenAI hoặc một dịch vụ tương thích OpenAI mà không kiểm tra tài liệu tích hợp tương ứng.

Với một số provider tương thích OpenAI, base URL có thể trỏ đến host riêng hoặc gateway nội bộ. Hãy xác minh cách starter ghép base URL với path API. Tránh thêm /v1 hoặc /chat/completions hai lần nếu property của starter đã tự thêm path.

## 5. Kiểm tra biến môi trường và profile

Spring Boot hỗ trợ relaxed binding từ tên property sang biến môi trường. Ví dụ với namespace OpenAI:

| Property | Biến môi trường tương ứng |
|---|---|
| spring.ai.openai.api-key | SPRING_AI_OPENAI_API_KEY |
| spring.ai.openai.base-url | SPRING_AI_OPENAI_BASE_URL |
| spring.ai.openai.chat.options.model | SPRING_AI_OPENAI_CHAT_OPTIONS_MODEL |

Nếu application.yaml dùng placeholder OPENAI_API_KEY, tiến trình cần có biến OPENAI_API_KEY. Nếu cấu hình trực tiếp bằng SPRING_AI_OPENAI_API_KEY, Spring Boot có thể bind biến đó theo relaxed binding.

Hai cách này không nên bị trộn mà không có chủ đích. Hãy thống nhất một quy ước cho từng môi trường và kiểm tra nguồn giá trị được dùng. Biến môi trường trong terminal hiện tại không tự động có mặt trong tiến trình IDE, service manager hoặc container đã chạy từ trước.

Profile cũng có thể thay endpoint hoặc model:

~~~yaml
# application-staging.yaml
spring:
  ai:
    openai:
      base-url: ${STAGING_AI_BASE_URL}
      chat:
        options:
          model: ${STAGING_AI_MODEL}
~~~

Khi chạy với profile staging, xác minh STAGING_AI_BASE_URL và STAGING_AI_MODEL được cấp cho đúng process. Không commit API key thật vào application-local.yaml hoặc file profile khác.

## 6. Xác minh API key

Khi gặp 401 hoặc 403, kiểm tra theo thứ tự:

1. Secret có tồn tại trong môi trường chạy không?
2. Tên biến môi trường có khớp với placeholder/property không?
3. Key có bị dính dấu nháy, khoảng trắng đầu/cuối hoặc ký tự xuống dòng khi copy không?
4. Key có thuộc đúng provider, project, organization hoặc resource không?
5. Key có hết hạn, bị thu hồi hoặc đã được rotate không?
6. Key có quyền gọi API/model cần dùng không?
7. Có policy IP allowlist, private network hoặc region restriction không?

API key thường là secret dạng bearer credential. Không log key, không in toàn bộ Environment, không đưa key vào exception message và không chụp màn hình cấu hình có chứa key. Khi kiểm tra biến môi trường, chỉ ghi nhận biến có tồn tại và không rỗng; không in giá trị.

Nếu nghi ngờ key bị lộ, hãy thu hồi/rotate theo quy trình provider và cập nhật secret store. Không gửi key qua chat, ticket công khai hoặc commit. Sau khi rotate, restart hoặc reload đúng tiến trình nếu secret được đọc lúc startup.

### 6.1. Kiểm tra sự tồn tại của cấu hình mà không in secret

Có thể log trạng thái boolean của property:

~~~java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;
import org.springframework.util.StringUtils;

import jakarta.annotation.PostConstruct;

@Component
public class AiConfigurationCheck {

    private final Environment environment;

    public AiConfigurationCheck(Environment environment) {
        this.environment = environment;
    }

    @PostConstruct
    void reportConfigurationPresence() {
        boolean apiKeyPresent = StringUtils.hasText(
            environment.getProperty("spring.ai.openai.api-key"));
        boolean baseUrlPresent = StringUtils.hasText(
            environment.getProperty("spring.ai.openai.base-url"));
        boolean modelPresent = StringUtils.hasText(
            environment.getProperty("spring.ai.openai.chat.options.model"));

        // Chỉ ghi trạng thái cấu hình, tuyệt đối không ghi giá trị secret.
        System.out.printf(
            "AI config presence: apiKey=%s, baseUrl=%s, model=%s%n",
            apiKeyPresent, baseUrlPresent, modelPresent);
    }
}
~~~

Đây là ví dụ kiểm tra sự hiện diện của ba property, không xác minh key có được provider chấp nhận hay model có khả dụng. Trong ứng dụng production, dùng logger và health/diagnostic component phù hợp thay cho System.out; không đưa các giá trị nhạy cảm vào log.

## 7. Kiểm tra base URL và endpoint

Base URL và endpoint đầy đủ không phải lúc nào cũng là một chuỗi giống nhau. Spring AI/provider starter có thể ghép base URL, path API và phiên bản API theo cấu hình. Một gateway tương thích OpenAI có thể dùng path khác với endpoint chính thức của provider.

Hãy xác minh:

- Scheme là https trong môi trường production.
- Hostname đúng với provider, resource và region.
- Port đúng và được firewall cho phép.
- Base path có đúng không.
- API version/path có bị thiếu hoặc lặp không.
- Không trộn endpoint chat completions với endpoint embeddings hoặc audio.
- Proxy/gateway có rewrite path hoặc yêu cầu header riêng không.

Ví dụ, nếu log cho thấy request gửi đến đường dẫn có hai đoạn /v1/v1, có thể base URL và completions path cùng thêm version. Nếu request đi đến host mặc định trong khi mong muốn gateway nội bộ, kiểm tra profile và property precedence.

Không tự thay endpoint bằng địa chỉ IP để “thử cho nhanh”. Việc này có thể phá TLS hostname verification, routing theo region và cơ chế cân bằng tải. Sửa DNS hoặc cấu hình endpoint đúng thay vì bỏ xác minh chứng chỉ.

## 8. Phân biệt sai endpoint với sai model

404 có thể đến từ endpoint path hoặc model name. Cách phân biệt:

1. Kiểm tra host và path có đúng API operation mà starter gọi hay không.
2. Kiểm tra HTTP method.
3. Xác minh model ID/deployment name trong console hoặc tài liệu provider.
4. Xác minh model thuộc project/resource/region mà API key đang dùng.
5. Kiểm tra model có hỗ trợ loại request đang gửi, ví dụ chat, embedding, image hoặc audio.
6. Kiểm tra model alias có bị ngừng hỗ trợ hoặc yêu cầu tên phiên bản cụ thể không.

Một tên model hợp lệ ở project khác vẫn có thể không khả dụng với credential hiện tại. Một deployment name của Azure OpenAI không nhất thiết giống tên model nền tảng. Một model ID trong catalog của provider cũng có thể không phải tên deployment được cấu hình ở resource.

Đừng đổi model sang một tên gần giống chỉ dựa trên suy đoán. Xác minh tên chính xác, quyền truy cập và capability trước khi thay đổi.

## 9. Kiểm tra kết nối HTTP độc lập với Spring AI

Khi cần phân biệt lỗi cấu hình Spring với lỗi provider/network, có thể gửi một request tối thiểu trực tiếp đến endpoint đã được xác nhận. Ví dụ sau chỉ dành cho API tương thích OpenAI dùng chat completions. Hãy đặt endpoint đầy đủ theo tài liệu provider và dùng credential thử nghiệm có quyền tối thiểu.

~~~bash
export AI_CHAT_ENDPOINT="https://provider.example/v1/chat/completions"
export AI_API_KEY="load-from-your-secret-store"

curl --silent --show-error --fail-with-body \
  --request POST "$AI_CHAT_ENDPOINT" \
  --header "Authorization: Bearer $AI_API_KEY" \
  --header "Content-Type: application/json" \
  --data '{
    "model": "YOUR_MODEL_ID",
    "messages": [
      {"role": "user", "content": "Reply with OK"}
    ]
  }'
~~~

Các chuỗi provider.example và YOUR_MODEL_ID là placeholder, không phải endpoint hay model thật. Không chạy ví dụ này với key được ghi trực tiếp trong command history. Nạp secret qua secret manager hoặc cơ chế môi trường an toàn. Trên hệ điều hành và shell khác, cách export biến môi trường có thể khác.

Nếu request trực tiếp thành công nhưng Spring AI thất bại, tập trung kiểm tra property binding, base URL/path composition, model options, bean được inject và phiên bản starter. Nếu request trực tiếp cũng thất bại, tập trung vào credential, endpoint, quyền, region, quota và network.

Không dùng request mẫu này cho Azure OpenAI hoặc provider có API contract khác nếu chưa điều chỉnh URL, header, API version và body theo tài liệu của họ.

## 10. Kiểm tra model name và model capability

Tên model đúng chưa đảm bảo request hợp lệ. Model có thể không hỗ trợ một số capability hoặc options:

- Chat completion hoặc response API cụ thể.
- Streaming.
- Tool/function calling.
- JSON/structured output.
- Vision/image input.
- Audio input/output.
- Context window hoặc output token limit.

Nếu provider trả lỗi model not found, kiểm tra ID. Nếu trả lỗi unsupported parameter/capability, model có thể tồn tại nhưng không hỗ trợ option được gửi. Thử một request tối thiểu chỉ dùng message văn bản và options cơ bản; sau đó thêm từng tính năng một.

Đối với Azure OpenAI, cấu hình thường cần deployment name và endpoint của resource, cùng API version theo integration. Đối với provider tương thích OpenAI, model name có thể là tên do gateway ánh xạ. Hãy theo đúng tài liệu của starter và tài khoản cụ thể.

## 11. Chẩn đoán theo status code chi tiết

### 401 Unauthorized

Kiểm tra key bị thiếu, sai, thu hồi hoặc gửi sai header. Với bearer authentication, request thường cần header Authorization theo định dạng provider quy định. Đừng giả định mọi provider đều dùng cùng cơ chế header; một số dịch vụ dùng API key header riêng.

### 403 Forbidden

Credential có thể hợp lệ nhưng thiếu quyền truy cập model, project hoặc resource. Kiểm tra role, project association, organization, subscription, region restriction và policy mạng. Không giải quyết bằng cách tạo key mới liên tục nếu nguyên nhân là quyền.

### 404 Not Found

Kiểm tra URL path, API version, resource name, model ID hoặc deployment name. Nếu host đúng nhưng route sai, request có thể đến gateway nhưng không đến operation cần thiết.

### 400 Bad Request

Đọc provider error code và field được chỉ ra. Kiểm tra model options, role/message format, context limit, content type, multimodal payload và tool schema. Hãy thử request tối thiểu rồi thêm cấu hình từng bước.

### 429 Too Many Requests

Phân biệt rate limit theo tốc độ với quota/billing limit. Kiểm tra Retry-After, token/request quota, concurrency và usage của project. Retry cần backoff và giới hạn số lần; retry liên tục không khắc phục quota đã cạn.

### 5xx và lỗi mạng

Ghi request ID, timestamp, region, status và thời gian chờ. Kiểm tra provider status page và gateway nội bộ. Nếu lỗi chỉ xuất hiện từ một subnet hoặc một môi trường, điều tra proxy, DNS, firewall, TLS và outbound route trước khi đổi model.

## 12. Kiểm tra DNS, proxy và TLS

Nếu ứng dụng không nhận được HTTP response, lỗi có thể xảy ra trước khi request đến provider:

1. Phân giải hostname từ chính môi trường chạy ứng dụng.
2. Kiểm tra outbound port và firewall rule.
3. Kiểm tra proxy environment/configuration và proxy authentication.
4. Kiểm tra TLS truststore và certificate chain.
5. Kiểm tra đồng hồ hệ thống nếu TLS certificate bị báo chưa hiệu lực hoặc hết hạn.
6. Kiểm tra network policy của container/Kubernetes.

Không tắt TLS certificate validation trong production để vượt lỗi handshake. Không hard-code IP của provider vì IP có thể thay đổi và certificate vẫn cần xác minh hostname. Nếu doanh nghiệp dùng TLS inspection, hãy cấu hình truststore theo quy trình bảo mật nội bộ.

## 13. Kiểm tra bean và provider starter

Trong ứng dụng có nhiều provider, hãy xác minh ChatClient đang dùng đúng ChatModel:

- Có nhiều ChatModel bean không?
- Có bean nào được đánh dấu Primary khiến injection chọn nhầm không?
- Constructor có dùng Qualifier đúng tên bean không?
- ChatClient.Builder được auto-configure từ provider nào?
- Có custom ChatModel hoặc wrapper đang thay endpoint/model không?
- Có cấu hình test/mock vô tình active trong profile staging/production không?

Ví dụ tạo ChatClient từ một ChatModel cụ thể:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient supportChatClient(
            @Qualifier("supportChatModel") ChatModel chatModel) {
        return ChatClient.builder(chatModel).build();
    }
}
~~~

Tên bean supportChatModel là ví dụ do ứng dụng đặt. Hãy xác minh bean đó được tạo từ đúng provider starter, endpoint và credential. Khi có nhiều model, đừng dựa vào thứ tự component scan để chọn provider.

## 14. Thử một request tối thiểu qua ChatClient

Sau khi xác minh cấu hình, hãy chạy một request đơn giản với prompt không nhạy cảm:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;

@Service
public class AiConnectivityProbe {

    private final ChatClient chatClient;

    public AiConnectivityProbe(ChatClient.Builder builder) {
        this.chatClient = builder.build();
    }

    public String verify() {
        return chatClient.prompt()
            .user("Reply with the single word OK.")
            .call()
            .content();
    }
}
~~~

Đây là probe chủ động có thể tiêu thụ quota và phát sinh chi phí. Chỉ chạy theo yêu cầu chẩn đoán hoặc trong integration test, không gọi liên tục trong mỗi health check. Nếu ứng dụng có nhiều ChatClient, inject client đã được xác định rõ thay vì builder mặc định.

Probe thành công xác nhận một đường đi cơ bản hoạt động tại thời điểm thử. Nó không chứng minh mọi model option, streaming, tool calling, embedding hoặc multimodal request đều hoạt động.

## 15. Tạo health check mà không làm tăng chi phí

Phân biệt:

- **Liveness:** tiến trình có còn hoạt động không?
- **Readiness:** ứng dụng đã sẵn sàng nhận traffic chưa?
- **Provider connectivity diagnostic:** có thể gọi provider tại thời điểm kiểm tra không?

Không nên gọi model thật trong mỗi liveness probe. Orchestrator có thể gọi probe thường xuyên và nhiều replica cùng lúc, làm phát sinh chi phí hoặc rate limit. Readiness có thể dựa trên cấu hình bắt buộc đã được kiểm tra lúc startup, hoặc một probe có kiểm soát với cache kết quả, timeout ngắn và tần suất giới hạn.

Nếu provider tạm thời không sẵn sàng, quyết định readiness phụ thuộc use case. Một ứng dụng có thể tiếp tục phục vụ chức năng không dùng AI, hoặc đưa request AI vào queue. Không để health check tự tạo vòng retry không giới hạn.

## 16. Log và chia sẻ lỗi an toàn

Một log chẩn đoán hữu ích nên có:

- Timestamp và correlation ID.
- Provider/starter và model ID đã chọn (nếu không nhạy cảm).
- Host/route đã chuẩn hóa, không chứa credential hoặc query nhạy cảm.
- HTTP status và provider error code.
- Exception class và root cause đã được lọc.
- Active profile và tên config source khi cần.
- Request ID do provider trả về.

Không log:

- API key, Authorization header hoặc secret manager response.
- Toàn bộ Environment hoặc object cấu hình có secret.
- Prompt/response chứa dữ liệu cá nhân nếu chưa có phê duyệt.
- URL có chữ ký hoặc token trong query.
- Stack trace đầy đủ trong response gửi người dùng cuối.

Khi gửi log cho nhóm hỗ trợ, hãy redact key, email, account ID, prompt và dữ liệu khách hàng. Request ID của provider thường hữu ích hơn việc chia sẻ credential hoặc toàn bộ request body.

## 17. Quy trình chẩn đoán theo thứ tự

Thực hiện từng bước và ghi lại kết quả để tránh thay đổi nhiều biến cùng lúc:

1. Ghi nhận status code, provider error code, request ID và timestamp.
2. Xác định đúng provider starter và ChatModel đang được sử dụng.
3. Kiểm tra active profile và nguồn cấu hình runtime.
4. Xác nhận API key có mặt mà không in giá trị.
5. Xác minh key thuộc đúng project/resource, còn hiệu lực và có quyền cần thiết.
6. Xác minh hostname, base URL, API path, version và region.
7. Xác minh model ID hoặc deployment name và capability.
8. Gửi một request HTTP tối thiểu đến endpoint chính xác nếu được phép.
9. Chạy một request tối thiểu qua ChatClient.
10. Thêm lần lượt model options, streaming, tools hoặc multimodal input.
11. Ghi lại thay đổi đã giải quyết lỗi và cập nhật cấu hình/secret store.
12. Thu hồi key bị lộ, dọn log nhạy cảm theo quy trình và kiểm tra lại sau khi rotate.

## 18. Bảng quyết định nhanh

| Kết quả kiểm tra | Hướng xử lý tiếp |
|---|---|
| API key property rỗng | Sửa secret injection, placeholder hoặc tên biến môi trường |
| Key có mặt nhưng 401 | Kiểm tra key value ở secret store, expiry, revocation và header |
| 403 với key hợp lệ | Kiểm tra scope, project, role, resource và region policy |
| DNS/TLS thất bại | Kiểm tra hostname, proxy, firewall, truststore và network route |
| HTTP 404 từ đúng host | Kiểm tra API path/version, model ID và deployment name |
| HTTP 400 với model hợp lệ | Kiểm tra request body, options và capability |
| Direct HTTP thành công, Spring AI thất bại | Kiểm tra binding, path composition, starter version và bean injection |
| ChatClient probe thành công nhưng use case lỗi | Kiểm tra prompt, context size, tool, RAG và model options của use case |
| Chỉ một profile bị lỗi | So sánh config source và secret injection giữa các profile |

## 19. Checklist trước khi kết thúc xử lý

- [ ] Đã xác định provider và starter thực tế.
- [ ] Đã xác nhận cấu hình runtime, active profile và nguồn property.
- [ ] API key được nạp và không xuất hiện trong log.
- [ ] Key thuộc đúng project/resource và có quyền phù hợp.
- [ ] Base URL, path, API version và region đúng theo tài liệu provider.
- [ ] Model ID hoặc deployment name chính xác và được phép sử dụng.
- [ ] Một request tối thiểu hoạt động qua endpoint và ChatClient.
- [ ] Các options nâng cao được thêm lại từng bước.
- [ ] Không tắt TLS validation hoặc ghi secret vào file source.
- [ ] Log/chia sẻ lỗi đã được redact.
- [ ] Key bị nghi lộ đã được rotate và tiến trình đã nhận secret mới.

Chẩn đoán lỗi API key, endpoint và model name hiệu quả nhất khi kiểm tra theo từng lớp: cấu hình runtime, credential, network/endpoint, model capability và bean Spring AI. Status code giúp khoanh vùng nhưng cần đọc thêm provider error code và request ID. Sau khi một request tối thiểu hoạt động, hãy thêm dần các tính năng của ứng dụng để xác định chính xác cấu hình gây lỗi, đồng thời giữ secret và dữ liệu người dùng ngoài log.
