# Quản lý API key, địa chỉ dịch vụ và tên mô hình

Một ứng dụng Spring Boot dùng Spring AI cần biết cách xác thực với nhà cung cấp, địa chỉ dịch vụ nhận request và model sẽ xử lý tác vụ. Ba thông tin này thường thay đổi theo môi trường triển khai hoặc theo provider. Nếu ghi trực tiếp chúng trong mã nguồn, ứng dụng khó chuyển môi trường, khó thay model và có nguy cơ làm lộ thông tin xác thực.

Spring AI cung cấp các abstraction như `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse`; Spring Boot cung cấp cơ chế nạp cấu hình từ file, profile, biến môi trường và nguồn cấu hình ngoài. Kết hợp hai phần này giúp ứng dụng giữ cấu hình kết nối ở tầng triển khai, đồng thời dùng API thống nhất trong code. Bài học tập trung vào ba giá trị cốt lõi: API key, địa chỉ dịch vụ (base URL/endpoint) và tên mô hình (model ID hoặc deployment name).

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt API key, base URL và model ID.
- Cấu hình provider Spring AI bằng property của Spring Boot.
- Cấp bí mật từ biến môi trường hoặc secret manager mà không commit vào repository.
- Tách cấu hình local, test, staging và production.
- Chọn model mặc định và kiểm soát trường hợp override model theo request.
- Cấu hình endpoint tùy chỉnh hoặc dịch vụ tương thích API của provider.
- Nhận biết và xử lý các lỗi xác thực, endpoint, model, quota và kết nối.
- Kiểm thử việc bind cấu hình và tích hợp provider một cách an toàn.

## 1. Phân biệt ba thông tin kết nối

### API key: ứng dụng được xác thực như thế nào?

API key là thông tin xác thực do provider hoặc nền tảng gateway cấp. Ứng dụng gửi key theo cơ chế xác thực mà API yêu cầu để provider xác định project, tài khoản, quyền truy cập và giới hạn sử dụng.

API key thường có các đặc điểm sau:

- Gắn với một tài khoản, project, workspace hoặc phạm vi quyền cụ thể.
- Có thể bị giới hạn theo model, endpoint, ngân sách hoặc quyền truy cập.
- Có thể bị thu hồi hoặc xoay vòng khi nghi ngờ bị lộ.
- Không phải dữ liệu nghiệp vụ và không được gửi cho trình duyệt hoặc người dùng cuối.

Không nhầm API key với tên model. Một key hợp lệ không có nghĩa tài khoản được phép gọi mọi model. Provider có thể trả lỗi quyền hoặc model không khả dụng dù xác thực đã thành công.

### Địa chỉ dịch vụ: request được gửi tới đâu?

Địa chỉ dịch vụ thường được cấu hình dưới dạng base URL. Nó xác định máy chủ hoặc gateway mà HTTP client của provider adapter sẽ gọi. Tùy provider, adapter có thể tự ghép đường dẫn API vào base URL.

Ví dụ về các kiểu địa chỉ:

- Endpoint mặc định do provider công bố.
- Endpoint riêng của một tổ chức hoặc cloud region.
- Gateway nội bộ dùng để định tuyến, ghi nhận usage hoặc áp dụng chính sách.
- Dịch vụ chạy cục bộ, chẳng hạn một model server trong mạng phát triển.

Không nên tự suy ra đường dẫn API hoàn chỉnh chỉ từ host. Hãy dùng đúng định dạng base URL mà Spring AI starter và provider yêu cầu; một số adapter tự thêm path và version vào URL.

### Tên mô hình: request yêu cầu model nào?

Model ID là tên định danh mà provider dùng để chọn model. Tên này có thể là tên model công khai, alias do gateway đặt hoặc deployment name do tổ chức tạo. Với một số nền tảng, tên deployment mà ứng dụng truyền vào khác với tên model nền bên dưới.

