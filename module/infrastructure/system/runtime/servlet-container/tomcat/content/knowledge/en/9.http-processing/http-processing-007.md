# Chuỗi xử lý lỗi và error page

Khi một request đến ứng dụng Java, lỗi có thể xuất hiện ở nhiều lớp: request không hợp lệ tại Connector, URL không khớp tài nguyên, Filter từ chối truy cập, Servlet phát sinh exception, hoặc một dịch vụ phụ thuộc bị lỗi trong lúc xử lý nghiệp vụ. Người dùng cần nhận một HTTP response có status và nội dung phù hợp; người vận hành cần đủ thông tin để xác định nguyên nhân. Nếu hai mục tiêu này bị trộn lẫn, hệ thống dễ trả stack trace cho client, che mất status code gốc hoặc ghi log trùng lặp mà vẫn không tìm ra lỗi.

Servlet API cung cấp cơ chế error page để ứng dụng chọn tài nguyên hiển thị khi Servlet hoặc Filter gọi `sendError()` hay khi exception thoát ra khỏi quá trình xử lý request. Tomcat còn có `ErrorReportValve` ở cấp Host để tạo báo cáo lỗi khi response vẫn ở trạng thái lỗi hoặc có exception chưa được xử lý. Hai cơ chế này có phạm vi khác nhau. Hiểu rõ chúng giúp cấu hình trang 404/500, xử lý exception, ghi log, bảo vệ thông tin nội bộ và chẩn đoán lỗi trong production.

## 1. Phân loại lỗi trong đường đi của request

Một lỗi HTTP có thể được tạo ra trước khi request đến ứng dụng hoặc trong lúc ứng dụng xử lý.

| Nơi phát sinh | Ví dụ | Lớp thường chịu trách nhiệm |
|---|---|---|
| Trình duyệt hoặc mạng | DNS không phân giải, TLS handshake thất bại, kết nối timeout | Client, DNS, TLS endpoint, firewall hoặc proxy |
| Tomcat Connector | Request line/header không hợp lệ, header quá lớn, body vượt giới hạn | HTTP/AJP Connector |
| Catalina định tuyến | Host hoặc Context không tồn tại, Servlet mapping không khớp | Engine, Host, Context và mapping |
| Filter hoặc Servlet | Không xác thực được, tài nguyên không tồn tại, exception nghiệp vụ | Web application và Servlet error-page mechanism |
| Dịch vụ phụ thuộc | Database unavailable, gọi API ngoài timeout, hết connection pool | Tầng nghiệp vụ và tích hợp |
| Reverse proxy | Backend không phản hồi, upstream reset, proxy timeout | Apache HTTP Server, load balancer hoặc gateway |

Một status code không luôn chỉ ra chính xác lớp đã tạo lỗi. Ví dụ:

- `404 Not Found` có thể do ứng dụng gọi `sendError(404)`, do Servlet mapping không tồn tại hoặc do proxy định tuyến sai.
- `500 Internal Server Error` có thể đến từ exception trong Servlet, lỗi khi render error page hoặc lỗi container.
- `502 Bad Gateway` và `504 Gateway Timeout` thường được reverse proxy tạo ra khi backend trả response không hợp lệ hoặc không kịp phản hồi.

Vì vậy, cần đối chiếu response với access log, log ứng dụng, log Tomcat và log reverse proxy theo cùng request ID hoặc correlation ID.

## 2. Phân biệt setStatus() và sendError()

Đây là điểm quan trọng nhất khi cấu hình error page.

### setStatus(): đặt status cho response do ứng dụng tự tạo

`HttpServletResponse.setStatus()` thay đổi status code của response. Phương thức này phù hợp khi Servlet tự tạo cả status lẫn body:

~~~java
response.setStatus(HttpServletResponse.SC_NOT_FOUND);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.getWriter().write("{\"error\":\"order_not_found\"}");
~~~

Trong trường hợp này, ứng dụng tự chịu trách nhiệm tạo nội dung lỗi. Việc gọi `setStatus(404)` không kích hoạt cơ chế error page được khai báo bằng `web.xml`. Đây là hành vi được quy định trong Jakarta Servlet API.

### sendError(): yêu cầu container thực hiện error handling

`sendError()` báo cho Servlet container rằng request đã gặp lỗi:

~~~java
response.sendError(HttpServletResponse.SC_NOT_FOUND);
~~~

Khi gọi `sendError()`, container có thể tra cứu khai báo `<error-page>` trong web application và dispatch đến tài nguyên tương ứng. Response buffer chưa commit sẽ được xóa và thay bằng nội dung error page. Sau lời gọi này, Servlet không được tiếp tục ghi response. Nếu response đã commit, `sendError()` sẽ ném `IllegalStateException`.

