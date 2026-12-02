# Listener theo dõi vòng đời ứng dụng, request và session

Trong ứng dụng web Java, nhiều sự kiện quan trọng xảy ra ngoài thời điểm servlet xử lý một request cụ thể: web application được khởi tạo hoặc dừng, request đi vào rồi rời khỏi phạm vi ứng dụng, session được tạo hoặc hết hạn, và thuộc tính trong context/request/session được thêm, thay thế hoặc xóa. Servlet API cung cấp các listener interface để ứng dụng nhận biết những sự kiện này và thực hiện công việc phù hợp.

Listener là một phần của vòng đời web application do servlet container quản lý. Trong Apache Tomcat, các listener được khai báo qua annotation hoặc deployment descriptor, được tạo và gọi tại những thời điểm do container quy định. Dùng listener đúng cách giúp quản lý tài nguyên, ghi nhận hoạt động, chuẩn bị trạng thái ứng dụng và dọn dẹp khi dừng. Dùng sai có thể khiến ứng dụng khởi động thất bại, tăng độ trễ request, rò rỉ thread hoặc làm session không an toàn khi chạy đồng thời.

Bài học thuộc chương Vòng đời Servlet của module RUNTIME_SERVLET_CONTAINER_TOMCAT. Nội dung tập trung vào listener theo dõi vòng đời ứng dụng, request và session; phân biệt các loại event, thời điểm callback, cách đăng ký, ví dụ triển khai và các giới hạn cần lưu ý trong production.

## 1. Listener là gì?

Listener là một đối tượng triển khai một hoặc nhiều interface sự kiện của Servlet API. Container gọi phương thức callback của listener khi sự kiện tương ứng xảy ra. Ứng dụng không tự gọi callback như một hàm tiện ích thông thường; Tomcat quản lý vòng đời listener và truyền event chứa đối tượng liên quan.

Các nhóm sự kiện chính:

- **Application lifecycle:** web application được khởi tạo hoặc sắp dừng.
- **Application attributes:** thuộc tính trong ServletContext được thêm, thay thế hoặc xóa.
- **Request lifecycle:** request đi vào hoặc rời khỏi phạm vi của web application.
- **Request attributes:** thuộc tính gắn với request thay đổi.
- **Session lifecycle:** HTTP session được tạo hoặc bị hủy.
- **Session attributes:** thuộc tính trong session thay đổi.
- **Session object binding/activation:** một object được gắn vào, tháo khỏi session hoặc session được passivate/activate trong môi trường hỗ trợ.
- **Session ID change:** định danh session được thay đổi.

Listener khác Filter và Servlet:

| Thành phần | Vai trò | Cách được gọi |
|---|---|---|
| Listener | Quan sát sự kiện vòng đời hoặc thay đổi trạng thái | Container gọi callback khi event phát sinh |
| Filter | Kiểm tra hoặc biến đổi request/response trong chuỗi xử lý | Container gọi quanh request theo URL/servlet mapping |
| Servlet | Xử lý endpoint và tạo response | Container gọi service/doGet/doPost theo request |

Ví dụ: Filter có thể kiểm tra quyền trước khi request đến servlet; ServletContextListener có thể khởi tạo một thành phần dùng chung khi ứng dụng được deploy; HttpSessionListener có thể ghi nhận khi một session được tạo hoặc bị hủy.

## 2. Bản đồ các listener trong Servlet API

Các interface thường gặp được tổng hợp dưới đây. Tên package thay đổi theo thế hệ API: Tomcat 9 sử dụng namespace javax.servlet; Tomcat 10 trở lên sử dụng jakarta.servlet.

| Listener interface | Phạm vi sự kiện | Callback tiêu biểu |
|---|---|---|
| ServletContextListener | Khởi tạo và hủy web application | contextInitialized, contextDestroyed |
| ServletContextAttributeListener | Thay đổi thuộc tính ServletContext | attributeAdded, attributeReplaced, attributeRemoved |
| ServletRequestListener | Request đi vào/rời phạm vi web application | requestInitialized, requestDestroyed |
| ServletRequestAttributeListener | Thay đổi thuộc tính request | attributeAdded, attributeReplaced, attributeRemoved |
| HttpSessionListener | Tạo và hủy HTTP session | sessionCreated, sessionDestroyed |
| HttpSessionAttributeListener | Thay đổi thuộc tính session | attributeAdded, attributeReplaced, attributeRemoved |
| HttpSessionIdListener | Session ID thay đổi | sessionIdChanged |
| HttpSessionBindingListener | Object được bind/unbind khỏi session | valueBound, valueUnbound |
| HttpSessionActivationListener | Session được passivate/activate | sessionWillPassivate, sessionDidActivate |

