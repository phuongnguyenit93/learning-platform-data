# Filter chain và gọi phương thức service của Servlet

Sau khi Tomcat phân tích HTTP request và xác định được web application cùng servlet đích, request đi qua một chuỗi **Filter** trước khi tới servlet. Mỗi filter có thể kiểm tra request, xác thực người dùng, ghi log, thay đổi header, bọc request/response hoặc kết thúc request sớm. Nếu filter gọi `FilterChain.doFilter()`, quyền xử lý được chuyển tới filter tiếp theo; khi hết filter, container gọi `Servlet.service()`.

Trong Apache Tomcat, quá trình này diễn ra bên trong pipeline của Catalina. Tomcat chọn Context và Wrapper trước, sau đó tạo filter chain phù hợp với request, servlet mapping và dispatcher type hiện tại. Hiểu trình tự này giúp bạn xác định vì sao một filter không chạy, vì sao servlet không được gọi, thứ tự filter ảnh hưởng kết quả ra sao và request được xử lý lại như thế nào khi forward, include, error hoặc async dispatch.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả đường đi từ Connector tới Context, Wrapper, filter chain và Servlet.
- Giải thích vai trò của `Filter`, `FilterChain` và `Servlet.service()`.
- Cấu hình filter bằng annotation hoặc `web.xml`, gồm URL pattern và servlet-name mapping.
- Xác định thứ tự filter và dispatcher type áp dụng cho một request.
- Dùng request/response wrapper để bổ sung hành vi mà không sửa servlet.
- Phân biệt `service()` của Servlet với các phương thức `doGet()`, `doPost()` của `HttpServlet`.
- Xử lý đúng forward, include, error dispatch và asynchronous dispatch.
- Tránh các lỗi thường gặp về thread safety, response commit, exception và async support.

## 1. Vị trí của Filter chain trong luồng xử lý HTTP

Filter không phải là Connector và cũng không thay thế servlet. Filter thuộc phạm vi một web application, được container áp dụng sau khi request đã được định tuyến tới ứng dụng và servlet mapping tương ứng.

Luồng xử lý khái quát:

```text
Client
  |
  v
Connector / Coyote
  |
  v
CoyoteAdapter
  |
  v
Engine -> Host -> Context
  |
  v
Chọn Wrapper (Servlet mapping)
  |
  v
Tạo FilterChain phù hợp
  |
  v
Filter A -> Filter B -> Filter C
  |
  v
Servlet.service(request, response)
  |
  v
Response quay ngược qua các Filter
  |
  v
Connector gửi response về Client
```

Trong Tomcat, các lớp nội bộ thường gặp khi đọc stack trace hoặc source là `StandardWrapperValve`, `ApplicationFilterFactory` và `ApplicationFilterChain`. Wrapper valve chuẩn bị servlet và filter chain; filter factory xác định các filter áp dụng; filter chain lần lượt gọi filter rồi gọi servlet. Đây là chi tiết triển khai của Tomcat, có thể thay đổi giữa các phiên bản, còn hợp đồng ứng dụng cần tuân theo là Servlet API.

### 1.1. Servlet mapping được xác định trước filter chain

Tomcat dùng mapping của Context để chọn Wrapper tương ứng với request URI. Ví dụ `/orders/42` có thể được ánh xạ tới servlet `OrderServlet` thông qua mapping `/orders/*`. Sau khi biết servlet đích, container mới xác định những filter nào cần chạy dựa trên URL pattern, servlet-name và dispatcher type.

Filter không tự chọn servlet đích. Filter có thể chặn request, chuyển tiếp bằng `RequestDispatcher`, hoặc thay đổi dữ liệu request; nhưng việc chọn Wrapper ban đầu thuộc cơ chế mapping của container.

## 2. Filter là gì và dùng khi nào?

