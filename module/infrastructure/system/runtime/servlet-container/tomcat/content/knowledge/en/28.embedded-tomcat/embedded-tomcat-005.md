# Thêm Filter, Listener và Valve theo vòng đời

**Embedded Tomcat (Tomcat nhúng)** cho phép ứng dụng Java tự đóng gói, khởi tạo và điều khiển Servlet container ngay trong tiến trình của mình. Với Spring Boot, điều này thường được thể hiện qua executable JAR dùng `TomcatServletWebServerFactory`; với Java thuần, có thể tạo `org.apache.catalina.startup.Tomcat` và cấu hình các thành phần bằng API của Tomcat. Cả hai mô hình đều có thể bổ sung những hành vi chạy quanh HTTP request hoặc quanh vòng đời ứng dụng: **Servlet Filter**, **Servlet Listener** và **Tomcat Valve**.

Ba cơ chế này **không thay thế cho nhau**. Filter thuộc Jakarta Servlet API và nằm trong chuỗi lọc của một web application; Listener nhận sự kiện vòng đời của ServletContext, request, session và các thuộc tính; Valve là thành phần **riêng của Tomcat**, có thể gắn vào pipeline của Engine, Host, Context hoặc Wrapper để tham gia xử lý ở cấp container. Khi dùng Tomcat nhúng, người phát triển có nhiều quyền cấu hình hơn, nhưng cũng phải quản lý đúng thứ tự đăng ký, phạm vi tài nguyên, bất đồng bộ, shutdown và sự khác biệt giữa embedded JAR với WAR chạy trên Tomcat độc lập.

Bài học hướng tới việc **tích hợp đúng theo vòng đời**: cấu hình trước khi web server khởi động, theo dõi thứ tự đi qua pipeline, không can thiệp sai security chain, không rò rỉ thread/classloader khi ứng dụng dừng và biết kiểm thử thành phần thật trong một Tomcat instance. Ví dụ dùng **Spring Boot 3.x, Tomcat 10.1 và Jakarta Servlet**; những tên API, thuộc tính, cơ chế auto-registration và defaults có thể khác ở Spring Boot/Tomcat khác phiên bản. Với Tomcat 9, namespace Servlet chính là `javax.servlet`; từ Tomcat 10 trở đi, ví dụ dùng `jakarta.servlet`.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Giải thích vai trò khác nhau của Filter, Listener, Valve trong Tomcat.
2. Mô tả pipeline Engine → Host → Context → Wrapper → ApplicationFilterChain → Servlet.
3. Hiểu khi nào một thành phần được khởi tạo, xử lý request và hủy.
4. Đăng ký Filter và Listener bằng Jakarta Servlet API, Spring Boot registration beans hoặc annotation scanning.
5. Dùng `WebServerFactoryCustomizer<TomcatServletWebServerFactory>` để thêm Context Valve.
6. Lựa chọn phạm vi Engine/Host/Context và tránh áp dụng quy tắc bảo mật ngoài ý muốn.
7. Kiểm soát order, URL mapping, dispatcher types và `asyncSupported` cho Filter.
8. Phân biệt lifecycle của Spring ApplicationContext, ServletContext và Tomcat container.
9. Xử lý resource cleanup, async/error dispatch, redeploy và shutdown mà không rò rỉ tài nguyên.
10. Kiểm thử end-to-end trên embedded Tomcat thật, bao gồm logging, metrics và tình huống lỗi.

## 2. Tại sao phải phân biệt ba cơ chế?

Một request có thể cần correlation ID, yêu cầu ghi access log và cần một tác vụ lúc khởi động ứng dụng. Ba nhu cầu đó có thể tương ứng với ba cơ chế khác nhau:

| Nhu cầu | Cơ chế thường phù hợp | Lý do |
|---|---|---|
| Thêm header cho request/response, validate input hoặc authorization ở webapp | Servlet Filter | Tham gia `FilterChain` với request/response Servlet |
| Ghi nhận ServletContext khởi tạo/hủy, session tạo/hết hạn | Servlet Listener | Theo dõi sự kiện container, không bao quanh từng request |
| Gắn logic vào Tomcat pipeline ở Context/Host/Engine | Tomcat Valve | Nhìn xử lý ở mức container, đặc thù Tomcat |
| Đo HTTP access log chuẩn của container | Built-in `AccessLogValve` | Đã có cơ chế log request ở Tomcat |
| Quản lý lifecycle của Spring bean/service | `@PostConstruct`, `@PreDestroy`, `SmartLifecycle` | Sở hữu bởi Spring, không nhất thiết là ServletContext |
| Xử lý business logic | Controller/Servlet/Service | Không nên nhồi logic nghiệp vụ vào Valve |

**Không đưa mọi thứ vào Valve chỉ vì ứng dụng nhúng Tomcat.** Nếu yêu cầu có thể được giải quyết bằng API Servlet chuẩn, Filter/Listener thường portable hơn, dễ test hơn và ít phụ thuộc implementation Tomcat.

## 3. Sơ đồ vị trí trong Tomcat pipeline

```mermaid
flowchart TB
    CLIENT["HTTP client"]
    CONNECTOR["Tomcat HTTP Connector / Coyote"]
    ENGINE["Engine Pipeline / Valves"]
    HOST["Host Pipeline / Valves"]
    CONTEXT["Context Pipeline / Valves"]
    WRAPPER["Wrapper Pipeline / Valves"]
    FILTERS["ApplicationFilterChain<br/>Filter A → Filter B"]
    SERVLET["Servlet / Spring DispatcherServlet"]
    CLIENT --> CONNECTOR --> ENGINE --> HOST --> CONTEXT --> WRAPPER --> FILTERS --> SERVLET
    SERVLET -. "Response đi ngược pipeline" .-> CLIENT
```

Đây là sơ đồ khái niệm; Tomcat còn có Mapper, các basic valves, protocol processors và error handling theo từng phiên bản. Những điểm chính:

- **Valve:** tham gia pipeline Tomcat; các thành phần Engine, Host, Context, Wrapper có pipeline và basic Valve riêng.
- **Filter:** thuộc một `ServletContext` và được container đưa vào chain theo mapping/dispatcher.
- **Servlet/DispatcherServlet:** nơi xử lý HTTP ở cấp ứng dụng.
- **Listener:** không nằm trên đường tuần tự “mỗi request phải đi qua” như Filter/Valve; listener được gọi khi có **sự kiện** vòng đời hoặc thuộc tính.
- **Connector:** chịu giao thức và I/O; Filter hoặc Valve không phải cách thay thế `connectionTimeout`, TLS config hoặc NIO connector tuning.

Đừng suy rằng thứ tự mọi Valve bên trong pipeline đồng nhất qua các level. Chọn **level và vị trí gắn** theo mục tiêu, kiểm tra hành vi trên đúng bản Tomcat.

## 4. Embedded Tomcat khác WAR trên external Tomcat

| Hạng mục | Embedded Tomcat trong JAR | WAR trên Tomcat độc lập |
|---|---|---|
| Ai tạo đối tượng Tomcat/Connector? | Ứng dụng hoặc Spring Boot | Administrator/service container |
| Cách thêm Servlet Filter | Registration bean, `ServletContextInitializer`, annotation | Descriptor, annotation, framework, Servlet API |
| Cách thêm Servlet Listener | Registration bean, initializer, annotation | Descriptor/annotation hoặc container-supported registration |
| Cách thêm Tomcat Valve | Embedded factory/programmatic Context pipeline | Container `server.xml`/Context XML hoặc API Tomcat theo quyền sở hữu |
| Phạm vi cấu hình | Trong tiến trình web server do ứng dụng tạo | Container có thể host nhiều WAR |
| Classpath/lifecycle | Các thư viện server đi kèm executable artifact | Container và webapp có classloader/lifecycle riêng |
| `server.tomcat.*` của Spring Boot | Áp dụng theo Boot embedded server support | Không tự thay Connector của Tomcat ngoài |

Trong một WAR, khai báo `@WebFilter` có thể là giải pháp hợp lệ dù Spring Boot embedded factory không tồn tại. Nhưng bean tùy biến `TomcatServletWebServerFactory` **chỉ tác động khi Boot thực sự tạo embedded server**, không mặc định thay đổi Tomcat service đang chứa WAR.

## 5. Phân biệt vòng đời container, Context và request

Một embedded Tomcat instance đi qua nhiều lớp vòng đời:

```mermaid
flowchart TD
    CONFIG["1. Tạo và cấu hình Tomcat/Factory"]
    CONTEXT["2. Tạo Context, đăng ký Filter/Listener/Valve"]
    START["3. Khởi động Tomcat lifecycle và ServletContext"]
    INIT["4. Listener contextInitialized,<br/>Filter.init, Servlet.init theo lifecycle"]
    REQ["5. HTTP requests và dispatcher lifecycle"]
    STOP["6. Ngừng nhận requests / stop"]
    DESTROY["7. Filter.destroy, Servlet.destroy,<br/>contextDestroyed, Valve stop"]
    RELEASE["8. Giải phóng executor, pool, sockets, references"]
    CONFIG --> CONTEXT --> START --> INIT --> REQ --> STOP --> DESTROY --> RELEASE
```

