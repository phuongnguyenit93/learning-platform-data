# Xác thực cấu hình bắt buộc và phát hiện sai cấu hình sớm

Một ứng dụng Spring Boot có thể khởi động thành công nhưng vẫn thất bại ở lần gọi AI đầu tiên vì thiếu API key, sai model ID, endpoint không hợp lệ hoặc chọn nhầm provider. Nếu các giá trị cấu hình nằm rải rác trong `@Value` và chỉ được kiểm tra khi chạy đến một nhánh code, lỗi thường xuất hiện muộn và khó truy nguyên.

Với `SPRING_AI_CORE`, nên gom cấu hình thuộc ứng dụng vào một đối tượng có kiểu, khai báo rõ giá trị bắt buộc và xác thực chúng ngay khi Spring tạo application context. Sau đó, dùng một smoke test có kiểm soát để kiểm tra kết nối thật khi môi trường cần xác minh cả credential, endpoint và model. Hai bước này kiểm tra hai loại vấn đề khác nhau: cấu hình có hợp lệ về mặt cấu trúc hay không, và dịch vụ AI có thực sự sẵn sàng hay không.

## 1. Phân biệt kiểm tra cấu hình và kiểm tra kết nối

Các lỗi cấu hình thường chia thành ba nhóm:

| Nhóm | Ví dụ | Thời điểm phát hiện phù hợp |
|---|---|---|
| Thiếu hoặc sai giá trị | API key rỗng, model ID trống, provider không hợp lệ | Khi bind và validate cấu hình lúc khởi động |
| Không nhất quán giữa các giá trị | Chọn OpenAI nhưng thiếu API key; chọn Ollama nhưng URL không hợp lệ | Khi validate toàn bộ nhóm cấu hình |
| Phụ thuộc bên ngoài không sẵn sàng | DNS lỗi, key bị thu hồi, hết quota, model không tồn tại | Khi chạy kiểm tra kết nối hoặc lời gọi thật |

`@ConfigurationProperties` kết hợp Bean Validation xử lý hai nhóm đầu. Nó không thể xác minh một API key có được provider chấp nhận hay model ID có quyền truy cập hay không nếu chưa gửi request. Vì vậy, không nên coi việc Spring context khởi động thành công là bằng chứng đầy đủ cho kết nối AI.

## 2. Khai báo cấu hình có kiểu bằng ConfigurationProperties

Trước tiên, thêm starter validation vào ứng dụng cùng với starter model của provider đang dùng. Ví dụ Maven:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
```

Phiên bản các module Spring AI cần được quản lý bằng BOM tương thích với Spring Boot của dự án. Nếu triển khai bằng Ollama, dùng starter Ollama thay cho starter OpenAI trong cấu hình đơn provider của ví dụ. Tên artifact có thể khác ở các dòng Spring AI cũ.

Tạo một record để gom các thuộc tính AI của ứng dụng:

```java
package com.example.ai.config;

