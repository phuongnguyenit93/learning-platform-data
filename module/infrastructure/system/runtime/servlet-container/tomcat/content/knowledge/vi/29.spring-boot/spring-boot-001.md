# Tomcat trong mô hình Spring Boot Servlet

**Spring Boot** giúp xây dựng ứng dụng Java có thể khởi động và vận hành với ít cấu hình thủ công. Khi ứng dụng dùng **Spring MVC trên nền Jakarta Servlet**, **Apache Tomcat** thường là Servlet container mặc định trong mô hình web truyền thống của Spring Boot. Tomcat tiếp nhận kết nối HTTP, giải mã request, quản lý các đối tượng Servlet request/response, thực hiện Filter chain, session và đưa request tới `DispatcherServlet` của Spring MVC. Spring MVC tiếp tục định tuyến tới controller, gọi dịch vụ nghiệp vụ, xử lý exception và ghi response qua Servlet API.

Vì vậy, nói “Spring Boot xử lý HTTP” hoặc “Tomcat xử lý HTTP” đều chỉ đúng ở **một phần kiến trúc**. Spring Boot là nền tảng khởi tạo, cấu hình và quản lý application; Spring MVC là web framework; Tomcat là servlet engine và HTTP server/container. Một request chậm có thể do Connector hết worker thread, JDBC pool hết connection, controller gọi downstream quá lâu hoặc serialization JSON; phải biết **thành phần nào sở hữu chức năng nào** mới cấu hình và khắc phục đúng.

Bài học giới thiệu kiến trúc end-to-end, auto-configuration, điểm khởi tạo embedded Tomcat, ServletContext, DispatcherServlet, filters/listeners, request threads, Servlet async, security, session, error handling, JAR/WAR packaging, external Tomcat, TLS/proxy, logs/metrics, health checks, performance, kiểm thử và các tình huống production. Các ví dụ sử dụng **Spring Boot 3.x, Jakarta Servlet và Tomcat 10.1**, với Java 17 trở lên. **Phiên bản thực tế có thể khác** theo Spring Boot BOM và loại deployment; không giả định mọi phiên bản Spring Boot luôn nhúng cùng một phiên bản Tomcat hoặc hỗ trợ cùng các thuộc tính cấu hình.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Đặt Tomcat, Jakarta Servlet, Spring MVC và Spring Boot vào đúng vị trí trong kiến trúc web Java.
2. Giải thích vì sao thêm `spring-boot-starter-web` thường kích hoạt embedded Tomcat.
3. Mô tả vòng đời từ `SpringApplication.run()` tới Connector sẵn sàng phục vụ.
4. Theo dõi một request qua Connector, Servlet filters, `DispatcherServlet`, controller và response.
5. Phân biệt cấu hình embedded JAR và WAR chạy trên external Tomcat.
6. Hiểu `TomcatServletWebServerFactory`, `ServletContextInitializer` và các registration beans.
7. Phân biệt thread worker, servlet async, timeout của Connector và latency nghiệp vụ.
8. Cấu hình context path, Connector threads, session, TLS, forwarded headers, access log và health monitoring ở đúng tầng.
9. Nhận diện lỗi classpath/Jakarta migration, 404, 405, 500, 502/504, session và performance.
10. Tạo integration test chạy Tomcat thật và checklist triển khai production.

## 2. Mô hình lớp: ai chịu trách nhiệm việc gì?

| Thành phần | Trách nhiệm chính | Không tự đảm nhận |
|---|---|---|
| **Java/JVM** | Runtime, threads, heap, GC, JIT, sockets qua thư viện | Mapping Spring MVC routes |
| **Tomcat Connector/Coyote** | Nhận và xử lý giao thức HTTP, socket I/O, request parsing | Chọn controller nghiệp vụ |
| **Tomcat Catalina/Servlet container** | Context, Servlet, Filter, Listener, Session Manager, Valve | Tự hiểu annotation `@RestController` |
| **Jakarta Servlet API** | Hợp đồng `ServletRequest`, `HttpServletResponse`, `Filter`, `HttpSession` | Cung cấp framework dependency injection đầy đủ |
| **Spring MVC** | `DispatcherServlet`, handler mapping/adapter, binding, validation, view/JSON, exception resolution | Quản trị Tomcat threads, TLS Connector |
| **Spring Framework** | IoC/DI, beans, transaction/AOP, application context | Tự đóng gói executable JAR |
| **Spring Boot** | Autoconfiguration, starters, external config, embedded server bootstrap, Actuator | Thay thế Servlet container khi chạy Servlet MVC |
| **Application code** | Controller, domain service, persistence, API contracts | Bỏ qua ownership lifecycle và resource limits |

Một ứng dụng Spring MVC thường sử dụng Tomcat dù người phát triển không trực tiếp khai báo lớp `HttpServlet`. `DispatcherServlet` chính là một Servlet theo hợp đồng Jakarta Servlet; Spring MVC chỉ xử lý sâu hơn **sau khi Tomcat đưa request vào Servlet pipeline**.

## 3. Sơ đồ kiến trúc một HTTP request

```mermaid
flowchart TB
    B["Browser / API Client"]
    LB["Reverse proxy / Load balancer"]
    TCP["Tomcat Connector<br/>HTTP parser / socket / protocol"]
    VALVE["Tomcat Engine/Host/Context Valves"]
    FILTER["Jakarta Servlet FilterChain"]
    DISPATCH["Spring MVC DispatcherServlet"]
    MAP["HandlerMapping / HandlerAdapter"]
    CTRL["Controller + Service"]
    DB["JDBC / downstream APIs"]
    RES["HttpServletResponse"]
    B --> LB --> TCP --> VALVE --> FILTER --> DISPATCH --> MAP --> CTRL --> DB
    DB --> CTRL --> DISPATCH --> RES
    RES --> TCP --> LB --> B
```

Đây là mô hình logic. Tomcat còn có Mapper, Wrapper pipeline, servlet async dispatch và error handling; trong một request bình thường, chuỗi Servlet filters được xác định theo URL mapping/dispatcher type và không thể xem mọi Valve chạy như một Filter.

Các hệ thống thường có thêm Nginx, ingress controller, CDN hoặc API gateway ở phía trước. **Phản hồi 504 do proxy tạo** không có nghĩa ứng dụng đã trả HTTP 504, và **Proxy chấm dứt kết nối không đồng nghĩa thread hoặc transaction phía Tomcat tự hủy**.

## 4. Spring MVC Servlet stack khác Spring WebFlux

| Tiêu chí | Spring MVC / Servlet | Spring WebFlux |
|---|---|---|
| HTTP framework | Servlet MVC, `DispatcherServlet` | Reactive web stack, `DispatcherHandler` |
| Container/server thường gặp | Embedded Tomcat, Jetty, external Servlet container | Reactor Netty mặc định khi dùng reactive starter; có khả năng chạy trên server hỗ trợ khác |
| Model ứng dụng | Thường lập trình đồng bộ trên servlet threads; hỗ trợ async | Reactive Publisher, event-loop/nonblocking khi sử dụng đúng |
| Request mapping | `@RestController`, `@GetMapping` | Cũng có annotation/controller hoặc functional routes |
| Blocking JDBC | Thường sử dụng với bounded connection/thread pools | Cần tránh block trên event loop; quản lý offloading nếu buộc dùng |
| Tuning | Tomcat Connector/Executor/Servlet async | Reactive client/server event loops, backpressure |

Nếu `spring-boot-starter-web` và `spring-boot-starter-webflux` cùng có trên classpath, **đừng suy từ việc có WebFlux JAR là ứng dụng đã chuyển sang Reactor Netty**. Spring Boot thường chọn MVC khi cả hai stack cùng hiện diện trong những cấu hình mặc định nhất định. Phải kiểm tra `WebApplicationType`, auto-configuration thực tế và log startup.

Bài này chỉ nói về **Spring MVC Servlet stack chạy trên Tomcat**. Có thể dùng `WebClient` làm HTTP client trong ứng dụng MVC; sự có mặt của WebClient không tự biến incoming server thành WebFlux.

## 5. Vì sao starter-web thường kéo theo Tomcat?

Đối với một ứng dụng Spring Boot 3.x dùng Gradle, dependencies có thể đơn giản:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Thông qua dependency graph được Spring Boot dependency management/BOM quản lý, `spring-boot-starter-web` thường bao gồm:

