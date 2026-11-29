# web.xml mặc định và web.xml của từng ứng dụng

Apache Tomcat sử dụng deployment descriptor để xác định cách ứng dụng web được cấu hình và triển khai. Hai file cần phân biệt là **web.xml mặc định của Tomcat** tại **$CATALINA_BASE/conf/web.xml** và **web.xml riêng của ứng dụng** tại **WEB-INF/web.xml** bên trong WAR hoặc thư mục ứng dụng.

File mặc định cung cấp cấu hình nền cho các web application trong một instance Tomcat. File trong WEB-INF mô tả servlet, Filter, Listener và các chính sách riêng của một ứng dụng. Tomcat kết hợp những khai báo này với metadata khác theo quy tắc của Servlet specification và phiên bản Tomcat đang chạy.

Hiểu đúng phạm vi hai file giúp tránh thay đổi cấu hình của nhiều ứng dụng khi chỉ cần sửa một ứng dụng. Nó cũng giúp chẩn đoán lỗi như servlet không được ánh xạ, Filter không chạy, JSP không được xử lý hoặc ứng dụng không triển khai được do descriptor không hợp lệ.

## 1. Deployment descriptor là gì?

Deployment descriptor là tài liệu XML mô tả metadata của một ứng dụng web cho servlet container. Trong mô hình Servlet, descriptor chính có tên **web.xml** và nằm trong thư mục **WEB-INF** của ứng dụng.

Một descriptor có thể khai báo:

- Tên hiển thị và tham số khởi tạo ở phạm vi ứng dụng.
- Servlet, lớp triển khai, tham số khởi tạo và servlet mapping.
- Filter, lớp Filter, thứ tự và URL pattern áp dụng.
- Listener nhận sự kiện vòng đời ứng dụng, session hoặc request.
- Session timeout và cấu hình cookie session.
- Welcome file, MIME type và error page.
- Security constraint, login configuration và role.
- Cách xử lý metadata như annotations và web fragments.

Tomcat đọc và kiểm tra descriptor khi khởi động hoặc deploy ứng dụng. Nếu XML sai cấu trúc, sai namespace/version hoặc chứa khai báo không tương thích với Servlet API mà Tomcat hỗ trợ, ứng dụng có thể không khởi động được.

## 2. Hai file web.xml nằm ở đâu?

### 2.1. File mặc định của Tomcat

File mặc định thường nằm tại:

~~~text
$CATALINA_BASE/conf/web.xml
~~~

Nếu không tách riêng CATALINA_BASE, đường dẫn này thường nằm dưới CATALINA_HOME. Đây là descriptor mặc định dùng chung cho các web application được triển khai trong instance Tomcat. File này thuộc cấu hình máy chủ, không nằm trong WAR và không đại diện cho một context path cụ thể.

### 2.2. File của từng ứng dụng

Descriptor riêng của ứng dụng nằm tại:

~~~text
orders.war
└── WEB-INF
    ├── web.xml
    ├── classes/
    └── lib/
~~~

Nếu ứng dụng được giải nén trong thư mục webapps, đường dẫn tương ứng có thể là:

~~~text
$CATALINA_BASE/webapps/orders/WEB-INF/web.xml
~~~

File này thuộc ứng dụng Orders. Ứng dụng Admin có thể có descriptor riêng tại **webapps/admin/WEB-INF/web.xml**.

WAR là một gói triển khai. Khi đóng gói, WEB-INF/web.xml phải nằm đúng vị trí và tên file. Nội dung trong WEB-INF không được phục vụ trực tiếp như tài nguyên công khai cho trình duyệt.

### 2.3. So sánh phạm vi

| Tiêu chí | web.xml mặc định | web.xml của ứng dụng |
|---|---|---|
| Vị trí | $CATALINA_BASE/conf/web.xml | WEB-INF/web.xml trong ứng dụng |
| Phạm vi | Các web application trong instance Tomcat | Một web application |
| Người quản lý | Người vận hành Tomcat | Nhóm phát triển/đóng gói ứng dụng |
| Mục đích | Cung cấp thiết lập nền của container | Khai báo servlet, Filter, Listener và chính sách riêng |
| Ví dụ | DefaultServlet, JspServlet, MIME mappings và welcome files mặc định | OrderServlet, AuthenticationFilter, session timeout của Orders |
| Phạm vi ảnh hưởng khi sửa | Có thể ảnh hưởng nhiều ứng dụng | Chủ yếu ảnh hưởng ứng dụng chứa file |