`jakarta.servlet.Filter` là một thành phần có thể quan sát hoặc biến đổi request/response trước và sau khi servlet xử lý. Một filter thường được dùng cho chức năng áp dụng xuyên suốt nhiều endpoint:

- Ghi access log ở cấp ứng dụng, correlation ID và thời gian xử lý.
- Kiểm tra authentication hoặc authorization trước khi vào servlet.
- Thiết lập CORS, security headers và encoding.
- Đọc hoặc chuẩn hóa header, locale và thông tin request.
- Bọc request/response để cache, nén hoặc đo dữ liệu.
- Bắt đầu/kết thúc context theo request, ví dụ tracing hoặc MDC.
- Chặn request không hợp lệ bằng status code hoặc error response.

Filter phù hợp với logic cần áp dụng ở ranh giới request của ứng dụng. Logic nghiệp vụ riêng của một endpoint thường nên ở servlet/controller hoặc tầng service để tránh biến filter thành nơi chứa mọi xử lý.

### 2.1. Ba phương thức của Filter

| Phương thức | Thời điểm | Trách nhiệm |
|---|---|---|
| `init(FilterConfig)` | Khi filter instance được container đưa vào service | Đọc cấu hình khởi tạo và chuẩn bị tài nguyên |
| `doFilter(request, response, chain)` | Mỗi lần filter được áp dụng cho một dispatch | Xử lý trước/sau downstream hoặc chặn request |
| `destroy()` | Khi filter bị loại bỏ do Context stop/reload | Giải phóng tài nguyên do filter sở hữu |

Một filter instance có thể xử lý nhiều request đồng thời. Không được giả định `doFilter()` chỉ chạy trên một thread hoặc mỗi request có một filter instance riêng.

## 3. FilterChain hoạt động như thế nào?

`FilterChain` cung cấp phương thức `doFilter(ServletRequest, ServletResponse)`. Khi filter gọi phương thức này, container chuyển quyền xử lý tới phần tử tiếp theo trong chuỗi. Khi không còn filter nào, container gọi servlet đích.

Giả sử request khớp ba filter theo thứ tự A, B, C:

```text
Request đi vào
     |
     v
Filter A: trước chain.doFilter()
     |
     v
Filter B: trước chain.doFilter()
     |
     v
Filter C: trước chain.doFilter()
     |
     v
Servlet.service()
     |
     v
Filter C: sau chain.doFilter()
     |
     v
Filter B: sau chain.doFilter()
     |
     v
Filter A: sau chain.doFilter()
     |
     v
Response hoàn tất
```

Đây là mô hình lời gọi lồng nhau. Phần code trước `chain.doFilter()` chạy theo thứ tự A → B → C; phần code sau khi downstream trả về chạy theo thứ tự ngược C → B → A.

### 3.1. Ví dụ một Filter ghi thời gian xử lý

Ví dụ dưới đây dùng namespace `jakarta.servlet`, phù hợp với Tomcat 10 trở lên. Với Tomcat 9, API tương ứng thuộc namespace `javax.servlet`; không thể trộn hai namespace trong cùng một ứng dụng.

```java
package com.example.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import java.io.IOException;

public final class TimingFilter implements Filter {

    @Override
    public void init(FilterConfig filterConfig) {
        // Đọc init parameter hoặc chuẩn bị tài nguyên dùng chung.
    }

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            // Ghi thời gian xử lý bằng logger của ứng dụng.
        }
    }

    @Override
    public void destroy() {
        // Đóng tài nguyên do filter sở hữu, nếu có.
    }
}
```

Khối `finally` bảo đảm phần đo thời gian vẫn chạy khi downstream ném exception. Trong ứng dụng thật, nên dùng logger và metric phù hợp; tránh ghi token, cookie hoặc dữ liệu nhạy cảm vào log.

### 3.2. Filter có thể chặn request

Filter không bắt buộc phải gọi `chain.doFilter()`. Nếu điều kiện không đạt, filter có thể ghi response và kết thúc:

```java
if (!isAllowed(request)) {
    ((jakarta.servlet.http.HttpServletResponse) response)
            .sendError(403, "Forbidden");
    return;
}

chain.doFilter(request, response);
```

Khi filter chủ động kết thúc, các filter phía sau và servlet không được gọi trong dispatch đó. Đây là cách triển khai thường dùng cho authentication, authorization, rate limit hoặc validation ở ranh giới ứng dụng.

Trong luồng bình thường, hãy gọi `chain.doFilter()` đúng một lần. Việc không gọi là một quyết định chặn có chủ đích; gọi nhiều lần thường gây xử lý nghiệp vụ lặp, response bị ghi nhiều lần hoặc lỗi trạng thái request/response.

## 4. Cấu hình Filter

Có hai cách phổ biến để đăng ký filter: annotation `@WebFilter` hoặc deployment descriptor `web.xml`. Một filter cũng có thể được đăng ký bằng ServletContext programmatic API trong quá trình khởi tạo ứng dụng.

### 4.1. Dùng `@WebFilter`

```java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.annotation.WebFilter;

@WebFilter(
    filterName = "TimingFilter",
    urlPatterns = "/api/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.ASYNC
    },
    asyncSupported = true
)
```

Đặt annotation này ngay phía trên lớp `TimingFilter` đã triển khai ở mục 3.1. Nếu dùng annotation, không cần khai báo lại filter bằng một phần tử `<filter>` trong `web.xml`; hãy kiểm tra cấu hình metadata scanning để Tomcat phát hiện annotation.

Annotation phù hợp với cấu hình gọn và filter thuộc về chính ứng dụng. Nếu tắt metadata scanning hoặc dùng descriptor có quy tắc `metadata-complete`, filter có thể không được đăng ký như mong đợi.

### 4.2. Dùng `web.xml`

```xml
<filter>
    <filter-name>TimingFilter</filter-name>
    <filter-class>com.example.web.TimingFilter</filter-class>
    <async-supported>true</async-supported>
    <init-param>
        <param-name>logLevel</param-name>
        <param-value>BASIC</param-value>
    </init-param>
</filter>

<filter-mapping>
    <filter-name>TimingFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
</filter-mapping>
```

`filter` khai báo lớp và init parameter. `filter-mapping` xác định request nào sẽ đi qua filter. Có thể ánh xạ theo URL pattern, tên servlet hoặc cả hai theo cú pháp deployment descriptor.

### 4.3. URL pattern và servlet-name mapping

| Kiểu mapping | Ví dụ | Phạm vi |
|---|---|---|
| Exact URL | `/login` | Chỉ URL cụ thể |
| Path mapping | `/api/*` | Các URL trong nhánh `/api/` |
| Extension mapping | `*.jsp` | URL kết thúc bằng phần mở rộng tương ứng |
| Default mapping | `/` | Mapping theo quy tắc default servlet của ứng dụng |
| Servlet-name | `OrderServlet` | Request được định tuyến tới servlet có tên đó |

Filter mapping theo servlet-name hữu ích khi muốn áp dụng filter cho servlet cụ thể dù servlet được gọi qua nhiều URL pattern. Filter mapping theo URL hữu ích khi logic gắn với một vùng URI, ví dụ `/api/*`.

## 5. Thứ tự Filter trong chain

Thứ tự filter ảnh hưởng trực tiếp đến hành vi request. Ví dụ, authentication cần chạy trước authorization; tracing nên tạo correlation context trước khi các filter nghiệp vụ ghi log; filter nén response phải được đặt sao cho không xung đột với filter ghi body hoặc xử lý streaming.

Với các mapping khai báo trong `web.xml`, thứ tự các phần tử `filter-mapping` trong deployment descriptor quyết định thứ tự áp dụng khi mapping tương ứng khớp. Một filter có thể có nhiều mapping. Với annotation hoặc đăng ký bằng API, không nên dựa vào thứ tự ngẫu nhiên của class scanning; nếu thứ tự là yêu cầu nghiệp vụ, hãy cấu hình rõ trong `web.xml` hoặc cơ chế registration có thứ tự được hỗ trợ.