~~~java
response.sendError(
        HttpServletResponse.SC_SERVICE_UNAVAILABLE,
        "Order service is temporarily unavailable");
return;
~~~

Thông điệp truyền vào `sendError(status, message)` có thể được sử dụng trong nội dung báo lỗi mặc định. Nếu web application có error page khớp status code, nội dung của error page sẽ được trả về theo cấu hình đó.

### So sánh hai phương thức

| Tiêu chí | setStatus() | sendError() |
|---|---|---|
| Mục đích | Đặt status cho response do ứng dụng tạo | Chuyển response sang luồng xử lý lỗi của container |
| Kích hoạt web.xml error page | Không | Có, nếu khai báo phù hợp |
| Response buffer | Giữ nội dung đã ghi trong buffer | Xóa buffer chưa commit để thay bằng nội dung lỗi |
| Có thể ghi tiếp body | Có thể, nếu response chưa commit | Không nên; response được kết thúc |
| Khi response đã commit | Thay đổi status không còn hiệu lực | Ném `IllegalStateException` |
| Trường hợp phù hợp | API tự tạo JSON 404/409/422 | Muốn container dispatch đến trang lỗi chung |

Không dùng `setStatus(500)` rồi chờ `web.xml` tự gọi error page. Nếu muốn dùng error-page mapping, hãy gọi `sendError()` hoặc để exception phù hợp thoát ra khỏi Servlet/Filter.

## 3. Exception propagation và cách container chọn error page

Servlet container có thể xử lý exception thoát ra khỏi quá trình phục vụ request. Các loại exception thường gặp gồm:

- Runtime exception hoặc Error;
- `ServletException` và các lớp con;
- `IOException` và các lớp con.

Nếu web application khai báo error page theo `exception-type`, container so khớp kiểu exception với các khai báo. Lớp exception gần nhất trong cây kế thừa được ưu tiên. Nếu exception là `ServletException` và không có mapping phù hợp cho chính exception đó, container có thể kiểm tra root cause được bọc bên trong.

Ví dụ:

~~~java
public class OrderNotFoundException extends RuntimeException {
    public OrderNotFoundException(String orderId) {
        super("Order not found: " + orderId);
    }
}
~~~

Servlet có thể để exception truyền đến container:

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response)
        throws IOException {

    String orderId = request.getParameter("id");
    Order order = orderService.findById(orderId);

    if (order == null) {
        throw new OrderNotFoundException(orderId);
    }

    response.setContentType("application/json");
    response.setCharacterEncoding("UTF-8");
    response.getWriter().write(order.toJson());
}
~~~

Nếu `OrderNotFoundException` được khai báo trong `web.xml`, container sẽ chọn error page tương ứng. Nếu không có mapping, exception có thể được xử lý bởi error page mặc định hoặc cơ chế báo lỗi cấp container.

### Exception bị bắt trong ứng dụng

Nếu Servlet tự bắt exception:

~~~java
try {
    orderService.process(orderId);
} catch (OrderNotFoundException ex) {
    response.sendError(HttpServletResponse.SC_NOT_FOUND);
    return;
}
~~~

Container chỉ nhìn thấy `sendError(404)`, không còn nhận exception gốc như một exception chưa xử lý. Khi đó, error page được chọn theo status code. Nếu cần ghi log nguyên nhân, ứng dụng phải log exception ở nơi bắt lỗi trước khi chuyển thành status.

Không bắt `Exception` rồi trả 200 hoặc một thông báo chung mà không ghi nhận nguyên nhân. Cách đó làm mất tín hiệu lỗi, khiến monitor và client hiểu nhầm request thành công.

## 4. Khai báo error page trong web.xml

Servlet deployment descriptor cho phép ánh xạ error page theo HTTP status code, theo exception class hoặc khai báo một trang mặc định.

Ví dụ:

~~~xml
<error-page>
    <error-code>404</error-code>
    <location>/WEB-INF/errors/404.jsp</location>
</error-page>

<error-page>
    <error-code>403</error-code>
    <location>/WEB-INF/errors/403.jsp</location>
</error-page>

<error-page>
    <exception-type>com.example.order.OrderNotFoundException</exception-type>
    <location>/WEB-INF/errors/order-not-found.jsp</location>
</error-page>

<error-page>
    <exception-type>java.lang.Throwable</exception-type>
    <location>/WEB-INF/errors/500.jsp</location>
</error-page>

<error-page>
    <location>/WEB-INF/errors/default-error.jsp</location>
</error-page>
~~~

Đây là các fragment có thể đặt bên trong phần tử `<web-app>` của `WEB-INF/web.xml`. Namespace và version của deployment descriptor phải phù hợp với Servlet API mà ứng dụng đang sử dụng.

