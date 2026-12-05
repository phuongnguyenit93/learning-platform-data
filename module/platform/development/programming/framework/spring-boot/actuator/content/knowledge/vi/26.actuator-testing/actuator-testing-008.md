# Xác minh dữ liệu nhạy cảm được che theo từng vai trò

Một endpoint Actuator có thể được bảo vệ bằng authentication nhưng vẫn trả quá nhiều dữ liệu cho một tài khoản đã đăng nhập. Ngược lại, nhìn thấy dấu `******` trong một phản hồi chưa chứng minh mọi vai trò và mọi đường đọc đều được che đúng.

Kiểm thử cần xác nhận hai lớp chính sách: ai được truy cập endpoint và người đã được truy cập được nhìn thấy những giá trị nào. Bài học dùng các giá trị giả có thể nhận diện để kiểm tra `/actuator/env` và `/actuator/configprops`, gồm trường hợp người vận hành được xem cấu hình thông thường nhưng bí mật vẫn phải được che.

Ví dụ dùng Spring Boot 3.5.x, Spring MVC, Spring Security và JUnit 5. Các giá trị canary đều là dữ liệu thử, không phải credentials hoặc token thật.

## 1. Phân biệt ba lớp bảo vệ

| Lớp | Câu hỏi | Cơ chế thường dùng |
|---|---|---|
| Công bố endpoint | Endpoint có tồn tại trên đường quản trị không? | Exposure, endpoint access, management port và mạng |
| Quyền truy cập | Người gọi có được gửi request tới endpoint không? | Spring Security và authentication/authorization |
| Quyền hiển thị giá trị | Trong phản hồi hợp lệ, giá trị nào được giữ hoặc che? | `show-values`, endpoint roles, `SanitizingFunction` |

`roles` của endpoint điều khiển quyền xem giá trị trong cơ chế tương ứng. Nó không thay thế một rule Spring Security bảo vệ URL. Cần kiểm tra riêng người chưa xác thực, người có role không phù hợp và người được truy cập nhưng chưa có quyền xem giá trị gốc.