Ví dụ:

```xml
<filter-mapping>
    <filter-name>CorrelationFilter</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>

<filter-mapping>
    <filter-name>AuthenticationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
</filter-mapping>

<filter-mapping>
    <filter-name>AuthorizationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
</filter-mapping>
```

Với request `/api/orders`, chain có thể lần lượt gồm CorrelationFilter, AuthenticationFilter, AuthorizationFilter rồi servlet đích. Nếu AuthenticationFilter kết thúc request vì chưa đăng nhập, AuthorizationFilter và servlet không chạy.

### 5.1. Filter được chọn theo dispatch hiện tại

Không phải mọi filter mapping khớp URL đều chạy ở mọi tình huống. Ngoài URL/servlet mapping, container còn xét dispatcher type. Một filter chỉ chạy khi mapping của nó bao gồm dispatcher type hiện tại.

## 6. Dispatcher type: REQUEST, FORWARD, INCLUDE, ERROR và ASYNC

Một request có thể đi qua container nhiều lần theo các kiểu dispatch khác nhau. Servlet API biểu diễn loại dispatch bằng `DispatcherType`.

| Dispatcher type | Khi nào xảy ra? | Ví dụ |
|---|---|---|
| `REQUEST` | Request ban đầu từ client | Client gọi `/api/orders` |
| `FORWARD` | Ứng dụng chuyển tiếp nội bộ bằng `RequestDispatcher.forward()` | Servlet chuyển `/login` tới `/WEB-INF/views/login.jsp` |
| `INCLUDE` | Ứng dụng chèn kết quả của resource khác bằng `include()` | JSP include header hoặc fragment |
| `ERROR` | Container dispatch tới error page sau lỗi hoặc `sendError()` | Ứng dụng chuyển tới `/errors/500.jsp` |
| `ASYNC` | AsyncContext dispatch request tiếp tục xử lý | Tác vụ bất đồng bộ gọi `AsyncContext.dispatch()` |

Nếu không khai báo dispatcher type trong filter mapping, mặc định filter chỉ áp dụng cho `REQUEST`. Muốn filter chạy trong forward, include, error hoặc async dispatch, phải khai báo rõ dispatcher type tương ứng.

### 6.1. Ví dụ filter cho error dispatch

```xml
<filter-mapping>
    <filter-name>AuditFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
```

Filter này được áp dụng cho request ban đầu và error dispatch. Nếu chỉ map `REQUEST`, nó không tự động chạy lại khi container chuyển sang error page bằng `ERROR` dispatch.

### 6.2. Forward và include tạo dispatch mới

Khi servlet gọi `forward()` hoặc `include()`, container thực hiện dispatch theo cơ chế RequestDispatcher. Các filter được cấu hình cho `FORWARD` hoặc `INCLUDE` có thể chạy trên dispatch mới. Vì vậy, log có thể ghi nhận nhiều lần vào cùng một filter cho một request ban đầu nếu ứng dụng có forward/include.

Khi forward, response chưa được commit; nếu response đã commit, `forward()` có thể thất bại với `IllegalStateException`. Sau khi forward thành công, quyền điều khiển không quay lại theo cách thông thường để tiếp tục ghi body như một response độc lập. Với include, resource được include ghi nội dung vào response hiện tại; các thao tác thay đổi status hoặc header của response thường bị giới hạn theo quy tắc Servlet API.

## 7. Request và Response Wrapper

Filter có thể truyền một wrapper vào `chain.doFilter()` thay vì truyền trực tiếp đối tượng request/response ban đầu. Wrapper cho phép thay đổi hoặc bổ sung hành vi của API mà servlet phía sau nhìn thấy.

