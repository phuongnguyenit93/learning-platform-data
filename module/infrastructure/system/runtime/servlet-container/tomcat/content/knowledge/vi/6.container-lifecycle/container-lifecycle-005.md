# Thứ tự khởi tạo ứng dụng và tài nguyên

Khi Apache Tomcat khởi động, nó không mở cổng HTTP rồi lập tức chạy mọi Servlet cùng lúc. Tomcat khởi tạo cấu trúc Server, Service, Engine, Host và Context; chuẩn bị tài nguyên, classloader và naming environment; sau đó Servlet container xây dựng cấu hình web, gọi các thành phần khởi tạo ứng dụng và cuối cùng mới phục vụ request.

Thứ tự này quyết định một ứng dụng có thể sử dụng DataSource, JNDI, cấu hình, listener hoặc thành phần framework ở thời điểm nào. Nếu một Servlet cần bean do Spring tạo, một listener cần tra cứu JNDI, hoặc một tài nguyên cần đóng khi undeploy, việc hiểu vòng đời giúp tránh phụ thuộc khởi tạo ngầm và lỗi chỉ xuất hiện khi có request đầu tiên.

## 1. Hai tầng vòng đời cần phân biệt

Tomcat có vòng đời container riêng và vòng đời web application theo Servlet specification. Chúng liên kết với nhau nhưng không phải cùng một cơ chế.

| Tầng | Thành phần tiêu biểu | Trách nhiệm |
|---|---|---|
| Tomcat container | Server, Service, Engine, Host, Context, Connector | Khởi động server, tổ chức Host/ứng dụng, mở điểm tiếp nhận kết nối và quản lý tài nguyên container |
| Web application | ServletContext, ServletContextListener, Filter, Servlet, Session | Khởi tạo thành phần ứng dụng, xử lý request, quản lý session và dọn dẹp khi undeploy |
| Tích hợp ứng dụng | JNDI Resource, DataSource, Spring ApplicationContext, JDBC driver | Cung cấp dependency và tài nguyên mà ứng dụng sử dụng |

Tomcat dùng hệ thống Lifecycle nội bộ cho các thành phần container. Một thành phần có thể đi qua các trạng thái như NEW, INITIALIZING, INITIALIZED, STARTING, STARTED, STOPPING, STOPPED và DESTROYED. Trạng thái FAILED có thể xuất hiện khi một bước khởi tạo hoặc khởi động gặp lỗi. Đây là trạng thái của thành phần Tomcat, không phải tên callback trong Servlet API.

Ở tầng ứng dụng, các callback như ServletContextListener.contextInitialized, Servlet.init và Filter.init thuộc vòng đời Servlet. Không nên nhầm một Tomcat LifecycleListener với ServletContextListener: loại đầu theo dõi sự kiện vòng đời container, loại sau được gọi trong vòng đời một web application.

## 2. Thứ tự khởi động ở cấp Tomcat

Sơ đồ sau thể hiện thứ tự khái quát:

~~~mermaid
flowchart TD
    S[Server] --> SV[Service]
    SV --> E[Engine]
    E --> H[Host]
    H --> C[Context / Web application]
    SV --> X[Executor]
    SV --> K[Connector]
    C --> R[Application ready]
    R --> K
    K --> L[Accept client connections]
~~~

Các bước chính:

1. **Server** đọc cấu hình cấp server và khởi tạo các Service.
2. **Service** quản lý Engine, Connector và Executor được cấu hình cho Service đó.
3. **Engine** khởi động pipeline định tuyến ở cấp container và các Host con.
4. **Host** chuẩn bị cấu hình virtual host và triển khai các Context thuộc Host.
5. **Context** khởi tạo web application, tài nguyên, classloader, naming environment và các thành phần Servlet.
6. **Connector** mở điểm tiếp nhận mạng để nhận kết nối theo cấu hình.

