# Filter, FilterConfig và thứ tự áp dụng

Filter là thành phần của Servlet API nằm trong chuỗi xử lý request/response. Filter có thể kiểm tra hoặc thay đổi request trước khi Servlet được gọi, tiếp tục xử lý response sau khi Servlet trả về, hoặc kết thúc request sớm mà không gọi thành phần tiếp theo. Các chức năng thường dùng gồm thiết lập encoding, authentication, authorization, CORS, logging, correlation ID, nén dữ liệu và kiểm tra request.

`FilterConfig` là đối tượng cấu hình mà Servlet container truyền cho Filter khi khởi tạo. Nó cung cấp tên Filter, các init parameter và `ServletContext`. Thứ tự Filter được áp dụng phụ thuộc các mapping khớp với request; trong cấu hình `web.xml`, thứ tự các phần tử `filter-mapping` quyết định thứ tự Filter đi vào chuỗi. Vì vậy, cần phân biệt thứ tự khai báo Filter với thứ tự mapping Filter.

## 1. Filter nằm ở đâu trong luồng xử lý?

Khi request khớp một hoặc nhiều Filter mapping, Tomcat tạo chuỗi xử lý gồm các Filter tương ứng rồi chuyển tới Servlet đích. Mỗi Filter nhận `ServletRequest`, `ServletResponse` và `FilterChain`. Filter có thể thực hiện công việc trước khi gọi `chain.doFilter()`, chuyển quyền xử lý cho Filter tiếp theo hoặc Servlet, rồi tiếp tục công việc sau khi lời gọi đó trả về.

```mermaid
flowchart TD
    A[Client gửi request] --> B[Tomcat chọn Context và Servlet mapping]
    B --> C[Filter 1: request preprocessing]
    C --> D[Filter 2: authentication]
    D --> E[Filter 3: authorization]
    E --> F[Filter 4: audit / metrics]
    F --> G[Servlet xử lý request]
    G --> H[Filter 4 xử lý response]
    H --> I[Filter 3 xử lý response]
    I --> J[Filter 2 xử lý response]
    J --> K[Filter 1 xử lý response]
    K --> L[Tomcat trả response cho client]
```

Ví dụ, Filter A gọi `chain.doFilter()`, Filter B gọi tiếp, sau đó Servlet xử lý. Khi Servlet trả về, luồng thực thi quay ngược lại: phần code sau `chain.doFilter()` của B chạy trước, rồi đến phần code sau lời gọi của A. Cơ chế này thường được gọi là nested invocation hoặc call stack của Filter chain.

Filter không phải một Servlet và không cần có URL mapping riêng như Servlet. Nó được đăng ký vào web application và được container áp dụng dựa trên URL pattern, servlet name và dispatcher type.

## 2. Các interface chính

### 2.1. `Filter`

`jakarta.servlet.Filter` định nghĩa vòng đời và điểm xử lý của Filter. Với ứng dụng dùng Servlet API cũ, package tương ứng là `javax.servlet.Filter`.

Các phương thức chính:

| Phương thức | Vai trò |
|---|---|
| `init(FilterConfig filterConfig)` | Được container gọi một lần khi khởi tạo Filter để nhận cấu hình và chuẩn bị tài nguyên |
| `doFilter(ServletRequest request, ServletResponse response, FilterChain chain)` | Được gọi cho mỗi request/dispatch khớp mapping của Filter |
| `destroy()` | Được gọi khi container loại Filter khỏi service để Filter giải phóng tài nguyên |

Filter có thể khai báo trực tiếp bằng class triển khai `Filter`, hoặc dùng `HttpFilter` trong các phiên bản Servlet hỗ trợ để có sẵn kiểu tham số HTTP. Khi viết Filter tổng quát, cần ép kiểu request/response một cách có kiểm tra nếu logic phụ thuộc HTTP.

### 2.2. `FilterConfig`

