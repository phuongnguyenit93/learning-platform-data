# Chuẩn bị cấu hình và bí mật cho từng môi trường

Ứng dụng Spring AI thường chạy ở nhiều môi trường: máy phát triển cá nhân, môi trường kiểm thử, staging và production. Mỗi môi trường có thể dùng provider, model, endpoint, giới hạn token, timeout, quota và credential khác nhau. Nếu những giá trị này bị gắn cứng trong mã nguồn hoặc file cấu hình được đóng gói vào ứng dụng, việc triển khai dễ gây nhầm lẫn, rò rỉ secret hoặc gửi dữ liệu đến sai dịch vụ.

Spring Boot hỗ trợ externalized configuration để ứng dụng nhận cấu hình từ file, profile, biến môi trường, tham số JVM, command line hoặc config tree. Spring AI dùng các property này để cấu hình provider và model. Secret như API key phải được cấp từ hệ thống quản lý bí mật hoặc môi trường triển khai, với quyền tối thiểu và thời hạn phù hợp.

Bài học này hướng dẫn chuẩn bị cấu hình theo từng môi trường, tách cấu hình thông thường khỏi credential, kiểm tra giá trị khi khởi động và triển khai an toàn. Ví dụ dùng Spring Boot với Spring AI; tên property cụ thể có thể thay đổi theo provider integration và phiên bản Spring AI đang sử dụng.

Sau bài học, bạn có thể:

- Phân biệt cấu hình ứng dụng, cấu hình provider và secret.
- Dùng externalized configuration và Spring profiles cho local, test, staging, production.
- Cấp API key từ biến môi trường, config tree hoặc secret manager.
- Khai báo cấu hình có kiểu và xác thực các giá trị bắt buộc khi khởi động.
- Quản lý model, endpoint, timeout, token limit và lựa chọn provider theo môi trường.
- Giữ secret khỏi repository, image, log, artifact và client.
- Thiết kế quyền truy cập, xoay vòng và thu hồi credential.
- Kiểm thử cấu hình mà không dùng API key production.
- Phát hiện cấu hình thiếu, sai hoặc bị ghi đè trước khi nhận traffic.

## 1. Phân biệt cấu hình và secret

Không phải mọi property đều có cùng mức độ nhạy cảm. Hãy phân loại trước khi chọn nơi lưu:

| Loại | Ví dụ | Nơi quản lý phù hợp |
|---|---|---|
| Cấu hình hành vi | Feature flag, giới hạn prompt, timeout, số lần retry | File cấu hình theo môi trường hoặc config service |
| Cấu hình provider | Provider, model ID, base URL, embedding model | Spring Boot configuration, deployment configuration |
| Secret | API key, access token, private key, password | Secret manager, secret store của nền tảng, config tree được mount |
| Dữ liệu runtime | Conversation ID, prompt, response, tool arguments | Request/service layer; không phải application configuration |

Ví dụ, tên model có thể là cấu hình không bí mật; API key dùng để gọi model là secret. Base URL thường không phải credential nhưng vẫn cần kiểm soát vì nó quyết định request được gửi đến dịch vụ nào. Không để người dùng cuối tùy ý thay base URL nếu ứng dụng không có cơ chế allowlist.

Một nguyên tắc hữu ích là:

- Cấu hình mô tả ứng dụng nên hoạt động như thế nào.
- Secret chứng minh ứng dụng được phép truy cập tài nguyên nào.
- Dữ liệu runtime mô tả request cụ thể của người dùng.

Không đưa prompt, hội thoại hoặc dữ liệu khách hàng vào application YAML chỉ để tiện cấu hình. Những dữ liệu đó thuộc luồng xử lý và cần chính sách quyền truy cập/retention riêng.

## 2. Externalized configuration trong Spring Boot

Externalized configuration cho phép cùng một artifact chạy với nhiều cấu hình mà không cần sửa mã nguồn. Ứng dụng đọc property từ nhiều nguồn; nguồn có độ ưu tiên cao hơn có thể ghi đè nguồn thấp hơn.

Các nguồn thường gặp:

- File cấu hình trong classpath như `application.yaml`.
- File profile như `application-prod.yaml`.
- File cấu hình bên ngoài artifact.
- OS environment variables.
- Java system properties.
- Command-line arguments.
- `SPRING_APPLICATION_JSON`.
- Config tree được mount từ nền tảng triển khai.

Thứ tự ưu tiên chính xác phụ thuộc loại nguồn và phiên bản Spring Boot. Khi một giá trị khác với mong đợi, hãy kiểm tra profile đang active, nguồn cấu hình đã import và các giá trị override từ môi trường triển khai. Không giả định property trong file luôn thắng biến môi trường.

### 2.1. Giữ cấu hình dùng chung trong application.yaml

File cấu hình chung nên chứa những giá trị không bí mật và áp dụng cho nhiều môi trường:

~~~yaml
spring:
  application:
    name: spring-ai-service
  ai:
    openai:
      chat:
        options:
          temperature: 0.2

app:
  ai:
    request-timeout: 30s
    max-input-characters: 12000
    max-output-tokens: 1200
    retry:
      max-attempts: 2
~~~

Đây là cấu hình minh họa. Hãy xác nhận property được provider integration hỗ trợ trong phiên bản dự án. Không đặt API key thật trong file này.

### 2.2. Tách profile theo môi trường

Một cấu trúc đơn giản:

~~~text
src/main/resources/
  application.yaml
  application-local.yaml
  application-test.yaml
  application-staging.yaml
  application-prod.yaml
~~~

Profile có thể thay đổi model, endpoint, timeout, giới hạn token hoặc các feature flag:

~~~yaml
# application-local.yaml
app:
  ai:
    request-timeout: 60s
    max-output-tokens: 800
~~~

~~~yaml
# application-prod.yaml
app:
  ai:
    request-timeout: 30s
    max-output-tokens: 1600
    retry:
      max-attempts: 2
~~~

Kích hoạt profile từ môi trường triển khai:

~~~text
SPRING_PROFILES_ACTIVE=prod
~~~

Không xem profile là ranh giới bảo mật. File `application-prod.yaml` có thể nằm trong artifact và được đọc bởi người có quyền truy cập artifact. Chỉ đặt cấu hình không bí mật trong profile file; cấp credential từ secret store.

### 2.3. Tránh tạo quá nhiều profile chồng lấn

Profile nên biểu diễn khác biệt có chủ đích giữa môi trường. Nếu có nhiều profile như `prod`, `region-a`, `provider-x`, hãy ghi rõ profile nào được kích hoạt cùng nhau và property nào ghi đè property nào.

Không tạo profile chỉ để lưu một API key. Credential cần được quản lý theo cơ chế secret, không phụ thuộc việc developer có nhớ bật đúng profile hay không.

## 3. Cấu hình Spring AI provider

Spring AI cung cấp property theo từng provider integration. Ví dụ minh họa cho OpenAI:

~~~yaml
spring:
  ai:
    openai:
      chat:
        options:
          model: example-model
          temperature: 0.2
~~~

Model ID trong ví dụ chỉ mang tính minh họa. Trong ứng dụng thực tế, credential và model có thể được bind từ nguồn runtime như sau:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY}
      chat:
        options:
          model: ${SPRING_AI_OPENAI_CHAT_MODEL}
~~~

Các property như `spring.ai.openai.api-key` và `spring.ai.openai.chat.options.model` là ví dụ theo OpenAI integration. Provider khác có namespace và tên property riêng; kiểm tra reference documentation đúng phiên bản Spring AI trong dự án.

### 3.1. Cấu hình endpoint và model rõ ràng

Nếu dùng endpoint tùy chỉnh hoặc gateway nội bộ, đặt base URL theo cấu hình của provider integration và chỉ cho phép endpoint đã được phê duyệt. Không lấy URL provider trực tiếp từ request người dùng.

Model ID nên được cấu hình rõ theo môi trường. Tránh phụ thuộc vào default model ngầm vì default có thể thay đổi theo phiên bản thư viện hoặc cấu hình provider. Khi nâng phiên bản, kiểm tra model ID, capability, context window, structured output, streaming và multimodal support.