Đây là mô hình để hiểu quan hệ phụ thuộc. Chi tiết thứ tự gọi init/start của Executor, MapperListener, Engine và Connector có thể khác theo phiên bản và cấu hình. Điểm vận hành quan trọng là container hierarchy và ứng dụng phải được chuẩn bị trước khi Connector bắt đầu nhận lưu lượng phục vụ.

Một Service có thể có nhiều Connector cùng trỏ tới một Engine. Các Connector có thể phục vụ HTTP, HTTPS hoặc giao thức được cấu hình. Nhiều Host nằm dưới một Engine và mỗi Host có thể triển khai nhiều Context.

## 3. Các giai đoạn khởi tạo một Context

Một Context đại diện cho một web application. Khi deploy hoặc khởi động lại ứng dụng, Tomcat thực hiện nhiều giai đoạn để tạo môi trường chạy.

~~~mermaid
flowchart TD
    A[Deploy WAR hoặc application directory] --> B[Create Context]
    B --> C[Prepare WebResourceRoot]
    C --> D[Create and start WebappLoader]
    D --> E[Prepare naming resources]
    E --> F[Read web.xml and web fragments]
    F --> G[Scan annotations and discover initializers]
    G --> H[ServletContainerInitializer callbacks]
    H --> I[Register and initialize application listeners]
    I --> J[Initialize filters and eager servlets]
    J --> K[Context STARTED]
    K --> L[Connector can route requests]
~~~

Trình tự trong sơ đồ là thứ tự khái quát theo các nhóm công việc; một số bước nội bộ có thể xen kẽ hoặc được thực hiện bởi listener cấu hình của Tomcat. Cấu hình cụ thể, phiên bản Tomcat và Servlet API quyết định chi tiết triển khai.

### 3.1. Tạo Context và chuẩn bị tài nguyên ứng dụng

Tomcat xác định ứng dụng từ WAR hoặc thư mục triển khai, tạo Context và chuẩn bị WebResourceRoot để truy cập nội dung ứng dụng. Các tài nguyên có thể đến từ thư mục ứng dụng, WAR hoặc các resource set được cấu hình.

Tomcat kiểm tra vị trí ứng dụng, quyền truy cập và cấu hình Context. Nếu docBase không tồn tại, archive không đọc được hoặc cấu hình sai, Context có thể không khởi động.

### 3.2. Tạo classloader cho ứng dụng

Tomcat khởi tạo WebappLoader và classloader của ứng dụng. Classloader này giúp cô lập phần lớn class và thư viện của từng web application, đồng thời cho phép ứng dụng nhìn thấy các API và thư viện do container cung cấp theo quy tắc delegation của Tomcat.

Classloader phải sẵn sàng trước khi container nạp các class listener, filter, servlet và framework. Vì vậy, lỗi thiếu class hoặc xung đột dependency thường xuất hiện trong giai đoạn deploy hoặc khởi tạo component, trước khi request nghiệp vụ được xử lý.

### 3.3. Chuẩn bị naming environment và tài nguyên Context

Tomcat tạo naming context của ứng dụng và chuẩn bị các khai báo tài nguyên thuộc Context, ví dụ Environment Entry, Resource và ResourceLink. JNDI lookup từ ứng dụng thường dùng tên trong phạm vi java:comp/env.

Việc resource được khai báo và bind vào naming context không nhất thiết đồng nghĩa tất cả tài nguyên bên dưới đã được mở kết nối vật lý. Ví dụ, DataSource có thể tạo pool object khi Context khởi động nhưng chỉ mở các kết nối database khi có request mượn connection, tùy pool factory và cấu hình initialSize.

### 3.4. Đọc deployment descriptor và phát hiện component

Servlet container đọc WEB-INF/web.xml, web-fragment.xml trong các thư viện và metadata annotation theo quy tắc Servlet. Từ các nguồn này, container xác định servlet, filter, listener, mapping, context parameter và các thiết lập khác.