### Error page theo status code

`<error-code>` khớp status code mà ứng dụng hoặc container gửi bằng cơ chế error handling. Ví dụ:

- `400`: request không hợp lệ;
- `401`: cần xác thực;
- `403`: bị từ chối truy cập;
- `404`: không tìm thấy tài nguyên;
- `405`: HTTP method không được hỗ trợ;
- `409`: xung đột trạng thái tài nguyên;
- `429`: vượt giới hạn request nếu ứng dụng hoặc gateway sử dụng status này;
- `500`: lỗi nội bộ;
- `503`: dịch vụ tạm thời không sẵn sàng.

Một status code chỉ được khai báo một lần trong danh sách error page của deployment descriptor.

### Error page theo exception type

`<exception-type>` nhận tên đầy đủ của lớp exception, bao gồm package. Nếu nhiều mapping cùng có thể khớp, lớp cụ thể nhất trong cây kế thừa được chọn.

Ví dụ:

~~~xml
<error-page>
    <exception-type>com.example.security.AccessDeniedException</exception-type>
    <location>/WEB-INF/errors/access-denied.jsp</location>
</error-page>

<error-page>
    <exception-type>java.lang.Exception</exception-type>
    <location>/WEB-INF/errors/500.jsp</location>
</error-page>
~~~

Mapping cụ thể cho `AccessDeniedException` được ưu tiên hơn mapping tổng quát `Exception`. Khi dùng `ServletException`, container có thể kiểm tra root cause nếu không tìm thấy mapping phù hợp cho wrapper exception.

### Error page mặc định

Một phần tử `<error-page>` chỉ có `<location>` mà không có `<error-code>` hoặc `<exception-type>` được xem là default error page của web application. Nó được dùng khi không có mapping cụ thể phù hợp.

Không khai báo nhiều default error page. Cũng không nên đặt error page mặc định thành một tài nguyên phụ thuộc database hoặc dịch vụ ngoài; nếu chính dịch vụ đó đang lỗi, trang lỗi có thể tiếp tục thất bại.

### Đặt error page trong WEB-INF

Đặt trang lỗi ở `/WEB-INF/errors/` giúp client không thể truy cập trực tiếp bằng URL thông thường. Container có thể dispatch nội bộ đến tài nguyên này trong quá trình xử lý lỗi.

Đường dẫn `<location>` là đường dẫn trong web application, bắt đầu bằng `/`. Nó không phải đường dẫn tuyệt đối trên hệ điều hành. Ví dụ `/WEB-INF/errors/404.jsp` là tài nguyên trong WAR, không phải file `/WEB-INF/...` ở filesystem của máy chủ.

## 5. Error dispatch và DispatcherType.ERROR

Khi container chuyển request đến error page, đây là một lần dispatch có kiểu `DispatcherType.ERROR`. Nó khác với request ban đầu có `DispatcherType.REQUEST`, khác với forward/include và khác với dispatch của xử lý bất đồng bộ.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat
    participant F as Filter chain
    participant S as Servlet
    participant E as Error page
    participant V as ErrorReportValve

    C->>T: HTTP request
    T->>F: DispatcherType.REQUEST
    F->>S: Gọi Servlet
    alt sendError hoặc exception thoát ra
        S-->>T: Error status hoặc exception
        T->>T: Tra cứu error-page trong Context
        T->>F: DispatcherType.ERROR nếu mapping filter phù hợp
        F->>E: Dispatch đến error resource
        E-->>T: Nội dung error response
    else Response bình thường
        S-->>T: Status và body
    end
    T->>V: Kiểm tra kết quả tại pipeline Host
    V-->>C: HTTP response
~~~

Sơ đồ mô tả khái quát. Nếu request bị từ chối trước khi chọn được web application, hoặc response đã commit, error page của ứng dụng có thể không được gọi. Khi đó, response có thể được tạo ở Connector, Catalina, Host Valve hoặc reverse proxy.

### Filter có chạy khi error dispatch không?

Filter chỉ được gọi cho dispatcher type mà nó được ánh xạ. Nếu không khai báo `<dispatcher>`, mặc định là `REQUEST`. Một Filter chỉ được map cho `REQUEST` sẽ không tự động chạy lại khi container dispatch đến error page.

Để áp dụng filter cho error page, khai báo rõ:

~~~xml
<filter>
    <filter-name>errorAuditFilter</filter-name>
    <filter-class>com.example.web.ErrorAuditFilter</filter-class>
</filter>