Sơ đồ biểu thị **thứ tự tổng quan**, không phải một danh sách callback tuần tự tuyệt đối cho mọi plugin. Cần phân biệt:

- ServletContextListener nhận `contextInitialized()` khi Context được khởi tạo và `contextDestroyed()` khi Context dừng.
- Filter nhận `init(FilterConfig)` trước khi được sử dụng và `destroy()` khi rời service.
- Servlet có `init()` và `destroy()`, có thể init eager/lazy theo cấu hình.
- Valve gắn với lifecycle Tomcat component/pipeline; Tomcat có thể gọi lifecycle callbacks của Valve ở thời điểm riêng so với Servlet.
- Request/Session listeners chỉ nhận các sự kiện có liên quan, không chỉ khởi động/dừng.
- Khi embedded server và Spring context shutdown, việc dọn bean, executor và Servlet components còn phụ thuộc ownership/lifecycle tích hợp.

Không sử dụng ServletContextListener thay cho toàn bộ shutdown management của Spring bean có connection pool hoặc background tasks.

## 6. Servlet Filter là gì?

`jakarta.servlet.Filter` là thành phần chuẩn trong Servlet API. Ba phương thức chính:

```java
public interface Filter {
    default void init(FilterConfig filterConfig)
            throws ServletException {}

    void doFilter(ServletRequest request,
                  ServletResponse response,
                  FilterChain chain)
            throws IOException, ServletException;

    default void destroy() {}
}
```

Khi request khớp mapping và dispatcher type, container gọi `doFilter()`. Trong method đó, filter có thể:

1. Kiểm tra request, gắn attributes hoặc wrap request/response.
2. Trả lỗi sớm và không gọi `chain.doFilter()`.
3. Gọi `chain.doFilter()` để chuyển tới filter kế tiếp hoặc Servlet.
4. Sau khi chain trả về, làm cleanup/logging phù hợp.

Điều kiện quan trọng là **gọi chain đúng cách**. Quên `chain.doFilter()` khiến request không tới Servlet; gọi hai lần có thể gây side effects, response đã commit hoặc hành vi ngoài mong muốn.

## 7. Code Filter: request correlation ID có phạm vi an toàn

Ví dụ Filter tạo request ID phía server, không echo nguyên giá trị header người dùng đưa vào:

```java
package com.example.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;

public final class RequestIdFilter implements Filter {

    public static final String ATTRIBUTE =
        RequestIdFilter.class.getName() + ".requestId";

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        if (!(request instanceof HttpServletRequest)
                || !(response instanceof HttpServletResponse)) {
            chain.doFilter(request, response);
            return;
        }

        String requestId = (String) request.getAttribute(ATTRIBUTE);
        if (requestId == null) {
            requestId = UUID.randomUUID().toString();
            request.setAttribute(ATTRIBUTE, requestId);
        }

        ((HttpServletResponse) response)
            .setHeader("X-Request-ID", requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            // Dọn ThreadLocal/MDC ở đây nếu Filter có gán.
            // Không xóa attribute nếu một async dispatch còn cần nó.
        }
    }
}
```

Vì Filter ở ví dụ không giữ mutable instance state theo request nên có thể được dùng lại qua nhiều threads. Trong production, correlation ID từ reverse proxy có thể được tiếp nhận **chỉ khi proxy đáng tin đã kiểm tra định dạng, chiều dài và chính sách thay thế**. Không dùng request ID làm token quyền, tên file hoặc metric tag có cardinality lớn.

Nếu tích hợp MDC, phải đặt/xóa trong `try/finally` và chủ động propagation cho async executor/callback; Filter chạy ở request thread không làm MDC tự có trong mọi task khác.

## 8. Đăng ký Filter trong Spring Boot embedded Tomcat

Cách rõ ràng trong Spring Boot 3.x là đăng ký thông qua `FilterRegistrationBean`:

```java
package com.example.config;

import com.example.web.RequestIdFilter;
import jakarta.servlet.DispatcherType;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

import java.util.EnumSet;

@Configuration
public class ServletFilterConfig {

    @Bean
    public FilterRegistrationBean<RequestIdFilter> requestIdFilter() {
        FilterRegistrationBean<RequestIdFilter> registration =
            new FilterRegistrationBean<>();

        registration.setFilter(new RequestIdFilter());
        registration.setName("requestIdFilter");
        registration.addUrlPatterns("/api/*");
        registration.setDispatcherTypes(
            EnumSet.of(DispatcherType.REQUEST)
        );
        registration.setAsyncSupported(true);
        registration.setOrder(Ordered.LOWEST_PRECEDENCE - 10);

        return registration;
    }
}
```

Trong mẫu này:

- `setFilter()` chỉ rõ instance đăng ký.
- `addUrlPatterns("/api/*")` giới hạn đường xử lý.
- `DispatcherType.REQUEST` có nghĩa filter chạy ở request dispatch ban đầu; một redispatch ASYNC/ERROR có mapping riêng.
- `setAsyncSupported(true)` cho phép filter nằm trên đường xử lý cần Servlet async, nhưng **không tự biến Filter thành asynchronous filter**.
- `setOrder()` điều chỉnh thứ tự registration trong cơ chế Spring Boot; với các registrations khác, mapping và container order vẫn phải được test.

**Không gắn thêm `@Component` vào chính `RequestIdFilter` nếu registration này đã cung cấp instance**, tránh accidental auto-registration/double execution do có hai đường đăng ký.

## 9. @WebFilter và @ServletComponentScan

Một lựa chọn khác là annotation Servlet:

```java
package com.example.web;

import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

@WebFilter(
    filterName = "requestIdFilter",
    urlPatterns = "/api/*",
    dispatcherTypes = {DispatcherType.REQUEST},
    asyncSupported = true
)
public final class AnnotatedRequestIdFilter
        implements jakarta.servlet.Filter {

    private final RequestIdFilter delegate = new RequestIdFilter();

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        delegate.doFilter(request, response, chain);
    }
}
```

Đây là một phương án thay thế dùng lại logic `RequestIdFilter` ở phần trước bằng delegation. Không đăng ký đồng thời class này và RegistrationBean cho cùng mục đích, nếu không dễ tạo hai Filter thực thi cùng logic.

Với embedded Spring Boot, có thể cần `@ServletComponentScan` để scan các thành phần `@WebFilter`, `@WebServlet`, `@WebListener` trong package được cấu hình:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.web.servlet.ServletComponentScan;

@SpringBootApplication
@ServletComponentScan(basePackages = "com.example.web")
public class ShopApplication {
    public static void main(String[] args) {
        org.springframework.boot.SpringApplication.run(
            ShopApplication.class, args);
    }
}
```

Khi WAR chạy trên external Tomcat, Servlet container có cơ chế annotation scanning riêng và `@ServletComponentScan` của embedded Boot không thay thế mọi quy tắc deploy.

**Chỉ chọn một cơ chế đăng ký chính cho cùng Filter.** Annotation scanning, Spring bean auto-registration, RegistrationBean và `web.xml` có thể chồng lấp khiến filter chạy hai lần hoặc thứ tự ngoài mong muốn.

## 10. Đăng ký Filter bằng ServletContextInitializer

Spring Boot có hook `ServletContextInitializer` để đăng ký trực tiếp qua Servlet API trong giai đoạn container startup:

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.FilterRegistration;
import org.springframework.boot.web.servlet.ServletContextInitializer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.EnumSet;

@Configuration
class DynamicServletConfig {

    @Bean
    ServletContextInitializer addCorrelationFilter() {
        return servletContext -> {
            FilterRegistration.Dynamic registration =
                servletContext.addFilter(
                    "correlationFilter", new RequestIdFilter());

            if (registration == null) {
                throw new IllegalStateException(
                    "Filter name is already registered");
            }

            registration.setAsyncSupported(true);
            registration.addMappingForUrlPatterns(
                EnumSet.of(DispatcherType.REQUEST),
                false,
                "/api/*");
        };
    }
}
```

Dòng `false` nghĩa là mapping được thêm theo tham số `isMatchAfter=false` của Servlet API, ảnh hưởng vị trí tương đối so với mappings đã tồn tại. Không xem nó là một **order number** chung cho mọi Filter. Phải kiểm tra thứ tự chain thật.

Đây là **một cách thay thế** `FilterRegistrationBean`, không phải cấu hình nên bật đồng thời cho cùng `RequestIdFilter`. Đăng ký dynamic phải diễn ra ở thời điểm ServletContext cho phép; sau khi Context đã khởi tạo, một số lệnh dynamic registration có thể ném `IllegalStateException`.