### 3.2. Cấu hình nhiều provider

Nếu ứng dụng hỗ trợ nhiều provider:

- Cấp credential riêng cho từng provider.
- Chọn provider bằng cấu hình backend có kiểm soát.
- Kiểm tra model ID tương ứng với provider.
- Không chuyển API key của provider này sang request của provider khác.
- Ghi nhận provider/model đã chọn ở metadata observability, không ghi credential.
- Kiểm thử fallback và hành vi khi provider chính không khả dụng.

Không tự động fallback sang provider khác nếu việc chuyển vùng xử lý hoặc điều khoản dữ liệu chưa được phê duyệt. Fallback có thể thay đổi nơi dữ liệu được gửi đến và capability của model.

## 4. Cấp secret qua environment variables

Với môi trường đơn giản, nền tảng triển khai có thể cấp secret dưới dạng environment variable. File cấu hình tham chiếu tên biến thay vì chứa giá trị:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${SPRING_AI_OPENAI_API_KEY}
~~~

Ở runtime, nền tảng cấp giá trị cho biến `SPRING_AI_OPENAI_API_KEY`. Giá trị thật không cần xuất hiện trong repository hoặc image.

Environment variable là cách phổ biến, nhưng không phải secret vault. Người có quyền xem process environment, cấu hình container hoặc diagnostic dump có thể đọc được giá trị. Hạn chế quyền truy cập host/container và tránh in environment trong log.

Không đặt giá trị bí mật trong:

- Source code hoặc test fixture đã commit.
- `application.yaml` hoặc profile YAML trong repository.
- Dockerfile `ARG`/`ENV`.
- Docker build arguments.
- Command line có thể xuất hiện trong process listing hoặc shell history.
- CI log, artifact, cache, crash dump hoặc support bundle.

Với local development, có thể dùng secret store cá nhân hoặc file local nằm ngoài repository. File ví dụ như `.env.example` chỉ chứa tên biến và placeholder; file chứa giá trị thật phải được loại khỏi version control và được bảo vệ theo quyền của máy.

## 5. Cấp secret bằng config tree

Spring Boot hỗ trợ config tree để đọc property từ các file trong một thư mục được mount. Cách này hữu ích khi nền tảng cung cấp secret dưới dạng file.

Ví dụ, thư mục secret được mount tại `/run/secrets/`:

~~~text
/run/secrets/
  spring.ai.openai.api-key
~~~

File `spring.ai.openai.api-key` chứa giá trị secret. Cấu hình import:

~~~yaml
spring:
  config:
    import: configtree:/run/secrets/
~~~

Spring Boot đọc tên file như property key và nội dung file như property value. Tên file trong ví dụ phải khớp property mà provider integration sử dụng.

Nếu secret bắt buộc trong production, tránh dùng tiền tố `optional:` cho config import. Dùng optional có thể khiến ứng dụng tiếp tục khởi động khi secret chưa được mount, rồi chỉ thất bại khi request đầu tiên gọi model. Fail fast giúp phát hiện lỗi triển khai sớm.

Mount secret ở chế độ read-only, giới hạn user/group có quyền đọc và không đưa thư mục secret vào image. Không copy secret file vào thư mục làm việc hoặc log nội dung file khi chẩn đoán.

## 6. Secret manager và nền tảng triển khai

Trong production, ưu tiên secret manager hoặc cơ chế quản lý secret gốc của nền tảng:

- Secret manager của cloud provider.
- Kubernetes Secrets được bảo vệ bằng RBAC và encryption at rest.
- Docker/Swarm secrets.
- Vault hoặc hệ thống quản lý credential của tổ chức.
- Workload identity hoặc cơ chế cấp credential ngắn hạn nếu provider hỗ trợ.

Luồng điển hình:

1. Workload được xác thực với nền tảng.
2. Workload chỉ được phép đọc secret cần cho service đó.
3. Nền tảng cấp secret qua file mount hoặc biến môi trường.
4. Spring Boot bind property khi khởi động.
5. Ứng dụng sử dụng credential khi gọi provider.
6. Quyền đọc, lịch sử truy cập và vòng đời secret được quản lý tập trung.