Ba nhóm đầu tiên trong tên gọi thông thường là application, request và session lifecycle. Các attribute listener bổ sung khả năng theo dõi trạng thái. Binding và activation listener là callback do chính object trong session triển khai, không đăng ký giống listener cấp ứng dụng.

## 3. ServletContextListener: vòng đời của web application

ServletContext đại diện môi trường chung của một web application trong một Context của Tomcat. Mỗi web application có ServletContext riêng. Listener triển khai ServletContextListener nhận hai callback:

- contextInitialized(ServletContextEvent): container gọi khi web application được khởi tạo.
- contextDestroyed(ServletContextEvent): container gọi khi web application sắp bị hủy, ví dụ undeploy hoặc Tomcat shutdown.

Luồng khái quát:

~~~mermaid
flowchart TD
    A[Tomcat deploy web application] --> B[Tạo ServletContext]
    B --> C[Khởi tạo ServletContextListener]
    C --> D[contextInitialized]
    D --> E[Khởi tạo filters và servlets]
    E --> F[Ứng dụng sẵn sàng nhận request]
    F --> G[Undeploy, reload hoặc shutdown]
    G --> H[Hủy filters và servlets]
    H --> I[contextDestroyed]
    I --> J[Giải phóng tài nguyên ứng dụng]
~~~

Sơ đồ biểu diễn thứ tự ở mức khái niệm. Chi tiết khởi tạo servlet có thể phụ thuộc load-on-startup, cấu hình và cơ chế lazy initialization; listener context được gọi trong quá trình khởi tạo Context trước khi ứng dụng hoàn tất startup.

### 3.1. Ví dụ ServletContextListener

~~~java
package com.example.web;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationLifecycleListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        String environment =
                context.getInitParameter("app.environment");

        context.log("Starting application; environment=" + environment);

        // Khởi tạo thành phần dùng chung có vòng đời thuộc web application.
        // Lưu đối tượng vào ServletContext nếu các thành phần khác cần dùng.
        context.setAttribute("applicationStarted", Boolean.TRUE);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        context.log("Stopping application");

        // Đóng executor, scheduler hoặc client do ứng dụng tự tạo.
        // Phải bảo đảm các tác vụ đang chạy được dừng có kiểm soát.
    }
}
~~~

Ví dụ minh họa cách nhận ServletContext và ghi log. Trong ứng dụng thật, chỉ tạo tài nguyên mà listener có quyền sở hữu; nếu một thư viện hoặc framework đã quản lý vòng đời resource, không tạo thêm một bản sao và không đóng tài nguyên do container quản lý.

### 3.2. Công việc phù hợp ở contextInitialized

Có thể dùng callback để:

- Đọc context initialization parameter.
- Tạo một registry hoặc object dùng chung thuộc vòng đời ứng dụng.
- Đăng ký thành phần quản lý nội bộ.
- Kiểm tra cấu hình bắt buộc trước khi nhận traffic.
- Khởi tạo một scheduler hoặc executor riêng nếu ứng dụng thực sự cần và có cơ chế shutdown.

Không nên biến contextInitialized thành nơi chạy migration dài, chờ vô hạn dịch vụ ngoài hoặc tải toàn bộ dữ liệu lớn nếu điều đó làm kéo dài thời gian deploy. Nếu khởi tạo bắt buộc thất bại, hãy báo lỗi rõ ràng để Context không được coi là sẵn sàng.

### 3.3. Công việc phù hợp ở contextDestroyed

Callback này phù hợp để giải phóng tài nguyên do web application tạo:

- Dừng scheduler và executor.
- Đóng HTTP client, connection hoặc file handle do ứng dụng sở hữu.
- Hủy subscription/listener đã đăng ký với hệ thống ngoài.
- Xóa hook hoặc callback toàn cục do ứng dụng đăng ký.
- Chờ các tác vụ nền kết thúc trong thời gian giới hạn.

Không nên chờ vô hạn trong contextDestroyed. Một shutdown hook hoặc undeploy có thời hạn; tác vụ nền bị treo có thể làm quá trình dừng kéo dài và giữ classloader cũ trong bộ nhớ.

## 4. ServletContextAttributeListener: theo dõi thuộc tính dùng chung

ServletContext có thể lưu thuộc tính để chia sẻ giữa servlet, filter và listener trong cùng một web application. ServletContextAttributeListener nhận thông báo khi thuộc tính được thêm, thay thế hoặc xóa:

- attributeAdded(ServletContextAttributeEvent)
- attributeReplaced(ServletContextAttributeEvent)
- attributeRemoved(ServletContextAttributeEvent)

Ví dụ:

~~~java
@WebListener
public class ContextAttributeAuditListener
        implements ServletContextAttributeListener {

    @Override
    public void attributeAdded(ServletContextAttributeEvent event) {
        event.getServletContext().log(
            "Context attribute added: " + event.getName()
        );
    }

    @Override
    public void attributeReplaced(ServletContextAttributeEvent event) {
        event.getServletContext().log(
            "Context attribute replaced: " + event.getName()
        );
    }

    @Override
    public void attributeRemoved(ServletContextAttributeEvent event) {
        event.getServletContext().log(
            "Context attribute removed: " + event.getName()
        );
    }
}
~~~

Khi một thuộc tính bị thay thế, event có thể cung cấp giá trị cũ thông qua getValue(); không giả định giá trị trong event là object mới vừa được gán. Hãy kiểm tra hợp đồng API của phiên bản Servlet đang sử dụng.

Attribute listener hữu ích để audit thay đổi trạng thái hoặc tích hợp một registry đơn giản. Không nên ghi giá trị thuộc tính tùy tiện vào log vì object có thể chứa thông tin cá nhân, token hoặc dữ liệu nhạy cảm. Nên ghi tên thuộc tính, loại sự kiện và metadata đã được cho phép.

ServletContext là phạm vi chia sẻ của một web application, không phải vùng chia sẻ an toàn giữa nhiều application hoặc nhiều JVM. Nếu cần chia sẻ trạng thái giữa nhiều Tomcat node, phải dùng hệ thống ngoài như database, cache hoặc message broker.

## 5. ServletRequestListener: vòng đời của request

ServletRequestListener nhận biết khi request đi vào và rời khỏi phạm vi của một web application:

- requestInitialized(ServletRequestEvent): request sắp đi vào phạm vi ứng dụng.
- requestDestroyed(ServletRequestEvent): request sắp rời khỏi phạm vi ứng dụng.

Request listener thường được dùng để:

- Tạo hoặc gắn correlation ID nếu hệ thống chưa có.
- Bắt đầu/đóng một context đo thời gian request.
- Thiết lập thông tin chẩn đoán theo request.
- Thu thập số liệu tổng quát về số request hoặc thời gian sống của request.

Ví dụ:

~~~java
@WebListener
public class RequestLifecycleListener
        implements ServletRequestListener {

    private static final String START_TIME =
            RequestLifecycleListener.class.getName() + ".start";

    @Override
    public void requestInitialized(ServletRequestEvent event) {
        long start = System.nanoTime();
        event.getServletRequest().setAttribute(START_TIME, start);
    }

    @Override
    public void requestDestroyed(ServletRequestEvent event) {
        Object value =
                event.getServletRequest().getAttribute(START_TIME);

        if (value instanceof Long start) {
            long elapsedNanos = System.nanoTime() - start;
            event.getServletContext().log(
                "Request scope duration ns=" + elapsedNanos
            );
        }
    }
}
~~~

Đoạn mã dùng Java 16+ cho pattern matching trong instanceof. Nếu ứng dụng chạy trên JDK thấp hơn, thay bằng phép kiểm tra và ép kiểu thông thường. Thời gian đo ở listener bao gồm toàn bộ thời gian request nằm trong phạm vi ứng dụng theo lifecycle callback; với asynchronous processing, cần hiểu các lần request đi vào/rời phạm vi và không diễn giải nó như CPU time của một thread.

### 5.1. Request listener không thay thế Filter

Request listener không có cơ chế chặn chain, không thể trả response hoặc quyết định bỏ qua servlet. Nếu cần xác thực, authorization, CORS, logging chi tiết theo request/response hoặc thay đổi header, Filter thường là công cụ phù hợp hơn.

Listener chỉ nhận thông báo về vòng đời. Nó không phải middleware bao quanh request như Filter.

### 5.2. Request scope và asynchronous processing

Với Servlet asynchronous processing, request có thể rời khỏi phạm vi xử lý ban đầu rồi quay lại phạm vi ứng dụng khi được dispatch. Vì vậy, không giả định mỗi HTTP request luôn tương ứng đúng một cặp requestInitialized/requestDestroyed trong mọi đường đi bất đồng bộ.

Nếu cần theo dõi chu kỳ async, hãy dùng thêm AsyncListener:

- onComplete: chu kỳ async hoàn tất.
- onTimeout: async timeout.
- onError: lỗi trong xử lý async.
- onStartAsync: request bắt đầu một chu kỳ async mới.

Request listener quan sát phạm vi request của web application; AsyncListener quan sát lifecycle riêng của AsyncContext. Hai loại listener bổ sung cho nhau.

## 6. ServletRequestAttributeListener: theo dõi thuộc tính request

ServletRequestAttributeListener có ba callback:

- attributeAdded(ServletRequestAttributeEvent)
- attributeReplaced(ServletRequestAttributeEvent)
- attributeRemoved(ServletRequestAttributeEvent)

Ví dụ:

~~~java
@WebListener
public class RequestAttributeAuditListener
        implements ServletRequestAttributeListener {

    @Override
    public void attributeAdded(ServletRequestAttributeEvent event) {
        event.getServletContext().log(
            "Request attribute added: " + event.getName()
        );
    }

    @Override
    public void attributeReplaced(ServletRequestAttributeEvent event) {
        event.getServletContext().log(
            "Request attribute replaced: " + event.getName()
        );
    }

    @Override
    public void attributeRemoved(ServletRequestAttributeEvent event) {
        event.getServletContext().log(
            "Request attribute removed: " + event.getName()
        );
    }
}
~~~

Listener này hữu ích khi cần quan sát framework hoặc thành phần khác thêm dữ liệu vào request scope. Tuy nhiên, nó có thể được gọi nhiều lần trong một request và tạo lượng log lớn. Tránh log mọi attribute ở production nếu không có mục tiêu chẩn đoán cụ thể.

## 7. HttpSessionListener: vòng đời của HTTP session

HttpSession đại diện trạng thái phiên làm việc của một client trong ứng dụng. Session thường được tạo khi ứng dụng gọi request.getSession() hoặc request.getSession(true) và container chưa có session hợp lệ. Gọi request.getSession(false) chỉ truy xuất session hiện có và không yêu cầu tạo mới.

HttpSessionListener có hai callback:

- sessionCreated(HttpSessionEvent): một session mới được tạo.
- sessionDestroyed(HttpSessionEvent): session bị hủy, ví dụ do invalidate hoặc timeout.

Ví dụ:

~~~java
@WebListener
public class SessionLifecycleListener
        implements HttpSessionListener {

    @Override
    public void sessionCreated(HttpSessionEvent event) {
        HttpSession session = event.getSession();
        session.getServletContext().log(
            "Session created; id=" + session.getId()
        );
    }

    @Override
    public void sessionDestroyed(HttpSessionEvent event) {
        HttpSession session = event.getSession();
        session.getServletContext().log(
            "Session destroyed"
        );
    }
}
~~~

Trong production, cân nhắc không ghi session ID đầy đủ vì đây là credential dạng bearer trong nhiều hệ thống. Nếu cần đối chiếu log, dùng mã đã che hoặc hash theo chính sách bảo mật.

### 7.1. Session được tạo khi nào?

Một số thao tác có thể tạo session ngoài dự kiến:

- Gọi request.getSession() trong servlet hoặc filter.
- Framework tự tạo session khi lưu security context hoặc flash attribute.
- Trang JSP có thể tạo session theo cấu hình mặc định.
- Thành phần analytics hoặc tiện ích gọi getSession() chỉ để đọc trạng thái.

Nếu chỉ muốn kiểm tra session hiện có, dùng getSession(false). Điều này tránh tạo session cho request tĩnh hoặc endpoint không cần state, giảm cookie và dữ liệu session không cần thiết.

### 7.2. Session bị hủy khi nào?

Session có thể bị hủy khi:

- Ứng dụng gọi HttpSession.invalidate().
- Session hết thời gian không hoạt động theo cấu hình.
- Web application bị undeploy/reload hoặc container shutdown theo chính sách quản lý session.
- Cơ chế session manager hoặc môi trường phân tán loại bỏ session.

Không giả định sessionDestroyed luôn xảy ra ngay khi người dùng đóng browser. Browser đóng không tự động gửi lệnh invalidate; session thường tồn tại cho đến khi timeout hoặc bị hủy theo một cơ chế khác.

### 7.3. Cấu hình session timeout

Có thể cấu hình timeout trong WEB-INF/web.xml theo phút:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
~~~

Giá trị 30 nghĩa là 30 phút không hoạt động theo quy tắc quản lý session của container. Giá trị 0 hoặc âm có ngữ nghĩa đặc biệt theo đặc tả; hãy kiểm tra phiên bản Servlet và cấu hình Tomcat trước khi dùng. Không dùng timeout rất dài nếu ứng dụng không có chính sách dọn dẹp dữ liệu session và quản lý rủi ro phù hợp.

## 8. HttpSessionAttributeListener: theo dõi trạng thái trong session

Listener này nhận ba callback:

- attributeAdded(HttpSessionBindingEvent)
- attributeReplaced(HttpSessionBindingEvent)
- attributeRemoved(HttpSessionBindingEvent)

Ví dụ:

~~~java
@WebListener
public class SessionAttributeAuditListener
        implements HttpSessionAttributeListener {

    @Override
    public void attributeAdded(HttpSessionBindingEvent event) {
        event.getSession().getServletContext().log(
            "Session attribute added: " + event.getName()
        );
    }

    @Override
    public void attributeReplaced(HttpSessionBindingEvent event) {
        event.getSession().getServletContext().log(
            "Session attribute replaced: " + event.getName()
        );
    }

    @Override
    public void attributeRemoved(HttpSessionBindingEvent event) {
        event.getSession().getServletContext().log(
            "Session attribute removed: " + event.getName()
        );
    }
}
~~~