Thuộc tính metadata-complete, absolute-ordering và thứ tự web fragment có thể ảnh hưởng việc quét annotation hoặc sử dụng fragment. Khi ứng dụng không phát hiện listener hay filter như mong đợi, cần kiểm tra descriptor, fragment ordering và cấu hình scanning thay vì chỉ xem class có tồn tại trong WAR hay không.

## 4. ServletContainerInitializer và thứ tự listener

### 4.1. ServletContainerInitializer chạy trước listener của ứng dụng

ServletContainerInitializer (SCI) là extension point của Servlet 3.0 trở lên. Container phát hiện SCI thông qua cơ chế service provider trong thư viện và gọi phương thức onStartup trước khi các ServletContextListener của ứng dụng được gọi.

SCI thường được framework sử dụng để tìm class theo @HandlesTypes và đăng ký Servlet, Filter hoặc Listener theo chương trình thông qua ServletContext. Các đăng ký động này phải hoàn tất trong giai đoạn khởi tạo cho phép của ServletContext; không thể tùy ý thêm component sau khi ứng dụng đã hoàn tất startup.

Ví dụ khung SCI:

~~~java
import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import java.util.Set;

public class ExampleInitializer implements ServletContainerInitializer {
    @Override
    public void onStartup(Set<Class<?>> classes, ServletContext context)
            throws ServletException {
        context.setInitParameter("feature.source", "initializer");
    }
}
~~~

Để container phát hiện class này, thư viện thường cung cấp file service provider tại META-INF/services/jakarta.servlet.ServletContainerInitializer với tên class triển khai. Với ứng dụng nhắm Servlet API cũ, package và tên service provider tương ứng sẽ khác.

### 4.2. ServletContextListener

ServletContextListener nhận callback khi web application bắt đầu và kết thúc:

- contextInitialized được gọi khi ServletContext đã được tạo và cấu hình ứng dụng đang hoàn tất.
- contextDestroyed được gọi khi ứng dụng sắp bị dừng; các Servlet và Filter đã được destroy trước callback này theo vòng đời Servlet.

Listener phù hợp để khởi tạo tài nguyên thuộc phạm vi ứng dụng, đăng ký context attribute, kiểm tra cấu hình hoặc khởi tạo framework. Với tài nguyên do Tomcat quản lý như JNDI DataSource, ứng dụng nên tra cứu và sử dụng theo hợp đồng container cung cấp, không tự tạo một pool thứ hai nếu không có yêu cầu.

Ví dụ:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class ApplicationStartupListener implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        String mode = event.getServletContext()
                .getInitParameter("app.mode");
        event.getServletContext().log("Application starting; mode=" + mode);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().log("Application stopping");
    }
}
~~~

Listener khai báo trong web.xml được gọi theo thứ tự khai báo có hiệu lực. Khi ứng dụng dừng, các ServletContextListener được gọi theo thứ tự ngược lại. Với listener đến từ web fragment, thứ tự fragment và quy tắc Servlet specification cũng ảnh hưởng thứ tự hiệu lực.

Không nên dựa vào thứ tự ngẫu nhiên của annotation hoặc classpath scanning để thiết lập dependency giữa hai listener. Nếu listener B cần kết quả do listener A tạo ra, hãy khai báo thứ tự tường minh trong descriptor hoặc dùng một cơ chế khởi tạo tập trung.

### 4.3. Các loại listener khác

Servlet API còn có listener cho request, session và attribute:

| Listener | Sự kiện |
|---|---|
| ServletContextListener | Context được khởi tạo hoặc hủy |
| ServletContextAttributeListener | Attribute của ServletContext được thêm, thay đổi hoặc xóa |
| ServletRequestListener | Request bắt đầu hoặc kết thúc vòng đời |
| ServletRequestAttributeListener | Attribute của request thay đổi |
| HttpSessionListener | Session được tạo hoặc hủy |
| HttpSessionAttributeListener | Attribute của session thay đổi |
| HttpSessionActivationListener | Session được activate/passivate khi cơ chế phân tán hoặc lưu trữ kích hoạt |
| HttpSessionBindingListener | Object được bind/unbind khỏi session |