Không dùng một key dùng chung cho local, staging và production. Tạo credential riêng để có thể giới hạn quota, thu hồi và điều tra theo môi trường.

### 6.1. Kubernetes Secret

Kubernetes Secret có thể được mount thành file hoặc inject thành environment variable. Cần cấu hình RBAC để chỉ workload cần thiết được đọc secret; bật encryption at rest cho dữ liệu secret trong etcd theo chính sách cluster; giới hạn quyền truy cập node và namespace.

Không đặt secret trong ConfigMap. Không commit manifest chứa giá trị base64 của secret: base64 là encoding, không phải encryption. Với GitOps, dùng external secret operator hoặc cơ chế mã hóa/secret reference đã được tổ chức phê duyệt.

### 6.2. Workload identity

Nếu provider hoặc gateway hỗ trợ identity-based authentication, cân nhắc credential ngắn hạn thay cho API key dài hạn. Khi đó cần cấu hình audience, scope, role binding và thời hạn token đúng. Không tự tạo token trong prompt hoặc để model xử lý quy trình cấp credential.

## 7. Tạo cấu hình có kiểu và fail fast khi khởi động

Các property riêng của ứng dụng nên được gom bằng `@ConfigurationProperties` thay vì rải nhiều `@Value` ở các class. Cách này giúp nhóm cấu hình, kiểm tra kiểu và áp dụng validation.

Ví dụ:

~~~java
@Validated
@ConfigurationProperties(prefix = "app.ai")
public record AiRuntimeProperties(
    @NotBlank String provider,
    @NotBlank String model,
    @NotNull Duration requestTimeout,
    @Min(1) @Max(100000) int maxInputCharacters,
    @Min(1) @Max(8192) int maxOutputTokens
) {}
~~~

Đăng ký properties bằng `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(AiRuntimeProperties.class)`:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class AiApplication {
    public static void main(String[] args) {
        SpringApplication.run(AiApplication.class, args);
    }
}
~~~

Ví dụ cần có Jakarta Bean Validation implementation trên classpath. Nếu thiếu property bắt buộc hoặc giá trị ngoài miền, ứng dụng nên thất bại khi khởi động thay vì chạy với cấu hình nửa vời.

### 7.1. Kiểm tra cấu hình provider bắt buộc

Property API key do Spring AI quản lý. Hãy bảo đảm property tương ứng có mặt trong nguồn cấu hình được cấp. Không log giá trị key khi kiểm tra. Có thể kiểm tra trạng thái có/không, nhưng không ghi prefix, suffix hoặc hash của secret ra log trừ khi có quy trình bảo mật cho việc đó.

Không dùng default giả như chuỗi rỗng hoặc chuỗi “changeme” trong production. Nếu ứng dụng cần chạy không có provider ở một số môi trường, biểu diễn rõ bằng feature flag và điều kiện tạo bean; đừng để lỗi chỉ xuất hiện khi endpoint đầu tiên được gọi.

### 7.2. Giới hạn cấu hình theo capability

Validation kiểu dữ liệu không đủ để xác nhận model hỗ trợ cấu hình. Ví dụ, token limit hợp lệ về số học có thể vượt giới hạn model. Khi khởi động hoặc khi deploy:

- Kiểm tra provider/model được phép dùng.
- Đối chiếu token limit và context window.
- Kiểm tra tính năng streaming/structured output/multimodal cần thiết.
- Xác định timeout và retry phù hợp.
- Xác định quota/budget và giới hạn đồng thời.

Các kiểm tra capability có thể nằm trong deployment validation hoặc startup check. Tránh gọi model tốn phí ở mỗi lần health check.

## 8. Cấu hình theo môi trường

Một bảng cấu hình giúp review khác biệt giữa các môi trường:

| Thành phần | Local | Test/CI | Staging | Production |
|---|---|---|---|---|
| Provider | Mock hoặc sandbox | Fake/mock mặc định | Provider thử nghiệm được phê duyệt | Provider đã được phê duyệt |
| Credential | Secret cá nhân | Không dùng key production | Key riêng, quota thấp | Key riêng, scope tối thiểu |
| Model | Model dev phù hợp | Stub hoặc model test khi cần | Model gần production | Model đã xác nhận capability |
| Timeout | Linh hoạt cho debug | Ngắn và xác định | Gần production | Theo SLO |
| Retry | Ít lần | Thường tắt với fake | Có giới hạn | Backoff, jitter và budget |
| Logging | Debug có redaction | Không log secret/prompt thật | Metadata có kiểm soát | Metadata tối thiểu, retention chặt |
| Dữ liệu | Synthetic/sample | Synthetic | Dữ liệu đã được phê duyệt | Theo policy và quyền truy cập |

Không dùng production credential để chạy test local hoặc CI. Không gửi dữ liệu khách hàng thật đến provider thử nghiệm nếu chưa được phê duyệt.

## 9. Bảo vệ secret trong CI/CD

Pipeline build/deploy cần lấy secret từ kho được bảo vệ ở thời điểm deploy:

- Dùng secret store/credential binding của CI.
- Giới hạn job và branch nào được phép đọc secret production.
- Mask giá trị trong log nhưng không dựa vào masking như biện pháp duy nhất.
- Không ghi secret vào artifact, cache hoặc file build output.
- Không đưa secret vào build args của Docker.
- Tách quyền build image và quyền deploy production.
- Dùng short-lived credential nếu nền tảng hỗ trợ.
- Audit ai/runner nào đã đọc secret.

Build artifact nên giống nhau giữa các môi trường; cấu hình và secret được inject khi chạy. Cách này giảm nguy cơ một image staging vô tình chứa credential production.

Ví dụ pipeline chỉ tham chiếu tên secret:

~~~yaml
env:
  SPRING_AI_OPENAI_API_KEY: ${CI_SECRET_SPRING_AI_OPENAI_API_KEY}
  SPRING_PROFILES_ACTIVE: prod
~~~

Đây là minh họa cú pháp khái quát; mỗi CI provider có cách tham chiếu secret riêng. Không đặt giá trị thật trong pipeline YAML.

## 10. Xoay vòng, thu hồi và phân quyền credential

API key dài hạn có thể bị lộ qua log, máy developer, image hoặc hệ thống bên thứ ba. Cần quy trình vòng đời:

1. Tạo key riêng cho môi trường và workload.
2. Cấp quyền tối thiểu, quota và budget phù hợp.
3. Lưu trong secret manager.
4. Cấp key cho workload qua runtime.
5. Theo dõi usage và cảnh báo bất thường.
6. Xoay vòng theo lịch hoặc khi có dấu hiệu lộ.
7. Thu hồi key cũ sau khi workload dùng key mới thành công.

Khi xoay vòng, tránh thu hồi key cũ trước khi key mới đã được cấp và xác minh. Nếu ứng dụng chỉ đọc secret lúc khởi động, cần restart/rollout có kiểm soát để nạp giá trị mới. Không giả định Spring Boot tự động reload mọi secret mount hoặc provider client tự thay credential đang giữ trong bộ nhớ.

Nếu nghi ngờ key bị lộ:

- Thu hồi credential bị ảnh hưởng.
- Cấp key mới và triển khai lại workload.
- Kiểm tra usage, request bất thường và chi phí.
- Xác định nguồn rò rỉ và xóa bản sao có thể kiểm soát.
- Không ghi lại key bị lộ vào ticket hoặc chat hỗ trợ.

## 11. Không làm lộ secret qua Actuator, logs và diagnostics

Spring Boot Actuator có thể cung cấp endpoint thông tin cấu hình và môi trường. Các endpoint như `env` và `configprops` có thể tiết lộ tên property, nguồn cấu hình hoặc giá trị nếu cấu hình exposure/masking không phù hợp.

Nguyên tắc:

- Chỉ expose endpoint cần thiết.
- Bảo vệ bằng authentication/authorization và network policy.
- Không mở endpoint môi trường/configuration ra internet công khai.
- Kiểm tra masking/sanitization trên đúng phiên bản Spring Boot.
- Không log toàn bộ Environment hoặc bean cấu hình có secret.
- Không in exception/provider request chứa authorization header.
- Không đưa secret vào trace baggage, metric label hoặc health response.

Health endpoint nên trả trạng thái tổng quát, không trả API key, endpoint nội bộ hoặc nguyên nhân chi tiết có thể giúp kẻ tấn công. Diagnostic bundle cần redaction trước khi chia sẻ.

## 12. Kiểm thử cấu hình và secret

Kiểm thử cấu hình phải xác nhận ứng dụng nhận đúng giá trị cho từng môi trường mà không phụ thuộc credential thật.

### 12.1. Test binding và validation

Dùng `ApplicationContextRunner` hoặc `@SpringBootTest` với property test:

~~~java
class AiRuntimePropertiesTest {

    @Test
    void bindsValidProperties() {
        new ApplicationContextRunner()
            .withUserConfiguration(AiPropertiesTestConfig.class)
            .withPropertyValues(
                "app.ai.provider=openai",
                "app.ai.model=test-model",
                "app.ai.request-timeout=5s",
                "app.ai.max-input-characters=4000",
                "app.ai.max-output-tokens=500"
            )
            .run(context -> {
                assertThat(context).hasNotFailed();
                AiRuntimeProperties properties =
                    context.getBean(AiRuntimeProperties.class);
                assertThat(properties.model()).isEqualTo("test-model");
            });
    }

    @TestConfiguration
    @EnableConfigurationProperties(AiRuntimeProperties.class)
    static class AiPropertiesTestConfig {}
}
~~~

Test thêm trường hợp thiếu model, timeout null/không hợp lệ, token limit bằng 0 và giá trị vượt giới hạn. Mục tiêu là ứng dụng báo lỗi cấu hình rõ ràng ngay lúc khởi động.

### 12.2. Test profile và precedence

Tạo test xác nhận:

- Profile local dùng endpoint/model local.
- Profile test dùng fake provider hoặc mock bean.
- Profile staging và production không dùng default model ngoài ý muốn.
- Biến môi trường/override được áp dụng theo precedence đã dự kiến.
- Cấu hình production thiếu secret làm deployment fail fast.

Không test bằng cách in toàn bộ property source ra log. Assert giá trị không nhạy cảm và chỉ assert secret tồn tại/không tồn tại mà không đọc hoặc in nội dung thật.

### 12.3. Test secret không xuất hiện trong log

Trong test, dùng secret giả duy nhất như `test-secret-never-log`. Ghi log qua test appender, kích hoạt nhánh lỗi provider và xác nhận marker không xuất hiện. Không dùng key thật trong test này.

### 12.4. Test provider bằng fake

Unit/integration test thông thường nên dùng fake `ChatModel` hoặc adapter để kiểm tra luồng ứng dụng. Test gọi provider thật cần được tách riêng, có credential test riêng, quota giới hạn và dữ liệu tổng hợp.

Không làm cho build thông thường phụ thuộc API key của developer. Nếu thiếu credential integration, test provider thật có thể được đánh dấu/tag riêng để chỉ chạy trong pipeline phù hợp.

## 13. Quy trình chuẩn bị một môi trường mới

Khi triển khai một môi trường mới, thực hiện theo trình tự:

1. Chọn provider và model đã được phê duyệt.
2. Xác nhận model có capability cần cho ứng dụng.
3. Chọn base URL/region và network egress được phép.
4. Tạo credential riêng cho môi trường.
5. Lưu credential vào secret manager.
6. Cấp workload identity/quyền đọc secret tối thiểu.
7. Thiết lập profile và non-secret configuration.
8. Kiểm tra binding, validation và startup fail-fast.
9. Chạy smoke test bằng dữ liệu tổng hợp.
10. Xác minh logs/Actuator không tiết lộ secret.
11. Theo dõi usage, latency, lỗi và budget sau rollout.
12. Ghi nhận owner, rotation date và quy trình revoke.

