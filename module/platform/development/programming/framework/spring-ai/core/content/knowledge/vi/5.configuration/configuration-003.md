# Tách cấu hình theo môi trường bằng Spring Profiles

Ứng dụng Spring Boot tích hợp mô hình AI thường chạy ở nhiều môi trường như máy phát triển, kiểm thử, staging và production. Mỗi môi trường có thể dùng endpoint, model, giới hạn sinh, mức log và thông tin xác thực khác nhau. Nếu đặt tất cả giá trị trong một file cấu hình hoặc viết cứng trong mã Java, việc triển khai dễ nhầm endpoint, làm lộ bí mật hoặc khiến kiểm thử phụ thuộc dịch vụ thật.

Spring Profiles cho phép kích hoạt một nhóm cấu hình hoặc bean theo môi trường chạy. Khi kết hợp với cấu hình ngoài ứng dụng, ứng dụng Spring AI có thể dùng provider local trong lúc phát triển và provider đã được phê duyệt khi triển khai. Các API `ChatModel`, `ChatClient`, `Prompt` và `ChatResponse` vẫn là cách ứng dụng tương tác với model; profile quyết định những giá trị cấu hình và bean nào được sử dụng trong từng lần khởi động.

## 1. Spring Profile giải quyết vấn đề gì?

Profile là một nhãn được Spring dùng để chọn cấu hình và bean phù hợp với ngữ cảnh chạy. Ví dụ:

| Môi trường | Cấu hình AI có thể dùng | Mục đích |
|---|---|---|
| `dev` | Ollama local, model thử nghiệm, log chi tiết | Phát triển tính năng và thử prompt nhanh |
| `test` | Mock hoặc stub, không gọi dịch vụ AI thật trong unit test | Kiểm thử logic nghiệp vụ ổn định và không phát sinh chi phí |
| `staging` | Endpoint và model gần production, dữ liệu thử nghiệm đã được kiểm soát | Kiểm tra tích hợp trước khi phát hành |
| `prod` | Provider, model, giới hạn và secret đã được phê duyệt | Phục vụ người dùng thật với chính sách vận hành chính thức |

Profile giúp tổ chức cấu hình theo môi trường mà không cần sửa mã nguồn trước mỗi lần triển khai. Giá trị nào thay đổi theo môi trường nên được đặt trong cấu hình; logic nghiệp vụ không nên kiểm tra tên môi trường ở khắp nơi để tự quyết định endpoint hoặc API key.

## 2. Cách Spring Boot nạp cấu hình theo profile

Spring Boot có thể nạp file cấu hình chung và file riêng cho profile:

- `application.yml`: cấu hình chung, được dùng làm nền.
- `application-dev.yml`: cấu hình bổ sung hoặc ghi đè khi profile `dev` đang hoạt động.
- `application-test.yml`: cấu hình cho profile `test`.
- `application-prod.yml`: cấu hình cho profile `prod`.

Ví dụ cấu trúc:

```text
src/main/resources/
  application.yml
  application-dev.yml
  application-test.yml
  application-staging.yml
  application-prod.yml
```

Spring Boot nạp file chung rồi áp dụng các nguồn cấu hình dành cho profile đang hoạt động. Các nguồn có độ ưu tiên cao hơn như biến môi trường hoặc tham số dòng lệnh có thể ghi đè giá trị trong file. Vì vậy, không nên xem giá trị trong `application-prod.yml` là bất biến nếu môi trường triển khai còn cung cấp giá trị override.

Nếu không chỉ định profile, Spring Boot sử dụng profile mặc định `default` (trừ khi ứng dụng cấu hình tên default profile khác). Có thể giữ `application.yml` đủ an toàn để ứng dụng khởi động trong trường hợp chưa có profile cụ thể, hoặc chủ động yêu cầu profile bắt buộc khi triển khai.

## 3. Tạo cấu hình chung và cấu hình riêng cho Spring AI

### 3.1. Đặt giá trị dùng chung trong `application.yml`

File chung nên chứa những thiết lập thực sự giống nhau giữa các môi trường, chẳng hạn tên ứng dụng, cấu hình quan sát hoặc giá trị giới hạn mặc định không nhạy cảm.

```yaml
spring:
  application:
    name: spring-ai-assistant

logging:
  level:
    root: INFO

app:
  ai:
    request-timeout: 30s
    max-history-messages: 12
```

Các thuộc tính dưới `app.ai` là cấu hình do ứng dụng tự định nghĩa, không phải thuộc tính chuẩn của Spring AI. Chúng có thể được ánh xạ vào một lớp `@ConfigurationProperties` để kiểm tra kiểu và tập trung truy cập. Không đặt API key thật hoặc dữ liệu riêng tư trong file chung.

