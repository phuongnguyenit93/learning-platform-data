# Kiểm thử nội dung, HTTP status và phân quyền của health group

Một health group đúng cần trả lời được ba câu hỏi độc lập: đang tổng hợp những contributor nào, trạng thái đó được ánh xạ sang HTTP ra sao và người gọi được phép xem tới mức nào. Chỉ kiểm tra endpoint trả `200` sẽ bỏ sót nhiều lỗi cấu hình quan trọng.

Bài học xây dựng một nhóm `payments` có dữ liệu đầu vào kiểm soát được. Các kiểm thử đi qua Actuator và Spring Security thật trong test context để xác nhận nội dung JSON, mapping `UP`/`DOWN`, quyền truy cập và quyền xem chi tiết.

Ví dụ mã nhắm tới Spring Boot 3.4.x, Spring MVC, Spring Security và JUnit 5. Dùng dependency management của dự án; khi chuyển sang thế hệ framework khác, đối chiếu lại package import và cơ chế test tương ứng.

## 1. Xác định hợp đồng của group trước khi viết test

Giả sử hệ thống cần hợp đồng sau:

- `/actuator/health/payments` chỉ tổng hợp contributor `paymentGateway`.
- Người chưa xác thực bị từ chối bằng HTTP `401` theo chính sách HTTP Basic của ví dụ.
- Người có role `HEALTH_READER` được xem status tổng, không xem components/details.
- Người có role `OPS` được xem components và chi tiết chẩn đoán đã cho phép.
- Đường dẫn con của group chỉ dành cho `OPS`.
- Khi gateway `UP`, group trả `UP` với HTTP `200`.
- Khi gateway `DOWN`, group trả `DOWN` với HTTP `503` theo mapping mặc định.
- Contributor không thuộc group không làm đổi trạng thái của group.

Đây là chính sách mẫu, không phải mặc định của mọi ứng dụng. Một health endpoint công khai cho load balancer có thể cần hợp đồng truy cập khác.