`FilterConfig` đại diện cho cấu hình khởi tạo của một Filter cụ thể. Các phương thức thường dùng:

| Phương thức | Ý nghĩa |
|---|---|
| `getFilterName()` | Lấy tên Filter đã đăng ký |
| `getServletContext()` | Lấy ServletContext của web application |
| `getInitParameter(name)` | Lấy giá trị init parameter theo tên |
| `getInitParameterNames()` | Lấy danh sách tên init parameter |

`FilterConfig` không phải cấu hình của từng request. Nó được cung cấp ở giai đoạn khởi tạo Filter; các init parameter thường được đọc trong `init()` và lưu thành field bất biến để dùng trong các request sau.

### 2.3. `FilterChain`

`FilterChain` cho phép Filter chuyển request và response tới Filter tiếp theo hoặc tài nguyên đích. Phương thức `doFilter()` thường được gọi đúng một lần trên mỗi đường xử lý bình thường.

- Gọi `chain.doFilter(request, response)`: tiếp tục chuỗi xử lý.
- Không gọi `chain.doFilter(...)`: Filter kết thúc chuỗi hiện tại, ví dụ trả 401/403 hoặc 413.
- Gọi sau khi đã commit response hoặc gọi nhiều lần ngoài chủ đích có thể tạo lỗi, response không hợp lệ hoặc hành vi khó dự đoán.

Filter có thể bọc request/response bằng wrapper để thay đổi cách Servlet nhìn thấy dữ liệu, ví dụ thêm header, đọc body theo cơ chế cache hoặc bọc output stream. Wrapper phải tuân thủ contract của Servlet API và tránh tiêu thụ body trước khi thành phần sau cần đọc.

## 3. Vòng đời của Filter

Trong một web application, container khởi tạo Filter theo cấu hình đăng ký và gọi `init()` trước khi Filter được sử dụng. Sau đó, nhiều request có thể đồng thời đi qua cùng một instance Filter. Khi Context dừng hoặc Filter bị loại khỏi service, container gọi `destroy()` để giải phóng tài nguyên.

```mermaid
stateDiagram-v2
    [*] --> Registered
    Registered --> Initializing
    Initializing --> Active: init() thành công
    Active --> Active: doFilter() cho request/dispatch
    Active --> Destroying: Context dừng / Filter bị loại
    Destroying --> Destroyed: destroy()
    Destroyed --> [*]
```

Trình tự khái quát:

1. Tomcat đọc deployment descriptor, annotation và các đăng ký programmatic phù hợp.
2. Container tạo Filter instance theo registration.
3. Container tạo `FilterConfig` và gọi `init()`.
4. Filter xử lý các request/dispatch khớp mapping.
5. Khi ứng dụng dừng hoặc Filter bị loại, container gọi `destroy()`.

`init()` không chạy cho mỗi request. `destroy()` cũng không chạy sau từng request. Không đặt logic request-specific trong `init()` hoặc `destroy()`.

Ví dụ Filter đọc cấu hình trong `init()`:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

public class HeaderFilter implements Filter {
    private String headerName;
    private String headerValue;

    @Override
    public void init(FilterConfig config) throws ServletException {
        headerName = config.getInitParameter("headerName");
        headerValue = config.getInitParameter("headerValue");

        if (headerName == null || headerName.isBlank()) {
            throw new ServletException("headerName is required");
        }
        if (headerValue == null) {
            headerValue = "enabled";
        }
    }

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        // HTTP-specific implementation may cast to HttpServletResponse.
        chain.doFilter(request, response);
    }

    @Override
    public void destroy() {
        // Close resources created by this Filter, if any.
    }
}
```

Ví dụ này minh họa đọc cấu hình; nếu Filter cần thêm HTTP header, hãy ép kiểu `HttpServletResponse` và gọi `setHeader()` trước khi response được commit. Field cấu hình sau `init()` nên chỉ đọc để an toàn khi nhiều request cùng sử dụng.

## 4. Cấu hình init parameter bằng `web.xml`

Trong deployment descriptor, phần tử `<filter>` khai báo Filter và các init parameter. Phần tử `<filter-mapping>` xác định request nào đi qua Filter.

```xml
<filter>
    <filter-name>headerFilter</filter-name>
    <filter-class>com.example.web.HeaderFilter</filter-class>
    <init-param>
        <param-name>headerName</param-name>
        <param-value>X-App-Mode</param-value>
    </init-param>
    <init-param>
        <param-name>headerValue</param-name>
        <param-value>production</param-value>
    </init-param>