### 3.2. Cấu hình môi trường phát triển

Ví dụ `application-dev.yml` dùng Ollama đang chạy trên máy phát triển:

```yaml
spring:
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}

logging:
  level:
    org.springframework.ai: DEBUG
```

Biến `OLLAMA_CHAT_MODEL` cần trỏ tới model đã tải trong Ollama. Khi chạy ứng dụng trong container, `localhost` thường chỉ chính container ứng dụng; hãy cấu hình hostname hoặc service name mà container có thể truy cập.

### 3.3. Cấu hình production

Ví dụ `application-prod.yml` dùng OpenAI:

```yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}

logging:
  level:
    root: INFO
    org.springframework.ai: WARN
```

`OPENAI_API_KEY` và `OPENAI_CHAT_MODEL` phải được cấp trong môi trường chạy, hệ thống quản lý secret hoặc nền tảng triển khai. Không ghi giá trị bí mật vào Git, không đưa key vào Docker image và không in key ra log. Model phải được tài khoản và endpoint production cho phép sử dụng.

Tên thuộc tính provider và khả năng cấu hình có thể thay đổi theo release Spring AI. Hãy đối chiếu tài liệu của đúng starter đang dùng. Ví dụ trên minh họa cấu trúc profile; nó không thay thế việc kiểm tra phiên bản, quyền truy cập và chính sách của provider.

## 4. Kích hoạt profile khi chạy ứng dụng

Có nhiều cách kích hoạt profile. Chọn cách phù hợp với công cụ phát triển và nền tảng triển khai.

### 4.1. Dùng tham số dòng lệnh

Với ứng dụng đã đóng gói thành JAR:

```bash
java -jar app.jar --spring.profiles.active=dev
```

Để chạy production, nền tảng triển khai truyền `prod` thay cho `dev`. Tham số dòng lệnh là nguồn cấu hình có độ ưu tiên cao, phù hợp để ghi đè lựa chọn profile ở thời điểm chạy.

### 4.2. Dùng biến môi trường

Spring Boot ánh xạ biến môi trường `SPRING_PROFILES_ACTIVE` thành thuộc tính `spring.profiles.active`:

```bash
# Linux/macOS
export SPRING_PROFILES_ACTIVE=dev
java -jar app.jar
```

Trong PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
java -jar app.jar
```

Trong container hoặc hệ thống triển khai, đặt `SPRING_PROFILES_ACTIVE` qua cấu hình môi trường của workload. Tránh gắn cố định profile production vào artifact, vì cùng một artifact nên có thể được triển khai qua staging rồi production bằng cấu hình tương ứng.

### 4.3. Dùng `application.yml` trong môi trường phát triển

Có thể đặt profile mặc định trong `application.yml` khi làm việc local:

```yaml
spring:
  profiles:
    active: dev
```

Không nên commit cấu hình mặc định này nếu nó khiến môi trường triển khai ngoài ý muốn luôn chạy `dev`. Thông thường, profile được đặt bởi IDE, biến môi trường, tham số dòng lệnh hoặc nền tảng triển khai.

### 4.4. Xác nhận profile đang hoạt động

Khi khởi động, Spring Boot thường ghi profile đang hoạt động trong log. Có thể kiểm tra trực tiếp từ `Environment`:

```java
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class ActiveProfileReporter {
    public ActiveProfileReporter(Environment environment) {
        String[] profiles = environment.getActiveProfiles();
        if (profiles.length == 0) {
            profiles = environment.getDefaultProfiles();
        }
        // Chỉ ghi tên profile, không ghi secret hoặc toàn bộ cấu hình.
        System.out.println("Active profiles: " + String.join(", ", profiles));
    }
}
```

Trong ứng dụng thực tế, dùng logger của ứng dụng thay cho `System.out`. Không ghi toàn bộ `Environment` hoặc tất cả thuộc tính `spring.ai` ra log vì có thể làm lộ thông tin nhạy cảm.

## 5. Profile trong một file YAML nhiều tài liệu

Ngoài việc tạo nhiều file, Spring Boot hỗ trợ chia `application.yml` thành nhiều tài liệu bằng dấu `---` và điều kiện `spring.config.activate.on-profile`:

```yaml
spring:
  application:
    name: spring-ai-assistant

app:
  ai:
    max-history-messages: 12

---
spring:
  config:
    activate:
      on-profile: dev
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL}

