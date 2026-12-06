# Kiểm tra ma trận bật, công bố và bảo mật endpoint

Một endpoint Actuator có thể không gọi được vì bị tắt, không được công bố, thiếu quyền hoặc request không đáp ứng CSRF. Những nguyên nhân này thuộc các lớp khác nhau. Chỉ kiểm tra “URL trả 200” hoặc “URL trả 403” chưa đủ chứng minh chính sách quản trị đúng.

Trong chương **Kiểm thử Actuator**, bài học này xây dựng ma trận kiểm tra các lớp đó độc lập, sau đó kết hợp chúng. Ví dụ dùng Spring Boot 3.5, Spring Security 6.5, Spring MVC và JUnit Jupiter. Các request ghi được thử trên một endpoint fixture an toàn, không gọi shutdown hoặc thay cấu hình một ứng dụng đang vận hành.

## 1. Ba lớp chính và một điều kiện của request

| Lớp | Câu hỏi | Ví dụ cấu hình |
|---|---|---|
| Access/enablement | Endpoint và operation có được cho phép không? | management.endpoint.info.access |
| Exposure | Công bố trên HTTP/JMX nào? | management.endpoints.web.exposure.include |
| Security | Danh tính này có quyền gọi không? | SecurityFilterChain |
| Điều kiện request | Method, body, CSRF có hợp lệ không? | POST với token hợp lệ |

Ở Boot 3.5, access gồm none, read-only và unrestricted. Exposure là một lựa chọn khác: endpoint được cho phép chưa có nghĩa nó đã được công bố qua HTTP.

Unrestricted của Actuator nói về operation được phép tồn tại, không phải yêu cầu cho người vô danh truy cập. Security tiếp tục quyết định danh tính nào được gọi.