</filter>

<filter-mapping>
    <filter-name>headerFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
```

Trong `init()`, Filter đọc `headerName` và `headerValue` qua `FilterConfig`. Giá trị init parameter là cấu hình ở cấp Filter registration, dùng chung cho các request của instance Filter trong web application.

Tên `filter-name` trong mapping phải khớp với tên đã khai báo. Nếu khai báo mapping trỏ tới tên không tồn tại, deployment descriptor có thể không hợp lệ và ứng dụng không triển khai được.

## 5. Cấu hình Filter bằng annotation `@WebFilter`

Servlet API hỗ trợ annotation `@WebFilter` để đăng ký Filter mà không cần khai báo class trong `web.xml`:

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.Filter;

@WebFilter(
    filterName = "auditFilter",
    urlPatterns = {"/api/*"},
    dispatcherTypes = {DispatcherType.REQUEST},
    asyncSupported = true,
    initParams = {
        @WebInitParam(name = "includePath", value = "true")
    }
)
public class AuditFilter implements Filter {
    // init(), doFilter(), destroy()
}
```

Các thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa |
|---|---|
| `filterName` | Tên registration của Filter |
| `urlPatterns` | Các URL pattern mà Filter áp dụng |
| `servletNames` | Tên Servlet mà Filter áp dụng |
| `dispatcherTypes` | Loại dispatch được Filter xử lý |
| `asyncSupported` | Khai báo Filter có hỗ trợ async processing hay không |
| `initParams` | Các giá trị khởi tạo dưới dạng `WebInitParam` |

Nếu khai báo cả `urlPatterns` và `servletNames`, Filter có thể được áp dụng theo các mapping tương ứng. Nên chọn mapping rõ ràng để tránh một Filter chạy trên nhiều đường request ngoài dự kiến.

Annotation không cung cấp thuộc tính `order` để sắp xếp Filter theo một số thứ tự tùy ý. Không nên dựa vào thứ tự quét class hoặc thứ tự file trong JAR để suy ra thứ tự Filter. Khi thứ tự là yêu cầu nghiệp vụ hoặc bảo mật, khai báo mapping tường minh trong `web.xml` hoặc dùng programmatic registration có chủ đích.

Việc quét annotation còn phụ thuộc cấu hình metadata của ứng dụng. Nếu `web.xml` đặt `metadata-complete="true"`, container bỏ qua một số metadata annotation theo quy định Servlet; cần kiểm tra descriptor trước khi kết luận `@WebFilter` đã được đăng ký.

## 6. Thứ tự Filter trong `web.xml`

Đây là quy tắc quan trọng nhất khi nhiều Filter cùng khớp một request: thứ tự các phần tử `<filter-mapping>` trong deployment descriptor quyết định thứ tự Filter được áp dụng trong chain. Thứ tự các phần tử `<filter>` dùng để khai báo class và init parameter không phải là cách sắp xếp chain.

Ví dụ:

```xml
<filter>
    <filter-name>requestIdFilter</filter-name>
    <filter-class>com.example.RequestIdFilter</filter-class>
</filter>
<filter>
    <filter-name>encodingFilter</filter-name>
    <filter-class>com.example.EncodingFilter</filter-class>
</filter>
<filter>
    <filter-name>authenticationFilter</filter-name>
    <filter-class>com.example.AuthenticationFilter</filter-class>
</filter>
<filter>
    <filter-name>authorizationFilter</filter-name>
    <filter-class>com.example.AuthorizationFilter</filter-class>
</filter>

<filter-mapping>
    <filter-name>requestIdFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
<filter-mapping>
    <filter-name>encodingFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
<filter-mapping>
    <filter-name>authenticationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
</filter-mapping>
<filter-mapping>
    <filter-name>authorizationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
</filter-mapping>
```

Với request `/api/orders`, nếu tất cả mapping phù hợp và cùng dispatcher type, thứ tự đi vào chain là:

1. `requestIdFilter`
2. `encodingFilter`
3. `authenticationFilter`
4. `authorizationFilter`
5. Servlet đích

Khi xử lý response, code sau `chain.doFilter()` chạy theo chiều ngược lại. Nếu request là `/health`, hai Filter có mapping `/api/*` không tham gia chain.

Nếu một Filter có nhiều mapping, cần thiết kế để không vô tình áp dụng cùng logic nhiều lần trên các dispatch hoặc mapping khác nhau. Tránh sao chép mapping rộng `/*` ở nhiều nơi nếu không hiểu thứ tự hợp thành cuối cùng.

## 7. Thứ tự mapping URL pattern và servlet name

Filter có thể được ánh xạ theo URL pattern hoặc theo tên Servlet. Ví dụ:

```xml
<filter-mapping>
    <filter-name>allRequestFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>

<filter-mapping>
    <filter-name>reportOnlyFilter</filter-name>
    <servlet-name>ReportServlet</servlet-name>
</filter-mapping>
```

Mapping URL pattern phù hợp khi cần áp dụng theo đường dẫn, ví dụ `/api/*`, `/admin/*` hoặc `/*`. Mapping theo servlet name phù hợp khi cần áp dụng cho Servlet cụ thể bất kể URL pattern nào ánh xạ tới Servlet đó.

Trong một phần tử `<filter-mapping>`, có thể khai báo URL pattern hoặc servlet name theo cấu trúc được Servlet schema hỗ trợ. Khi một request khớp nhiều mapping, các mapping được xét theo thứ tự khai báo trong descriptor. Vì vậy, nếu có yêu cầu thứ tự chính xác, hãy đặt các phần tử mapping theo đúng thứ tự mong muốn và kiểm tra các mapping đến từ fragment hoặc programmatic registration.

Không nhầm URL pattern của Filter với URL pattern của Servlet. Filter mapping chỉ quyết định Filter có tham gia chain hay không; Servlet mapping vẫn quyết định tài nguyên Servlet đích.

## 8. Dispatcher type: REQUEST, FORWARD, INCLUDE, ERROR và ASYNC

Một request có thể đi qua container nhiều lần theo các loại dispatch khác nhau. Filter mapping có thể giới hạn loại dispatch mà Filter xử lý.

| Dispatcher type | Khi nào xảy ra? | Ví dụ sử dụng Filter |
|---|---|---|
| `REQUEST` | Request ban đầu từ client đi vào ứng dụng | Authentication, request ID, CORS, logging đầu vào |
| `FORWARD` | Request được chuyển tiếp bằng `RequestDispatcher.forward()` | Kiểm tra quyền hoặc instrumentation cho tài nguyên được forward |
| `INCLUDE` | Tài nguyên được chèn vào response bằng `include()` | Logging hoặc kiểm soát logic khi include |
| `ERROR` | Container dispatch tới error page sau lỗi | Error logging, correlation và xử lý trang lỗi |
| `ASYNC` | Async processing dispatch lại qua container | Context propagation, logging hoặc kiểm tra ở async dispatch |

Nếu không khai báo dispatcher type trong `web.xml`, mapping mặc định áp dụng cho `REQUEST`. Annotation `@WebFilter` cũng có mặc định dispatcher type là `REQUEST` nếu không chỉ định.