- `HttpServletRequestWrapper` dùng để thay đổi cách đọc header, parameter, principal hoặc body theo nhu cầu.
- `HttpServletResponseWrapper` dùng để chặn/quan sát output, bổ sung header hoặc ghi response vào buffer trước khi gửi.

Ví dụ bọc response và thêm security headers trước khi gọi servlet:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpServletResponseWrapper;
import java.io.IOException;

public final class SecurityHeaderFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletResponse httpResponse = (HttpServletResponse) response;
        HttpServletResponseWrapper wrapped =
                new HttpServletResponseWrapper(httpResponse);

        wrapped.setHeader("X-Content-Type-Options", "nosniff");
        wrapped.setHeader("X-Frame-Options", "SAMEORIGIN");

        chain.doFilter(request, wrapped);
    }
}
```

Trong ví dụ này wrapper chủ yếu để minh họa ranh giới API; nếu chỉ cần thêm header, có thể thao tác trực tiếp trên `HttpServletResponse`. Wrapper hữu ích hơn khi cần ghi đè phương thức hoặc bọc stream/reader.

### 7.1. Bọc response để xử lý body

Một response wrapper có thể thay `getOutputStream()` hoặc `getWriter()` để ghi dữ liệu vào buffer, sau đó xử lý body trước khi copy về response thật. Cách này có thể dùng cho compression hoặc response transformation, nhưng cần xử lý đúng:

- Không được dùng đồng thời writer và output stream theo cách vi phạm hợp đồng Servlet API.
- Phải giữ đúng encoding, content type, content length và header liên quan.
- Phải xử lý flush, close, reset và response commit.
- Không buffer vô hạn response lớn hoặc streaming response.
- Không thay đổi body khiến chữ ký, checksum hoặc ETag đã tính trước đó trở nên sai.

Với nén HTTP, nên cân nhắc cấu hình connector/proxy hoặc thư viện đã được kiểm chứng thay vì tự viết response wrapper phức tạp nếu không có yêu cầu đặc biệt.

## 8. Servlet.service() được gọi như thế nào?

Khi `ApplicationFilterChain` đã chạy hết các filter, Tomcat gọi phương thức `service()` của servlet đích. Đối với servlet triển khai trực tiếp interface `Servlet`, container gọi:

```java
public void service(ServletRequest request,
                    ServletResponse response)
        throws ServletException, IOException
```

Servlet tự quyết định cách xử lý request. Với `HttpServlet`, lớp cơ sở triển khai `service(ServletRequest, ServletResponse)`, kiểm tra và chuyển kiểu sang `HttpServletRequest`/`HttpServletResponse`, sau đó gọi overload HTTP:

```java
protected void service(HttpServletRequest request,
                       HttpServletResponse response)
        throws ServletException, IOException
