# Truyền cấu hình và quản lý tài nguyên dùng chung

**Apache Tomcat nhúng (embedded Tomcat)** cho phép một ứng dụng Java tự khởi tạo và quản lý servlet container trong chính tiến trình của mình, thay vì triển khai WAR vào một Tomcat độc lập đã được vận hành sẵn. Mô hình này phổ biến với ứng dụng Spring Boot chạy bằng `java -jar`, nhưng cũng có thể dùng trực tiếp API `org.apache.catalina.startup.Tomcat`. Dù chọn cách nào, ứng dụng phải giải quyết hai vấn đề liên quan chặt chẽ: **cấu hình đi từ môi trường triển khai vào các thành phần Tomcat như thế nào**, và **ai sở hữu, chia sẻ, đóng những tài nguyên được nhiều request hoặc thành phần sử dụng**.

Một lỗi cấu hình tưởng nhỏ có thể khiến Tomcat lắng nghe sai cổng, dùng default `maxThreads` thay vì giá trị mong muốn, mở public management endpoint hoặc kết nối vào nhầm database. Một lỗi vòng đời cũng có thể gây hậu quả lớn: tạo một JDBC pool cho từng request, không shutdown scheduler khi ứng dụng dừng, đóng nhầm DataSource đang dùng chung, hoặc giữ static reference khiến Context/classloader cũ không được giải phóng.

Bài học thuộc chương **Tomcat nhúng** của mô-đun nghiên cứu kiến trúc và vận hành Apache Tomcat làm servlet container. Trọng tâm là **truyền cấu hình có kiểm soát và quản lý tài nguyên dùng chung theo đúng phạm vi/vòng đời**, bao gồm ví dụ Tomcat thuần Java, Spring Boot, JNDI, JDBC, Executor, bảo mật, giám sát, triển khai và kiểm thử production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt cấu hình do JVM, framework, Tomcat Connector, Context và application component sở hữu.
2. Thiết kế luồng truyền cấu hình từ command line, environment, files/secret manager đến đối tượng cấu hình đã kiểm tra hợp lệ.
3. Khởi tạo Tomcat embedded bằng API và áp dụng những tham số cần thiết **trước khi start**.
4. Dùng Spring Boot properties và `WebServerFactoryCustomizer` khi cần tùy biến Tomcat nhúng.
5. Phân biệt singleton trong ApplicationContext, `ServletContext` attributes, JNDI Resource, process-wide static state và shared resource ở cấp cluster.
6. Lựa chọn owner và lifecycle cho DataSource/connection pool, thread pool, scheduler, HTTP client và cache.
7. Hiểu khác biệt giữa application-managed DataSource và Tomcat-managed JNDI DataSource.
8. Tránh classloader/resource leak khi stop, restart trong test hoặc redeploy.
9. Quản lý config/secrets, TLS, runtime overrides, dynamic reload và thay đổi cần restart.
10. Thiết kế observability, bài thực hành, rollout và troubleshooting có thể kiểm chứng.

## 2. Tomcat nhúng khác Tomcat độc lập ở đâu?

Với **Tomcat độc lập**, đội vận hành thường quản lý `$CATALINA_BASE/conf/server.xml`, `context.xml`, thư viện container, script start/stop và triển khai WAR. Với **Tomcat nhúng**, ứng dụng tạo hoặc nhận một Tomcat instance qua library/framework, nên cấu hình thường được đưa vào từ code, properties và runtime environment.

| Khía cạnh | Tomcat độc lập (external) | Tomcat nhúng (embedded) |
|---|---|---|
| Ai khởi tạo container? | Script/service manager của Tomcat | Main method hoặc framework |
| Cấu hình Connector | `server.xml` và management tooling | Java API hoặc framework properties/customizer |
| Đơn vị deploy phổ biến | WAR vào webapps/Context | Executable JAR hoặc ứng dụng có embedded runtime |
| Ứng dụng sở hữu lifecycle? | Chủ yếu Tomcat độc lập | Thường application process/framework |
| DataSource | Hay dùng JNDI container-managed | Hay dùng framework-managed pool; vẫn có thể cấu hình JNDI khi phù hợp |
| Dependency/classloader | Common/Webapp phân tách rõ | Phụ thuộc cách đóng gói và bootstrap classloaders |
| JVM flags | `CATALINA_OPTS`/service script | `java -jar`, container entrypoint, service manager/JAVA_TOOL_OPTIONS |
| Restart | Restart Tomcat ảnh hưởng các WAR trong JVM | Restart app thường restart Tomcat nhúng cùng JVM |

**Embedded không có nghĩa bỏ qua Tomcat internals.** Connector, Servlet lifecycle, HTTP parser, session manager, thread pools, classloading và TLS vẫn hiện diện; khác biệt lớn là **nơi cấu hình và quyền sở hữu vòng đời**.

## 3. Bản đồ cấu hình: từ nguồn bên ngoài đến runtime

```mermaid
flowchart TD
    CMD[CLI args] --> L[Config loader / framework Environment]
    ENV[Environment variables] --> L
    FILE[Properties / YAML / config file] --> L
    SECRET[Secret provider] --> L
    L --> V[Validate + normalize + immutable settings]
    V --> T[Embedded Tomcat / Connector / Context]
    V --> D[DataSource / HTTP client / Executor]
    V --> APP[Business services / Servlet / Filters]
    T --> HTTP[HTTP requests]
    D --> HTTP
    APP --> HTTP
```

Một luồng cấu hình tốt gồm bốn bước:

1. **Load** từ các nguồn đã được cho phép.
2. **Resolve precedence** và xác định giá trị thực đang có hiệu lực.
3. **Validate** về kiểu dữ liệu, khoảng hợp lệ, điều kiện bảo mật và liên kết giữa các thông số.
4. **Apply** vào đúng component tại đúng giai đoạn lifecycle.

Không nên để mỗi Servlet tự gọi `System.getenv()` hoặc đọc file YAML trong mỗi request; cách đó có thể tạo behavior không đồng nhất, khó kiểm thử và vô tình lộ secret.

## 4. Phân biệt các lớp cấu hình

| Lớp | Ví dụ | Thời điểm áp dụng |
|---|---|---|
| JVM/process | `-Xmx`, `-Xss`, GC, truststore system properties | Trước hoặc lúc JVM start |
| Embedded Tomcat server | Base directory, Engine/Host, shutdown lifecycle | Trước Tomcat start |
| Connector | `port`, protocol, bind address, `maxThreads`, `maxConnections`, TLS | Chủ yếu trước Connector start |
| Web application Context | Context path, docBase, Servlet registrations, session settings | Trước Context start hoặc theo API hỗ trợ |
| Framework | `server.port`, Spring profiles, DataSource beans | Trong application context bootstrap |
| Shared services | JDBC pool, HTTP client, Executor, scheduler, cache | Khi tạo bean/service; đóng ở lifecycle owner |
| Request-scoped | Request ID, authentication context, transaction | Mỗi request/transaction |
| Deployment infrastructure | Image, container CPU/RAM, env/secret mounts | Deployment/Pod/service start |

Không coi `server.tomcat.threads.max` của Spring Boot và `-Xmx` là cùng một loại property: một cái điều chỉnh worker capacity thông qua container customization, một cái phải được **JVM** nhận ngay lúc khởi động.

## 5. Ưu tiên một đối tượng cấu hình đã kiểm tra hợp lệ

Một mô hình tốt là tạo **typed settings** một lần, sau đó truyền qua constructor hoặc dependency injection. Điều này tránh việc một class đọc `HTTP_PORT` tại T0, class khác đọc lại tại T1 sau một thay đổi môi trường/file và nhận giá trị khác.

Ví dụ Java 17:

```java
public record HttpSettings(
        String bindHost,
        int port,
        int maxThreads,
        int maxConnections) {

    public HttpSettings {
        if (bindHost == null || bindHost.isBlank()) {
            throw new IllegalArgumentException("bindHost is required");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("port must be 1..65535");
        }
        if (maxThreads < 1 || maxThreads > 2000) {
            throw new IllegalArgumentException("invalid maxThreads");
        }
        if (maxConnections < 1) {
            throw new IllegalArgumentException("maxConnections must be positive");
        }
    }
}
```

`record` phù hợp khi mục tiêu là cấu hình bất biến theo JVM/application startup. Giới hạn 2.000 ở trên là **business validation minh họa**, không phải giới hạn chuẩn của Tomcat; hệ thống thực phải xác định guardrails theo tải/memory budget.

Nếu dự án đang dùng Java 11, có thể dùng một class immutable thay vì record. Không bật property nóng thay đổi runtime chỉ bằng cách cho mọi thành phần đọc lại env: **environment variables của process thường không được cập nhật như một config store động**.

## 6. Nạp environment có default và fail-fast

Ví dụ loader không phụ thuộc framework:

```java
public final class SettingsLoader {
    private SettingsLoader() { }

    public static HttpSettings fromEnv() {
        String bind = System.getenv().getOrDefault(
                "HTTP_BIND_HOST", "127.0.0.1");

        int port = positiveInt("HTTP_PORT", 8080);
        int threads = positiveInt("HTTP_MAX_THREADS", 160);
        int connections = positiveInt("HTTP_MAX_CONNECTIONS", 2000);

        return new HttpSettings(bind, port, threads, connections);
    }

    private static int positiveInt(String key, int fallback) {
        String raw = System.getenv(key);
        if (raw == null || raw.isBlank()) {
            return fallback;
        }
        try {
            int result = Integer.parseInt(raw);
            if (result <= 0) {
                throw new IllegalArgumentException(key + " must be positive");
            }
            return result;
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                    "Invalid integer for setting " + key, error);
        }
    }
}
```

Điểm cần lưu ý:

- Default `127.0.0.1` phù hợp lab hoặc Tomcat nằm cùng network namespace với proxy. Trong container, cần bind interface phù hợp (thường `0.0.0.0` với network policy) nếu service phải nhận traffic từ ngoài container.
- **Fail fast** trên giá trị sai kiểu/ngoài khoảng; không “âm thầm dùng default” khi operator đã khai báo giá trị lỗi.
- Không log toàn bộ `System.getenv()` hoặc dump config chưa lọc vì có thể chứa password/token.
- `port=0` đôi khi hữu ích khi test và để OS chọn cổng ngẫu nhiên; ví dụ trên cố tình không cho phép trong cấu hình runtime production. Unit/integration test nên dùng nhánh cấu hình riêng.