- Spring MVC và các thành phần web liên quan.
- Embedded Tomcat starter (`spring-boot-starter-tomcat`).
- Các thư viện JSON/validation ở phạm vi mà version/starter thực sự cung cấp; không mặc định mọi validator có mặt trên mọi phiên bản.
- Logging và Spring Boot infrastructure qua những starters bắc cầu.

Không tự thêm một phiên bản `tomcat-embed-core` khác với phiên bản mà BOM quản lý, trừ khi đã đánh giá tương thích. Việc vô tình có cả Servlet API phiên bản `javax.servlet` và `jakarta.servlet` trong classpath có thể tạo `NoClassDefFoundError`, `ClassCastException` hoặc lỗi deployment.

**Starter là tập dependencies và conventions; bản thân nó không phải một Tomcat process**. Tomcat được tạo khi ứng dụng Boot khởi động Servlet web context.

## 6. Ứng dụng nhỏ nhất chạy Spring MVC trên Tomcat

Một Spring Boot application tối giản:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}

@RestController
class StatusController {
    @GetMapping("/api/status")
    public String status() {
        return "OK";
    }
}
```

Khi dependencies, plugin build và cấu hình runtime phù hợp, ứng dụng khởi động Tomcat nhúng, đăng ký Spring MVC `DispatcherServlet` và route GET `/api/status`.

Kiểm tra trên môi trường phát triển:

```bash
curl -i http://127.0.0.1:8080/api/status
```

Nếu nhận `HTTP 200`, Tomcat đã tiếp nhận và chuyển request vào route. Không coi test này là đầy đủ cho health production: nó chưa kiểm tra auth, datasource, session, thread saturation, TLS hoặc downstream dependencies.

## 7. SpringApplication.run() đã làm những gì?

Trong ứng dụng Servlet thông thường, quy trình ở mức khái niệm:

1. `main()` gọi `SpringApplication.run()`.
2. Spring Boot suy ra hoặc nhận kiểu web application (**SERVLET**).
3. Spring tạo, cấu hình và refresh application context thích hợp cho servlet web app.
4. Auto-configuration áp dụng điều kiện dựa trên classpath, beans, property và runtime type.
5. Spring Boot tạo một `ServletWebServerFactory` nếu đang dùng embedded server.
6. Factory tạo embedded Tomcat với Context/Connector và các thành phần cần thiết.
7. Boot đăng ký `DispatcherServlet`, filters, listeners, servlet registration beans và các initializers theo lifecycle.
8. Web server hoàn tất startup/binding và bắt đầu nhận HTTP requests.
9. Application runner, readiness và các events liên quan diễn ra theo lifecycle của Spring Boot.

```mermaid
flowchart TD
    MAIN["main()"]
    BOOT["SpringApplication.run()"]
    TYPE["Servlet application context"]
    AUTO["Conditional auto-configuration"]
    FACTORY["TomcatServletWebServerFactory"]
    TOMCAT["Embedded Tomcat + Connector"]
    CTX["ServletContext registration"]
    MVC["DispatcherServlet"]
    READY["Application ready / HTTP serving"]
    MAIN --> BOOT --> TYPE --> AUTO --> FACTORY --> TOMCAT --> CTX --> MVC --> READY
```

Sơ đồ này **không phải lịch gọi từng callback chính xác của mọi phiên bản Boot**, đặc biệt vì Servlet/Filter có thể được khởi tạo lazy theo cấu hình và events có các mốc khác nhau. Quan trọng là cấu hình factory/registrations cần được cung cấp **trước khi embedded server hoàn thành startup**.

## 8. Auto-configuration quyết định tạo Tomcat thế nào?

Spring Boot dùng các auto-configuration classes có điều kiện. Trong mô hình Servlet, điều kiện thường liên quan:

- Có các lớp Servlet/Spring MVC/Tomcat tương thích trên classpath.
- Web application type được xác định là Servlet.
- Chưa có bean `ServletWebServerFactory` khác do người dùng khai báo.
- Có hoặc không có servlet/dispatcher/registry beans theo điều kiện auto-config.
- Các properties của `server.*` và `spring.mvc.*`.

Một điều chỉnh nhỏ về dependency hoặc custom bean có thể thay đổi kết quả auto-configuration. Ví dụ tự tạo `TomcatServletWebServerFactory` bean có thể làm Boot không dùng factory default như trước; đó là lý do **chỉ muốn thêm một Valve thường nên dùng `WebServerFactoryCustomizer`** thay vì thay nguyên factory.

Để điều tra, xem condition evaluation report hoặc bật mức debug phù hợp trong staging. Không lấy thông tin phiên bản/vị trí class của một bản Spring Boot cụ thể để suy rằng bản khác có cùng implementation.

## 9. TomcatServletWebServerFactory giữ vai trò gì?

`org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory` là điểm tích hợp giữa Spring Boot và embedded Tomcat. Nó tạo/configure Tomcat trong phạm vi API mà Spring Boot phiên bản đó hỗ trợ.

Có thể tùy biến bằng `WebServerFactoryCustomizer`:

```java
package com.example.orders.config;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TomcatConfig {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            tomcatCustomizer() {

        return factory -> {
            factory.setContextPath("/shop");
            factory.addConnectorCustomizers(connector -> {
                connector.setProperty("connectionTimeout", "10000");
            });
        };
    }
}
```

Đây là một ví dụ **mang tính minh họa**: một ứng dụng thật nên ưu tiên thuộc tính `server.servlet.context-path` và `server.tomcat.*` khi tính năng đã được Boot hỗ trợ. Nếu cấu hình cả property và customizer cho cùng một thông số, thứ tự customizers có thể quyết định giá trị hiệu dụng; hãy kiểm tra ở runtime.

Các khả năng factory có thể cung cấp, tùy version:

- Cấu hình Context path và Connector.
- Thêm Context Valves và Context customizers.
- Tùy biến protocol handler qua Connector customizer.
- Đăng ký SSL và những thành phần Tomcat-specific phù hợp.
- Tích hợp lifecycle với Spring Boot.

**Trong WAR triển khai vào Tomcat độc lập, Spring Boot không tạo Connector của server ngoài**, nên customizer này không tự thay cổng, TLS hay thread pool trong `server.xml`.

## 10. Boot properties: cổng, địa chỉ và context path

Ví dụ `application.properties` cho **embedded Tomcat**:

```properties
spring.application.name=orders-web
server.address=127.0.0.1
server.port=8080
server.servlet.context-path=/shop
```

Truy cập endpoint ví dụ phía trên thành:

```text
http://127.0.0.1:8080/shop/api/status
```

Phân biệt:

- `server.address`: địa chỉ bind Connector mặc định theo Boot configuration, nếu được hỗ trợ.
- `server.port`: cổng lắng nghe của embedded web server.
- `server.servlet.context-path`: prefix của web application Context, **không đổi `@GetMapping("/api/status")` thành mapping /shop/api/status**; đó là kết quả ghép Context path và route.
- `spring.mvc.servlet.path`: có thể ảnh hưởng đường ánh xạ DispatcherServlet, khác với Context path và cần kiểm tra các endpoints khác.
- Một reverse proxy có thể bổ sung path prefix và rewrite URL; không tự suy trực tiếp từ URL mà browser nhìn thấy.

Khi chạy trong container, bind `127.0.0.1` chỉ cho phép kết nối từ network namespace đó; platform cần bind/access theo topology. Không dùng loopback config nếu proxy/ingress cần kết nối vào Pod qua Pod IP mà chưa có sidecar/proxy cùng namespace phù hợp.

## 11. Connector và Coyote: nơi HTTP đi vào JVM

Tomcat gồm hai phần logic thường nhắc tới:

- **Coyote:** HTTP connector/protocol processing; đọc, parse request, ghi response và quản lý kết nối.
- **Catalina:** servlet container engine; quản lý Engine/Host/Context/Wrapper, Filters, Valves, Servlet lifecycle và sessions.

Đường đi ở mức khái niệm:

```text
TCP socket
  → HTTP Connector / Coyote processor
  → Catalina pipeline / Mapper
  → Web application Context
  → Servlet filter mappings
  → Spring DispatcherServlet
  → Controller method