```

Overload này phân phối theo HTTP method:

| HTTP method | Phương thức được gọi |
|---|---|
| GET | `doGet()` |
| HEAD | `doHead()`; mặc định xử lý dựa trên `doGet()` nhưng không gửi response body |
| POST | `doPost()` |
| PUT | `doPut()` |
| DELETE | `doDelete()` |
| OPTIONS | `doOptions()` |
| TRACE | `doTrace()` |

Nếu ứng dụng dùng framework MVC, servlet đích có thể là DispatcherServlet hoặc servlet tương tự. Filter chain vẫn chạy trước servlet đó; servlet framework sau đó mới phân tích route/controller và gọi tầng xử lý nghiệp vụ.

### 8.1. Ví dụ HttpServlet

```java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public final class OrderServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, IOException {
        String orderId = request.getParameter("id");

        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(
                "{\"orderId\":\"" + escapeJson(orderId) + "\"}");
    }

    private String escapeJson(String value) {
        if (value == null) {
            return "";
        }
        return value.replace("\\", "\\\\")
                    .replace("\"", "\\\"");
    }
}
```

Đây là ví dụ tối giản để minh họa method dispatch. Trong ứng dụng thực tế, dùng JSON serializer đã được kiểm chứng thay vì tự escape JSON thủ công; kiểm tra input, authorization và lỗi nghiệp vụ ở tầng thích hợp.

### 8.2. Servlet instance được dùng đồng thời

Tomcat thường tạo servlet instance theo vòng đời Wrapper và tái sử dụng instance đó cho nhiều request. Nhiều worker thread có thể đồng thời gọi `service()` trên cùng instance. Vì vậy, không lưu dữ liệu riêng của request vào mutable instance field dùng chung.

Ví dụ không an toàn:

```java
public class UnsafeServlet extends HttpServlet {
    private String currentUser;

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) {
        currentUser = request.getUserPrincipal().getName();
        // Request khác có thể ghi đè currentUser trước khi dùng xong.
    }
}
```

Nên dùng biến cục bộ cho dữ liệu của request:

```java
String currentUser = request.getUserPrincipal().getName();
```

Các tài nguyên chia sẻ như cache, client hoặc pool cần được thiết kế thread-safe và có vòng đời quản lý rõ ràng.

## 9. Async processing và Filter chain

Servlet Async API cho phép ứng dụng kết thúc lượt xử lý đồng bộ ban đầu mà không phải giữ worker thread trong suốt thời gian chờ kết quả. Filter có thể tham gia async processing nếu cấu hình async support phù hợp.

Để request hỗ trợ async:

- Servlet đích phải khai báo async-supported.
- Mọi filter tham gia chain cần cho phép async support.
- Filter khai báo `asyncSupported="true"` trong `web.xml` hoặc `asyncSupported = true` trong annotation.
- Filter muốn được gọi lại khi có `AsyncContext.dispatch()` phải map dispatcher type `ASYNC`.

Nếu một filter trong chain không hỗ trợ async, `request.isAsyncSupported()` có thể là `false`; gọi `startAsync()` trong tình huống đó sẽ không hợp lệ.

Ví dụ cấu hình:

```xml
<filter>
    <filter-name>AsyncAwareFilter</filter-name>
    <filter-class>com.example.web.AsyncAwareFilter</filter-class>
    <async-supported>true</async-supported>
</filter>
<filter-mapping>
    <filter-name>AsyncAwareFilter</filter-name>
    <url-pattern>/reports/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
    <dispatcher>ASYNC</dispatcher>
</filter-mapping>

<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.web.ReportServlet</servlet-class>
    <async-supported>true</async-supported>