Global max-permitted có thể giới hạn access dù cấu hình riêng của endpoint cho phép rộng hơn. Exclude có ưu tiên hơn include ở exposure. Xem [Actuator: access và exposure](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Với dòng Boot cũ dùng management.endpoint.<id>.enabled, thay trục access bằng cơ chế phiên bản đó hỗ trợ. Không dùng một thuộc tính của Boot mới rồi kết luận phiên bản cũ đã được kiểm tra.

## 2. Viết ma trận mong đợi trước mã test

Giả sử một endpoint có cả đọc và ghi, chính sách HTTP là:

- OPS_READ hoặc OPS_WRITE được đọc.
- Chỉ OPS_WRITE được ghi.
- Ghi phải có CSRF hợp lệ trong fixture.
- Vô danh không được đọc.
- Chỉ endpoint đã chọn mới được công bố.

Ma trận tối thiểu:

| Access | Exposure HTTP | Request | Danh tính | CSRF | Kết quả mong đợi trong fixture |
|---|---|---|---|---|---|
| unrestricted | Có | GET | OPS_READ | Không áp dụng | 200 |
| unrestricted | Có | GET | Vô danh | Không áp dụng | 401 |
| unrestricted | Có | GET | USER | Không áp dụng | 403 |
| unrestricted | Có | POST | OPS_READ | Hợp lệ | 403 |
| unrestricted | Có | POST | OPS_WRITE | Thiếu | 403 |
| unrestricted | Có | POST | OPS_WRITE | Hợp lệ | 200 |
| none | Có trong include | GET | OPS_WRITE | Không áp dụng | 404 |
| unrestricted | Không | GET | OPS_WRITE | Không áp dụng | 404 |
| unrestricted | Vừa include vừa exclude | GET | OPS_WRITE | Không áp dụng | 404 |
| read-only | Có | GET | OPS_READ | Không áp dụng | 200 |
| read-only | Có | POST | OPS_WRITE | Hợp lệ | 405 trong fixture này |
| unrestricted nhưng max-permitted=read-only | Có | POST | OPS_WRITE | Hợp lệ | Write không khả dụng |

Các mã trên gắn với fixture và security chain của bài. Một ứng dụng khác có thể trả redirect đăng nhập, dùng entry point khác hoặc che tài nguyên bằng 404. Không coi bảng là quy tắc HTTP cố định của mọi hệ thống.

Đặc biệt, muốn kiểm tra endpoint bị ẩn thì dùng danh tính được security cho đi qua URL. Một request vô danh bị chặn trước routing không cho biết mapping có tồn tại hay không.

## 3. Phân biệt nguyên nhân từ mã lỗi

| Kết quả | Điều có thể xảy ra |
|---|---|
| 200 | Request được xử lý, nhưng còn phải kiểm tra body và tác động |
| 401 | Chưa có authentication phù hợp theo entry point |
| 403 | Thiếu quyền, CSRF hoặc policy khác |
| 404 | Không có mapping khả dụng, sai path/cổng hoặc chính sách che giấu |
| 405 | Có tài nguyên/đường liên quan nhưng method không được hỗ trợ |
| 302 | Cơ chế đăng nhập hoặc proxy chuyển hướng |
| 503 | Health phản ánh trạng thái không tốt, không nhất thiết thiếu quyền |

Không viết assertion “khác 200 là pass” cho mọi case từ chối. Khi path bị gõ sai, một test security kiểu đó vẫn pass dù endpoint thật đang mở sai quyền.

Mỗi case âm nên đi cùng một case dương dùng cùng URL để chứng minh đang kiểm tra đúng tài nguyên.

## 4. Chọn lớp kiểm thử

Bài dùng SpringBootTest với mock web environment và AutoConfigureMockMvc để nạp Actuator, cấu hình exposure và security filter thật trong context. Không mở cổng TCP.

Phù hợp để kiểm tra:

- Operation được discover.
- Exposure tạo mapping đúng.
- Security chain cho hoặc từ chối request.
- CSRF có hiệu lực.
- JSON response cơ bản.

Chưa chứng minh:

- Management listener riêng bind đúng cổng.
- TLS, firewall, ingress hoặc route của môi trường.
- Tài khoản/token được hệ thống identity thật xác thực.
- Artifact triển khai có cùng cấu hình.

Khi cần kiểm tra cổng quản trị riêng, dùng server thật với RANDOM_PORT và LocalManagementPort. MockMvc không thay thế kiểm tra listener.

AutoConfigureMockMvc mặc định thêm filter từ application context. Không đặt addFilters=false trong một test muốn chứng minh bảo mật. Xem [AutoConfigureMockMvc API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/test/autoconfigure/web/servlet/AutoConfigureMockMvc.html).

## 5. Dependency

Trong dự án dùng dependency management của Boot:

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
    <artifactId>spring-boot-starter-security</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.security</groupId>
    <artifactId>spring-security-test</artifactId>
    <scope>test</scope>
</dependency>
```

Ví dụ là fixture độc lập. Khi đưa vào dự án thật, không thêm trùng dependency hoặc thay chính sách sản xuất bằng fixture rồi coi đó là kiểm thử cấu hình thật.

## 6. Fixture có read và write an toàn

Tệp MatrixTestApplication.java trong nguồn test:

```java
package com.example.operations;

import static org.springframework.security.config.Customizer.withDefaults;

import java.util.Map;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.WriteOperation;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
@EnableAutoConfiguration
class MatrixTestApplication {

    @Bean
    OpsDemoEndpoint opsDemoEndpoint() {
        return new OpsDemoEndpoint();
    }

    @Bean
    SecurityFilterChain matrixSecurity(HttpSecurity http) throws Exception {
        http.authorizeHttpRequests(requests -> requests
                .requestMatchers(HttpMethod.GET, "/actuator/opsdemo")
                    .hasAnyRole("OPS_READ", "OPS_WRITE")
                .requestMatchers(HttpMethod.POST, "/actuator/opsdemo")
                    .hasRole("OPS_WRITE")
                .anyRequest().denyAll());
        http.httpBasic(withDefaults());
        return http.build();
    }

    @Endpoint(id = "opsdemo")
    static class OpsDemoEndpoint {

        @ReadOperation
        public Map<String, Object> read() {
            return Map.of("state", "ready");
        }

        @WriteOperation
        public Map<String, Object> write() {
            return Map.of("accepted", true);
        }
    }
}
```

Write operation chỉ trả acknowledgement, không dừng ứng dụng hoặc sửa tài nguyên. Mục tiêu là kiểm tra mapping và quyền của một write operation.

Security chain dùng đường dẫn cố định để làm rõ bài thử: một người có quyền vẫn được đi qua security tới URL ngay cả khi operation không được discover, nhờ đó có thể kiểm tra lớp access/exposure phía sau.

Đây là fixture, không phải security chain mẫu cho toàn bộ sản phẩm vì anyRequest().denyAll() chặn mọi đường còn lại. Ứng dụng thật cần policy cho cả API nghiệp vụ và các endpoint khác.

CSRF vẫn bật. Không cần tắt nó để kiểm tra write operation.

## 7. Kiểm tra role và CSRF khi endpoint đã khả dụng

Tệp EndpointSecurityMatrixTest.java:

```java
package com.example.operations;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoints.web.exposure.include=opsdemo",
                "management.endpoint.opsdemo.access=unrestricted"
        })