Điểm quan trọng là phân biệt **quyền gửi request tới endpoint** với **quyền được hiển thị chi tiết health**. Spring Security điều khiển truy cập HTTP; các thuộc tính health điều khiển mức thông tin. Chỉ đặt `roles` cho health không tự tạo một quy tắc từ chối truy cập URL. [Health information và health groups](https://docs.spring.io/spring-boot/3.4/reference/actuator/endpoints.html)

## 2. Lập ma trận kiểm thử

| Người gọi | Trạng thái gateway | HTTP dự kiến | Nội dung cần xác nhận |
|---|---|---:|---|
| Anonymous | `UP` | 401 | Không lộ nội dung health riêng của group |
| Đã xác thực, role không phù hợp | `UP` | 403 | Không vượt qua chính sách URL |
| `HEALTH_READER` | `UP` | 200 | `status=UP`, không có components/details |
| `OPS` | `UP` | 200 | Có component đúng và chi tiết an toàn |
| `HEALTH_READER` | `DOWN` | 503 | `status=DOWN`, vẫn không lộ chi tiết |
| `OPS` | `DOWN` | 503 | Component `DOWN`, có mã nguyên nhân phù hợp |
| `OPS`, contributor ngoài group bị lỗi | Gateway `UP` | 200 | Group vẫn `UP`, không thêm contributor ngoài phạm vi |
| `HEALTH_READER`, gọi đường dẫn con | `UP` | 403 | Không dùng component path để vượt quyền |

Ma trận giúp tránh trường hợp chỉ test luồng thành công với tài khoản quản trị. Cần kiểm tra cả trạng thái lỗi và trường hợp bị từ chối, vì đó là lúc thông tin chẩn đoán dễ bị lộ ngoài dự kiến.

## 3. Chọn mức kiểm thử phù hợp

| Mức | Kiểm chứng tốt | Chưa chứng minh được đầy đủ |
|---|---|---|
| Unit test của `HealthIndicator` | Logic chuyển kết quả dependency thành `Health` | Group membership, HTTP mapping, security filters |
| Actuator integration qua MockMvc | Endpoint, group, JSON, mapping, authorization trong Servlet test context | Cổng quản trị riêng, TLS, proxy, mạng ngoài tiến trình |
| Test qua HTTP trên cổng ngẫu nhiên | Web server thực, đường dẫn và chuỗi xử lý HTTP | Chính sách mạng/load balancer ngoài môi trường test |
| Smoke test môi trường triển khai | URL thật, gateway, credentials của probe | Tất cả nhánh logic nội bộ nếu không tạo đủ tình huống |

Ví dụ chính dùng `@SpringBootTest` cùng `@AutoConfigureMockMvc` để tải tự cấu hình Actuator và giữ security filters. Một `@WebMvcTest` chỉ chọn controller thường không tự có đầy đủ các thành phần quản trị cần kiểm tra.

Không tạo một controller giả trả JSON giống health rồi gọi đó là integration test của Actuator. Cũng không tắt filters bằng `addFilters=false` khi mục tiêu có kiểm tra phân quyền.

## 4. Cấu hình health group của ví dụ

Chính sách nội dung có thể được biểu diễn trong YAML như sau:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health"
  endpoint:
    health:
      show-details: never
      show-components: never
      group:
        payments:
          include: paymentGateway
          show-details: when-authorized
          show-components: when-authorized
          roles: OPS
```

Cấu hình global giấu chi tiết; group `payments` ghi đè mức hiển thị theo role riêng. `roles: OPS` ở đây là vai trò được phép xem nội dung chi tiết của health, không phải danh sách người duy nhất được phép truy cập group URL.

Tên `paymentGateway` phải khớp contributor được đăng ký. Mặc định Spring Boot kiểm tra group membership khi khởi động, nên một tên sai có thể làm test context không khởi tạo được. Không tắt kiểm tra này chỉ để một lỗi đánh máy được bỏ qua. [Cấu hình và validation của health group](https://docs.spring.io/spring-boot/3.4/reference/actuator/endpoints.html)

Trong test tự chứa bên dưới, các thuộc tính được khai báo trực tiếp trên annotation để người đọc thấy rõ chính sách đang có hiệu lực, không phụ thuộc một profile khác chưa được trình bày.

## 5. Chuẩn bị dependency kiểm thử

Ví dụ với Gradle:

```groovy
implementation 'org.springframework.boot:spring-boot-starter-web'
implementation 'org.springframework.boot:spring-boot-starter-actuator'
implementation 'org.springframework.boot:spring-boot-starter-security'

testImplementation 'org.springframework.boot:spring-boot-starter-test'
testImplementation 'org.springframework.security:spring-security-test'
```

`spring-security-test` cung cấp cách gắn principal/roles vào request test và tạo HTTP Basic header. Principal giả phù hợp để kiểm tra authorization; HTTP Basic test bổ sung sẽ kiểm tra một đường authentication thực trong context mẫu. [Kiểm thử authorization với MockMvc](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)

## 6. Ví dụ test tự chứa

Đặt lớp sau trong test source set của dự án minh họa. Test dùng một cấu hình ứng dụng tối thiểu, không component-scan toàn bộ dịch vụ nghiệp vụ và không gọi một payment gateway thật.

```java
import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthEndpoint;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.actuate.health.Status;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(
        classes = HealthGroupHttpTest.TestApplication.class,
        properties = {
                "management.endpoints.web.exposure.include=health",
                "management.health.defaults.enabled=false",
                "management.endpoint.health.show-details=never",
                "management.endpoint.health.show-components=never",
                "management.endpoint.health.group.payments.include=paymentGateway",
                "management.endpoint.health.group.payments.show-details=when-authorized",
                "management.endpoint.health.group.payments.show-components=when-authorized",
                "management.endpoint.health.group.payments.roles=OPS"
        })
@AutoConfigureMockMvc
@Execution(ExecutionMode.SAME_THREAD)
class HealthGroupHttpTest {
    private static final String GROUP = "/actuator/health/payments";

    @Autowired
    MockMvc mvc;

    @Autowired
    @Qualifier("paymentGateway")
    ControlledHealthIndicator gateway;

    @Autowired
    @Qualifier("unrelated")
    ControlledHealthIndicator unrelated;

    @BeforeEach
    void resetIndicators() {
        gateway.setStatus(Status.UP);
        unrelated.setStatus(Status.UP);
    }

    @Test
    void anonymousCannotReadPrivateGroup() throws Exception {
        mvc.perform(get(GROUP).accept(MediaType.APPLICATION_JSON))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.components").doesNotExist());
    }

    @Test
    void unrelatedRoleIsForbidden() throws Exception {
        mvc.perform(get(GROUP)
                        .with(user("ordinary-user").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void readerSeesOnlyUpStatus() throws Exception {
        mvc.perform(get(GROUP)
                        .with(user("reader").roles("HEALTH_READER")))
                .andExpect(status().isOk())
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components").doesNotExist())
                .andExpect(jsonPath("$.details").doesNotExist());
    }

    @Test
    void opsSeesSelectedContributorAndSafeDetails() throws Exception {
        mvc.perform(get(GROUP).with(user("operator").roles("OPS")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components.paymentGateway.status").value("UP"))
                .andExpect(jsonPath("$.components.paymentGateway.details.reasonCode")
                        .value("OK"))
                .andExpect(jsonPath("$.components.unrelated").doesNotExist());
    }

    @Test
    void downMapsTo503AndKeepsDetailsForOps() throws Exception {
        gateway.setStatus(Status.DOWN);

        mvc.perform(get(GROUP).with(user("operator").roles("OPS")))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value("DOWN"))
                .andExpect(jsonPath("$.components.paymentGateway.status").value("DOWN"))
                .andExpect(jsonPath("$.components.paymentGateway.details.reasonCode")
                        .value("GATEWAY_UNAVAILABLE"));
    }

    @Test
    void downDoesNotRevealDetailsToReader() throws Exception {
        gateway.setStatus(Status.DOWN);

        mvc.perform(get(GROUP)
                        .with(user("reader").roles("HEALTH_READER")))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value("DOWN"))
                .andExpect(jsonPath("$.components").doesNotExist())
                .andExpect(jsonPath("$.details").doesNotExist());
    }

    @Test
    void unrelatedFailureDoesNotChangeGroup() throws Exception {
        unrelated.setStatus(Status.DOWN);

        mvc.perform(get(GROUP).with(user("operator").roles("OPS")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.components.paymentGateway.status").value("UP"))
                .andExpect(jsonPath("$.components.unrelated").doesNotExist());

        mvc.perform(get("/actuator/health"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.status").value("DOWN"));
    }

    @Test
    void readerCannotBypassPolicyWithComponentPath() throws Exception {
        mvc.perform(get(GROUP + "/paymentGateway")
                        .with(user("reader").roles("HEALTH_READER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void opsCanReadComponentPath() throws Exception {
        mvc.perform(get(GROUP + "/paymentGateway")
                        .with(user("operator").roles("OPS")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.details.reasonCode").value("OK"));
    }

    @Test
    void basicAuthenticationUsesConfiguredTestUser() throws Exception {
        mvc.perform(get(GROUP).with(httpBasic("ops", "test-only")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.components.paymentGateway.status").value("UP"));

        mvc.perform(get(GROUP).with(httpBasic("ops", "wrong-password")))
                .andExpect(status().isUnauthorized());
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    @Import({Fixtures.class, TestSecurity.class})
    static class TestApplication {
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class Fixtures {
        @Bean("paymentGateway")
        ControlledHealthIndicator paymentGateway() {
            return new ControlledHealthIndicator();
        }

        @Bean("unrelated")
        ControlledHealthIndicator unrelated() {
            return new ControlledHealthIndicator();
        }
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestSecurity {
        @Bean
        SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
            http.authorizeHttpRequests(authorize -> authorize
                    .requestMatchers("/actuator/health/payments")
                        .hasAnyRole("HEALTH_READER", "OPS")
                    .requestMatchers("/actuator/health/payments/**")
                        .hasRole("OPS")
                    .requestMatchers(EndpointRequest.to(HealthEndpoint.class))
                        .permitAll()
                    .anyRequest().denyAll());
            http.httpBasic(Customizer.withDefaults());
            return http.build();
        }

        @Bean
        UserDetailsService testUsers() {
            return new InMemoryUserDetailsManager(
                    User.withUsername("ops")
                            .password("{noop}test-only")
                            .roles("OPS")
                            .build());
        }
    }

    static class ControlledHealthIndicator implements HealthIndicator {
        private final AtomicReference<Status> current =
                new AtomicReference<>(Status.UP);

        void setStatus(Status status) {
            current.set(status);
        }

        @Override
        public Health health() {
            Status status = current.get();
            return Health.status(status)
                    .withDetail("reasonCode", Status.UP.equals(status)
                            ? "OK" : "GATEWAY_UNAVAILABLE")
                    .build();
        }
    }
}
```

Credentials và `{noop}` chỉ nằm trong cấu hình test minh họa, không phải mẫu lưu password production. Người dùng giả qua `.with(user(...))` không cần tồn tại trong `UserDetailsService`; nó phục vụ kiểm tra authorization sau khi đã có principal.

Các test chỉ dùng GET nên không cần tắt CSRF để chạy. Tắt toàn bộ security hoặc CSRF theo thói quen sẽ làm cấu hình test lệch khỏi điều cần chứng minh.

## 7. Vì sao các fixture được thiết kế như vậy?

### 7.1. Không gọi dependency bên ngoài

`ControlledHealthIndicator` cho phép chủ động đặt `UP` hoặc `DOWN` mà không phụ thuộc DNS, network hay gateway thật. Vì vậy test lỗi không phải chờ một timeout ngẫu nhiên và cũng không tác động hệ thống khác.

Đây là kiểm thử integration của endpoint/group/security; logic kiểm tra gateway thật cần một nhóm test riêng với stub hoặc môi trường tích hợp phù hợp.

### 7.2. Có contributor ngoài group làm đối chứng

Nếu chỉ có một contributor trong toàn context, một cấu hình group bị rộng ngoài dự kiến có thể vẫn cho kết quả giống nhau. Fixture `unrelated` giúp chứng minh group loại nó ra thật sự.

Test còn xác nhận global health trở thành `DOWN` trong khi group vẫn `UP`. Hai trạng thái khác nhau là hành vi có chủ đích của membership, không phải mâu thuẫn.

### 7.3. Reset giữa các test

Spring có thể tái sử dụng test context. Trạng thái mutable từ test trước không tự trở lại `UP` chỉ vì JUnit tạo một test instance mới.

`@BeforeEach` reset cả hai fixture; `SAME_THREAD` giữ các phương thức của lớp này không chạy đồng thời. Nếu tổ chức test chia sẻ fixture tương tự giữa nhiều lớp hoặc bật parallel execution ở phạm vi khác, cần cô lập thêm theo thiết kế suite.

Không dùng `Thread.sleep` để hy vọng fixture đã đổi trạng thái. Ở ví dụ này việc cập nhật và đọc là đồng bộ, nên không cần chờ.

## 8. Kiểm tra nội dung theo ngữ nghĩa

Những assertion quan trọng trong ví dụ:

- `$.status`: trạng thái tổng của đúng group.
- `$.components.paymentGateway.status`: contributor được chọn thật sự có mặt.
- `$.components.unrelated`: contributor ngoài phạm vi không xuất hiện.
- `reasonCode`: chi tiết an toàn đúng tình huống.
- Không có `components`/`details` với reader bị giới hạn thông tin.

Không snapshot nguyên JSON chỉ để kiểm tra một hợp đồng nhỏ. Thứ tự fields, metadata hoặc một số thành phần ngoài hợp đồng có thể đổi mà không làm hỏng hành vi cần bảo vệ.

`contentTypeCompatibleWith` phù hợp hơn việc buộc media type phải có đúng một chuỗi charset/version bất biến. Nếu ứng dụng có hợp đồng media type riêng, kiểm tra nó trong một test chuyên biệt.

Không kiểm tra cả stack trace, hostname nội bộ hoặc URL có credentials như một phần “chi tiết bắt buộc”. Thiết kế detail có mã lỗi và ngữ cảnh cần thiết trước, rồi kiểm thử giới hạn lộ dữ liệu đó.

## 9. Kiểm tra HTTP mapping độc lập với JSON status

Một body `{"status":"DOWN"}` nhưng HTTP `200` có thể khiến probe hoặc load balancer đọc sai. Ngược lại, HTTP `503` không chứng minh body chứa group và contributor mong muốn; nó cũng có thể đến từ proxy hoặc một lỗi xử lý khác.

Vì vậy test `DOWN` phải kiểm tra cả `isServiceUnavailable()` và `$.status=DOWN`. Tương tự, test `UP` kiểm tra cả code lẫn nội dung.

Nếu ứng dụng có custom mapping, đặt kỳ vọng theo chính sách đó. Ví dụ một status `FATAL` cần:

- Thứ tự severity để aggregator chọn đúng status tổng.
- Mapping HTTP được cấu hình rõ.
- Test trường hợp kết hợp với các status khác.
- Test giữ nguyên các mapping quan trọng như `DOWN`/`OUT_OF_SERVICE` khi thêm mapping tùy biến.

Cấu hình mapping tùy biến có thể ảnh hưởng các mapping mặc định. Đừng chỉ test status mới rồi bỏ qua các status vốn dùng cho probe. [Status mapping của health endpoint](https://docs.spring.io/spring-boot/3.4/reference/actuator/endpoints.html)

## 10. Hiểu đúng 401, 403 và 404 trong kiểm thử

Trong chính sách HTTP Basic của ví dụ:

| HTTP code | Ý nghĩa cần kiểm tra |
|---|---|
| 401 | Chưa xác thực hoặc credentials không hợp lệ |
| 403 | Đã xác thực nhưng không đủ quyền theo quy tắc URL |
| 404 | Không có tài nguyên/đường dẫn được expose hoặc không được biểu diễn theo chính sách endpoint |
| 503 | Group đã được truy cập và có trạng thái được mapping không sẵn sàng |

Ứng dụng dùng form login, OAuth2 hoặc một entry point khác có thể trả redirect hoặc hành vi khác cho anonymous. Không mặc định mọi cấu hình Spring Security đều trả `401` giống ví dụ.

Một test chỉ kiểm tra `is4xxClientError()` quá rộng có thể bỏ qua lỗi sai: group lẽ ra bị `403` nhưng thực tế bị `404` do chưa được đăng ký. Assert code cụ thể khi code đó là một phần của hợp đồng.

Thứ tự matcher cũng cần được bảo vệ. Nếu quy tắc cho toàn bộ health được `permitAll` đặt trước quy tắc riêng của group, nó có thể nhận request trước và làm mất chính sách private. Spring Security áp quy tắc khớp đầu tiên trong chuỗi authorization. [Thứ tự quy tắc authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html)

## 11. Test mẫu và test cấu hình production có vai trò khác nhau

Lớp mẫu dùng một application context tối thiểu để minh họa đầy đủ các lớp hành vi. Nó không tự chứng minh `SecurityFilterChain` hoặc profile production của một repository khác đang đúng.

Khi áp dụng vào dự án thật:

1. Giữ cấu hình security và group mà ứng dụng thực sự dùng trong test integration quan trọng.
2. Thay dependency bất ổn bằng fixture ở ranh giới phù hợp.
3. Hạn chế override những thuộc tính đang muốn kiểm chứng.
4. Có test theo profile triển khai nếu membership hoặc chính sách truy cập thay đổi giữa môi trường.
5. Kiểm tra các path alias, base path và group con mà ứng dụng thực sự công bố.

Ví dụ nếu test tự thêm role `OPS` vào group nhưng production quên khai báo nó, test có thể pass trong khi production cho một nhóm authenticated user rộng hơn xem details. Đó là lý do cần phân biệt ví dụ tự chứa với test bảo vệ cấu hình ứng dụng.

## 12. Bổ sung smoke test cho cổng quản trị riêng

MockMvc không tạo một kết nối TCP tới management port riêng. Nếu production tách cổng quản trị, thêm một test HTTP với các cổng ngẫu nhiên để kiểm chứng routing server thật.

Cách tổ chức theo Spring Boot 3.x:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "management.server.port=0")
class ManagementPortSmokeTest {
    @LocalManagementPort
    int managementPort;

    // Gửi HTTP tới managementPort bằng client test của dự án,
    // dùng đúng credentials/roles và assert code cùng JSON cần thiết.
}
```

`@LocalManagementPort` trong ví dụ thuộc package `org.springframework.boot.test.web.server`. Đây là khung smoke test bổ sung; cần dùng application/test fixture và client phù hợp với dự án để hoàn thành nó.

Không dùng một client tự động trỏ về application port rồi kết luận management endpoint riêng không tồn tại. Khi test cổng ngẫu nhiên, lấy đúng cổng đã được runtime cấp.

Smoke test qua socket vẫn chưa kiểm tra network policy, reverse proxy hoặc TLS termination bên ngoài. Các lớp đó cần xác nhận ở môi trường tích hợp tương ứng.

## 13. Những vấn đề làm test thiếu ổn định

| Vấn đề | Biểu hiện | Cách xử lý |
|---|---|---|
| Indicator tự động phụ thuộc môi trường | Context lúc UP lúc DOWN | Cô lập fixture hoặc dùng môi trường dependency có kiểm soát |
| Cache response có TTL | Đổi fixture nhưng đọc thấy trạng thái cũ | Kiểm tra TTL; tắt cache trong test logic hoặc kiểm thử cache riêng |
| Context dùng chung còn state | Test pass riêng nhưng fail cả suite | Reset state và tránh song song trên cùng fixture |
| Sai tên contributor | Context không khởi động hoặc group thiếu dữ liệu | Sửa ID theo đăng ký thực tế, giữ validation |
| Tắt security filters | Test anonymous pass ngoài dự kiến | Giữ filters và kiểm tra đúng principal |
| Quy tắc URL quá rộng đặt trước | Group private bị công khai | Test negative paths và kiểm tra thứ tự matchers |
| Assert toàn bộ JSON | Fail sau thay đổi không liên quan | Assert theo field thuộc hợp đồng |
| Không kiểm tra lúc DOWN | Mapping hoặc detail leakage bị bỏ sót | Có nhánh lỗi cho cả reader và OPS |
| Gọi dependency thật để tạo lỗi | Timeout dài, tác động bên ngoài | Dùng fixture/stub ở phạm vi kiểm thử phù hợp |

Nếu mục tiêu là kiểm tra chính hành vi caching, hãy có test riêng với clock hoặc thời gian chờ có giới hạn và tiêu chí rõ ràng. Không thêm sleep vào mọi test health để xử lý một TTL chưa được hiểu.

## 14. Bài thực hành

Từ ma trận `payments`:

1. Chạy các test với fixture ban đầu và đối chiếu từng hàng ma trận.
2. Thay `include` bằng một tên sai trong cấu hình lab, quan sát lỗi validation rồi khôi phục.
3. Chuyển rule `permitAll` lên trước rule private, xác nhận test anonymous phát hiện thay đổi sai rồi khôi phục.
4. Đổi `show-details` thành `always` trong lab, xem test reader có phát hiện lộ thông tin không.
5. Tùy biến mapping `DOWN` ở một test cấu hình riêng và chứng minh assertion HTTP phát hiện khác biệt với hợp đồng ban đầu.
6. Thêm một health contributor mới ngoài group, xác nhận group không vô tình phụ thuộc nó.
7. Bổ sung một smoke test nếu ứng dụng thật dùng management port hoặc base path riêng.

Các thao tác gây sai cấu hình chỉ dành cho môi trường kiểm thử. Mục tiêu là chứng minh test phát hiện được lỗi có ý nghĩa, không chỉ chạy xanh khi cấu hình đang đúng.

## 15. Tiêu chí hoàn thành

Bộ kiểm thử đạt mục tiêu khi:

- Group membership được kiểm tra bằng contributor trong và ngoài phạm vi.
- Cả JSON status lẫn HTTP status được xác nhận ở trạng thái tốt và lỗi.
- Anonymous, role sai, reader và operator có kỳ vọng riêng rõ ràng.
- Quyền truy cập URL tách biệt với quyền xem components/details.
- Đường dẫn con không trở thành cách vượt qua chính sách của group.
- Fixture ổn định, không phụ thuộc dịch vụ ngoài và không rò state giữa test.
- Cấu hình thật của ứng dụng có integration test phù hợp, bên cạnh ví dụ minh họa.
- Những yếu tố MockMvc không bao phủ có smoke test ở đúng lớp.

Một health group là một hợp đồng vận hành và bảo mật. Kiểm thử đầy đủ nội dung, code và quyền giúp probe đọc đúng trạng thái, đồng thời giữ thông tin chẩn đoán trong phạm vi người cần sử dụng nó.