## 11. Thứ tự Filter được quyết định bởi những gì?

Có nhiều lớp chi phối Filter execution:

- Registration order khi dùng Spring Boot `FilterRegistrationBean.setOrder()`.
- URL patterns và servlet-name mappings.
- Dispatcher types mà Filter được đăng ký.
- Servlet specification và thứ tự filter mappings trong deployment descriptor.
- Spring Security có filter chain nội bộ riêng bên trong một Servlet Filter đăng ký với container.
- Framework khác có thể tự thêm Filters như tracing, encoding, metrics hoặc error handling.

Trong một request đi qua A rồi B, khi gọi `chain.doFilter()` theo kiểu nested:

```text
Filter A: before
  Filter B: before
    Servlet / DispatcherServlet
  Filter B: after
Filter A: after
```

Do đó, nếu ghi elapsed time ở phần `finally`, một Filter ở ngoài đo cả công việc của Filter phía trong; một Filter nằm bên trong có thể không thấy thời gian của filter ngoài.

Không tin tuyệt đối vào một con số `setOrder()` nếu có security filters hoặc mappings từ web.xml; dùng integration test xác minh chain được gọi và scope chính xác.

## 12. DispatcherType: REQUEST, FORWARD, INCLUDE, ERROR, ASYNC

Jakarta Servlet có các dispatcher types chính:

| Type | Khi nào xuất hiện | Điểm cần chú ý |
|---|---|---|
| `REQUEST` | Request do client gửi vào ứng dụng | Mapping phổ biến nhất |
| `FORWARD` | RequestDispatcher chuyển request sang resource khác | Filter chỉ chạy nếu được map kiểu FORWARD |
| `INCLUDE` | Resource khác được include vào response | Không xử lý như request client mới |
| `ERROR` | Container dispatch tới error page/resource | Có thể chạy sau exception/response failure |
| `ASYNC` | AsyncContext dispatch trở lại Servlet pipeline | Có thể chạy lại Filter được map ASYNC |

Ví dụ đăng ký rõ hai loại dispatch:

```java
registration.setDispatcherTypes(
    java.util.EnumSet.of(
        jakarta.servlet.DispatcherType.REQUEST,
        jakarta.servlet.DispatcherType.ASYNC)
);
```

Không bật mọi dispatcher type để “ghi thêm log” nếu chưa hiểu tác động. Nếu Filter không idempotent, chạy lại trong `ERROR` hoặc `ASYNC` có thể tạo duplicate audit events, gắn hai correlation IDs, ghi response header sau khi đã commit hoặc tăng metrics sai.

Nếu cần một hành động **đúng một lần cho logical request**, hãy thiết kế guard bằng request attribute và phân biệt dispatch lifecycle; chỉ `REQUEST` mapping không bảo đảm Filter quan sát toàn bộ kết quả bất đồng bộ.

## 13. AsyncSupported và Servlet async lifecycle

Với Servlet dùng `request.startAsync()`, các Servlet và Filters liên quan đến request phải hỗ trợ async theo quy tắc Servlet container. Nếu một Filter trên đường đi không khai báo async support, việc `startAsync()` có thể thất bại với `IllegalStateException` hoặc request không thể chuyển sang async như dự tính.

Đối chiếu cấu hình:

```java
registration.setAsyncSupported(true);
registration.setDispatcherTypes(
    jakarta.servlet.DispatcherType.REQUEST);
```

Hai cài đặt **khác vai trò**:

- `setAsyncSupported(true)`: Filter có thể tham gia request cho phép async.
- `DispatcherType.ASYNC`: có cho Filter chạy lại trên async redispatch hay không.

Một lời gọi `chain.doFilter()` trả về sau khi Servlet gọi `startAsync()` **không có nghĩa response đã hoàn tất**. Filter đo latency bằng `System.nanoTime()` quanh chain chỉ đo thời gian dispatch hiện tại, không nhất thiết toàn bộ end-to-end async request.

Muốn đo completion thật, cần quan sát `AsyncListener.onComplete/onTimeout/onError` hoặc instrumentation được thiết kế cho async, và xử lý race/duplicate callbacks đúng cách.

## 14. Ví dụ AsyncListener đo kết thúc logic request

Ví dụ khái niệm gắn listener sau khi dispatch bắt đầu async:

```java
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import jakarta.servlet.http.HttpServletRequest;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class CompletionListener implements AsyncListener {

    private final long startedAtNanos;

    public CompletionListener(long startedAtNanos) {
        this.startedAtNanos = startedAtNanos;
    }

    @Override
    public void onComplete(AsyncEvent event) {
        long ms = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startedAtNanos);
        // Gửi Timer metric có tag cardinality thấp.
    }

    @Override
    public void onTimeout(AsyncEvent event) {
        // Đếm timeout; không tự ghi response đã committed.
    }

    @Override
    public void onError(AsyncEvent event) {
        // Ghi nhận error; tránh log raw request data.
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Khi bắt đầu chu kỳ async mới, có thể phải
        // đăng ký listener lại theo lifecycle quy định.
        event.getAsyncContext().addListener(this);
    }
}
```

Ví dụ gắn sau khi chuỗi Servlet trả về và request còn async:

```java
long startedAt = System.nanoTime();

try {
    chain.doFilter(request, response);
} finally {
    if (request.isAsyncStarted()) {
        request.getAsyncContext()
            .addListener(new CompletionListener(startedAt));
    } else {
        // Đồng bộ: đo thời gian từ startedAt tới đây.
    }
}
```

**Cảnh báo:** đây là minh họa kỹ thuật, không phải instrumentation hoàn chỉnh. Async request có thể complete ngay trong khoảng giữa `isAsyncStarted()` và `addListener()`, hoặc có dispatch vòng mới. Đo latency đáng tin cậy cần chiến lược đăng ký listener và đồng bộ trạng thái được kiểm thử, hoặc dùng metrics/tracing framework hỗ trợ Servlet async.

Không sử dụng callback Listener để giữ `HttpServletRequest` hoặc byte buffer lớn vượt thời gian request; chính instrumentation cũng có thể gây memory leak.

## 15. Filter và Spring Security: tránh can thiệp sai thứ tự

Trong Spring Security Servlet stack, `DelegatingFilterProxy` đưa request vào `FilterChainProxy` và những security filters nội bộ. Tên Filter và order trong container không đồng nghĩa trực tiếp với order bên trong `SecurityFilterChain` của Spring Security.

Các nguy cơ:

- Một custom Filter chặn request **trước** security chain rồi tin vào principal chưa được xác thực.
- Dùng `FilterRegistrationBean` cho một `OncePerRequestFilter` đã được Spring Security thêm vào `SecurityFilterChain`, dẫn đến chạy hai lần.
- Đọc request body mà không wrap stream an toàn, khiến authentication filter sau đó không đọc được.
- Tự xử lý Authorization header bằng logging hoặc transformation làm lộ token.
- Thay đổi order khiến CORS/CSRF/security filters không còn semantics mong đợi.

Với logic authentication/authorization, thường nên tích hợp vào **Spring SecurityFilterChain** theo đúng extension point của framework. Với correlation, logging hoặc content policy chung, xác định rõ Filter đang nằm trước hay sau security chain, và mục đích có cần principal hay không.

Không “giải quyết” lỗi 401/403 bằng cách bỏ security Filter khỏi chain.

## 16. Khi Filter không nên tự đọc request body

Một Filter có thể muốn log JSON body:

```java
String body = request.getReader()
    .lines()
    .collect(java.util.stream.Collectors.joining());
```

Đây là **anti-pattern** nếu thực hiện không có wrapper/limit:

- Servlet/request body stream thường chỉ đọc một lần; Controller có thể nhận body rỗng.
- Body lớn có thể bị giữ vào String/byte[] gây heap pressure.
- File upload multipart có thể chứa dữ liệu rất lớn hoặc nhạy cảm.
- Đọc blocking trong Filter kéo dài worker thread.
- Log body làm lộ credentials, PII, payment details.
- Với async/error dispatch, logging có thể lặp hoặc chạm vào stream đã đọc.

Nếu cần request-body logging, hãy dùng thư viện/wrapper có kiểm soát kích thước, redaction, lifecycle và chính sách loại trừ multipart/auth payload. Phần lớn trường hợp production chỉ cần method, route template, status, duration và correlation ID.

## 17. Servlet Listener: quan sát sự kiện, không bọc request

Jakarta Servlet định nghĩa nhiều loại Listener:

| Listener | Sự kiện nhận được | Ứng dụng |
|---|---|---|
| `ServletContextListener` | Context initialized/destroyed | Khởi tạo/dọn state gắn với một webapp |
| `ServletContextAttributeListener` | Context attributes được thêm/xóa/thay | Theo dõi biến động context attributes |
| `ServletRequestListener` | Request initialized/destroyed | Ghi nhận lifecycle của request |
| `ServletRequestAttributeListener` | Request attributes thêm/xóa/thay | Audit/debug có giới hạn |
| `HttpSessionListener` | Session created/destroyed | Session lifecycle metrics |
| `HttpSessionAttributeListener` | Session attribute changes | Diagnostics/lifecycle |
| `HttpSessionIdListener` | Session ID changed | Theo dõi rotation ID (không log raw ID) |
| `HttpSessionActivationListener` | Passivation/activation của session state | Phục hồi state dẫn xuất khi container hỗ trợ |

Không giả định Listener được gọi đúng một lần trong **toàn cluster**. Một `ServletContextListener` được khởi tạo trên mỗi instance/Context; `HttpSessionListener` có thể nhận sự kiện phụ thuộc cơ chế Manager/replication.

Listener không cung cấp một FilterChain và không được dùng để tự trả HTTP 403 trong mỗi request.

## 18. ServletContextListener: khởi tạo và hủy Context

Ví dụ Listener chỉ ghi nhận thời điểm khởi động của một webapp:

```java
package com.example.web;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

import java.time.Instant;

public final class StartupInfoListener
        implements ServletContextListener {

    public static final String KEY = "app.startedAt";

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.setAttribute(KEY, Instant.now().toString());
        context.log("Shop ServletContext initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.removeAttribute(KEY);
        context.log("Shop ServletContext destroyed");
    }
}
```

Listener chạy theo **vòng đời của một ServletContext**; nếu ứng dụng redeploy, Context mới nhận callback mới. Nó **không** đại diện cho JVM/Tomcat-wide startup của tất cả webapps.

Không làm thao tác khởi tạo mạng/DB không có timeout trong `contextInitialized()`, vì startup của Context có thể bị giữ vô hạn, làm readiness không ổn định. Nếu công việc cần chạy một lần duy nhất trong cluster, phải có distributed lock/leader election/job scheduler thay vì cho mỗi node Listener tự thực hiện.

## 19. Đăng ký ServletContextListener qua Spring Boot

Spring Boot hỗ trợ `ServletListenerRegistrationBean`:

```java
package com.example.config;

import com.example.web.StartupInfoListener;
import org.springframework.boot.web.servlet.ServletListenerRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ServletListenerConfig {

    @Bean
    public ServletListenerRegistrationBean<StartupInfoListener>
            startupInfoListener() {

        return new ServletListenerRegistrationBean<>(
            new StartupInfoListener());
    }
}
```

Với Listener được cung cấp theo cách này, Boot đăng ký nó với ServletContext trong quá trình khởi động embedded web server.

Các lựa chọn khác là `@WebListener` + scanning hoặc `ServletContextInitializer` gọi `servletContext.addListener(...)` khi container cho phép. **Đừng sử dụng nhiều đường đăng ký cho cùng logic**: cùng event có thể bị xử lý lặp.

Nếu cần truy cập Spring-managed dependencies trong Listener, dùng mô hình đăng ký/khởi tạo tương thích với Spring bean lifecycle. Không tự `new` một instance rồi giả định `@Autowired` sẽ hoạt động giống một Spring-managed bean.

## 20. @WebListener và Servlet component scanning

Listener theo annotation Servlet:

```java
package com.example.web;

import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

@WebListener
public class AppServletListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        event.getServletContext()
            .log("WebListener initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext()
            .log("WebListener destroyed");
    }
}
```

Nếu dùng `@ServletComponentScan` trong embedded Spring Boot, các thành phần Servlet annotation cần nằm trong phạm vi scan. Nếu dùng external Tomcat, việc nhận annotation chịu quy tắc deployment/metadata của container.

Hãy chọn **một Listener implementation và một registration path** cho cùng trách nhiệm. Ví dụ `StartupInfoListener` phần trước và `AppServletListener` phần này là hai ví dụ độc lập, không bắt buộc dùng cả hai trong dự án.

## 21. RequestListener và SessionListener có những giới hạn gì?

`ServletRequestListener` nhận lifecycle khi request vào/ra phạm vi xử lý của web application; không bảo đảm mỗi callback tương ứng một HTTP exchange ở mức Connector. `HttpSessionListener` nhận sự kiện khi session được tạo/hủy theo Session Manager.

Ví dụ thống kê session trong **một Context**, không dùng session ID làm label:

```java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.http.HttpSessionEvent;
import jakarta.servlet.http.HttpSessionListener;

import java.util.concurrent.atomic.AtomicInteger;

@WebListener
public class SessionCounterListener
        implements HttpSessionListener {

    private static final AtomicInteger COUNT =
        new AtomicInteger();

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        COUNT.incrementAndGet();
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        COUNT.decrementAndGet();
    }

    public static int localCount() {
        return COUNT.get();
    }
}
```

Ví dụ chỉ có ý nghĩa minh họa trong một JVM/webapp: restart, redeploy, session replication và listener registration có thể khiến bộ đếm không bằng số session hoạt động thực tế. Để monitoring production, ưu tiên **Session Manager metrics/JMX** hoặc metric được thiết kế rõ phạm vi.

Không dùng SessionListener để làm I/O rất chậm, gọi thanh toán hoặc xóa dữ liệu của tenant khác chỉ vì nhận `sessionDestroyed`.

## 22. Order và lifecycle của nhiều Listener

Nếu ứng dụng có nhiều `ServletContextListener`, thứ tự callback `contextInitialized` và `contextDestroyed` phụ thuộc thứ tự khai báo/đăng ký theo Servlet container specification và cơ chế registration liên quan. Với những listener đã được container xác lập theo descriptor, quá trình hủy thường tuân thủ thứ tự đảo ngược so với khởi tạo.

Không xây dựng logic khởi tạo bí mật chỉ dựa vào thứ tự giữa:

- `@WebListener` được scan.
- `ServletListenerRegistrationBean`.
- Listener trong `web.xml`.
- Listener do framework/library tự thêm.
- Spring `@PostConstruct`, `ApplicationReadyEvent` hoặc `SmartLifecycle`.

Nếu component B cần A sẵn sàng, hãy biểu đạt **dependency rõ ràng** trong Spring bean graph, khởi tạo có kiểm tra trạng thái và cleanup đối xứng. Không ép thứ tự callback không được đảm bảo qua nhiều version bằng sleep hoặc Thread.yield.

## 23. Spring ApplicationContext không đồng nhất ServletContext

Trong Spring Boot embedded:

- **Spring ApplicationContext** quản lý beans, dependency injection, lifecycle events và application configuration.
- **ServletContext** thuộc Servlet container, quản lý Servlet, Filter, Listener, Context attributes.
- **Tomcat Server/Context/Connector** có lifecycle nội bộ Tomcat riêng.
- **WebServerFactoryCustomizer** tác động đến cấu hình server **trước khi được tạo/khởi động** theo cơ chế Boot.

Ví dụ:

```text
SpringApplication.run()
  └─ Tạo / refresh Spring ApplicationContext
       ├─ Tạo auto-config và WebServerFactoryCustomizer
       ├─ Khởi tạo embedded Tomcat/ServletContext theo lifecycle Boot
       ├─ Đăng ký Servlet/Filter/Listener
       └─ Bắt đầu nhận request khi web server sẵn sàng
```

Hình trên là sơ đồ logic, không phải thứ tự từng event chính xác của mọi version Spring Boot. `ApplicationReadyEvent` khác thời điểm `ServletContextListener.contextInitialized`; cấu hình Tomcat sau khi server đã bind/started không phải lúc nào cũng có tác dụng.

Nếu mục tiêu là “chạy sau khi Spring đã sẵn sàng”, cân nhắc `ApplicationReadyEvent`. Nếu mục tiêu là “dọn bean”, cân nhắc `@PreDestroy`/`DisposableBean`/`SmartLifecycle`. Nếu mục tiêu là “Context được container tạo/hủy”, ServletContextListener phù hợp hơn.

## 24. Tomcat Valve là gì?

Tomcat `Valve` thuộc API nội bộ/container của Tomcat (`org.apache.catalina.Valve`), thường được triển khai qua `org.apache.catalina.valves.ValveBase`. Nó tham gia pipeline của Engine, Host, Context hoặc Wrapper.

Một Valve có thể thực hiện công việc trước/sau next Valve:

```java
@Override
public void invoke(Request request, Response response)
        throws IOException, ServletException {
    try {
        getNext().invoke(request, response);
    } finally {
        // Đo hoặc log theo scope của pipeline dispatch.
    }
}
```

Khác với Filter:

- Valve nhận **Tomcat-specific Request/Response** chứ không phải chỉ Servlet API interfaces.
- Valve có thể được đặt ở level container rộng hơn một webapp.
- Valve có lifecycle Tomcat (start/stop), container reference và JMX tùy implementation.
- Việc phụ thuộc trực tiếp Tomcat API làm code ít portable sang Jetty/Undertow.
- Valve đứng ở lớp khác với Spring Security/Servlet Filters; không dùng Valve để bypass chúng.