@AutoConfigureMockMvc
class EndpointSecurityMatrixTest {

    @Autowired
    MockMvc mvc;

    @Test
    void anonymousCannotRead() throws Exception {
        mvc.perform(get("/actuator/opsdemo"))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void ordinaryUserCannotRead() throws Exception {
        mvc.perform(get("/actuator/opsdemo")
                        .with(user("member").roles("USER")))
                .andExpect(status().isForbidden());
    }

    @Test
    void readerCanRead() throws Exception {
        mvc.perform(get("/actuator/opsdemo")
                        .with(user("reader").roles("OPS_READ")))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.state").value("ready"));
    }

    @Test
    void readerCannotWriteEvenWithValidCsrf() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("reader").roles("OPS_READ"))
                        .with(csrf()))
                .andExpect(status().isForbidden());
    }

    @Test
    void writerCannotWriteWithoutCsrf() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE")))
                .andExpect(status().isForbidden());
    }

    @Test
    void writerCannotWriteWithInvalidCsrf() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE"))
                        .with(csrf().useInvalidToken()))
                .andExpect(status().isForbidden());
    }

    @Test
    void writerCanWriteWithValidCsrf() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE"))
                        .with(csrf()))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.accepted").value(true));
    }
}
```

### Tách role và CSRF để không có pass giả

Case reader không được ghi **có CSRF hợp lệ**, nên không thể pass chỉ vì thiếu token. Case writer thiếu CSRF dùng đúng role, nên kiểm tra được lớp CSRF.

Nếu mọi POST đều thiếu token, các test “reader bị từ chối” có thể xanh ngay cả khi authorization vô tình cho reader quyền ghi.

user(...) tạo principal giả cho MockMvc; nó không xác minh password hay JWT thật. Cơ chế này kiểm tra authorization sau khi đã có danh tính. Xem [Spring Security: MockMvc users](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/authentication.html).

csrf() cung cấp token hợp lệ cho bài thử; useInvalidToken tạo case âm tương ứng. Xem [Spring Security: Testing with CSRF](https://docs.spring.io/spring-security/reference/6.5/servlet/test/mockmvc/csrf.html).

## 8. Kiểm tra endpoint bị ẩn bằng danh tính có quyền

Các biến thể access/exposure cần context có cấu hình khác nhau. Không đổi Environment trong một test method rồi kỳ vọng mappings đã được xây dựng tự thay đổi.

Có thể dùng một lớp test cơ sở chỉ chứa hợp đồng “người có quyền vẫn không tìm thấy endpoint”, rồi tạo các lớp cấu hình riêng.

Tệp EndpointAvailabilityMatrixTest.java có thể chứa những lớp package-private dưới đây:

```java
package com.example.operations;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

abstract class MissingOpsEndpointContract {

    @Autowired
    MockMvc mvc;

