# Phân biệt môi trường web giả lập với server chạy trên cổng thật

> **Chương:** Spring Boot và test slice  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế integration test xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để xây dựng bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Phân biệt **request/response HTTP giả lập trong JVM** với request HTTP truyền qua **socket tới server thực**.
2. Chọn đúng giữa `@WebMvcTest`, `@SpringBootTest(webEnvironment = MOCK)`, `RANDOM_PORT`, `DEFINED_PORT` và `NONE` theo ranh giới cần chứng minh.
3. Giải thích các thành phần thật sự tham gia khi chạy `MockMvc`, `TestRestTemplate` hoặc `WebTestClient`, tránh coi mọi test dùng HTTP API đều là end-to-end.
4. Viết test so sánh cùng một hành vi `POST /orders` bằng MockMvc và một server chạy cổng ngẫu nhiên, trong khi PostgreSQL được cấp bằng Testcontainers.
5. Thiết kế fixture, transaction, cleanup, test security và bất đồng bộ phù hợp với từng cách chạy, đặc biệt khi sử dụng Spring TestContext trong CI.
6. Tránh kết luận quá mức: test chạy server thật không mặc nhiên kiểm chứng trình duyệt, TLS, load balancer, Kafka hoặc dịch vụ thanh toán thật.

## 1. Bối cảnh: “HTTP test” có nhiều mức độ thật

Một ứng dụng Spring Boot nhận:

```text
POST /orders
Content-Type: application/json

{"requestId":"it-123","sku":"BOOK-1","quantity":2}
```

Yêu cầu có thể đi qua filter/security, binding và validation, controller, service, repository và PostgreSQL. Khi muốn kiểm tra luồng này, nhóm có hai lựa chọn phổ biến:

- **Mô phỏng request HTTP trong JVM:** `MockMvc` tạo đối tượng servlet request/response giả lập và chuyển qua Spring MVC infrastructure, không khởi động socket HTTP lắng nghe trên một cổng.
- **Gửi request HTTP thật:** Spring Boot khởi chạy embedded web server (ví dụ Tomcat/Jetty/Undertow hoặc server reactive theo stack), client gửi request qua HTTP tới cổng được server mở.

Hai lựa chọn đều có thể kiểm thử business logic thật, validation thật và database thật. Sự khác biệt cốt lõi nằm ở **ranh giới mạng/web server có được thực thi hay không**.

> Đừng nhầm “HTTP request giả lập” với “controller giả lập”. MockMvc có thể gọi **controller, filter, service và repository thật**. Các phần được mock phụ thuộc *cấu hình Spring context* của bài test, không phụ thuộc tên MockMvc.

## 2. Mô hình luồng thực thi

```mermaid
flowchart TB
    subgraph MockPath["Môi trường giả lập: không mở cổng HTTP"]
        TestA["JUnit + MockMvc"] -->|"MockHttpServletRequest"| DispatcherA["Spring MVC DispatcherServlet"]
        DispatcherA --> ControllerA["Controller / validation / advice"]
        ControllerA --> ServiceA["Service / repository"]
        ServiceA --> DBA[("DB thật hoặc giả theo cấu hình test")]
    end
    subgraph PortPath["Server thực: mở cổng HTTP"]
        TestB["JUnit + HTTP client"] -->|"TCP + HTTP tới localhost:randomPort"| ServerB["Embedded web server"]
        ServerB --> DispatcherB["Spring MVC DispatcherServlet"]
        DispatcherB --> ControllerB["Controller / validation / advice"]
        ControllerB --> ServiceB["Service / repository"]
        ServiceB --> DBB[("DB thật hoặc giả theo cấu hình test")]
    end
```

**Điểm giống nhau:** khi dùng cùng một Spring application context đầy đủ, cả hai có thể gọi code nghiệp vụ và PostgreSQL thật. **Điểm khác nhau:** đường MockMvc không đi qua listening socket/container connector thực; đường RANDOM_PORT có server nhận request HTTP bên ngoài test method.

Ngay cả ở RANDOM_PORT, request gửi tới server trong quá trình kiểm thử vẫn **không tự chứng minh** load balancer, API gateway, DNS/TLS của production, hay chính sách cookie/CORS do trình duyệt áp dụng.

## 3. Phân biệt các cách khởi động Spring Boot

### 3.1. `@WebMvcTest`: test slice tầng web

`@WebMvcTest(OrderController.class)` chỉ tải những thành phần cần cho một **Spring MVC slice**: controller được chọn, hỗ trợ JSON/binding, validation, controller advice, MVC-related configuration và security/filter liên quan tùy cấu hình. Nó thường **không** tải service/repository/data source của ứng dụng một cách đầy đủ.