## 7. Quy tắc precedence phải rõ ràng

Một thiết kế có thể đặt thứ tự cụ thể, ví dụ:

```text
Explicit command-line overrides
    > environment variables
    > deployment config file
    > safe application defaults
```

Nhưng đây là **quy tắc tự thiết kế**, không phải thứ tự mặc định chung của mọi framework. Spring Boot có **PropertySource ordering** riêng, bao gồm command line, environment, application properties/YAML, profiles, tests, `SPRING_APPLICATION_JSON` và các nguồn khác; phải kiểm tra theo version.

Những nguy cơ thường gặp:

- Một giá trị ở CLI ghi đè file mà team đã review.
- Environment variable trong orchestrator thắng `application-prod.yml` không như người vận hành dự kiến.
- Test profile kế thừa giá trị production nhạy cảm vì loader tự viết dùng fallback sai.
- Một factory bean có cấu hình code khác `server.tomcat.*` trong file.
- Có hai chỗ cùng sửa `Connector.maxThreads` và không biết cái nào áp sau cùng.

Nên định nghĩa **mỗi property có một owner** và chỉ một đường override được kiểm soát. Khi khởi động, có thể ghi **tóm tắt config không nhạy cảm** như bind host, port, worker limit và mode với provenance được phép.

## 8. Bootstrap Tomcat nhúng bằng API Java

Ví dụ tối giản cho **Tomcat 10.1+ với Jakarta Servlet và Java 17**, dùng dependency Tomcat embed tương thích. Đây là ví dụ cấu hình, chưa phải một ứng dụng production có shutdown orchestration đầy đủ:

```java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class EmbeddedMain {
    public static void main(String[] args) throws Exception {
        HttpSettings settings = SettingsLoader.fromEnv();

        Path base = Files.createTempDirectory("tomcat-base-");
        Path docBase = Files.createTempDirectory("tomcat-docbase-");

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toAbsolutePath().toString());
        tomcat.setPort(settings.port());
        tomcat.getConnector().setProperty(
                "maxThreads", Integer.toString(settings.maxThreads()));
        tomcat.getConnector().setProperty(
                "maxConnections", Integer.toString(settings.maxConnections()));

        Context context = tomcat.addContext(
                "/orders", docBase.toAbsolutePath().toString());

        Tomcat.addServlet(context, "health", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().write("ok");
            }
        });
        context.addServletMappingDecoded("/health", "health");

        tomcat.start();
        // Trong ứng dụng thật, phải có cơ chế await/shutdown được quản lý.
    }
}
```

Khi chạy với `HTTP_PORT=8080`, đường thử nghiệm là `/orders/health`. Ví dụ cố tình dùng temporary directories để tách các instance test; **production cần đường dẫn baseDir/docBase ổn định và policy cleanup**, thay vì tạo thư mục mới không bao giờ xóa sau mỗi start.

Đối tượng `HttpSettings` được load **trước** khi tạo Connector; sau đó mã áp dụng cấu hình vào Tomcat. Khi framework tạo Tomcat thay bạn, dùng cơ chế customizer của framework thay vì khởi tạo một Tomcat thứ hai bên trong cùng ứng dụng.

## 9. Tạo server và áp dụng cấu hình trước `start()`

Lifecycle cơ bản:

```mermaid
flowchart LR
    A[Load settings] --> B[Validate settings]
    B --> C[Create Tomcat]
    C --> D[Configure Connector/Context/Resources]
    D --> E[Start Tomcat]
    E --> F[Serve requests]
    F --> G[Stop / destroy]
    G --> H[Close owned resources / cleanup]
```

Các thay đổi phù hợp với giai đoạn **trước start**:

- Host/bind address, port và Connector protocol.
- Executor/worker limits và các thuộc tính Connector.
- Context path, Servlet/Filter/Listener registrations.
- Session configuration, error pages, security constraints.
- Naming support/JNDI resources nếu dùng.
- TLS keystore/certificates hoặc SSLHostConfig theo Tomcat version.
- Tài nguyên dùng chung cần tồn tại trước khi request đầu tiên chạy.

Không coi `setProperty("maxThreads", ...)` trong một HTTP endpoint là cách an toàn để thay đổi worker limit runtime. Một số thuộc tính có thể hỗ trợ điều chỉnh động qua MBean; nhiều thuộc tính khác cần restart/reinit và không có semantics nhất quán. Với connector-level settings, dùng **controlled restart/rolling rollout** trừ khi đã xác minh chính xác thao tác động.

## 10. `baseDir`, `docBase`, thư mục tạm và ranh giới vòng đời

Trong Tomcat embedded:

- `baseDir`: thư mục làm nền cho một số hoạt động/trạng thái Tomcat instance.
- `docBase`: vị trí tài nguyên của web application Context theo cách add Context/Webapp.
- Temporary/work directories có thể chứa compiled JSP, cache, unpacked resources hoặc file runtime.
- Log/output path có thể do JULI/framework/container logging quản lý.
- Uploaded files và generated reports không nên vô tình phụ thuộc thư mục tạm bị xóa khi restart.

Trong test, một `baseDir` riêng cho mỗi embedded instance tránh đụng state/cổng hoặc file. Trong production, cần xác định rõ:

1. Thư mục nào có thể ghi.
2. Thư mục nào cần tồn tại qua restart.
3. Ai chịu trách nhiệm cleanup.
4. Dung lượng disk và file permissions.
5. Có mount read-only image hay không.
6. Quyền sở hữu logs, JSP compilation, temporary uploads và diagnostics.

Đừng lấy `CATALINA_HOME` của Tomcat độc lập làm giả định tự động đúng cho executable JAR nhúng.

## 11. Cấu hình HTTP Connector: giới hạn nào áp ở đâu?

| Tham số | Ý nghĩa | Cần quan sát |
|---|---|---|
| `port`, bind address | Địa chỉ listener | Port conflict, network exposure |
| `maxThreads` | Worker concurrency với pool nội bộ phù hợp | Busy workers, queue, CPU/DB wait |
| `maxConnections` | Số socket connections Connector giữ/cho phép | Open connections, FD/native memory |
| `acceptCount` | OS listen backlog được yêu cầu | TCP connect latency/refused/OS backlog |
| `connectionTimeout` | Timeout trạng thái connection/request tương ứng | Slow clients, proxy timeouts |
| `keepAliveTimeout` | Chờ request tiếp theo trên keep-alive connection | Idle sockets, reuse/churn |
| `maxKeepAliveRequests` | Giới hạn reuse theo Connector/protocol | Connection churn |
| Executor settings | Pool/shared queue của worker | Task saturation và rejection behavior |

**Không đồng nhất `maxConnections` với concurrent HTTP requests**: HTTP/2 multiplexing, keep-alive, WebSocket và Servlet async thay đổi quan hệ connection/request/thread. Khi Tomcat dùng **shared Executor**, giới hạn worker có thể được quyết định tại Executor thay vì `maxThreads` của riêng Connector.

Mọi giá trị tối ưu phải được đo với workload, JVM CPU quota, memory budget và downstream capacity, không lấy mặc định từ một hệ thống khác.

## 12. Spring Boot tích hợp embedded Tomcat như thế nào?

Khi dùng Spring Boot với Servlet web starter và embedded Tomcat, Spring thường:

1. Đọc và kết hợp configuration properties thành `Environment`.
2. Khởi tạo `ApplicationContext` và các bean.
3. Tạo `ServletWebServerFactory` thích hợp (ví dụ `TomcatServletWebServerFactory`).
4. Áp dụng `WebServerFactoryCustomizer` và server properties.
5. Tạo Tomcat embedded, đăng ký Servlet, Filter, Listener.
6. Start web server và hoàn tất startup/readiness theo lifecycle framework.
7. Khi shutdown, dừng web server rồi dọn các bean/tài nguyên theo phụ thuộc vòng đời.

Điểm quan trọng: **Spring Boot sở hữu Tomcat embedded instance theo mặc định của ứng dụng Servlet**. Bạn không cần gọi `new Tomcat()` trong một bean thông thường chỉ để đặt port; làm vậy có thể tạo một HTTP server thứ hai, mở thêm listener và gây khó quản lý lifecycle.

## 13. Cấu hình Spring Boot qua `application.yml`

Một ví dụ cho Spring Boot hiện đại có Tomcat Servlet stack:

```yaml
server:
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 160
      min-spare: 20
    max-connections: 2000
    accept-count: 100

spring:
  application:
    name: orders-service
  lifecycle:
    timeout-per-shutdown-phase: 30s

management:
  endpoints:
    web:
      exposure:
        include: health,info
```

**Lưu ý phiên bản:** property names và behavior phụ thuộc Spring Boot/Tomcat version. Ví dụ trên chỉ minh họa kiểu cấu hình thường gặp ở Spring Boot 3.x và không tự bảo đảm tương thích Boot 2.x hoặc mọi bản mới.

Các điểm cần làm rõ:

- `server.servlet.context-path` là context path của ứng dụng.
- `server.tomcat.threads.max` và `server.tomcat.max-connections` điều chỉnh các hạn mức khác nhau.
- `management.*` chỉ có ý nghĩa khi có dependency/cấu hình quản lý endpoint tương ứng; việc expose endpoint phải được bảo vệ.
- Khi chạy sau reverse proxy, cần cấu hình xử lý forwarded headers **chỉ từ nguồn tin cậy**; đừng tin client tự gửi `X-Forwarded-*`.
- Các giá trị ở YAML có thể bị environment/CLI override theo Spring Boot property-source precedence.

## 14. Environment overrides trong Spring Boot

Ví dụ lệnh chạy app nhúng:

```bash
# Ví dụ khi artifact executable JAR đã được build đúng.
SERVER_PORT=9090 \
SERVER_TOMCAT_THREADS_MAX=120 \
SERVER_TOMCAT_MAX_CONNECTIONS=1500 \
java -jar orders-service.jar
```