```

Không nhầm “Connector có 200 worker threads” với “ứng dụng có thể xử lý 200 truy vấn database cùng lúc”. Thread pool JDBC, HTTP client pool, downstream limits và queue có thể nhỏ hơn nhiều. Connection count, request concurrency và worker busy thread count **không phải cùng một đại lượng**.

## 12. DispatcherServlet là Front Controller của Spring MVC

`org.springframework.web.servlet.DispatcherServlet` là một `HttpServlet` thực thi mô hình **Front Controller**: tập trung nhận request đã được Tomcat chuyển vào Servlet rồi phân phối tới các thành phần Spring MVC.

Các collaborator điển hình:

| Thành phần Spring MVC | Công việc |
|---|---|
| `HandlerMapping` | Tìm handler/controller thích hợp cho request |
| `HandlerAdapter` | Thực thi handler, xử lý method signatures |
| `HandlerMethodArgumentResolver` | Bind path/query/header/body/principal vào arguments |
| `HttpMessageConverter` | Đọc/ghi body như JSON/text/binary theo media types |
| `HandlerExceptionResolver` | Chuyển exceptions thành model/response/status theo quy tắc |
| `ViewResolver` | Chọn view template khi ứng dụng render HTML kiểu MVC |

```mermaid
flowchart TD
    REQUEST["Tomcat → DispatcherServlet"]
    HANDLER["HandlerMapping"]
    ADAPTER["HandlerAdapter"]
    CONTROLLER["@RestController / @Controller"]
    BODY["HttpMessageConverter / ViewResolver"]
    ERROR["HandlerExceptionResolver"]
    RESPONSE["Tomcat HttpServletResponse"]
    REQUEST --> HANDLER --> ADAPTER --> CONTROLLER
    CONTROLLER --> BODY --> RESPONSE
    CONTROLLER --> ERROR --> RESPONSE
```

Spring Boot thường tự đăng ký `DispatcherServlet` và thiết lập mappings mặc định trong ứng dụng MVC. Nếu đăng ký một `DispatcherServlet` thứ hai hoặc thay mapping, phải rõ các request đi vào Servlet nào. Cấu hình Servlet path, static resources và Actuator endpoints có thể bị ảnh hưởng.

## 13. Ví dụ request binding, validation và response JSON

Một controller xử lý GET theo đường dẫn:

```java
package com.example.orders.web;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderController {

    @GetMapping("/api/orders/{orderId}")
    public ResponseEntity<OrderSummary> find(
            @PathVariable long orderId) {

        if (orderId <= 0) {
            return ResponseEntity.badRequest().build();
        }

        OrderSummary summary =
            new OrderSummary(orderId, "CONFIRMED");
        return ResponseEntity.ok(summary);
    }

    public record OrderSummary(long id, String status) {}
}
```

Để tập trung vào đường đi HTTP, ví dụ dùng data giả thay cho `OrderService` thực tế; một hệ thống production cần xác thực, phân quyền theo order, data validation và persistence.

Dòng xử lý:

1. Tomcat parse HTTP request.
2. Servlet FilterChain và security filters (nếu có) chạy theo mapping.
3. `DispatcherServlet` chọn `@GetMapping`.
4. Spring bind `orderId` từ URL theo kiểu `long`.
5. Controller trả `ResponseEntity<OrderSummary>`.
6. `HttpMessageConverter` phù hợp chuyển DTO thành JSON.
7. Tomcat ghi status/headers/body qua response và socket.

Nếu gửi `GET /api/orders/not-a-number`, request có thể bị từ chối ở **binding/conversion** trước khi method controller được gọi. Đừng gán mọi HTTP 400 là do code `if (orderId <= 0)`.

## 14. Filters: vẫn là Jakarta Servlet trước Spring MVC

Dù dùng Spring Boot, Servlet `Filter` vẫn do container quản lý/đưa vào `FilterChain`. Các chức năng phổ biến:

- Authentication/authorization thông qua Spring Security integration.
- CORS/security headers theo điểm mở rộng phù hợp.
- Correlation ID/logging với giới hạn dữ liệu nhạy cảm.
- Encoding, compression hoặc request wrappers có chính sách.
- Rate limiting/throttling khi được thiết kế theo cluster topology.

Ví dụ Filter cho request ID:

```java
package com.example.orders.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;

public final class RequestIdFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        String id = UUID.randomUUID().toString();
        request.setAttribute("requestId", id);

        if (response instanceof HttpServletResponse http) {
            http.setHeader("X-Request-ID", id);
        }

        chain.doFilter(request, response);
    }
}
```

Ví dụ tạo ID phía server, tránh tin raw client-supplied header. Nếu dùng MDC/ThreadLocal, phải xóa trong `finally` và xử lý async propagation. Một Filter có thể được gọi trên nhiều threads; không giữ per-request state trong instance field.

## 15. Đăng ký Filter trong Spring Boot

Với embedded Servlet stack, `FilterRegistrationBean` cho phép xác định mapping, order và dispatcher types:

```java
package com.example.orders.config;

import com.example.orders.web.RequestIdFilter;
import jakarta.servlet.DispatcherType;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.EnumSet;

@Configuration
public class FilterConfig {

    @Bean
    FilterRegistrationBean<RequestIdFilter> requestIdFilter() {
        FilterRegistrationBean<RequestIdFilter> registration =
            new FilterRegistrationBean<>(new RequestIdFilter());

        registration.addUrlPatterns("/api/*");
        registration.setDispatcherTypes(
            EnumSet.of(DispatcherType.REQUEST));
        registration.setAsyncSupported(true);
        registration.setName("requestIdFilter");
        registration.setOrder(10);

        return registration;
    }
}
```

**Đừng đồng thời** dùng RegistrationBean và `@Component`/`@WebFilter` auto-registration cho cùng Filter nếu không thiết kế rõ: dễ xảy ra thực thi hai lần.

Thứ tự Spring registration không đồng nhất với thứ tự bên trong Spring SecurityFilterChain. Nếu viết Filter liên quan authentication, hãy tích hợp theo đúng extension point Spring Security thay vì đặt một registration order rồi suy rằng filter đã an toàn.

## 16. Listener và các sự kiện ServletContext/Session

Jakarta Servlet Listener giúp quan sát lifecycle mà không xử lý từng request theo Filter chain. Ví dụ:

```java
package com.example.orders.web;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public final class BootContextListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        event.getServletContext()
            .log("ServletContext initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext()
            .log("ServletContext destroyed");
    }
}
```

Đăng ký qua Spring Boot:

```java
import org.springframework.boot.web.servlet.ServletListenerRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ListenerConfig {
    @Bean
    ServletListenerRegistrationBean<BootContextListener>
            contextListener() {
        return new ServletListenerRegistrationBean<>(
            new BootContextListener());
    }
}
```

`ServletContextListener` khác `ApplicationReadyEvent`, `@PostConstruct` và `SmartLifecycle`: chúng thuộc những hệ lifecycle khác nhau. Không dùng một Context listener của mỗi replica để thực hiện side effect “chỉ một lần toàn cluster” như charge payment hoặc migration DB mà không có distributed coordination.

## 17. ServletContextInitializer và dynamic registrations

Spring Boot cho phép đăng ký Servlet components bằng `ServletContextInitializer`. Ví dụ đăng ký một servlet cụ thể:

```java
import jakarta.servlet.ServletRegistration;
import org.springframework.boot.web.servlet.ServletContextInitializer;
import org.springframework.context.annotation.Bean;

@Bean
ServletContextInitializer diagnosticServletRegistration() {
    return context -> {
        ServletRegistration.Dynamic servlet =
            context.addServlet("diagnosticServlet",
                new DiagnosticServlet());

        if (servlet == null) {
            throw new IllegalStateException(
                "Servlet is already registered");
        }
        servlet.addMapping("/internal/diagnostic");
        servlet.setLoadOnStartup(1);
    };
}
```

Đây là **đoạn trích** giả định đã có `DiagnosticServlet` và nằm trong configuration class phù hợp. Servlet path `/internal/diagnostic` cần được bảo vệ ở mạng/auth hoặc chỉ enable trong staging; không tự công bố endpoint quản trị.

Một Servlet có thể là `DispatcherServlet` của Spring MVC hoặc một Servlet riêng. Nhưng tự thêm Servlet mới có thể khiến URL mapping va chạm/ưu tiên khác mặc định; nên hiểu rõ vì sao phải có Servlet thứ hai.

## 18. Embedded Tomcat Valve: cơ chế riêng của container

Tomcat `Valve` thuộc Catalina pipeline, khác Servlet Filter. Các Valve có thể nằm ở Engine, Host, Context hoặc Wrapper; có Valve sẵn cho access log, proxy IP và error report.

Trong Spring Boot embedded Tomcat, có thể thêm Context Valve:

```java
package com.example.orders.config;