Ví dụ Filter cần chạy cho request ban đầu và error dispatch:

```xml
<filter-mapping>
    <filter-name>auditFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
```

Nếu Filter chỉ được map cho `REQUEST`, nó không tự động chạy lại khi request được forward, include, error dispatch hoặc async dispatch. Hãy chọn dispatcher type theo mục tiêu để tránh bỏ sót kiểm tra hoặc ghi log trùng lặp.

## 9. Đăng ký Filter bằng Servlet API programmatic

Ứng dụng có thể đăng ký Filter trong giai đoạn khởi tạo ServletContext thông qua `ServletContext.addFilter()`. Cách này thường được dùng trong `ServletContextListener.contextInitialized()` hoặc `ServletContainerInitializer.onStartup()`.

Ví dụ:

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.FilterRegistration;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import java.util.EnumSet;

public class AppInitializer implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        FilterRegistration.Dynamic registration = context.addFilter(
                "requestIdFilter", RequestIdFilter.class);

        if (registration == null) {
            throw new IllegalStateException("Filter registration already exists");
        }

        registration.setAsyncSupported(true);
        registration.addMappingForUrlPatterns(
                EnumSet.of(DispatcherType.REQUEST),
                false,
                "/*");
    }
}
```

Tham số boolean `isMatchAfter` của `addMappingForUrlPatterns()` ảnh hưởng vị trí mapping programmatic so với các mapping đã khai báo trong descriptor:

- `false`: thêm mapping trước các mapping đã khai báo trong descriptor.
- `true`: thêm mapping sau các mapping đã khai báo trong descriptor.

Đây là cơ chế sắp xếp tương đối với mapping descriptor, không phải một số thứ tự toàn cục có thể áp dụng sau khi ứng dụng đã khởi tạo. Việc đăng ký phải diễn ra trong giai đoạn mà Servlet API cho phép; không thể tùy ý thêm Filter sau khi Context đã hoàn tất khởi tạo.

`addFilter()` có thể trả về `null` nếu tên Filter đã được đăng ký trong các trường hợp được quy định. Kiểm tra kết quả thay vì giả định registration luôn thành công. Các mapping có thể xung đột hoặc không hợp lệ; nên kiểm tra trạng thái và log khi khởi động.

## 10. Web fragment và thứ tự từ thư viện

Một ứng dụng có thể chứa `web-fragment.xml` trong thư viện nằm dưới `WEB-INF/lib`. Fragment cho phép thư viện khai báo Servlet, Filter, listener và mapping. Khi có nhiều fragment, thứ tự hợp nhất metadata có thể ảnh hưởng thứ tự Filter mapping.

Ứng dụng có thể điều khiển thứ tự fragment bằng `<absolute-ordering>` trong `web.xml`, hoặc dùng `<ordering>` trong fragment để khai báo quan hệ tương đối theo quy tắc Servlet. Khi không có cấu hình thứ tự rõ ràng, không nên dựa vào thứ tự file JAR hoặc thứ tự thư viện được copy vào `WEB-INF/lib`.

Ví dụ cấu trúc absolute ordering:

```xml
<absolute-ordering>
    <name>security-fragment</name>
    <name>observability-fragment</name>
    <others />