Spring Boot thường hỗ trợ relaxed binding từ environment variable dạng uppercase/underscore sang property names tương ứng, nhưng **không nên suy luận mọi tên env theo một công thức ad-hoc**. Hãy kiểm tra effective configuration và documentation đúng version.

Ví dụ điều chỉnh JVM heap:

```bash
# JVM flag phải xuất hiện trước -jar để JVM xử lý.
java -Xms256m -Xmx1024m -jar orders-service.jar
```

Chỉnh `CATALINA_OPTS` trên máy không bảo đảm ảnh hưởng executable Boot JAR: biến này thường được các **script Tomcat external** xử lý. Với embedded JAR, JVM args được cấp qua command/entrypoint/service manager hoặc một biến như `JAVA_TOOL_OPTIONS` theo chính sách runtime.

## 15. `@ConfigurationProperties` và binding kiểu dữ liệu

Đối với nhóm settings nghiệp vụ/tài nguyên của ứng dụng, nên dùng typed configuration thay vì tự gọi `Environment.getProperty()` ở mọi bean.

Ví dụ Spring Boot 3.x/Java 17:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import java.time.Duration;

@ConfigurationProperties(prefix = "app.workers")
public record WorkerSettings(
        int coreThreads,
        int maxThreads,
        int queueCapacity,
        Duration shutdownTimeout) {
}
```

YAML tương ứng:

```yaml
app:
  workers:
    core-threads: 4
    max-threads: 16
    queue-capacity: 100
    shutdown-timeout: 20s
```

Để tạo bean từ `@ConfigurationProperties`, cần bật cơ chế scan/registration (ví dụ `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(WorkerSettings.class)`). Để fail-fast với giá trị sai, có thể áp validation bằng Jakarta Validation/Bean Validation dependency phù hợp hoặc tự kiểm tra trong constructor/factory.

Không dùng `@Value` rải khắp code cho hàng chục tham số có quan hệ ràng buộc; typed configuration giúp review và test dễ hơn.

## 16. Khi nào dùng `WebServerFactoryCustomizer`?

Với embedded Spring Boot, **ưu tiên property chuẩn** như `server.port` hoặc `server.tomcat.threads.max`. Dùng customizer khi cần khả năng không được expose đầy đủ qua properties hoặc khi logic áp cấu hình phụ thuộc ứng dụng.

Ví dụ minh họa với Spring Boot/Tomcat version hỗ trợ `TomcatServletWebServerFactory`:

```java
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TomcatCustomizers {
    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    keepAliveCustomizer() {
        return factory -> factory.addConnectorCustomizers(connector -> {
            connector.setProperty("maxKeepAliveRequests", "200");
        });
    }
}
```

Những điều cần kiểm tra:

- `connector.setProperty` có hỗ trợ property đó trên protocol handler/version thực tế hay không.
- Customizer có chạy trên đúng Connector không.
- Có cấu hình nào khác ghi đè cùng thuộc tính theo thứ tự customizers không.
- Việc thay đổi có làm lệch yêu cầu proxy/keep-alive không.
- Sau deploy, kiểm tra effective state bằng JMX/metrics hoặc test.

**Không khai báo cùng một property ở YAML và customizer với hai giá trị khác nhau** mà không quy định rõ owner/precedence.

## 17. Customizer khác gì ServletContextInitializer?

| Cơ chế | Đối tượng tác động | Ví dụ |
|---|---|---|
| `WebServerFactoryCustomizer` | Embedded server factory và Connector | Keep-alive, SSL, bind/port |
| `TomcatConnectorCustomizer` | Một Tomcat Connector | HTTP protocol handler settings |
| `TomcatContextCustomizer` | Tomcat Context trong phạm vi factory | Cấu hình Context riêng Tomcat |
| `ServletContextInitializer` | `ServletContext` khi web application khởi tạo | Servlet/Filter registration, attributes |
| `FilterRegistrationBean` | Servlet Filter registration trong Spring | Filter và URL patterns |
| `ServletRegistrationBean` | Servlet registration trong Spring | Servlet mapping và init parameters |
| `@ConfigurationProperties` | Typed configuration object | Worker/JDBC/timeouts settings |
| `@Bean` lifecycle | Tài nguyên do Spring quản lý | DataSource, HTTP client, Executor |

Không dùng `ServletContextInitializer` để thay `-Xmx` hay JVM GC flags. Ngược lại, `WebServerFactoryCustomizer` không phải nơi quản lý business transaction hoặc mở một JDBC Connection cho mọi request.

## 18. Một tài nguyên “dùng chung” có thể chia sẻ ở phạm vi nào?

```mermaid
flowchart TB
    JVM[One JVM / embedded Tomcat process]
    JVM --> SYS[Process-wide resources]
    JVM --> AC[Spring ApplicationContext]
    JVM --> TC[Tomcat Context / ServletContext]
    AC --> SG[Singleton bean]
    AC --> REQ[Request-scoped state]
    TC --> ATTR[ServletContext attributes]
    JVM --> SERVER[Tomcat Connector / Executor]
    CL[Across nodes] --> STORE[DB / Redis / Broker / Object storage]
    AC -. Shared remotely .-> STORE
    TC -. Shared remotely .-> STORE
```

Các phạm vi khác nhau:

| Scope | Tồn tại trong | Chia sẻ được với ai | Hết vòng đời khi |
|---|---|---|---|
| Request | Một request/transaction | Code xử lý cùng request | Request/transaction hoàn tất |
| ServletContext | Một web application Context | Servlet/Filter/Listener cùng Context | Context stop/redeploy |
| Spring singleton | Một ApplicationContext | Các bean cùng context | ApplicationContext close |
| Tomcat Service/Server | Một embedded Tomcat instance/JVM | Connector/Context được kết nối theo cơ chế thích hợp | Tomcat process/server stop |
| JVM static | Classloader đã nạp class | Phụ thuộc classloader, không mặc nhiên mọi WAR | Classloader được giải phóng |
| Cluster shared store | Nhiều instances qua network | Những apps có quyền sử dụng | Theo lifecycle external service |

**Singleton không đồng nghĩa “một object duy nhất trên toàn cluster”.** Một Spring singleton được tạo ở mỗi ApplicationContext/Pod; khi scale từ 1 lên 10 replicas, có thể có 10 pools/schedulers/caches riêng.

## 19. Dùng `ServletContext` attribute để chia sẻ đúng phạm vi

`ServletContext.setAttribute` có thể chia sẻ một object giữa các Servlet/Filter/Listener trong **cùng web application context**.

Ví dụ listener giữ một immutable configuration object:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class SettingsContextListener implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        AppInfo info = new AppInfo("orders", "staging");
        event.getServletContext().setAttribute("app.info", info);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().removeAttribute("app.info");
    }

    public record AppInfo(String app, String environment) { }
}
```

Khi đọc từ Servlet:

```java
Object value = getServletContext().getAttribute("app.info");
if (value instanceof SettingsContextListener.AppInfo info) {
    // Đọc thông tin immutable, không mutate state dùng chung.
}
```

Đây là **memory sharing trong một JVM/Context**, không nhân bản sang các Tomcat nodes khác và cũng không mặc định chia sẻ giữa hai WAR Context. Với ứng dụng Spring, bean injection thường tốt hơn việc đặt mọi service vào `ServletContext`.

## 20. Khi nào không nên chia sẻ mutable object?

Một resource có thể dùng chung an toàn khi implementation có concurrency contract rõ. Ví dụ:

- `javax.sql.DataSource` thường được thiết kế để nhiều thread gọi `getConnection()`.
- Pool-managed HTTP client hiện đại thường hỗ trợ concurrent requests theo API.
- `ExecutorService` nhận jobs từ nhiều thread nếu lifecycle đúng.
- Immutable settings object có thể chia sẻ an toàn.
- Cache concurrent có thể chia sẻ nếu có TTL/size limits.

Nhưng:

- JDBC `Connection` riêng lẻ **không nên share đồng thời giữa HTTP requests**.
- `ResultSet`, `PreparedStatement` cần scope ngắn, đóng đúng lúc.
- `SimpleDateFormat` mutable truyền thống không thread-safe, nếu dùng cần giải pháp phù hợp; ưu tiên `java.time`.
- `HashMap` mutable thường không an toàn khi nhiều thread cập nhật không đồng bộ.
- `HttpServletRequest` và `HttpServletResponse` không phải global resources.
- `ThreadLocal` trên worker pool có nguy cơ giữ state qua requests nếu quên `remove()`.

**Dùng chung factory/pool, không dùng chung resource lease** là nguyên tắc quan trọng cho JDBC và nhiều network clients.

## 21. DataSource nên có một owner rõ ràng

Một lựa chọn phổ biến với embedded Tomcat qua Spring Boot:

- Spring tạo một `DataSource` bean, thường dựa trên một connection pool.
- Repository/transaction manager nhận cùng bean qua dependency injection.
- Mỗi transaction borrow một `Connection`, commit/rollback và trả về pool.
- ApplicationContext đóng pool khi ứng dụng shutdown theo bean lifecycle.
- Không tạo pool mỗi khi có request hoặc mỗi khi tạo repository.

```mermaid
flowchart LR
    S[Spring ApplicationContext] --> D[One owned DataSource pool]
    A[Servlet / Service A] --> D
    B[Service B] --> D
    D --> C1[Connection lease 1]
    D --> C2[Connection lease 2]
    C1 --> DB[(Database)]
    C2 --> DB
```

Trong ứng dụng thuần embedded Tomcat không có Spring, main/bootstrap hoặc một dedicated lifecycle manager phải sở hữu DataSource và đóng nó khi container dừng. Không để từng Servlet tự quyết định đóng một DataSource mà các Servlet khác vẫn đang dùng.

## 22. Spring Boot: ví dụ pool được tạo qua framework

Ví dụ với ứng dụng Spring Boot dùng HikariCP và JDBC driver phù hợp:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.example:5432/orders
    username: orders_app
    password: REPLACE_VIA_SECRET_PROVIDER
    hikari:
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 3000
      max-lifetime: 1800000
