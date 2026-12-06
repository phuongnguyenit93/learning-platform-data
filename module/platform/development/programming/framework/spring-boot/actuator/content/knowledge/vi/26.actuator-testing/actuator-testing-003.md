# Kiểm thử endpoint qua @SpringBootTest và môi trường web thực

Một kiểm thử gọi trực tiếp `HealthIndicator.health()` có thể xác nhận logic tạo trạng thái, nhưng chưa xác nhận endpoint có được expose, có nằm ở đúng cổng, có trả đúng HTTP status hoặc có giữ chi tiết nhạy cảm khỏi người đọc không. Để kiểm tra hợp đồng qua mạng của Actuator, cần khởi động ứng dụng với embedded web server và gửi HTTP request thật.

`@SpringBootTest(webEnvironment = RANDOM_PORT)` phù hợp với lớp kiểm thử này. Nó nạp cấu hình ứng dụng Spring Boot và cho server lắng nghe trên một cổng được cấp lúc chạy. Bài này sử dụng Spring Boot 3.5, Spring MVC, JUnit Jupiter, AssertJ và `TestRestTemplate` làm mốc. Nếu dùng dòng Spring Boot khác, phải đối chiếu test client, dependency và package tương ứng.

## 1. Chọn đúng phạm vi kiểm thử

| Cách kiểm thử | Có server lắng nghe thật? | Điều kiểm tra tốt |
|---|---|---|
| Unit test của indicator hoặc endpoint | Không | Logic nghiệp vụ, trạng thái và details do mã tạo ra. |
| MockMvc với mock web environment | Không | Mapping/filter trong môi trường giả lập được cấu hình. |
| `@SpringBootTest` mặc định | Không mặc định mở embedded server | Toàn bộ context và những thành phần được nạp. |
| `@SpringBootTest(RANDOM_PORT)` | Có | HTTP thật, cổng, connector, serialization và cấu hình ứng dụng. |
| Kiểm thử qua môi trường đã triển khai | Có, ngoài tiến trình test | TLS/proxy, discovery, network policy, credentials triển khai. |