Khi controller phụ thuộc `OrderService`, cần cung cấp mock/test bean hoặc import cấu hình cần thiết. Với Spring Framework 6.2+ / Spring Boot 3.4+, `@MockitoBean` là một cách thay dependency trong context; trong các phiên bản Boot 3.x cũ hơn thường gặp `@MockBean`.

```java
// Minh họa cấu trúc với Spring Framework 6.2+:
@WebMvcTest(OrderController.class)
class OrderControllerSliceTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    OrderService orderService;

    // Cấu hình Mockito response và assert JSON/status từ controller.
    // Không kết luận rằng SQL, transaction hoặc broker đã được kiểm tra.
}
```

Ưu điểm: khởi tạo ít bean, phản hồi nhanh, tập trung vào routing, binding, validation, filter và mapping lỗi ở tầng web. Hạn chế: nếu repository/service được mock, dù test xanh vẫn **chưa có bằng chứng** về SQL, transaction, Kafka hay dependency ngoài.

### 3.2. `@SpringBootTest(webEnvironment = MOCK)`: context rộng, web request giả lập

Đây là chế độ web mặc định của `@SpringBootTest`. Với ứng dụng servlet, Spring khởi tạo **web application context giả lập** nhưng không chạy embedded servlet container trên một port. Để điều khiển request bằng MockMvc, thường kết hợp:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class FullContextMockWebIT {
    @Autowired MockMvc mockMvc;
}
```

Khác với `@WebMvcTest`, cách này có thể tải controller, service, repository, security và các cấu hình ứng dụng đầy đủ. Nếu nối PostgreSQL bằng Testcontainers và không mock repository, test có thể xác minh tích hợp MVC → service → PostgreSQL **dù không có HTTP socket**.

**Chú ý:** `@SpringBootTest(MOCK)` **không tự đồng nghĩa với MockMvc đã được inject**; `@AutoConfigureMockMvc` là cách phổ biến để đăng ký MockMvc trong test Boot. Cũng không có bảo đảm mọi background job và external client đều được tự động vô hiệu hóa: phải cấu hình phù hợp từng bài.

### 3.3. `@SpringBootTest(webEnvironment = RANDOM_PORT)`: server thật, port ngẫu nhiên

`RANDOM_PORT` khởi động web server thật với `server.port=0` để hệ điều hành chọn cổng còn trống. Test có thể:

- Inject `TestRestTemplate` trong môi trường Spring Boot servlet và gọi URL tương đối, ví dụ `/orders`.
- Inject `@LocalServerPort int port` để tự dựng URL cho HTTP client phù hợp.
- Dùng `WebTestClient` được bind tới **live server** với base URL thật, nếu test setup hỗ trợ.

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersLiveHttpIT {
    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate http;

    // http.postForEntity("/orders", body, ...);
    // hoặc tạo client dùng "http://localhost:" + port + "/orders"
}
```

Đây là lựa chọn phù hợp khi muốn phát hiện lỗi liên quan đến request thực qua mạng, server connector, HTTP headers/cookies, serialization ở client/server và khác biệt luồng xử lý request giữa test thread và server thread.

### 3.4. `DEFINED_PORT` và `NONE`

- `DEFINED_PORT` cũng mở web server thực nhưng dùng port cấu hình (`server.port`) hoặc mặc định; có thể hữu ích khi một công cụ ngoài bắt buộc dùng cổng biết trước. Nó **dễ đụng cổng** trên máy phát triển và CI chạy song song, nên đa số integration test nên dùng `RANDOM_PORT`.
- `NONE` tạo Spring application context **không có web environment**. Thích hợp khi chỉ kiểm tra service/repository/batch không cần MVC/HTTP, không phải cách kiểm tra API qua web.

### Bảng tổng hợp nhanh

| Cấu hình | Có listening HTTP port? | Context/bean điển hình | Client test | Phạm vi chứng minh |
| --- | --- | --- | --- | --- |
| `@WebMvcTest` | **Không** | Web MVC slice, service thường mock | `MockMvc` | Routing, binding, validation, web advice, filter/security được nạp |
| `@SpringBootTest(MOCK)` + `@AutoConfigureMockMvc` | **Không** | Spring context rộng/đầy đủ | `MockMvc` | Luồng MVC tới service/DB thật nếu đã cấu hình |
| `@SpringBootTest(RANDOM_PORT)` | **Có** | Spring context + embedded server | `TestRestTemplate` / HTTP `WebTestClient` | Luồng HTTP/TCP vào server rồi đến downstream |
| `@SpringBootTest(DEFINED_PORT)` | **Có** | Tương tự RANDOM_PORT | HTTP client thật | Luồng HTTP thật, nhưng phải quản lý port cố định |
| `@SpringBootTest(NONE)` | **Không** | Context non-web | Gọi service/repository | Tích hợp không qua tầng web |