Tên file giống nhau nhưng phạm vi áp dụng khác nhau. Cần xác định chính xác đường dẫn trước khi chỉnh sửa.

web.xml cũng không phải **server.xml** hay Context descriptor. server.xml cấu hình các thành phần cấp máy chủ như Server, Service, Connector và Engine; Context descriptor cấu hình thuộc tính riêng của một web application trong Tomcat. web.xml tập trung vào metadata theo mô hình Servlet, chẳng hạn servlet, Filter, Listener và URL mapping.

## 3. web.xml mặc định cung cấp điều gì?

Tomcat phân phối sẵn file conf/web.xml. Nội dung chính xác thay đổi theo nhánh và phiên bản Tomcat, vì descriptor này đi cùng cấu hình mặc định của servlet container.

### 3.1. DefaultServlet và tài nguyên tĩnh

DefaultServlet của Tomcat thường được khai báo với servlet name là **default** và mapping **/**. Nó phục vụ tài nguyên tĩnh trong ứng dụng như HTML, CSS, JavaScript, hình ảnh và file tải xuống được phép truy cập.

Một đoạn cấu hình minh họa:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>
        org.apache.catalina.servlets.DefaultServlet
    </servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
~~~

Đây là đoạn trích để giải thích ý nghĩa, không phải toàn bộ file mặc định. Descriptor đi kèm bản phân phối Tomcat có thể có thêm init-param và thiết lập bảo vệ tài nguyên.

Khi ứng dụng không khai báo servlet mapping cụ thể cho một đường dẫn, mapping mặc định có thể giúp Tomcat xử lý yêu cầu tài nguyên tĩnh. Nếu ứng dụng tự khai báo servlet mapping **/**, cần hiểu rõ servlet đó sẽ đảm nhiệm vai trò xử lý đường dẫn mặc định của ứng dụng.

### 3.2. JspServlet và xử lý JSP

Tomcat tích hợp Jasper để xử lý JSP. File mặc định thường khai báo servlet xử lý JSP với lớp:

~~~text
org.apache.jasper.servlet.JspServlet
~~~

và mapping cho các phần mở rộng JSP như **\*.jsp** hoặc **\*.jspx**.

Đoạn cấu hình minh họa:

~~~xml
<servlet>
    <servlet-name>jsp</servlet-name>
    <servlet-class>
        org.apache.jasper.servlet.JspServlet
    </servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>jsp</servlet-name>
    <url-pattern>*.jsp</url-pattern>
    <url-pattern>*.jspx</url-pattern>
</servlet-mapping>
~~~

Khi request được ánh xạ đến JspServlet, Jasper dịch và biên dịch JSP thành servlet Java khi cần. Servlet được sinh ra vẫn chạy bên trong Catalina.

### 3.3. MIME mappings và welcome files

File mặc định thường chứa MIME mapping để xác định Content-Type phù hợp với phần mở rộng file, ví dụ CSS, JavaScript, PNG hoặc PDF.

Nó cũng có thể cung cấp danh sách welcome file như **index.html** hoặc **index.jsp**. Khi request trỏ đến một thư mục ứng dụng, container có thể tìm các welcome file theo thứ tự cấu hình.

Nếu ứng dụng cần MIME type riêng hoặc welcome file riêng, có thể khai báo trong WEB-INF/web.xml của chính ứng dụng.

### 3.4. Các thiết lập nền khác

Tùy phiên bản và cấu hình phân phối, file mặc định còn có thể chứa:

- Session timeout mặc định.
- Các khai báo servlet và mapping tiêu chuẩn của Tomcat.
- Các tham số init mặc định cho servlet tích hợp.
- Các MIME mapping bổ sung.
- Welcome file mặc định.

Không nên chép conf/web.xml từ phiên bản Tomcat khác vào instance đang chạy. Khi nâng cấp, hãy xem file mặc định đi cùng đúng phiên bản để biết những giá trị và mapping mà container cung cấp.

## 4. web.xml của ứng dụng khai báo điều gì?

File WEB-INF/web.xml mô tả cách một ứng dụng web cụ thể hoạt động. Ví dụ, ứng dụng Orders có thể cần một Filter xác thực, một Listener khởi tạo tài nguyên, một Servlet xử lý API, session timeout riêng và error page riêng.