import org.apache.catalina.valves.AccessLogValve;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AccessLogCustomizer {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            addAccessLog() {
        return factory -> {
            AccessLogValve valve = new AccessLogValve();
            valve.setDirectory("logs");
            valve.setPrefix("access.");
            valve.setSuffix(".log");
            valve.setPattern("%h %t \"%r\" %s %b %D");
            factory.addContextValves(valve);
        };
    }
}
```

**Lưu ý quan trọng về chuỗi pattern:** giá trị của `pattern` trong **Java code** phải dùng cách escape của Java (ở đây là `\"`), không dùng XML entity `&quot;`. Khi chuyển cấu hình giữa Java code và XML, phải đổi cách escape theo đúng ngôn ngữ chứa chuỗi.

Nếu chỉ cần access logs, **ưu tiên `server.tomcat.accesslog.*`** của Spring Boot khi hỗ trợ. Không bật đồng thời cơ chế access log mặc định của Boot và thêm một `AccessLogValve` khác vào cùng pipeline mà không chủ ý, vì có thể ghi trùng.

## 19. Java và XML biểu diễn pattern access log khác nhau

Trong Java code, dấu quote bên trong string literal được escape bằng dấu gạch chéo ngược:

```java
AccessLogValve valve = new AccessLogValve();
valve.setDirectory("logs");
valve.setPrefix("access.");
valve.setSuffix(".log");
valve.setPattern("%h %t \"%r\" %s %b %D");
factory.addContextValves(valve);
```

Trong một đoạn XML cấu hình Tomcat, nếu attribute được bao bằng dấu quote kép, phải dùng XML entity `&quot;`:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access."
       suffix=".log"
       pattern="%h %t &quot;%r&quot; %s %b %D"/>
```

Cả hai phiên bản truyền **cùng giá trị pattern thực tế** cho AccessLogValve. Không sao chép nguyên escape của XML vào Java String hoặc ngược lại.

`%r` ghi request line và có thể chứa query string nhạy cảm, token hoặc personal data nếu ứng dụng đưa dữ liệu vào URL. Cần có chính sách redaction và giới hạn retention; không coi access log pattern là an toàn mặc định ở mọi ứng dụng.

## 20. Servlet threads: cách một request đồng bộ dùng tài nguyên

Với controller blocking:

```java
@GetMapping("/api/stock/{sku}")
public StockResponse stock(@PathVariable String sku) {
    return stockService.queryDatabase(sku);
}
```

Tomcat thường phân một worker thread để thực hiện request processing qua Spring MVC và code nghiệp vụ. Nếu `queryDatabase` chờ JDBC connection/SQL quá lâu, worker có thể bị giữ trong thời gian đó.

Ví dụ các giới hạn thường cần phối hợp:

| Tài nguyên | Ví dụ giới hạn | Phạm vi |
|---|---:|---|
| Tomcat worker threads | 200 | Số request processing threads theo cấu hình Connector/Executor |
| Tomcat max connections | 8.192 | Socket connections được Connector quản lý |
| HTTP accept backlog | 100 | Yêu cầu kết nối đang chờ được chấp nhận, có phụ thuộc OS |
| JDBC pool max | 20 | Đồng thời tối đa connection tới DB từ pool |
| Downstream HTTP pool | 50 | Kết nối hoặc tác vụ tới dịch vụ phụ thuộc theo client |
| Servlet async executor | Bounded theo riêng ứng dụng | Tác vụ async của MVC/Servlet |

Các con số **minh họa**, không phải cấu hình production được khuyến nghị chung. Nếu DB pool chỉ 20 connection và 200 worker threads cùng gọi DB, bottleneck thực tế có thể là pool/DB; tăng worker lên 1.000 có thể chỉ làm nhiều request chờ hơn.

## 21. Những thuộc tính Tomcat của Spring Boot nên hiểu

Ví dụ configuration **cho embedded server**, phải điều chỉnh theo version:

```properties
server.tomcat.threads.max=200
server.tomcat.accept-count=100
server.tomcat.max-connections=8192
server.tomcat.connection-timeout=10s
server.tomcat.mbeanregistry.enabled=true
```

Ý nghĩa:

- `threads.max`: giới hạn threads xử lý trên Connector nếu không bị shared executor/configuration khác chi phối.
- `accept-count`: ảnh hưởng backlog khi connection limits chạm ngưỡng, tùy OS và Connector.
- `max-connections`: số HTTP connections do Connector quản lý, không phải request throughput.
- `connection-timeout`: chờ các giai đoạn đọc HTTP request đầu vào theo semantics Tomcat Connector, **không phải deadline tổng cho controller**.
- `mbeanregistry.enabled`: khi được hỗ trợ, cho embedded Tomcat đăng ký MBeans cần cho một số Tomcat metrics.

Một số thuộc tính được thay tên, loại bỏ hoặc đổi giá trị mặc định giữa phiên bản Boot. **Xác minh configuration properties thực tế** trước khi rollout; không giả định mọi giá trị trong ví dụ luôn được Boot hỗ trợ như nhau.

Nếu cấu hình một shared Tomcat `Executor`, các thuộc tính thread tại Connector có thể không còn là nguồn quyết định duy nhất.

## 22. Timeout của Tomcat không thay timeout JDBC/HTTP client

Một sai lầm phổ biến là tăng `server.tomcat.connection-timeout` để giải quyết request bị chậm 30 giây vì DB. Thực tế:

```text
Client → Connector (read request)
      → Filter + DispatcherServlet
      → Service code
      → HikariCP getConnection() wait
      → JDBC query / DB lock wait
      → HTTP downstream call
      → JSON response
```

Các giới hạn khác nhau cần có:

- Connector timeout cho request đầu vào.
- Application deadline, khi nghiệp vụ cần.
- JDBC pool acquisition timeout.
- JDBC query/statement/transaction timeout.
- Downstream HTTP connect/read/response timeout.
- Proxy upstream read/send timeout.
- Servlet async lifecycle timeout nếu request async.

Một HTTP client timeout **không bảo đảm downstream side effect đã rollback**; với POST/transaction write cần idempotency/reconciliation khi retry. Tránh để Spring Boot Controller giữ database transaction mở trong lúc gọi HTTP dependency lâu nếu không có lý do đúng.

## 23. Servlet async, Spring MVC Callable và DeferredResult

Spring MVC Servlet stack hỗ trợ xử lý bất đồng bộ với những kiểu như `Callable<T>` và `DeferredResult<T>`. Khi cấu hình đúng, request có thể được đưa sang chế độ Servlet async và worker nhận HTTP được giải phóng trong thời gian chờ một tác vụ khác.

Ví dụ `Callable`:

```java
import java.util.concurrent.Callable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class AsyncReportController {

    @GetMapping("/api/report-preview")
    public Callable<String> reportPreview() {
        return () -> {
            // Minh họa: chạy bằng executor do Spring MVC quản lý.
            return "report-ready";
        };
    }
}
```

Điểm cần hiểu:

- Callable chạy trên **executor khác**, không làm tác vụ blocking biến thành nonblocking I/O.
- Executor phải có thread/queue/capacity giới hạn; không dựa vào unbounded threads.
- Servlet async timeout có thể khiến response hết hạn, trong khi tác vụ chậm vẫn tiếp tục nếu không có cancellation.
- `DeferredResult` thích hợp khi kết quả đến từ callback/event, nhưng phải xử lý timeout/error và memory retention.
- Cấu hình `spring.mvc.async.request-timeout` khi phiên bản hỗ trợ, đồng thời cấu hình executor do ứng dụng quản lý.
- Async redispatch có thể chạy Filters với `DispatcherType.ASYNC` nếu đã được đăng ký.

Đừng nhầm Spring MVC async với **reactive WebFlux** hoặc với việc Tomcat HTTP Connector sử dụng NIO: đó là những tầng khác nhau.

## 24. MVC async timeout và bounded task executor

Ví dụ cấu hình minh họa cho MVC async request:

```properties
spring.mvc.async.request-timeout=2s
```

Khi cần executor cho async công việc, ví dụ:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.web.servlet.config.annotation.AsyncSupportConfigurer;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class MvcAsyncConfiguration implements WebMvcConfigurer {

    @Override
    public void configureAsyncSupport(AsyncSupportConfigurer configurer) {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("mvc-async-");
        executor.initialize();

        configurer.setTaskExecutor(executor);
        configurer.setDefaultTimeout(2_000L);
    }
}
```