Các chế độ nêu trên chủ yếu được minh họa trên **Spring MVC servlet stack**. Với Spring WebFlux, cách tạo context giả lập và test client có khác biệt; không bê nguyên ví dụ MockMvc sang ứng dụng chỉ dùng reactive WebFlux.

## 4. `MockMvc` mô phỏng gì và không mô phỏng gì?

### 4.1. Những phần được thực thi thật

Với `MockMvc` gắn vào Spring MVC application context, đường xử lý thông thường đi qua:

1. Một `MockHttpServletRequest` mang HTTP method, path, headers và body.
2. Servlet filter chain được cài đặt cho MockMvc, ví dụ Spring Security filter nếu đã cấu hình.
3. `DispatcherServlet`, handler mapping, argument resolvers, converter, validation.
4. Controller, `@ControllerAdvice` và exception handling.
5. Service/repository/DB **nếu** chúng thực sự được nạp, không bị thay bằng test double.
6. Một `MockHttpServletResponse` để assert status, headers, content, cookie.

MockMvc **không phải** Mockito mock controller. Có thể test từ request JSON đến repository thật với `@SpringBootTest(MOCK)` + PostgreSQL Testcontainers.

### 4.2. Những phần không được kiểm chứng qua socket thật

MockMvc không thực hiện kết nối TCP thật tới HTTP listener; vì vậy nó không tự kiểm tra:

- Khả năng bind port, mạng hoặc việc server có chấp nhận kết nối HTTP thật.
- Hành vi connector/container đối với giới hạn header, request body, compression và lỗi giao thức.
- Tương tác thực của HTTP client với cookie jar, redirect, connection pooling hoặc socket timeout.
- Chính sách TLS/HTTPS thực trên cổng server.
- Cấu hình reverse proxy, gateway, load balancer và đường mạng của môi trường triển khai.

MockMvc vẫn có thể chạy filter bảo mật/CORS đã đăng ký và assert header tương ứng. Tuy nhiên điều đó **không có nghĩa** trình duyệt đã thực thi chính sách CORS, SameSite hay cookie bảo mật. Muốn chứng minh hành vi trong browser, cần mức browser/end-to-end phù hợp.

### 4.3. `MockMvcBuilders.standaloneSetup(...)` là mức khác

`MockMvc` có thể được xây dựng theo cách *standalone* chỉ từ một vài controller; cách này không tải đầy đủ Spring MVC/Security configuration trừ khi được đăng ký rõ. Đừng coi mọi test dùng MockMvc đều bao phủ filter, exception handler và security giống nhau. Trong integration test về Spring config, thường ưu tiên MockMvc **gắn với WebApplicationContext** qua Spring Boot test auto-configuration.

## 5. Ví dụ 1 — MockMvc nhưng PostgreSQL chạy thật

### 5.1. Hợp đồng giả định

Để so sánh công bằng, cả hai ví dụ dưới đây dùng cùng một hợp đồng:

- `POST /orders` nhận JSON gồm `requestId`, `sku`, `quantity`.
- Với `quantity > 0` và request mới, service lưu đúng một row vào bảng `orders(request_id, sku, quantity)` và trả `201 Created`.
- Response body có field `requestId`.
- Flyway/Liquibase hoặc cơ chế migration thực đã tạo bảng trước khi test chạy.
- Không có payment/Kafka call bắt buộc trong kịch bản này; nếu ứng dụng thực tế có background job thì phải cấp stub/dependency hoặc tắt theo cấu hình test phù hợp.

Ví dụ là **mẫu để đưa vào dự án có API/schema tương ứng**, không phải class độc lập chạy được khi chưa có `OrderController`/service/migration.

### 5.2. Bài test MockMvc

```java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderMockMvcIntegrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    MockMvc mvc;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void createsOrderThroughMockMvcAndPersistsToPostgres() throws Exception {
        String requestId = UUID.randomUUID().toString();

        try {
            mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                            {"requestId":"%s","sku":"BOOK-1","quantity":2}
                            """.formatted(requestId)))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.requestId").value(requestId));

            Integer count = jdbc.queryForObject("""
                    select count(*) from orders
                    where request_id = ? and sku = ? and quantity = ?
                    """, Integer.class, requestId, "BOOK-1", 2);
            assertThat(count).isEqualTo(1);
        } finally {
            jdbc.update("delete from orders where request_id = ?", requestId);
        }
    }
}
```