### 4.1. Thông tin và tham số ứng dụng

Ví dụ:

~~~xml
<display-name>Orders Application</display-name>

<context-param>
    <param-name>orders.mode</param-name>
    <param-value>production</param-value>
</context-param>
~~~

**display-name** là tên hiển thị của ứng dụng trong các công cụ quản trị phù hợp.

**context-param** khai báo tham số ở phạm vi ServletContext. Ứng dụng có thể đọc giá trị bằng:

~~~java
String mode = getServletContext()
        .getInitParameter("orders.mode");
~~~

Context parameter phù hợp với giá trị cấu hình chung của ứng dụng. Tham số riêng cho một servlet nên được khai báo trong phần init-param của servlet đó.

### 4.2. Listener

Listener nhận các sự kiện trong vòng đời ứng dụng, session hoặc request theo interface mà nó triển khai.

Ví dụ:

~~~xml
<listener>
    <listener-class>
        com.example.orders.ApplicationLifecycleListener
    </listener-class>
</listener>
~~~

Một listener triển khai **ServletContextListener** có thể nhận sự kiện khi ứng dụng được khởi tạo hoặc hủy:

~~~java
public class ApplicationLifecycleListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(
            ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.log("Orders application initialized");
    }

    @Override
    public void contextDestroyed(
            ServletContextEvent event) {
        event.getServletContext()
                .log("Orders application stopped");
    }
}
~~~

Listener thích hợp cho các công việc vòng đời cần thiết, ví dụ kiểm tra cấu hình hoặc khởi tạo thành phần ứng dụng. Không nên dùng listener để tạo các thread không được quản lý hoặc tài nguyên không được giải phóng khi ứng dụng dừng.

### 4.3. Filter và Filter mapping

Filter thực hiện xử lý chung trước hoặc sau servlet. Ví dụ, ứng dụng có Filter xác thực:

~~~xml
<filter>
    <filter-name>authenticationFilter</filter-name>
    <filter-class>
        com.example.orders.security.AuthenticationFilter
    </filter-class>
    <async-supported>true</async-supported>
</filter>

