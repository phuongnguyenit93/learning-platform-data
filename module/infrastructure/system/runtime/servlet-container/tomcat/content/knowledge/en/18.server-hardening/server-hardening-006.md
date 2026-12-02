# Giới hạn phương thức HTTP và truy cập tài nguyên không mong muốn

**Hardening Apache Tomcat** không chỉ là cập nhật phiên bản hoặc bật HTTPS. Một ứng dụng web còn cần kiểm soát **những HTTP method nào được phép đi tới từng endpoint** và **những file, thư mục, Context nào không được truy cập công khai**. Nếu chỉ bảo vệ đường dẫn cho GET mà quên POST, PUT hoặc DELETE, ứng dụng có thể có lỗ hổng authorization. Nếu vô tình đóng gói file sao lưu, cấu hình hoặc tài nguyên nhạy cảm trong vùng web public, người dùng có thể tải trực tiếp chúng qua HTTP dù directory listing đã tắt.

Bài học thuộc chương **Bảo vệ máy chủ** của lộ trình học kiến trúc và vận hành Tomcat. Mục tiêu là thiết kế allowlist HTTP method theo endpoint, sử dụng security-constraint của Servlet đúng cách, hiểu giới hạn của DefaultServlet, bảo vệ WEB-INF/META-INF và tài nguyên ngoài ý muốn, phối hợp với reverse proxy, rồi kiểm thử trên môi trường giống production.

## 1. Phân lớp bảo vệ một request Tomcat

Một request thường đi qua các lớp:

~~~mermaid
flowchart TD
    Client["Client / Browser / API consumer"]
    Proxy["Reverse proxy / WAF / Load balancer"]
    Connector["Tomcat HTTP Connector"]
    Host["Engine, Host, Context routing"]
    Security["Servlet security constraints / Authenticator"]
    Filter["Application Filter / Router"]
    Servlet["Servlet / Controller / DefaultServlet"]
    Data["Business logic, files, database"]

    Client --> Proxy
    Proxy --> Connector
    Connector --> Host
    Host --> Security
    Security --> Filter
    Filter --> Servlet
    Servlet --> Data
~~~

| Lớp | Ví dụ biện pháp | Giới hạn |
|---|---|---|
| Proxy/WAF | Giới hạn method hoặc URL trên đường Internet | Có thể bị bypass nếu backend Tomcat truy cập trực tiếp được |
| Connector | Phân tích request; cấu hình TRACE | Không biết hợp đồng method của từng Servlet |
| Container security | Bảo vệ URL/method theo role và authentication | Không tự kiểm tra ownership của mọi object nghiệp vụ |
| Filter/Router | Allowlist verb, kiểm tra route, CORS | Chỉ có hiệu lực trên URL/dispatcher được cấu hình |
| DefaultServlet | Phục vụ file tĩnh, readonly và directory listing | Không biết một file bất kỳ ở document root có nhạy cảm không |
| Filesystem/Build | Quyền file, không đóng gói secret | Không thay thế kiểm soát authorization HTTP |

Nguyên tắc thiết kế là **phòng thủ nhiều lớp**: chặn từ bên ngoài khi phù hợp, nhưng giữ policy trong Tomcat và ứng dụng; không dựa vào một bộ lọc URL đơn giản để thay thế phân quyền nghiệp vụ.

## 2. Các HTTP method và bề mặt tấn công

| Method | Ý nghĩa HTTP thông thường | Điều cần lưu ý |
|---|---|---|
| GET | Đọc biểu diễn của resource | Không gây thay đổi state ngoài ý muốn; không làm lộ dữ liệu |
| HEAD | Nhận metadata tương ứng GET, không có body | Vẫn có thể lộ resource existence và header |
| POST | Gửi dữ liệu để xử lý hoặc tạo resource | Cần authentication, CSRF và kiểm tra input |
| PUT | Thay thế/tạo resource theo API contract | Có thể ghi đè dữ liệu nếu không phân quyền |
| PATCH | Cập nhật một phần resource | Cần kiểm tra field, role, ownership |
| DELETE | Xóa resource | Có nguy cơ xóa trái phép |
| OPTIONS | Khám phá method; dùng trong CORS preflight | Không đồng nghĩa cấp quyền cho request thực |
| TRACE | Diagnostic request echo | Nên vô hiệu hóa nếu không có yêu cầu đặc biệt |
| CONNECT | Lập tunnel qua proxy theo semantics HTTP | Không phải thao tác bình thường của origin Servlet |

Không có một danh sách method được phép phù hợp cho mọi web application. Ví dụ một REST API có thể cần PATCH hoặc DELETE, trong khi dịch vụ báo cáo chỉ cần GET và HEAD. **Hardening đúng là theo route và hợp đồng nghiệp vụ, không phải chặn PUT/DELETE bằng một quy tắc áp cho mọi hệ thống**.

### 2.1. Method và authorization là hai câu hỏi khác nhau

Ví dụ:

~~~text
GET    /api/orders/123    -> method hợp lệ, cần role reader và quyền xem order 123
PATCH  /api/orders/123    -> method hợp lệ, cần role editor và quyền sửa order 123
DELETE /api/orders/123    -> không được thiết kế, phải từ chối
TRACE  /api/orders/123    -> không được hỗ trợ
~~~

Việc user đã đăng nhập không có nghĩa họ được phép thực hiện tất cả method. Ngược lại, method được API hỗ trợ không có nghĩa mọi user đều được truy cập.

### 2.2. GET và HEAD