Tomcat đã có các Valve triển khai sẵn như `AccessLogValve`, `RemoteIpValve` và `ErrorReportValve`. Với nhu cầu phổ biến, ưu tiên built-in Valve được cấu hình đúng trước khi tự viết.

## 25. Ví dụ custom Valve: theo dõi dispatch chậm

Một Context Valve tối giản dùng logging của Tomcat, tránh ghi raw URL/query/cookie:

```java
package com.example.tomcat;

import jakarta.servlet.ServletException;

import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;
import org.apache.juli.logging.Log;
import org.apache.juli.logging.LogFactory;

import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class SlowDispatchValve extends ValveBase {

    private static final Log LOG =
        LogFactory.getLog(SlowDispatchValve.class);

    private final long thresholdNanos;

    public SlowDispatchValve(long thresholdMillis) {
        super(true);
        if (thresholdMillis < 1) {
            throw new IllegalArgumentException(
                "thresholdMillis must be positive");
        }
        this.thresholdNanos = TimeUnit.MILLISECONDS.toNanos(
            thresholdMillis);
    }

    @Override
    public void invoke(Request request, Response response)
            throws IOException, ServletException {

        long startedAt = System.nanoTime();
        try {
            getNext().invoke(request, response);
        } finally {
            long elapsed = System.nanoTime() - startedAt;
            if (elapsed >= thresholdNanos) {
                LOG.warn("Slow Tomcat Context dispatch: "
                    + TimeUnit.NANOSECONDS.toMillis(elapsed)
                    + " ms, status=" + response.getStatus());
            }
        }
    }
}
```

**Phạm vi đo là lần dispatch qua Valve**, không nhất thiết toàn bộ thời gian async request/WebSocket connection. Ví dụ không tự có high-cardinality tags hay full request path, giảm rủi ro log PII. Trong production nên dùng metrics/AccessLogValve chuẩn thay cho custom Valve nếu phù hợp.

`ValveBase` và các constructors/callbacks là API Tomcat, có thể thay đổi theo version. Phải biên dịch cùng những dependencies do Spring Boot/Tomcat version đang quản lý, và kiểm thử trên runtime thật.

## 26. Thêm Context Valve qua WebServerFactoryCustomizer

Với Spring Boot embedded Tomcat, dùng customizer:

```java
package com.example.config;

import com.example.tomcat.SlowDispatchValve;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.stereotype.Component;

@Component
public final class EmbeddedTomcatCustomizer
        implements WebServerFactoryCustomizer<TomcatServletWebServerFactory> {

    @Override
    public void customize(TomcatServletWebServerFactory factory) {
        factory.addContextValves(new SlowDispatchValve(1_000));
    }
}
```

Khi Boot tạo embedded Tomcat Context, Valve được thêm vào pipeline của Context do factory quản lý.

Điểm quan trọng:

1. Customizer phải được Spring scan/đăng ký **trước** khi web server được tạo.
2. Tác dụng chỉ với **embedded Tomcat** do `TomcatServletWebServerFactory` tạo.
3. `addContextValves` gắn ở **Context level**, không tự áp dụng cho mọi Engine/Host.
4. Nếu thay `TomcatServletWebServerFactory` bằng factory khác, customizer type có thể không còn phù hợp.
5. Mỗi web server instance cần có lifecycle và Valve instance phù hợp; tránh dùng static shared Valve không an toàn.
6. Đừng tạo một `@Bean TomcatServletWebServerFactory` mới chỉ để thêm Valve nếu customizer đã đáp ứng, vì việc thay factory có thể vô tình bỏ config Boot khác.

Tomcat-specific customizers là **coupling có chủ ý**: cần đánh giá khi nâng Spring Boot/Tomcat hoặc chuyển servlet engine.

## 27. Nếu cần Valve ở Engine hoặc Host thì sao?

Tomcat có pipeline tại nhiều mức:

| Level | Phạm vi logic | Rủi ro khi chọn sai |
|---|---|---|
| Engine | Nhiều Host/Context trong Engine | Một Valve ảnh hưởng rộng, kể cả webapps không liên quan |
| Host | Các Context trên virtual host | Có thể ghi hoặc tác động nhiều WAR |
| Context | Một web application | Phù hợp custom instrumentation riêng của ứng dụng |
| Wrapper | Một Servlet | Hẹp hơn, nhưng cần API/config phù hợp |

Trong embedded Spring Boot thông thường, `addContextValves` là điểm mở rộng dễ kiểm soát hơn cho một ứng dụng. Với yêu cầu Engine/Host, phải dùng **extension point hỗ trợ bởi bản Spring Boot/Tomcat đó**, ví dụ custom context/server factory lifecycle hooks hoặc Tomcat API khi tự bootstrap. Không tự suy rằng factory nào cũng có `addEngineValves` hoặc `addHostValves` với cùng tên/phạm vi.

Trong external Tomcat, container administrator thường chịu trách nhiệm đặt Valves ở Engine/Host/Context trong XML và quản trị quyền. Đừng để WAR tự thêm Valve toàn server nếu điều đó phá vỡ isolation của các tenant/ứng dụng khác.

## 28. Valve lifecycle khác Filter lifecycle

Filter gắn với một webapp và nhận:

```text
Filter.init()
  → doFilter(...) nhiều lần, nhiều thread
  → Filter.destroy()
```

Valve chịu **Tomcat lifecycle component**:

```text
Tomcat pipeline/Container được cấu hình
  → Valve được gắn vào pipeline
  → Lifecycle start theo implementation
  → invoke(...) nhiều lần, nhiều thread
  → Lifecycle stop và release resources
```

Nếu custom Valve mở thread pool, TCP connection hay log appender, nó cần dọn tài nguyên trong **lifecycle phù hợp của Tomcat**, không trông chờ ServletContextListener luôn nhìn thấy/đóng nó. Tuy vậy, tránh override lifecycle callbacks khi chưa cần; việc tùy biến `startInternal()`/`stopInternal()` và gọi super phải theo contract của `ValveBase` ở version đang dùng.

Không giữ mutable request state trong field của Valve/Filter dùng chung, ví dụ:

```java
// KHÔNG AN TOÀN: instance Valve dùng chung nhiều request.
private String currentUser;
private long requestStartedAt;
```

Các trường như vậy bị ghi đè bởi concurrent requests. Dùng biến local trong `invoke()`, request attributes hoặc metric structures thread-safe.

## 29. Custom Valve vs AccessLogValve: khi nào không cần viết mới?

Tomcat cung cấp `AccessLogValve` để ghi HTTP access logs với status, bytes và duration theo pattern. Trong embedded Spring Boot, có thể dùng tính năng access logging của Boot cho embedded Tomcat khi phiên bản hỗ trợ:

```properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.directory=logs
server.tomcat.accesslog.prefix=access.
server.tomcat.accesslog.suffix=.log
server.tomcat.accesslog.pattern=%h %t "%r" %s %b %D
```

Trong môi trường có reverse proxy, `%h` có thể là IP proxy thay vì client thật nếu RemoteIpValve/trusted proxies không được cấu hình đúng. `%r` có thể chứa query string nhạy cảm; kiểm tra data classification trước khi bật pattern.

Nếu nhu cầu chỉ là “ghi request latency và HTTP status”, built-in access log có thể đủ và dễ vận hành hơn một custom Valve. Nếu cần metrics RED/p95, cân nhắc Micrometer/Actuator instrumentation. Một Valve tự viết phù hợp khi thực sự cần điểm mở rộng **container pipeline** không có giải pháp chuẩn.

Không bật cùng một access log từ built-in, custom Valve và Filter rồi ingest tất cả như ba request khác nhau mà không nhận diện duplicates.

## 30. RemoteIpValve, proxy trust và thứ tự pipeline

Sau load balancer/proxy, Tomcat có thể thấy địa chỉ peer là địa chỉ proxy. `RemoteIpValve` có thể xử lý forwarded headers theo danh sách proxy đáng tin để xác định client IP/scheme.

Đây là nơi cần phân biệt:

- Client tự gửi `X-Forwarded-For` không phải bằng chứng đáng tin.
- Reverse proxy phải sanitize/replace các forwarded headers theo policy.
- Tomcat phải biết **internal/trusted proxies** trước khi sử dụng forwarded values.
- URL generation, access logging, security checks phụ thuộc thứ tự xử lý.
- Filter ở app layer có thể thấy thông tin request đã qua Valve/Connector processing theo cấu hình thực tế.

Không tạo custom Valve “lấy IP thật” bằng cách chọn phần tử đầu tiên của mọi `X-Forwarded-For` một cách mù quáng. Nếu Internet client có thể giả header, audit/security controls sẽ tin nhầm nguồn.