<filter-mapping>
    <filter-name>authenticationFilter</filter-name>
    <url-pattern>/api/*</url-pattern>
    <dispatcher>REQUEST</dispatcher>
</filter-mapping>
~~~

Filter mapping xác định request nào đi qua Filter. Có thể dùng URL pattern hoặc servlet name. Các dispatcher type như **REQUEST**, **FORWARD**, **INCLUDE**, **ERROR** và **ASYNC** quyết định loại dispatch nào kích hoạt Filter.

Thứ tự các khai báo filter-mapping trong descriptor có ý nghĩa đối với thứ tự Filter trong chain khi nhiều Filter cùng khớp request. Vì vậy, cần sắp xếp theo logic xử lý, ví dụ correlation/logging, xác thực rồi phân quyền, nếu đó là thứ tự mong muốn của ứng dụng.

### 4.4. Servlet và servlet mapping

Ví dụ khai báo servlet xử lý API:

~~~xml
<servlet>
    <servlet-name>orderServlet</servlet-name>
    <servlet-class>
        com.example.orders.web.OrderServlet
    </servlet-class>
    <init-param>
        <param-name>page-size-limit</param-name>
        <param-value>100</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
    <async-supported>true</async-supported>
</servlet>

<servlet-mapping>
    <servlet-name>orderServlet</servlet-name>
    <url-pattern>/api/orders/*</url-pattern>
</servlet-mapping>
~~~

Các thành phần cần hiểu:

- **servlet-name** là tên định danh dùng để liên kết servlet với servlet-mapping.
- **servlet-class** là lớp triển khai servlet.
- **init-param** là tham số khởi tạo riêng của servlet.
- **load-on-startup** yêu cầu container khởi tạo servlet khi ứng dụng khởi động; giá trị số xác định thứ tự tương đối giữa các servlet cần khởi tạo sớm.
- **async-supported** cho biết servlet có hỗ trợ xử lý bất đồng bộ theo Servlet API hay không.
- **servlet-mapping** liên kết URL pattern với servlet.

Khai báo servlet trong web.xml không có nghĩa là mọi request đều đi đến servlet đó. URL phải khớp mapping theo quy tắc của Servlet specification.

### 4.5. Session, cookie và timeout

Ứng dụng có thể cấu hình session timeout riêng:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

**session-timeout** được tính bằng phút. Giá trị **30** biểu thị thời gian không hoạt động tối đa trước khi session hết hạn theo cơ chế container.

**http-only** hạn chế JavaScript phía trình duyệt đọc cookie session. **secure** yêu cầu cookie chỉ được gửi qua kết nối bảo mật. Khi bật secure, cần bảo đảm ứng dụng thực sự được truy cập qua HTTPS hoặc Tomcat nhận biết đúng scheme/secure state sau reverse proxy.

Session timeout không phải thời gian tối đa cho một request. Nó liên quan đến thời gian không hoạt động của session.

### 4.6. Error page và welcome file

Ứng dụng có thể khai báo trang lỗi riêng:

~~~xml
<error-page>
    <error-code>404</error-code>
    <location>/errors/not-found.jsp</location>
</error-page>

<error-page>
    <exception-type>java.lang.Exception</exception-type>
    <location>/errors/internal-error.jsp</location>
</error-page>
~~~

Error page có thể được chọn theo HTTP status code hoặc exception type. Trang lỗi cần tránh làm lộ stack trace, thông tin hệ thống hoặc dữ liệu nhạy cảm ra client.

Welcome file cũng có thể được cấu hình theo nhu cầu:

~~~xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
~~~

Tomcat sử dụng danh sách welcome file khi request đến thư mục thay vì một tài nguyên cụ thể.

## 5. Cách Tomcat kết hợp descriptor mặc định và descriptor ứng dụng

Khi triển khai ứng dụng, Tomcat đọc cấu hình mặc định của container và descriptor của ứng dụng, sau đó kết hợp chúng với các metadata khác được Servlet specification cho phép.

Có thể hình dung theo thứ tự khái niệm:

~~~mermaid
flowchart TB
    Default["$CATALINA_BASE/conf/web.xml<br/>Default descriptor"]
    App["WEB-INF/web.xml<br/>Application descriptor"]
    Fragments["web-fragment.xml<br/>trong thư viện"]
    Annotations["Servlet annotations<br/>nếu được phép xử lý"]
    Merge["Quá trình hợp nhất metadata<br/>theo Servlet specification"]
    Effective["Cấu hình triển khai hiệu lực"]
    Runtime["Tomcat tạo Context, Servlet,<br/>Filter, Listener và mappings"]

    Default --> Merge
    App --> Merge
    Fragments --> Merge
    Annotations --> Merge
    Merge --> Effective
    Effective --> Runtime
~~~

Đây là sơ đồ khái niệm, không phải lời khẳng định rằng mọi nguồn metadata luôn được xử lý giống nhau ở mọi phiên bản. Việc xử lý fragments và annotations phụ thuộc phiên bản Servlet, descriptor, thứ tự fragment và cấu hình quét của container.

Một số nguyên tắc cần nhớ:

1. Descriptor mặc định cung cấp cấu hình nền cho ứng dụng.
2. Descriptor trong WEB-INF mô tả cấu hình cụ thể của ứng dụng và có thể thay đổi các thiết lập mặc định trong phạm vi mà quy tắc hợp nhất cho phép.
3. Các khai báo có cùng tên định danh, URL pattern hoặc loại metadata có quy tắc kết hợp và xung đột riêng. Không nên giả định mọi phần tử XML đều được ghi đè theo cùng một cách.
4. **web-fragment.xml** trong thư viện JAR và annotations có thể bổ sung metadata nếu ứng dụng/descriptor cho phép container xử lý.
5. Nếu có khai báo xung đột hoặc không hợp lệ, quá trình triển khai có thể thất bại thay vì chọn tùy ý một giá trị.

Khi cần xác định cấu hình hiệu lực, hãy kiểm tra descriptor mặc định của đúng phiên bản Tomcat, WEB-INF/web.xml, các fragment trong thư viện và log deploy. Không nên chỉ nhìn một file rồi kết luận toàn bộ cấu hình cuối cùng.

## 6. web-fragment.xml và annotations liên quan thế nào?

Từ Servlet 3.0, ứng dụng có thêm các cách khai báo metadata bên cạnh web.xml.

### 6.1. Annotations

Một servlet có thể được khai báo bằng annotation:

~~~java
@WebServlet(
    name = "healthServlet",
    urlPatterns = "/health"
)
public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        response.setContentType("text/plain");
        response.getWriter().println("OK");
    }
}
~~~

Filter và Listener cũng có annotations tương ứng như **@WebFilter** và **@WebListener**.

Annotations giúp giảm XML cho ứng dụng nhỏ hoặc cấu hình đơn giản. Với ứng dụng cần kiểm soát thứ tự Filter, mapping phức tạp hoặc cấu hình tập trung, web.xml vẫn hữu ích.

### 6.2. web-fragment.xml

Thư viện web có thể đóng gói descriptor tại:

~~~text
some-library.jar
└── META-INF
    └── web-fragment.xml
~~~

Fragment cho phép thư viện khai báo servlet, Filter, Listener hoặc metadata cần thiết mà không buộc ứng dụng phải sao chép toàn bộ cấu hình vào web.xml.

Nếu nhiều thư viện cung cấp fragment, thứ tự xử lý có thể ảnh hưởng kết quả hợp nhất. Ứng dụng có thể kiểm soát thứ tự bằng cơ chế ordering của Servlet specification, ví dụ phần tử **absolute-ordering** trong web.xml.

### 6.3. metadata-complete

Thuộc tính **metadata-complete** trong phần tử gốc web-app cho biết descriptor đã mô tả đầy đủ metadata theo nghĩa của Servlet specification. Khi đặt **true**, container bỏ qua các nguồn metadata mà đặc tả yêu cầu bỏ qua, bao gồm việc quét annotations và web fragments tương ứng.

Ví dụ:

~~~xml
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    version="6.0"
    metadata-complete="true">
    <!-- Các khai báo được mô tả trực tiếp trong descriptor -->
</web-app>
~~~

Không bật **metadata-complete="true"** chỉ để “tối ưu khởi động” nếu ứng dụng còn phụ thuộc vào **@WebServlet**, **@WebFilter**, **@WebListener** hoặc web fragments. Các thành phần được khai báo qua những cơ chế bị bỏ qua có thể không xuất hiện trong cấu hình hiệu lực.

## 7. Chọn namespace và version đúng với Tomcat

Descriptor phải tương thích với Servlet API mà phiên bản Tomcat hỗ trợ.

Ví dụ minh họa:

| Dòng Tomcat | Servlet API | Namespace Java |
|---|---|---|
| Tomcat 9 | Servlet 4.0 | javax.servlet |
| Tomcat 10.1 | Servlet 6.0 | jakarta.servlet |
| Tomcat 11 | Servlet 6.1 | jakarta.servlet |

Ví dụ web.xml cho một ứng dụng trên Tomcat 10.1 dùng namespace Jakarta EE:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/jakartaee
        https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <display-name>Orders Application</display-name>

</web-app>
~~~

Ứng dụng nhắm đến Tomcat 9 dùng descriptor và API thuộc thế hệ Java EE tương ứng, ví dụ Servlet 4.0 với namespace XML **http://xmlns.jcp.org/xml/ns/javaee** và lớp Java **javax.servlet.***.

Khi chuyển từ Tomcat 9 sang Tomcat 10+, không chỉ đổi namespace trong web.xml. Mã nguồn, dependency, Filter, Listener, Servlet và các thư viện tích hợp cũng cần tương thích với **jakarta.servlet.***. Không được trộn API **javax.servlet** và **jakarta.servlet** trong cùng một ứng dụng như thể chúng có thể thay thế trực tiếp cho nhau.

## 8. Ví dụ một web.xml hoàn chỉnh cho ứng dụng Orders

Ví dụ sau dùng Servlet 6.0 và namespace Jakarta EE, phù hợp làm mẫu cho ứng dụng nhắm đến Tomcat 10.1. Lớp Java phải tồn tại trong ứng dụng hoặc thư viện được đóng gói và phải triển khai đúng interface tương ứng.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/jakartaee
        https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <display-name>Orders Application</display-name>

    <context-param>
        <param-name>orders.mode</param-name>
        <param-value>production</param-value>
    </context-param>

    <listener>
        <listener-class>
            com.example.orders.ApplicationLifecycleListener
        </listener-class>
    </listener>

    <filter>
        <filter-name>authenticationFilter</filter-name>
        <filter-class>
            com.example.orders.security.AuthenticationFilter
        </filter-class>
        <async-supported>true</async-supported>
    </filter>

    <filter-mapping>
        <filter-name>authenticationFilter</filter-name>
        <url-pattern>/api/*</url-pattern>
        <dispatcher>REQUEST</dispatcher>
    </filter-mapping>

    <servlet>
        <servlet-name>orderServlet</servlet-name>
        <servlet-class>
            com.example.orders.web.OrderServlet
        </servlet-class>
        <load-on-startup>1</load-on-startup>
        <async-supported>true</async-supported>
    </servlet>

    <servlet-mapping>
        <servlet-name>orderServlet</servlet-name>
        <url-pattern>/api/orders/*</url-pattern>
    </servlet-mapping>

    <session-config>
        <session-timeout>30</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
    </session-config>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

    <error-page>
        <error-code>404</error-code>
        <location>/errors/not-found.jsp</location>
    </error-page>

</web-app>
~~~

Ví dụ thể hiện các khai báo thường gặp trong một ứng dụng. Khi đưa vào production, cần bổ sung các khai báo bảo mật, CORS, error handling và tài nguyên phù hợp với yêu cầu thực tế. Đặc biệt, bật cookie secure khi ứng dụng được truy cập qua HTTPS và Tomcat nhận diện đúng kết nối bảo mật.

## 9. Quy trình đọc và kiểm tra cấu hình web.xml

Khi một ứng dụng deploy không đúng, hãy kiểm tra theo thứ tự:

1. Xác định Tomcat đang chạy với CATALINA_BASE nào.
2. Đọc file conf/web.xml thuộc đúng CATALINA_BASE và đúng phiên bản Tomcat.
3. Mở WAR hoặc thư mục ứng dụng, xác nhận file nằm đúng tại WEB-INF/web.xml.
4. Kiểm tra namespace, version, schema và cấu trúc XML.
5. Kiểm tra servlet-name, filter-name và tên lớp được khai báo có khớp với artifact đã đóng gói.
6. Kiểm tra URL pattern và thứ tự Filter mapping.
7. Kiểm tra metadata-complete, web fragments và annotations nếu thành phần được khai báo không xuất hiện.
8. Đọc log triển khai để tìm lỗi parse, class loading, duplicate mapping hoặc thiếu dependency.
9. Gửi request kiểm tra vào đúng Host, context path và URL pattern.
10. Xác nhận response, access log và application log khớp với đường đi dự kiến.

Không nên chỉnh conf/web.xml để sửa lỗi riêng của một ứng dụng nếu chưa xác định tác động lên các ứng dụng khác. Nếu cấu hình chỉ dành cho Orders, hãy đặt nó trong descriptor của Orders.

## 10. Các lỗi thường gặp và cách khoanh vùng

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ứng dụng không deploy | XML sai, schema/version không phù hợp | Đọc log ContextConfig và kiểm tra descriptor |
| Servlet không được gọi | Thiếu hoặc sai servlet mapping | Kiểm tra servlet-name, URL pattern và request URI |
| Static file trả về 404 | Mapping DefaultServlet bị thay đổi hoặc đường dẫn tài nguyên sai | Kiểm tra default mapping, app mapping và vị trí file |
| JSP không được xử lý | JspServlet mapping hoặc JSP support không hoạt động | Kiểm tra default web.xml, Jasper và log biên dịch JSP |
| Filter không chạy | Filter mapping không khớp URL hoặc dispatcher type | Kiểm tra filter-name, URL pattern, dispatcher và thứ tự |
| Annotation không có hiệu lực | metadata-complete hoặc cấu hình quét metadata | Kiểm tra web.xml và web-fragment |
| Session timeout khác mong đợi | Thiết lập session-config hiệu lực khác với dự kiến | Kiểm tra descriptor và ứng dụng có gọi setMaxInactiveInterval hay không |
| MIME type sai | Thiếu hoặc mapping MIME bị thay đổi | Kiểm tra MIME mapping mặc định và của ứng dụng |
| Welcome page không xuất hiện | Welcome file không tồn tại hoặc cấu hình không phù hợp | Kiểm tra welcome-file-list và tài nguyên thực tế |
| Lỗi ClassNotFoundException | Tên lớp trong descriptor sai hoặc dependency không được đóng gói | Kiểm tra WEB-INF/classes, WEB-INF/lib và log class loading |
| Filter/Servlet bị khởi tạo lỗi | Constructor, init hoặc dependency thất bại | Kiểm tra stack trace và init-param |
| Lỗi khi dùng javax/jakarta | Ứng dụng và Tomcat không cùng thế hệ Servlet API | Kiểm tra import, dependency và descriptor namespace/version |

Một số lỗi chỉ xuất hiện khi deploy vì Tomcat phải parse descriptor và khởi tạo thành phần trước khi phục vụ request. Vì vậy, hãy kiểm tra log startup/deploy ngay cả khi lỗi quan sát được ở trình duyệt chỉ là 404 hoặc 500.

## 11. Thực hành: cấu hình riêng cho một ứng dụng

Giả sử Tomcat có hai ứng dụng:

- Orders chạy tại context path **/orders**.
- Admin chạy tại context path **/admin**.