Các listener này có thời điểm gọi khác nhau. Không dùng HttpSessionListener để khởi tạo tài nguyên dùng chung toàn ứng dụng; callback này chỉ xảy ra khi session được tạo hoặc hủy.

## 5. Thứ tự khởi tạo Filter và Servlet

### 5.1. Filter

Filter là thành phần xử lý request/response trước hoặc sau Servlet. Container phải gọi Filter.init trước lần gọi doFilter đầu tiên. Thứ tự khai báo filter mapping trong deployment descriptor quyết định thứ tự Filter trong chuỗi xử lý request; khi response quay ngược qua chuỗi, thứ tự thực thi là ngược lại.

Không nên dựa vào việc Filter được khởi tạo trước hay sau một Servlet cụ thể để chia sẻ trạng thái. Nếu Filter cần dependency, hãy cung cấp qua DI, JNDI hoặc cơ chế khởi tạo được quản lý rõ ràng.

### 5.2. Servlet load-on-startup

Servlet có thể được khởi tạo sớm khi Context khởi động hoặc khởi tạo lười khi request đầu tiên tới servlet.

Ví dụ:

~~~xml
<servlet>
    <servlet-name>cacheWarmupServlet</servlet-name>
    <servlet-class>com.example.CacheWarmupServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
~~~

Quy tắc tổng quát:

- Giá trị load-on-startup không âm yêu cầu container khởi tạo Servlet trong giai đoạn startup.
- Giá trị nhỏ hơn được khởi tạo trước giá trị lớn hơn.
- Nếu hai Servlet có cùng giá trị, thứ tự khởi tạo giữa chúng không được bảo đảm.
- Nếu bỏ thuộc tính hoặc dùng giá trị âm, container có thể khởi tạo Servlet khi request đầu tiên cần nó.

Vì vậy, không gán cùng một giá trị rồi giả định Servlet A luôn init trước Servlet B. Nếu B phụ thuộc A, hãy đưa logic dùng chung vào một service được quản lý bởi framework hoặc khởi tạo trong một thành phần có thứ tự tường minh.

### 5.3. Servlet init và service

Khi Servlet được khởi tạo, container tạo ServletConfig và gọi init. Sau khi init thành công, Servlet có thể nhận request qua service; với HttpServlet, service phân phối tới doGet, doPost và các method tương ứng.

Servlet có load-on-startup được init trong giai đoạn Context startup. Servlet lazy chỉ được init khi cần. Trong cả hai trường hợp, container phải hoàn tất init trước khi gọi service trên instance đó.

Phương thức init không nên thực hiện công việc kéo dài không giới hạn. Nếu phải kết nối nhiều dịch vụ hoặc warm cache, hãy đặt timeout, log thời gian, xác định mức độ bắt buộc và có cơ chế fail rõ ràng. Startup chậm làm chậm quá trình deploy và readiness của toàn ứng dụng.

## 6. Tài nguyên được tạo khi nào?

Không phải mọi tài nguyên đều được tạo cùng một lúc. Cần phân biệt đối tượng cấu hình, wrapper/pool, kết nối vật lý và tài nguyên được mở theo request.