---
spring:
  config:
    activate:
      on-profile: prod
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
```

Mỗi tài liệu sau dấu phân cách chỉ được áp dụng khi điều kiện profile khớp. Với dự án có nhiều môi trường hoặc nhiều thuộc tính, tách thành `application-{profile}.yml` thường dễ đọc và dễ quản lý hơn. Tránh định nghĩa cùng một thuộc tính ở nhiều nơi mà không có quy ước rõ ràng.

## 6. Kết hợp profile với Spring AI và nhiều provider

### 6.1. Profile điều khiển cấu hình, không thay đổi dependency

Một điểm quan trọng: Spring Profiles điều khiển cấu hình và bean trong lúc ứng dụng khởi động; profile không tự thêm hoặc loại bỏ dependency Maven/Gradle khỏi classpath. Nếu starter OpenAI và Ollama đều được khai báo trong build, cả hai vẫn có mặt trong artifact bất kể profile nào đang active.

Khi chỉ có một provider mặc định, profile tương ứng có thể cung cấp cấu hình cho provider đó. Nếu nhiều starter cùng có mặt, cần xác minh auto-configuration của đúng phiên bản Spring AI và kiểm tra các bean `ChatModel` được tạo. Nhiều model cùng kiểu có thể gây lỗi inject không rõ bean hoặc khiến `ChatClient.Builder` không chọn được model mong muốn.

Các cách tổ chức thường dùng:

- **Một provider cho mỗi artifact:** chỉ đưa starter cần thiết vào dependency runtime của ứng dụng được đóng gói. Đây là cách đơn giản nếu mỗi bản triển khai chỉ cần một provider.
- **Nhiều provider trong cùng ứng dụng:** cấu hình các model bean tường minh, đặt tên và sử dụng `@Qualifier` khi inject. Tạo `ChatClient` từ đúng model thay vì dựa vào bean mặc định không rõ ràng.
- **Bean theo profile:** dùng `@Profile("dev")` hoặc `@Profile("prod")` trên cấu hình Java khi cần bật các bean ứng dụng khác nhau theo môi trường. Vẫn phải quản lý rõ dependency và auto-configuration của provider.

Không giả định rằng chỉ cần thêm `application-dev.yml` và `application-prod.yml` là Spring tự loại bỏ provider không dùng. Kiểm tra log auto-configuration và danh sách bean khi thiết kế nhiều provider.

### 6.2. Ví dụ bean ứng dụng theo profile

`@Profile` có thể giới hạn bean chỉ được tạo khi profile tương ứng hoạt động. Ví dụ, một thành phần ghi log bổ sung chỉ dùng trong phát triển:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("dev")
public class DevelopmentAiConfiguration {

    @Bean
    PromptDebugDescription promptDebugDescription() {
        return new PromptDebugDescription("Development profile is active");
    }
}

record PromptDebugDescription(String value) {}
```

Bean minh họa không chứa prompt thực tế hay secret. Nếu thêm bean ghi nhận nội dung prompt để debug, cần cân nhắc dữ liệu người dùng, quyền truy cập và thời hạn lưu. Không bật logging nội dung đầy đủ ở production chỉ để tiện khắc phục sự cố.

### 6.3. Không dùng profile làm cơ chế bảo vệ duy nhất

Profile giúp chọn cấu hình nhưng không phải ranh giới bảo mật. Không đặt key production trong file `application-prod.yml` đã commit rồi trông chờ chỉ profile `prod` mới đọc được file đó. Secret vẫn nằm trong repository và có thể bị lộ qua lịch sử Git hoặc artifact.

Hãy cấp secret bằng biến môi trường được bảo vệ, secret manager hoặc cơ chế quản lý secret của nền tảng. Hạn chế quyền đọc secret theo workload, xoay vòng key khi cần và không truyền secret production vào môi trường phát triển. Nếu ứng dụng hỗ trợ nhiều provider, quy tắc định tuyến phải bảo đảm dữ liệu nhạy cảm chỉ đi tới provider được phép.

## 7. Tách cấu hình ứng dụng bằng `@ConfigurationProperties`

Khi có nhiều thuộc tính riêng của nghiệp vụ AI, gom chúng vào một lớp có kiểu thay vì đọc chuỗi cấu hình ở nhiều nơi.

Ví dụ `application.yml` và `application-dev.yml` có thể cùng định nghĩa một số giá trị dưới prefix `app.ai`:

```yaml
# application.yml
app:
  ai:
    max-history-messages: 12
    request-timeout: 30s
```

```yaml
# application-dev.yml
app:
  ai:
    max-history-messages: 4
    request-timeout: 60s
```

Khai báo lớp cấu hình:

```java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.ai")
public record AiApplicationProperties(
        int maxHistoryMessages,
        Duration requestTimeout) {
}
```