</absolute-ordering>
```

Tên trong `<name>` phải khớp tên fragment được khai báo. `<others />` thể hiện vị trí các fragment còn lại theo quy tắc absolute ordering. Cấu hình thực tế cần tuân thủ schema và quy tắc ordering của Servlet version mà ứng dụng dùng.

Khi một Filter đến từ thư viện, hãy xem cả `web.xml`, các fragment và đăng ký programmatic để xác định chain cuối cùng. Chỉ đọc phần `web.xml` chính có thể chưa đủ để giải thích thứ tự runtime.

## 11. Thiết kế thứ tự Filter theo chức năng

Thứ tự phù hợp phụ thuộc mục tiêu của từng Filter. Một chuỗi thường gặp:

| Thứ tự gợi ý | Filter | Lý do |
|---:|---|---|
| 1 | Request ID / correlation | Gắn mã tương quan sớm để cả log lỗi và response đều có thể tham chiếu |
| 2 | CORS / preflight | Xử lý chính sách cross-origin và OPTIONS trước một số kiểm tra authentication |
| 3 | Character encoding | Thiết lập encoding trước khi đọc parameter/body theo cách có thể khóa encoding |
| 4 | Authentication | Xác minh danh tính từ credential đáng tin cậy |
| 5 | Authorization / tenant context | Kiểm tra quyền và thiết lập context đã được xác thực |
| 6 | Audit / metrics | Ghi nhận kết quả xử lý, thời gian và trạng thái response |

Đây chỉ là một mẫu tham khảo. CORS có thể cần chạy trước authentication để xử lý preflight, nhưng policy cụ thể phụ thuộc kiến trúc và yêu cầu bảo mật. Encoding phải được đặt trước thành phần đọc request parameters/body. Audit có thể cần bắt đầu trước authentication để ghi nhận request bị từ chối, rồi ghi kết quả sau khi chain kết thúc.

Không đặt một Filter ở vị trí chỉ vì tên chức năng nghe có vẻ “đầu tiên” hoặc “cuối cùng”. Hãy xác định dữ liệu nó cần, dữ liệu nó tạo ra, thành phần phụ thuộc và việc nó có cần quan sát exception hoặc response cuối cùng hay không.

## 12. Ví dụ Filter logging với `try/finally`

Một Filter đo thời gian xử lý có thể ghi log trước và sau khi gọi chain:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import java.io.IOException;

public class TimingFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        long started = System.nanoTime();
        HttpServletRequest httpRequest = (HttpServletRequest) request;

        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            // Log method, path, duration and safe correlation metadata.
            // Do not log passwords, authorization headers or request bodies.
        }
    }
}
```

`finally` bảo đảm phần đo thời gian vẫn chạy nếu Filter hoặc Servlet phía sau ném exception. Nếu cần ghi HTTP status, có thể đọc từ `HttpServletResponse` sau chain, nhưng cần hiểu response có thể đã commit và exception có thể được xử lý bởi error dispatch sau đó.

Không log toàn bộ query string, header hoặc body theo mặc định. Chúng có thể chứa token, thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm. Nên dùng allowlist field và mask dữ liệu.

## 13. Filter có thể chặn request mà không gọi chain

Filter thường kiểm tra authentication hoặc giới hạn request. Nếu không đạt điều kiện, Filter có thể trả response trực tiếp và không gọi `chain.doFilter()`.

Ví dụ kiểm tra một điều kiện đơn giản:

```java
public void doFilter(ServletRequest request,
                     ServletResponse response,
                     FilterChain chain)
        throws IOException, ServletException {

    HttpServletRequest httpRequest = (HttpServletRequest) request;
    HttpServletResponse httpResponse = (HttpServletResponse) response;

    if (!isRequestAllowed(httpRequest)) {
        httpResponse.sendError(HttpServletResponse.SC_FORBIDDEN);
        return;
    }

    chain.doFilter(request, response);
}
```

Khi Filter chặn request, các Filter nằm sau nó và Servlet đích không được gọi trong chain đó. Các Filter đứng trước nó vẫn tiếp tục phần code sau `chain.doFilter()` nếu chúng đã gọi chain và nhận lại response.

Không nên tự triển khai authentication bằng cách kiểm tra một header tùy ý nếu không có cơ chế xác minh chữ ký, session hoặc credential tin cậy. Với ứng dụng thực tế, ưu tiên container-managed security hoặc framework bảo mật đã được cấu hình đúng.

## 14. Async processing và `asyncSupported`