</servlet>
```

Khi async dispatch xảy ra, container thực hiện một dispatch mới và tạo filter chain phù hợp với `ASYNC`. Không nên giả định phần code sau `chain.doFilter()` trong lần gọi ban đầu sẽ chạy sau khi async task hoàn tất; vòng đời async có callback riêng như `AsyncListener` và trạng thái request có thể tiếp tục sau khi thread ban đầu đã trả về.

## 10. Exception, sendError và error page

Filter hoặc servlet có thể ném `IOException`, `ServletException` hoặc runtime exception. Nếu lỗi đi ra khỏi filter chain, container xử lý theo cơ chế error page và cấu hình lỗi của ứng dụng. Filter có thể bắt exception để ghi log hoặc chuyển đổi lỗi, nhưng không nên nuốt lỗi rồi trả response thành công khi nghiệp vụ thực tế đã thất bại.

Ví dụ bắt lỗi để ghi log rồi ném lại:

```java
try {
    chain.doFilter(request, response);
} catch (IOException | ServletException | RuntimeException ex) {
    logger.error("Request processing failed", ex);
    throw ex;
}
```

Nếu servlet gọi `response.sendError(500)`, container có thể thực hiện error dispatch tới error page đã cấu hình. Filter chỉ map `REQUEST` sẽ không tự chạy trong dispatch `ERROR`; nếu cần audit hoặc correlation cho error page, hãy khai báo dispatcher type tương ứng.

Một response đã commit không thể tùy ý đổi status/header hoặc forward sang trang lỗi. Vì vậy, filter không nên ghi/flush response quá sớm nếu còn cần xử lý lỗi downstream.

## 11. Ví dụ tổng hợp: authentication trước authorization và servlet

Một API `/api/orders/*` có thể sử dụng các filter theo trình tự:

1. `CorrelationFilter` tạo hoặc tiếp nhận request ID và đặt vào logging context.
2. `AuthenticationFilter` xác minh session/token và thiết lập principal.
3. `AuthorizationFilter` kiểm tra quyền truy cập tài nguyên.
4. `AuditFilter` ghi nhận kết quả truy cập.
5. `OrderServlet.service()` nhận request và dispatch tới `doGet()` hoặc `doPost()`.

Nếu authentication thất bại, filter trả 401 và dừng chain. Nếu xác thực thành công nhưng thiếu quyền, authorization filter trả 403. Servlet chỉ được gọi khi request đi qua các bước kiểm tra trước đó.

Trong hệ thống thực tế, cần xác định rõ filter nào chịu trách nhiệm ghi audit cho cả request bị chặn, cách bảo vệ token/cookie và cách xử lý request ID do client gửi. Không tin tưởng trực tiếp một correlation ID hoặc identity header từ client nếu proxy chưa xác thực và chuẩn hóa nó.

## 12. Lỗi thường gặp và cách chẩn đoán

**Filter không chạy:** kiểm tra filter đã được đăng ký chưa, annotation scanning có bật không, tên class có đúng không, URL pattern có khớp không và dispatcher type có bao gồm loại dispatch hiện tại không.

**Servlet không được gọi:** một filter phía trước có thể đã kết thúc chain; filter có thể ném exception hoặc gọi `sendError`; request có thể được forward/include tới resource khác; hoặc servlet mapping không khớp như dự kiến.

**Thứ tự filter sai:** kiểm tra thứ tự `filter-mapping` trong `web.xml`, các mapping trùng nhau và cách filter được đăng ký bằng annotation/programmatic API. Đặt thứ tự tường minh khi có dependency giữa filter.

**Filter chạy hai lần:** request có thể đi qua forward, error hoặc async dispatch; filter cũng có thể có nhiều mapping. Ghi log `DispatcherType`, URI, request ID và servlet path để xác định đây là dispatch mới hay đăng ký trùng.

**Request body bị mất:** filter đã đọc input stream hoặc reader trước servlet. Nếu cần đọc body nhiều lần, phải thiết kế request wrapper có buffer và giới hạn kích thước; không đọc toàn bộ upload lớn vào heap.

**Response bị ghi hai lần hoặc không đổi được status:** downstream đã commit response, filter gọi chain nhiều lần hoặc wrapper xử lý flush/close không đúng. Kiểm tra `isCommitted()`, writer/output stream và thứ tự đóng tài nguyên.

**Async không hoạt động:** kiểm tra async-supported của servlet và mọi filter trong chain, đồng thời xác nhận filter mapping có dispatcher `ASYNC` nếu cần tham gia lần dispatch tiếp theo.

**Lỗi đồng thời khó tái hiện:** filter hoặc servlet có mutable field dùng chung, ThreadLocal không được dọn trong `finally`, hoặc resource không thread-safe. Dùng request ID, thread dump và tracing để theo dõi.

## 13. Quy trình kiểm tra một request qua Filter chain

Khi cần điều tra vì sao endpoint trả sai kết quả, hãy lần theo theo trình tự:

1. Xác nhận request tới đúng Connector và Context.
2. Xác định servlet mapping nào chọn Wrapper đích.
3. Liệt kê filter đã đăng ký và từng `filter-mapping` áp dụng cho URL/servlet đó.
4. Xác định dispatcher type hiện tại: REQUEST, FORWARD, INCLUDE, ERROR hay ASYNC.
5. Ghi log thứ tự filter bắt đầu, trước/sau `chain.doFilter()` và thời gian downstream.
6. Xác nhận filter cuối cùng có chuyển tới servlet hay đã chặn request.
7. Kiểm tra `Servlet.service()` và HTTP method dispatch tới `doGet`, `doPost` hoặc phương thức tương ứng.
8. Kiểm tra response status/header/body, trạng thái committed và error dispatch nếu có.

Ví dụ log hữu ích:

```text
requestId=8f12 dispatch=REQUEST filter=CorrelationFilter phase=before
requestId=8f12 dispatch=REQUEST filter=AuthenticationFilter phase=before
requestId=8f12 dispatch=REQUEST filter=AuthorizationFilter phase=before
requestId=8f12 servlet=OrderServlet method=doGet phase=enter
requestId=8f12 servlet=OrderServlet method=doGet phase=exit status=200
requestId=8f12 dispatch=REQUEST filter=AuthorizationFilter phase=after
requestId=8f12 dispatch=REQUEST filter=AuthenticationFilter phase=after
requestId=8f12 dispatch=REQUEST filter=CorrelationFilter phase=after
```

Đây là log minh họa. Trong production, tránh log thông tin xác thực hoặc dữ liệu cá nhân; dùng request ID để liên kết log giữa proxy, filter, servlet và các dịch vụ phụ thuộc.

## 14. Checklist triển khai Filter an toàn

- [ ] Filter chỉ làm nhiệm vụ xuyên suốt phù hợp; logic nghiệp vụ nằm ở tầng thích hợp.
- [ ] Filter được đăng ký đúng bằng annotation, `web.xml` hoặc programmatic API.
- [ ] URL pattern/servlet-name mapping khớp đúng phạm vi mong muốn.
- [ ] Thứ tự filter được xác định tường minh khi có phụ thuộc.
- [ ] Dispatcher type được khai báo đầy đủ cho REQUEST/FORWARD/INCLUDE/ERROR/ASYNC theo nhu cầu.
- [ ] Filter và servlet an toàn khi nhiều thread gọi đồng thời.
- [ ] `chain.doFilter()` được gọi đúng vị trí; việc chặn request có response rõ ràng.
- [ ] Cleanup nằm trong `finally` hoặc callback lifecycle phù hợp.
- [ ] Request/response wrapper tuân thủ encoding, stream, flush, close và commit semantics.
- [ ] Async support được bật nhất quán trên servlet và tất cả filter liên quan.
- [ ] Log có request ID và dispatcher type nhưng không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Đã kiểm thử request bình thường, request bị chặn, lỗi, forward/include và async dispatch.

## 15. Những điểm cần nhớ

- Tomcat chọn Context và Wrapper, sau đó xây dựng filter chain phù hợp với request, mapping và dispatcher type.
- Filter chạy trước servlet; mỗi filter có thể xử lý trước/sau downstream hoặc kết thúc chain có chủ đích.
- Khi chain đi hết, container gọi `Servlet.service()`; với `HttpServlet`, phương thức này phân phối theo HTTP method tới `doGet()`, `doPost()` và các phương thức tương ứng.
- Thứ tự mapping ảnh hưởng thứ tự filter; phần sau `chain.doFilter()` chạy ngược thứ tự lời gọi.
- Forward, include, error và async là các dispatcher type riêng; filter phải được map cho loại dispatch cần tham gia.
- Filter và servlet instance có thể được gọi đồng thời; cần thread safety, cleanup và quản lý response commit đúng cách.

Khi hiểu rõ filter chain và `Servlet.service()`, bạn có thể lần theo request từ lúc Tomcat chọn servlet tới khi response quay về client, đồng thời thiết kế các chức năng bảo mật, logging, tracing và xử lý request nhất quán trong ứng dụng web Java.