Model ID cần khớp với provider và tài khoản đang sử dụng. Một tên model tồn tại ở provider A không nhất thiết tồn tại hoặc có cùng khả năng ở provider B. Model cũng có thể khác nhau về context window, giới hạn đầu ra, hỗ trợ streaming, tool calling, structured output và media.

| Thuộc tính | Trả lời câu hỏi | Ví dụ minh họa |
|---|---|---|
| API key | Ai được phép gọi? | Secret do provider cấp |
| Base URL | Gọi máy chủ nào? | Endpoint provider hoặc gateway nội bộ |
| Model ID | Máy chủ dùng model nào? | `gpt-4o-mini`, `llama3.2` hoặc deployment name |

Ba giá trị có quan hệ với nhau nhưng không thay thế nhau. Khi request lỗi, cần xác định lỗi nằm ở xác thực, địa chỉ mạng hay định danh model trước khi thay đổi cấu hình.

## 2. Spring Boot nạp cấu hình như thế nào?

Spring Boot gom các giá trị cấu hình từ nhiều nguồn, chẳng hạn `application.yml`, file theo profile, biến môi trường, system properties và tham số dòng lệnh. Nguồn có độ ưu tiên cao hơn có thể ghi đè giá trị mặc định trong file cấu hình. Cơ chế này cho phép giữ cấu hình mặc định trong repository và cung cấp giá trị riêng khi triển khai.

Ví dụ, file cấu hình có thể tham chiếu biến môi trường:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
          temperature: 0.2
          max-tokens: 800
```

Trong ví dụ:

- `OPENAI_API_KEY` phải được môi trường cung cấp; không có giá trị bí mật mặc định trong YAML.
- `OPENAI_BASE_URL` có thể ghi đè endpoint mặc định khi dùng gateway hoặc endpoint riêng.
- `OPENAI_CHAT_MODEL` có thể thay model theo môi trường; nếu không khai báo, ví dụ dùng model mặc định minh họa.
- `temperature` và `max-tokens` là tham số request; giá trị hợp lệ và cách hỗ trợ phụ thuộc model/provider.

Prefix và tên property ở ví dụ trên thuộc cấu hình OpenAI starter của Spring AI. Provider khác có namespace và tên thuộc tính riêng. Luôn đối chiếu tài liệu của đúng phiên bản Spring AI và starter trong dự án; không sao chép property của OpenAI sang Ollama, Azure OpenAI hoặc provider khác.

Nếu một giá trị là bắt buộc, hãy để ứng dụng phát hiện việc thiếu giá trị sớm. Ví dụ `${OPENAI_API_KEY}` không có default sẽ khiến Spring không thể resolve placeholder khi cấu hình được bind. Đây thường là tín hiệu tốt hơn việc khởi động thành công rồi chỉ thất bại khi người dùng gọi tính năng AI.

## 3. Quản lý API key an toàn

### Không đặt key trong mã nguồn

Không ghi API key trực tiếp vào:

- `application.yml`, `application.properties` hoặc file cấu hình được commit.
- Mã Java, test fixture hoặc ví dụ trong tài liệu nội bộ có chứa key thật.
- Dockerfile, image layer, script triển khai hoặc command line được lưu lại.
- Log, exception message, trace, metric label hoặc response trả về client.

Một key đã bị commit vẫn cần được xem là có khả năng lộ, kể cả khi commit sau đó xóa key khỏi file. Hãy thu hồi hoặc xoay vòng key tại provider, kiểm tra nơi key đã được sử dụng và cập nhật secret ở các môi trường liên quan.

### Cấp key qua biến môi trường

Trong môi trường phát triển, có thể cấu hình biến môi trường trong Run Configuration của IDE hoặc trong phiên terminal. Trong production, nền tảng triển khai nên inject secret vào tiến trình ứng dụng hoặc cung cấp qua secret manager.

Ví dụ YAML chỉ tham chiếu tên biến:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
```