**Cảnh báo lifecycle:** đoạn code là minh họa cách gắn executor nhưng việc tạo executor bên trong method khiến ownership/destroy chưa được Spring quản lý như một bean. Với production, hãy khai báo **`ThreadPoolTaskExecutor` là Spring bean** có shutdown policy rồi inject vào `WebMvcConfigurer`; thêm bounded queue và rejection strategy.

Giới hạn 8/16/100 chỉ là giả định. Không dùng “async” để nhận vô hạn công việc; khi queue đầy, cần fail fast hoặc backpressure thay vì tích lũy request hết deadline.

## 25. Session và HttpSession trong Spring MVC

Spring MVC dùng cùng **HttpSession** do Tomcat Servlet container quản lý:

```java
import jakarta.servlet.http.HttpSession;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SessionController {

    @GetMapping("/api/session")
    public String currentSession(HttpSession session) {
        session.setAttribute("theme", "dark");
        return "session-created-or-reused";
    }
}
```

Khi một controller yêu cầu `HttpSession` parameter, framework/container có thể tạo session khi cần; hãy thiết kế API stateless nếu không cần state và truy cập `request.getSession(false)` khi chỉ muốn kiểm tra session đang tồn tại.

Session không thuộc “bộ nhớ Spring Boot” riêng biệt: state thường do Tomcat Manager giữ trong heap hoặc cơ chế Manager/store đã cấu hình. Session attributes lớn, `byte[]` upload hoặc entity graph sẽ làm heap tăng và tạo gánh nặng cho replication.

Với nhiều replicas, sticky LB chỉ giải quyết định tuyến; để giữ session sau node failure cần replication/shared store hoặc thiết kế stateless. Không mặc định Spring Boot `@RestController` khiến request stateless nếu code hoặc Spring Security vẫn tạo session.

## 26. Spring Security cũng là Filter integration

Với Servlet stack, Spring Security thường tích hợp bằng một `DelegatingFilterProxy` vào container Filter chain, ủy quyền cho security filter chain trong Spring ApplicationContext.

```mermaid
flowchart LR
    TOMCAT["Tomcat Servlet FilterChain"]
    DELEGATE["DelegatingFilterProxy"]
    SECURITY["Spring Security FilterChainProxy"]
    MVC["DispatcherServlet"]
    CONTROLLER["Controller"]
    TOMCAT --> DELEGATE --> SECURITY --> MVC --> CONTROLLER
```

Điểm quan trọng:

- Spring Security filters cần chạy đúng mapping/order để xử lý authentication, authorization, CSRF, session policy.
- Một custom `FilterRegistrationBean` không tương đương với một filter được thêm vào `SecurityFilterChain`.
- `@RestController` không tự bảo vệ endpoint.
- Khi triển khai sau reverse proxy, phải sanitize forwarded headers và giới hạn nguồn tin cậy.
- Actuator security có thể thay đổi khi ứng dụng tự định nghĩa `SecurityFilterChain`, vì vậy phải kiểm tra endpoint exposure thực tế.

Không bỏ security chỉ để metrics, health hoặc reverse proxy hoạt động; xây dựng các rule phù hợp với platform monitoring và business API.

## 27. Spring MVC exception handling vs Tomcat error page

Lỗi có thể được tạo ở nhiều tầng:

| Nơi lỗi xảy ra | Ví dụ | Thành phần xử lý có thể liên quan |
|---|---|---|
| Connector | HTTP request line không hợp lệ, header vượt giới hạn | Tomcat protocol/Connector |
| Servlet Filter | CSRF/auth rejection, lỗi đọc body | Filter/security exception handling |
| Handler mapping | Không tìm thấy route/method | Spring MVC mapping/error handling |
| Argument binding | Path variable sai kiểu, JSON parse lỗi | Spring MVC argument/message conversion |
| Controller/service | Business exception/SQL error | `@ControllerAdvice`, exception resolvers |
| Response writing | Broken pipe/client disconnect | Tomcat/Servlet output stream, logs |
| Proxy | Upstream timeout/reset | Nginx/ingress/LB trả 502/504 |

Ví dụ `@RestControllerAdvice`:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiErrorHandler {

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<ApiError> invalidInput(
            IllegalArgumentException exception) {
        return ResponseEntity.status(HttpStatus.BAD_REQUEST)
            .body(new ApiError("INVALID_INPUT"));
    }

    record ApiError(String code) {}
}
```

Không trả raw `exception.getMessage()` hoặc stack trace ra client, vì có thể lộ SQL, classpath hoặc thông tin người dùng. Nếu exception xảy ra **trước DispatcherServlet**, `@ControllerAdvice` có thể không xử lý; cần tìm tầng lỗi thực tế.

## 28. JAR embedded hay WAR external: lựa chọn kiến trúc

| Khía cạnh | Executable JAR, Tomcat nhúng | WAR, external Tomcat |
|---|---|---|
| Packaging | JAR chứa application và embedded server libraries | WAR chứa webapp; server runtime do bên ngoài cung cấp |
| Process | Thường một Boot app/process | Một Tomcat JVM có thể host nhiều WAR |
| Port/TLS | Boot embedded properties/factory và proxy | Connector config của external Tomcat |
| Upgrade Tomcat | Qua cập nhật Boot BOM/build artifact | Qua quy trình nâng container |
| Lifecycle | Spring Boot quản lý embedded web server | Container bên ngoài quản lý ServletContext/Connector |
| JVM memory | Thuộc process Boot | Chung với các WAR khác trong cùng Tomcat |
| Isolation | Thường process/container riêng cho app | Classloader isolation, nhưng dùng chung process tài nguyên |
| Scaling | Tăng replicas của service | Tăng instances Tomcat/WAR deployment và LB |
| Operational ownership | App/platform team theo microservice model | Container ops team + application team |

Không có một lựa chọn luôn tốt nhất. Embedded JAR thường thuận tiện cho deployment độc lập, versioning theo artifact và container orchestration. External Tomcat có thể phù hợp môi trường tổ chức tập trung quản trị server nhưng phải kiểm soát dependency isolation và tài nguyên chung.

**Cả hai đều chạy trên Tomcat**; không nên mô tả WAR như “không có Tomcat” hay executable JAR như “không dùng Servlet”.

## 29. Build executable JAR với Gradle

Ví dụ cấu hình Gradle Kotlin DSL **minh họa** cho ứng dụng Boot 3.x; version plugin cần đồng bộ với policy build hiện tại:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "<BOOT_3_X_VERSION>"
    id("io.spring.dependency-management") version "<COMPATIBLE_VERSION>"
}

group = "com.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.test {
    useJUnitPlatform()
}
```

**Các placeholder version phải được thay bằng version thật có tương thích trước khi chạy build**; không phải một script Gradle có thể copy nguyên mà build thành công. Nếu tổ chức dùng Spring Boot plugin quản lý BOM mà không dùng plugin `io.spring.dependency-management` riêng, build có thể khác; điều quan trọng là dependency versions được quản lý nhất quán.

Artifact executable JAR thường được chạy:

```bash
java -jar build/libs/orders-web-1.0.0.jar
```

Không giả định đường dẫn tên JAR đúng khi project có custom archive name/version. JAR của Spring Boot có layout và launcher riêng; đừng unpack/copy nested libraries rồi chạy theo classpath tùy tiện nếu không hiểu packaging.

## 30. Build WAR cho external Tomcat

Để chạy Spring Boot ứng dụng Servlet trong Tomcat độc lập, thường cần:

1. Áp dụng WAR packaging.
2. Có entrypoint `SpringBootServletInitializer`.
3. Đặt embedded Tomcat starter vào dependency scope `providedRuntime` với Gradle theo mô hình được Spring Boot hỗ trợ.
4. Bảo đảm server Tomcat/Servlet API tương thích với Spring Boot version và Jakarta namespace.
5. Triển khai WAR theo Context path do external Tomcat quản lý.
6. Quản trị `server.xml`, TLS, Manager, logging và threads ở **external server**, không kỳ vọng Boot config thay thế.

Ví dụ:

```kotlin
plugins {
    java
    war
    id("org.springframework.boot") version "<BOOT_3_X_VERSION>"
    id("io.spring.dependency-management") version "<COMPATIBLE_VERSION>"
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    providedRuntime("org.springframework.boot:spring-boot-starter-tomcat")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

Đây là snippet minh họa, không phải toàn bộ Gradle project. Với Spring Boot WAR packaging được cấu hình đúng, executable WAR có thể hỗ trợ cả `java -jar` và deployment tới external container theo cơ chế của plugin; cần kiểm tra `providedRuntime` và tương thích server trước khi hứa cùng một artifact chạy cả hai chế độ.

Không copy cùng lúc nhiều phiên bản `tomcat-embed-core`, `jakarta.servlet-api` vào Common `lib` và WAR, vì dễ gây classloader/version conflicts.

## 31. SpringBootServletInitializer cho WAR

Một application class có thể mở rộng `SpringBootServletInitializer`:

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Trong external Tomcat, Servlet container khám phá bootstrapping/initializer theo cơ chế Servlet/Spring được hỗ trợ để khởi tạo Spring Boot application context trong WAR. Nó **không gọi `main()` như một standalone executable JAR** theo cùng đường đi và không tạo Connector ngoài.

Với WAR `orders.war` được deploy mặc định dưới Context `/orders`, endpoint `@GetMapping("/api/status")` thường hiện ở `/orders/api/status`. Tên WAR, Context XML và deployment descriptor có thể thay đổi Context path, cần kiểm tra runtime.

## 32. Một số cấu hình Boot không còn áp dụng trong external Tomcat

Những cài đặt dễ nhầm:

| Thuộc tính/extension | Embedded JAR | External Tomcat WAR |
|---|---|---|
| `server.port` | Cấu hình cổng server do Boot tạo | Không thay Tomcat Connector port ngoài |
| `server.tomcat.threads.max` | Tùy chỉnh thread config của embedded Tomcat | Không tự đổi shared Tomcat worker pool |
| `server.ssl.*` | Có thể cấu hình TLS embedded server | Không tự cấu hình TLS cho Tomcat ngoài |
| `server.servlet.context-path` | Cấu hình embedded Context path | Context path thực thường do deployment/container quyết định |
| `TomcatServletWebServerFactory` bean/customizer | Tác động khi Boot tạo server | Không điều khiển server.xml của external Tomcat |
| `management.endpoints.web.exposure.include` | Chọn Actuator endpoints trong ứng dụng | Vẫn hữu ích cho Actuator bên trong WAR |
| `spring.mvc.*` | Cấu hình Spring MVC trong app | Vẫn có thể áp dụng trong WAR theo tính năng |
| `spring.datasource.*` | Tùy ứng dụng sở hữu pool | Không thay JNDI DataSource do container ngoài quản lý |

Các thuộc tính có giá trị hiệu lực theo từng version và topology, không phải mọi giá trị luôn bị bỏ qua hoàn toàn. Quy tắc quan trọng là **biết ai sở hữu server và resource**; tham số thuộc server Boot tạo không phải phương tiện quản trị shared Tomcat.

## 33. Reverse proxy, TLS và forwarded headers

Production thường có tuyến:

```mermaid
flowchart LR
    USER["Browser HTTPS"]
    EDGE["Nginx / LB TLS endpoint"]
    TOMCAT["Embedded Tomcat HTTP :8080"]
    MVC["DispatcherServlet + API"]
    USER -->|"HTTPS"| EDGE -->|"HTTP nội bộ"| TOMCAT --> MVC