import java.net.URI;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "app.ai")
@Validated
public record AiProperties(
        @NotNull Provider provider,
        @NotBlank String model,
        OpenAi openai,
        Ollama ollama) {

    @AssertTrue(message = "app.ai.openai.api-key is required when provider is OPENAI")
    public boolean isOpenAiConfigured() {
        return provider != Provider.OPENAI
                || (openai != null && hasText(openai.apiKey()));
    }

    @AssertTrue(message = "app.ai.ollama.base-url must be an absolute HTTP(S) URL when provider is OLLAMA")
    public boolean isOllamaConfigured() {
        if (provider != Provider.OLLAMA || ollama == null || ollama.baseUrl() == null) {
            return provider != Provider.OLLAMA;
        }

        URI uri = ollama.baseUrl();
        String scheme = uri.getScheme();
        return uri.isAbsolute()
                && uri.getHost() != null
                && ("http".equalsIgnoreCase(scheme) || "https".equalsIgnoreCase(scheme));
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    public enum Provider {
        OPENAI,
        OLLAMA
    }

    public record OpenAi(String apiKey) {
    }

    public record Ollama(URI baseUrl) {
    }
}
```

Các điểm cần chú ý:

- `@ConfigurationProperties(prefix = "app.ai")` gom các giá trị có tiền tố `app.ai` thành một đối tượng Java.
- `@Validated` yêu cầu Spring thực hiện Bean Validation sau khi bind cấu hình.
- `@NotNull` yêu cầu phải chọn provider; `@NotBlank` yêu cầu model ID có nội dung.
- Hai phương thức `@AssertTrue` kiểm tra điều kiện phụ thuộc vào provider đã chọn. Khi chọn OpenAI, API key phải có nội dung; khi chọn Ollama, base URL phải là URI HTTP hoặc HTTPS hợp lệ.
- Các record lồng nhau gom thuộc tính theo provider. Phần không được chọn có thể vắng mặt mà không làm validation thất bại.

Đây là kiểm tra cấu hình ứng dụng. API key có nội dung không đồng nghĩa key đúng; URI hợp lệ không đồng nghĩa endpoint đang hoạt động. Các bước kiểm tra bên ngoài sẽ được thực hiện riêng.

## 3. Bật quét ConfigurationProperties

Đăng ký việc quét các lớp có `@ConfigurationProperties` trên package của ứng dụng:

```java
package com.example;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class Application {

    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

`@ConfigurationPropertiesScan` tìm các lớp cấu hình trong package của lớp ứng dụng và các package con. Nếu dự án đã dùng `@EnableConfigurationProperties(AiProperties.class)` ở một lớp cấu hình, có thể dùng cách đó thay thế; không cần đăng ký cùng một properties bean theo hai cách.

Khi bind hoặc validation thất bại, Spring Boot dừng quá trình tạo application context và báo thuộc tính không hợp lệ. Điều này giúp lỗi cấu hình xuất hiện ngay lúc khởi động thay vì chờ đến request đầu tiên.

## 4. Tách cấu hình theo provider bằng profile

Các môi trường có thể dùng provider khác nhau. Profile giúp tách cấu hình riêng theo môi trường và tránh đặt các giá trị không dùng chung trong một file.

Trong `application.yml`, chỉ đặt các tùy chọn dùng chung:

```yaml
app:
  ai:
    startup-check:
      enabled: false
```

Ví dụ `application-remote.yml` cho OpenAI:

```yaml
app:
  ai:
    provider: OPENAI
    model: ${OPENAI_CHAT_MODEL:}
    openai:
      api-key: ${OPENAI_API_KEY:}

spring:
  ai:
    openai:
      api-key: ${app.ai.openai.api-key}
      chat:
        options:
          model: ${app.ai.model}
```

Ví dụ `application-local.yml` cho Ollama:

```yaml
app:
  ai:
    provider: OLLAMA
    model: ${OLLAMA_CHAT_MODEL:llama3.2}
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}

spring:
  ai:
    ollama:
      base-url: ${app.ai.ollama.base-url}
      chat:
        options:
          model: ${app.ai.model}
```

Chọn profile bằng biến môi trường:

```bash
SPRING_PROFILES_ACTIVE=remote
```

Hoặc với runtime cục bộ:

```bash
SPRING_PROFILES_ACTIVE=local
```

Trong ví dụ remote, giá trị thiếu của `OPENAI_CHAT_MODEL` hoặc `OPENAI_API_KEY` trở thành chuỗi rỗng để Bean Validation có thể báo lỗi rõ ràng. Trong ví dụ local, model và endpoint có giá trị mặc định phù hợp cho môi trường phát triển; môi trường khác nên cung cấp giá trị qua biến môi trường.

Chỉ bật một profile provider cho cấu hình đơn giản này. Nếu ứng dụng có cả hai starter trên classpath để chuyển provider linh hoạt, cần kiểm soát rõ bean `ChatModel` được tạo và bean được inject, chẳng hạn bằng cấu hình có điều kiện, `@Profile`, `@Qualifier` hoặc `@Primary`. Chỉ đổi profile YAML không đảm bảo một auto-configuration khác trên classpath tự biến mất.

## 5. Dùng AiProperties trong ứng dụng

Sau khi cấu hình đã được bind và xác thực, có thể inject `AiProperties` vào thành phần cần biết model hoặc provider đã chọn:

```java
package com.example.ai;

import com.example.ai.config.AiProperties;
import org.springframework.stereotype.Component;

@Component
public class AiConfigurationSummary {

    private final AiProperties properties;

    public AiConfigurationSummary(AiProperties properties) {
        this.properties = properties;
    }

    public String selectedModel() {
        return properties.model();
    }

    public AiProperties.Provider selectedProvider() {
        return properties.provider();
    }
}
```

Không nên tạo một endpoint công khai trả toàn bộ `AiProperties`, vì cấu hình có thể chứa secret. Nếu cần chẩn đoán, chỉ hiển thị provider, model, trạng thái cấu hình và thông tin đã được cho phép; không trả API key hoặc header xác thực.

## 6. Phân biệt fail-fast cấu hình với kiểm tra kết nối thật

Khi `AiProperties` được xác thực thành công, ứng dụng đã biết các trường bắt buộc có mặt và nhất quán. Nhưng những tình huống sau vẫn chỉ phát hiện được khi gọi provider:

- API key đã hết hạn, bị thu hồi hoặc không có quyền sử dụng model.
- Model ID không tồn tại hoặc chưa được cấp quyền.
- Endpoint sai, DNS không phân giải được, firewall chặn kết nối hoặc TLS thất bại.
- Provider đang quá tải, hết quota hoặc tạm thời không sẵn sàng.
- Runtime cục bộ chưa chạy hoặc model chưa được tải.

Vì vậy, có thể thêm một startup probe tùy chọn cho môi trường cần xác nhận kết nối trước khi nhận traffic. Không nên mặc định gọi model trong mọi lần khởi động: probe tạo request thật, có thể tiêu thụ token, quota và làm chậm thời gian startup.

Ví dụ bật probe bằng property:

```yaml
app:
  ai:
    startup-check:
      enabled: true
```

Khai báo runner chỉ được tạo khi property bật:

```java
package com.example.ai.config;

import org.springframework.ai.chat.client.ChatClient;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
        prefix = "app.ai.startup-check",
        name = "enabled",
        havingValue = "true")
public class AiStartupCheckConfiguration {

    @Bean
    ApplicationRunner aiProviderStartupCheck(ChatClient.Builder builder) {
        ChatClient chatClient = builder.build();

        return args -> {
            String content = chatClient.prompt()
                    .user("Trả lời đúng một từ: OK")
                    .call()
                    .content();

            if (content == null || content.isBlank()) {
                throw new IllegalStateException(
                        "AI provider returned an empty response");
            }
        };
    }
}
```

Nếu lời gọi thất bại hoặc response rỗng, runner ném exception và ứng dụng không hoàn tất startup. Dùng probe này trong môi trường staging hoặc một quy trình triển khai có chủ đích. Trong production, cân nhắc kiểm tra kết nối bằng một job riêng hoặc readiness probe có tần suất giới hạn, timeout rõ ràng và không tạo tải không cần thiết.

Lời gọi đồng bộ `.call()` ở ví dụ phải được giới hạn thời gian bằng cấu hình HTTP client/provider phù hợp với phiên bản Spring AI đang dùng. Không giả định property `app.ai.startup-check.enabled` tự thiết lập timeout cho HTTP request; nó chỉ bật hoặc tắt probe.

## 7. Kiểm thử validation cấu hình

Có thể kiểm tra cấu hình hợp lệ và không hợp lệ bằng test context. Ví dụ dùng `ApplicationContextRunner` để xác nhận cấu hình OpenAI thiếu key sẽ không tạo được context:

```java
package com.example.ai.config;

import org.junit.jupiter.api.Test;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class AiPropertiesValidationTest {

    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withUserConfiguration(TestConfiguration.class);

    @Test
    void shouldRejectOpenAiConfigurationWithoutApiKey() {
        contextRunner
                .withPropertyValues(
                        "app.ai.provider=OPENAI",
                        "app.ai.model=test-model",
                        "app.ai.openai.api-key=")
                .run(context -> assertThat(context).hasFailed());
    }

    @Test
    void shouldAcceptValidOllamaConfiguration() {
        contextRunner
                .withPropertyValues(
                        "app.ai.provider=OLLAMA",
                        "app.ai.model=llama3.2",
                        "app.ai.ollama.base-url=http://localhost:11434")
                .run(context -> {
                    assertThat(context).hasNotFailed();
                    assertThat(context.getBean(AiProperties.class).provider())
                            .isEqualTo(AiProperties.Provider.OLLAMA);
                });
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(AiProperties.class)
    static class TestConfiguration {
    }
}
```

`ApplicationContextRunner` cần có `spring-boot-starter-test` trong test scope. Test đầu tiên chứng minh validation chặn cấu hình thiếu API key; test thứ hai xác nhận URI và model hợp lệ có thể bind vào properties. Đây là test cấu hình, không gửi request tới OpenAI hoặc Ollama.

Nên bổ sung trường hợp provider bị thiếu, model rỗng, URI sai scheme và cấu hình provider không khớp profile. Với các test cần gọi provider thật, dùng tag integration riêng, credential từ secret store và ngân sách request được kiểm soát.

## 8. Đọc lỗi cấu hình và xử lý sớm

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `NotBlank` trên `app.ai.model` thất bại | Biến model chưa được inject hoặc profile thiếu model | Kiểm tra profile đang bật và tên biến môi trường |
| `isOpenAiConfigured` thất bại | Provider là OPENAI nhưng API key rỗng | Kiểm tra `OPENAI_API_KEY` trong đúng tiến trình |
| `isOllamaConfigured` thất bại | Provider là OLLAMA nhưng base URL không phải HTTP(S) URI hợp lệ | Kiểm tra `OLLAMA_BASE_URL` và cú pháp URL |
| Không tìm thấy `AiProperties` bean | Thiếu `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties` | Kiểm tra package scan và cấu hình đăng ký bean |
| Nhiều bean `ChatModel` không thể inject | Nhiều provider auto-config cùng tạo model | Chỉ bật một provider hoặc chỉ định bean bằng profile/qualifier/primary |
| Validation qua nhưng request bị `401`/`403` | Secret có nội dung nhưng sai hoặc không có quyền | Kiểm tra credential và quyền tại provider, không log key |
| Validation qua nhưng request timeout | Endpoint hoặc mạng không sẵn sàng | Kiểm tra DNS, proxy, firewall, TLS và runtime |

Khi điều tra, ghi nhận tên property, profile đang bật và loại lỗi. Tránh ghi giá trị secret đã resolve vào log hoặc thông báo lỗi. Có thể bật log chẩn đoán binding ở mức phù hợp trong môi trường phát triển, nhưng không bật chế độ in toàn bộ cấu hình nhạy cảm ở production.

## 9. Nguyên tắc quản lý cấu hình AI

- Dùng `@ConfigurationProperties` để nhóm các thuộc tính liên quan và tạo một hợp đồng có kiểu cho cấu hình.
- Dùng Bean Validation cho trường bắt buộc, giới hạn và điều kiện phụ thuộc giữa các trường.
- Đặt giá trị mặc định chỉ khi giá trị đó an toàn và có ý nghĩa trong môi trường tương ứng. Với secret hoặc model bắt buộc, để giá trị rỗng và báo lỗi sớm thường rõ ràng hơn tự chọn một giá trị ngầm định.
- Tách profile theo môi trường hoặc provider, đồng thời xác định rõ bean model khi nhiều starter cùng hiện diện.
- Lấy secret từ biến môi trường hoặc secret manager; không commit, in log hay trả secret qua API chẩn đoán.
- Phân biệt validation cấu hình với kiểm tra kết nối. Chỉ gửi startup probe khi lợi ích xác nhận kết nối lớn hơn chi phí và độ trễ của request.
- Kiểm thử cả cấu hình hợp lệ lẫn cấu hình lỗi để đảm bảo ứng dụng dừng với thông báo có ích trước khi nhận traffic.

Khi các nguyên tắc này được áp dụng, ứng dụng Spring Boot có thể phát hiện sớm cấu hình AI thiếu hoặc mâu thuẫn, đồng thời có một bước xác nhận riêng cho kết nối thực tế. Điều đó giúp lỗi provider được khoanh vùng rõ hơn và giảm khả năng một ứng dụng trông như đã sẵn sàng nhưng chỉ thất bại khi người dùng gửi yêu cầu đầu tiên.