Tên biến môi trường là quy ước của ứng dụng; giá trị thực do môi trường cung cấp. Không đưa giá trị key vào file `.env` được commit. Nếu dùng file `.env` cho local, hãy đưa file đó vào `.gitignore`, giới hạn quyền đọc và không chia sẻ nó qua chat hoặc ticket.

### Dùng secret manager khi triển khai

Trong hệ thống thật, secret manager hoặc kho bí mật của nền tảng triển khai giúp kiểm soát ai được đọc key, ghi nhận việc truy cập, xoay vòng và thu hồi. Quy trình triển khai có thể lấy secret từ kho rồi inject vào container hoặc process. Ứng dụng chỉ cần đọc cấu hình theo interface mà Spring Boot hỗ trợ.

Nên cấp key riêng cho từng môi trường hoặc workload khi provider hỗ trợ. Nếu key của môi trường thử nghiệm bị lộ, phạm vi ảnh hưởng sẽ không tự động bao gồm production. Cấp quyền tối thiểu cần thiết, đặt giới hạn ngân sách và thiết lập cảnh báo usage bất thường nếu provider có hỗ trợ.

### Không chuyển API key tới frontend

Nếu ứng dụng có giao diện web hoặc mobile, chỉ backend Spring Boot giữ API key. Trình duyệt gọi endpoint của ứng dụng; backend xác thực người dùng, kiểm tra quyền và gọi provider. Không nhúng key trong JavaScript, biến build frontend, ứng dụng mobile hoặc URL query string. Mã phía client có thể bị trích xuất và key có thể bị lạm dụng ngoài ý muốn.

### Xoay vòng và thu hồi

Khi xoay vòng key, một quy trình an toàn thường gồm:

1. Tạo key mới với quyền tối thiểu cần thiết.
2. Cập nhật secret ở môi trường đích.
3. Triển khai hoặc reload ứng dụng theo cơ chế cấu hình của nền tảng.
4. Kiểm tra request thành công bằng một smoke test có giới hạn.
5. Thu hồi key cũ sau khi xác nhận không còn workload cần dùng.
6. Kiểm tra log và usage để phát hiện key cũ vẫn bị sử dụng hoặc key mới bị lỗi.

Không ghi key vào log để xác nhận việc xoay vòng. Chỉ cần xác nhận cấu hình đã được nạp và request kiểm tra thành công.

## 4. Cấu hình địa chỉ dịch vụ

### Dùng endpoint mặc định của provider

Nếu ứng dụng gọi API công khai theo cấu hình mặc định của starter, thường không cần tự đặt base URL. Chỉ cấu hình endpoint khi có yêu cầu cụ thể như gateway, private endpoint, proxy hoặc dịch vụ tương thích API.