**Dependency test cần chuẩn bị:** `spring-boot-starter-test`, `spring-boot-testcontainers`, `org.testcontainers:junit-jupiter`, `org.testcontainers:postgresql` và PostgreSQL JDBC driver. Ví dụ `@ServiceConnection` dùng Spring Boot 3.1+; nếu ứng dụng dùng phiên bản khác, chọn cơ chế connection tương thích như `@DynamicPropertySource`.

### 5.3. Tại sao đây vẫn là integration test?

Mock HTTP request không đi qua socket, nhưng **controller/service/repository chạy thật** và truy vấn JDBC đi đến **PostgreSQL engine thực**. Test có thể phát hiện lỗi binding, validation, mapping SQL, constraint hoặc trạng thái persistence trong kịch bản đã kích hoạt.

Điều test **chưa** chứng minh: embedded server lắng nghe cổng, mạng HTTP thực, client HTTP serialization từ bên ngoài hoặc hành vi gateway. Cũng không có lý do để coi đoạn test này là end-to-end production.

Nếu ứng dụng bật Spring Security, một request `POST` có thể cần authentication và CSRF token. Khi đó phải chuẩn bị `spring-security-test`, `@WithMockUser` hoặc `SecurityMockMvcRequestPostProcessors` như `csrf()` theo đúng security contract của dự án; không tắt toàn bộ filter chỉ để tạo HTTP 201.

## 6. Ví dụ 2 — Cùng API, server thực trên `RANDOM_PORT`

Lần này test gửi HTTP thực đến web server do Spring Boot mở. Vẫn dùng cùng PostgreSQL Testcontainers và cùng assertion sau commit.

```java
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderLiveServerIntegrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void createsOrderThroughRealHttpAndPersistsToPostgres() {
        String requestId = UUID.randomUUID().toString();

        try {
            var response = http.postForEntity(
                    "/orders",
                    Map.of("requestId", requestId,
                           "sku", "BOOK-1",
                           "quantity", 2),
                    Map.class);

            assertThat(response.getStatusCode())
                    .isEqualTo(HttpStatus.CREATED);
            assertThat(response.getBody()).isNotNull();
            assertThat(response.getBody().get("requestId"))
                    .isEqualTo(requestId);

            Integer count = jdbc.queryForObject("""
                    select count(*) from orders
                    where request_id = ? and sku = ? and quantity = ?
                    """, Integer.class, requestId, "BOOK-1", 2);
            assertThat(count).isEqualTo(1);
        } finally {
            jdbc.update("delete from orders where request_id = ?", requestId);
        }
    }
}
```

**So với ví dụ MockMvc:**

- Spring Boot thực sự khởi động một HTTP listener; `TestRestTemplate` gửi request HTTP tới cổng được cấp động.
- HTTP client và server thực thi qua ranh giới mạng loopback/runtime thực, rồi controller/service gọi PostgreSQL.
- Test có thể phát hiện thêm những lỗi mà đường mock web không đi qua, ví dụ vấn đề khi ứng dụng chỉ lỗi lúc mở server hoặc khi client gửi headers/body theo giao thức thật.
- Bộ assertion SQL giống nhau: **mở cổng thật không làm mất yêu cầu kiểm tra trạng thái nghiệp vụ**.
- Test vẫn chạy trên application và tài nguyên kiểm thử; nó chưa đi qua load balancer/ingress của production.

`TestRestTemplate` là test client tiện dụng của Spring Boot trong mô hình servlet test. Nếu application sử dụng reactive stack hoặc cần test client khác, có thể dùng `WebTestClient` ở chế độ kết nối server, hoặc một HTTP client bất kỳ với base URL lấy từ `@LocalServerPort`.

## 7. Cạm bẫy lớn nhất: ranh giới transaction và rollback

Sự khác nhau về luồng chạy giữa hai mô hình ảnh hưởng trực tiếp tới thiết kế fixture:

| Tình huống | MockMvc với Spring MVC đồng bộ | RANDOM_PORT |
| --- | --- | --- |
| Request chạy ở đâu? | Thường thực thi trực tiếp trong thread gọi MockMvc của test, qua mock servlet infrastructure | Server xử lý request trong thread/event-loop của web server |
| `@Transactional` trên test method | Có thể bao trùm các thao tác đồng bộ tham gia cùng transaction của test và được rollback sau test | **Không** rollback transaction server đã commit |
| Dữ liệu setup chưa commit | Controller/service đồng bộ có thể nhìn thấy trong cùng transaction test | Server có thể **không** nhìn thấy theo isolation mặc định |
| Assertion trạng thái DB sau gọi | Cần lưu ý dữ liệu có thể vẫn thuộc transaction test chưa commit | Thường đọc sau response khi transaction ứng dụng đã commit; riêng async flow phải đợi hội tụ |
| Dọn dữ liệu | Rollback có ích trong phạm vi phù hợp, nhưng không thay được mọi cleanup | Cleanup explicit hoặc database/schema riêng sau commit |