Cả hai cùng dùng file mặc định của Tomcat, nhưng mỗi ứng dụng có descriptor riêng.

Yêu cầu:

- Orders cần AuthenticationFilter áp dụng cho **/api/***, session timeout 30 phút và welcome file **index.html**.
- Admin cần session timeout 10 phút và error page 403 riêng.
- Các ứng dụng vẫn dùng cơ chế phục vụ static resource và JSP mặc định của Tomcat nếu không có khai báo thay thế.

Có thể tổ chức:

~~~text
$CATALINA_BASE/
└── conf/
    └── web.xml

webapps/
├── orders/
│   └── WEB-INF/
│       └── web.xml
└── admin/
    └── WEB-INF/
        └── web.xml
~~~

Trong **orders/WEB-INF/web.xml**, khai báo Filter, session timeout và welcome file của Orders.

Trong **admin/WEB-INF/web.xml**, khai báo session timeout và error page của Admin.

Không cần nhân bản toàn bộ file mặc định vào từng ứng dụng. Mỗi descriptor nên chỉ chứa các khai báo mà ứng dụng thực sự cần quản lý.

Sau khi deploy, kiểm tra:

- Request **/orders/** và **/admin/** chọn đúng Context.
- Request **/orders/api/...** đi qua AuthenticationFilter.
- Request **/admin/...** không bị áp dụng nhầm Filter của Orders.
- Session của hai ứng dụng có timeout theo yêu cầu.
- Tài nguyên tĩnh và JSP vẫn được xử lý theo cấu hình mặc định nếu mapping không bị ứng dụng thay đổi.
- Error page của Admin chỉ áp dụng cho Admin.