Ví dụ cấu hình OpenAI với endpoint mặc định được ghi rõ:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      base-url: ${OPENAI_BASE_URL:https://api.openai.com}
```

Giá trị mặc định trong ví dụ là endpoint minh họa. Nếu starter đang dùng có default riêng, có thể bỏ thuộc tính `base-url` để sử dụng default của starter.

### Dùng gateway hoặc endpoint tùy chỉnh

Một tổ chức có thể đặt gateway giữa ứng dụng và provider để quản lý tập trung, áp dụng quota, ghi nhận usage hoặc kiểm soát mạng. Khi đó, base URL trỏ tới gateway theo định dạng mà adapter hỗ trợ.

Trước khi đổi endpoint, cần xác minh:

- Gateway có hỗ trợ đúng API path, version và HTTP method mà adapter gửi không.
- Cơ chế xác thực có tương thích với provider adapter không.
- Gateway có chuyển tiếp streaming, tool calling và structured output nếu ứng dụng cần không.
- TLS certificate, DNS, proxy và network policy có phù hợp không.
- Endpoint có được phép nhận loại dữ liệu ứng dụng gửi không.
- Timeout và giới hạn request của gateway có tương thích với ứng dụng không.

Không giả định mọi dịch vụ “tương thích OpenAI” đều hỗ trợ toàn bộ tính năng hoặc cùng cách diễn giải option. Cần kiểm thử những khả năng mà ứng dụng thực sự sử dụng.

### Dịch vụ chạy cục bộ

Một số provider có server chạy trong máy phát triển hoặc trong mạng nội bộ. Ví dụ với Ollama, cấu hình có thể trông như sau:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
```

Tên model phải là model đã có sẵn trong môi trường Ollama và được provider hỗ trợ. Nếu Spring Boot chạy trong container, `localhost` thường trỏ tới chính container đó; khi Ollama chạy ở container hoặc máy khác, cần dùng hostname/network address mà container ứng dụng có thể truy cập.

Địa chỉ HTTP không mã hóa chỉ nên dùng trong phạm vi local hoặc mạng được kiểm soát theo chính sách. Với kết nối qua mạng không tin cậy, dùng HTTPS và xác minh chứng thư TLS. Không tắt kiểm tra TLS chỉ để khắc phục tạm lỗi certificate.

### Không nhận base URL tùy ý từ người dùng

Base URL là cấu hình hạ tầng do đội triển khai quản lý. Không cho người dùng cuối gửi một URL tùy ý rồi để backend gọi tới URL đó. Cách làm này có thể tạo lỗ hổng SSRF, cho phép request tới metadata service, mạng nội bộ hoặc dịch vụ không được phép.

Nếu sản phẩm thật sự cần chọn endpoint, hãy ánh xạ một mã lựa chọn đã được kiểm soát sang danh sách endpoint allowlist ở server. Kiểm tra scheme, hostname, port và đích mạng theo chính sách; không dùng chuỗi URL do người dùng nhập trực tiếp để tạo HTTP client.

## 5. Quản lý model ID và tên deployment

### Chọn model mặc định

Model mặc định thường được cấu hình trong phần `chat.options` của provider. Ví dụ:

```yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL:gpt-4o-mini}
```

Tên `gpt-4o-mini` trong ví dụ chỉ minh họa. Hãy chọn model đang khả dụng trong project/provider của bạn và xác minh quyền truy cập, giá, giới hạn token, vùng triển khai và tính năng được hỗ trợ.

Không nhầm model dùng cho chat với model dùng cho embedding, reranking hoặc tác vụ media. Mỗi loại tác vụ có thể cần starter, model và option riêng. Ví dụ, model embedding không nhất thiết có thể được dùng làm `ChatModel`.

### Model ID và deployment name

Một số nền tảng cung cấp deployment riêng do tổ chức tạo. Ứng dụng có thể phải truyền deployment name thay vì tên model nền. Tên chính xác và vị trí property phụ thuộc provider adapter. Vì vậy, cần ghi rõ trong tài liệu triển khai liệu biến cấu hình là model ID, deployment name hay alias của gateway.

Tránh đặt tên biến quá chung như `MODEL` nếu một ứng dụng có nhiều model cho các tác vụ khác nhau. Các tên như `OPENAI_CHAT_MODEL`, `SUMMARY_CHAT_MODEL` hoặc `EMBEDDING_MODEL` thể hiện mục đích rõ hơn, miễn là chúng không tạo ra hai nguồn cấu hình mâu thuẫn.

### Kiểm soát model override theo request

Spring AI cho phép một số option được đặt ở cấu hình mặc định và có thể ghi đè trong request thông qua `ChatOptions` hoặc option riêng của provider. Tính năng này hữu ích khi một ứng dụng có nhiều tác vụ cần model khác nhau.

Nếu cho phép chọn model theo tác vụ:

- Xây dựng danh sách model được phê duyệt ở backend.
- Ánh xạ mã tác vụ nghiệp vụ sang model ID đã cấu hình.
- Kiểm tra model có hỗ trợ tính năng cần dùng và có quyền truy cập.
- Giới hạn quyền override ở service/adapter; không lấy tên model tùy ý từ request công khai.
- Ghi nhận model thực tế đã dùng trong telemetry mà không ghi secret.

Ví dụ, use case có thể yêu cầu tác vụ `summary` hoặc `classification`; adapter ánh xạ hai tác vụ này sang cấu hình đã duyệt. Use case không cần biết tên model của provider. Cách này giúp thay model theo môi trường hoặc theo chính sách chi phí mà không để người dùng điều khiển trực tiếp tài nguyên AI.

### Model thay đổi có thể làm thay đổi hành vi

Model mới có thể có cách token hóa, giới hạn context, chất lượng, latency, chi phí và hành vi tool khác model cũ. Trước khi thay model mặc định, cần kiểm tra prompt, structured output, streaming, usage metadata và các tiêu chí chất lượng của use case. Đừng coi việc đổi một chuỗi cấu hình là đủ để bảo đảm tương thích.

## 6. Tách cấu hình theo môi trường

Một ứng dụng có thể giữ property chung trong `application.yml` và phần khác biệt trong các file profile:

```text
src/main/resources/
  application.yml
  application-local.yml
  application-test.yml
  application-staging.yml
  application-prod.yml
```

Ví dụ file chung:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Ví dụ `application-local.yml` có thể dùng endpoint gateway local hoặc model server trong mạng phát triển:

```yaml
spring:
  ai:
    openai:
      base-url: ${OPENAI_BASE_URL:http://localhost:8081}
```

Production nên nhận API key và endpoint từ hệ thống triển khai hoặc secret/config manager. Không lưu key thật trong `application-prod.yml`. Việc profile local dùng HTTP hoặc model cục bộ không có nghĩa cấu hình đó được mang sang production.

Kích hoạt profile bằng cấu hình của môi trường chạy, chẳng hạn `SPRING_PROFILES_ACTIVE=local`. Cần kiểm tra profile thực sự được kích hoạt trong log khởi động hoặc actuator/config diagnostics đã được bảo vệ; không in giá trị secret khi hiển thị thông tin cấu hình.

## 7. Dùng cấu hình với `ChatClient` và `ChatModel`

Khi starter Spring AI tự cấu hình `ChatModel`, ứng dụng có thể inject `ChatClient.Builder` để tạo client:

```java
@Configuration
public class AiClientConfiguration {

    @Bean
    ChatClient chatClient(ChatClient.Builder builder) {
        return builder.build();
    }
}
```

Sau đó tầng tích hợp hoặc adapter dùng `ChatClient` để gửi prompt:

```java
@Service
public class ProductAnswerService {
    private final ChatClient chatClient;

    public ProductAnswerService(ChatClient chatClient) {
        this.chatClient = chatClient;
    }

    public String answer(String question) {
        return chatClient.prompt()
            .system("Trả lời ngắn gọn dựa trên dữ liệu được cung cấp.")
            .user(question)
            .call()
            .content();
    }
}
```

Ví dụ này minh họa cách dùng client đã được cấu hình. Trong ứng dụng có phân lớp rõ ràng, `ProductAnswerService` nên là adapter hoặc thành phần tích hợp; use case nghiệp vụ nên phụ thuộc vào interface của ứng dụng để có thể thay adapter và kiểm thử độc lập.

`ChatClient.Builder` thường kế thừa `ChatModel` đã được auto-configure từ starter. Khi cấu hình nhiều provider hoặc nhiều model, phải xác định builder/model nào được inject. Có thể dùng `@Qualifier`, `@Primary` hoặc cấu hình bean có điều kiện; không để ứng dụng chọn nhầm provider do có nhiều bean cùng loại.

## 8. Kiểm tra cấu hình và phát hiện lỗi sớm

Một cấu hình hợp lệ cần đáp ứng ít nhất ba điều kiện: key có thể được nạp và dùng để xác thực, endpoint có thể truy cập và đúng API, model ID hợp lệ với provider/tài khoản. Việc bind property thành công chưa chứng minh ba điều kiện này đều đúng.

### Kiểm tra khi khởi động

Có thể dùng validation cho các thuộc tính do ứng dụng tự quản lý, chẳng hạn tên profile logic, giới hạn đầu vào hoặc danh sách alias được phép. Không nên sao chép API key vào một properties class tùy chỉnh nếu starter đã có property tương ứng.

Kiểm tra cấu hình tĩnh nên xác nhận:

- Biến môi trường bắt buộc đã được cấp.
- Base URL có scheme và host hợp lệ theo chính sách.
- Model ID không rỗng và thuộc danh sách được triển khai cho môi trường.
- Các giới hạn token và timeout là số dương, nằm trong phạm vi đã chọn.
- Profile và provider starter phù hợp với cấu hình.

### Smoke test có kiểm soát

Một smoke test có thể gửi prompt ngắn đến provider sau khi deploy để xác nhận authentication, endpoint và model hoạt động. Cần giới hạn chi phí, không đưa dữ liệu người dùng thật vào request và không chạy quá thường xuyên. Không nên thực hiện request tốn phí mỗi lần health check của load balancer gọi endpoint.

### Không log cấu hình nhạy cảm

Có thể ghi provider, model ID, profile, host đã được lọc và trạng thái cấu hình. Không ghi API key, Authorization header hoặc toàn bộ environment. Khi ghi endpoint, cần cân nhắc endpoint nội bộ có thông tin nhạy cảm trong path/query hay không.

## 9. Chẩn đoán lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| `401 Unauthorized` | Key thiếu, sai, hết hiệu lực hoặc không đúng cách truyền | Kiểm tra biến môi trường, secret binding và cơ chế xác thực; xoay key nếu cần |
| `403 Forbidden` | Key hợp lệ nhưng project không có quyền | Kiểm tra quyền, project, region hoặc chính sách của provider |
| `404` hoặc model not found | Sai base URL/path hoặc model/deployment name | Đối chiếu endpoint và định danh model theo provider |
| DNS/connection refused | Host sai, dịch vụ chưa chạy hoặc network không thông | Kiểm tra DNS, port, firewall, container network và trạng thái dịch vụ |
| TLS/certificate error | Chứng thư không hợp lệ hoặc trust store thiếu CA | Sửa chain/chứng thư hoặc trust store; không tắt xác minh TLS trong production |
| `429 Too Many Requests` | Rate limit hoặc quota | Kiểm tra quota, concurrency, retry-after và backoff |
| Quota/billing error | Hết ngân sách hoặc billing chưa được bật | Kiểm tra project, billing và giới hạn usage |
| Request chạy nhưng dùng model ngoài dự kiến | Profile/property override hoặc request option ghi đè | Kiểm tra nguồn cấu hình có độ ưu tiên cao và model option cuối cùng |
| Request timeout | Endpoint chậm, gateway hoặc timeout quá ngắn | Kiểm tra latency từng hop và đặt timeout phù hợp với tác vụ |

Khi chẩn đoán, không gửi API key hoặc Authorization header vào ticket. Có thể cung cấp request ID, thời điểm, provider, model, mã lỗi và endpoint đã được che thông tin nhạy cảm.

## 10. Kiểm thử cấu hình và tích hợp

Nên chia kiểm thử thành các mức khác nhau:

1. **Kiểm thử property binding**: xác nhận giá trị mặc định, biến môi trường ghi đè và cấu hình thiếu bắt buộc được phát hiện.
2. **Kiểm thử profile**: xác nhận local/test/prod nạp đúng endpoint và model đã định nghĩa.
3. **Kiểm thử bean wiring**: khi có nhiều `ChatModel` hoặc `ChatClient`, xác nhận adapter nhận đúng bean.
4. **Kiểm thử adapter**: dùng mock hoặc fake để xác nhận prompt, options và response được ánh xạ đúng.
5. **Integration test**: gọi provider thật với key test có quyền giới hạn, model đã phê duyệt và dữ liệu không nhạy cảm.

Ví dụ kiểm thử cấu hình nên tập trung vào việc ứng dụng đọc đúng property, thay vì so sánh API key thật. Có thể dùng giá trị giả cho test context nếu adapter không thực hiện request mạng. Nếu test khởi động đầy đủ Spring AI auto-configuration, bảo đảm các giá trị giả không thể vô tình trỏ tới production.

Integration test nên xác nhận provider có thể xác thực, endpoint nhận request và model được chỉ định có phản hồi. Do nội dung LLM không tất định, không nên phụ thuộc vào một chuỗi câu trả lời cố định. Hãy kiểm tra trạng thái hoàn tất, định dạng, trường bắt buộc và tiêu chí chất lượng phù hợp.

## 11. Những sai lầm cần tránh

| Sai lầm | Tác động | Cách làm phù hợp |
|---|---|---|
| Commit API key vào YAML | Lộ bí mật qua lịch sử Git và bản build | Dùng secret injection |
| Gửi key từ frontend | Người dùng có thể trích xuất và lạm dụng key | Chỉ backend gọi provider |
| Đặt endpoint tùy ý từ request người dùng | Nguy cơ SSRF và truy cập mạng nội bộ | Dùng endpoint allowlist do server quản lý |
| Dùng model ID của provider khác | Lỗi model không tồn tại hoặc sai tính năng | Kiểm tra model theo provider và tài khoản |
| Dùng một biến `MODEL` cho mọi tác vụ | Khó biết model nào phục vụ chức năng nào | Đặt tên cấu hình theo provider/tác vụ |
| Đổi model mà không chạy integration test | Có thể hỏng tool, streaming hoặc structured output | Kiểm thử tương thích và chất lượng |
| In toàn bộ cấu hình khi startup | Có thể làm lộ key hoặc endpoint nội bộ | Log trạng thái và giá trị đã lọc |
| Dùng HTTP hoặc tắt TLS ở production | Dữ liệu và thông tin xác thực có thể bị lộ | Dùng HTTPS và xác minh chứng thư |

## 12. Quy trình cấu hình khi triển khai

Khi đưa một tính năng Spring AI lên môi trường mới, hãy thực hiện theo thứ tự:

1. Chọn provider và xác nhận starter/version đang dùng.
2. Xác định endpoint mặc định, gateway hoặc endpoint riêng mà ứng dụng được phép gọi.
3. Chọn model ID hoặc deployment name tương thích với provider và tính năng cần dùng.
4. Tạo API key riêng cho môi trường, với quyền tối thiểu cần thiết.
5. Cấp key qua secret manager hoặc biến môi trường; không đưa secret vào repository.
6. Đặt base URL và model trong cấu hình Spring Boot/profile phù hợp.
7. Xác nhận property được bind, bean `ChatModel`/`ChatClient` được tạo đúng và không có xung đột provider.
8. Chạy smoke test có giới hạn để xác minh authentication, endpoint và model.
9. Theo dõi usage, latency, quota và lỗi; xoay vòng key theo chính sách bảo mật.
10. Khi thay provider hoặc model, chạy lại integration test và đánh giá chất lượng trước khi rollout.

## Kết luận

API key xác định quyền xác thực, base URL xác định đích gửi request và model ID xác định mô hình xử lý. Spring Boot giúp cung cấp các giá trị này từ cấu hình theo môi trường; Spring AI dùng property của provider starter để tạo và cấu hình `ChatModel`, từ đó `ChatClient` có thể gọi model qua API thống nhất.

Giữ API key trong secret manager hoặc biến môi trường, quản lý endpoint như cấu hình hạ tầng đáng tin cậy và chọn model từ danh sách đã được kiểm tra. Khi ba giá trị này được cấu hình rõ ràng, ứng dụng dễ triển khai giữa các môi trường, dễ chẩn đoán lỗi và giảm nguy cơ lộ bí mật hoặc gọi nhầm model.