Khi một attribute được thay thế, event của attributeReplaced có thể cho phép truy cập giá trị cũ. Không log nội dung object session một cách mặc định; session thường chứa thông tin xác thực, thông tin người dùng hoặc dữ liệu nghiệp vụ riêng tư.

### 8.1. Session attribute không tự an toàn khi truy cập đồng thời

Nhiều request của cùng một client có thể chạy đồng thời và cùng đọc/ghi một session. Ví dụ, người dùng mở nhiều tab hoặc browser gửi song song nhiều request. Listener nhận thông báo attribute không làm cho object được lưu trong session trở nên thread-safe.

Hãy dùng object immutable khi phù hợp, đồng bộ cập nhật trạng thái phức tạp hoặc thiết kế thao tác có tính nguyên tử. Tránh đặt một HashMap mutable dùng chung vào session rồi giả định chỉ một request truy cập nó tại một thời điểm.

## 9. HttpSessionBindingListener: object tự nhận biết khi được gắn vào session

HttpSessionBindingListener khác HttpSessionAttributeListener. Nó được triển khai bởi chính object được lưu trong session. Khi object được bind vào hoặc unbind khỏi session, container gọi:

- valueBound(HttpSessionBindingEvent)
- valueUnbound(HttpSessionBindingEvent)

Ví dụ:

~~~java
import jakarta.servlet.http.HttpSessionBindingEvent;
import jakarta.servlet.http.HttpSessionBindingListener;

public class SessionResource
        implements HttpSessionBindingListener {

    @Override
    public void valueBound(HttpSessionBindingEvent event) {
        // Object vừa được gắn vào session.
    }

    @Override
    public void valueUnbound(HttpSessionBindingEvent event) {
        // Object bị tháo khỏi session hoặc session bị hủy.
        // Chỉ giải phóng tài nguyên nếu object thực sự sở hữu nó.
    }
}
~~~

Ví dụ sử dụng:

~~~java
request.getSession().setAttribute(
    "sessionResource",
    new SessionResource()
);
~~~

Binding callback hữu ích khi một object cần phản ứng với việc được đưa vào hoặc lấy ra khỏi session. Tuy nhiên, không nên dùng session binding để quản lý một connection database độc quyền cho mỗi người dùng. Session có thể bị serialize, replicate, timeout hoặc tồn tại lâu hơn dự kiến; tài nguyên mạng nên được quản lý bởi pool hoặc service chuyên dụng.

## 10. HttpSessionActivationListener: passivation và activation

Trong một số cấu hình session manager, container có thể passivate session (ghi trạng thái ra lưu trữ) rồi activate session (khôi phục trạng thái). HttpSessionActivationListener cho phép object trong session nhận callback:

- sessionWillPassivate(HttpSessionEvent): trước khi session được passivate.
- sessionDidActivate(HttpSessionEvent): sau khi session được activate.

Ví dụ:

~~~java
import jakarta.servlet.http.HttpSessionActivationListener;
import jakarta.servlet.http.HttpSessionEvent;

public class UserSessionState
        implements HttpSessionActivationListener,
                   java.io.Serializable {

    @Override
    public void sessionWillPassivate(HttpSessionEvent event) {
        // Chuẩn bị trạng thái để serialize/passivate.
    }

    @Override
    public void sessionDidActivate(HttpSessionEvent event) {
        // Khôi phục trạng thái phụ trợ sau activation.
    }
}
~~~

Nếu ứng dụng dùng session replication hoặc persistent session manager, object trong session cần đáp ứng yêu cầu serialization của cơ chế đó. Không lưu trực tiếp thread, socket, JDBC connection, file handle hoặc object phụ thuộc classloader không thể serialize ổn định vào session.

Activation listener không phải callback được gọi trong mọi lần request. Nó chỉ liên quan tới cơ chế passivation/activation mà session manager sử dụng. Hãy kiểm tra loại Manager và cách triển khai cụ thể của Tomcat.

## 11. HttpSessionIdListener: theo dõi thay đổi session ID

Servlet API cung cấp HttpSessionIdListener với callback sessionIdChanged(HttpSessionEvent event, String oldSessionId). Callback được gọi khi session ID thay đổi, ví dụ sau thao tác đổi ID để giảm nguy cơ session fixation.

Ví dụ:

~~~java
@WebListener
public class SessionIdAuditListener
        implements HttpSessionIdListener {

    @Override
    public void sessionIdChanged(
            HttpSessionEvent event,
            String oldSessionId) {

        event.getSession().getServletContext().log(
            "Session identifier rotated"
        );
    }
}
~~~