HEAD thường có semantics tương ứng GET nhưng không gửi response body. Trong Servlet API, HttpServlet xử lý HEAD theo hợp đồng riêng và có thể liên hệ đến doGet tùy implementation.

Với resource riêng tư, cần bảo vệ **cả GET và HEAD**, vì HEAD có thể làm lộ thông tin qua status, Content-Length hoặc header. Không dùng GET/HEAD để thực hiện hành động xóa hoặc cập nhật dữ liệu nếu không có một thiết kế được kiểm soát rõ ràng.

### 2.3. OPTIONS và CORS

Browser có thể gửi OPTIONS làm **CORS preflight** với header Origin và Access-Control-Request-Method. Đây là trao đổi chính sách cross-origin, không phải yêu cầu nghiệp vụ đã được ủy quyền.

Một response như:

~~~http
Access-Control-Allow-Methods: GET, POST, DELETE
~~~

không phải method firewall, cũng không thay authentication hoặc role check. Client ngoài browser vẫn có thể gửi DELETE; server phải tự quyết định có xử lý DELETE hay không.

## 3. Tạo ma trận method × URL × role

Trước khi chỉnh Connector hoặc web.xml, lập bảng endpoint:

| URL | Method hỗ trợ | Authentication | Kiểm tra quyền |
|---|---|---|---|
| /public/help | GET, HEAD | Public | Không có dữ liệu bí mật |
| /api/orders | GET, HEAD, POST | Có | reader/creator |
| /api/orders/* | GET, HEAD, PATCH | Có | Role và quyền trên từng order |
| /admin/* | Các method được định nghĩa riêng | Có | admin và yêu cầu bổ sung |
| /health/live | GET | Tùy mạng triển khai | Không tiết lộ thông tin nội bộ |
| URL không công bố | Không được giả định cho phép | Chính sách deny-by-default khi phù hợp | Không đi vào handler ngoài ý muốn |

Nên ghi rõ:

1. Hợp đồng method của từng endpoint.
2. Đường dẫn bên ngoài và Context path của Tomcat.
3. Endpoint có CORS preflight hay không.
4. URL nào do DefaultServlet phục vụ.
5. Forward/async dispatch có thể chạm endpoint không.
6. Có method override qua form hoặc header không.
7. Mã phản hồi mong đợi khi method không được hỗ trợ.
8. Authenticator/Filter/framework nào áp dụng trước handler.

Đối với method không được resource hỗ trợ, **405 Method Not Allowed** và header **Allow** thường là phản hồi phù hợp. Nhưng một request chưa xác thực hoặc không có quyền có thể bị xử lý thành 401/403 tùy thứ tự security policy; không buộc mọi request bị từ chối phải trả 405.

## 4. Tắt HTTP TRACE ở Connector

Tomcat HTTP Connector có thuộc tính **allowTrace**. Trong cấu hình thông thường mặc định là false; nên giữ TRACE bị vô hiệu hóa nếu không có nhu cầu được quản lý riêng.

Ví dụ server.xml:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    allowTrace="false"
    connectionTimeout="20000" />
~~~

TRACE có semantics phản chiếu request nhằm chẩn đoán. Khi không cần, việc bật TRACE tăng bề mặt tấn công, đặc biệt trong hệ thống có proxy hoặc cơ chế log phản chiếu thông tin nhạy cảm.

Kiểm tra có kiểm soát:

~~~bash
curl --include --request TRACE https://app.example.com/
~~~

Kỳ vọng: hệ thống **không phục vụ một TRACE response phản chiếu request ngoài chính sách**. Status cụ thể có thể do Connector, proxy hoặc WAF trả về.

Chỉ tắt TRACE ở Tomcat là chưa đủ nếu một proxy phía trước hoặc ứng dụng khác trên cùng host vẫn cho TRACE. Hãy kiểm tra endpoint public, từng node và đường backend có thể bị truy cập trực tiếp.

### 4.1. Tắt TRACE không chặn PUT, PATCH hay DELETE

**allowTrace=false không phải allowlist cho tất cả HTTP method.** Nếu một Servlet được thiết kế nhận DELETE, Tomcat vẫn có thể chuyển request DELETE đó tới ứng dụng.

Muốn hạn chế method theo API, dùng routing, Servlet/Filter, security constraints và proxy rules theo trách nhiệm từng tầng.

### 4.2. CONNECT không phải tính năng phải bật cho Servlet

Tomcat thông thường là origin server/servlet container, không phải HTTP forward proxy để thiết lập tunnel CONNECT tùy ý. Đừng mở endpoint chuyển tiếp đến hệ thống nội bộ chỉ vì client có thể gửi method CONNECT.

Nếu gateway hỗ trợ tunnel hoặc WebSocket, đánh giá cấu hình proxy và các bước xác thực theo yêu cầu thực tế.

## 5. Bảo vệ URL với security-constraint

Servlet specification cho phép khai báo **security-constraint** trong WEB-INF/web.xml để yêu cầu authentication, role và bảo đảm transport.

Ví dụ cho Tomcat 10.1 / Jakarta Servlet 6.0:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
           https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Private Orders</web-resource-name>
            <url-pattern>/api/orders/*</url-pattern>
        </web-resource-collection>
        <auth-constraint>
            <role-name>orders-user</role-name>
        </auth-constraint>
        <user-data-constraint>
            <transport-guarantee>CONFIDENTIAL</transport-guarantee>
        </user-data-constraint>
    </security-constraint>

    <login-config>
        <auth-method>BASIC</auth-method>
        <realm-name>Orders API</realm-name>
    </login-config>

    <security-role>
        <role-name>orders-user</role-name>
    </security-role>
</web-app>
~~~

**Không liệt kê http-method** trong web-resource-collection nghĩa là constraint được áp dụng cho **mọi method** ở URL pattern đó.

Đây thường là cách rõ ràng để bảo vệ mọi đường truy cập tới /api/orders/*, kể cả khi sau này ứng dụng thêm một HTTP verb mới.

### 5.1. Security constraint không quyết định method nghiệp vụ

Constraint trên yêu cầu role orders-user nhưng không nói endpoint chỉ hỗ trợ GET và POST. Nếu endpoint có DELETE, code vẫn phải kiểm tra quyền xóa order; nếu DELETE không hỗ trợ, router phải từ chối.

Hai nhiệm vụ:

- **Container authorization:** user nào được vượt qua đường dẫn bảo vệ.
- **Method policy:** endpoint xử lý verb nào và quyền cụ thể cho tác vụ nào.

Chỉ dựa trên một constraint role tổng quát sẽ không thay thế quyền trên từng object hoặc tenant.

### 5.2. Cẩn thận khi chỉ liệt kê một số method

Ví dụ:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Admin GET</web-resource-name>
        <url-pattern>/admin/*</url-pattern>
        <http-method>GET</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>admin</role-name>
    </auth-constraint>
</security-constraint>
~~~

Constraint này chỉ bảo vệ GET theo ràng buộc đã khai báo. Không được đọc nó thành "**chỉ GET được phép**". Nếu Servlet xử lý POST hoặc DELETE và không có ràng buộc khác, các method đó có nguy cơ **không được bảo vệ** như dự định.

HEAD, OPTIONS, PATCH và các method ít dùng cũng cần được đưa vào ma trận kiểm thử.

## 6. Uncovered HTTP methods và deny-uncovered-http-methods

**Uncovered HTTP methods** là những method còn nằm ngoài phạm vi bảo vệ mong muốn do cách khai báo các security constraints cho URL.

Servlet 3.1+ có phần tử:

~~~xml
<deny-uncovered-http-methods />
~~~

Nó yêu cầu container từ chối những HTTP method được coi là **uncovered theo bộ security constraints**, giúp giảm rủi ro khi chỉ ràng buộc một phần methods.

Ví dụ minh họa:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <deny-uncovered-http-methods />

    <security-constraint>
        <web-resource-collection>
            <web-resource-name>Admin GET</web-resource-name>
            <url-pattern>/admin/*</url-pattern>
            <http-method>GET</http-method>
        </web-resource-collection>
        <auth-constraint>
            <role-name>admin</role-name>
        </auth-constraint>
    </security-constraint>
</web-app>
~~~

Đoạn trên chỉ minh họa cơ chế, chưa bao gồm toàn bộ login-config/Realm thực tế của ứng dụng. Khi triển khai thật cần descriptor đầy đủ và namespace/schema phù hợp.

**Giới hạn cần nhớ:** deny-uncovered-http-methods **không phải global firewall ngăn tất cả HTTP method ngoài allowlist ở mọi URL**. Nó xử lý các method không được bao phủ trong khuôn khổ security constraints theo Servlet specification.

Nếu URL /public/help không có security-constraint nào, không nên dựa riêng vào phần tử này để chặn PUT hoặc DELETE tới /public/help.

### 6.1. Tùy chọn Context của Tomcat

Tomcat cũng có cấu hình liên quan đến **denyUncoveredHttpMethods** tại Context, ví dụ dạng:

~~~xml
<Context denyUncoveredHttpMethods="true" />
~~~

Cần đối chiếu với phiên bản Tomcat và Servlet specification đang sử dụng, vì hiệu lực còn liên quan deployment metadata. Không coi tùy chọn này thay thế allowlist tại API handler hay quy trình kiểm thử.

### 6.2. Cách giảm lỗi cấu hình

Nếu yêu cầu là "**mọi method ở /admin/* đều phải có role admin**", thường đơn giản nhất là bảo vệ URL pattern bằng một constraint **không nêu http-method**. Sau đó dùng router/Filter từ chối method không có nghiệp vụ.

Cách này dễ kiểm toán hơn nhiều constraint chồng lấp và tránh các lỗ hổng do quên method mới.

## 7. http-method-omission và deny-all

Servlet security constraints hỗ trợ **http-method-omission**: một constraint áp dụng cho những method **không** nằm trong danh sách loại trừ.

Ví dụ muốn **cấm các method khác GET/HEAD** ở /reports/*:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Deny non-read methods</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method-omission>GET</http-method-omission>
        <http-method-omission>HEAD</http-method-omission>
    </web-resource-collection>
    <auth-constraint />
</security-constraint>
~~~

**auth-constraint rỗng có nghĩa deny-all** đối với tài nguyên/method mà constraint áp dụng; nó **khác** với việc không khai báo auth-constraint.

Nếu GET/HEAD cũng cần authentication và role, thêm một constraint:

~~~xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Read reports</web-resource-name>
        <url-pattern>/reports/*</url-pattern>
        <http-method>GET</http-method>
        <http-method>HEAD</http-method>
    </web-resource-collection>
    <auth-constraint>
        <role-name>report-reader</role-name>
    </auth-constraint>
</security-constraint>
~~~

Cần kiểm tra quy tắc kết hợp của Servlet khi nhiều constraints cùng áp dụng. Không giả định "constraint cuối cùng ghi đè constraint trước".

### 7.1. 403 và 405 khác nhau

Một method bị từ chối bằng **security deny-all** có thể nhận **403 Forbidden**, trong khi API method allowlist dùng **405 Method Not Allowed** với **Allow header**.

Đây là hai quyết định khác nhau: cấm vì chính sách bảo mật và không hỗ trợ method theo hợp đồng resource. Nếu API contract yêu cầu 405, router/Servlet nên chủ động triển khai nó.

## 8. Dùng Filter để kiểm soát method theo endpoint

Filter hữu ích khi ứng dụng cần phản hồi 405 thống nhất.

Ví dụ Jakarta Servlet API trên Tomcat 10.1 và Java 11+:

~~~java
package com.example.orders.security;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.Set;

@WebFilter(
    urlPatterns = "/api/orders/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.FORWARD,
        DispatcherType.ASYNC
    }
)
public class OrderMethodFilter implements Filter {

    private static final Set<String> ALLOWED =
            Set.of("GET", "HEAD", "POST");

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        HttpServletRequest http =
                (HttpServletRequest) request;
        HttpServletResponse out =
                (HttpServletResponse) response;

        if (!ALLOWED.contains(http.getMethod())) {
            out.setHeader("Allow", "GET, HEAD, POST");
            out.sendError(
                HttpServletResponse.SC_METHOD_NOT_ALLOWED
            );
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

**Điều kiện sử dụng đúng:**

- Chỉ áp dụng cho /api/orders/*, không phải mọi Context của Tomcat.
- Allowlist phải khớp với API thực sự. Nếu API có PATCH, cần đưa PATCH vào danh sách và kiểm soát quyền tương ứng.
- HEAD chỉ nên công bố khi endpoint thực sự hỗ trợ HEAD theo hợp đồng.
- Filter không thực hiện authentication hoặc authorization trong ví dụ; cần các lớp đó riêng.
- Dispatcher types phải khớp kiến trúc: REQUEST, FORWARD, ASYNC là minh họa; có thể cần điều chỉnh theo luồng thực.
- Filter instance được tái sử dụng cho nhiều request. Không lưu dữ liệu request trong field mutable.
- Tomcat 9 cần namespace **javax.servlet** tương ứng, không dùng nguyên ví dụ Jakarta.

### 8.1. Tại sao method allowlist không thể thay thế role check?

Giả sử GET /api/orders/123 được phép. Điều đó chỉ nói GET là method hợp lệ; còn phải kiểm tra user nào được xem order 123. Với hệ thống đa tenant, có role reader không có nghĩa được xem đơn hàng của tenant khác.

Một endpoint nên lần lượt đáp ứng đầy đủ method policy, authentication, permission và object ownership.

### 8.2. CORS OPTIONS

Nếu browser frontend gửi CORS preflight, ứng dụng hoặc proxy có thể phải xử lý OPTIONS theo chính sách riêng.

Không mở OPTIONS vô điều kiện rồi suy ra request tiếp theo được cấp quyền. CORS preflight chỉ kiểm tra policy cross-origin; request nghiệp vụ vẫn phải qua authentication, method allowlist và authorization.

## 9. Servlet routing và method override

Servlet thông thường có các phương thức như doGet, doPost, doPut, doDelete, doHead và doOptions tùy loại request. Một Servlet chỉ thiết kế phục vụ GET có thể dùng:

~~~java
public class ReportServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        response.setContentType("application/json");
        response.getWriter().write("{\"status\":\"ok\"}");
    }
}
~~~

Những method không được Servlet hỗ trợ sẽ được xử lý theo behavior của HttpServlet và framework. Vẫn cần kiểm thử response thực tế, vì Filter, router hoặc một Servlet khác có thể nhận method trước.

### 9.1. Không coi việc thiếu doDelete là chính sách toàn hệ thống

Nếu một framework tự map DELETE hoặc một route mới xuất hiện sau nâng cấp, việc không override doDelete trong ReportServlet không bảo vệ toàn bộ ứng dụng.

Duy trì ma trận method và test theo URL công khai.

### 9.2. Method override từ form hoặc header

Một số framework có thể chuyển POST thành PUT/PATCH/DELETE dựa trên form field hoặc header sau một bước middleware.

Khi sử dụng cơ chế này:

- Phải quyết định có bật override không.
- Không cho client vượt rào authorization qua một header không được kiểm soát.
- Đánh giá thứ tự xử lý của proxy, Filter, router và framework.
- Kiểm tra method **sau khi được framework diễn giải** nếu nghiệp vụ cần.
- Không mặc định phương thức thực tế nhận ở Connector luôn bằng phương thức mà controller dùng.

Nếu ứng dụng không cần method override, không bật tính năng đó chỉ vì framework hỗ trợ.

## 10. DefaultServlet: giới hạn khả năng ghi và liệt kê thư mục

**DefaultServlet** là thành phần Tomcat dùng để phục vụ tài nguyên tĩnh khi không có mapping Servlet khác xử lý.

Hai tham số cấu hình quan trọng:

| Tham số | Giá trị thường an toàn | Ý nghĩa |
|---|---|---|
| readonly | true | Không cho DefaultServlet ghi/xóa tài nguyên thông qua HTTP |
| listings | false | Không tạo trang liệt kê nội dung thư mục |

Các giá trị mặc định của Tomcat thông thường cũng hướng tới readonly=true và listings=false, nhưng phải kiểm tra cấu hình hiệu lực của instance.

### 10.1. Không bật readonly=false chỉ để upload file

Bật DefaultServlet viết được tài nguyên qua HTTP có thể tạo bề mặt rủi ro lớn, đặc biệt khi quyền filesystem và route mapping không được giới hạn.

Nếu ứng dụng cần upload, hãy thiết kế endpoint riêng với:

- Authentication và authorization.
- Giới hạn kích thước, loại MIME và kiểm tra nội dung thực tế.
- Tên file do server kiểm soát, không dùng nguyên đường dẫn client.
- Lưu ngoài webroot hoặc vùng có thể thực thi.
- Quét file theo chính sách nếu cần.
- Quyền truy cập filesystem tối thiểu.
- Không cho upload JSP/JAR/bytecode vào thư mục deploy.

### 10.2. Tắt directory listing không bảo vệ file đã biết tên

Giả sử trong vùng resource công khai có:

~~~text
/backup/
    customers.sql
    config-old.properties
~~~

Nếu listings=false, request GET /backup/ có thể không liệt kê file. Nhưng GET /backup/customers.sql **vẫn có thể tải file** nếu nó nằm trong vùng public và không bị constraint bảo vệ.

Do đó, **không đưa file nhạy cảm vào document root** mới là biện pháp chính; listings=false chỉ là lớp phòng vệ bổ sung.

### 10.3. Mẫu định nghĩa DefaultServlet

Một định nghĩa minh họa:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>
        org.apache.catalina.servlets.DefaultServlet
    </servlet-class>
    <init-param>
        <param-name>readonly</param-name>
        <param-value>true</param-value>
    </init-param>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
</servlet>
~~~

Đây là minh họa các tham số, không nhất thiết cần chép nguyên khối vào mọi web.xml. Tomcat đã có default Servlet trong cấu hình mặc định; cần xem cách deployment descriptor và cấu hình mặc định được merge để tránh định nghĩa trùng hoặc thay đổi mapping ngoài ý muốn.

## 11. WEB-INF và META-INF không phải public webroot

Theo Servlet specification, nội dung dưới **WEB-INF** và **META-INF** của web application không được container phục vụ trực tiếp qua URL HTTP như file static public.

~~~text
orders.war
├── index.html                  # Public nếu route cho phép
├── assets/app.js               # Public nếu route cho phép
├── WEB-INF/web.xml             # Không public trực tiếp
├── WEB-INF/classes/...         # Class của ứng dụng
├── WEB-INF/lib/...             # Dependency JAR
└── META-INF/context.xml        # Metadata của ứng dụng
~~~

JSP ở WEB-INF/views vẫn có thể được Servlet forward nội bộ, nhưng client không được GET trực tiếp từ URL trỏ vào WEB-INF.

### 11.1. File bí mật đặt ở root WAR có thể bị lộ

Ví dụ đóng gói sai:

~~~text
orders.war
├── index.html
├── .env
├── secrets.json
├── config-prod.yml
├── backup.sql
├── source.zip
├── old-app.jar
└── assets/
~~~

Tomcat không tự nhận biết mọi file có tên .env, .sql hoặc .bak là bí mật. Những file đó có thể bị DefaultServlet phục vụ nếu nằm trong public resource tree.

Không nên chỉ dùng rule chặn theo extension để chữa lỗi này. Hãy **loại bỏ file nhạy cảm khỏi WAR/document root**.

### 11.2. Đặt tài nguyên đúng chỗ

- Servlet classes: WEB-INF/classes.
- Thư viện riêng ứng dụng: WEB-INF/lib.
- JSP không muốn client gọi trực tiếp: WEB-INF/views.
- Secret và cấu hình môi trường: cơ chế secret management hoặc thư mục ngoài public webroot với quyền chặt chẽ.
- Upload: kho file riêng, dùng endpoint download có authentication/authorization.
- Backup và database dump: bên ngoài appBase/document root.

Không có lý do vận hành thông thường để đặt private key, password file, database dump hoặc log nội bộ vào thư mục ứng dụng được phục vụ qua HTTP.

### 11.3. Đuôi file không mang chính sách bảo mật

Tomcat không mặc nhiên chặn mọi file có đuôi .properties, .yaml, .bak, .old, .zip, .log, .sql hoặc tên bắt đầu bằng dấu chấm.

Biện pháp vững chắc là build artifact theo allowlist nội dung công khai, tách cấu hình và secret ra khỏi vùng phục vụ HTTP, đồng thời giới hạn quyền filesystem.

## 12. URL normalization và directory traversal

Một số request có thể thử các dạng đường dẫn bất thường:

~~~text
/assets/../WEB-INF/web.xml
/assets/%2e%2e/WEB-INF/web.xml
/assets/%2F..%2Fsecret.txt
//admin/report
/admin;parameter/report
~~~

Đây là các chuỗi dùng cho **kiểm thử phòng thủ trong môi trường được phép**, không phải những đường dẫn được bảo đảm vượt qua Tomcat.

Hành vi decode, normalize, reject và route phụ thuộc phiên bản Tomcat, proxy và application framework.

### 12.1. Rủi ro khi proxy và Tomcat hiểu URL khác nhau

Một proxy có thể áp rule trước khi giải mã path; Tomcat hoặc router lại giải mã/chuẩn hóa theo cách khác. Khi đó cùng một request có thể đi qua rule của proxy nhưng được ứng dụng hiểu thành một đường dẫn được bảo vệ.

Cần:

1. Xác định bước normalize ở từng lớp.
2. Không lặp giải mã URL nhiều lần trong code ứng dụng.
3. Kiểm tra encoded slash, dot segment và path parameter theo phiên bản.
4. Đặt policy vào route/resource đã được chuẩn hóa đáng tin cậy.
5. Bổ sung test các đường dẫn biến thể được phép đánh giá.

### 12.2. encodedSolidusHandling

Một số phiên bản Tomcat cung cấp thuộc tính **encodedSolidusHandling** để điều khiển cách xử lý slash được percent-encode trong URL.

Không đổi thiết lập này tùy tiện để sửa một route mà chưa hiểu hậu quả bảo mật. Quy tắc cần nhất quán với proxy, Servlet mapping và application path handling.

Default và các giá trị hỗ trợ phải kiểm tra theo tài liệu đúng phiên bản Tomcat đang chạy.

### 12.3. Symlink và tài nguyên bên ngoài

Nếu ứng dụng cho phép symbolic link từ thư mục public sang thư mục cấu hình/backup, file nhạy cảm có thể bị expose khi resource mapping được cấu hình sai.

Không bật cơ chế follow symlink rộng mà không có chủ sở hữu rõ ràng; tránh đưa symlink trỏ tới secret vào webroot và giữ quyền ghi filesystem ở mức tối thiểu.

### 12.4. Download endpoint cũng cần chặn traversal

Ví dụ:

~~~text
GET /api/files?name=invoice.pdf
~~~

Không nối trực tiếp tham số name vào đường dẫn trên đĩa và bỏ qua kiểm tra. Nên ánh xạ ID logic sang file trong một storage root cố định, kiểm tra canonical path và xác minh quyền đối tượng/tenant trước khi trả dữ liệu.

## 13. Loại bỏ Context và tài nguyên mặc định không cần thiết

Một số bản cài Tomcat có thể kèm ứng dụng:

- manager.
- host-manager.
- docs.
- examples.
- ROOT mặc định.

Nếu không dùng, loại khỏi gói triển khai theo quy trình có kiểm soát. Nếu cần ứng dụng quản trị, hãy giới hạn truy cập:

- Authentication với role đúng của Tomcat Manager/Host Manager.
- HTTPS.
- Chỉ truy cập từ mạng/VPN/host quản trị được phép.
- Không dùng mật khẩu mặc định hoặc tài khoản dùng chung không kiểm soát.
- Audit thao tác deploy/undeploy.
- Không để API Manager public chỉ vì giao diện HTML đã bị chặn.

Không nên chỉ chặn /manager tại public proxy rồi cho phép truy cập trực tiếp cổng Tomcat backend từ bên ngoài.

### 13.1. Trang lỗi và thông tin máy chủ

Các error page phải tránh lộ stack trace, đường dẫn filesystem, cấu hình nội bộ hoặc thông tin môi trường không cần thiết.

Log chi tiết nên ở hệ thống logging nội bộ; response công khai chỉ cần thông báo lỗi được kiểm soát và mã tương quan nếu cần điều tra.

## 14. Reverse proxy/WAF: thêm một lớp, không thay Tomcat

Một policy logic ở proxy có thể là:

~~~text
/api/reports/*    GET, HEAD
/api/orders/*     GET, HEAD, POST, PATCH
/admin/*          theo hợp đồng chức năng quản trị
/static/*         GET, HEAD
~~~

Đây là mô hình chính sách, **không phải cú pháp cấu hình một proxy cụ thể**.

Khi áp dụng:

1. Đảm bảo public proxy và backend đều có phương án chặn request trái phép.
2. Không chặn OPTIONS sai cách nếu browser thực sự cần CORS preflight.
3. Giữ role/authorization ở ứng dụng.
4. Kiểm tra path rewrite và URL normalization có nhất quán không.
5. Không tin X-Forwarded-* header từ client không đáng tin.
6. Bảo vệ Tomcat backend khỏi truy cập trực tiếp.
7. Đo tác động của rule trước/sau release và chuẩn bị rollback.

### 14.1. Không dùng CORS thay method firewall

Browser tuân thủ CORS, nhưng curl hoặc API client trực tiếp không bị CORS hạn chế theo cùng cách.

**Access-Control-Allow-Methods** không ngăn một request HTTP bất kỳ tới server. Chỉ server-side policy mới quyết định method được xử lý hay không.

### 14.2. Kiểm tra nhiều đường đến cùng một backend

Nếu có public domain, internal domain, load balancer, NodePort hoặc cổng Tomcat trực tiếp, một rule trên public proxy có thể không áp dụng cho đường khác.

Ma trận kiểm thử nên gồm route chính và các đường truy cập backend được phép kiểm tra, với mọi method liên quan.

## 15. Kiểm thử method bằng curl

Trong môi trường thử nghiệm thuộc quyền quản lý:

~~~bash
BASE="https://app.example.com/orders"

curl --include "$BASE/api/reports/123"
curl --head "$BASE/api/reports/123"
curl --include --request POST "$BASE/api/reports/123"
curl --include --request PUT "$BASE/api/reports/123"
curl --include --request PATCH "$BASE/api/reports/123"
curl --include --request DELETE "$BASE/api/reports/123"
curl --include --request OPTIONS "$BASE/api/reports/123"
curl --include --request TRACE "$BASE/api/reports/123"
~~~

**Không gửi PUT, PATCH hoặc DELETE vào production với dữ liệu thật khi những request có thể gây side effect.** Dùng fixture và tài khoản kiểm thử trên staging.

### 15.1. Đọc kết quả

| Status | Cách hiểu thường gặp |
|---|---|
| 200 / 204 | Thành công hoặc không có body |
| 301 / 302 / 307 / 308 | Redirect; phải kiểm tra đích và request sau redirect |
| 401 | Thiếu hoặc sai authentication |
| 403 | Bị từ chối theo quyền/chính sách |
| 404 | Không tìm thấy resource hoặc bị che giấu |
| 405 | Method không được hỗ trợ; kiểm tra header Allow |
| 415 | Unsupported media type; chưa chứng minh method bị khóa |
| 500 | Lỗi server; không phải bằng chứng method policy hoạt động |

Không coi tất cả phản hồi khác 200 là pass. Ví dụ POST gây 500 vì NullPointerException là một lỗi ứng dụng, không phải sự từ chối có kiểm soát.

### 15.2. Header Allow của 405

Ví dụ:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
~~~

Header Allow nên phản ánh chính xác method được resource hiện tại hỗ trợ, không công bố những method thực tế không hoạt động.

### 15.3. OPTIONS và tự động công bố method

Một số Servlet/framework trả Allow cho OPTIONS dựa trên method đã triển khai. Nhưng vẫn phải thử request thực và authorization theo vai trò. Header Allow không thay thế kết quả kiểm thử nghiệp vụ.

## 16. Kiểm thử không lộ tài nguyên

Các URL điển hình cần kiểm tra trên hệ thống do mình quản lý:

~~~text
/WEB-INF/web.xml
/META-INF/context.xml
/WEB-INF/classes/com/example/Order.class
/WEB-INF/lib/orders-core.jar
/.env
/.git/config
/config-prod.yml
/backup.sql
/data.sql
/source.zip
/app.jar.old
/examples/
/docs/
/manager/html
/host-manager/html
~~~

Kỳ vọng: các file hoặc Context nhạy cảm **không được phục vụ công khai**. Response có thể là 403 hoặc 404, tùy deployment/policy.

Lưu ý:

- WEB-INF/META-INF được Servlet container bảo vệ ở mức đường truy cập HTTP trực tiếp.
- .env hoặc backup.sql **không mặc nhiên bị chặn** do tên file.
- 404 có thể chỉ có nghĩa file chưa tồn tại; không chứng minh route vẫn an toàn nếu file xuất hiện.
- Manager/Host Manager là các ứng dụng riêng nếu được triển khai; cần được kiểm soát hoặc gỡ bỏ.
- Kiểm tra cả Context path, alias hostname, rewrite rule và đường truy cập trực tiếp backend.

### 16.1. Kiểm tra nội dung WAR

~~~bash
jar tf orders.war
~~~

Trong CI, nên kiểm tra danh sách file để phát hiện:

- Secret, backup, dump, log, source archive nằm sai vị trí.
- Thư viện hoặc artifact build tạm không cần thiết.
- JSP, JAR hoặc code thực thi được upload vào khu vực deploy.
- File cấu hình môi trường nhạy cảm đóng gói nhầm.

Chỉ kiểm tra tên/vị trí file đã có thể ngăn nhiều sự cố; không cần đọc nội dung bí mật vào log.

## 17. Bảo vệ quyền đối tượng ngoài method/role

Một API có thể chỉ hỗ trợ GET nhưng vẫn có lỗ hổng truy cập dữ liệu:

~~~text
GET /api/reports/123
    -> Method GET được hỗ trợ
    -> User có role report-reader
    -> Nhưng report 123 thuộc tenant khác
    -> Phải từ chối theo policy của nghiệp vụ
~~~

Hệ thống cần kiểm tra:

1. Method có hợp lệ với endpoint không?
2. Người dùng có được xác thực không?
3. Role/permission có phù hợp không?
4. Người dùng có sở hữu hoặc được phép thao tác **resource cụ thể** không?
5. Tên file và đường dẫn sau normalization có còn nằm trong phạm vi cho phép không?

Không dựa vào URL pattern hoặc role chung để quyết định quyền trên mọi record, file và tenant.

### 17.1. CSRF cho method thay đổi trạng thái

Với ứng dụng sử dụng cookie/session, POST/PUT/PATCH/DELETE hoặc những hành vi thay đổi trạng thái cần xét CSRF defense.

Chặn method không có nghiệp vụ là cần thiết, nhưng không thay CSRF protection cho những method được cho phép.

### 17.2. Không đưa hành động xóa vào GET

Nếu GET /delete?id=123 gây xóa đơn hàng, việc proxy chỉ cho GET không làm hệ thống an toàn hơn. Cần sửa thiết kế API và quy tắc quyền, không chỉ cấu hình Connector.

## 18. Theo dõi sau hardening

Các chỉ số và log nên có:

- Request count theo method và route.
- Tỷ lệ 401/403/404/405.
- Số TRACE/CONNECT/verb bất thường bị từ chối.
- Request tới URL lạ như /.git, /WEB-INF hoặc backup.
- CORS preflight thất bại.
- Chênh lệch phản hồi giữa proxy và backend.
- Tỷ lệ 5xx sau thay đổi method policy.
- Traffic từ client hợp lệ bị ảnh hưởng.

Ví dụ log đã hạn chế dữ liệu nhạy cảm:

~~~text
time=...
requestId=...
method=DELETE
path=/api/reports/123
status=405
policy=report-method-allowlist
~~~

Không log Authorization header, token, password, session cookie hoặc raw request body nhạy cảm chỉ để chẩn đoán method.

### 18.1. Khi 405 tăng đột biến

1. Xác định endpoint và client bị ảnh hưởng.
2. Xem có API contract vừa thay đổi không.
3. Xem OPTIONS CORS preflight bị chặn không.
4. Kiểm tra rule của proxy, Tomcat và router có lệch nhau không.
5. Kiểm tra method override hoặc route mới.
6. Sửa allowlist theo chức năng thực, không cho phép mọi method bừa bãi.
7. Chạy regression test trước khi deploy lại.

## 19. Bài thực hành: hardening ứng dụng Orders

Giả sử ứng dụng có:

~~~text
/public/help            GET, HEAD
/api/orders             GET, HEAD, POST
/api/orders/{id}        GET, HEAD, PATCH
/admin/*                theo từng chức năng admin
/static/*               GET, HEAD
~~~

Yêu cầu:

- TRACE bị tắt tại Connector và proxy.
- Các endpoint private có authentication/authorization.
- DELETE tới Orders bị từ chối nếu nghiệp vụ chưa hỗ trợ.
- DefaultServlet readonly và listings tắt.
- Không chứa .env, backup, secret trong public WAR.
- Manager/Host Manager không public ngoài ý muốn.
- OPTIONS chỉ được xử lý theo nhu cầu CORS thực tế.
- Path variants không bypass được security policy.

### 19.1. Quy trình triển khai

1. Xây dựng method × URL × role matrix.
2. Giữ allowTrace=false.
3. Dùng security-constraint không liệt kê method nếu muốn bảo vệ mọi method của một URL.
4. Dùng deny-uncovered phù hợp nếu có method-specific constraints.
5. Đưa allowlist vào router hoặc Filter.
6. Kiểm tra DefaultServlet readonly/listings.
7. Kiểm tra nội dung WAR và quyền filesystem.
8. Deploy trên Tomcat test.
9. Gửi từng method với từng role.
10. Test URL variants, static resource và direct backend access.
11. Ghi kết quả theo status/header/body và kiểm tra không có side effect.
12. Chuẩn bị rollback khi thay đổi policy gây lỗi chức năng.

### 19.2. Tiêu chí pass

- GET/HEAD hợp lệ theo API contract.
- Request POST/PATCH yêu cầu đúng role và ownership.
- DELETE không hỗ trợ bị từ chối có kiểm soát.
- TRACE không phản chiếu request.
- WEB-INF/META-INF không tải trực tiếp được.
- File cấu hình/backup không tồn tại trong public webroot.
- CORS preflight hợp lệ vẫn hoạt động.
- Người dùng khác tenant không đọc/sửa được dữ liệu trái phép.
- Manager/Host Manager không công khai nếu không có nhu cầu quản trị.

## 20. Checklist production

- [ ] HTTP method allowlist được ghi rõ theo endpoint.
- [ ] TRACE bị tắt trên Connector và các lớp trung gian không cần TRACE.
- [ ] Reverse proxy/WAF có rule phù hợp nhưng không thay application policy.
- [ ] Tomcat backend không bị truy cập trực tiếp từ mạng không tin cậy.
- [ ] Security constraints bao phủ mọi URL/method nhạy cảm.
- [ ] Không có uncovered HTTP methods ngoài ý muốn.
- [ ] Hiểu đúng http-method-omission và auth-constraint rỗng.
- [ ] Không nhầm CORS với method firewall hoặc authorization.
- [ ] Unsupported method được xử lý theo API contract và có Allow header khi trả 405.
- [ ] DefaultServlet readonly=true, listings=false.
- [ ] Không đưa secret, backup, dump hoặc source archive vào public docBase.
- [ ] WEB-INF/META-INF không bị lộ theo đường HTTP trực tiếp.
- [ ] Không bật symlink access không kiểm soát.
- [ ] URL normalization/decoding nhất quán giữa proxy, Tomcat và ứng dụng.
- [ ] Manager, Host Manager, docs và examples đã được kiểm kê.
- [ ] GET/HEAD không gây thay đổi state trái semantics.
- [ ] Các method thay đổi dữ liệu có CSRF/authentication/authorization phù hợp.
- [ ] Có kiểm tra quyền trên object/tenant.
- [ ] Logging/monitoring không để lộ credentials và dữ liệu nhạy cảm.
- [ ] Có ma trận test method × path × role × proxy route.
- [ ] Có rollback khi method policy ảnh hưởng client hợp lệ.

## 21. Tổng kết

**Giới hạn phương thức HTTP và truy cập tài nguyên không mong muốn** là hai nhiệm vụ hardening bổ sung cho nhau. Method policy ngăn hành vi không được hỗ trợ; kiểm soát tài nguyên ngăn file nội bộ, cấu hình, backup và ứng dụng quản trị bị đưa ra qua HTTP.

Sáu nguyên tắc chính:

1. **Bảo vệ URL không đồng nghĩa giới hạn method.** Servlet security constraints áp dụng authentication/role; endpoint vẫn cần method allowlist.
2. **Một constraint không liệt kê http-method bảo vệ mọi method của URL đó.** Chỉ bảo vệ GET có thể để lộ các method khác nếu không có policy bổ sung.
3. **deny-uncovered-http-methods không phải method firewall chung.** Hiểu phạm vi security constraints và kiểm thử thực tế.
4. **Giữ TRACE tắt, DefaultServlet readonly=true và listings=false.** Không dùng static servlet làm endpoint upload tùy tiện.
5. **WEB-INF/META-INF được bảo vệ nhưng file nhạy cảm trong public webroot vẫn có thể bị tải.** Sửa artifact, vị trí lưu và quyền file.
6. **Proxy chỉ là một lớp bảo vệ.** Tomcat/backend, routing, normalization và quyền nghiệp vụ phải nhất quán.

Một Tomcat production được hardening tốt cần **từ chối đúng method, bảo vệ đúng tài nguyên, không làm lộ dữ liệu ngoài ý muốn và vẫn phục vụ đầy đủ request hợp lệ**. Kết quả đó phải được chứng minh bằng test, cấu hình rõ ràng và giám sát sau phát hành.