### 7.1. Vì sao MockMvc đôi khi “che” bug?

Một test có `@Transactional`, seed `inventory` rồi gọi MockMvc đồng bộ có thể chạy toàn bộ thao tác trong transaction do test quản lý. Nếu production dùng nhiều transaction hoặc có tác vụ `@Async`/event phát sau commit, test có thể không kích hoạt đúng hành vi ở ranh giới commit.

Ví dụ, `@TransactionalEventListener(phase = AFTER_COMMIT)` không nhất thiết chạy khi transaction test bị rollback. Bài MockMvc có thể báo xanh vì đã kiểm tra order trong transaction test nhưng **chưa chứng minh** sự kiện sau commit thực sự được gửi đi.

### 7.2. Vì sao RANDOM_PORT thường giúp lộ vấn đề?

Khi HTTP server thực xử lý request trong transaction riêng, `@Transactional` của test thread không tự chi phối transaction đó. Nếu test seed dữ liệu trong transaction chưa commit, endpoint thật có thể trả 404 hoặc conflict khác dự kiến. Hãy:

1. Tạo fixture với transaction riêng và **commit trước** khi gửi HTTP request.
2. Gọi HTTP client thật và kiểm tra response.
3. Truy vấn lại dữ liệu sau request theo business key duy nhất.
4. Với message/outbox/consumer bất đồng bộ, chờ điều kiện đích bằng polling có deadline.
5. Cleanup đúng những resource được test sở hữu.

Vì vậy trong **hai ví dụ Java phía trên**, không đặt `@Transactional` lên test method và dùng `requestId` riêng kèm cleanup trong `finally`. Đây là lựa chọn có chủ đích để sự so sánh tập trung vào khác biệt web boundary mà không bị transaction test làm nhiễu.

## 8. Spring Security, filter, CORS và HTTP client

Đừng đơn giản hóa thành “MockMvc không test security, server thật mới test được security”. Điều đó không đúng. Nếu security filter chain được gắn vào MockMvc, bài test có thể kiểm chứng:

- Request thiếu token bị từ chối.
- Vai trò không đủ bị trả 403 theo cấu hình.
- CSRF protection khi áp dụng.
- Authorization rules, header/cookie response và mapping lỗi ở Spring MVC.

Tuy nhiên, cần xác nhận **filter chain thực sự được nạp**. Với `@AutoConfigureMockMvc`, các filter được đăng ký theo cấu hình Boot; việc tắt filter bằng `addFilters=false` sẽ thay đổi phạm vi kiểm chứng.

Với server thật, test mở rộng được tới:

- HTTP connector và cách client gửi request.
- Redirect handling, cookie/headers theo ứng dụng thực.
- Hành vi network/timeout trong môi trường test.
- Khác biệt ở cấp web container hoặc codec thực, nếu tình huống kích hoạt.

Ngay cả server thật cũng chưa thay cho **browser test**: CORS là chính sách do trình duyệt thực thi, cookie SameSite/Secure chịu tác động browser và HTTPS context. Muốn xác minh toàn bộ user journey qua browser, cần bộ test với browser/ứng dụng frontend và môi trường phù hợp.

### Bài kiểm thử xác thực tiêu biểu

| Câu hỏi | MockMvc phù hợp? | Server thật phù hợp? | Lưu ý |
| --- | --- | --- | --- |
| Thiếu token trả 401? | Có, nếu security filters được nạp | Có | Không tắt security chỉ để test pass |
| `@Valid` trả field errors đúng? | Có | Có | Kiểm tra response contract |
| Có gửi header CORS đúng? | Có thể assert header/filter | Có thể assert header qua HTTP | Chưa chứng minh browser chấp nhận mọi request |
| Cookie được client giữ khi redirect? | Có thể kiểm tra response riêng | Hợp lý hơn với HTTP client quản lý cookie/redirect | Nếu cần browser semantics, dùng browser |
| TLS handshake thật có hoạt động? | Không | Có **nếu** test cấu hình HTTPS thật | HTTP `RANDOM_PORT` mặc định không chứng minh TLS |
| Header size limit của container? | Không đầy đủ | Có thể kiểm tra với web server thật | Cần cấu hình connector đúng môi trường |

## 9. `WebTestClient`: một tên nhưng hai cách bind

`WebTestClient` có thể dùng cho WebFlux, nhưng cũng hỗ trợ nhiều mô hình test web khác nhau. Cần nhìn **cách client được bind**, không chỉ nhìn kiểu object.

### 9.1. Bind vào application context hoặc controller: không mở socket