Servlet asynchronous processing cho phép request tiếp tục sau khi thread ban đầu trả về. Nếu Servlet gọi `request.startAsync()`, các Filter tham gia request chain và Servlet liên quan phải khai báo hỗ trợ async theo quy định Servlet; nếu có thành phần không hỗ trợ, lời gọi `startAsync()` có thể thất bại bằng `IllegalStateException`.

Với `web.xml`:

```xml
<filter>
    <filter-name>asyncAwareFilter</filter-name>
    <filter-class>com.example.AsyncAwareFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
```

Với annotation, dùng `asyncSupported = true` trong `@WebFilter`. Với programmatic registration, gọi `registration.setAsyncSupported(true)`.

Để Filter chạy khi có async dispatch, cần thêm `DispatcherType.ASYNC` vào mapping. `asyncSupported=true` và mapping `ASYNC` là hai khái niệm khác nhau:

- `asyncSupported` cho biết Filter có cho phép request chuyển sang async processing hay không.
- Dispatcher mapping `ASYNC` quyết định Filter có được gọi lại khi container thực hiện async dispatch hay không.

Filter không tự động chạy lại chỉ vì một background task tiếp tục xử lý. Chỉ những dispatch đi qua container với dispatcher type phù hợp mới áp dụng Filter mapping tương ứng. ThreadLocal, MDC và security context cũng không tự động được truyền sang thread async.

## 15. Filter thread safety và dữ liệu request

Một Filter instance có thể xử lý nhiều request đồng thời. Vì vậy, Filter phải an toàn khi nhiều thread cùng gọi `doFilter()`.

Nguyên tắc:

- Dùng field instance cho cấu hình bất biến được đọc trong `init()`.
- Không lưu `HttpServletRequest`, `HttpServletResponse`, user hiện tại hoặc dữ liệu request vào field dùng chung.
- Biến tạm theo request phải là biến local trong `doFilter()`.
- Nếu dùng cache hoặc counter dùng chung, chọn cấu trúc thread-safe và xác định giới hạn bộ nhớ.
- Nếu dùng ThreadLocal cho context, phải `remove()` trong `finally` trước khi worker được trả về pool.
- Dừng executor, timer và resource do Filter tạo trong `destroy()`.

Ví dụ sai:

```java
public class UnsafeFilter implements Filter {
    private String currentUser; // Dùng chung giữa mọi request

    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        currentUser = ((HttpServletRequest) request)
                .getUserPrincipal().getName();
        chain.doFilter(request, response);
    }
}
```

Hai request đồng thời có thể ghi đè `currentUser` của nhau. Hãy dùng biến local hoặc cơ chế request context có cleanup đúng vòng đời.

## 16. Những lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Filter không được gọi | Sai URL pattern, servlet name hoặc dispatcher type; annotation chưa được scan | Kiểm tra registration, `metadata-complete`, mapping và log deploy |
| Filter chạy sai thứ tự | Dựa vào thứ tự khai báo `<filter>` hoặc thứ tự annotation | Kiểm tra thứ tự `filter-mapping`, web fragment và programmatic registration |
| Filter chạy hai lần | Request có nhiều dispatch hoặc mapping cùng khớp | Ghi dispatcher type, URI và correlation ID để xác định mỗi lần gọi |
| Filter không chạy với forward/error/async | Chỉ map `REQUEST` | Bổ sung dispatcher type phù hợp và kiểm tra mục tiêu nghiệp vụ |
| `startAsync()` ném `IllegalStateException` | Servlet hoặc Filter trong chain chưa hỗ trợ async | Kiểm tra `async-supported` ở mọi thành phần liên quan |
| Init parameter trả về null | Sai tên parameter hoặc khai báo trong registration khác | Kiểm tra `filter-name`, `param-name` và FilterConfig của đúng Filter |
| Response bị commit quá sớm | Filter ghi response hoặc flush trước khi chain hoàn tất | Kiểm tra thứ tự wrapper, output stream và `flushBuffer()` |
| Context user bị rò rỉ giữa request | ThreadLocal hoặc field instance không được dọn đúng | Cleanup trong `finally`, không lưu request data trong field chung |
| Ứng dụng không deploy sau khi thêm Filter | Class không tồn tại, mapping sai tên hoặc descriptor không hợp lệ | Đọc log deployment và kiểm tra schema/package Servlet tương thích |