    @Test
    void authorizedReaderStillCannotFindEndpoint() throws Exception {
        mvc.perform(get("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE")))
                .andExpect(status().isNotFound());
    }
}

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoint.opsdemo.access=none",
                "management.endpoints.web.exposure.include=opsdemo"
        })
@AutoConfigureMockMvc
class EndpointAccessNoneTest extends MissingOpsEndpointContract {
}

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoint.opsdemo.access=unrestricted",
                "management.endpoints.web.exposure.include=health"
        })
@AutoConfigureMockMvc
class EndpointNotExposedTest extends MissingOpsEndpointContract {
}

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoint.opsdemo.access=unrestricted",
                "management.endpoints.web.exposure.include=opsdemo",
                "management.endpoints.web.exposure.exclude=opsdemo"
        })
@AutoConfigureMockMvc
class EndpointExcludedTest extends MissingOpsEndpointContract {
}
```

Cùng assertion HTTP nhưng ba nguyên nhân cấu hình khác nhau. Tên lớp và properties làm bằng chứng rõ ràng.

Vì fixture tự tạo bean bằng @Bean, không dùng việc bean tồn tại hoặc không tồn tại làm assertion thay cho HTTP availability. Cách một endpoint bean được tạo còn phụ thuộc auto-configuration và điều kiện của chính bean đó.

Khi test endpoint của ứng dụng thật, có thể bổ sung kiểm tra điều kiện bean nếu đó là hợp đồng cần bảo vệ. Không suy từ một bean custom được tạo vô điều kiện sang mọi endpoint auto-configured.

## 9. Kiểm tra read-only thực sự loại write operation

Tệp EndpointReadOnlyTest.java:

```java
package com.example.operations;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(
        classes = MatrixTestApplication.class,
        properties = {
                "management.endpoints.web.base-path=/actuator",
                "management.endpoints.web.exposure.include=opsdemo",
                "management.endpoint.opsdemo.access=read-only"
        })
@AutoConfigureMockMvc
class EndpointReadOnlyTest {

    @Autowired
    MockMvc mvc;

    @Test
    void readOperationRemainsAvailable() throws Exception {
        mvc.perform(get("/actuator/opsdemo")
                        .with(user("reader").roles("OPS_READ")))
                .andExpect(status().isOk());
    }