Một `WebTestClient` được cấu hình kiểu `bindToApplicationContext(...)` hoặc `bindToController(...)` (WebFlux) có thể thực hiện test trong JVM, không yêu cầu HTTP listener thực. Điều này tương tự về ý tưởng với mock web environment, dù nội bộ framework khác MockMvc.

### 9.2. Bind vào live server: request HTTP thật

Khi dùng `bindToServer().baseUrl("http://localhost:" + port).build()`, WebTestClient thực sự gửi HTTP request qua client connector. Trong Spring Boot test, khi môi trường và dependency hỗ trợ, `@AutoConfigureWebTestClient` cũng có thể cấu hình client thích hợp; **phải xác nhận đang bind mock context hay live server** theo test setup.

Ví dụ minh họa cho server đang chạy `RANDOM_PORT`:

```java
@LocalServerPort
int port;

@Test
void readsHealthThroughLiveHttp() {
    WebTestClient client = WebTestClient.bindToServer()
            .baseUrl("http://localhost:" + port)
            .build();

    client.get().uri("/actuator/health")
            .exchange()
            .expectStatus().isOk();
}
```

**Giả định:** project đã có dependency WebTestClient phù hợp, ứng dụng mở endpoint `/actuator/health` và cho phép truy cập theo policy test. Không tự suy ra application context và server thật từ tên `WebTestClient`.

## 10. Chọn loại test theo rủi ro thực sự

| Mục tiêu cần chứng minh | Ưu tiên | Vì sao |
| --- | --- | --- |
| Controller mapping, request validation, JSON error body | `@WebMvcTest` + MockMvc | Gọn, dễ cô lập service, phản hồi nhanh |
| Spring MVC + real service + DB transaction/migration | `@SpringBootTest(MOCK)` + MockMvc + PostgreSQL Testcontainers | Kiểm tra tích hợp code/DB mà không phải mở web server |
| Client HTTP thực tương thích endpoint, headers, serialization, server connector | `@SpringBootTest(RANDOM_PORT)` + TestRestTemplate/WebTestClient live | Có HTTP boundary/network thật |
| Hành vi sau commit và async worker | `RANDOM_PORT` với DB/broker thật hoặc test integration chuyên biệt | Ranh giới transaction và hội tụ rõ hơn; cần polling |
| Consumer Kafka đọc được event và cập nhật DB | Test integration broker/consumer riêng | Không cần mở HTTP server nếu luồng không đi qua API |
| Cloud IAM/TLS, gateway, ingress, load balancer | Staging/managed test environment | Local embedded server không đại diện hạ tầng triển khai |
| Luồng người dùng qua browser, cookie policy thật | Browser/E2E test | Framework servlet client không phải trình duyệt |

**Không phải `RANDOM_PORT` luôn tốt hơn `MockMvc`.** Nếu mục tiêu chỉ là mapping JSON và validation, mở full server/DB tăng chi phí mà chưa thêm bằng chứng cần thiết. Ngược lại, nếu mục tiêu là HTTP client thực, connection handling hoặc transaction boundary qua HTTP, một MockMvc test không thể thay thế bài server thực.

### Cách phối hợp hiệu quả trong CI

Một bộ kiểm thử có thể tổ chức:

1. **Web slice nhanh:** `@WebMvcTest` với các case valid/invalid, authentication và error mapping.
2. **In-process integration:** `@SpringBootTest(MOCK)`, MockMvc, PostgreSQL Testcontainers để xác minh SQL/JPA/transaction trong kịch bản đồng bộ.
3. **Live HTTP integration chọn lọc:** `@SpringBootTest(RANDOM_PORT)` cho các luồng quan trọng, nhất là HTTP client/server thực và trạng thái sau commit.
4. **Messaging & external integration:** Kafka/Redis Testcontainers, HTTP stubs và contract/sandbox tests theo rủi ro riêng.

Thứ tự là cách phân tầng **đề xuất**, không phải bắt buộc. Điều quan trọng là mỗi test báo đúng **ranh giới đã kiểm chứng**.

## 11. Dữ liệu test, cấu hình và độ ổn định CI

### 11.1. Port động và endpoint

`RANDOM_PORT` tránh đụng cổng khi CI chạy song song. Đừng hardcode `localhost:8080`; inject `@LocalServerPort` hoặc dùng `TestRestTemplate` được cấu hình tự động. Với container dependency, dùng `@ServiceConnection` hoặc `@DynamicPropertySource` lấy mapped port/URL runtime. `MockMvc` không có HTTP server port, nên không thể dùng `curl http://localhost:...` để chạm vào cùng mock request handler.

### 11.2. Database/fixture isolation

