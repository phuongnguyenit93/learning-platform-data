# Sử dụng @LocalManagementPort khi cổng quản trị được tách riêng

Khi Spring Boot Actuator chạy trên cổng quản trị riêng, integration test phải gọi đúng cổng đó. Một request tới cổng nghiệp vụ có thể trả 404 dù endpoint health hoạt động bình thường trên management server.

`@LocalManagementPort` cung cấp cổng quản trị **đã được cấp lúc chạy test**. Nó đặc biệt hữu ích khi cả cổng nghiệp vụ và quản trị đều dùng giá trị 0 để hệ điều hành chọn cổng trống.

Trong chương **Kiểm thử Actuator**, bài học này xây dựng test dùng HTTP thật, phân biệt hai cổng và kiểm tra cả đường truy cập đúng lẫn đường không được công bố. Ví dụ theo Spring Boot 3.5, Java 17, JUnit Jupiter và ứng dụng Spring MVC.

## 1. Phân biệt cấu hình cổng và cổng đã bind

| Giá trị | Ý nghĩa |
|---|---|
| `server.port` | Cấu hình cổng nghiệp vụ |
| `management.server.port` | Cấu hình cổng quản trị |
| `local.server.port` | Cổng nghiệp vụ được cấp thực tế |
| `local.management.port` | Cổng quản trị được cấp thực tế |

Nếu cấu hình port là 0, không thể tạo URL gọi localhost:0. Số 0 yêu cầu server chọn cổng trống, không phải cổng mà client sử dụng.

Hai annotation tương ứng:

```java
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.boot.test.web.server.LocalServerPort;
```

`@LocalServerPort` inject cổng HTTP ứng dụng. `@LocalManagementPort` inject cổng HTTP quản trị. Chúng là tiện ích trên các thuộc tính local tương ứng, không phải lệnh mở thêm server. Xem [LocalServerPort API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/server/LocalServerPort.html) và [LocalManagementPort API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/server/LocalManagementPort.html).

Không dùng annotation để đoán cấu hình mong muốn. Trước hết phải thực sự khởi động management server trong test.

## 2. Vì sao dùng cổng ngẫu nhiên?

Hard-code 8080 và 8081 có thể làm test hỏng khi:

- Máy phát triển đã chạy một ứng dụng khác.
- Hai test suite chạy song song.
- Nhiều job CI dùng chung host.
- Một tiến trình cũ chưa giải phóng cổng.

Cổng ngẫu nhiên tránh phần lớn xung đột kiểu này. Test không cần biết trước số cổng; nó cần biết chính xác cổng đã cấp cho context của mình.