```

Đây là **snippet minh họa**, không lưu password production trong source/config được commit. Trong môi trường thật, dùng secret manager hoặc môi trường đã có access control, xác nhận framework lấy đúng secret.

Điểm khác biệt:

- `maximum-pool-size` là giới hạn tối đa **của pool Hikari ở một application instance**, không phải toàn cụm.
- `connection-timeout` là thời gian chờ mượn connection; **không** giới hạn SQL execution time.
- `max-lifetime` liên quan vòng đời physical connection, cần cân đối với DB/proxy/network idle policies.
- JDBC URL, TLS verification, username và driver settings phải đúng database.
- Framework thường auto-configure DataSource nếu dependency/config đáp ứng điều kiện; đừng giả định luôn có Hikari trong mọi project.

Nếu đã có một `DataSource` được đăng ký thủ công, auto-configuration có thể back off tùy conditional bean logic. Hãy xác minh **bean thực tế** và số connection pools đang chạy.

## 23. Tạo pool thủ công: gắn cleanup ngay với owner

Ví dụ Java thuần khi không dùng DI framework:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;

public final class DataSourceOwner implements AutoCloseable {
    private final HikariDataSource pool;

    public DataSourceOwner(String url, String user, String secret) {
        HikariConfig config = new HikariConfig();
        config.setJdbcUrl(url);
        config.setUsername(user);
        config.setPassword(secret);
        config.setMaximumPoolSize(12);
        config.setConnectionTimeout(3_000L);
        pool = new HikariDataSource(config);
    }

    public HikariDataSource dataSource() {
        return pool;
    }

    @Override
    public void close() {
        pool.close();
    }
}
```

Code sử dụng `DataSourceOwner` phải đảm bảo:

1. **Chỉ tạo một owner theo phạm vi mong muốn**, không tạo theo request.
2. Truyền `pool` vào Servlet/service bằng constructor hoặc registry có lifecycle.
3. Mỗi request gọi `getConnection()` và `Connection.close()` (try-with-resources).
4. Khi dừng nhận request và đã drain, owner gọi `close()` đúng một lần.
5. Nếu tạo pool không thành công giữa bootstrap, không start Tomcat ở trạng thái thiếu dependency.

Cần dependency HikariCP/JDBC driver tương thích; đoạn code không tự thực hiện secret rotation hoặc DB failover.

## 24. Hai lần `close()` khác nhau về nghĩa

| Đối tượng | `close()` thường có nghĩa | Ai gọi? |
|---|---|---|
| `Connection` borrow từ pool | Trả connection lease về pool | Code xử lý transaction |
| `PreparedStatement`, `ResultSet` | Giải phóng resources của statement/result | Code dùng JDBC |
| `HikariDataSource` hoặc pool owner | Đóng physical connections và quản lý thread pool | Owner của DataSource |
| HTTP client pool | Đóng connections/threads thuộc client | Owner của client |
| File/stream | Đóng file descriptor hoặc stream | Code sở hữu handle |
| ExecutorService | Dùng `shutdown()`/`awaitTermination()`, không mặc nhiên `close()` trên mọi API/JDK | Owner của Executor |

Một Servlet không được gọi `dataSource.close()` trên pool singleton khi kết thúc request. Ngược lại, nếu không gọi `connection.close()` trên lease, pool có thể cạn dù số SQL request nhỏ.

Với Spring transactions, ưu tiên để transaction manager mở/đóng connection theo framework contract; không tự commit hoặc đóng connection được framework đang quản lý theo cách phá transaction.

## 25. Khi nào embedded Tomcat cần JNDI?

JNDI cho phép code lookup resource như:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Orders");
```

Trong Tomcat external, JNDI resources thường do container cấu hình từ `context.xml` hoặc `server.xml`. Với Tomcat nhúng, **bạn phải bật naming và đăng ký resources** nếu muốn dùng Tomcat JNDI; không nên giả định JNDI đã được setup chỉ vì có library Tomcat.

Những trường hợp cân nhắc JNDI trong embedded:

- Di chuyển ứng dụng WAR truyền thống phụ thuộc `java:comp/env`.
- Giữ một hợp đồng tài nguyên chuẩn giữa các runtime.
- Có integration yêu cầu component environment naming.
- Có chính sách external configuration cho container resource.

Nếu ứng dụng Spring Boot đã inject một `DataSource` do framework quản lý, thêm Tomcat JNDI pool thứ hai chỉ để có “tính enterprise” thường không có lợi. Chọn **một mô hình ownership** rồi giữ nhất quán.

## 26. Tomcat naming và `ContextResource` trong raw embedded

Ví dụ ý tưởng cho Tomcat 10.x API khi các JNDI components/DBCP factory tương ứng đã có trong runtime classpath:

```java
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import org.apache.tomcat.util.descriptor.web.ContextResource;

public final class NamingSetup {
    public static void configure(Tomcat tomcat, Context context) {
        // Phải làm trước khi Context/Server được start.
        tomcat.enableNaming();

        ContextResource jdbc = new ContextResource();
        jdbc.setName("jdbc/Orders");
        jdbc.setType("javax.sql.DataSource");
        jdbc.setAuth("Container");
        jdbc.setProperty("factory",
                "org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory");
        jdbc.setProperty("driverClassName", "org.postgresql.Driver");
        jdbc.setProperty("url",
                "jdbc:postgresql://db.internal.example:5432/orders");
        jdbc.setProperty("username", "orders_app");
        jdbc.setProperty("password", "REPLACE_WITH_SECURE_SECRET");
        jdbc.setProperty("maxTotal", "12");

        context.getNamingResources().addResource(jdbc);
    }
}
```

**Quan trọng khi áp dụng:**

- Mẫu giả định class `ContextResource`, `Tomcat.enableNaming()` và factory tương thích với Tomcat version; kiểm tra API/packaging cụ thể khi build.
- Driver JDBC và factory phải được nạp từ classloader phù hợp với resource được tạo. Đừng chỉ xác minh trong IDE: cần kiểm thử **executable JAR/container image thực**.
- `javax.sql.DataSource` và `javax.naming` thuộc Java SE, **không đổi thành `jakarta.sql`/`jakarta.naming`** khi sử dụng Tomcat 10.x/Jakarta Servlet.
- Không lưu credential production trong Java source hoặc log; example password là placeholder.
- Nếu dùng Spring Boot, việc bật JNDI qua Tomcat customization có thể phải diễn ra trước lúc Context được khởi tạo và phức tạp hơn cấu hình Spring DataSource thuần; không dùng snippet raw này như một drop-in Boot bean.

Sau khi start, cần lookup thử `java:comp/env/jdbc/Orders` và borrow/trả một connection để xác nhận resource được tạo đúng.

## 27. Shared JNDI resource qua `GlobalNamingResources`

Tomcat có thể đăng ký resource ở phạm vi server và tạo `ResourceLink` để một Context nhìn thấy resource global.

Một sơ đồ:

```mermaid
flowchart TD
    T[Embedded Tomcat Server] --> G[GlobalNamingResources: jdbc/SharedOrders]
    G --> L1[Context A: ResourceLink jdbc/Orders]
    G --> L2[Context B: ResourceLink jdbc/Orders]
    L1 --> A[WAR /orders-A]
    L2 --> B[WAR /orders-B]
```

Minh họa API (cần kiểm tra khả năng của version/runtime factory):

```java
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import org.apache.tomcat.util.descriptor.web.ContextResource;
import org.apache.tomcat.util.descriptor.web.ContextResourceLink;

public final class GlobalDataSourceSetup {
    public static void link(Tomcat tomcat, Context context,
                            ContextResource sharedResource) {
        // Naming phải được enable trước khi Tomcat start.
        tomcat.enableNaming();
        tomcat.getServer().getGlobalNamingResources()
                .addResource(sharedResource);

        ContextResourceLink link = new ContextResourceLink();
        link.setName("jdbc/Orders");
        link.setGlobal("jdbc/SharedOrders");
        link.setType("javax.sql.DataSource");
        context.getNamingResources().addResourceLink(link);
    }
}
```

`sharedResource` phải được cấu hình với tên `jdbc/SharedOrders` và factory/credential/driver hợp lệ. Đoạn minh họa **không tự đảm bảo một singleton physical pool** cho mọi factory; phải xác minh `singleton`/factory semantics, ObjectName, pool instance count và lifecycle đúng Tomcat version.

Shared pool giảm số connection tiềm năng nhưng tạo **rủi ro noisy neighbor**: Context A giữ cạn pool khiến B chậm. Không dùng global resource cho nhiều ứng dụng nếu cần quota/credential/transaction policy độc lập.

## 28. Phạm vi JNDI không giống Spring singleton

Một vài cấu hình dễ bị nhầm:

- `Context.getNamingResources().addResource(...)`: resource thuộc component environment của **một Context**.
- `GlobalNamingResources`: resource đăng ký cấp Tomcat Server.
- `ResourceLink`: tên local trong Context tham chiếu resource global.
- `@Bean` singleton: một bean **trong Spring ApplicationContext**.
- `ServletContext.setAttribute`: object chia sẻ **giữa các component trong một ServletContext**.
- `static`: state gắn với **classloader đã nạp class**, không phải một singleton trên mọi WAR và mọi JVM.

Với Spring Boot chỉ chạy một web application trên một JVM, `DataSource` Spring singleton thường đã đáp ứng nhu cầu chia sẻ giữa nhiều services/repositories. JNDI ResourceLink hữu ích chủ yếu khi thật sự có **nhiều Context** và cần contract/naming riêng.

Trong multi-node cluster, **cả JNDI resource global của một Tomcat server lẫn Spring singleton đều không tự chia sẻ object memory giữa các node**.

## 29. Classloader và dependency khi dùng JNDI trong embedded

Tomcat external thường tách `Common ClassLoader` và `WebappClassLoader` với thư viện ở `$CATALINA_BASE/lib` và `WEB-INF/lib`. Với embedded Tomcat, jar packaging và launcher quyết định classloader thực tế:

- Raw Tomcat nhúng từ classpath Java thông thường có thể thấy library application-level theo bootstrap design.
- Spring Boot executable JAR có cơ chế loader/nested JARs riêng; không giả định nó giống `CATALINA_BASE/lib`.
- Tomcat JNDI factory phải load được JDBC driver và resource provider đúng classloader.
- Hai phiên bản driver/pool ở các classloader có thể gây `ClassCastException`, `ClassNotFoundException` hoặc cleanup phức tạp.
- Static registry/thread của library sống lâu có thể giữ classloader khi test/redeploy một Context.

Để xác minh: kiểm tra class/resource được nạp thành công trong **artifact đóng gói thật**, thử JNDI lookup và DB connection dưới CI/staging, xem logs và số pool instances. Không thêm JAR trùng lặp tùy tiện để chữa lỗi classloading.

## 30. Một Executor chung: lợi ích và nguy cơ

Một `ExecutorService` có thể dùng chung cho nhiều service tasks hoặc các async actions, nhưng cần giới hạn rõ:

- Số threads và queue depth.
- Loại task được phép chạy.
- Deadline/cancel policy.
- Task exception handling và metrics.
- Context propagation như trace/security với cleanup.
- Shutdown sequencing và waiting/grace period.
- Tách workload quan trọng khỏi background task nặng khi cần.

```mermaid
flowchart LR
    S[Services / Scheduled Jobs] --> E[Shared bounded Executor]
    E --> T1[Worker 1]
    E --> T2[Worker 2]
    E --> Q[Bounded task queue]