Cấu hình cụ thể `RemoteIpValve` và properties Boot như `server.forward-headers-strategy` cần xác minh theo version/topology. Không thay đổi cả hai cơ chế forwarded handling mà không kiểm tra tránh double rewriting.

## 31. Ví dụ embedded Tomcat thuần không dùng Spring Boot

Với ứng dụng nhỏ tự bootstrap `org.apache.catalina.startup.Tomcat`, có thể cấu hình Context trực tiếp:

```java
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import org.apache.tomcat.util.descriptor.web.FilterDef;
import org.apache.tomcat.util.descriptor.web.FilterMap;

import java.io.File;

public final class PlainEmbeddedTomcat {

    public static void main(String[] args) throws Exception {
        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir("./tomcat-work");
        tomcat.setPort(8080);

        // Bảo đảm Connector mặc định tồn tại trước khi start.
        tomcat.getConnector();

        Context context = tomcat.addContext(
            "", new File(".").getAbsolutePath());

        Tomcat.addServlet(
            context, "hello", new HelloServlet());
        context.addServletMappingDecoded("/hello", "hello");

        FilterDef filter = new FilterDef();
        filter.setFilterName("requestId");
        filter.setFilterClass(RequestIdFilter.class.getName());
        filter.setFilter(new RequestIdFilter());
        context.addFilterDef(filter);

        FilterMap mapping = new FilterMap();
        mapping.setFilterName("requestId");
        mapping.addURLPattern("/*");
        mapping.setDispatcher("REQUEST");
        context.addFilterMap(mapping);

        // Listener phải có thể được Context ClassLoader nạp.
        context.addApplicationListener(
            StartupInfoListener.class.getName());

        context.getPipeline().addValve(
            new SlowDispatchValve(1_000));

        try {
            tomcat.start();
            tomcat.getServer().await();
        } finally {
            tomcat.stop();
            tomcat.destroy();
        }
    }
}
```

Đây là **bộ khung minh họa**, không phải project build hoàn chỉnh: `HelloServlet` phải là một Servlet thực sự; `RequestIdFilter`, `StartupInfoListener`, `SlowDispatchValve` được định nghĩa trong các phần trước; cần thêm dependencies và runtime classpath đúng version. Quyền filesystem, Context docBase, classloader và lifecycle listeners phải được xác minh trên môi trường thật.

Ưu điểm của plain embedding là kiểm soát cấu hình trực tiếp. Nhược điểm là phải tự lo nhiều nhiệm vụ Spring Boot thường hỗ trợ: configuration, dependency injection, graceful shutdown, server lifecycle integration, observability, health checks và packaging.

## 32. Classloader: đặt Filter, Listener, Valve ở đâu?

Với executable JAR Spring Boot embedded, Tomcat libraries và application code thường cùng tồn tại trong classpath cấu trúc Boot launcher theo implementation. Khi WAR chạy trên external Tomcat, container/server libraries và webapp `WEB-INF/lib`/`WEB-INF/classes` thuộc những phạm vi loader riêng.

Quy tắc:

- Servlet Filter/Listener riêng của WAR thường thuộc **web application code**.
- Custom Valve được thêm bằng Boot customizer vào embedded Tomcat có thể được đóng gói cùng application artifact, với dependencies Tomcat được Boot quản lý.
- Valve gắn ở **container-wide Engine/Host trên external Tomcat** phải được nạp ở phạm vi classloader mà container có thể nhìn thấy; WAR không tự cung cấp class cho Common loader.
- Không copy bừa `spring-boot-starter-web` hoặc toàn bộ application JAR vào `CATALINA_HOME/lib` chỉ để container thấy Valve.
- Khi redeploy WAR, các references từ container/common threads tới class của WAR cũ có thể gây classloader leak.

Đây là một lý do để **tránh đưa code phụ thuộc application-specific beans vào Valve toàn container**. Tách logic container-level nhỏ và ổn định khỏi trạng thái của từng WAR.

## 33. Multi-thread safety và request-scoped state

Cả Filter và Valve thường được một container instance gọi đồng thời bởi nhiều request threads. Listener cũng có thể nhận callback concurrent cho events tương ứng.

Cấu hình nguy hiểm:

```java
public class BrokenFilter implements jakarta.servlet.Filter {
    private String currentRequestId;

    @Override
    public void doFilter(jakarta.servlet.ServletRequest req,
                         jakarta.servlet.ServletResponse res,
                         jakarta.servlet.FilterChain chain)
            throws java.io.IOException, jakarta.servlet.ServletException {
        currentRequestId = java.util.UUID.randomUUID().toString();
        chain.doFilter(req, res);
    }
}
```

Hai request đồng thời có thể ghi đè cùng `currentRequestId`. Biện pháp:

- Dùng **local variables** trong `doFilter()`/`invoke()`.
- Dùng `request.setAttribute()` cho dữ liệu gắn request, với kiểm soát async dispatcher.
- Nếu dùng MDC/ThreadLocal, xóa trong `finally` và propagate đúng khi bất đồng bộ.
- Dùng `AtomicLong`/Micrometer counters cho số đo được chia sẻ; không dùng field thường thiếu đồng bộ.
- Không lưu `Connection`, `HttpSession`, file upload hoặc request body dài hạn trong instance Filter/Valve.

Không giả định `@Component` scope singleton đồng nghĩa Servlet request chỉ chạy một lần tại một thời điểm.

## 34. Quản lý tài nguyên ở init/destroy: đúng owner, đúng scope

Một Filter hoặc Listener có thể cần tài nguyên bổ trợ như in-memory cache, background scheduler hoặc metrics registry. Cần biết **ai tạo và ai đóng**.

| Tài nguyên | Chủ sở hữu nên rõ | Dọn ở đâu? |
|---|---|---|
| JDBC `DataSource` do Spring quản lý | Spring bean/factory | Spring bean destroy lifecycle |
| JNDI DataSource do Tomcat quản lý | Tomcat Context/container | Container shutdown/resource lifecycle |
| Một `Filter` tự tạo executor | Filter | `destroy()` có timeout/shutdown hợp lý |
| Listener chỉ lưu `Instant` ở ServletContext | ServletContext | `contextDestroyed()` |
| Valve tự mở resource | Valve/container owner | Tomcat lifecycle stop/cleanup |
| Micrometer `MeterRegistry` của Boot | Spring | Spring-managed lifecycle |
| ThreadLocal request ID | Request processing scope | `finally { remove(); }` |

Nếu `Filter.destroy()` đóng một DataSource đang được chia sẻ bởi Controller, request còn đang xử lý có thể lỗi và pool bị đóng sớm. Ngược lại, nếu Filter tạo thread riêng và không dừng nó, classloader/application có thể không được giải phóng sau redeploy.

Trong embedded JAR, toàn tiến trình thường dừng cùng app, nhưng **không vì thế được bỏ qua cleanup**: graceful shutdown, integration tests, devtools reload và nhiều ApplicationContexts trong một JVM vẫn làm leak hiện ra.

## 35. Graceful shutdown và tình huống đang có request

Khi Tomcat nhận tín hiệu dừng:

1. Platform/gateway nên ngừng route request mới tới node (readiness/draining).
2. Tomcat bắt đầu quy trình shutdown theo cơ chế embedded server và phiên bản.
3. Requests đang xử lý có thời gian hoàn tất theo graceful shutdown policy.
4. Các Servlet/Filter/Listener/Valve và Spring beans được hủy theo lifecycle ownership.
5. Connections, background tasks và buffers được giải phóng.

Nhưng **không có một thứ tự callback tuyệt đối cho mọi object của Spring, Servlet và Tomcat**. Nếu ứng dụng cần xử lý các tác vụ dài, phải có timeout, cancellation, idempotency, durable queue hoặc cơ chế resume. Một `contextDestroyed()` không thể cứu được mọi giao dịch chưa commit khi JVM bị kill.

Với Spring Boot embedded trên version hỗ trợ, có thể sử dụng các thuộc tính như:

```properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
```

Các thuộc tính này phải được kiểm chứng trên Spring Boot/Tomcat version cụ thể. Chúng không thay thế readiness trên load balancer, downstream deadlines, timeout cho task và signal handling của Docker/Kubernetes/systemd.

## 36. Filter, Listener, Valve khi ứng dụng có WebSocket

WebSocket bắt đầu bằng HTTP handshake/Upgrade, nhưng sau khi upgrade thành công, **khung tin WebSocket không đi qua Servlet FilterChain như một HTTP request mới**.

Hệ quả:

- Filter có thể tham gia handshake request theo mapping, nhưng không được gọi cho từng message.
- Valve có thể thấy một phần pipeline HTTP liên quan upgrade, không tự instrument mọi WebSocket message.
- Session/WebSocket lifecycle theo `jakarta.websocket` cần instrumentation và timeout riêng.
- Một Filter logging response duration tại cuối `doFilter()` không phản ánh thời lượng toàn WebSocket connection.
- Phân quyền message-level không được suy từ việc handshake Filter đã kiểm tra một lần nếu quyền có thể thay đổi trong thời gian connection sống.

Khi cần metrics connection count, message rate, backpressure và close codes, dùng WebSocket endpoint/server container instrumentation phù hợp, không lặp Filter cho mỗi frame.

## 37. Error handling: đừng ghi response hai lần

Một Filter có thể chặn request:

```java
if (!allowed) {
    ((jakarta.servlet.http.HttpServletResponse) response)
        .sendError(403);
    return;
}
chain.doFilter(request, response);
```

Tuy nhiên:

- Nếu response đã commit, `sendError()` có thể không còn hợp lệ.
- ERROR dispatch có thể chạy Filter khác/Filter này nếu mapping bao gồm `ERROR`.
- Một Listener/Valve không nên tự “sửa” response body ở giai đoạn không còn an toàn.
- Controller có `@ControllerAdvice` hoặc container error page có thể tiếp tục quy trình lỗi riêng.
- Nếu Filter wrap response và chưa flush, cần đặc biệt chú ý async/errors.

Ghi log nên đặt ở các điểm có thể biết status cuối, hoặc dùng access log/metrics được thiết kế cho Servlet async. Không ghi password, raw auth headers, session ID, request body hoặc stack trace chứa PII vào log chung.

## 38. Kiểm thử: MockMvc không đủ để kiểm chứng Valve thật

Có thể unit-test Filter bằng mocks của `ServletRequest`, `ServletResponse` và `FilterChain`. Nhưng với những hành vi như:

- `TomcatServletWebServerFactory.addContextValves()`.
- Tomcat MBeans và Connector-specific processing.
- Actual `AsyncContext` redispatch.
- ERROR dispatch từ container.
- Listener startup/shutdown theo ServletContext.
- Servlet annotation scanning và actual Filter mapping order.