Cấu hình thường dùng:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "management.server.port=0")
```

RANDOM_PORT đặt server.port=0 cho server ứng dụng. management.server.port=0 yêu cầu một management server trên cổng ngẫu nhiên riêng. Không suy rằng hai giá trị cấu hình đều bằng 0 nghĩa là hai server phải dùng chung cổng.

Boot xử lý 0 theo trường hợp cấp cổng động; logic có thể đối chiếu tại [ManagementPortType](https://raw.githubusercontent.com/spring-projects/spring-boot/3.5.x/spring-boot-project/spring-boot-actuator-autoconfigure/src/main/java/org/springframework/boot/actuate/autoconfigure/web/server/ManagementPortType.java).

## 3. Chọn đúng web environment

| Chế độ | Có server HTTP thật không? | Phù hợp với bài này? |
|---|---|---|
| MOCK | Không mở embedded server | Không chứng minh cổng quản trị |
| RANDOM_PORT | Có, dùng cổng động | Có |
| DEFINED_PORT | Có, theo cổng cấu hình | Có nhưng dễ xung đột |
| NONE | Không có web environment | Không |

MockMvc hữu ích để kiểm tra request mapping và security trong một mock web context. Nó không chứng minh hai listener thật đang bind hai cổng khác nhau.

Để kiểm tra giới hạn cổng, dùng RANDOM_PORT và HTTP client thực. Các chế độ được mô tả trong [SpringBootTest.WebEnvironment](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/context/SpringBootTest.WebEnvironment.html).

## 4. Dependency cho ví dụ

Trong dự án dùng dependency management của Spring Boot:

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

Nếu dự án đã có các dependency tương ứng thì không thêm lại. Ví dụ tối thiểu không có Spring Security để tập trung vào phân cổng. Trong dự án có security, cần giữ chính sách thật và gửi danh tính hợp lệ; không bỏ filter chỉ để có 200.

Test sử dụng TestRestTemplate và Jackson JsonNode để kiểm tra JSON theo trường, không so sánh toàn bộ response dưới dạng chuỗi.

## 5. Integration test tự chứa

Ví dụ dưới đây khai báo một ứng dụng tối thiểu ngay trong test:

- API nghiệp vụ /api/ping.
- Một HealthIndicator luôn UP dành cho test.
- Health được expose trên management server.
- Base path quản trị là /manage.
- Hai listener dùng loopback và cổng động.

Đặt lớp này trong nguồn test của dự án:

```java
package com.example.operations;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.fasterxml.jackson.databind.JsonNode;
import java.net.URI;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalManagementPort;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootTest(
        classes = SplitManagementPortTest.TestApplication.class,
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = {
                "server.address=127.0.0.1",
                "server.servlet.context-path=",
                "management.server.port=0",
                "management.server.address=127.0.0.1",
                "management.server.base-path=",
                "management.endpoints.web.base-path=/manage",
                "management.endpoints.web.exposure.include=health",
                "management.health.defaults.enabled=false"
        })
class SplitManagementPortTest {

    @LocalServerPort
    private int applicationPort;

    @LocalManagementPort
    private int managementPort;

    private final TestRestTemplate client = new TestRestTemplate();

    @Test
    void allocatesTwoDifferentRuntimePorts() {
        assertAll(
                () -> assertTrue(applicationPort > 0),
                () -> assertTrue(managementPort > 0),
                () -> assertNotEquals(applicationPort, managementPort)
        );
    }

    @Test
    void servesBusinessApiOnApplicationPort() {
        ResponseEntity<JsonNode> response = client.getForEntity(
                uri(applicationPort, "/api/ping"),
                JsonNode.class);

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertNotNull(response.getBody());
        assertEquals("pong",
                response.getBody().path("message").asText());
    }

    @Test
    void servesHealthOnManagementPort() {
        ResponseEntity<JsonNode> response = client.getForEntity(
                uri(managementPort, "/manage/health"),
                JsonNode.class);

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertNotNull(response.getBody());
        assertEquals("UP",
                response.getBody().path("status").asText());
    }

    @Test
    void doesNotServeManagementHealthOnApplicationPort() {
        ResponseEntity<String> response = client.getForEntity(
                uri(applicationPort, "/manage/health"),
                String.class);

        assertEquals(HttpStatus.NOT_FOUND, response.getStatusCode());
    }

    @Test
    void doesNotExposeEnvOnManagementPort() {
        ResponseEntity<String> response = client.getForEntity(
                uri(managementPort, "/manage/env"),
                String.class);

        assertEquals(HttpStatus.NOT_FOUND, response.getStatusCode());
    }

    private static URI uri(int port, String path) {
        return URI.create("http://127.0.0.1:" + port + path);
    }

    @Configuration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    @Import(PingController.class)
    static class TestApplication {

        @Bean
        HealthIndicator sampleHealthIndicator() {
            return () -> Health.up().build();
        }
    }

    @RestController
    static class PingController {