```

Không dùng một global Executor không giới hạn cho cả request-critical work và batch reporting. Một job chậm có thể chiếm mọi worker; đó là **noisy neighbor bên trong một JVM**, tương tự shared JNDI pool. Cân nhắc **bulkheads** theo mức quan trọng của công việc.

## 31. Spring-managed Executor và lifecycle

Một cách phổ biến là tạo Executor có cấu hình bằng bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class WorkerPoolConfiguration {
    @Bean(name = "ordersWorkerExecutor")
    public ThreadPoolTaskExecutor ordersWorkerExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("orders-worker-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
```

Đây là **ví dụ cấu hình cho Spring**, không phải cách thay trực tiếp Tomcat Connector worker pool. Spring sẽ quản lý lifecycle bean theo convention/implementation nếu bean được đăng ký đúng; cần xác nhận shutdown behavior ở framework version đang dùng.

Nếu định nghĩa worker settings riêng, bind chúng qua `@ConfigurationProperties` rồi validate range/queue. Không tạo `new ThreadPoolTaskExecutor()` trong mỗi request. Đừng cho phép queue không giới hạn khi traffic burst có thể vượt tốc độ xử lý.

## 32. Tomcat Connector Executor và application task Executor là hai thứ khác

Tomcat có thể dùng một `org.apache.catalina.Executor` để xử lý công việc Connector. Spring hoặc code của bạn lại có `ExecutorService` cho jobs/async business logic. Chúng **không mặc nhiên là cùng một pool**.

| Pool | Ai sở hữu thường gặp | Tác vụ |
|---|---|---|
| Tomcat Connector/Service Executor | Tomcat/framework server factory | HTTP request processing và các công việc của Connector |
| Spring `ThreadPoolTaskExecutor` | Spring ApplicationContext | `@Async`, service background tasks theo config |
| `ScheduledExecutorService` | Application/framework | Scheduled jobs và timers |
| JDBC connection pool | DataSource/framework/Tomcat naming | Borrow physical DB connections |
| HTTP client connection pool | HTTP client bean | Outbound network connections |

Nếu một request HTTP chờ future được gửi vào một application Executor đã cạn queue, thêm Tomcat `maxThreads` thường không chữa được root cause. Cần đo **từng pool/queue** và xác định deadline của mỗi loại task.

## 33. Scheduler dùng chung nhưng không được nhân đôi giữa replicas

Trong một embedded Tomcat JVM, một scheduler singleton có thể hợp lý. Nhưng khi scale out:

```text
1 JVM -> 1 scheduler instance
5 replicas -> có thể có 5 scheduler instances
```

Nếu mọi scheduler cùng chạy “tạo báo cáo thanh toán hàng ngày” thì nghiệp vụ có thể bị nhân bản.

Giải pháp tùy yêu cầu:

- Chuyển scheduled jobs sang một worker service độc lập.
- Dùng distributed lock có lease/timeout được thiết kế an toàn.
- Dùng durable queue/broker và consumer group.
- Leader election hoặc database job claim với transaction/idempotency.
- Cho phép duplicate execution nhưng **idempotent** nếu nghiệp vụ phù hợp.

Không coi `@Scheduled`/singleton bean là global cluster singleton. Một process restart có thể chạy lại job; quyền sở hữu và retry semantics phải được thiết kế theo khả năng lỗi.

## 34. HTTP client và cache cũng là tài nguyên dùng chung

Ví dụ nhiều services trong một app cần gọi downstream:

- Tạo một HTTP client/pool có connection limits, idle timeout, TLS và retry policy.
- Chia sẻ qua DI thay vì tạo một client mới per request.
- Dọn executor/socket/client khi owner dừng.
- Quản lý cookies, auth tokens, tenant isolation cẩn thận; không để mutable request-specific headers nằm trong một singleton global.
- Theo dõi active/idle/leased connections, retry counts và p95/p99 latency.

Tương tự, cache singleton cần:

- Entry count hoặc memory size cap.
- TTL/expiry/eviction policy.
- Bảo mật khi lưu dữ liệu theo user/tenant.
- Chiến lược invalidation khi nhiều replicas cập nhật cùng dữ liệu.
- Không dùng cache local làm source of truth nếu mất node sẽ mất dữ liệu nghiệp vụ.

“Dùng chung” giúp giảm chi phí khởi tạo, **không đồng nghĩa bỏ hết giới hạn hoặc kiểm soát truy cập**.

## 35. Không giữ resource trong static global registry vô thời hạn

Một mẫu nguy hiểm:

```java
public final class BadGlobalRegistry {
    // Dễ giữ pool và ClassLoader cũ khi lifecycle không rõ.
    public static Object dataSource;
    public static Object executor;
}
```

Vấn đề:

- Không biết ai tạo/đóng và khi nào.
- Unit tests có thể chia sẻ state ngoài ý muốn.
- Nếu registry nằm ở classloader sống lâu, nó có thể giữ object của ứng dụng cũ.
- Race condition khi nhiều Context cùng ghi một field.
- Không thể kiểm soát quyền truy cập theo component.
- Hot reload/redeploy khó cleanup.

Giải pháp: dùng owner object/DI bean với **lifecycle và scope rõ**, inject phụ thuộc bằng constructor. Nếu cần process-wide resource thật, cần reference counting/ownership policy hoặc một manager có start/stop contract, thay vì static setter.

## 36. Vòng đời Tomcat embedded và tài nguyên

```mermaid
sequenceDiagram
    participant Main as Main / Framework
    participant T as Embedded Tomcat
    participant R as Owned Resources
    participant LB as Proxy / Orchestrator
    Main->>R: Create pool, Executor, clients
    Main->>T: Configure Connector and Context
    Main->>T: start()
    T-->>LB: Ready after actual initialization
    LB->>T: Route requests
    LB->>T: Stop routing (drain)
    Main->>T: Graceful stop
    Main->>R: Close owned resources
    Main->>T: destroy / cleanup
```

Đây là **trình tự khái niệm**, không cố định thứ tự shutdown từng bean cho mọi framework. Trong thực tế:

- Ngừng nhận request mới.
- Cho in-flight requests hoàn tất trong deadline phù hợp.
- Ngừng scheduler/consumers mới hoặc chuyển sang chế độ drain.
- Đóng outbound clients/JDBC pool khi không còn task cần chúng.
- Dừng/destroy Tomcat và dọn tệp/threads theo ownership.

Nếu đóng DataSource **trước** khi các request đang chạy commit/rollback, sẽ gây lỗi. Ngược lại, nếu chờ tất cả WebSocket connections đóng vô hạn, JVM không bao giờ shutdown. Cần có **termination grace period** và chính sách ứng dụng cụ thể.

## 37. Raw embedded Tomcat: thiết kế shutdown có kiểm soát

Với code tự tạo `Tomcat`, ứng dụng phải quản lý `start()`/`stop()`/`destroy()` và resource ownership. Một pattern đơn giản cho service chạy lâu là:

```java
import org.apache.catalina.LifecycleException;
import org.apache.catalina.startup.Tomcat;
import java.util.concurrent.CountDownLatch;

public final class ServerRunner {
    public static void run(Tomcat tomcat) throws Exception {
        CountDownLatch forever = new CountDownLatch(1);

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
                tomcat.destroy();
            } catch (LifecycleException error) {
                System.err.println("Tomcat shutdown failed");
            }
        }, "tomcat-stop-hook"));

        tomcat.start();
        forever.await(); // Main thread chờ; JVM hook xử lý shutdown.
    }
}
```

Đây chỉ là minh họa **một phương án shutdown hook**. Nó không tự drain LB, không xử lý Windows service signals và không đóng resource owners khác. Trong ứng dụng có Spring Boot, nên dùng lifecycle của framework thay vì tự tạo shutdown hook thứ hai làm tranh đua đóng server.

Với production, chạy qua service manager/orchestrator có **termination budget** hữu hạn. Phải đảm bảo shutdown hook thực thi đủ ngắn và có phương án force-stop sau deadline; đừng chờ vô hạn các background jobs.

## 38. Spring Boot graceful shutdown

Trên các Spring Boot versions hỗ trợ, một cấu hình phổ biến:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

Điều này yêu cầu Spring Boot phối hợp dừng web server và lifecycle beans theo cơ chế framework. Nhưng:

- Không bảo đảm mọi business job hoặc WebSocket session hoàn thành.
- Không thay thế readiness/LB drain propagation.
- Không biết client đã retry một POST commit nhưng mất response hay chưa.
- Không đóng resources do code tự tạo ngoài container mà không có lifecycle.
- Không sửa được background worker leak chỉ bằng timeout dài.

Khi dùng Kubernetes, cần phối hợp `terminationGracePeriodSeconds`, preStop/draining nếu thực sự cần, ingress updates và deadline downstream. Test stop/restart với **request đang chạy** thay vì chỉ gọi health endpoint lúc idle.

## 39. `@PreDestroy`, `DisposableBean` và bean destroy methods

Với Spring/Jakarta, những lựa chọn lifecycle phổ biến:

```java
import jakarta.annotation.PreDestroy;
import org.springframework.stereotype.Component;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@Component
public class BackgroundWorkerOwner {
    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);

    @PreDestroy
    public void close() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

`@PreDestroy` được gọi khi Spring bean/context có lifecycle dọn đúng theo framework. Với Java EE/Tomcat/Boot version cũ, annotation namespace có thể khác.

Nếu đã dùng `@Bean(destroyMethod="close")` cho một custom resource thì **không** gọi `close()` riêng từ nhiều beans khác. Tốt hơn là một owner và các dependents nhận resource qua injection, để shutdown ordering rõ ràng.

## 40. Config immutability và hot reload: phân loại trước

Không phải mọi setting nên được reload tại runtime:

| Loại cấu hình | Ví dụ | Cách thay đổi an toàn thường gặp |
|---|---|---|
| JVM startup | `-Xmx`, GC, truststore options | Restart process |
| Connector/network | Port, protocol, SSL Connector config | Rolling restart trừ khi API hỗ trợ đổi động đã xác minh |
| Resource pool size | Hikari max pool hoặc HTTP client limits | API/management khi hỗ trợ, hoặc recreate resource có kiểm soát |
| Business feature flag | Bật/tắt một tính năng | Config store/feature-flag service có version |
| Request threshold | Quota/rate limit | Atomic snapshot/reload có kiểm soát |
| Secrets | DB password, API token, cert | Secret rotation protocol theo resource/driver |
| Schema/config migration | Session/JSON/DB schema | Thay đổi có version và backward compatibility |

Một config file có thay đổi trên disk **không tự đồng nghĩa** Tomcat embedded đã đọc lại nó. Env variables cấp khi container start cũng không tự cập nhật trong JVM đang chạy khi ConfigMap/Secret thay đổi ở orchestrator.

Để giảm rủi ro, ưu tiên **immutable boot-time config + rolling restart** cho Connector, ThreadPool và DataSource settings, trừ khi có nhu cầu runtime reload thật và đã kiểm thử.

## 41. Atomic snapshot khi thật sự cần dynamic config

Nếu một nhóm business settings cần thay đổi nóng, có thể xuất bản một immutable snapshot qua `AtomicReference`. Đây không phải cách tự đổi live Connector properties:

```java
import java.util.concurrent.atomic.AtomicReference;

public final class RatePolicyHolder {
    public record RatePolicy(int requestsPerSecond, boolean enabled) {
        public RatePolicy {
            if (requestsPerSecond < 1) {
                throw new IllegalArgumentException(
                        "requestsPerSecond must be positive");
            }
        }
    }

    private final AtomicReference<RatePolicy> current =
            new AtomicReference<>(new RatePolicy(100, true));

    public RatePolicy snapshot() {
        return current.get();
    }

    public void update(RatePolicy validated) {
        current.set(validated);
    }
}
```

Lợi ích: mỗi request thấy một snapshot nhất quán; tránh đọc từng field mutable từ nhiều nguồn. Nhưng **phải quản lý nguồn cập nhật, xác thực, version, audit, rollback và điều kiện validation**. Nếu policy đổi trên một node, các node khác không tự cập nhật; cần config distribution ở cấp cluster.

Không để API public gửi JSON rồi trực tiếp thay cấu hình ứng dụng mà không có authentication/authorization và change control.

## 42. Secrets và cấu hình nhạy cảm

Các secrets có thể liên quan:

- Database username/password và JDBC driver options.
- TLS private keys, truststores, keystore passwords.
- Session signing keys, OAuth client secrets, API tokens.
- JMX/Actuator/exporter credentials.
- HTTP client mTLS materials.

Nguyên tắc:

1. Không hard-code trong source, `application.yml` commit hoặc container image.
2. Không in toàn bộ effective config vào logs, exception message hoặc `/actuator/env`.
3. Dùng secret manager/mounted secrets/environment theo chính sách; hạn chế quyền đọc.
4. Kiểm tra file permissions và các process cùng host/pod có thể đọc secrets không.
5. Có cơ chế rotate mà không tạo connection storm.
6. Xác định resource nào cần recreate/reconnect để dùng secret mới.
7. Bảo vệ heap dumps, JFR, thread dumps và diagnostic endpoints chứa metadata nhạy cảm.
8. Không truyền credential qua plain HTTP nội bộ nếu threat model yêu cầu TLS/mTLS.

**Secret rotation không đồng nghĩa thay một value trong config object**. Ví dụ JDBC pool đang giữ physical connections cũ; pool hoặc driver có thể cần vòng đời reconnect/recreate có kiểm soát.

## 43. TLS, reverse proxy và forwarded headers

Khi Tomcat nhúng chạy sau reverse proxy, cần xác định nơi kết thúc TLS:

**TLS termination tại proxy:**

- Public request là HTTPS, backend có thể là HTTP nội bộ.
- Tomcat phải hiểu external scheme/host/port qua trusted forwarding mechanism.
- Không tin `X-Forwarded-Proto`/`X-Forwarded-For` trực tiếp từ client ngoài trust boundary.
- Cookies và redirects phải dùng scheme/public host đúng, đặc biệt secure cookies/OAuth redirects.
- Proxy/backend timeouts/keep-alive cần phối hợp.

**TLS end-to-end tới Tomcat:**

- Embedded Connector cần keystore/certificate/truststore và cấu hình SSL theo version.
- Cert rotation có thể cần reload Connector hoặc rolling restart.
- File secrets phải có quyền và lifecycle phù hợp.
- Đồng bộ cipher/protocol policy giữa proxy, Tomcat và clients.

Với Spring Boot, dùng `server.ssl.*` hoặc customizer chỉ khi properties framework chưa đáp ứng. Với raw embedded API, SSL configuration qua `SSLHostConfig`/Connector API phụ thuộc Tomcat version; không tự đặt một chuỗi `scheme="https"` rồi coi kết nối đã được mã hóa.

## 44. Cấu hình chạy nhiều instance và tránh xung đột

Trong integration tests, một JVM có thể tạo nhiều embedded Tomcat instances. Cần tách:

- HTTP port — hai Connector không bind cùng host:port.
- `baseDir`/work/temp directories.
- JNDI naming scope và resource registrations.
- ApplicationContext/Webapp Context lifecycle.
- Executor threads và thread names.
- DataSource pool names, JMX MBean names và DB connection budgets.
- Singleton/static state, nếu code có.
- Logs/temp files và cleanup sau tests.

Một test có thể dùng port ngẫu nhiên do OS cấp thay vì hard-code 8080. Với Spring Boot, dùng `@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)` để test chạy web server thật; đừng mặc định cùng một fixed port trên CI song song.

Khi test hoàn thành, framework hoặc test harness phải đóng ApplicationContext/Tomcat; nếu không, các thread, ports và files còn tồn tại sẽ gây test flakiness.

## 45. Kubernetes ConfigMap/Secret và cập nhật cấu hình

Một cấu hình triển khai container thường dùng ConfigMap/Secret để cung cấp dữ liệu qua environment hoặc mounted volumes. Hai cách này có semantics khác nhau:

- **Environment variables** của process được thiết lập lúc khởi động; sửa ConfigMap/Secret không tự cập nhật `System.getenv()` trong JVM đang chạy.
- **Mounted volume files** có thể được kubelet cập nhật theo cơ chế eventual propagation (trừ một số cách mount như `subPath`), nhưng ứng dụng không tự reload nếu không có watcher/refresh logic.
- **Spring Cloud/config provider** có thể cung cấp refresh khi được tích hợp đúng, nhưng không phải tính năng mặc định của Tomcat embedded.
- Kubernetes rolling restart có thể áp phiên bản secret/config mới một cách kiểm soát hơn với Connector/DataSource startup config.

Quy trình tốt là version hóa configuration, theo dõi digest/build và dùng rolling rollout để tránh node A và B áp một policy khác nhau không chủ đích. Với TLS cert/DB secret rotation, kiểm thử thời điểm old/new credential cùng tồn tại.

## 46. Logging và quan sát effective config một cách an toàn

Khi khởi động, có thể ghi **metadata không nhạy cảm**:

```text
service=orders-service
environment=production
config_revision=cfg-2026-11-28
tomcat_port=8080
connector_protocol=http-nio
max_threads=160
max_connections=2000
db_pool_type=HikariCP
db_pool_max=12
shutdown_grace_seconds=30
```

Không log:

- Raw `System.getenv()` hoặc toàn bộ Spring Environment.
- JDBC URL chứa credentials, database password, OAuth token.
- Keystore/truststore password, private key, session signing secret.
- Arbitrary `ServletContext` attributes hoặc JNDI environment dump.
- `/actuator/env` output không được sanitization/authentication đầy đủ.

Kiểm chứng thực tế bằng:

1. Startup log về bind port và application ready.
2. JMX `Catalina:type=ThreadPool,*` hoặc Executor MBeans để xác nhận worker limits.
3. Metrics JDBC pool active/max.
4. JVM flags (nếu cần) và container CPU/RAM budget.
5. Health/readiness và request smoke test trên đúng node.
6. Comparison giữa config revision dự kiến và actual runtime metadata.

**Đừng coi config file đang ở disk là bằng chứng cấu hình đã được áp dụng.**

## 47. Shared resources và quan sát capacity khi scale out

Mỗi embedded Tomcat process thường sở hữu một hoặc nhiều resources riêng. Ví dụ:

```text
3 pods × 12 JDBC connections/pod = 36 potential DB connections.
Rolling update maxSurge=1:
4 pods × 12 = 48 connections at possible peak.