Không ghi oldSessionId hoặc ID mới đầy đủ vào log production. Nếu cần audit, ghi sự kiện đổi ID, timestamp, request/correlation ID và mã tham chiếu đã che.

Đổi session ID không nhất thiết tạo một session mới. Nó thay đổi định danh của session hiện có. Vì vậy, không đồng nhất callback sessionIdChanged với sessionCreated hoặc sessionDestroyed.

## 12. Đăng ký listener trong ứng dụng

Có hai cách phổ biến để khai báo listener: annotation @WebListener hoặc phần tử listener trong WEB-INF/web.xml.

### 12.1. Dùng @WebListener

~~~java
import jakarta.servlet.annotation.WebListener;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.ServletContextEvent;

@WebListener
public class StartupListener implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        event.getServletContext().log("Application initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().log("Application destroyed");
    }
}
~~~

Class được phát hiện khi Tomcat xử lý annotation của web application. Annotation phù hợp khi ứng dụng muốn listener tự mô tả ngay trong mã nguồn.

### 12.2. Khai báo trong WEB-INF/web.xml

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">

    <listener>
        <listener-class>
            com.example.web.StartupListener
        </listener-class>
    </listener>

</web-app>
~~~

Khai báo trong deployment descriptor phù hợp khi cần quản lý cấu hình tập trung trong artifact hoặc cần kiểm soát thứ tự listener theo thứ tự khai báo trong descriptor.

### 12.3. Không đăng ký cùng một listener hai lần

Nếu cùng class vừa có @WebListener vừa được khai báo trong web.xml, ứng dụng có thể tạo đăng ký trùng tùy cách cấu hình và quy tắc xử lý metadata. Tránh khai báo trùng nếu không có chủ đích rõ ràng. Khi listener chạy hai lần, các tác vụ khởi tạo có thể bị lặp, tạo hai scheduler, hai subscription hoặc hai registry.

Nếu web.xml đặt metadata-complete="true", việc quét annotation của web application bị giới hạn theo quy tắc đặc tả; listener chỉ được khai báo bằng annotation có thể không được phát hiện như mong đợi. Khi dùng metadata-complete, hãy khai báo đầy đủ các thành phần cần thiết trong deployment descriptor và kiểm thử quá trình deploy.

## 13. Thứ tự callback và phụ thuộc giữa listener

Thứ tự callback có ý nghĩa khi một listener tạo tài nguyên mà listener khác cần sử dụng.

Các nguyên tắc cần nhớ:

- Listener được khai báo trong web.xml được khởi tạo theo thứ tự xuất hiện trong descriptor.
- Với listener context, contextInitialized được gọi trong quá trình khởi tạo web application; contextDestroyed được gọi khi ứng dụng dừng.
- Khi container gọi contextDestroyed, ứng dụng nên dọn dẹp theo thứ tự ngược với phụ thuộc khởi tạo của chính nó.
- Không dựa vào thứ tự ngẫu nhiên giữa các class được phát hiện qua annotation nếu ứng dụng có phụ thuộc khởi tạo chặt chẽ.
- Nếu cần thứ tự rõ ràng, khai báo listener trong web.xml và mô hình hóa dependency một cách tường minh.

Ví dụ: Listener A tạo một client dùng chung, Listener B dùng client đó để đăng ký subscription. Khi dừng, cần hủy subscription trước rồi mới đóng client. Nếu không kiểm soát thứ tự, B có thể gọi vào client đã bị đóng.

Không nên dùng thứ tự listener như một cơ chế dependency injection tổng quát. Nếu nhiều thành phần phụ thuộc nhau phức tạp, dùng cơ chế lifecycle của framework hoặc một đối tượng quản lý ứng dụng duy nhất thường dễ kiểm soát hơn.

## 14. Listener có thể được gọi đồng thời

Listener không mặc nhiên là nơi chỉ có một thread truy cập. Sau khi web application đã khởi tạo, nhiều request có thể cùng lúc kích hoạt:

- ServletRequestListener.
- ServletRequestAttributeListener.
- HttpSessionListener cho các session khác nhau.
- HttpSessionAttributeListener khi request song song thay đổi session.
- ServletContextAttributeListener nếu nhiều thread cùng thay đổi context attribute.

Do đó:

- Không dùng field mutable trong listener để giữ dữ liệu request/session mà không đồng bộ.
- Dùng counter thread-safe như LongAdder hoặc AtomicLong nếu cần đếm sự kiện.
- Tránh thực hiện I/O chậm trong callback request.
- Không giữ ServletRequest hoặc HttpSession trong một collection toàn cục lâu dài.
- Không giả định callback của session chỉ được gọi một lần hoặc theo đúng thứ tự request người dùng gửi.

Ví dụ bộ đếm request:

~~~java
@WebListener
public class RequestCounterListener
        implements ServletRequestListener {

    private final java.util.concurrent.atomic.LongAdder count =
            new java.util.concurrent.atomic.LongAdder();

    @Override
    public void requestInitialized(ServletRequestEvent event) {
        count.increment();
    }

    public long getCount() {
        return count.sum();
    }
}
~~~

Đây là bộ đếm trong một JVM và vòng đời web application. Nếu chạy nhiều Tomcat node, mỗi node có một giá trị riêng. Muốn tổng hợp toàn cụm, cần metrics backend hoặc hệ thống quan sát tập trung.

## 15. Listener không phải nơi thực hiện công việc nền vô hạn

Một số sai lầm thường gặp:

- Khởi chạy thread thủ công trong contextInitialized rồi quên dừng ở contextDestroyed.
- Gọi dịch vụ ngoài không timeout trong requestInitialized.
- Chạy truy vấn database nặng cho mọi sessionCreated.
- Giữ reference đến class của web application trong thread static hoặc ThreadLocal của thư viện dùng chung.
- Ghi log toàn bộ session attribute, request parameter hoặc context attribute.

Những hành vi này có thể làm chậm deploy, tăng latency, rò rỉ bộ nhớ và ngăn classloader cũ được thu hồi sau reload.

Nếu cần scheduler hoặc executor, tạo và quản lý nó theo vòng đời web application, đặt timeout cho tác vụ I/O và shutdown có kiểm soát. Không dùng common pool hoặc static executor toàn JVM nếu không hiểu rõ vòng đời và phạm vi sở hữu.

## 16. Kiểm thử listener trong Tomcat

Một bài kiểm thử nên xác minh cả callback được gọi và tài nguyên được giải phóng:

1. Deploy WAR và xác nhận contextInitialized được gọi đúng một lần cho Context.
2. Gửi request và xác nhận requestInitialized/requestDestroyed được ghi nhận.
3. Thêm, thay thế và xóa request/context/session attribute để kiểm tra callback tương ứng.
4. Gọi getSession() và xác nhận sessionCreated; gọi invalidate() và xác nhận sessionDestroyed.
5. Thay đổi session ID bằng cơ chế ứng dụng hỗ trợ và kiểm tra sessionIdChanged.
6. Nếu có passivation/activation, kiểm thử với đúng session manager và cấu hình serialization.
7. Undeploy hoặc reload ứng dụng, xác nhận contextDestroyed và tài nguyên do ứng dụng sở hữu được đóng.
8. Gửi nhiều request đồng thời để phát hiện race condition trong listener và session attribute.
9. Kiểm tra listener không tạo log nhạy cảm hoặc làm tăng latency bất thường.

Trong Tomcat, log ứng dụng thường được ghi vào log của Catalina/Host hoặc logger được cấu hình trong ứng dụng. Dùng timestamp và context path để phân biệt callback của nhiều web application cùng chạy trên một instance.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| contextInitialized không được gọi | Listener chưa được đăng ký, annotation không được scan hoặc class không nằm trong WAR | Kiểm tra @WebListener, web.xml, metadata-complete và log deploy |
| Listener chạy hai lần | Khai báo trùng annotation và web.xml hoặc Context bị deploy/reload nhiều lần | Kiểm tra đăng ký, log startup và vòng đời reload |
| Tomcat process còn nhưng một Context không start | Exception trong contextInitialized hoặc dependency khởi tạo | Đọc log Context và stack trace đầu tiên |
| contextDestroyed không đóng hết thread | Ứng dụng không giữ handle executor hoặc shutdown không hoàn tất | Kiểm tra thread dump, vòng đời executor và timeout |
| sessionCreated tăng bất thường | Code gọi getSession() ở request không cần session | Tìm nơi tạo session; dùng getSession(false) khi chỉ đọc |
| sessionDestroyed không xảy ra khi đóng browser | Browser không gửi invalidate; session chờ timeout | Kiểm tra session timeout và cơ chế invalidate thực tế |
| Attribute listener tạo quá nhiều log | Listener ghi mọi thay đổi ở tải cao | Lọc theo tên attribute, sampling và giảm nội dung log |
| Session data bị race | Nhiều request cùng sửa object mutable trong session | Rà soát đồng bộ, immutable object và thao tác nguyên tử |
| Activation/passivation lỗi | Object trong session không serialize hoặc phụ thuộc tài nguyên không thể phục hồi | Kiểm tra object graph và session manager |
| Classloader cũ không được thu hồi | Thread, ThreadLocal hoặc callback giữ class của ứng dụng | Kiểm tra thread dump, cleanup và thư viện dùng chung |

Khi listener làm Context startup thất bại, hãy đọc exception trong log và xác định callback nào ném lỗi. Nếu lỗi nằm trong contextInitialized, kiểm tra cấu hình và dependency bắt buộc. Nếu lỗi xuất hiện trong request listener, xem xét tác động lên request và tránh đưa công việc nặng vào callback.