        @GetMapping("/api/ping")
        Map<String, String> ping() {
            return Map.of("message", "pong");
        }
    }
}
```

### Các lựa chọn có chủ đích

Test chỉ rõ classes để không vô tình tìm một main configuration khác trong repository. Configuration tối thiểu không component scan toàn bộ ứng dụng nghiệp vụ.

management.health.defaults.enabled=false loại các health indicator tự cấu hình không cần cho bài kiểm tra phân cổng. Indicator sample là nguồn trạng thái kiểm soát được. Đây không phải test đánh giá sức khỏe dependency sản xuất.

TestRestTemplate ở ví dụ được tạo trực tiếp và mọi request dùng URI tuyệt đối. Nó không dựa vào một root URI ngầm định trỏ tới cổng nghiệp vụ.

Các assertion 404 áp dụng cho fixture không có security và không có mapping tùy biến trùng đường dẫn. Với ứng dụng thật, phải điều chỉnh theo hợp đồng bảo mật và routing của dự án.

## 6. Đọc đúng bằng chứng mà từng test cung cấp

| Test | Điều được chứng minh |
|---|---|
| allocatesTwoDifferentRuntimePorts | Hai runtime port hợp lệ và khác nhau |
| servesBusinessApiOnApplicationPort | API nghiệp vụ thực sự gọi được qua cổng ứng dụng |
| servesHealthOnManagementPort | Đúng cổng, base path và endpoint trả health mong đợi |
| doesNotServeManagementHealthOnApplicationPort | Đường health quản trị không bị công bố nhầm trên cổng nghiệp vụ trong fixture |
| doesNotExposeEnvOnManagementPort | Cổng quản trị riêng vẫn tôn trọng exposure đã chọn |

Chỉ assert managementPort > 0 chưa đủ: có listener không chứng minh đúng endpoint hoạt động.

Chỉ assert health trả 200 cũng chưa đủ: request có thể đang gọi cùng cổng ứng dụng nếu URL được dựng sai.

Kết hợp kiểm tra port và request hai phía giúp phát hiện nhiều lỗi cấu hình thực tế hơn.

## 7. Tránh bẫy URL tương đối

Với TestRestTemplate do Spring Boot inject tự động, request tương đối thường hướng tới server ứng dụng của test:

```java
client.getForEntity("/manage/health", String.class);
```

Không giả định vì path có /manage nên client tự chọn managementPort. Path và port là hai thành phần độc lập.

Khi gọi management server, cách rõ ràng:

```java
URI healthUri = URI.create(
        "http://127.0.0.1:" + managementPort + "/manage/health");

ResponseEntity<String> response =
        client.getForEntity(healthUri, String.class);
```

Nếu muốn dùng một client riêng có base URL quản trị, chỉ tạo nó sau khi port đã được inject. Không khởi tạo field base URL bằng managementPort ngay khi đối tượng test vừa được tạo vì lúc đó field int có thể còn là 0.

TestRestTemplate trả ResponseEntity cho lỗi 4xx/5xx thay vì mặc định ném exception, nên phù hợp để kiểm tra các đường không được expose. Xem [TestRestTemplate API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/web/client/TestRestTemplate.html).

## 8. Không lấy cổng runtime quá sớm

Thông tin local.management.port chỉ có ý nghĩa sau khi server được khởi động và thông báo cổng đã bind.

Những nơi không nên dựa vào nó:

- Static initializer.
- Giá trị field tính trước lúc injection.
- Bean sản xuất cần được tạo trước khi management server khởi động.
- Một constructor/helper chạy ngoài lifecycle của test mà chưa được cấp port.
- Một tệp cấu hình mong biết trước số cổng ngẫu nhiên.

Với test instance thông thường, dùng field @LocalManagementPort rồi đọc trong @Test hoặc một bước chuẩn bị sau injection như @BeforeEach.

Không giải quyết cổng bằng cách mở một ServerSocket để tìm cổng trống, đóng nó rồi hard-code số vừa tìm. Khoảng giữa hai thao tác có thể bị tiến trình khác chiếm. Để server tự bind cổng 0 rồi đọc cổng thực tế.

## 9. Cổng đúng nhưng đường dẫn vẫn có thể sai

URL quản trị gồm nhiều phần:

```text
scheme + host + managementPort
       + management server base path
       + actuator web base path
       + endpoint mapping
```

Ví dụ:

```yaml
management:
  server:
    port: 0
    base-path: /ops
  endpoints:
    web:
      base-path: /manage