Với Spring Boot 3.5, các giá trị của những endpoint hỗ trợ sanitization như `env`, `configprops` và `quartz` được che theo chính sách mặc định. `show-values` có thể là `never`, `always` hoặc `when-authorized`; một `SanitizingFunction` áp dụng vẫn có thể che dữ liệu ngay cả khi người gọi được phép xem giá trị gốc. [Sanitize sensitive values](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Không suy diễn chính sách này thành lời bảo đảm rằng mọi endpoint tùy biến, log, heap dump hoặc thông tin health đều tự được làm sạch theo cùng cách.

## 2. Viết hợp đồng hiển thị theo vai trò

Ví dụ tổ chức có hai role vận hành:

- `AUDITOR`: được đọc cấu trúc cấu hình nhưng mọi giá trị của các endpoint đang xét phải được che.
- `CONFIG_ADMIN`: được xem giá trị cấu hình thông thường để điều tra, nhưng trường bí mật đã xác định vẫn luôn bị che.

Ma trận mẫu:

| Người gọi | Có quyền URL? | Giá trị thông thường | `client-secret` |
|---|---|---|---|
| Anonymous | Không, HTTP 401 theo HTTP Basic mẫu | Không có phản hồi cấu hình hợp lệ | Không lộ |
| Role `USER` | Không, HTTP 403 | Không có phản hồi cấu hình hợp lệ | Không lộ |
| `AUDITOR` | Có | Che | Che |
| `CONFIG_ADMIN` | Có | Hiển thị | Che bởi quy tắc cố định |

Một quy tắc khác có thể chọn `never` cho tất cả vai trò. Khi đó không cần mở giá trị thông thường cho admin chỉ vì bài mẫu có làm vậy. Ma trận phải xuất phát từ nhu cầu vận hành của ứng dụng.

Không đồng nhất “admin” với quyền xem mọi bí mật. Vai trò điều tra cấu hình và quyền lấy credentials gốc có thể thuộc các cơ chế quản lý khác nhau.

## 3. Tạo dữ liệu canary để kiểm thử không lộ dữ liệu thật

Hai thuộc tính giả:

```properties
lab.observability.public-note=LAB_PUBLIC_CANARY_42
lab.observability.client-secret=LAB_SECRET_CANARY_42
```

Canary cần có chuỗi riêng dễ phát hiện và không có giá trị sử dụng ngoài test. Test phải chứng minh hai giá trị này thật sự có trong environment/binding, nếu không một assertion “không tìm thấy bí mật” có thể pass chỉ vì fixture chưa được tải.

Không dùng secrets của máy phát triển, CI hoặc production để xác nhận masking. Cũng không dùng ảnh chụp endpoint thật chứa dữ liệu nhạy cảm làm fixture công khai.

Nên có cả:

- Một giá trị thông thường để chứng minh nhánh “được phép xem” hoạt động.
- Một giá trị nhạy cảm phải che dù nhánh đó đã được mở.
- Một kiểm tra trên toàn phản hồi để phát hiện bản sao nằm ngoài đường JSON dự kiến.

Nếu chỉ kiểm tra một thuộc tính đã có sẵn dấu `******`, test chưa phân biệt được masking với dữ liệu đầu vào vốn là dấu sao.

## 4. Cấu hình hiển thị riêng cho từng endpoint

Ví dụ chính sách:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,env,configprops"
  endpoint:
    env:
      show-values: when-authorized
      roles: CONFIG_ADMIN
    configprops:
      show-values: when-authorized
      roles: CONFIG_ADMIN
```

Hai endpoint cần được cấu hình riêng. Cấu hình `env.roles` không tự thiết lập `configprops.roles`.

Theo cơ chế HTTP của các endpoint này, khi không khai báo roles cụ thể, quyền xem giá trị theo `when-authorized` có thể rộng tới những người đã được xác thực. Vì vậy cần kiểm thử một người authenticated có role không được cấp quyền xem. [Quy tắc show-values và roles](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Exposure trong ví dụ chỉ có ý nghĩa khi môi trường thật sự cần các endpoint đó. Nếu không cần, thu hẹp exposure là một lựa chọn thiết kế tốt hơn việc công bố rồi chỉ dựa vào masking.

## 5. Che một nhóm bí mật ngay cả với admin

Ví dụ quy tắc nhỏ cho thuộc tính `client-secret`:

```java
import java.util.Locale;
import org.springframework.boot.actuate.endpoint.SanitizingFunction;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class DiagnosticRedactionConfiguration {
    @Bean
    SanitizingFunction redactClientSecret() {
        return data -> {
            String normalizedKey = data.getKey()
                    .replace("-", "")
                    .replace("_", "")
                    .replace(".", "")
                    .toLowerCase(Locale.ROOT);

            if (normalizedKey.endsWith("clientsecret")) {
                return data.withSanitizedValue();
            }
            return data;
        };
    }
}
```

`withSanitizedValue()` tạo dữ liệu có giá trị đã che. API cũng cung cấp key, value và property source để xây quy tắc phù hợp hơn. [API SanitizableData](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/endpoint/SanitizableData.html)

Chuẩn hóa trong ví dụ giúp xử lý tên dạng `client-secret`, `client_secret` hoặc `clientSecret` ở các ngữ cảnh xuất khác nhau. Đây là phạm vi quy tắc minh họa, không phải một bộ phát hiện bí mật tổng quát.

Nếu hệ thống có bí mật ở tên tùy ý, map lồng, URL chứa credentials hoặc một property source chuyên dụng, cần chính sách bao phủ chúng. Không chỉ tìm một từ khóa rồi coi mọi dữ liệu khác an toàn.

Hàm sanitizer phải gọn và không ghi raw value vào log. Chính bộ phận che dữ liệu không nên tạo thêm một đường lộ thông tin khi debug.

## 6. Ví dụ integration test tự chứa

Dependency cần thiết gồm Actuator, Spring Web, Spring Security, `spring-boot-starter-test` và `spring-security-test`, với phiên bản do dự án quản lý.

Test dưới đây dùng application context tối thiểu. Nó giữ endpoint Actuator cùng filter chain thật, dùng principal giả để kiểm tra các role và chỉ nạp dữ liệu canary.

```java
import java.util.List;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(
        classes = SensitiveValuesHttpTest.TestApplication.class,
        properties = {
                "management.endpoints.web.exposure.include=env,configprops",
                "management.endpoint.env.show-values=when-authorized",
                "management.endpoint.env.roles=CONFIG_ADMIN",
                "management.endpoint.configprops.show-values=when-authorized",
                "management.endpoint.configprops.roles=CONFIG_ADMIN",
                "lab.observability.public-note=LAB_PUBLIC_CANARY_42",
                "lab.observability.client-secret=LAB_SECRET_CANARY_42"
        })
@AutoConfigureMockMvc
class SensitiveValuesHttpTest {
    private static final String PUBLIC_VALUE = "LAB_PUBLIC_CANARY_42";
    private static final String SECRET_VALUE = "LAB_SECRET_CANARY_42";
    private static final String MASK = "******";

    @Autowired
    MockMvc mvc;

    @Autowired
    ObjectMapper objectMapper;

    @Autowired
    LabProperties properties;

    @Test
    void canariesAreActuallyBound() {
        assertThat(properties.getPublicNote()).isEqualTo(PUBLIC_VALUE);
        assertThat(SECRET_VALUE.equals(properties.getClientSecret()))
                .as("secret fixture must be present before checking redaction")
                .isTrue();
    }

    @Test
    void anonymousAndWrongRoleCannotReadEndpoints() throws Exception {
        for (String path : List.of("/actuator/env", "/actuator/configprops")) {
            MvcResult anonymous = mvc.perform(get(path))
                    .andExpect(status().isUnauthorized())
                    .andReturn();
            assertNoSecret(anonymous);

            MvcResult ordinary = mvc.perform(get(path)
                            .with(user("ordinary").roles("USER")))
                    .andExpect(status().isForbidden())
                    .andReturn();
            assertNoSecret(ordinary);
        }
    }

    @Test
    void auditorCannotSeeOrdinaryValueInEnv() throws Exception {
        mvc.perform(get("/actuator/env/lab.observability.public-note")
                        .with(user("auditor").roles("AUDITOR")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(MASK));
    }

    @Test
    void adminCanSeeOrdinaryValueInEnv() throws Exception {
        mvc.perform(get("/actuator/env/lab.observability.public-note")
                        .with(user("admin").roles("CONFIG_ADMIN")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(PUBLIC_VALUE));
    }

    @ParameterizedTest
    @ValueSource(strings = {"AUDITOR", "CONFIG_ADMIN"})
    void secretRemainsMaskedOnTargetedEnvPath(String role) throws Exception {
        MvcResult result = mvc.perform(
                        get("/actuator/env/lab.observability.client-secret")
                                .with(user("role-test").roles(role)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(MASK))
                .andReturn();
        assertNoSecret(result);
    }

    @ParameterizedTest
    @ValueSource(strings = {"AUDITOR", "CONFIG_ADMIN"})
    void wholeEnvResponseHasNoRawSecret(String role) throws Exception {
        MvcResult result = mvc.perform(get("/actuator/env")
                        .with(user("role-test").roles(role)))
                .andExpect(status().isOk())
                .andReturn();
        assertNoSecret(result);
    }

    @ParameterizedTest
    @ValueSource(strings = {"AUDITOR", "CONFIG_ADMIN"})
    void configpropsRespectsRoleAndPermanentRedaction(String role)
            throws Exception {
        MvcResult result = mvc.perform(get("/actuator/configprops")
                        .with(user("role-test").roles(role)))
                .andExpect(status().isOk())
                .andReturn();

        assertNoSecret(result);
        JsonNode root = objectMapper.readTree(
                result.getResponse().getContentAsString());
        JsonNode values = findLabProperties(root);

        String expectedPublic = "CONFIG_ADMIN".equals(role)
                ? PUBLIC_VALUE : MASK;
        assertThat(values.path("publicNote").asText()).isEqualTo(expectedPublic);
        assertThat(MASK.equals(values.path("clientSecret").asText()))
                .as("configprops clientSecret must remain masked")
                .isTrue();
    }

    @Test
    void adminResponseDoesNotBecomeAuditorResponse() throws Exception {
        String path = "/actuator/env/lab.observability.public-note";

        mvc.perform(get(path).with(user("admin").roles("CONFIG_ADMIN")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(PUBLIC_VALUE));

        mvc.perform(get(path).with(user("auditor").roles("AUDITOR")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.property.value").value(MASK));
    }

    private void assertNoSecret(MvcResult result) throws Exception {
        boolean leaked = result.getResponse().getContentAsString()
                .contains(SECRET_VALUE);
        assertThat(leaked)
                .as("raw secret canary must not appear in response")
                .isFalse();
    }

    private JsonNode findLabProperties(JsonNode root) {
        for (JsonNode context : root.path("contexts")) {
            for (JsonNode bean : context.path("beans")) {
                if ("lab.observability".equals(bean.path("prefix").asText())) {
                    return bean.path("properties");
                }
            }
        }
        throw new AssertionError("lab.observability bean is absent from configprops");
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @EnableConfigurationProperties(LabProperties.class)
    @Import({DiagnosticRedactionConfiguration.class, TestSecurity.class})
    static class TestApplication {
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestSecurity {
        @Bean
        SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
            http.authorizeHttpRequests(authorize -> authorize
                    .requestMatchers(EndpointRequest.to("env", "configprops"))
                        .hasAnyRole("AUDITOR", "CONFIG_ADMIN")
                    .anyRequest().denyAll());
            http.httpBasic(Customizer.withDefaults());
            return http.build();
        }
    }

    @ConfigurationProperties(prefix = "lab.observability")
    public static class LabProperties {
        private String publicNote;
        private String clientSecret;

        public String getPublicNote() {
            return publicNote;
        }

        public void setPublicNote(String publicNote) {
            this.publicNote = publicNote;
        }

        public String getClientSecret() {
            return clientSecret;
        }

        public void setClientSecret(String clientSecret) {
            this.clientSecret = clientSecret;
        }
    }
}
```

`DiagnosticRedactionConfiguration` là lớp ở phần trước, được import vào context mẫu. Các role trong `.roles(...)` được Spring Security test chuyển thành authorities theo quy ước role; không tự thêm tiền tố `ROLE_` vào cùng lời gọi đó.

Ví dụ chủ yếu kiểm tra authorization và nội dung với principal đã có. Nó không chứng minh authentication của hệ thống thật như JWT, SSO hoặc password đã được cấu hình đúng. Bổ sung test đường authentication nếu yêu cầu cần bảo vệ lớp đó.

## 7. Vì sao cần cả kiểm tra field và toàn response?

Targeted endpoint giúp xác nhận giá trị cụ thể đã được che đúng. Tuy nhiên, một thuộc tính có thể xuất hiện ở nhiều nơi:

- Giá trị hiệu lực của `/env/{property}`.
- Những property source tham gia phản hồi.
- `properties` và dữ liệu đầu vào của `configprops`.
- Metadata hoặc trường bổ sung do implementation tạo ra.

Vì vậy test không chỉ assert `$.property.value`, mà còn tìm canary nhạy cảm trong toàn bộ response body. Với `configprops`, test tìm bean theo prefix thay vì phụ thuộc một context ID hoặc bean name sinh tự động.

Kiểm tra chuỗi toàn response không thay thế mọi phân tích dữ liệu. Nếu ứng dụng biến đổi, mã hóa hoặc chia nhỏ một giá trị nhạy cảm theo cách khác, cần test riêng cho hợp đồng đó. Với các chuỗi canary ASCII của ví dụ, tìm nguyên chuỗi giúp phát hiện các bản sao raw thông thường.

Một assertion “body không chứa secret” cũng không chứng minh endpoint tồn tại hoặc hoạt động đúng. Vì vậy mỗi phép kiểm tra còn có status code, fixture baseline và assertion tích cực cho giá trị thông thường.

## 8. Chứng minh admin không chỉ đang bị che tất cả

Giả sử mọi người đều nhận dấu sao vì `show-values=never` bị áp dụng ngoài dự kiến. Các test “admin không thấy secret” vẫn pass, nhưng chính sách cho admin xem cấu hình thông thường chưa được thực hiện.

Cặp test cần giữ là:

```text
CONFIG_ADMIN thấy PUBLIC_VALUE
AND CONFIG_ADMIN không thấy SECRET_VALUE
```

Nó chứng minh nhánh phân quyền xem giá trị gốc thật sự hoạt động, đồng thời quy tắc che bí mật vẫn có hiệu lực.

Tương tự, auditor cần được xác nhận đã đi vào endpoint hợp lệ với HTTP `200`, rồi bị che giá trị. Nếu chỉ nhận `403`, test đang chứng minh quyền URL chứ chưa chứng minh redaction cho người được phép truy cập.

## 9. Thử các biến thể tên và cấu trúc dữ liệu

Sau bộ test tối thiểu, mở rộng fixture theo dữ liệu thật của ứng dụng:

| Dạng dữ liệu | Điều cần kiểm tra |
|---|---|
| Tên kebab-case/camelCase/underscore | Quy tắc che có nhận đúng các cách biểu diễn cần hỗ trợ không? |
| Map lồng hoặc danh sách | Key nhạy cảm có nằm ở một đường khác không? |
| URL kết nối | Credentials có bị đặt chung trong một value không? |
| Property source chuyên chứa secrets | Có nên che toàn nguồn thay vì đoán theo từng key không? |
| Giá trị mặc định và giá trị override | Các bản sao trong nguồn bị override có bị lộ không? |
| Giá trị rỗng hoặc null | Endpoint và sanitizer xử lý ổn định không? |

Không thêm một loạt từ khóa rất rộng mà không kiểm tra tác động. Che quá ít làm lộ dữ liệu; che quá rộng có thể làm mất thông tin cần thiết và khiến người vận hành tìm đường đọc khác không được kiểm soát.

Với giá trị composite như URL, lựa chọn an toàn có thể là che toàn value thay vì cố gắng thay một đoạn password bằng regex không đủ bao phủ. Chính sách phải được test với những định dạng thực sự chấp nhận.

## 10. Kiểm tra chuyển vai trò và caching

Một lần gọi admin rồi auditor tới cùng URL giúp phát hiện dữ liệu chưa che bị dùng lại giữa người gọi. Nhưng test trong MockMvc chỉ kiểm chứng các thành phần nằm trong context đó.

Nếu đường triển khai có cache ở gateway, reverse proxy hoặc CDN, cần smoke test qua lớp đó để xác minh:

- Phản hồi nhạy cảm không bị cache dùng chung ngoài dự kiến.
- Authentication không bị proxy làm mất hoặc thay sai.
- Endpoint không bị route sang một đường ít bảo vệ hơn.
- Không có debug logging ở proxy ghi nguyên body.

Thử cả thứ tự admin→auditor và auditor→admin nếu hệ thống có cache. Không lấy header cache hoặc một test local đơn lẻ làm bằng chứng cho mọi tầng trung gian.

Khi ứng dụng có custom cache cho dữ liệu chẩn đoán, kiểm tra nó lưu dữ liệu raw hay phản hồi đã lọc theo user. Cache phản hồi của user đặc quyền rồi dùng chung cho user khác là một lỗi phân quyền dữ liệu.

## 11. Không để chính test suite làm lộ dữ liệu

Ngay cả với canary giả, nên hình thành cách kiểm thử an toàn cho CI:

- Không dùng `andDo(print())` hoặc log toàn response trên đường có thể chứa dữ liệu thật.
- Không đưa credentials thật vào annotation, snapshot hoặc file expected JSON.
- Khi assertion chống lộ thất bại, báo canary/đường endpoint/role thay vì in toàn body.
- Chỉ lưu artifact chẩn đoán khi đã biết phạm vi truy cập và chính sách lưu trữ.
- Kiểm tra dữ liệu fixture trước khi chạy để tránh vô tình dùng môi trường ngoài test.

Helper `assertNoSecret` trong ví dụ kiểm tra một boolean nên thông báo lỗi không cần dump body. Các assertion JSON khác chỉ làm việc với dữ liệu giả đã được xác định.

Nếu phát hiện một secret thật trong artifact hoặc log, việc sửa assertion không xử lý dữ liệu đã lộ. Cần theo quy trình sự cố và quản lý credentials của tổ chức; mục tiêu của bài thực hành là tránh dùng dữ liệu thật ngay từ đầu.

## 12. Giới hạn của cơ chế sanitization

Masking giá trị không nhất thiết giấu tên thuộc tính, tên property source, origin, đường dẫn file hoặc cấu trúc nội bộ. Một phản hồi toàn dấu sao vẫn có thể tiết lộ metadata không nên công khai.

Nếu yêu cầu là không cho một vai trò biết cả cấu trúc cấu hình, chặn quyền endpoint hoặc không expose endpoint là cơ chế phù hợp hơn việc chỉ che value.

Ngoài ra:

- Health details có chính sách hiển thị riêng; đừng mặc định một `HealthIndicator` đưa secret vào detail sẽ được sanitizer của env tự sửa.
- Custom endpoint phải chủ động chọn dữ liệu trả ra và áp dụng chính sách tương ứng.
- Logfile, heap dump hoặc thread dump có đặc điểm dữ liệu khác, không nằm trong lời bảo đảm của hai test env/configprops.
- Với JMX, mô hình quyền của endpoint không giống HTTP; tài liệu Spring Boot mô tả người dùng JMX là authorized trong cơ chế này. Cần quản lý và kiểm tra đường JMX riêng nếu được bật. [Phạm vi authorization của sanitizable endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)

Do đó bộ test phải gắn với danh sách endpoint và kênh công bố thật, không chỉ với một sanitizer bean đã có mặt trong context.

## 13. Bảo vệ cấu hình thật của dự án

Test mẫu tự định nghĩa policy để người đọc có thể theo dõi đầy đủ các bước. Khi áp dụng vào ứng dụng thật, giữ những phần đang cần bảo vệ:

1. Dùng security chain thật hoặc một cấu hình test chứng minh rõ cùng hợp đồng.
2. Giữ các giá trị `show-values`, roles và exposure của profile cần kiểm tra.
3. Chỉ thay dữ liệu nhạy cảm bằng canary và cô lập dependency không liên quan.
4. Không tự thêm sanitizer vào test nếu mục tiêu là xác nhận production đã đăng ký sanitizer đó.
5. Kiểm tra base path và management port thật bằng smoke test khi chúng tách biệt.
6. Bổ sung những endpoint dữ liệu nhạy cảm mà ứng dụng thực sự công bố.

Một test tự import sanitizer nhưng production quên cấu hình có thể pass mà không bảo vệ được bản triển khai. Đây là khác biệt giữa ví dụ học cơ chế và integration test chống hồi quy của repository.

Không dùng những thuộc tính cấu hình của phiên bản cũ như thể chúng chắc chắn có hiệu lực trong phiên bản hiện tại. Khi nâng Spring Boot, kiểm tra lại hành vi endpoint và giữ các test kỳ vọng theo chính sách, thay vì chỉ kiểm tra file cấu hình còn chứa một key.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Test không thấy secret nhưng fixture chưa được bind | Dữ liệu đầu vào không tồn tại | Có baseline trong environment hoặc ConfigurationProperties |
| Auditor nhận raw value | Roles chưa khai báo, role quá rộng hoặc `always` bị bật | Đối chiếu cấu hình endpoint và principal |
| Admin thấy cả secret | Sanitizer không đăng ký hoặc không match key thực tế | Kiểm tra bean, dạng key và đường export |
| Env đúng nhưng configprops sai | Chỉ cấu hình một endpoint hoặc tên key biến đổi | Kiểm thử riêng từng endpoint và dạng dữ liệu |
| URL trả 403 nên tưởng redaction đúng | Chưa đi tới nhánh hiển thị dữ liệu | Test thêm user được vào endpoint nhưng bị che value |
| Chỉ một field được che, body còn bản sao | Nhiều vị trí export hoặc custom metadata | Quét canary trên toàn body và bổ sung assertion có cấu trúc |
| Admin rồi auditor thấy cùng raw response | Cache dùng chung không phân biệt quyền | Điều tra cache ứng dụng và proxy |
| Test xanh nhưng production lộ | Test override policy hoặc tự import cấu hình production thiếu | Test cấu hình thật theo profile triển khai |
| Log CI có nguyên cấu hình | Debug dump hoặc assertion in toàn response | Giảm log và chỉ dùng canary trong test |
| Giá trị đã che nhưng metadata vẫn lộ | Masking chỉ xử lý value | Thu hẹp quyền truy cập hoặc exposure theo yêu cầu |

## 15. Bài thực hành

Dùng dữ liệu canary để xây bộ test theo ma trận:

1. Xác nhận canary có trong fixture đã bind.
2. Kiểm tra anonymous và role sai bị từ chối đúng hợp đồng.
3. Kiểm tra auditor nhận HTTP thành công nhưng các value bị che.
4. Kiểm tra admin thấy một value thông thường và vẫn không thấy secret.
5. Thực hiện cả targeted env, full env và configprops.
6. Bổ sung ít nhất một biến thể key/cấu trúc mà ứng dụng thật sử dụng.
7. Thử thứ tự đổi vai trò và kiểm tra các lớp cache thuộc phạm vi hệ thống.
8. Trong lab, gỡ sanitizer rồi xác nhận test admin-secret phát hiện lỗi; khôi phục sau phép thử.
9. Đánh giá test có thể tự lộ response qua log thất bại hay không.

Không cần và không nên lấy secret thật để làm bước kiểm chứng cuối. Canary đủ để chứng minh đường đi của giá trị nếu fixture và nhánh phân quyền đã được xác nhận.

## 16. Tiêu chí hoàn thành

Bộ kiểm thử đạt mục tiêu khi:

- Có ma trận rõ giữa quyền URL và quyền xem giá trị.
- Dữ liệu thử là canary giả và được chứng minh đã nạp thật.
- Có assertion tích cực cho value thông thường của admin và assertion chống lộ secret cho từng role.
- Kiểm tra cả vị trí JSON cụ thể lẫn toàn response của những endpoint liên quan.
- Sanitizer bao phủ những dạng key/value thuộc chính sách, không chỉ một tên thuận tiện trong test.
- Chuyển vai trò, cache và đường công bố khác được đánh giá theo phạm vi triển khai.
- Test suite không tạo thêm một đường lộ thông tin trong log/artifact.
- Cấu hình production có kiểm thử chống hồi quy phù hợp, không chỉ có ví dụ tự chứa.

Che dữ liệu theo vai trò là một hợp đồng về nội dung phản hồi, không chỉ là dấu sao xuất hiện trên màn hình. Khi quyền truy cập, nhánh hiển thị và dữ liệu đầu vào đều được kiểm chứng, bộ test mới có thể phát hiện một thay đổi vô tình mở rộng quyền xem cấu hình.