cần chạy một **embedded Tomcat thật** trong integration test. Trong Spring Boot, một lựa chọn là:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.client.RestClient;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class RequestIdIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void responseHasServerGeneratedRequestId() {
        var client = RestClient.create(
            "http://127.0.0.1:" + port);

        var response = client.get()
            .uri("/api/status")
            .retrieve()
            .toBodilessEntity();

        assertThat(response.getHeaders()
            .getFirst("X-Request-ID"))
            .isNotBlank();
    }
}
```

Đoạn test giả định `/api/status` là route đã tồn tại và project có test dependencies phù hợp. Nó xác minh được Filter trên đường request thật; kiểm thử order/lifecycle/async và Valve cần thêm assertions, log capture hoặc metrics có khả năng quan sát.

**Không dùng `@SpringBootTest(webEnvironment=MOCK)` hoặc chỉ `@WebMvcTest` để chứng minh Tomcat Valve đã được cài trong pipeline thật**.

## 39. Test matrix cho thứ tự và dispatcher

| Kịch bản | Điều cần kiểm tra |
|---|---|
| HTTP GET bình thường | Filter chạy đúng một lần theo REQUEST mapping |
| Filter chặn request | Servlet không được gọi; response status đúng |
| Hai Filters | before/after order theo chain thực tế |
| Servlet throw exception | ERROR dispatch và handling không ghi đôi |
| Async Servlet | Không có `IllegalStateException` do asyncSupported |
| AsyncContext.dispatch | Filter ASYNC chạy lại khi được mapping; không duplicate metrics ngoài ý muốn |
| Client disconnect | Không log storm, không giữ request buffers |
| Context startup | ServletContextListener khởi tạo và state sẵn sàng |
| Context shutdown/redeploy | Listener/Filter cleanup; executor không còn thread leak |
| Custom Context Valve | `invoke()` xuất hiện trên request thật |
| WebSocket Upgrade | Không kỳ vọng Filter chạy cho mỗi WebSocket frame |
| 2 Tomcat instances | Không có static singleton cross-JVM; callbacks theo node |
| Proxy forwarded headers | Client IP/scheme chỉ được tin qua trusted proxies |
| Security integration | Correlation Filter không bypass Spring Security |
| WAR trên external Tomcat | Boot embedded customizer không được coi là container configuration |

Nên viết một endpoint test có thể hiển thị trạng thái không nhạy cảm hoặc đếm sự kiện bằng counters, thay vì log toàn bộ request data để xác minh.

## 40. Troubleshooting khi Filter không chạy hoặc chạy hai lần

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Filter không chạy | Sai URL pattern, không scan, bean không đăng ký | RegistrationBean, Context path, routes |
| Filter chạy hai lần | Đồng thời `@Component`, `@WebFilter` hoặc RegistrationBean | Kiểm tra tất cả registration paths |
| Filter chạy trong ERROR dispatch ngoài dự tính | Mapping dispatcher includes ERROR | `DispatcherType` và error page |
| Async request ném IllegalStateException | Filter/Servlet không asyncSupported | Mapping và flags của tất cả components |
| MDC không có trong async callback | ThreadLocal không tự chuyển thread | Context propagation, cleanup |
| Controller không đọc được body | Filter đã consume request stream | Wrapper/ContentCaching policy |
| Order sai so với security | Servlet filter order khác SecurityFilterChain order | Inspect live filter chain |
| Header không xuất hiện | Route không match, response committed, proxy strip | Test direct Tomcat và qua proxy |
| Filter init lỗi lúc startup | Dependency chưa sẵn, `init()` ném exception | Startup logs/lifecycle |
| Sau redeploy heap tăng | Executor/ThreadLocal/Appender leak | Thread dump, classloader, cleanup |
| Filter chạy trên health/metrics không mong muốn | Mapped toàn `/*` | Restrict URL patterns/dispatcher |
| Có nhiều request IDs | Proxy và Filter đều tạo không thống nhất | Trust/sanitization strategy |

Đầu tiên xác định request đã đi vào **đúng Context** chưa, sau đó kiểm tra active filter mappings và dispatcher type. Đừng sửa cùng lúc mọi RegistrationBean và `web.xml` khi chưa có evidence.

## 41. Troubleshooting khi Listener hoặc Valve không chạy

| Triệu chứng | Giả thuyết | Xác minh |
|---|---|---|
| `contextInitialized()` không chạy | Listener không đăng ký/scanning sai | Boot registration, annotation scope, startup logs |
| Listener chạy hai lần | Annotation + registration bean | Chỉ dùng một path |
| Listener init quá sớm | Spring bean chưa sẵn ở thời điểm callback | Sửa lifecycle/DI ownership |
| Listener chạy mỗi lần deploy | Đúng bản chất ServletContext lifecycle | Không nhầm one-time cluster setup |
| Không thấy `contextDestroyed()` khi kill -9 | JVM bị kill không graceful | OS events, shutdown policy |
| Valve custom không chạy | App không dùng embedded Tomcat hoặc factory customizer không được gọi | Web server type, context pipeline |
| Valve chạy ở sai app | Gắn Engine/Host thay vì Context | Container pipeline location |
| Valve log duration sai async | Đo dispatch thay vì logical request completion | AsyncListener/access log |
| `ClassNotFoundException` cho custom Valve | JAR/classloader mismatch | WAR vs embedded, Common loader |
| Tomcat version upgrade lỗi compile | Internal Tomcat API thay đổi | Dependency BOM, release notes |
| Proxy IP không đúng | RemoteIpValve/trusted-proxy policy không phù hợp | Header sanitation and valve config |

Đừng cố nạp Valve của WAR vào Common loader bằng cách copy toàn bộ WAR JARs sang Tomcat `lib`. Phải quyết định đúng ownership và deployment model.

## 42. Monitoring lifecycle và tác động hiệu năng

Một số metrics có ích:

- Số HTTP requests theo status/method/route template.
- p95/p99 latency và số request đang xử lý.
- Filter rejections và errors theo loại có cardinality thấp.
- Số async timeouts, completion/errors và task queue backlog.
- Tomcat current/busy threads, connections và request errors.
- Số ServletContext starts/stops và startup failure count.
- Session creations/expirations, active sessions khi dùng Listener/Manager.
- Valve slow dispatch count và duration distribution (nếu thực sự cần).
- JVM heap, classloader count, threads sau redeploy.

Dùng `Micrometer/Actuator` hoặc metrics framework phù hợp khi Spring Boot đã hỗ trợ. Không tạo một Counter cho mỗi request ID, user ID, raw URI hay session ID.

Nếu custom Valve/Filter log mỗi request ở mức INFO, ở 1.000 req/s có thể tạo lượng log lớn, tốn CPU/IO và làm hỏng chính mục tiêu monitoring. Prefer sampling/aggregated metrics hoặc AccessLogValve theo chính sách retention.

## 43. Bảo mật khi thêm extension vào embedded Tomcat

Các điểm cần kiểm soát:

1. **Least privilege:** code custom Valve có thể chạy ở tầng container; chỉ cấp quyền cho artifact đáng tin.
2. **Input trust:** request headers, path và query string là dữ liệu không tin cậy.
3. **Proxy trust:** không chấp nhận forwarded client IP/scheme từ mọi nguồn tùy ý.
4. **Secrets:** không log Authorization, Cookie, JSESSIONID, password, JDBC credentials.
5. **Error handling:** không trả stack trace hoặc container internals ra response công khai.
6. **Security order:** không tắt/bypass Spring Security FilterChain vì custom Filter.
7. **Authentication/authorization:** phải dựa trên cơ chế bảo mật chuẩn, không chỉ một Valve tự thêm header.
8. **Thread safety:** tránh shared mutable fields trong Valve/Filter.
9. **Classloader isolation:** không giữ objects của webapp cũ ở container/common static singleton sau redeploy.
10. **Resource budgets:** giới hạn thời gian I/O và queue của extension code, tránh chặn Tomcat worker.
11. **Dependency hygiene:** pin version qua Spring Boot BOM và cập nhật CVEs.
12. **Deployment consistency:** không áp dụng cấu hình ở một node rồi bỏ sót các nodes khác.
13. **WebSocket/async:** bảo vệ các giao thức và dispatches đúng điểm mở rộng.
14. **Audit:** ghi nhận ai thay đổi registration/order và lý do, thử lại trong staging.

Extension code nằm trên hot path của mọi request cần được review và benchmark cẩn thận; một logging Filter blocking gọi HTTP bên ngoài có thể tự tạo cascading failure.

## 44. Bài thực hành: Filter + Listener + Valve trên Spring Boot embedded

**Mục tiêu:** tạo một executable Spring Boot web service có ba điểm mở rộng, xác minh request path và shutdown mà không trùng đăng ký.

### Giai đoạn A: khởi tạo

1. Tạo một Spring Boot 3.x application dùng `spring-boot-starter-web` và embedded Tomcat.
2. Định nghĩa route `GET /api/status` trả HTTP 200 và một trạng thái ngắn.
3. Thêm `RequestIdFilter` và đăng ký **chỉ bằng** `FilterRegistrationBean` ở `/api/*`.
4. Thêm `StartupInfoListener` và đăng ký **chỉ bằng** `ServletListenerRegistrationBean`.
5. Thêm `SlowDispatchValve` qua `WebServerFactoryCustomizer<TomcatServletWebServerFactory>`.
6. Đảm bảo không tạo bản sao annotation/filter bean nào khác tự động đăng ký cùng chức năng.

### Giai đoạn B: quan sát

7. Khởi động bằng executable JAR, xác minh log Context initialized và Connector lắng nghe đúng port.
8. Gọi `GET /api/status`, kiểm tra `X-Request-ID` là ID server tạo.
9. Thử gọi một URL không khớp `/api/*` để thấy Filter mapping khác nhau.
10. Giả lập xử lý chậm trong **staging** để Valve báo slow dispatch.
11. Tạo endpoint lỗi 500 có kiểm soát và quan sát ERROR dispatch; không cho Filter viết response hai lần.
12. Nếu có Servlet async, test `DispatcherType.ASYNC` và `asyncSupported`.
13. Kiểm tra Tomcat access log hoặc Micrometer metrics để phân biệt dispatch timing với full HTTP response duration.

### Giai đoạn C: lifecycle và cleanup

14. Dừng ứng dụng bằng cơ chế shutdown bình thường; xác minh Context destroyed và không còn background threads do extension tạo.
15. Restart ứng dụng, kiểm tra Filter/Listener/Valve chỉ được đăng ký đúng số lần mỗi Context lifecycle.
16. Chạy integration test với `RANDOM_PORT` thay vì chỉ MockMvc.
17. Nếu thay Spring Boot version, kiểm tra lại compile/runtime của Tomcat-specific Valve API.
18. So sánh với một WAR thử trên external Tomcat để chứng minh factory customizer của embedded không can thiệp server ngoài.

### Kết quả cần ghi nhận

- Filter chạy đúng mapping và không duplicate.
- Listener chạy theo vòng đời Context, không được nhầm là job một lần toàn cluster.
- Valve xuất hiện ở Context pipeline và chỉ đo thời gian dispatch phù hợp.
- Async/error dispatch không tạo response/metrics trùng.
- Không phát sinh leaked executor, thread, pool hoặc classloader references sau stop.
- Security chain, proxy trust và endpoint exposure vẫn được giữ nguyên.

Tất cả thao tác đo tải, tạo lỗi và restart nên thực hiện trên staging có quyền phù hợp, không gây ảnh hưởng production.

## 45. Checklist production: Filter, Listener, Valve theo vòng đời

- [ ] Đã phân biệt rõ mục tiêu thuộc Filter, Listener, Valve hay Spring bean lifecycle.
- [ ] Nếu có thể, ưu tiên Jakarta Servlet Filter/Listener chuẩn thay vì custom Tomcat Valve.
- [ ] Đã xác định ứng dụng chạy embedded JAR hay WAR trong external Tomcat.
- [ ] `TomcatServletWebServerFactory` customizer chỉ áp dụng cho embedded server.
- [ ] Valve được gắn đúng Context/Host/Engine scope, không ảnh hưởng webapp khác ngoài ý muốn.
- [ ] Chỉ có **một registration path** cho mỗi Filter/Listener để tránh chạy đôi.
- [ ] Các mapping URL, dispatcher types và thứ tự Filter đã được kiểm thử thật.
- [ ] `asyncSupported` phù hợp với Servlet async path, không nhầm với ASYNC dispatcher mapping.
- [ ] Error/FORWARD/INCLUDE/ASYNC redispatch được xử lý idempotent khi cần.
- [ ] Filter gọi `chain.doFilter()` đúng một lần hoặc trả lỗi có chủ ý.
- [ ] Không đọc request body và ghi token/PII không giới hạn trong Filter.
- [ ] Logic auth/authorization tích hợp với Spring Security đúng chain/order.
- [ ] Listener không giữ Context startup bằng I/O vô hạn hoặc tác vụ cluster-wide.
- [ ] ContextListener và Spring bean lifecycle có owner và cleanup rõ ràng.
- [ ] Filter/Valve không giữ mutable request state trong instance fields.
- [ ] ThreadLocal/MDC cleanup và propagation async đã được kiểm chứng.
- [ ] Servlet async completion/timeout được đo đúng lifecycle, không chỉ dispatch.
- [ ] WebSocket message-level metrics/security được xử lý ở WebSocket layer phù hợp.
- [ ] Built-in AccessLogValve/RemoteIpValve được ưu tiên nếu đáp ứng nhu cầu.
- [ ] Forwarded headers chỉ đáng tin khi đến từ proxy đã được xác thực/sanitize.
- [ ] Custom Valve không mở rộng quyền chạy mã không đáng tin trong container.
- [ ] Dependencies Tomcat/Jakarta được pin theo runtime version, không trộn namespace `javax.servlet`/`jakarta.servlet`.
- [ ] Có monitoring p95/5xx, filter errors, Tomcat threads, listeners và lifecycle shutdown.
- [ ] Có giới hạn log volume; không tạo high-cardinality metric labels.
- [ ] Không dùng ContextListener để thực hiện side effects nghiệp vụ không idempotent trên mọi node.
- [ ] Shutdown/drain có timeout, dọn executor/connection đúng owner.
- [ ] Redeploy/restart không làm duplicate listeners, threads hoặc memory leak.
- [ ] Integration tests chạy Tomcat thật, không chỉ MockMvc.
- [ ] Có kiểm thử lỗi startup, error dispatch, async dispatch và proxy topology.
- [ ] Có canary/rollback cho thay đổi Filter order và Valve pipeline.
- [ ] Tất cả nodes của cluster chạy extension config tương thích.
- [ ] Thay đổi Tomcat version được kiểm tra lại các API nội bộ của Valve.

**Filter đi theo chuỗi xử lý HTTP của một web application, Listener đi theo các sự kiện vòng đời ServletContext/request/session, còn Valve đi theo pipeline riêng của Tomcat.** Khi dùng Tomcat nhúng, Spring Boot cung cấp các điểm đăng ký như `FilterRegistrationBean`, `ServletListenerRegistrationBean` và `WebServerFactoryCustomizer<TomcatServletWebServerFactory>`; Java embedding thuần dùng API Context/FilterDef/FilterMap/Valve. Dùng đúng điểm mở rộng, khai báo trước khi Context khởi động, kiểm soát order/async/security, dọn tài nguyên theo owner và kiểm thử trong embedded Tomcat thật là những điều kiện để mở rộng servlet container an toàn trong production.