```

Khi không có mapping đặc biệt khác:

```text
http://127.0.0.1:<managementPort>/ops/manage/health
```

Không chỉ thay port rồi giữ path cũ nếu cấu hình đã đổi.

Khi management server tách riêng, cách ghép path dựa trên management.server.base-path thay vì tự nối servlet context path của API. Nếu Actuator dùng chung cổng, quy tắc context path khác. Xem [Spring Boot: Management endpoint paths](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

Nếu dùng HTTPS, URI phải dùng https và client phải tin chứng chỉ của fixture. Annotation cung cấp số cổng, không tự cấu hình TLS, hostname hoặc authentication cho client.

## 10. Kiểm tra ứng dụng thật sau fixture tối thiểu

Fixture trên dạy cơ chế phân cổng. Với dự án thực, thêm test dùng main configuration của ứng dụng:

```java
@SpringBootTest(
        classes = OrdersApplication.class,
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "management.server.port=0")
```

OrdersApplication là lớp thật của dự án, không phải lớp được bài học cung cấp.

Trong test này:

- Dùng profile kiểm thử có dependency kiểm soát được.
- Giữ base path và security theo mục tiêu cần bảo vệ.
- Inject runtime port.
- Gửi danh tính đúng quyền khi endpoint yêu cầu.
- Kiểm tra các đường không được cấp quyền bằng danh tính khác.
- Không vô hiệu hóa mọi health indicator nếu mục tiêu là kiểm tra health group thật.

Không thay toàn bộ cấu hình bằng fixture rồi gọi đó là bằng chứng production security đúng. Ngược lại, không để test phân cổng cơ bản phụ thuộc một dịch vụ bên ngoài không ổn định khi điều đó không liên quan tới mục tiêu.

## 11. Cổng quản trị riêng không thay thế security test

Một endpoint ở cổng riêng vẫn có thể truy cập từ mạng ngoài nếu bind address và firewall cho phép. Test cục bộ chỉ xác nhận hành vi trong môi trường của test.

Để kiểm tra security, lập một ma trận riêng:

| Danh tính | Health công khai | Endpoint quản trị được bảo vệ |
|---|---|---|
| Vô danh | Theo chính sách | Bị từ chối theo chính sách |
| Người đọc | Theo chính sách | Chỉ đọc những phần được cấp |
| Người có quyền quản trị | Theo chính sách | Thao tác trong phạm vi được cấp |

Tất cả request trong ma trận vẫn phải dùng managementPort khi endpoint ở đó. Nếu một test trả 401 vì gọi đúng cổng nhưng chưa có credential, sửa danh tính theo mục tiêu test; không đổi expected thành 404 cho qua.

Tương tự, 404 ở cổng nghiệp vụ không chứng minh mạng sản xuất đã chặn cổng quản trị. Cần kiểm chứng thêm listener, route, firewall hoặc network policy tại môi trường triển khai.

## 12. Trường hợp không có management server riêng

Các cấu hình cần phân biệt:

| Cấu hình | Hành vi cần kiểm tra |
|---|---|
| Không cấu hình management.server.port | Actuator thường dùng chung cổng ứng dụng |
| Cổng quản trị riêng dương | Management listener riêng |
| management.server.port=0 | Management listener chọn cổng động |
| management.server.port=-1 | HTTP management bị tắt |
| Không expose endpoint | Listener có thể có nhưng URL endpoint không khả dụng |

Không viết assertion applicationPort != managementPort cho một test cố ý dùng chung cổng. Không yêu cầu inject một cổng quản trị hợp lệ khi mục tiêu là tắt HTTP management.

Trong test phủ cấu hình, dùng những context khác nhau cho các mô hình khác nhau. Không thay thuộc tính port giữa các method rồi kỳ vọng server đã khởi động tự chuyển cổng.

## 13. Context cache, chạy song song và cleanup

Spring Test có thể tái sử dụng context khi cấu hình tương thích. Vì vậy:

- Không yêu cầu mỗi test method phải có port mới.
- Không phụ thuộc số port cụ thể.
- Không gọi shutdown endpoint trong suite chỉ để cleanup listener.
- Không thêm DirtiesContext vào mọi method nếu test chỉ GET và không làm thay đổi trạng thái.
- Để lifecycle của test framework đóng context theo cơ chế quản lý của nó.

Random port giảm xung đột listener, nhưng không loại xung đột database, file, queue hoặc shared state. Nếu integration test gọi API có ghi dữ liệu, cần cơ chế cleanup riêng.

HTTP client và server chạy trên các luồng khác nhau. Transaction trên test method không tự bảo đảm rollback những transaction được server mở khi nhận request. Đây là giới hạn quan trọng của test dùng server thật. Xem [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

## 14. Chẩn đoán khi test thất bại

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không resolve local.management.port | Có server thật không, có Actuator không, management bị tắt không? |
| managementPort bằng 0 trong helper | Helper có chạy trước injection không? |
| Cả hai port giống nhau | Cấu hình có thật sự tách server không? |
| Connection refused | Sai port, address, scheme hoặc context chưa sẵn sàng |
| Health trả 404 | Path, exposure, access hoặc đang gọi cổng nghiệp vụ |
| Health trả 503 | Health thật đang DOWN; không nhất thiết sai cổng |
| Trả 401/403 | Security hoặc credential |
| Test cổng cố định lỗi ngẫu nhiên | Xung đột listener; dùng cổng động |
| API vẫn chạy nhưng health management lỗi | Hai listener có thể gặp vấn đề riêng |
| JSON body null/khác mong đợi | Đọc status, Content-Type và body thô trước |
| Chạy riêng pass, chạy suite fail | Context selection, state dùng chung hoặc tài nguyên bên ngoài |

Không kết luận “Actuator không chạy” chỉ vì một request sai port trả 404.

Khi chẩn đoán, ghi URL thực tế và status, nhưng không ghi Authorization hoặc secret vào output test.

## 15. Chạy bài thử và phạm vi kết luận

Ví dụ dùng Maven wrapper trên Windows:

```powershell
.\mvnw.cmd "-Dtest=SplitManagementPortTest" test
```

Đây là hướng dẫn chạy trong dự án đã thêm mã ví dụ, không phải báo cáo rằng bài học đã thực thi test.

Sau khi pass, kết luận hợp lý là: trong context và cấu hình đã chọn, hai server được cấp cổng khác nhau, API và endpoint health hoạt động ở các URL được kiểm tra, và các đường âm đáp ứng hợp đồng fixture.

Chưa thể kết luận về certificate sản xuất, ingress, quyền người dùng thật hoặc mọi endpoint khác. Mỗi kết luận phải gắn với điều kiện đã test.

## 16. Bài thực hành

1. Chạy fixture và ghi hai số port thực tế.
2. Chạy lại, xác nhận test không cần giữ nguyên số port.
3. Cố ý dựng health URI bằng applicationPort, quan sát test phát hiện lỗi.
4. Đổi actuator base path từ /manage sang /operations, cập nhật URL đúng.
5. Thêm management server base path /ops, kiểm tra cách ghép path.
6. Chỉ expose health, xác nhận env không được cung cấp.
7. Viết một test khác dùng main configuration của dự án và credential phù hợp.
8. Liệt kê những kiểm tra còn phải thực hiện ở môi trường triển khai.

Cần giải thích được:

- Vì sao không gọi localhost:0?
- Vì sao @LocalServerPort không thay thế @LocalManagementPort khi tách cổng?
- Vì sao MOCK không chứng minh hai listener?
- Vì sao request URL tương đối có thể gọi nhầm cổng?
- Vì sao 503 khác 404 trong chẩn đoán health?
- Vì sao random port không giải quyết mọi xung đột tài nguyên?
- Vì sao context cache có thể giữ cùng số port qua nhiều method?

@LocalManagementPort giúp test dùng đúng cổng đã được quản trị server cấp. Kết hợp nó với URL tường minh, server thật và những assertion hai phía sẽ bảo vệ cấu hình phân cổng của Spring Boot Actuator một cách rõ ràng.