Không bật traffic người dùng thật cho tới khi credential, model, endpoint và policy dữ liệu đã được xác nhận.

## 14. Những lỗi cấu hình thường gặp

| Cách làm | Vấn đề | Cách cải thiện |
|---|---|---|
| Commit API key vào YAML | Secret tồn tại trong Git history và artifact | Dùng secret manager/runtime injection |
| Dùng chung key mọi môi trường | Khó giới hạn quota và thu hồi | Credential riêng theo workload/environment |
| Đặt secret trong profile file | Profile không phải secret vault | Profile chỉ chứa non-secret config |
| Dùng Docker ARG cho API key | Build metadata/layer có thể lưu giá trị | Inject secret lúc runtime |
| Dùng default model ngầm | Nâng version có thể đổi hành vi | Khai báo model ID rõ ràng |
| Dùng optional config tree cho secret bắt buộc | Ứng dụng khởi động thiếu credential | Fail fast ở production |
| Log toàn bộ Environment | Rò rỉ secret | Log metadata đã lọc |
| Expose Actuator env công khai | Lộ cấu hình nội bộ | Giới hạn endpoint và bảo vệ truy cập |
| Xoay key nhưng không reload workload | Ứng dụng tiếp tục dùng key cũ | Rollout/reload có kiểm soát |
| Fallback provider không review | Dữ liệu có thể chuyển sang nơi xử lý khác | Phê duyệt provider/region và test fallback |

## 15. Bài tập thực hành

Chuẩn bị cấu hình cho một dịch vụ Spring AI chạy local, test và production:

1. Tạo `application.yaml` cho cấu hình dùng chung không bí mật.
2. Tạo profile `local`, `test` và `prod` với khác biệt rõ ràng.
3. Cấu hình provider/model qua property Spring AI tương ứng.
4. Tham chiếu API key qua environment variable hoặc config tree.
5. Tạo `AiRuntimeProperties` bằng `@ConfigurationProperties` và validation.
6. Viết test binding hợp lệ, thiếu property và giá trị ngoài miền.
7. Viết test xác nhận profile test không dùng credential production.
8. Dùng fake provider cho test thông thường.
9. Tạo secret giả và xác nhận log/diagnostic không in giá trị đó.
10. Viết runbook ngắn mô tả cách cấp, xoay vòng và thu hồi key.
11. Kiểm tra container image không chứa file secret hoặc `.env` thật.
12. Thực hiện smoke test bằng dữ liệu tổng hợp trước khi bật traffic.

Hoàn thành khi cùng một artifact có thể chạy ở các môi trường bằng cấu hình runtime, ứng dụng từ chối khởi động khi thiếu property bắt buộc và không có secret thật trong source, image, log hoặc test.

## 16. Những điểm cần nhớ

- Externalized configuration cho phép cùng artifact chạy với cấu hình khác nhau.
- Spring profiles dùng để phân biệt cấu hình môi trường, không phải nơi lưu secret.
- Provider/model/base URL cần được khai báo rõ và kiểm soát theo môi trường.
- API key phải được cấp từ secret manager hoặc runtime secret store.
- Config tree hữu ích khi nền tảng mount secret thành file; secret bắt buộc nên làm ứng dụng fail fast nếu thiếu.
- Dùng `@ConfigurationProperties` và validation cho cấu hình riêng của ứng dụng.
- Không commit secret, đưa secret vào Docker build args, log hoặc Actuator công khai.
- Dùng credential riêng, quyền tối thiểu và quy trình xoay vòng/thu hồi.
- Test profile, property precedence và provider adapter bằng dữ liệu giả/fake.
- Chỉ bật traffic sau khi xác minh provider, model, endpoint, credential và policy dữ liệu.

## Tài liệu tham khảo

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Profiles](https://docs.spring.io/spring-boot/reference/features/profiles.html)
- [Spring Boot — Configuration Metadata and @ConfigurationProperties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties)
- [Spring Boot — Config Data Imports and Configuration Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.importing)
- [Spring AI — Model API](https://docs.spring.io/spring-ai/reference/api/)