<filter-mapping>
    <filter-name>errorAuditFilter</filter-name>
    <url-pattern>/*</url-pattern>
    <dispatcher>ERROR</dispatcher>
</filter-mapping>
~~~

Có thể khai báo thêm `REQUEST`, `FORWARD`, `INCLUDE` hoặc `ASYNC` nếu filter cần xử lý các luồng đó. Chỉ thêm dispatcher type khi filter thực sự cần chạy ở luồng tương ứng; nếu không, log hoặc logic bảo mật có thể bị thực hiện nhiều lần.

### Error page nhận HTTP method nào?

Theo Jakarta Servlet 6.1, error dispatch được thực hiện như một HTTP GET để tránh hành vi không mong đợi. Method gốc được lưu trong request attribute `RequestDispatcher.ERROR_METHOD`. Vì vậy, khi một POST gây lỗi, `request.getMethod()` bên trong error page có thể là `GET`; muốn biết method ban đầu, đọc attribute tương ứng.

## 6. Các request attribute dành cho error page

Container cung cấp các attribute chuẩn để error resource biết request ban đầu gặp vấn đề gì.

| Hằng số API | Tên attribute | Kiểu dữ liệu |
|---|---|---|
| `RequestDispatcher.ERROR_STATUS_CODE` | `jakarta.servlet.error.status_code` | `Integer` |
| `RequestDispatcher.ERROR_EXCEPTION_TYPE` | `jakarta.servlet.error.exception_type` | `Class` |
| `RequestDispatcher.ERROR_MESSAGE` | `jakarta.servlet.error.message` | `String` |
| `RequestDispatcher.ERROR_EXCEPTION` | `jakarta.servlet.error.exception` | `Throwable` |
| `RequestDispatcher.ERROR_REQUEST_URI` | `jakarta.servlet.error.request_uri` | `String` |
| `RequestDispatcher.ERROR_QUERY_STRING` | `jakarta.servlet.error.query_string` | `String` |
| `RequestDispatcher.ERROR_SERVLET_NAME` | `jakarta.servlet.error.servlet_name` | `String` |
| `RequestDispatcher.ERROR_METHOD` | `jakarta.servlet.error.method` | `String` trong Servlet 6.1 |

Nên sử dụng hằng số `RequestDispatcher` thay vì tự gõ chuỗi attribute. Cách này giảm lỗi chính tả và giúp mã nguồn thích nghi tốt hơn với thay đổi namespace giữa các thế hệ Servlet.

Ví dụ một Servlet error handler đọc dữ liệu:

~~~java
import jakarta.servlet.RequestDispatcher;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class ErrorDetailsServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws ServletException, IOException {

        Integer status = (Integer) request.getAttribute(
                RequestDispatcher.ERROR_STATUS_CODE);
        String originalUri = (String) request.getAttribute(
                RequestDispatcher.ERROR_REQUEST_URI);
        String originalMethod = (String) request.getAttribute(
                RequestDispatcher.ERROR_METHOD);

        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Status: " + status);
        response.getWriter().println("URI: " + originalUri);
        response.getWriter().println("Method: " + originalMethod);
    }
}
~~~

Ví dụ dùng Jakarta Servlet 6.1, phù hợp với Tomcat 11. Với Tomcat 9 và Servlet API cũ hơn, namespace là `javax.servlet` và không có hằng số `ERROR_METHOD` của Servlet 6.1. Khi đó cần dùng các attribute có trong phiên bản Servlet tương ứng.

### Không hiển thị trực tiếp exception cho người dùng

`ERROR_EXCEPTION` có thể chứa đối tượng Throwable và stack trace. `ERROR_MESSAGE` có thể chứa thông tin nội bộ như SQL, đường dẫn file, tên host hoặc dữ liệu do người dùng gửi. Chỉ dùng chúng cho mục đích log nội bộ hoặc xử lý có kiểm soát.

Không render trực tiếp `ERROR_MESSAGE`, query string hoặc request URI vào HTML mà không escape output. Các giá trị này có thể chứa dữ liệu không đáng tin cậy và tạo lỗ hổng reflected XSS trong trang lỗi.

## 7. Tomcat ErrorReportValve và error page của ứng dụng

Tomcat có `org.apache.catalina.valves.ErrorReportValve`, một Valve dùng để tạo trang báo lỗi HTML ở cấp Host. Valve này có thể tạo nội dung cho HTTP status code lỗi hoặc exception chưa được xử lý, đồng thời hỗ trợ chỉ định file HTML tĩnh theo status hoặc exception type.

Đây là cơ chế của Tomcat, khác với `<error-page>` trong `WEB-INF/web.xml`:

| Cơ chế | Phạm vi | Cấu hình |
|---|---|---|
| Servlet error page | Một web application | `WEB-INF/web.xml` |
| ErrorReportValve | Pipeline của Catalina Host | `server.xml` và cấu hình Valve |
| Reverse proxy error page | Lớp proxy trước Tomcat | Cấu hình web server/load balancer |

Error page trong ứng dụng nên xử lý các lỗi nghiệp vụ mà ứng dụng nhận biết. ErrorReportValve là lớp báo lỗi ở cấp container khi response vẫn có trạng thái lỗi hoặc exception chưa được xử lý. Nếu request chưa đến được Context, `web.xml` của ứng dụng không thể xử lý request đó.

### Ẩn stack trace và phiên bản Tomcat

Theo tài liệu bảo mật Tomcat 11, ErrorReportValve mặc định có thể hiển thị thông tin server và báo cáo lỗi, bao gồm stack trace. Điều này hữu ích khi phát triển nhưng có thể làm lộ phiên bản Tomcat, tên package, đường dẫn hoặc chi tiết triển khai cho client.

Trong production:

- Cấu hình error page riêng trong web application.
- Đặt `showReport` thành `false` để không trả nội dung báo cáo/stack trace.
- Đặt `showServerInfo` thành `false` để không hiển thị thông tin phiên bản server.
- Ghi exception và stack trace vào log nội bộ với request ID để điều tra.
- Không vô hiệu hóa mọi lớp xử lý lỗi nếu điều đó khiến response lỗi không còn nội dung phù hợp.

Host hỗ trợ thuộc tính `errorReportValveClass` để chọn lớp Valve báo lỗi. Nếu dùng lớp mặc định, Tomcat sử dụng `org.apache.catalina.valves.ErrorReportValve`. Có thể thay bằng `JsonErrorReportValve` ở các phiên bản Tomcat cung cấp lớp đó nếu muốn báo lỗi JSON ở cấp container. Hãy kiểm tra tài liệu đúng nhánh Tomcat trước khi cấu hình.

### ErrorReportValve có thể trả file HTML tĩnh

Valve hỗ trợ các thuộc tính dạng `errorCode.nnn` và `exceptionType.fullyQualifiedClassName` để ánh xạ status/exception đến file HTML UTF-8. `errorCode.0` có thể dùng làm trang mặc định cho các status chưa được ánh xạ. Đường dẫn tương đối được tính từ `CATALINA_BASE`.

Không nhầm các thuộc tính này với `<error-page>` trong `web.xml`: một bên thuộc cấu hình Valve của Tomcat, bên kia thuộc deployment descriptor của web application.

## 8. Forward, include và error dispatch

`RequestDispatcher.forward()` và `include()` là các cơ chế điều hướng nội bộ trong web application. Chúng không giống error dispatch:

- `FORWARD`: request được chuyển tiếp đến Servlet/JSP khác; response buffer chưa commit được reset trước khi forward.
- `INCLUDE`: nội dung của tài nguyên đích được chèn vào response hiện tại; tài nguyên được include không được tự ý thay đổi status hoặc header của response.
- `ERROR`: container dispatch đến error resource theo cơ chế xử lý lỗi.
- `ASYNC`: request được dispatch lại trong quá trình xử lý bất đồng bộ.

Error-page mechanism không phải bộ bắt exception cho mọi lời gọi nội bộ. Servlet specification quy định cơ chế error page không can thiệp ngay tại điểm lỗi phát sinh trong lời gọi `RequestDispatcher` hoặc `Filter.doFilter()`. Nếu Servlet đích của một RequestDispatcher ném RuntimeException, ServletException hoặc IOException, exception được truyền về Servlet gọi. Thành phần gọi có thể bắt và xử lý tại ranh giới đó; nếu exception tiếp tục thoát khỏi quá trình xử lý request bên ngoài, container có thể xử lý request như một lỗi chưa được xử lý.

Không gọi `sendError()` sau khi response đã commit, chẳng hạn sau khi đã flush nội dung lớn ra client. Trong streaming response, lỗi có thể chỉ được ghi log và kết nối bị đóng; server không thể thay toàn bộ response đã gửi bằng một trang lỗi mới.

## 9. Lỗi trong xử lý bất đồng bộ

Với Servlet asynchronous processing, request có thể tiếp tục trên thread khác sau khi Servlet gọi `startAsync()`. Error handling cần được thiết kế riêng:

- Exception phát sinh trong thread do ứng dụng tự tạo phải được ứng dụng bắt và xử lý.
- `AsyncListener.onError()` nhận thông báo lỗi của chu kỳ async.
- `AsyncListener.onTimeout()` được gọi khi async request hết thời gian.
- `AsyncContext.dispatch()` đưa request trở lại luồng dispatch của container; lỗi trong quá trình dispatch có thể đi vào error handling của Servlet.
- Khi không thể tiếp tục xử lý, ứng dụng cần gọi `complete()` hoặc thực hiện quy trình kết thúc async phù hợp.

Khi timeout xảy ra, container gọi các listener. Nếu không listener nào gọi `complete()` hoặc `dispatch()`, container thực hiện error dispatch với status 500; sau đó container hoàn tất async nếu error page không tiếp tục dispatch hoặc complete. Vì vậy, listener cần có quyết định kết thúc rõ ràng.

Ví dụ:

~~~java
AsyncContext async = request.startAsync();

async.addListener(new AsyncListener() {
    @Override
    public void onComplete(AsyncEvent event) {
        // Ghi nhận request async đã hoàn tất.
    }

    @Override
    public void onTimeout(AsyncEvent event) throws IOException {
        HttpServletResponse response =
                (HttpServletResponse) event.getSuppliedResponse();
        if (!response.isCommitted()) {
            response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().println("Request timed out");
        }
        event.getAsyncContext().complete();
    }

    @Override
    public void onError(AsyncEvent event) {
        Throwable error = event.getThrowable();
        // Ghi log error với correlation ID.
    }

    @Override
    public void onStartAsync(AsyncEvent event) {
        // Đăng ký lại listener nếu chu kỳ async mới được bắt đầu.
    }
});
~~~

Đây là ví dụ minh họa callback. Trong mã thực tế, cần xử lý trường hợp response đã commit, tránh gọi `sendError()` sau khi client đã nhận một phần dữ liệu và bảo đảm async lifecycle được hoàn tất đúng cách.

## 10. Thiết kế error page cho HTML và API

Trang lỗi HTML và lỗi API có nhu cầu khác nhau. Một trang HTML có thể hiển thị tiêu đề, hướng dẫn quay lại hoặc mã tham chiếu hỗ trợ. API thường cần JSON có cấu trúc ổn định để client có thể xử lý.

Ví dụ JSON error response:

~~~json
{
  "type": "https://api.example.com/problems/order-not-found",
  "title": "Order not found",
  "status": 404,
  "detail": "The requested order is not available.",
  "instance": "/api/orders/42",
  "traceId": "01JEXAMPLE123"
}
~~~

Các trường trong ví dụ mang tính minh họa. `detail` không nên chứa SQL, stack trace, internal hostname hoặc exception message chưa được kiểm soát.

Một ứng dụng phục vụ cả browser và API có thể:

- dùng error page HTML cho route giao diện;
- dùng error handler JSON cho `/api/*`;
- dùng một mã `traceId` hoặc `requestId` chung cho response và log;
- giữ nguyên HTTP status code đúng với nguyên nhân;
- đặt `Content-Type` phù hợp, ví dụ `text/html` hoặc `application/problem+json`;
- không trả status 200 chỉ vì error page render thành công.

Nếu dùng một `<error-page>` chung, error Servlet/JSP cần xem request path và `Accept` header để chọn nội dung phù hợp. Với API có yêu cầu schema ổn định, xử lý lỗi ở tầng framework hoặc Servlet chuyên biệt thường dễ kiểm soát hơn.

## 11. Bảo mật khi trả error page

Trang lỗi là một phần của bề mặt tấn công. Cần tuân thủ các nguyên tắc sau:

1. **Không trả stack trace:** Stack trace có thể tiết lộ package, class, đường dẫn, framework và phiên bản thư viện.
2. **Không trả thông tin hạ tầng:** Tránh hiển thị hostname nội bộ, JDBC URL, SQL, tên database, đường dẫn filesystem hoặc biến môi trường.
3. **Escape dữ liệu động:** Mọi URI, query string, message hoặc input hiển thị trong HTML phải được encode theo ngữ cảnh.
4. **Không lộ bí mật trong log:** Không ghi password, session ID, bearer token hoặc authorization header khi ghi exception.
5. **Giữ nguyên status code:** Error page 404 phải trả 404, error page 500 phải trả 500.
6. **Không tạo redirect loop:** Trang lỗi nên là tài nguyên đơn giản, không phụ thuộc route đang lỗi hoặc đăng nhập vào chính ứng dụng.
7. **Giữ trang lỗi nhẹ:** Không truy vấn database hoặc gọi API ngoài chỉ để render lỗi.
8. **Không tiết lộ sự tồn tại của tài khoản:** Với lỗi xác thực, thông điệp cần tuân theo chính sách chống user enumeration.
9. **Không cache nội dung nhạy cảm:** Xem xét `Cache-Control: no-store` cho error page có thông tin theo người dùng.
10. **Tách client message và server detail:** Client nhận mã lỗi và trace ID; log nội bộ lưu nguyên nhân cùng stack trace.

Một error page tốt giúp người dùng hiểu bước tiếp theo, đồng thời giữ lại dữ liệu đủ để đội vận hành điều tra ở phía server.

## 12. Ghi log và theo dõi lỗi

Error page chỉ giải quyết nội dung response. Nó không thay thế log và monitoring.

Một bản ghi lỗi hữu ích thường có:

- timestamp và timezone;
- severity/level;
- trace ID hoặc correlation ID;
- HTTP method và route đã chuẩn hóa;
- status code;
- tên Servlet hoặc thành phần xử lý;
- exception class và stack trace;
- thời gian xử lý;
- node/instance ID và môi trường;
- thông tin dependency liên quan nếu có.

Không ghi toàn bộ request body hoặc cookie vào log theo mặc định. Chọn trường dữ liệu đủ để điều tra và đã được đánh giá quyền riêng tư.

### Kết hợp access log và application log

AccessLogValve giúp xác định request đã đến Tomcat hay chưa, status code và thời gian xử lý. Application log giúp hiểu exception hoặc lỗi nghiệp vụ xảy ra ở đâu. Log reverse proxy giúp xác định backend timeout, reset hoặc lỗi trước khi request đến Tomcat.

Khi điều tra một request lỗi, hãy đối chiếu:

1. Trace ID từ response hoặc header request.
2. Access log của reverse proxy.
3. AccessLogValve của Tomcat.
4. Log ứng dụng và stack trace.
5. Log Connector/Catalina nếu lỗi xảy ra trước khi vào Servlet.

Nếu không có correlation ID, có thể tạm đối chiếu timestamp, method, URI đã chuẩn hóa, status và node. Tránh dùng query string chứa dữ liệu nhạy cảm làm khóa tra cứu.

## 13. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Nơi kiểm tra |
|---|---|---|
| 404 nhưng error page ứng dụng không xuất hiện | Dùng `setStatus(404)`, request chưa vào Context, hoặc error page mapping sai | Servlet code, web.xml, Connector/Host |
| 500 nhưng không thấy exception trong log | Exception bị catch và bỏ qua, logger không ghi, hoặc lỗi ở proxy/container | Application log, catalina log, proxy log |
| Trang lỗi hiển thị status 200 | Error Servlet/JSP ghi response nhưng ứng dụng thay đổi status | Status trong error handler và response commit |
| Error page lặp vô hạn | Error page tự phát sinh lỗi hoặc dispatch về route lỗi | Error resource, Filter mapping, redirect |
| 403 thay vì 404 | Security constraint/filter từ chối trước khi resource được kiểm tra | Authentication, authorization, security filter |
| 502 hoặc 504 | Reverse proxy không kết nối hoặc chờ Tomcat quá lâu | Proxy error log, Connector, thread pool |
| Stack trace hiển thị cho client | ErrorReportValve hoặc error page trả chi tiết exception | `showReport`, custom error page |
| Trang lỗi không chạy filter audit | Filter không map `DispatcherType.ERROR` | `filter-mapping` trong web.xml |
| POST lỗi nhưng error page thấy GET | Error dispatch dùng GET theo Servlet spec | `RequestDispatcher.ERROR_METHOD` trong Servlet 6.1 |
| API nhận HTML thay vì JSON | Error page chung chỉ render HTML | Content negotiation và route mapping |
| Error page không render khi response streaming | Response đã commit trước khi lỗi xảy ra | Buffering, streaming code, log |
| JSP error page lại phát sinh 500 | JSP phụ thuộc resource hỏng hoặc lỗi compile/render | JSP compilation, dependency, error page log |

## 14. Quy trình chẩn đoán một response lỗi

Khi nhận được một status code bất thường, hãy kiểm tra theo trình tự:

1. **Xác định response được tạo ở đâu:** Client, reverse proxy, Tomcat Connector, Host/Context hay ứng dụng.
2. **Kiểm tra status và body:** Dùng `curl -i` hoặc công cụ tương đương để xem status, header và `Content-Type`.
3. **Kiểm tra access log:** Xác nhận request có đến Tomcat không và Tomcat ghi status nào.
4. **Kiểm tra log ứng dụng:** Tìm exception, trace ID, tên Servlet/Filter và thời gian phát sinh.
5. **Kiểm tra cách tạo lỗi:** Xem code đang dùng `sendError()`, `setStatus()` hay throw exception.
6. **Kiểm tra mapping:** Xác nhận error-code/exception-type và location tồn tại trong WAR.
7. **Kiểm tra dispatcher:** Nếu cần Filter khi error page chạy, xác nhận filter có dispatcher `ERROR`.
8. **Kiểm tra response commit:** Nếu body đã flush, container không thể thay bằng error page khác.
9. **Kiểm tra lớp container:** Nếu request chưa vào ứng dụng, xem Connector, Catalina và ErrorReportValve.
10. **Kiểm tra reverse proxy:** Nếu proxy trả 502/503/504, xác định upstream và timeout.

Ví dụ:

~~~bash
curl -i https://app.example.com/shop/orders/42
~~~

Lệnh này giúp quan sát status và response headers. Nó không cho biết toàn bộ nguyên nhân; cần kết hợp log trên các lớp.

## 15. Thực hành cấu hình error page cho ứng dụng

Giả sử một web application có context path `/shop` và cần:

- Trang 404 riêng khi không tìm thấy tài nguyên.
- Trang 403 khi người dùng không có quyền.
- Trang 500 chung cho exception chưa được xử lý.
- Ghi trace ID trong log và hiển thị mã tham chiếu cho người dùng.

### Bước 1: Khai báo mapping trong web.xml

~~~xml
<error-page>
    <error-code>404</error-code>
    <location>/WEB-INF/errors/404.jsp</location>
</error-page>

<error-page>
    <error-code>403</error-code>
    <location>/WEB-INF/errors/403.jsp</location>
</error-page>

<error-page>
    <error-code>500</error-code>
    <location>/WEB-INF/errors/500.jsp</location>
</error-page>

<error-page>
    <exception-type>java.lang.Throwable</exception-type>
    <location>/WEB-INF/errors/500.jsp</location>
</error-page>
~~~

### Bước 2: Dùng sendError khi cần container dispatch

~~~java
if (!authorizationService.canRead(user, order)) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
~~~

### Bước 3: Đọc status và trace ID trong error resource

Ví dụ Servlet error handler:

~~~java
Integer status = (Integer) request.getAttribute(
        RequestDispatcher.ERROR_STATUS_CODE);
String originalUri = (String) request.getAttribute(
        RequestDispatcher.ERROR_REQUEST_URI);
String traceId = (String) request.getAttribute("traceId");

response.setStatus(status != null ? status : 500);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.getWriter().write(errorJson(status, traceId));
~~~

Trong thực tế, hãy dùng JSON serializer để encode dữ liệu thay vì nối chuỗi thủ công. Trace ID nên được tạo ở filter hoặc middleware đầu request và lưu trong request attribute/MDC. Khi error dispatch chạy, bảo đảm mã tham chiếu vẫn có thể được đọc và được ghi vào log.

### Bước 4: Kiểm thử

- Gọi URL không tồn tại và xác nhận status 404 cùng đúng body.
- Gọi tài nguyên bị từ chối và xác nhận status 403.
- Gây exception có kiểm soát và xác nhận status 500.
- Kiểm tra response không chứa stack trace hoặc thông tin nội bộ.
- Xác nhận error filter chạy đúng một lần khi dispatcher là ERROR.
- Kiểm tra access log và application log có cùng trace ID.
- Kiểm tra API trả JSON, giao diện browser trả HTML nếu đó là yêu cầu thiết kế.

## 16. Những nguyên tắc cần nhớ

- `setStatus()` chỉ đặt status; `sendError()` yêu cầu container thực hiện error handling.
- Error page trong `web.xml` thuộc phạm vi một web application.
- Error page có thể được chọn theo status code, exception type hoặc làm default.
- Exception mapping ưu tiên lớp gần nhất trong cây kế thừa; `ServletException` có thể được kiểm tra root cause.
- Error dispatch có `DispatcherType.ERROR`; Filter phải được map rõ dispatcher này.
- Request attribute `RequestDispatcher.ERROR_*` cung cấp thông tin về lỗi gốc.
- Error dispatch dùng GET; Servlet 6.1 cung cấp `RequestDispatcher.ERROR_METHOD` để đọc method ban đầu.
- ErrorReportValve là cơ chế cấp Host của Tomcat, khác với error page trong web.xml.
- Không để stack trace, phiên bản Tomcat, SQL hoặc bí mật xuất hiện trong response công khai.
- Error page cần nhẹ, độc lập với dependency đang lỗi và giữ nguyên HTTP status.
- Ghi log nội bộ với trace ID; dùng access log và proxy log để lần theo toàn bộ request.
- Nếu response đã commit hoặc request chưa vào Context, error page của ứng dụng có thể không còn được gọi.

## Tài liệu tham khảo

- [Jakarta Servlet Specification 6.1 - Error Handling (Sections 10.9.1–10.9.3)](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
- [Jakarta Servlet 6.1 API - HttpServletResponse](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletResponse.html)
- [Jakarta Servlet 6.1 API - RequestDispatcher](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/RequestDispatcher.html)
- [Apache Tomcat 11 - The Valve Component: Error Report Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 - Host Container Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)
- [Apache Tomcat 11 - Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