## 12. Nguyên tắc vận hành an toàn

Khi quản lý hai cấp descriptor, nên duy trì các nguyên tắc sau:

- Giữ bản **conf/web.xml** gốc theo đúng phiên bản Tomcat và ghi nhận mọi thay đổi tùy chỉnh.
- Dùng **WEB-INF/web.xml** cho cấu hình chỉ thuộc một ứng dụng.
- Quản lý web.xml trong source control cùng mã nguồn hoặc artifact ứng dụng.
- Kiểm tra descriptor trong pipeline build trước khi tạo WAR.
- Kiểm tra artifact thực tế để chắc chắn WEB-INF/web.xml được đóng gói.
- Không khai báo trùng servlet-name, filter-name hoặc mapping theo cách gây xung đột.
- Chọn schema/version phù hợp với Servlet API của Tomcat mục tiêu.
- Không bật metadata-complete nếu ứng dụng vẫn cần annotations hoặc web fragments.
- Không để thông tin nhạy cảm như mật khẩu database trong descriptor nếu có thể dùng JNDI hoặc secret/configuration mechanism phù hợp hơn.
- Sau khi sửa descriptor, redeploy hoặc reload ứng dụng theo quy trình đã kiểm soát và đọc log để xác nhận cấu hình đã được nạp.

web.xml mặc định là nền tảng cấu hình chung của Tomcat; web.xml trong WEB-INF là nơi mô tả hành vi riêng của từng ứng dụng. Khi hiểu rõ phạm vi và cách hợp nhất hai nguồn metadata, người vận hành có thể quản lý servlet, Filter, Listener, mapping, session và error handling mà không làm thay đổi ngoài ý muốn các ứng dụng khác trên cùng máy chủ.