Container PostgreSQL thật không tự dọn bảng sau từng method. Cần định danh test riêng (`requestId`, `sku`, tenant/schema) và cleanup theo dữ liệu thuộc quyền sở hữu. Nếu có foreign key, outbox hoặc audit rows, thứ tự cleanup phải bao phủ đầy đủ các bảng. Không dùng `TRUNCATE` toàn bộ bảng trên một database chia sẻ với bài khác.

### 11.3. Context cache và vòng đời container

Static `@Container` trong JUnit thường có vòng đời theo **test class**; Spring TestContext có thể cache ApplicationContext lâu hơn. Nếu context chứa DataSource tới container đã dừng, lớp khác có thể lỗi `Connection refused`. `@DirtiesContext(AFTER_CLASS)` trong ví dụ tránh tái dùng context ấy, nhưng tốn thời gian khởi tạo. Một suite lớn có thể quản lý container theo vòng đời suite, cùng chiến lược cleanup rõ ràng.

### 11.4. Startup/readiness

HTTP server khởi động không đồng nghĩa các job nền đã hoàn tất. PostgreSQL mở socket không đồng nghĩa migration xong; Kafka kết nối được không đồng nghĩa consumer đã subscribe. Test phải đợi đúng điều kiện ready và dùng polling có deadline cho dữ liệu bất đồng bộ, không `Thread.sleep` tùy tiện.

### 11.5. Lỗi môi trường và lỗi nghiệp vụ

| Dấu hiệu | Điều nên kiểm tra |
| --- | --- |
| MockMvc pass, RANDOM_PORT fail | Cấu hình server/HTTP client, filter, transaction boundary, port, network |
| MockMvc trả 403 khi mong 201 | Security filter chain, authentication/CSRF hoặc contract quyền |
| RANDOM_PORT bị connection refused | Server startup, `@LocalServerPort`, client base URL, lifecycle |
| Test DB chỉ fail khi chạy cả suite | Fixture trùng, cleanup sai, context dùng container đã dừng |
| Order có trong MockMvc test nhưng không thấy trong request HTTP khác | Dữ liệu uncommitted trong test transaction hoặc khác database/schema |
| Request HTTP 201 nhưng projection chưa thấy order | Sự kiện/consumer bất đồng bộ; cần chứng minh hội tụ và deadline |
| Test fail do port bị chiếm | `DEFINED_PORT` hoặc port cố định; chuyển sang `RANDOM_PORT` khi phù hợp |

## 12. Bài tập thực hành: lựa chọn ranh giới cho hệ thống Enrollment

**Bối cảnh:** `Enrollment API` nhận `POST /enrollments`, kiểm tra dữ liệu, gọi `EnrollmentService`, ghi PostgreSQL, lưu một outbox record. Worker riêng phát Kafka event và consumer cập nhật read model. Security yêu cầu token hợp lệ ở endpoint.

### Các yêu cầu

| Mã | Điều cần kiểm chứng | Lựa chọn thích hợp | Bằng chứng |
| --- | --- | --- | --- |
| A | JSON thiếu `courseId` trả 400 với body lỗi đúng | `@WebMvcTest` + MockMvc | Binding/validation/controller advice |
| B | Token thiếu hoặc role sai bị từ chối | `@WebMvcTest`/`@SpringBootTest(MOCK)` với security filters thật | 401/403 theo policy; không tắt filter |
| C | API lưu enrollment và outbox trong cùng transaction | `@SpringBootTest(MOCK)` + MockMvc + PostgreSQL thật **hoặc** `RANDOM_PORT` | Hai bảng cùng commit, rollback khi xảy ra lỗi |
| D | Request gửi qua socket HTTP tới embedded server được chấp nhận | `@SpringBootTest(RANDOM_PORT)` | HTTP response và trạng thái DB sau commit |
| E | Event `EnrollmentCreated` đến Kafka consumer | Kafka Testcontainers + relay/consumer thật | Record và hiệu ứng downstream được xác minh bằng polling |
| F | HTTPS/gateway của staging xử lý token/header đúng | Staging/sandbox với client phù hợp | TLS/ingress/security config ở môi trường đích |

### Câu hỏi tự kiểm tra

**1. Có thể dùng `@WebMvcTest` cho yêu cầu C không?** Thông thường không phù hợp nếu chỉ nạp MVC slice và mock service; khi cần chứng minh transaction thực, cần service/repository và DB thật. Có thể mở rộng slice bằng import nhiều bean nhưng dễ mất ưu thế; cân nhắc `@SpringBootTest`.

**2. Nếu `@SpringBootTest(MOCK)` dùng MockMvc và PostgreSQL Testcontainers, đó có phải integration test không?** Có, nếu luồng service/repository và database thật được thực thi, dù request web ở mức mock servlet.