```

Nếu TLS kết thúc ở proxy, Tomcat có thể thấy:

- Local connection là HTTP.
- Remote address là IP của proxy.
- Original scheme/host được truyền bằng các forwarded headers.

Spring Boot có các chiến lược forwarded headers tùy container/framework, ví dụ thuộc tính:

```properties
server.forward-headers-strategy=native
```

**Không bật chiến lược trust forwarded headers cho Internet clients không đáng tin**. Phải cấu hình proxy để xóa/ghi lại các headers và quy tắc trusted proxies phù hợp với Tomcat RemoteIpValve hoặc cơ chế framework được chọn. Nếu dùng cả hai chiến lược, tránh double rewriting.

Các hệ quả nếu cấu hình sai:

- Redirect từ HTTPS về HTTP.
- Generated absolute links sai host/port.
- Cookie `Secure` không đặt đúng.
- Access logs ghi IP proxy thay vì client.
- Security layer tin header IP giả.
- Callback/OAuth redirect URI sai.

Nếu TLS trực tiếp ở embedded Tomcat, cấu hình `server.ssl.*` và keystore/truststore theo runtime version, bảo vệ private key và không hardcode password trong Git. External Tomcat dùng TLS Connector riêng do container admin quản lý.

## 34. HTTP session, cookies và Spring Session

Ứng dụng MVC có thể chọn:

- Stateless token/session policy để giảm server-side state.
- In-memory Tomcat Session Manager.
- Tomcat session replication hoặc persistence theo Manager/cluster.
- External session store qua Spring Session/Redis hoặc provider tương ứng.

Tomcat giữ những phiên thuộc `HttpSession` theo Manager của Context; một `@RestController` có thể làm session được tạo nếu gọi APIs liên quan hoặc framework/security yêu cầu.

Với session ở Redis/Spring Session, state có thể được lưu bên ngoài Tomcat heap theo cơ chế framework; vẫn phải kiểm soát serializer, TTL, consistency, security và downtime của Redis. Không tự giả định `<distributable/>` bật Redis hoặc tự biến app thành stateless.

Bảo mật cookie:

- `HttpOnly` và `Secure` thích hợp.
- `SameSite` theo flow và CSRF policy.
- Rotate session ID sau authentication theo mechanism được hỗ trợ.
- Không log nguyên `JSESSIONID`.
- Đặt session timeout theo đơn vị chính xác và hạn chế attributes lớn.

Session chứa upload bytes/JPA entity graph có thể làm heap tăng ngay cả khi Tomcat threads đang nhàn rỗi.

## 35. JNDI DataSource so với Spring-managed DataSource

Trong embedded JAR, Spring Boot thường có thể quản lý DataSource qua `spring.datasource.*` và pool HikariCP khi dependencies/auto-config phù hợp.

```properties
spring.datasource.url=jdbc:postgresql://db.internal.example.test:5432/orders
spring.datasource.username=orders_app
# Password phải lấy từ secret provider; không commit secret thật.
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.connection-timeout=1s
```

Trong external Tomcat, admin có thể định nghĩa một JNDI Resource trong Context/GlobalNamingResources. Ứng dụng Boot truy cập bằng `spring.datasource.jndi-name` khi cơ chế hỗ trợ:

```properties
spring.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
```

Khác biệt:

- HikariCP pool do Boot/app tạo thường do Spring lifecycle quản lý.
- JNDI DataSource/DBCP2 pool do Tomcat tạo có cấu hình, driver classloader và lifecycle thuộc Tomcat.
- `spring.datasource.hikari.*` không tự tùy biến Tomcat-managed JNDI DBCP2.
- Với embedded JNDI, cần bật/configure naming resources và context resource riêng khi dùng; không tự có JNDI chỉ vì Spring Boot chạy Tomcat.
- Đặt JDBC driver JAR vào đúng classloader theo resource owner; driver ở `WEB-INF/lib` không chắc là nơi Common container classloader thấy được.

Connection pool sizing và driver socket/query timeouts phải được phối hợp với Tomcat worker threads và database capacity.

## 36. Logging: JULI, ứng dụng và access log là ba nguồn khác nhau

Một Spring Boot ứng dụng dùng Logback/SLF4J theo cấu hình phổ biến có **application logs** riêng với container logs. Tomcat còn dùng **JULI** và `AccessLogValve`.

| Nguồn | Nội dung | Ai thường sở hữu? |
|---|---|---|
| Application Logback | Business events, exception, controller/service logs | Spring Boot/app |
| Tomcat JULI | Context/Connector/lifecycle/container events | Tomcat/runtime |
| AccessLogValve | HTTP request summary, status, bytes, duration | Tomcat Valve |
| stdout/stderr | Console handler, `System.out`/`System.err` | Process manager/journald/container runtime |
| Reverse proxy logs | Edge request/upstream errors/latency | Proxy/platform |

Ví dụ bật access log cho **embedded Tomcat**:

```properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.directory=logs
server.tomcat.accesslog.prefix=access.
server.tomcat.accesslog.suffix=.log
server.tomcat.accesslog.pattern=%h %t "%r" %s %b %D
```

Trong container, stdout/stderr thường được collector thu gom qua runtime; nếu AccessLogValve vẫn ghi file riêng, cần mount/collector riêng. Không coi `catalina.out` là file chắc chắn tồn tại trong mọi Spring Boot executable JAR.

Cẩn thận `%r` chứa request line và có thể gồm query string nhạy cảm. Không log Authorization, Cookie, personal data hoặc raw session tokens; thiết lập rotation/retention và quyền đọc phù hợp.

## 37. Actuator: health, metrics và readiness

Spring Boot Actuator giúp công bố những endpoint vận hành:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Ví dụ cấu hình exposure cho môi trường giám sát nội bộ:

```properties
management.endpoints.web.exposure.include=health,info,metrics,prometheus
management.endpoint.health.probes.enabled=true
management.metrics.tags.application=orders-web
```

Một số endpoint:

- `/actuator/health`: health của indicators đã cấu hình.
- `/actuator/metrics`: danh sách và số đo Micrometer đã đăng ký.
- `/actuator/prometheus`: Prometheus exposition format nếu registry hỗ trợ.
- `/actuator/health/liveness` và `/actuator/health/readiness`: các health probe groups khi được kích hoạt/được Boot version hỗ trợ.

Trong WAR có context `/orders`, các URL có thể bắt đầu từ `/orders/actuator/...`. Nếu Boot tách management port/context ở embedded mode, đường đi khác nữa.

**Không expose metrics/actuator ra Internet không bảo vệ**. Health chỉ phản ánh health indicators đã được cấu hình; `UP` không bảo đảm request nghiệp vụ đạt SLO hoặc Tomcat không gần cạn threads.

## 38. Metrics HTTP, Tomcat, JVM và JDBC

Các nhóm nên quan sát:

| Tầng | Tín hiệu |
|---|---|
| Spring MVC/HTTP | Request rate, 4xx/5xx, p95/p99 response duration |
| Tomcat Connector | Busy/current threads, current connections, request errors |
| JVM | Heap/nonheap, GC pause, CPU, live threads, process RSS |
| DataSource | Active/idle/pending JDBC connections, borrow timeouts |
| Downstream HTTP | Client latency, retries, connection pool queue |
| Session | Active sessions, invalidations, creation rate |
| Infrastructure | Proxy upstream latency, 502/504, Pod/container restarts |

Một số Micrometer meters thường gặp có tên logic như `http.server.requests`, `jvm.memory.used` hoặc nhóm `tomcat.*`, nhưng **không phải tất cả luôn có**. Với embedded Tomcat có thể cần bật MBean registry bằng:

```properties
server.tomcat.mbeanregistry.enabled=true
```

Với external Tomcat, cần giám sát MBeans/process riêng vì metrics do một WAR xuất ra không đồng nghĩa đầy đủ container metrics. Nếu nhiều WAR trong một JVM, JVM memory metrics từ hai WAR có thể là **hai bản đo cùng process**, không cộng như hai tiến trình.

Prometheus cần scrape path/TLS/auth đúng; monitor `up` và scrape duration/cardinality, không chỉ nhìn dashboard.

## 39. Graceful shutdown và lifecycle trong Spring Boot

Một container orchestration platform cần ngừng gửi request mới trước khi JVM dừng. Embedded Tomcat được Spring Boot quản lý lifecycle, có thể hỗ trợ graceful shutdown theo phiên bản:

```properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
```

Nhưng graceful shutdown **không tự bảo đảm**:

- Mọi tác vụ async hoàn tất.
- Background thread và executor không còn giữ dữ liệu.
- Open JDBC transaction đã commit hoặc rollback đúng.
- Downstream side effects không bị thực hiện hai lần.
- Proxy ngừng route ngay lập tức.
- JVM có đủ thời gian khi nhận `SIGTERM` trước khi bị `SIGKILL`.

Production cần readiness probe, drain period, bounded executor, idempotency và timeout/budget cho từng dependency. Khi WAR chạy trên external Tomcat, lifecycle dừng toàn server do admin/container xử lý và có thể ảnh hưởng các WAR khác; không suy từ `server.shutdown` trong WAR rằng nó điều khiển Tomcat service ngoài.

## 40. Integration tests: MockMvc và RANDOM_PORT không tương đương

`MockMvc` kiểm tra nhiều phần của Spring MVC **không cần một HTTP socket/Connector thật**. Nó rất hữu ích cho controller binding, validation và MVC filters. Nhưng những thứ sau cần integration test với embedded Tomcat thực:

- HTTP Connector parsing, chunked response và socket behavior.
- Tomcat-specific Valves.
- TLS/forwarded headers/proxy interaction.
- ServletContext startup/listeners.
- Servlet async redispatch và server timeouts.
- AccessLogValve và thực tế port binding.

Ví dụ Spring Boot integration test:

```java
package com.example.orders;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class TomcatHttpIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void respondsOverRealHttp() {
        RestClient client =
            RestClient.create("http://127.0.0.1:" + port);

        String result = client.get()
            .uri("/api/status")
            .retrieve()
            .body(String.class);

        assertThat(result).isEqualTo("OK");
    }
}
```

Test này giả định `server.servlet.context-path` không được đặt trong test profile và route `/api/status` có mặt. Nếu context path là `/shop`, URL phải cập nhật tương ứng.

Cần bổ sung security/invalid methods/error paths/async/connection tests; một GET 200 không chứng minh toàn bộ lifecycle của Tomcat/Spring đã được kiểm thử.

## 41. Chẩn đoán lỗi startup và deployment

| Triệu chứng | Khả năng thường gặp | Hướng điều tra |
|---|---|---|
| Port already in use | Hai process bind cùng port, config khác dự tính | Process ports, `server.port`, test profiles |
| Application startup không tạo Tomcat | App là non-web/reactive type hoặc thiếu servlet starter | Dependencies, web application type |
| `NoClassDefFoundError javax.servlet` | Thư viện cũ chưa migration sang Jakarta | Dependencies và Tomcat/Boot compatibility |
| `ClassNotFoundException jakarta.servlet` | Runtime Tomcat/Servlet API quá cũ | External Tomcat version, WAR dependencies |
| ServletContext startup failure | Listener/Filter init exception, bean initialization | Logs, conditional configuration |
| WAR deploy thành công nhưng 404 | Sai Context path, servlet mapping, deploy name | Tomcat Manager/Context, URL |
| Một URL có hai DispatcherServlet/Filter | Trùng registrations | `web.xml`, beans, annotations, scanning |
| WAR chạy JAR nhưng external fail | Packaging/providedRuntime/initializer khác | WAR layout, `SpringBootServletInitializer` |
| `server.port` không có tác dụng | Chạy external Tomcat WAR | `server.xml` Connector của external |
| Circular bean dependency | Spring ApplicationContext startup thất bại | Constructor graphs/config |
| HTTPS redirect sai | Proxy forwarded headers/trust hoặc TLS config | LB headers, RemoteIpValve, generated URLs |

Hãy xác nhận **mô hình runtime trước tiên**: Java process đang chạy executable JAR hay Tomcat service đang deploy WAR? Nhiều troubleshooting nhầm là vì chỉnh `application.properties` của WAR để mong thay đổi Connector thuộc external Tomcat.

## 42. Chẩn đoán HTTP và hiệu năng production

| Triệu chứng | Phân lớp nghi vấn | Hướng xử lý |
|---|---|---|
| 404 route dù app UP | Context path, DispatcherServlet mapping, proxy rewrite | Request URL và mapping logs |
| 405 Method Not Allowed | Method mapping/controller | `@PostMapping` vs HTTP GET |
| 400 trước Controller | Bad request syntax, argument binding/JSON parser | Tomcat/MVC error logs |
| 401/403 | Spring Security filters, CSRF, auth | Security chain/roles/token policy |
| 500 | Controller/service/JDBC/serialization | Trace ID, exception handler, application log |
| 502/504 từ proxy | Tomcat unavailable, connection reset/upstream timeout | LB/upstream logs, Tomcat threads, deadlines |
| Latency tăng nhưng CPU thấp | Request chờ DB/HTTP pool/locks | Busy threads, thread dump, pool pending |
| p99 tăng lúc GC | Heap pressure, allocation, GC | JVM metrics/JFR/GC logs |
| Memory tăng qua redeploy | Classloader/thread/ThreadLocal leak | Old classloaders, context shutdown |
| Không thấy Tomcat metrics | MBeans/binder/exporter chưa bật | Embedded vs external, runtime configuration |
| Session mất sau scale | Local-only state, sticky LB lỗi | Manager, shared store, cookie |
| 413 upload lớn | Proxy/Servlet multipart limit | Tầng trả lỗi, `maxRequestSize` |
| Access log ghi sai IP | Proxy forwarding chưa an toàn/khớp | Trusted proxies, RemoteIpValve |
| WebSocket fail ở proxy | Upgrade headers/timeouts/routing | Proxy/Connector/WebSocket config |

Ưu tiên quy trình chẩn đoán:

1. Xác định **tầng tạo response status** (edge, Tomcat, Filter, MVC).
2. Đối chiếu `request_id`/`trace_id` giữa proxy, access log và application log.
3. Kiểm tra request rate/latency, threads, connections, pool/GC.
4. Xem thay đổi gần nhất: deployment, config, JDK/Tomcat upgrade, secrets/network.
5. Chọn một giả thuyết có thể đo; canary/rollback nếu tác động nghiêm trọng.
6. Không tăng đồng thời `maxThreads`, heap, pool size và timeouts khi chưa xác định bottleneck.

## 43. Bài thực hành: từ controller đến Tomcat thực

**Mục tiêu:** tự xây dựng và quan sát Spring Boot Servlet application trên embedded Tomcat, sau đó so sánh ngắn với WAR external.

### Phần A: tạo ứng dụng và trace đường request

1. Tạo Spring Boot 3.x project có `spring-boot-starter-web` và toolchain Java 17.
2. Viết `OrdersApplication`, `StatusController` và `OrderController` như trong bài.
3. Khởi động executable JAR; ghi nhận log embedded Tomcat port/Context path.
4. Gửi `GET /api/status`, HTTP 404 route lạ, 405 method sai và input binding 400.
5. Thêm `RequestIdFilter` bằng `FilterRegistrationBean`, kiểm tra header và order.
6. Thêm `ServletContextListener`, kiểm tra startup/shutdown không gọi trùng.
7. Thử `server.servlet.context-path=/shop`, xác nhận URL thực.
8. Quan sát mapping `DispatcherServlet` và phân biệt lỗi trước/ở/sau Controller.

### Phần B: cấu hình Connector và vận hành

9. Bật `server.tomcat.accesslog.enabled=true` rồi so sánh access log với application log.
10. Thử cấu hình `server.tomcat.threads.max` trên staging, kiểm tra thread metrics/JMX.
11. Thêm Actuator/Prometheus registry, kiểm tra HTTP metrics và Tomcat meters có thực.
12. Tạo một DB/HTTP dependency giả chậm, phân biệt Connector timeout với downstream timeout.
13. Thử Spring MVC `Callable` với bounded executor; kiểm tra async timeout/cleanup.
14. Bật graceful shutdown, gửi request lúc dừng và quan sát hành vi.
15. Kiểm tra forwarded headers với proxy test có trusted network; không dùng raw client headers cho security.

### Phần C: so sánh WAR

16. Chuyển project sang WAR packaging và `SpringBootServletInitializer`.
17. Chuyển Tomcat runtime dependency sang `providedRuntime` theo build tool.
18. Deploy WAR trên external Tomcat staging tương thích.
19. Xác minh Context path theo WAR/context deployment, không theo `server.port` của embedded.
20. So sánh Actuator paths, Tomcat management/threads và logging ownership.
21. Ghi lại khác biệt về classloader, lifecycle, security, data source và SSL responsibility.
22. Khôi phục test environment, lưu số đo và các phát hiện.

Chỉ thực hiện load/chaos/deploy tests trên staging được phép; không tự tạo lỗi/đổi Connector trên production đang phục vụ người dùng.

## 44. Checklist production: Tomcat trong Spring Boot Servlet

- [ ] Đã xác nhận ứng dụng chạy **Spring MVC Servlet** chứ không nhầm với WebFlux.
- [ ] Spring Boot, Tomcat, JDK và Jakarta Servlet namespace tương thích.
- [ ] Dependencies Spring Boot được quản lý bằng BOM/plugin nhất quán.
- [ ] Đã xác định rõ executable JAR embedded hay WAR external.
- [ ] Chỉ áp dụng `server.port`/`server.tomcat.*` cho server mà Boot thực sự sở hữu.
- [ ] Context path, DispatcherServlet mapping và reverse proxy rewrite thống nhất.
- [ ] Request flow qua Connector → Filter → DispatcherServlet → Controller được kiểm thử.
- [ ] Custom Filter không bị đăng ký hai lần hoặc bypass Spring Security.
- [ ] Filter order/dispatcher async/error và ServletListener lifecycle được hiểu đúng.
- [ ] Custom Tomcat Valve chỉ dùng khi cần, đúng scope và version API.
- [ ] Thread pool, connection backlog và JDBC/HTTP pools được sizing theo workload.
- [ ] Connector connection timeout không bị hiểu nhầm là full request deadline.
- [ ] Có timeout và retry/idempotency phù hợp cho database/downstream.
- [ ] Có bounded executor/queue cho Servlet async và background tasks.
- [ ] HTTP sessions nhỏ, có TTL, cookie/security policy và strategy nhiều replicas.
- [ ] DataSource thuộc Spring hay JNDI/Tomcat có owner, driver classloader và pool config rõ.
- [ ] TLS terminator/keystore và proxy forwarded-header trust được cấu hình đúng.
- [ ] Không expose Actuator/metrics/management endpoints công khai thiếu bảo vệ.
- [ ] Có access logs, application logs, JULI/container logs và central collection/retention.
- [ ] Giám sát HTTP RED, Tomcat busy threads, JVM heap/GC, JDBC pool và proxy errors.
- [ ] Có health/readiness probes với semantics phù hợp; health UP không bị coi là SLO đạt.
- [ ] Có graceful shutdown/drain và session/async cleanup.
- [ ] WAR deployment không đóng gói trùng incompatible Tomcat/Jakarta Servlet APIs.
- [ ] External Tomcat MBeans/Connector/TLS thuộc container operations, không bị kỳ vọng tự đổi qua WAR properties.
- [ ] Có integration test chạy embedded Tomcat thật bên cạnh MockMvc.
- [ ] Có regression tests cho 404/400/401/403/500, errors/async/proxy/TLS.
- [ ] Không ghi raw Cookie, Authorization, session ID hoặc dữ liệu cá nhân vào logs/metrics.
- [ ] Có capacity test, staging, canary, rollback và quy trình nâng version.
- [ ] Không sửa nhiều resource limits cùng lúc khi chưa định vị bottleneck.
- [ ] Có runbook chẩn đoán theo tầng Connector/Servlet/Spring MVC/service/downstream.
- [ ] Ranh giới ownership application/platform/Tomcat admin được ghi rõ trước khi triển khai.

**Tomcat trong Spring Boot Servlet là servlet engine và HTTP server làm nền cho Spring MVC, còn Spring Boot tổ chức cách ứng dụng được cấu hình, khởi động, đóng gói và vận hành.** Hiểu đúng **Connector → Catalina/Servlet → FilterChain → DispatcherServlet → Controller → response**, và phân biệt **embedded JAR** với **external WAR**, giúp đội phát triển chọn điểm mở rộng phù hợp, đặt cấu hình đúng chủ sở hữu, chẩn đoán sự cố theo đúng tầng và vận hành an toàn khi ứng dụng chuyển từ máy phát triển lên production.