`RANDOM_PORT` và `DEFINED_PORT` tạo môi trường web thực; `MOCK` là chế độ mặc định và không mở embedded server. Spring Boot khuyến nghị random port cho test chạy server để tránh phụ thuộc cổng cố định. [Spring Boot: Testing Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

Không cần dùng web server thật cho mọi nhánh logic của indicator. Giữ unit test cho xử lý chi tiết, rồi dùng một số integration test có mục tiêu để kiểm tra hợp đồng Actuator mà unit test chưa chạm tới.

## 2. Xác định hợp đồng trước khi viết assertion

Một bài kiểm tra endpoint nên nêu rõ:

- Endpoint nào và có expose qua HTTP không.
- Đường dẫn, base path, cổng chính hay management port.
- Người gọi ẩn danh hoặc danh tính được cấp quyền.
- HTTP method và trạng thái mong đợi.
- Những field bắt buộc, được phép hoặc không được phép xuất hiện.
- Dependency nào thật, dependency nào được điều khiển bằng test double.
- Có thay đổi trạng thái dùng chung hoặc làm đóng application context không.

Ví dụ một hợp đồng hẹp:

```text
Health group contract chỉ chứa indicator do test quản lý.
Khi indicator UP: GET trả 200 và status UP.
Khi indicator DOWN: GET trả 503 và status DOWN.
Response công khai không có components hoặc thông tin diagnostic.
Endpoint được gọi qua management server đã khởi động thật.
```

Hợp đồng này kiểm tra tích hợp HTTP mà không yêu cầu database ngoài phải hỏng đúng lúc. Nó cũng không tự chứng minh toàn bộ health production đã được cấu hình đúng; phần đó cần kiểm thử tương ứng với contributor và hạ tầng thật.

## 3. Dependency và điều kiện chạy ví dụ

Ví dụ Maven giả định dự án đã dùng Spring Boot parent hoặc BOM tương thích:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Đặt lớp test trong package mà Spring Boot tìm được cấu hình `@SpringBootApplication` của dự án. Nếu cấu trúc package không cho phép tìm tự động, đặt `classes` trên `@SpringBootTest` tới lớp ứng dụng thực tế.

Các ví dụ HTTP bên dưới giả định chính sách bảo mật cho phép người gọi test đọc health theo hợp đồng. Nếu ứng dụng yêu cầu xác thực, phải gửi credentials hoặc token bằng HTTP. Không tắt security chỉ để làm các assertion endpoint vượt qua.

Full context vẫn có thể khởi tạo database, migration hoặc client từ xa dù test chỉ gọi một health group. Chuẩn bị profile, test double hoặc container kiểm thử phù hợp cho các dependency cần khởi động. Tách health group không tự vô hiệu hóa mọi dependency của ứng dụng.

## 4. Ví dụ đầy đủ: health group điều khiển được qua HTTP thật

Test sau mở cổng ứng dụng ngẫu nhiên và management port riêng cũng ngẫu nhiên. Nó gọi đúng cổng quản trị bằng URL tuyệt đối:

```java
import java.net.URI;
import java.util.concurrent.atomic.AtomicBoolean;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "management.server.port=0",
                "management.endpoints.web.base-path=/actuator",
                "management.endpoints.web.exposure.include=health",
                "management.endpoint.health.group.contract.include=controlledProbe",
                "management.endpoint.health.show-details=never",
                "management.endpoint.health.show-components=never"
        })
@Import(HealthEndpointHttpTest.ProbeConfiguration.class)
@Execution(ExecutionMode.SAME_THREAD)
class HealthEndpointHttpTest {

    @Autowired
    TestRestTemplate http;

    @Autowired
    ControlledProbeHealthIndicator probe;

    @LocalServerPort
    int applicationPort;

    @LocalManagementPort
    int managementPort;

    @BeforeEach
    void prepareProbe() {
        probe.setUp(true);
    }

    @AfterEach
    void restoreProbe() {
        probe.setUp(true);
    }

    @Test
    void usesSeparateRealPorts() {
        assertThat(applicationPort).isPositive();
        assertThat(managementPort).isPositive();
        assertThat(managementPort).isNotEqualTo(applicationPort);
    }

    @Test
    void returnsUpWithoutInternalDetails() {
        ResponseEntity<JsonNode> response = readContractHealth();

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("UP");
        assertThat(response.getBody().has("components")).isFalse();
    }

    @Test
    void mapsDownTo503WithoutLeakingDiagnostic() {
        probe.setUp(false);

        ResponseEntity<JsonNode> response = readContractHealth();

        assertThat(response.getStatusCode())
                .isEqualTo(HttpStatus.SERVICE_UNAVAILABLE);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().path("status").asText())
                .isEqualTo("DOWN");
        assertThat(response.getBody().has("components")).isFalse();
        assertThat(response.getBody().toString())
                .doesNotContain("contract-probe-unavailable");
    }

    private ResponseEntity<JsonNode> readContractHealth() {
        URI endpoint = URI.create("http://127.0.0.1:"
                + managementPort + "/actuator/health/contract");
        return http.getForEntity(endpoint, JsonNode.class);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class ProbeConfiguration {

        @Bean
        ControlledProbeHealthIndicator controlledProbe() {
            return new ControlledProbeHealthIndicator();
        }
    }

    static final class ControlledProbeHealthIndicator
            implements HealthIndicator {

        private final AtomicBoolean up = new AtomicBoolean(true);

        void setUp(boolean value) {
            up.set(value);
        }

        @Override
        public Health health() {
            if (up.get()) {
                return Health.up().build();
            }
            return Health.down()
                    .withDetail("diagnostic", "contract-probe-unavailable")
                    .build();
        }
    }
}
```

### Vì sao cấu trúc này có ý nghĩa?

Bean có tên `controlledProbe` trở thành contributor được group `contract` lựa chọn. Test double chỉ kiểm soát trạng thái dependency cho bài kiểm tra; phần HTTP, endpoint, tổng hợp group và JSON vẫn chạy qua ứng dụng thật.

Theo mapping mặc định của Actuator, DOWN và OUT_OF_SERVICE ánh xạ thành HTTP 503. Nếu dự án đã tùy biến `HttpCodeStatusMapper` hoặc thuộc tính mapping, assertion phải phản ánh hợp đồng mong muốn của dự án. Không tự sửa kỳ vọng thành 200 chỉ vì JSON vẫn có chữ DOWN. [Spring Boot: Health Information](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.health).

Group riêng làm kết quả HTTP không phụ thuộc trạng thái ngẫu nhiên của contributor khác. Nó vẫn không loại bỏ bước khởi tạo các bean ngoài phạm vi group, nên cấu hình môi trường test phải có trách nhiệm với full context.

`AtomicBoolean` cho phép thread test cập nhật trạng thái mà thread HTTP có thể đọc. Nó không tự làm test an toàn khi nhiều test cùng ghi trạng thái này. Mẫu đặt các method cùng lớp chạy tuần tự và reset trạng thái trước/sau mỗi test.

## 5. Chọn đúng cổng và URL

### Management cùng cổng ứng dụng

Nếu ứng dụng dùng cổng chung và đường mặc định, một `TestRestTemplate` được auto-configure có thể gọi URL tương đối:

```java
ResponseEntity<JsonNode> response =
        http.getForEntity("/actuator/health", JsonNode.class);
```

Client tự resolve đường tương đối tới server ứng dụng đang chạy. `TestRestTemplate` được cung cấp trong test có embedded server và cho phép đọc response 4xx/5xx qua `ResponseEntity`, thay vì mặc định ném exception cho các HTTP status này. [Spring Boot: TestRestTemplate](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/client/TestRestTemplate.html).

### Management khác cổng

Khi management port khác cổng chính, URL tương đối của client không tự biểu thị “hãy gọi cổng quản trị”. Dùng cổng được inject và URL tuyệt đối như ví dụ đầy đủ.

`@LocalManagementPort` inject management HTTP port được cấp lúc runtime. Không hard-code 9090 hoặc coi giá trị `management.server.port=0` là cổng để client gọi. Số 0 là yêu cầu hệ điều hành cấp cổng phù hợp. [Spring Boot: LocalManagementPort](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/server/LocalManagementPort.html).

Những yếu tố khác cũng phải được tính vào URL:

- `management.endpoints.web.base-path`.
- Context path hoặc management base path theo topology đang dùng.
- HTTP hay HTTPS.
- Đường bổ sung của health group trên cổng chính, nếu có cấu hình.

Một assertion 404 có thể chỉ đang gọi sai server. Xác nhận URL và response trước khi kết luận endpoint bị tắt.

## 6. Assertion nên kiểm tra hợp đồng, không khóa response ngoài nhu cầu

Với health, những assertion có giá trị thường gồm:

- HTTP status phù hợp với trạng thái health.
- Field `status` có giá trị được quy định.
- Người đọc không có quyền không nhận được `details` hoặc `components` nội bộ.
- Người có quyền nhận được phần thông tin được cho phép.
- Health group chỉ chịu những contributor đã thiết kế.

Tránh so sánh toàn bộ JSON dạng chuỗi nếu hợp đồng không yêu cầu thứ tự field hay toàn bộ metadata phải cố định. Một contributor mới hợp lệ hoặc thứ tự serialization thay đổi có thể làm loại test đó thất bại mà hành vi vận hành không sai.

Ngược lại, chỉ kiểm tra response không rỗng là quá yếu. Server có thể trả trang đăng nhập, trang lỗi HTML hoặc JSON từ một fallback handler trong khi test vẫn coi là thành công.

Nếu kiểm tra content type, nhớ Actuator có thể dùng media type JSON theo vendor. Không buộc mọi response phải khớp nguyên văn đúng một chuỗi `application/json` nếu ứng dụng đang có hợp đồng media type khác phù hợp.

Với endpoint như `/actuator/metrics`, tên meter trong ứng dụng và tên được registry chuẩn hóa cho backend không nhất thiết giống nhau. Assertion phải chọn đúng lớp dữ liệu mà endpoint đang kiểm tra.

## 7. Kiểm tra security bằng danh tính gửi qua HTTP

Một HTTP request thật chạy ở phía server, thường trên thread khác với test. `@WithMockUser` trên method test không tự đưa authentication vào socket request gửi bởi `TestRestTemplate`.

Nếu hợp đồng dùng HTTP Basic, test cần gửi Basic credentials, ví dụ phần gọi:

```java
ResponseEntity<JsonNode> response = http
        .withBasicAuth("test-observer", "test-password")
        .getForEntity(endpoint, JsonNode.class);
```

Tài khoản trên là dữ liệu minh họa, chỉ có ý nghĩa nếu môi trường test đã cung cấp một tài khoản tương ứng. Không dùng credentials production để làm test này chạy.

Với token, session hoặc cơ chế khác, tạo request theo đúng giao thức đó. Cần kiểm tra riêng các vai trò:

| Danh tính | Kỳ vọng theo một hợp đồng có bảo vệ |
|---|---|
| Không xác thực | Bị từ chối hoặc chỉ thấy health tổng quát, theo chính sách. |
| Đã xác thực nhưng thiếu quyền | Không đọc hoặc sửa endpoint quản trị được bảo vệ. |
| Có quyền phù hợp | Gọi được operation cần thiết và chỉ nhận phần dữ liệu được cấp. |

Đừng dùng `.isIn(200, 401, 403, 404)` chỉ để tránh test thất bại. Chọn status cụ thể theo hợp đồng và cấu hình entry point, redirect hoặc quyền truy cập đã có.

Với operation thay đổi trạng thái qua POST, PUT hoặc DELETE, cần xem thêm CSRF và lifecycle của dữ liệu bị đổi. Không vô hiệu hóa toàn bộ filter chain để tránh xử lý CSRF rồi tuyên bố security production đã được kiểm thử.

## 8. Kiểm tra exposure và truy cập là những mục tiêu riêng

Một endpoint có thể:

- Được Actuator cho phép nhưng không expose qua HTTP.
- Được expose nhưng bị security chặn người gọi.
- Bị giới hạn access nên operation không khả dụng.
- Có ở management port nhưng không có ở cổng ứng dụng.

Do đó, 404 của một người gọi không đủ quyền chưa chắc chứng minh endpoint không được expose. Security có thể che tài nguyên hoặc trả response trước khi mapping endpoint được xử lý.

Để kiểm tra exposure, dùng danh tính có quyền phù hợp và đúng cổng, rồi assert theo hợp đồng đường dẫn. Để kiểm tra security, giữ endpoint được expose theo thiết kế và thay danh tính gọi.

Với nhiều cấu hình exposure khác nhau, nên dùng các lớp test với bộ properties rõ ràng. Không đổi thuộc tính endpoint giữa chừng trong một context đã khởi động rồi kỳ vọng mọi auto-configuration và mapping được xây lại ngay lập tức.

## 9. Kiểm tra readiness trong ứng dụng đang chạy

Với probes đã bật, có thể kiểm tra readiness endpoint qua HTTP thật và cập nhật availability bằng sự kiện trong ứng dụng. Mục tiêu là kiểm tra state, health mapping và đường HTTP, không đóng tiến trình dùng chung.

Các bước đề xuất:

1. Xác nhận trạng thái ban đầu đủ điều kiện phục vụ.
2. Gửi `ReadinessState.REFUSING_TRAFFIC` qua `AvailabilityChangeEvent` trong test context được kiểm soát.
3. Đọc health group readiness qua đúng cổng.
4. Assert status và body theo mapping đã chọn.
5. Khôi phục state do test sở hữu sau khi kết thúc.

Khi cần chờ một cập nhật bất đồng bộ có thật, dùng polling có deadline và thông báo lỗi rõ ràng. Tránh `Thread.sleep` cố định dài chỉ để che timing không được hiểu.

Đổi readiness không tự mô phỏng toàn bộ quá trình Pod termination hoặc load balancer drain. Test qua loopback cũng không chứng minh probe Kubernetes, EndpointSlice hoặc ingress đã phản ứng đúng; cần bài kiểm tra triển khai riêng cho phạm vi đó.

## 10. Metrics và Prometheus cần lưu ý auto-configuration của test

Một `MeterRegistry` trong test không tự chứng minh endpoint Prometheus đang có mặt. Trong Spring Boot 3.5, `@SpringBootTest` có cơ chế không tự cấu hình các registry xuất ngoài bộ in-memory theo cách chạy ứng dụng thông thường. Khi cần kiểm tra đường exporter, phải chủ động bật cấu hình observability phù hợp.

Ví dụ annotation liên quan:

```java
import org.springframework.boot.test.autoconfigure.actuate.observability.AutoConfigureObservability;

@AutoConfigureObservability(metrics = true, tracing = false)
```

Annotation cho phép cấu hình metrics reporting trong integration test; hành vi ở sliced test khác với full application test. Nó không tự thêm dependency Prometheus hoặc expose endpoint. [Spring Boot: AutoConfigureObservability](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/actuate/observability/AutoConfigureObservability.html).

Một test endpoint Prometheus có thể cần đồng thời:

- Dependency `micrometer-registry-prometheus`.
- Registry được bật trong cấu hình test.
- Endpoint được expose theo danh sách chọn lọc.
- Request HTTP tới đúng management port và quyền truy cập.
- Một meter đã được đăng ký và ghi quan sát.

Assert rằng dữ liệu có sample của meter cần kiểm tra, đúng label và đơn vị theo hợp đồng. Không chỉ tìm tên trong một dòng HELP rồi kết luận đã xuất giá trị sample.

Khi bật observability, chỉ cho phép những exporter thuộc mục tiêu test. Không để classpath có sẵn Datadog hoặc một registry push khác vô tình gửi dữ liệu ra môi trường ngoài. Endpoint xuất được dữ liệu cũng chưa chứng minh collector đã scrape hoặc backend cuối đã lưu thành công.

## 11. Quản lý dependency ngoài cho full context

`@SpringBootTest` chạy ứng dụng rộng hơn một unit test. Cần quyết định rõ những dependency nào là một phần mục tiêu:

| Mục tiêu | Cách chuẩn bị hợp lý |
|---|---|
| Kiểm tra HTTP mapping và status của health | Indicator điều khiển được, như ví dụ group contract. |
| Kiểm tra logic indicator gọi dependency | Unit test hoặc integration test client riêng có lỗi mô phỏng. |
| Kiểm tra health với database thật | Database kiểm thử biệt lập, chẳng hạn container được quản lý. |
| Kiểm tra deployment có mạng và credentials thật | Môi trường staging hoặc bài kiểm tra hệ thống được cấp quyền. |

Không dùng ngẫu nhiên một database dùng chung của lập trình viên để assert health UP. Khi database đó bận hoặc bị bảo trì, test HTTP sẽ thất bại vì nguyên nhân ngoài hợp đồng cần kiểm tra.

Nếu dùng container hoặc mock server động, cấp endpoint bằng cơ chế cấu hình test phù hợp và chờ readiness của dependency trong một deadline xác định. Không dò trước một “cổng rảnh” rồi giữ số cổng đó với giả định không có tiến trình khác tranh chấp.

Test double cũng cần mô phỏng đúng ranh giới. Thay toàn bộ endpoint bằng một mock sẽ không còn kiểm tra aggregation, status mapper và serialization của Actuator thật.

## 12. Trạng thái dùng chung, transaction và context cache

Spring có thể tái sử dụng context giữa các test có cấu hình tương thích. Vì vậy, những thay đổi như log level, availability state, counter hoặc test double có thể còn tác động tới test sau.

Các cách xử lý:

- Reset trạng thái do test sở hữu bằng setup/cleanup có bảo đảm.
- Dùng tên hoặc tập tag hữu hạn dành riêng cho phép đo kiểm tra khi cần tách dữ liệu.
- Với counter dùng chung, kiểm tra mức tăng từ baseline thay vì mặc định luôn bắt đầu ở 0.
- Tránh chạy đồng thời các test cùng thay một bean trạng thái mà chưa có cách cô lập.
- Chỉ dùng `@DirtiesContext` khi thật sự cần bỏ context, vì tạo lại full application có chi phí.

Một điểm quan trọng của web environment thật là client và server chạy trên những thread khác nhau. `@Transactional` trên test không tự rollback giao dịch đã được request HTTP tạo ở phía server. Phải có chiến lược dọn dữ liệu riêng nếu endpoint thử làm thay đổi database. [Spring Boot: Real Web Environment](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.testing-with-running-server).

Các test actuator đọc health thường ít thay đổi dữ liệu nghiệp vụ, nhưng operation quản trị như đổi logger, cache hoặc scheduler vẫn có state cần trả về đúng vòng đời.

## 13. Không đóng context dùng chung chỉ để kiểm tra endpoint shutdown

Gọi shutdown endpoint trong một `@SpringBootTest` có thể đóng chính context mà test và những test sau đang sử dụng. Điều này dễ tạo lỗi thứ cấp ở client, cleanup, injection hoặc context cache.

Nếu mục tiêu là kiểm tra quá trình shutdown, nên có một bài kiểm tra với vòng đời được cô lập, chẳng hạn khởi chạy một tiến trình ứng dụng riêng, kiểm tra HTTP và quản lý kết thúc tiến trình đó. Cần deadline, theo dõi request đang chạy và cleanup tài nguyên kể cả khi assertion thất bại.

Không đưa một lời gọi shutdown vào bộ health smoke test thông thường rồi dùng sleep để chờ context biến mất. Kiểm tra endpoint đọc và kiểm tra kết thúc tiến trình là hai phạm vi khác nhau.

## 14. Chẩn đoán test thất bại theo thứ tự

| Triệu chứng | Kiểm tra đầu tiên |
|---|---|
| Không inject được test client | Có web dependency, RANDOM_PORT và client test tương thích phiên bản không? |
| Connection refused | Dùng cổng thực tế, đúng host/scheme; server có khởi động thành công không? |
| 404 | Đúng cổng, base path, exposure, access và mapping không? |
| 401/403 hoặc redirect | Danh tính HTTP, entry point, quyền và CSRF. |
| Body HTML thay vì JSON | Có đi vào trang login, error handler hoặc fallback không? |
| Health DOWN ngoài mong đợi | Group có contributor nào, dependency nào đang tham gia? |
| DOWN nhưng HTTP không như kỳ vọng | Custom status mapper hoặc thuộc tính mapping đã đổi hợp đồng chưa? |
| Prometheus không có endpoint | Dependency, auto-configuration observability của test, cờ registry và exposure. |
| Test chạy riêng đậu nhưng chạy chung lỗi | State dùng chung, context cache, test song song hoặc tài nguyên ngoài. |
| Test không dọn được dữ liệu server | Giao dịch HTTP không thuộc transaction ở thread test. |

Khi thất bại, lưu phần response và log đủ để chẩn đoán, nhưng không in toàn bộ token, authorization header hoặc nội dung endpoint có dữ liệu nhạy cảm. Assertion có thông tin tốt giúp giảm việc chạy lại cả bộ test chỉ để hiểu một status code.

## 15. Tự kiểm tra cách hiểu

**Chỉ viết `@SpringBootTest` có bảo đảm server thật đang mở port không?**

Không. Mặc định là mock web environment. Cần chọn web environment như RANDOM_PORT để mở server thật.

**Ứng dụng có management port riêng. Vì sao gọi URL tương đối có thể trả 404?**

Client thường resolve tới cổng ứng dụng. Cần dùng `@LocalManagementPort` và URL đúng cho endpoint quản trị.

**Health group điều khiển được có chứng minh database production đang khỏe không?**

Không. Nó kiểm tra hợp đồng tích hợp với trạng thái được tạo có chủ đích. Kiểm tra dependency thật cần phạm vi và môi trường riêng.

**Đặt @WithMockUser có tự xác thực một request qua socket của TestRestTemplate không?**

Không. Request phải mang credentials, token hoặc session qua giao thức HTTP theo chính sách đang thử.

**Tại sao không nên assert cả JSON health bằng chuỗi cố định?**

Vì có thể khóa những chi tiết không thuộc hợp đồng như thứ tự field hoặc contributor phụ. Nên kiểm tra những phần bắt buộc và những thông tin phải được ẩn.

**Một test HTTP có @Transactional có tự rollback thay đổi database của server không?**

Không. Client và server ở các thread, giao dịch khác nhau; cần cách cô lập và dọn dữ liệu phù hợp.

**Endpoint Prometheus trả dữ liệu thì đã chứng minh toàn bộ pipeline metrics chưa?**

Chưa. Nó chứng minh một phần đường xuất HTTP của ứng dụng. Scrape, collector, label cuối và backend lưu trữ thuộc các chặng tiếp theo.

Kiểm thử Actuator qua môi trường web thực có giá trị khi nó xác nhận một hợp đồng cụ thể: đúng server, đúng quyền, đúng status và đúng dữ liệu được phép xuất. Chọn dependency có kiểm soát và quản lý trạng thái test giúp kết quả phản ánh cấu hình ứng dụng thay vì sự ngẫu nhiên của môi trường chạy.