Khi debug thứ tự Filter, hãy log tên Filter, dispatcher type, URI, thời điểm vào và thời điểm ra. Có thể tạo một request thử nghiệm đi qua nhiều mapping rồi đối chiếu log với thứ tự khai báo. Không nên kết luận chỉ từ thứ tự method `init()` vì thứ tự khởi tạo không thay thế quy tắc mapping của chain.

## 17. Checklist thiết kế Filter trong production

- Mỗi Filter có một trách nhiệm rõ ràng và mapping đúng phạm vi.
- Đặt thứ tự trong `filter-mapping` theo dependency giữa các Filter.
- Không dựa vào thứ tự annotation scan hoặc thứ tự JAR.
- Đọc init parameter trong `init()` và kiểm tra giá trị bắt buộc ngay khi khởi động.
- Dùng `FilterConfig` cho cấu hình của Filter; dùng `ServletContext` cho dữ liệu cấp ứng dụng.
- Chọn dispatcher type rõ ràng cho REQUEST, FORWARD, INCLUDE, ERROR và ASYNC.
- Khai báo `async-supported` nhất quán nếu ứng dụng dùng async processing.
- Đảm bảo Filter thread-safe vì một instance có thể phục vụ nhiều request đồng thời.
- Dùng `try/finally` cho cleanup, timing và ThreadLocal/MDC.
- Không log credential, token hoặc body nhạy cảm.
- Không gọi chain nhiều lần ngoài thiết kế; nếu chặn request, trả response hợp lệ và kết thúc rõ ràng.
- Kiểm tra cả `web.xml`, web fragment và programmatic registration để xác định thứ tự cuối cùng.
- Đóng tài nguyên do Filter tạo trong `destroy()` và kiểm thử undeploy/redeploy.

## 18. Tự kiểm tra kiến thức

1. Phân biệt vai trò của `Filter`, `FilterConfig` và `FilterChain`.
2. Vì sao thứ tự khai báo `<filter>` không quyết định thứ tự xử lý request?
3. Một request `/api/orders` khớp ba Filter mapping. Làm thế nào xác định thứ tự Filter được gọi?
4. Khác nhau giữa mapping theo URL pattern và mapping theo servlet name là gì?
5. Khi nào cần thêm `FORWARD`, `ERROR` hoặc `ASYNC` vào dispatcher mapping?
6. Phân biệt `async-supported=true` với dispatcher type `ASYNC`.
7. Vì sao không nên lưu user hiện tại vào field instance của Filter?
8. Nếu Filter không gọi `chain.doFilter()`, điều gì xảy ra với các Filter phía sau và Servlet?
9. Khi thư viện đóng góp Filter qua `web-fragment.xml`, cần kiểm tra những nguồn cấu hình nào để biết thứ tự cuối cùng?

## 19. Kết luận

Filter cho phép xử lý request và response theo một chuỗi có thể mở rộng, còn `FilterConfig` cung cấp cấu hình khởi tạo cho từng Filter registration. Thứ tự xử lý được điều khiển chủ yếu bởi các Filter mapping khớp request, không phải thứ tự khai báo class. Khi triển khai, cần kiểm tra URL pattern, servlet name, dispatcher type, web fragment và programmatic registration; đồng thời thiết kế Filter thread-safe, cleanup đúng vòng đời và hỗ trợ async khi ứng dụng cần. Một chuỗi Filter rõ ràng giúp các chức năng bảo mật, logging và xử lý HTTP nhất quán trong toàn bộ ứng dụng Tomcat.