## 18. Ví dụ tổng hợp: quản lý một tài nguyên dùng chung

Giả sử web application cần một HTTP client dùng chung để gọi dịch vụ nội bộ. Có thể quản lý vòng đời client ở context listener:

~~~java
@WebListener
public class ClientLifecycleListener
        implements ServletContextListener {

    private static final String CLIENT_KEY =
            ClientLifecycleListener.class.getName() + ".client";

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        InternalApiClient client = InternalApiClient.create(
            context.getInitParameter("internal.api.base-url")
        );

        context.setAttribute(CLIENT_KEY, client);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        Object value = context.getAttribute(CLIENT_KEY);

        if (value instanceof InternalApiClient client) {
            client.close();
            context.removeAttribute(CLIENT_KEY);
        }
    }
}
~~~

Đây là ví dụ minh họa; InternalApiClient là lớp giả định của ứng dụng. Cần cấu hình connect/read timeout, giới hạn connection pool và hành vi shutdown. Nếu khởi tạo client thất bại, hãy xử lý như lỗi startup có chủ đích thay vì nuốt exception rồi để request đầu tiên thất bại khó chẩn đoán.

Một servlet có thể lấy client từ ServletContext:

~~~java
InternalApiClient client = (InternalApiClient)
        getServletContext().getAttribute(
            ClientLifecycleListener.class.getName() + ".client"
        );
~~~

Nếu client được quản lý bởi Spring hoặc một framework khác, hãy để framework quản lý bean lifecycle thay vì tạo một bản client thứ hai trong listener. Mỗi tài nguyên nên có một chủ sở hữu rõ ràng.

## 19. Checklist production

Trước khi đưa listener vào production, hãy xác nhận:

- [ ] Đã chọn đúng listener interface cho application, request, session hoặc attribute event.
- [ ] Listener được đăng ký đúng một lần qua @WebListener hoặc web.xml.
- [ ] Đã kiểm tra metadata-complete và annotation scanning nếu dùng web.xml.
- [ ] Thứ tự listener được khai báo rõ nếu có phụ thuộc khởi tạo.
- [ ] contextInitialized chỉ làm công việc khởi tạo cần thiết và có timeout cho I/O.
- [ ] contextDestroyed dừng executor, scheduler, client và subscription do ứng dụng sở hữu.
- [ ] Request/session/context attribute listener không log dữ liệu nhạy cảm.
- [ ] Listener an toàn khi nhiều request hoặc session callback chạy đồng thời.
- [ ] Dùng getSession(false) khi không muốn tạo session mới.
- [ ] Session timeout, invalidate và session ID rotation có chính sách rõ ràng.
- [ ] Object trong session đáp ứng yêu cầu serialization nếu dùng replication/passivation.
- [ ] AsyncListener được dùng khi cần theo dõi chu kỳ AsyncContext.
- [ ] Đã kiểm thử deploy, reload, undeploy, shutdown và request đồng thời.
- [ ] Không còn thread hoặc callback giữ classloader của ứng dụng sau khi undeploy.

## 20. Tài liệu tham khảo chính thức

- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): quy tắc listener, event, session và lifecycle của web application.
- [Jakarta Servlet 6.0 API - ServletContextListener](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletcontextlistener): callback khởi tạo và hủy ServletContext.
- [Jakarta Servlet 6.0 API - ServletRequestListener](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/servletrequestlistener): callback khi request đi vào và rời phạm vi ứng dụng.
- [Jakarta Servlet 6.0 API - HttpSessionListener](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpsessionlistener): callback tạo và hủy session.
- [Apache Tomcat 10.1 - Application Developer's Guide](https://tomcat.apache.org/tomcat-10.1-doc/appdev/index.html): cấu trúc web application, deployment và vận hành ứng dụng trong Tomcat.

Các ví dụ Java dùng namespace jakarta.servlet và hướng tới Tomcat 10.1/Servlet 6.0. Nếu ứng dụng chạy Tomcat 9, thay package jakarta.servlet bằng javax.servlet và kiểm tra API tương ứng. Tomcat 10 trở lên dùng namespace jakarta.servlet; không trộn hai namespace trong cùng một ứng dụng.

Listener giúp ứng dụng phản ứng đúng thời điểm với vòng đời Context, request và session. Hãy chọn listener theo đúng phạm vi sự kiện, giữ callback ngắn và an toàn khi chạy đồng thời, đồng thời giải phóng mọi tài nguyên do ứng dụng sở hữu khi Context dừng. Khi triển khai trên Tomcat, việc kiểm tra thứ tự đăng ký, annotation scanning, session lifecycle và cleanup sau reload giúp tránh lỗi startup, session bất thường và rò rỉ classloader trong production.