**3. Nếu thêm `@AutoConfigureMockMvc` vào một test `RANDOM_PORT` rồi gọi `mockMvc.perform(...)`, có kiểm tra HTTP socket không?** Không. Test ấy có server đang chạy nhưng **chính request MockMvc** vẫn đi qua mock servlet pipeline; muốn chứng minh socket cần gọi bằng HTTP client thật.

**4. Vì sao `@Transactional` trên test có thể dẫn đến kết quả khác giữa MockMvc và RANDOM_PORT?** Với MockMvc đồng bộ, thao tác có thể nằm trong transaction test và bị rollback; với server thật, request thường chạy transaction riêng và đã commit, không tự rollback theo transaction của JUnit.

**5. Vì sao mã HTTP 201 chưa đủ để chứng minh Kafka event đã tới consumer?** Vì outbox ghi thành công không đồng nghĩa relay đã publish hoặc consumer đã xử lý. Cần một bài test broker/consumer và assert downstream sau hội tụ.

### Bài tập mở rộng

Tự xây dựng hai test cho cùng `POST /enrollments`:

1. Dùng `@SpringBootTest(MOCK)` + `@AutoConfigureMockMvc`, PostgreSQL Testcontainers, fixture `requestId` riêng và assert row `enrollments` sau request.
2. Dùng `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate`, giữ nguyên hợp đồng đầu vào/đầu ra, kiểm tra response qua HTTP thật và row đã commit.

Sau đó ghi bảng bằng chứng:

```text
Test: MockMvc hoặc RANDOM_PORT
Điểm vào:
Những ranh giới thật sự chạy:
Có HTTP listening socket không?
DB thật hay fake? Phiên bản nào?
Transaction thuộc thread nào?
Expected HTTP response:
Expected state sau commit:
Fixture và cleanup:
Điều chưa được chứng minh:
```

So sánh hai bảng để tránh dùng cụm “integration test đầy đủ” mà không xác định ranh giới cụ thể.

## 13. Checklist trước khi chọn MockMvc hay server thật

- [ ] Tôi đã xác định lỗi cần phát hiện nằm ở MVC mapping/validation, service/DB hay HTTP connector/network.
- [ ] Tôi phân biệt `@WebMvcTest` (web slice) với `@SpringBootTest(MOCK)` (context rộng nhưng không mở cổng).
- [ ] Nếu dùng MockMvc, tôi biết filter/security nào đang thực sự được áp dụng.
- [ ] Nếu cần HTTP socket thật, tôi dùng `RANDOM_PORT` và gửi request bằng HTTP client thực thay vì MockMvc.
- [ ] Tôi không dùng `DEFINED_PORT` mặc định cho CI chạy song song khi không có nhu cầu rõ ràng.
- [ ] Tôi biết `WebTestClient` đang bind application context giả lập hay live server.
- [ ] Tôi hiểu `@Transactional` của test thread không rollback transaction được commit từ HTTP server thread.
- [ ] Fixture được commit trước request server thật; dữ liệu và cleanup cô lập theo business key/test namespace.
- [ ] PostgreSQL/Redis/Kafka dùng dependency thật khi tính đúng đắn phụ thuộc engine/protocol; tránh fake không tương đương.
- [ ] Tôi không suy ra Kafka consumer đã xử lý chỉ vì API 201 hoặc outbox row tồn tại.
- [ ] Tôi kiểm tra context cache và vòng đời container/stub để tránh client trỏ vào tài nguyên đã dừng.
- [ ] Test có assertion sau ranh giới cần kiểm chứng, không chỉ `contextLoads()` hoặc một response status.
- [ ] Tôi ghi rõ các giới hạn: browser behavior, TLS, gateway, IAM và provider production chưa được kiểm chứng khi không chạy qua các ranh giới đó.
- [ ] Pipeline có báo cáo phân biệt lỗi cấu hình/môi trường với lỗi business logic và transaction.

## Ghi nhớ

**Môi trường web giả lập** (MockMvc với `@WebMvcTest` hoặc `@SpringBootTest(MOCK)`) có thể kiểm chứng rất sâu vào Spring MVC, service và PostgreSQL thật mà **không cần mở HTTP socket**. **Server chạy trên cổng thật** (`@SpringBootTest(RANDOM_PORT)`) bổ sung ranh giới HTTP/TCP và vòng đời xử lý request thực, đồng thời làm rõ giới hạn rollback của transaction test. Chọn cách chạy dựa trên **bằng chứng cần thu thập**, kết hợp Spring TestContext, JUnit, Testcontainers, fixture và cleanup phù hợp để integration test nhanh, đúng phạm vi và ổn định trong CI.