8 application worker threads per pod × 4 pods
= 32 worker threads total across replicas (nếu tất cả cùng cấu hình).
```

Con số trên là *tiềm năng* theo limits, không phải số resources thực sự đang active. Không dùng pool max như một đại lượng trực tiếp dự đoán throughput.

Cần tính thêm:

- Old/new replicas chạy song song.
- Nhiều ApplicationContexts/Context versions trong cùng JVM.
- Background jobs và extra JDBC pools.
- Session cache và outbound client pools.
- Database max connections còn dành cho migration/monitoring/ops.
- Startup burst khi tất cả pods đồng thời mở connections.

**Spring singleton là per ApplicationContext**, nên tăng replicas có thể tăng tổng connection/thread footprint. Vấn đề “dùng chung” trong một JVM không tự giải quyết budget khi scale out.

## 48. Khi nào cần một resource thật sự chia sẻ giữa các node?

Nếu cần dùng chung **dữ liệu hoặc coordination** qua nhiều embedded Tomcat instances, thường phải dùng một dịch vụ ngoài JVM:

| Nhu cầu | Hướng tiếp cận điển hình |
|---|---|
| Session state nhất quán qua nodes | Stateless token hoặc external session store/replication phù hợp |
| Dữ liệu nghiệp vụ | Database/shared durable store |
| Cache chung | Redis/distributed cache với TTL/consistency policy |
| File uploads | Object storage/shared file service |
| Background jobs không chạy trùng | Durable broker/queue, leader election, distributed lock |
| Distributed configuration | Config service/versioned deployment, có rollout |
| Feature flags | Feature-flag service với audit/authorization |
| Service coordination | Orchestrator/service discovery phù hợp |

Không chia sẻ một Java `Connection` hoặc `ExecutorService` object qua network bằng serialization. Những đối tượng này thuộc một process và có lifecycle/network handles riêng.

## 49. Quản lý quyền truy cập tài nguyên dùng chung

Một pool hoặc client singleton được dùng bởi nhiều thành phần phải có ranh giới quyền:

- Nhiều tenants dùng cùng DataSource: tenant filtering/schema selection và connection state reset phải được kiểm chứng.
- HTTP client shared: không dùng mutable global header chứa token của một user.
- Cache shared: key namespace không để user A đọc dữ liệu của B.
- Executor shared: quota/bulkhead để một job không chiếm hết thread/queue.
- JNDI Global Resource: mỗi Context được cấp `ResourceLink` có thể ảnh hưởng một pool chung; cần kiểm soát ACL/quota.
- Management/Actuator/JMX: chỉ cấp quyền đọc metrics cho hệ giám sát, tránh expose operations quản trị qua Internet.

**Resource sharing không chỉ là kỹ thuật performance** mà còn là quyết định isolation/security. Khi nhiều nhóm nghiệp vụ có SLA khác nhau, tách pool/Executor theo use case có thể an toàn hơn một global pool rất lớn.

## 50. Chẩn đoán lỗi cấu hình theo từng lớp

| Triệu chứng | Nguyên nhân có thể | Nơi kiểm tra |
|---|---|---|
| `BindException: Address already in use` | Port bị chiếm, nhiều embedded instances cùng cổng | OS listeners, `server.port`, embedded bootstrap |
| Tomcat lắng nghe sai địa chỉ | Default bind/override env khác dự kiến | Effective Connector address và network namespace |
| `server.tomcat.threads.max` không có hiệu lực | Customizer override, sai Boot version hoặc shared Executor | Property source, factory customizers, JMX |
| Boot `java -jar` không nhận `CATALINA_OPTS` | Entry point không xử lý biến của external Tomcat | JVM process args/entrypoint |
| `NameNotFoundException` với `jdbc/...` | JNDI naming chưa bật, resource/link chưa tạo | `enableNaming()`, Context naming resources |
| `ClassNotFoundException` của JDBC driver | Factory/classloader không thấy driver | Executable artifact packaging, dependency tree từ build review |
| Có hai pools cho một DB | Auto-config + manual bean/JNDI | Bean graph, MBeans, DB connection counts |
| DB connections tăng mỗi request | Tạo DataSource theo request | Constructor/DI scope, pool lifecycle |
| Sau shutdown thread vẫn chạy | Executor/scheduler/HTTP client không close | `@PreDestroy`, thread dump, process lifecycle |
| Reload WAR/test liên tiếp làm heap/Metaspace tăng | Static/ThreadLocal/classloader/resource leak | Retained references, thread and class count |
| File cấu hình trên volume đã đổi, app không đổi | App không có reload mechanism | Config source/update policy, restart |
| DB secret đã rotate nhưng kết nối mới lỗi | Pool vẫn dùng credential cũ | Secret revision, pool rebuild/reconnect |
| Liveness xanh nhưng readiness fail | Startup dependency chưa sẵn, app không nhận traffic | Readiness state, DB/cache, deployment |
| Một service dùng hết shared Executor | Queue không giới hạn hoặc thiếu bulkhead | Active/queue/reject metrics |
| TLS redirect về HTTP | Forwarded headers không được xử lý đúng | Trusted proxy, scheme/host/cookie config |
| Một pod nhận nhiều WebSocket hơn node khác | Connection affinity và long-lived sockets | Per-node connection/session metrics |
| `OutOfMemoryError` sau tăng pool/threads | Native/heap footprint vượt limit | JVM/cgroup memory, thread/direct buffer metrics |
| Startup thất bại do property sai | Validation fail-fast hoạt động như dự kiến | Sanitized config key/error, deployment revisions |

Khi troubleshooting, xác định **config source → effective value → owner/component → lifecycle → observed behavior**. Không đổi đồng thời vài settings rồi quy nguyên nhân cho một flag.

## 51. Những sai lầm phổ biến trong embedded Tomcat

1. **Tạo hai Tomcat instances**: Spring Boot đã sở hữu server, code lại tự `new Tomcat()`.
2. **Cho mỗi Servlet một DataSource pool**: làm tăng DB connections và khó đóng.
3. **Dùng static fields cho resource vô hạn**: classloader/test lifecycle leak.
4. **Đóng một shared pool từ request**: tất cả requests khác lỗi borrow.
5. **Quên `Connection.close()`** vì tưởng pool tự thu hồi ngay.
6. **Nhầm Tomcat Connector Executor với app `@Async` Executor**.
7. **Đặt `maxThreads` quá lớn** rồi không tính JDBC/DB capacity.
8. **Assume JNDI đã bật** trong raw embedded Tomcat.
9. **Assume file ConfigMap thay đổi thì JVM tự reload**.
10. **Dùng `CATALINA_OPTS` như với external Tomcat** cho mọi executable JAR.
11. **Nhận secrets trong CLI** và log lại `VM.command_line`.
12. **Phơi `/actuator/env` hoặc JMX RMI trên public network**.
13. **Không drain/close khi SIGTERM** và để connection pool leak qua shutdown.
14. **Thử trong IDE thành công, packaged executable JAR thất bại** do classloader/dependency.
15. **Coi singleton per JVM là singleton toàn cluster**, khiến scheduled jobs chạy trùng.

Đa số vấn đề có thể tránh bằng ba nguyên tắc: **một owner**, **một nguồn cấu hình có precedence rõ**, **một vòng đời cleanup có kiểm chứng**.

## 52. Lab 1: truyền environment vào raw embedded Tomcat

**Môi trường:** JDK 17, Tomcat 10.1-compatible embed dependencies, máy staging/lab có quyền sử dụng; không dùng production secrets.

1. Tạo `HttpSettings` và `SettingsLoader` như các ví dụ trên.
2. Tạo `Tomcat` với `baseDir`/`docBase` riêng cho lab.
3. Đọc `HTTP_PORT`, `HTTP_MAX_THREADS`, `HTTP_MAX_CONNECTIONS` và validate.
4. Áp tham số trước `tomcat.start()`, đăng ký `/orders/health`.
5. Chạy trên loopback và gửi HTTP GET để xác nhận.
6. Kiểm tra port OS và ThreadPool MBean/effective settings.
7. Đổi `HTTP_PORT` rồi **restart process**; xác nhận listener đổi đúng.
8. Thử giá trị port invalid và xác nhận startup fail-fast rõ ràng.
9. Thử cổng đã bị chiếm để thấy `BindException` và cách cleanup.
10. Dừng Tomcat, kiểm tra thread/port/temp dirs đã được đóng/dọn.

Kết quả mong muốn: hiểu **config đi từ nguồn → validation → Connector → runtime**, và startup-only settings không tự đổi khi biến môi trường thay đổi bên ngoài.

## 53. Lab 2: Spring Boot properties và customizer

1. Chuẩn bị một Spring Boot Servlet app dùng embedded Tomcat.
2. Khai báo `server.port` và `server.tomcat.threads.max` trong YAML staging.
3. Chạy app và ghi startup log/ThreadPool MBean.
4. Override `SERVER_PORT` bằng env hoặc CLI theo property source được hỗ trợ.
5. Dùng `WebServerFactoryCustomizer` cho một property như `maxKeepAliveRequests` mà dự án cần thử.
6. Xác minh callback chạy và thuộc tính hiệu lực tại runtime.
7. Thử tạo hai nguồn giá trị khác nhau cho một setting, quan sát precedence/override.
8. Di chuyển về **một nguồn duy nhất** và ghi convention.
9. Bật graceful shutdown trên staging, thử dừng khi có request ngắn.
10. Kiểm tra không còn listening socket/worker thread sau application close.

Không cố áp customizer cho mọi property nếu Spring Boot đã cung cấp property chuẩn và được xác minh.

## 54. Lab 3: một DataSource, nhiều services, một owner

1. Dựng database test với account quyền tối thiểu.
2. Cấu hình **một** Hikari DataSource bean hoặc một `DataSourceOwner` trong app raw.
3. Tạo hai services/repositories cùng nhận **một** DataSource qua constructor.
4. Tại mỗi request, borrow `Connection` bằng try-with-resources.
5. Quan sát active/idle/total DB connections khi tăng tải vừa phải.
6. Cố tình thử tạo pool per request **chỉ trong lab giới hạn thời gian/connections**, xem chi phí và số pool instances.
7. Sửa lại một owner và kiểm tra connection count không tăng theo số request.
8. Dừng app, xác minh pool và background threads cleanup.
9. Khởi động lại, xác nhận không trùng pool cũ.
10. Đo lại trong một môi trường giả lập nhiều replicas để thấy tổng connection budget.

Không dùng database production hoặc tạo connection storm không có ngưỡng dừng.

## 55. Lab 4: phân biệt JNDI resource và Spring bean

1. Chuẩn bị raw embedded Tomcat với naming được bật trước `start()`.
2. Đăng ký Context-level `jdbc/Orders` với factory và JDBC driver khả dụng.
3. Lookup bằng `java:comp/env/jdbc/Orders` và chạy `SELECT 1` trên DB test.
4. Quan sát resource lifetime, factory class và connection pool metrics.
5. Trong một Spring Boot app riêng, cấu hình DataSource do Spring quản lý và inject vào hai services.
6. So sánh startup, secret management, dependency packaging và shutdown semantics.
7. **Không** đồng thời bật thêm Hikari pool và JNDI pool trên cùng app nếu không chủ đích.
8. Thử shutdown/restart từng app, xác nhận owner đóng resource.
9. Ghi lại tên property đúng theo pool implementation và số pool instances.
10. Chọn mô hình phù hợp mục tiêu vận hành thay vì chọn vì thói quen.

Cần kiểm tra Tomcat/JNDI factory API theo phiên bản; mục tiêu lab là hiểu scope và ownership, không ép mọi môi trường phải dùng JNDI.

## 56. Lab 5: config reload và vòng đời tài nguyên

1. Dựng ứng dụng staging có immutable boot settings cho Connector và `RatePolicyHolder` cho một business threshold.
2. Ghi config revision/port/rate limit hiện hành (không có secret).
3. Update RatePolicy qua một kênh nội bộ có xác thực và version; quan sát request mới dùng snapshot mới.
4. Đổi file chứa `server.port` trên disk **mà không restart**, xác nhận Tomcat không tự đổi port chỉ vì file đã sửa.
5. Rolling restart để áp Connector setting mới.
6. Kiểm tra in-flight requests, LB drain và graceful shutdown.
7. Thử request tới backend không ready và xác minh proxy không tiếp tục route.
8. Kiểm tra scheduler/Executor/DataSource được đóng đúng owner.
9. Dùng metrics/ThreadCount/DB connections để phát hiện tài nguyên còn sót.
10. Rollback revision và ghi lại các bước an toàn.

Thực hiện trên staging, không expose endpoint thay đổi config ra Internet.

## 57. Quy trình rollout production

1. **Inventory:** xác định raw Tomcat hay Spring Boot, Tomcat/JDK/framework versions, packaging và owner.
2. **Config contract:** liệt kê keys, types, default, precedence, validation, sensitivity và cần restart hay không.
3. **Resource inventory:** DataSource, JNDI, Executor, scheduler, HTTP client, caches, listeners và scope từng resource.
4. **Capacity budget:** tính worker/queue/connection/buffer max, bộ nhớ native, DB connection totals ở mọi replicas.
5. **Security:** secret source, TLS/trust, network bind, forwarded headers, management endpoint ACL.
6. **Staging:** boot smoke, invalid config fail-fast, integration DB, JNDI naming nếu dùng, shutdown/drain.
7. **Packaging check:** chạy đúng executable JAR/container image sẽ deploy, không chỉ IDE.
8. **Canary:** rollout một instance, xác minh effective port/Connector, pools, metrics, readiness và error rate.
9. **Gradual rollout:** theo node/pod, tính cả maxSurge/old+new pool overlap.
10. **Graceful shutdown:** ngừng route, xử lý requests đang chạy, đóng resources đúng lifecycle.
11. **Observe:** so trước/sau throughput, p95/p99, JMX, JDBC waits, heap/thread/FD, restart errors.
12. **Rollback:** giữ cấu hình, image, secret revision và schema compatibility; quay về trạng thái ổn định nếu SLO xấu.
13. **Postmortem/learning:** cập nhật config ownership và runbook khi tìm thấy drift hoặc leak.

Thay đổi `server.port`, JVM flags hoặc Connector protocol thường cần tạo lại runtime/rolling restart; không dùng hot reload tùy tiện cho các thành phần chưa hỗ trợ.

## 58. Checklist production

- [ ] Biết chính xác ai khởi tạo embedded Tomcat: raw `Tomcat` hay Spring Boot.
- [ ] Có một contract cấu hình rõ sources, precedence, default và validation.
- [ ] Dữ liệu cấu hình được parse một lần thành typed/immutable settings khi thích hợp.
- [ ] Không đọc environment/file trên từng HTTP request cho startup config.
- [ ] Mỗi Connector/Context setting có một owner, không bị customizer ghi đè bất ngờ.
- [ ] Biết JVM flags trong executable JAR/container entrypoint, không mặc định `CATALINA_OPTS` có hiệu lực.
- [ ] Config startup áp trước Tomcat `start()`; có kiểm tra effective values.
- [ ] `baseDir`/`docBase`/temp/log paths có quyền, dung lượng và cleanup đúng.
- [ ] `maxThreads`/Executor/`maxConnections`/`acceptCount` được chọn theo capacity thực và SLO.
- [ ] DataSource/HTTP client/Executor có **một owner** theo ApplicationContext/Context/server scope.
- [ ] `Connection` được trả qua try-with-resources; không share một lease giữa requests.
- [ ] Application-owned pool/Executor/scheduler/client được đóng khi shutdown.
- [ ] Không tạo pool hay thread scheduler mới theo mỗi Servlet/request.
- [ ] Spring singleton không bị nhầm là global singleton trên nhiều replicas.
- [ ] `ServletContext` attributes chỉ được dùng cho đúng phạm vi Context.
- [ ] Nếu dùng JNDI, naming được bật và resource/factory/JDBC driver đúng classloader.
- [ ] Không vô tình tạo hai pools độc lập cho cùng DB vì vừa có Spring vừa có JNDI.
- [ ] GlobalNamingResources/ResourceLink có đánh giá shared quota và noisy-neighbor.
- [ ] Resources dùng chung được thiết kế concurrency-safe, tránh mutable per-user state.
- [ ] Scheduled jobs không chạy trùng khi scale out nếu nghiệp vụ không cho phép.
- [ ] Secrets không ở Git/log/heap dumps không kiểm soát; có rotation plan.
- [ ] Forwarded headers chỉ được chấp nhận từ proxy đáng tin, TLS/cookies đúng scheme.
- [ ] ConfigMap/Secret reload semantics được hiểu rõ; rollout thay vì tự giả định hot reload.
- [ ] Có readiness/liveness và graceful drain cho các requests đang xử lý.
- [ ] JMX/Actuator/metrics endpoints không public hoặc có authentication/ACL phù hợp.
- [ ] Có per-node labels về config revision/build và metrics pool/threads/connection/errors.
- [ ] CI/staging test trên **đúng packaged artifact** và có shutdown/resource cleanup checks.
- [ ] Có canary, rollback và chiến lược migration tương thích khi đổi datasource/schema.

## 59. Câu hỏi tự kiểm tra

1. Khác biệt lớn nhất về cấu hình và vòng đời giữa Tomcat embedded và external Tomcat là gì?
2. Vì sao `CATALINA_OPTS` thường không tự có tác dụng với một Spring Boot executable JAR?
3. Một setting như `server.port` cần được áp ở giai đoạn nào?
4. Cấu hình immutable giúp tránh lỗi gì khi nhiều Servlet cùng dùng settings?
5. Khi nào nên ưu tiên `server.tomcat.*` và khi nào cần `WebServerFactoryCustomizer`?
6. Vì sao không nên tự tạo `new Tomcat()` trong một ứng dụng đã được Spring Boot tạo embedded server?
7. `ServletContext` attribute khác Spring singleton và JVM static field ở scope nào?
8. `javax.sql.DataSource` tại sao vẫn có `javax` dù Servlet namespace là `jakarta.servlet`?
9. Khi nào raw embedded Tomcat cần `enableNaming()`?
10. `ContextResource` và `ContextResourceLink` giải quyết vấn đề nào?
11. Resource global cấp Server có tự chia sẻ cùng physical pool giữa mọi factory không?
12. Vì sao không nên tạo `DataSource` trong constructor của từng request handler?
13. `Connection.close()` và `HikariDataSource.close()` khác nhau thế nào?
14. Một shared Executor có thể gây noisy-neighbor giữa các service tasks ra sao?
15. Vì sao Tomcat Connector Executor không phải Spring `@Async` Executor?
16. Spring `@Scheduled` singleton có đảm bảo một job duy nhất trên toàn cluster không?
17. Những tài nguyên nào cần dọn trong shutdown để tránh classloader/thread leak?
18. Vì sao thay ConfigMap có thể không làm JVM nhận config mới?
19. Làm thế nào để reload một business policy atomic mà không phá Connector lifecycle?
20. Khi DB password rotate, pool đang giữ connection cũ có cần bước gì?
21. Những yếu tố nào quyết định nên dùng JNDI hay Spring-managed DataSource?
22. Làm sao kiểm tra property hiệu lực thay vì chỉ đọc `application.yml`?
23. Sau scale out 4 pods, mỗi pool max 12, cần dự trù tối đa bao nhiêu DB connections từ nhóm đó?
24. Khi Tomcat dừng, vì sao phải drain requests trước khi đóng DataSource?
25. Khi gặp `BindException`, `NameNotFoundException` và pool timeout, nên khoanh vùng ở những lớp nào?

## 60. Kết luận

Với **Tomcat nhúng**, ứng dụng hoặc framework không chỉ sở hữu business logic mà còn chịu trách nhiệm **đưa cấu hình vào servlet container và quản lý vòng đời các tài nguyên**. Cần thiết kế một luồng cấu hình có nguồn, precedence, validation và **effective values** rõ ràng; áp đúng property vào JVM, Connector, Context hoặc Spring beans theo lifecycle của từng loại. Trong raw embedded Tomcat, bootstrap code tạo và cấu hình `Tomcat`; trong Spring Boot, ưu tiên `server.*`, `@ConfigurationProperties` và customizer đúng phạm vi thay vì tạo thêm server.

Với tài nguyên dùng chung, nguyên tắc cốt lõi là **chia sẻ factory/pool khi thread-safe, nhưng mỗi request chỉ mượn lease của mình**. DataSource, Executor, HTTP client, scheduler, cache và JNDI resources phải có owner/cleanup rõ ràng; Spring singleton, `ServletContext`, global JNDI và process static **không tự là một shared resource xuyên cluster**. Secret rotation, hot reload, graceful drain và scale out đều cần được kiểm thử theo implementation/runtime thực, không giả định mọi file đổi là JVM tự cập nhật.

Một embedded Tomcat vận hành tốt phải **khởi động từ config hợp lệ, chia sẻ đúng tài nguyên, giới hạn concurrency, giải phóng tài nguyên khi dừng và có khả năng giải thích trạng thái bằng metrics/logs**, nhờ đó tránh được cấu hình lệch, connection leak, double pool và shutdown bất ngờ trong production.