| Tài nguyên | Thời điểm thường chuẩn bị | Thời điểm sử dụng |
|---|---|---|
| WebResourceRoot và nội dung WAR | Khi Tomcat chuẩn bị Context | Suốt vòng đời ứng dụng |
| Webapp classloader | Khi Context khởi động | Khi nạp class và chạy ứng dụng |
| JNDI naming context | Trong giai đoạn khởi tạo Context | Khi listener, framework hoặc Servlet lookup |
| JNDI DataSource object | Khi resource được tạo/bind theo cấu hình | Khi ứng dụng lookup và mượn connection |
| Kết nối JDBC vật lý | Có thể tạo lúc pool start hoặc khi borrow đầu tiên | Khi thực hiện truy vấn database |
| Spring ApplicationContext | Thường trong ContextLoaderListener hoặc framework initializer | Khi Servlet/Controller lấy bean |
| Servlet load-on-startup | Trong giai đoạn Context startup | Khi xử lý request |
| Servlet lazy | Khi request đầu tiên cần Servlet | Các request tiếp theo |
| HTTP client pool | Khi bean/client được khởi tạo hoặc khi dùng lần đầu | Khi gọi dịch vụ bên ngoài |
| Cache ứng dụng | Theo chiến lược warmup hoặc lazy | Khi đọc/ghi dữ liệu |

### 6.1. JNDI DataSource

Ví dụ Context descriptor khai báo DataSource:

~~~xml
<Context>
    <Resource
        name="jdbc/Orders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="com.mysql.cj.jdbc.Driver"
        url="jdbc:mysql://db.internal:3306/orders"
        username="orders_app"
        password="CHANGE_ME"
        initialSize="5"
        maxActive="40"
        maxIdle="10"
        maxWait="10000"
        validationQuery="SELECT 1" />
</Context>
~~~

Resource được Tomcat tạo trong naming environment của Context. initialSize có thể yêu cầu pool tạo sẵn một số kết nối khi khởi tạo, còn nếu không cấu hình hoặc pool hỗ trợ lazy creation thì kết nối vật lý có thể chỉ được mở khi ứng dụng borrow connection. Hành vi cụ thể phụ thuộc factory/pool và phiên bản.

Ứng dụng tra cứu DataSource:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource dataSource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Orders");
~~~

Khi dùng connection, ứng dụng phải đóng Connection, Statement và ResultSet bằng try-with-resources. Đóng Connection do pool cấp thường trả connection về pool; không đóng hoặc hủy DataSource do container quản lý trong từng request.

### 6.2. Spring ApplicationContext

Một ứng dụng Spring MVC truyền thống có thể khởi tạo root ApplicationContext qua ContextLoaderListener, sau đó tạo WebApplicationContext riêng cho DispatcherServlet. Root context thường chứa service, repository và datasource; servlet context chứa controller và thành phần web.

Ví dụ cấu hình theo web.xml:

~~~xml
<listener>
    <listener-class>
        org.springframework.web.context.ContextLoaderListener
    </listener-class>
</listener>

<servlet>
    <servlet-name>dispatcher</servlet-name>
    <servlet-class>
        org.springframework.web.servlet.DispatcherServlet
    </servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
~~~

Listener của Spring tạo root context trong giai đoạn ServletContext initialization. DispatcherServlet được khởi tạo sớm nhờ load-on-startup và có thể tạo child context của nó. Cấu hình thực tế còn phụ thuộc phiên bản Spring, Java config, initializer và cách ứng dụng bootstrap.

Nếu DispatcherServlet được init trước khi root context sẵn sàng do cấu hình sai hoặc listener không được đăng ký, dependency injection có thể thất bại. Kiểm tra listener registration và log khởi tạo context thay vì chỉ tăng load-on-startup.

### 6.3. Tài nguyên nền và thread do ứng dụng tạo

Ứng dụng có thể tạo scheduler, executor, consumer hoặc thread nền trong listener hoặc framework startup. Những tài nguyên này phải được dừng khi Context bị undeploy:

- Ngừng nhận công việc mới.
- Hủy hoặc hoàn tất công việc đang chạy theo timeout.
- Đóng client, pool và file handle do ứng dụng sở hữu.
- Xóa callback, ThreadLocal và tham chiếu static giữ classloader.
- Không để thread do ứng dụng tạo tiếp tục chạy sau khi Context dừng.

Thread nền còn sống sau undeploy có thể giữ WebappClassLoader và gây memory leak khi redeploy nhiều lần. Ưu tiên Executor hoặc scheduler có vòng đời rõ ràng, được đóng trong contextDestroyed hoặc callback shutdown của framework.