Đăng ký properties bằng `@ConfigurationPropertiesScan` trên lớp ứng dụng hoặc `@EnableConfigurationProperties(AiApplicationProperties.class)` trong một cấu hình. Các giá trị của profile đang active được bind vào cùng một kiểu dữ liệu. Có thể bổ sung Bean Validation như `@Min(1)` hoặc `@NotNull` nếu dự án đã cấu hình validation để phát hiện cấu hình sai ngay lúc khởi động.

Không gom các secret vào record cấu hình rồi tự tạo endpoint debug để trả về object đó. Cấu hình có kiểu giúp quản lý giá trị thuận tiện hơn, nhưng việc che giấu và bảo vệ secret vẫn cần được thực hiện riêng.

## 8. Kiểm thử cấu hình theo profile

Không nên chỉ kiểm tra profile bằng cách chạy ứng dụng thủ công. Có thể dùng `@ActiveProfiles` trong Spring Test để xác nhận đúng nhóm cấu hình được nạp.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.core.env.Environment;
import org.springframework.test.context.ActiveProfiles;

@SpringBootTest
@ActiveProfiles("dev")
class AiProfileConfigurationTest {

    @Autowired
    private Environment environment;

    @Test
    void loadsDevelopmentProfile() {
        assertThat(environment.getActiveProfiles()).contains("dev");
        assertThat(environment.getProperty("spring.ai.ollama.base-url"))
                .isEqualTo("http://localhost:11434");
    }
}
```

Test này kiểm tra việc nạp cấu hình, không gọi model. Nếu Spring context khởi tạo provider cần thêm thuộc tính hoặc bean, hãy cung cấp giá trị test an toàn hoặc dùng test slice phù hợp. Không đặt API key thật trong test.

Với unit test cho service nghiệp vụ, ưu tiên mock `ChatClient` hoặc lớp adapter do ứng dụng định nghĩa để kiểm tra logic mà không phụ thuộc mạng. Tách kiểm thử gọi provider thật thành integration test có cấu hình riêng, bật có chủ đích và dùng secret từ môi trường kiểm thử. Như vậy, test thông thường không phát sinh chi phí model và không thất bại vì dịch vụ bên ngoài tạm thời không sẵn sàng.

Nên có kiểm tra riêng cho các tình huống sau:

- `dev` nạp endpoint và model phát triển.
- `test` dùng mock hoặc cấu hình không gọi provider thật.
- `prod` yêu cầu biến secret cần thiết và không âm thầm dùng giá trị phát triển.
- Khi không có profile, ứng dụng sử dụng default profile theo thiết kế.
- Nếu vô tình kích hoạt đồng thời các profile xung đột, ứng dụng phát hiện hoặc xử lý rõ ràng theo quy ước.

## 9. Profile groups và cấu hình phức hợp

Khi một môi trường cần bật nhiều nhóm cấu hình cùng lúc, có thể dùng profile group. Ví dụ, profile `production` có thể kích hoạt `prod` và `observability`:

```yaml
spring:
  profiles:
    group:
      production:
        - prod
        - observability