    @Test
    void writeOperationIsUnavailableForAuthorizedWriter() throws Exception {
        mvc.perform(post("/actuator/opsdemo")
                        .with(user("writer").roles("OPS_WRITE"))
                        .with(csrf()))
                .andExpect(status().isMethodNotAllowed());
    }
}
```

Case ghi cung cấp đúng role và CSRF để loại hai nguyên nhân từ chối khác. Trong fixture này, cùng URL có GET mapping nhưng không có POST operation, nên kỳ vọng 405.

Để kiểm tra ưu tiên global access cap, tạo một lớp riêng giữ hai method trên nhưng dùng:

```properties
management.endpoint.opsdemo.access=unrestricted
management.endpoints.access.max-permitted=read-only
management.endpoints.web.exposure.include=opsdemo
```

Không chỉ kiểm tra GET vẫn 200 rồi kết luận max-permitted đã chặn write. Phải gửi một POST hợp lệ theo security và xác nhận write không khả dụng.

## 10. Khi cần kiểm tra authentication thật

Mock principal không kiểm tra:

- Password encoder và tài khoản có thật.
- Token đã hết hạn.
- Chữ ký, issuer hoặc audience của JWT.
- Chuyển claim thành authority.
- mTLS hoặc cơ chế xác thực ở gateway.

Giữ test MockMvc role để kiểm tra policy nhanh, sau đó thêm số case vừa đủ cho authentication thật của hệ thống. Ví dụ dùng credential hợp lệ/không hợp lệ với HTTP client trong test server thật, hoặc kiểm tra resource server theo cơ chế test phù hợp.

Một response 401 vì token sai không thay thế case 403 của một danh tính hợp lệ nhưng thiếu quyền.

Nếu hệ thống dùng OAuth2 scope, dùng authorities tương ứng với policy thật. roles("OPS_READ") tạo authority ROLE_OPS_READ; nó không tương đương mọi authority có chuỗi OPS_READ.

## 11. Nội dung response cũng là một trục

“Có quyền gọi” và “được xem details nào” có thể khác nhau. Với health hoặc endpoint cấu hình, cần kiểm tra body theo từng danh tính:

| Case | Điều cần kiểm tra |
|---|---|
| Health công khai | Status được phép xem, không có details nhạy cảm |
| Health người đọc có quyền | Details đúng chính sách và schema |
| Info | Chỉ metadata được cho phép công bố |
| Env/configprops | Sanitization và show-values đúng cấu hình |
| Write endpoint | Kết quả và tác động đúng, không chỉ status |

Không dùng một assertion status=200 làm bằng chứng về sanitization.

Khi operation thật thay đổi trạng thái, kiểm tra request bị từ chối không gây thay đổi và request hợp lệ chỉ tác động đúng đối tượng. Fixture stateless của bài không thay thế kiểm tra tác động của loggers, caches hoặc endpoint custom có ghi dữ liệu.

## 12. Bao phủ kênh và cổng phù hợp

Exposure web và exposure JMX là hai lựa chọn khác nhau. Không expose qua HTTP chưa chứng minh endpoint cũng không hiện diện trên JMX.

Nếu JMX thuộc phạm vi triển khai, bổ sung case cho kênh đó và cơ chế quyền tương ứng. Không chạy một ma trận HTTP rồi gọi là đã kiểm tra mọi kênh quản trị.

Tương tự, management port riêng tạo thêm trục:

- Đúng endpoint gọi được trên cổng quản trị.
- Không bị công bố nhầm trên cổng nghiệp vụ nếu chính sách yêu cầu.
- Danh tính và TLS đúng trên đường quản trị.
- Probe health bổ sung trên cổng nghiệp vụ, nếu có, được kiểm tra theo cấu hình riêng.

Dùng server thật và @LocalManagementPort cho bằng chứng phân cổng. Các test MockMvc ở bài này tập trung vào một mock web context dùng chung đường dẫn.

## 13. Dùng cấu hình gần môi trường thật nhưng vẫn kiểm soát được

Một suite hữu ích thường có:

1. Fixture nhỏ để chứng minh cơ chế và bảo vệ rule cụ thể.
2. Test dùng configuration thật của ứng dụng.
3. Kiểm chứng deployment cho cổng, TLS, proxy và policy mạng.

Khi kiểm tra ứng dụng thật:

- Chỉ rõ profile và properties có hiệu lực.
- Không mở include=* trong test nếu mục tiêu là kiểm tra exposure sản xuất.
- Không thay security chain thật bằng permitAll.
- Không dùng addFilters=false.
- Không mock contributor theo cách làm mất điều kiện auto-configuration cần kiểm tra.
- Giữ dependency bên ngoài ở trạng thái kiểm soát được để lỗi mạng không che mục tiêu.

Spring Boot tạo context từ cấu hình của SpringBootTest và có cơ chế cache context. Những properties khác nhau có thể dẫn tới context khác nhau; không cần khởi động lại cho mọi tổ hợp role khi mapping không đổi. Xem [Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html).

## 14. Giảm số test mà vẫn giữ bằng chứng

Không nhất thiết chạy tích Descartes của mọi access, mọi endpoint, mọi role và mọi body. Chọn các case phân biệt nguyên nhân:

- Một case dương cho từng operation.
- Một case âm cho từng ranh giới quyền.
- Một case access none.
- Một case không exposure.
- Một case exclude ưu tiên include.
- Một case read-only.
- Một case max-permitted nếu ứng dụng sử dụng cap.
- Case CSRF thiếu/sai khi policy dùng CSRF.
- Case nội dung công bố theo danh tính.

Những endpoint đặc biệt như shutdown, heapdump hoặc startup drain có hậu quả riêng và có thể cần kiểm thử riêng trong môi trường phù hợp. Không gửi request có tác động chỉ để lấp một ô của ma trận chung trên ứng dụng dùng chung.

Đặt tên test mô tả chính sách bị vi phạm sẽ hữu ích hơn một test parameterized lớn chỉ báo “case 17 failed” mà không giải thích trục nào sai.

## 15. Những cách tạo pass giả

| Cách làm | Vì sao không đủ |
|---|---|
| Chỉ test vô danh bị 401 | Security có thể chặn cả route không tồn tại |
| Chỉ test admin 200 | Không bảo vệ quyền của user khác |
| POST nào cũng thiếu CSRF | Không kiểm tra được authorization thật |
| Đặt addFilters=false | Loại lớp cần kiểm thử |
| Đổi expected thành bất kỳ 4xx | Che sai path hoặc sai cấu hình |
| Include mọi endpoint trong test | Không kiểm tra exposure thật |
| Dùng MockMvc standalone chỉ với controller | Có thể bỏ Actuator discovery/auto-configuration |
| Đổi properties sau khi context đã refresh | Không tái tạo mappings theo cách mong muốn |
| Chỉ xem bean có trong context | Không chứng minh endpoint được expose |
| Chỉ kiểm tra status | Có thể bỏ sót details hoặc tác động sai |
| MockUser rồi kết luận JWT hợp lệ | Không kiểm tra authentication thật |

Khi test fail, xác định request bị xử lý ở lớp nào trước khi thay assertion.

## 16. Chạy suite và chẩn đoán

Trong dự án đã thêm fixture, có thể chạy Maven wrapper trên Windows:

```powershell
.\mvnw.cmd "-Dtest=EndpointSecurityMatrixTest,EndpointAccessNoneTest,EndpointNotExposedTest,EndpointExcludedTest,EndpointReadOnlyTest" test
```

Đây là hướng dẫn chạy mã ví dụ, không phải tuyên bố bài học đã thực thi suite.

Khi có lỗi:

1. Xem lớp test và properties của case.
2. Kiểm tra URL/method có giống case dương không.
3. Xem principal và authority được tạo.
4. Xác nhận filter có trong MockMvc.
5. Kiểm tra CSRF để tách khỏi role.
6. Xem mapping và operation khả dụng.
7. Đọc body/Content-Type nếu có redirect hoặc response bất thường.
8. Tránh ghi credential hoặc token thật vào output chẩn đoán.

Không sửa bằng cách mở rộng toàn bộ quyền để các test dương pass. Case âm phải tiếp tục bảo vệ giới hạn đã định nghĩa.

## 17. Bài thực hành

1. Tạo fixture và chạy ma trận role/CSRF.
2. Đổi rule POST để OPS_READ được ghi, xác định test phát hiện lỗi.
3. Tắt filter trong một lần thử riêng, quan sát những assertion bảo mật bị ảnh hưởng, rồi khôi phục.
4. Đổi access thành none nhưng giữ include, kiểm tra bằng principal có quyền.
5. Bỏ endpoint khỏi include.
6. Thêm endpoint vào cả include và exclude.
7. Kiểm tra read-only và global max-permitted.
8. Chọn một endpoint thật của dự án, viết ma trận tương tự theo chính sách của nó.
9. Liệt kê bằng chứng còn thiếu cho JMX, management port, authentication và môi trường triển khai.

Cần giải thích được:

- Vì sao enabled/access khác exposure?
- Vì sao 401 không chứng minh endpoint không tồn tại?
- Vì sao test role POST cần CSRF hợp lệ?
- Vì sao unrestricted không đồng nghĩa permitAll?
- Vì sao bean tồn tại chưa chứng minh HTTP mapping tồn tại?
- Vì sao phải có case dương dùng cùng URL với case âm?
- Vì sao MockUser chưa kiểm tra hệ thống identity?
- Vì sao cùng một security status không luôn có cùng nguyên nhân?

Một ma trận tốt làm rõ cả endpoint được phép cung cấp lẫn danh tính được phép sử dụng nó. Tách các lớp và kiểm soát điều kiện request giúp kiểm thử Spring Boot Actuator phát hiện cấu hình sai thay vì chỉ tạo một tập response “khác 200”.