## 7. Thứ tự khai báo và xử lý dependency

Một nguyên tắc quan trọng là **khởi tạo dependency trước component sử dụng nó**. Tuy nhiên, không phải mọi thứ đều được sắp xếp tự động chỉ từ vị trí file.

| Dependency | Cách bảo đảm thứ tự |
|---|---|
| Servlet cần DataSource JNDI | Khai báo Resource trong Context; xác minh resource bind trước khi ứng dụng lookup |
| Servlet cần service của Spring | Khởi tạo root ApplicationContext bằng listener/initializer trước DispatcherServlet |
| Servlet B cần dữ liệu do Servlet A tạo | Không dựa vào cùng load-on-startup; chuyển dữ liệu sang service hoặc initializer có thứ tự rõ |
| Filter cần cấu hình ứng dụng | Đọc ServletContext parameter hoặc dùng DI integration |
| Listener B cần Listener A | Khai báo thứ tự tường minh trong web.xml/fragment ordering hoặc hợp nhất khởi tạo vào một thành phần |
| Cache cần database | Khởi tạo DataSource trước, sau đó warm cache với timeout và chính sách fail rõ ràng |
| Background worker cần ServletContext | Tạo sau khi context đã sẵn sàng và dừng chắc chắn khi contextDestroyed |

Không nên dùng static initializer để kết nối database hoặc gọi dịch vụ bên ngoài. Static initializer chạy khi class được nạp, có thể xảy ra ở thời điểm khó dự đoán và khó giải phóng tài nguyên khi redeploy.

Nếu một dependency bắt buộc phải có để ứng dụng phục vụ request, nên kiểm tra nó trong giai đoạn startup và làm Context fail rõ ràng khi không đáp ứng. Nếu dependency có thể tạm thời gián đoạn mà ứng dụng vẫn phục vụ một phần chức năng, hãy mô hình hóa trạng thái degraded và health check tương ứng.

## 8. Thứ tự dừng và giải phóng tài nguyên

Khi undeploy hoặc dừng Tomcat, vòng đời đi theo chiều ngược lại ở mức khái quát:

~~~mermaid
flowchart TD
    A[Stop accepting new requests] --> B[Stop Context / web application]
    B --> C[Destroy filters and servlets]
    C --> D[ServletContextListener.contextDestroyed]
    D --> E[Close application-owned resources]
    E --> F[Stop Context resources and classloader]
    F --> G[Stop Host / Engine / Service]
    G --> H[Close Connector and server resources]
~~~

Thứ tự chi tiết giữa các thành phần container phụ thuộc phiên bản và cách chúng được cấu hình. Ở tầng Servlet, container gọi destroy cho Filter và Servlet trước khi thông báo contextDestroyed cho ServletContextListener. Các ServletContextListener được gọi theo thứ tự ngược với thứ tự contextInitialized.

Trong contextDestroyed, ứng dụng nên dừng scheduler, executor, message consumer và các tài nguyên do chính ứng dụng tạo. Đối với DataSource do Tomcat quản lý, ứng dụng đóng các connection đang mượn; Tomcat chịu trách nhiệm dừng resource/pool khi Context hoặc server dừng.

Không giữ connection JDBC mở qua nhiều request hoặc lưu vào static field. Điều này làm tài nguyên không được trả về pool và có thể gây lỗi khi Context bị reload.

## 9. Khi khởi tạo thất bại

Lỗi ở từng giai đoạn có phạm vi ảnh hưởng khác nhau:

| Giai đoạn | Ví dụ lỗi | Hậu quả thường gặp |
|---|---|---|
| Tạo Context | docBase sai, WAR hỏng, Context descriptor sai | Ứng dụng không deploy |
| Classloader | Thiếu class, thư viện xung đột | Listener, filter hoặc servlet không nạp được |
| Naming/JNDI | Resource factory sai, thiếu JDBC driver | Lookup thất bại hoặc DataSource không tạo được |
| SCI/listener | Exception trong onStartup hoặc contextInitialized | Context startup thất bại |
| Filter/Servlet init | Exception trong init | Component không sẵn sàng; cấu hình fail-on-startup có thể làm Context startup thất bại |
| Lazy Servlet | Exception khi init ở request đầu tiên | Request đầu tiên lỗi dù Context đã STARTED |
| Downstream | Database hoặc API ngoài không sẵn sàng | Startup có thể thành công nhưng request nghiệp vụ thất bại hoặc degraded |

Servlet khai báo load-on-startup thường làm lỗi init xuất hiện trong lúc deploy. Servlet lazy có thể chỉ bộc lộ lỗi khi request đầu tiên đến. Vì vậy, health check chỉ gọi một endpoint đơn giản có thể không phát hiện lỗi của Servlet chưa được khởi tạo.

Tomcat có cơ chế cấu hình để quyết định liệu lỗi khởi tạo Servlet load-on-startup có làm Context thất bại hay không; thuộc tính và mặc định phụ thuộc phiên bản. Kiểm tra tài liệu đúng phiên bản trước khi thay đổi hành vi fail-on-startup. Với dependency bắt buộc, nên chủ động làm startup fail để hệ thống điều phối không đưa traffic vào ứng dụng chưa sẵn sàng.

## 10. Chẩn đoán thứ tự khởi tạo trong thực tế

### 10.1. Đọc log theo timestamp

Khi Context không khởi động, đọc log Catalina và log ứng dụng theo thứ tự thời gian:

1. Tìm thông báo bắt đầu deploy Context.
2. Tìm thông báo nạp descriptor và khởi tạo naming resource.
3. Tìm log của ServletContainerInitializer và listener.
4. Tìm lỗi Filter.init hoặc Servlet.init.
5. Tìm thông báo Context đã STARTED hoặc lỗi khiến Context không hoàn tất startup.

Tìm exception đầu tiên thay vì chỉ xem lỗi cuối cùng. Các lỗi phía sau có thể là hệ quả của một DataSource không tạo được hoặc classloader thiếu dependency.

### 10.2. Ghi log thời gian khởi tạo

Có thể đo thời gian trong listener:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public class StartupTimingListener implements ServletContextListener {
    private long startedAt;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        startedAt = System.nanoTime();
        event.getServletContext().log("Application initialization started");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        long elapsedMs = (System.nanoTime() - startedAt) / 1_000_000;
        event.getServletContext().log(
                "Application lifetime before shutdown: " + elapsedMs + " ms");
    }
}
~~~

Ví dụ này đo khoảng thời gian từ lúc contextInitialized tới contextDestroyed, tức thời gian sống của Context chứ không phải thời gian startup. Để đo từng bước khởi tạo, ghi mốc thời gian riêng quanh từng công việc hoặc dùng metrics/tracing của framework. Không nên dùng một biến start time đơn giản rồi diễn giải thành startup duration.

### 10.3. Kiểm tra endpoint readiness

Readiness nên chỉ trả thành công khi các dependency bắt buộc đã sẵn sàng. Có thể kiểm tra:

- Context đã deploy và Servlet xử lý health request.
- DataSource có thể mượn connection và chạy một truy vấn nhẹ.
- Dependency quan trọng đã hoàn tất khởi tạo.
- Background worker cần thiết đã khởi động.

Không nên đưa tất cả hệ thống ngoài vào readiness nếu một dependency không bắt buộc có thể bị degraded mà ứng dụng vẫn phục vụ request khác. Liveness và readiness trả lời hai câu hỏi khác nhau: tiến trình còn hoạt động hay có thể nhận traffic.

## 11. Ví dụ tổng hợp: ứng dụng Orders

Giả sử ứng dụng Orders có các thành phần:

- Tomcat tạo Context và WebappClassLoader.
- Context khai báo JNDI DataSource jdbc/Orders.
- Spring root context tạo OrderService và OrderRepository.
- ServletContextListener khởi tạo cache.
- DispatcherServlet được cấu hình load-on-startup.
- Một scheduled worker đồng bộ dữ liệu nền.

Thứ tự phụ thuộc mong muốn:

~~~mermaid
flowchart TD
    T[Tomcat Context startup] --> N[JNDI naming and DataSource]
    N --> S[Spring root ApplicationContext]
    S --> L[Application listener and cache warmup]
    L --> D[DispatcherServlet initialization]
    D --> W[Background worker starts]
    W --> R[Readiness becomes true]
~~~

Đây là một thiết kế minh họa. Trong thực tế, vị trí listener, framework initializer và worker có thể khác; điều quan trọng là biểu diễn dependency rõ ràng và không dựa vào thứ tự tình cờ của classpath.

Nếu DataSource không thể kết nối database:

1. Nếu database là dependency bắt buộc, startup kiểm tra connection và làm Context fail rõ ràng.
2. Nếu ứng dụng có thể phục vụ chức năng không dùng database, đánh dấu trạng thái degraded và readiness theo chính sách dịch vụ.
3. Không để worker nền retry vô hạn mà không có backoff, timeout và log.
4. Khi Context dừng, worker phải được cancel/join và connection đang mượn phải được trả về pool.

## 12. Những nhầm lẫn thường gặp

**Connector mở cổng nghĩa là ứng dụng đã sẵn sàng.** Cổng có thể mở nhưng một Context cụ thể vẫn đang deploy hoặc đã failed. Readiness cần kiểm tra ứng dụng và dependency.

**Mọi Servlet đều được khởi tạo lúc startup.** Chỉ Servlet có load-on-startup không âm được yêu cầu khởi tạo sớm; Servlet lazy có thể chỉ init khi request đầu tiên.

**Cùng load-on-startup thì Servlet nào khai báo trước sẽ init trước.** Thứ tự giữa các Servlet có cùng giá trị không được bảo đảm. Hãy dùng dependency injection hoặc một initializer có thứ tự rõ ràng.

**DataSource được khai báo nghĩa là mọi kết nối database đã mở.** DataSource object có thể được tạo trước, còn kết nối vật lý phụ thuộc pool và cấu hình khởi tạo.

**ServletContextListener là Tomcat LifecycleListener.** Hai loại listener thuộc hai tầng API khác nhau và nhận sự kiện khác nhau.

**contextDestroyed là nơi đóng mọi thứ của Tomcat.** Callback này dành cho tài nguyên ứng dụng sở hữu. Tài nguyên container-managed cần được giải phóng bởi container theo vòng đời của nó.

**Context STARTED bảo đảm mọi endpoint nghiệp vụ đều hoạt động.** Servlet lazy hoặc dependency chỉ được truy cập khi request tới có thể chưa được kiểm tra. Health check cần xác minh các chức năng bắt buộc.

## 13. Ghi nhớ

Tomcat khởi động container hierarchy trước khi nhận traffic; mỗi Context sau đó chuẩn bị resource root, classloader, naming environment và cấu hình web. ServletContainerInitializer được gọi trước listener của ứng dụng; listener khởi tạo context-level dependency; Filter và Servlet được khởi tạo theo quy tắc của Servlet, trong đó load-on-startup quyết định Servlet nào phải init sớm.

Tài nguyên cũng có nhiều thời điểm sống khác nhau: JNDI binding, DataSource object, kết nối JDBC vật lý, Spring context, cache và worker nền không nhất thiết được tạo cùng lúc. Hãy xác định ai sở hữu tài nguyên, ai phụ thuộc vào nó, khi nào nó sẵn sàng và ai chịu trách nhiệm đóng nó. Khi startup thất bại, đối chiếu log theo thứ tự và kiểm tra readiness của dependency bắt buộc trước khi cho phép nhận lưu lượng production.