```

Khi chạy với `--spring.profiles.active=production`, các profile trong group cũng được kích hoạt. Có thể đặt cấu hình của `prod` trong `application-prod.yml` và cấu hình giám sát trong `application-observability.yml`.

`spring.profiles.active`, `spring.profiles.default`, `spring.profiles.include` và khai báo `spring.profiles.group` cần được đặt ở tài liệu cấu hình không bị giới hạn bởi một profile cụ thể. Không đặt `spring.profiles.active` bên trong `application-prod.yml` hoặc tài liệu chỉ kích hoạt cho `prod`, vì đây là cấu hình điều khiển việc nạp profile và không được khai báo ở profile-specific document.

Không tạo quá nhiều profile nhỏ chỉ để phân loại từng thuộc tính. Hãy đặt ranh giới theo môi trường hoặc nhóm năng lực có ý nghĩa vận hành; ghi lại quy ước profile để tránh vô tình kết hợp các cấu hình mâu thuẫn.

## 10. Lỗi thường gặp khi dùng Spring Profiles

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Luôn dùng endpoint mặc định | Profile không được kích hoạt hoặc tên file sai | Kiểm tra `SPRING_PROFILES_ACTIVE`, tham số chạy và tên `application-{profile}.yml` |
| Biến môi trường không được thay thế | Sai tên biến, biến chưa được cấp cho tiến trình hoặc placeholder không có giá trị mặc định | Kiểm tra môi trường của đúng tiến trình/container; không in secret ra log |
| Cấu hình production bị ghi đè | Biến môi trường, tham số dòng lệnh hoặc nguồn cấu hình ngoài có ưu tiên cao hơn | Kiểm tra nguồn cấu hình đang hoạt động và thống nhất nơi quản lý giá trị |
| Profile không được áp dụng trong test | Thiếu `@ActiveProfiles` hoặc test đang dùng profile khác | Khai báo profile rõ trong test và kiểm tra `Environment.getActiveProfiles()` |
| Nhiều `ChatModel` gây lỗi inject | Nhiều starter/auto-configuration cùng tạo model hoặc cấu hình bean ứng dụng không rõ ràng | Dùng `@Qualifier`, bean cấu hình tường minh và kiểm tra điều kiện auto-configuration |
| `spring.profiles.active` không có hiệu lực | Được đặt trong file hoặc tài liệu profile-specific | Đặt thuộc tính kích hoạt profile ở nguồn cấu hình không gắn với profile |
| Ứng dụng production gọi Ollama local | Cấu hình `dev` bị kích hoạt hoặc giá trị override sai | Xác nhận profile production và endpoint thực tế trước khi nhận traffic |
| Test gọi provider thật ngoài ý muốn | Test dùng cấu hình mặc định hoặc context tạo client thật | Dùng mock, test properties hoặc profile test được thiết kế riêng |

Khi chẩn đoán, kiểm tra profile active trước, sau đó kiểm tra nguồn cấu hình và giá trị endpoint/model đã bind. Chỉ log những giá trị không nhạy cảm cần thiết; không xuất API key, header xác thực hoặc toàn bộ environment.

## 11. Quy trình triển khai đề xuất

Một quy trình đơn giản cho ứng dụng Spring AI có thể thực hiện như sau:

1. Tạo `application.yml` cho cấu hình chung không nhạy cảm.
2. Tạo file riêng cho `dev`, `test`, `staging` và `prod` khi có khác biệt thực sự.
3. Đặt endpoint, model, timeout và mức log phù hợp trong từng profile.
4. Đưa API key và thông tin xác thực ra secret manager hoặc biến môi trường an toàn.
5. Cấu hình IDE hoặc script local kích hoạt `dev`; cấu hình CI kích hoạt `test`.
6. Đặt `staging` hoặc `prod` qua môi trường triển khai, không sửa artifact giữa các môi trường.
7. Kiểm thử việc nạp cấu hình, khởi tạo bean và một yêu cầu tích hợp có kiểm soát.
8. Ghi nhận profile, model, thời gian và usage cần thiết để quan sát hoạt động, đồng thời bảo vệ dữ liệu nhạy cảm.

Với hệ thống có nhiều provider, bổ sung kiểm tra bean và quy tắc định tuyến. Trước khi chuyển traffic sang production, xác nhận endpoint và provider thực tế đang được sử dụng thuộc môi trường được phê duyệt.

## 12. Checklist hoàn tất

- [ ] Đã tách cấu hình chung và cấu hình theo môi trường.
- [ ] Đã chọn cách kích hoạt profile phù hợp với IDE, CI và nền tảng triển khai.
- [ ] Đã xác nhận `application-{profile}.yml` được nạp đúng.
- [ ] Đã dùng biến môi trường hoặc secret manager cho API key và thông tin xác thực.
- [ ] Đã kiểm tra các nguồn cấu hình override và giá trị endpoint/model cuối cùng.
- [ ] Đã hiểu profile chỉ điều khiển cấu hình/bean, không thay đổi dependency Maven/Gradle.
- [ ] Đã xử lý rõ ràng trường hợp nhiều `ChatModel` hoặc nhiều provider.
- [ ] Đã kiểm thử cấu hình bằng `@ActiveProfiles` và kiểm thử nghiệp vụ không phụ thuộc provider thật.
- [ ] Đã kiểm tra không ghi secret hoặc prompt nhạy cảm vào log.
- [ ] Đã xác nhận profile, model và provider đúng trước khi đưa ứng dụng vào production.

## Kết luận

Spring Profiles giúp tách endpoint, model, giới hạn và cấu hình vận hành theo từng môi trường mà không phải sửa mã nguồn. Đặt cấu hình chung trong `application.yml`, cấu hình riêng trong `application-{profile}.yml`, rồi kích hoạt profile bằng biến môi trường hoặc tham số chạy. Với Spring AI, cần nhớ profile không thay đổi dependency và không tự giải quyết xung đột nhiều provider; hãy cấu hình bean model rõ ràng, bảo vệ secret ngoài repository và kiểm thử profile trước khi triển khai.
