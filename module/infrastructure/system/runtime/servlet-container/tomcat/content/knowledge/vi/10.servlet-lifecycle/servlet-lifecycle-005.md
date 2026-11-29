# ServletConfig và ServletContext

Trong một web application chạy trên Apache Tomcat, ServletConfig và ServletContext là hai đối tượng cung cấp cấu hình và môi trường chạy ở hai phạm vi khác nhau. ServletConfig gắn với một Servlet cụ thể, chứa tên Servlet, các init parameter riêng và tham chiếu đến ServletContext. ServletContext đại diện cho toàn bộ web application trong một JVM, cung cấp context parameter, tài nguyên, dispatcher, logging và vùng attribute dùng chung giữa các thành phần của ứng dụng.

Phân biệt đúng hai phạm vi này giúp cấu hình từng Servlet mà không tạo trùng lặp, chia sẻ dịch vụ ứng dụng đúng cách và tránh lỗi đồng thời khi nhiều request cùng truy cập dữ liệu trong ServletContext.

## 1. Vị trí của ServletConfig và ServletContext trong vòng đời

Khi Tomcat triển khai một web application, container tạo một ServletContext cho ứng dụng đó. Trong quá trình khởi động Context, các thành phần của ứng dụng được phát hiện và khởi tạo theo cấu hình deployment. Mỗi Servlet instance được container tạo sẽ nhận một ServletConfig riêng khi gọi init(ServletConfig).

Sơ đồ khái quát:

```mermaid
flowchart TB
    HOST["Tomcat Host"]
    CONTEXT["Web application<br/>ServletContext"]
    PARAMS["Context init parameters<br/>context-param"]
    ATTRS["Context attributes<br/>shared application state"]
    S1["Servlet A"]
    C1["ServletConfig A<br/>servlet init parameters"]
    S2["Servlet B"]
    C2["ServletConfig B<br/>servlet init parameters"]
    HOST --> CONTEXT
    CONTEXT --> PARAMS
    CONTEXT --> ATTRS
    CONTEXT --> S1
    S1 --> C1
    CONTEXT --> S2
    S2 --> C2
    C1 -. "getServletContext()" .-> CONTEXT
    C2 -. "getServletContext()" .-> CONTEXT
```

Một Context có một ServletContext trong phạm vi ứng dụng đó. Mỗi Servlet instance có ServletConfig riêng, nhưng các ServletConfig đều tham chiếu đến cùng ServletContext của web application. Vì vậy:

- Cấu hình riêng của Servlet A không tự động trở thành init parameter của Servlet B.
- Context parameter được các Servlet trong cùng web application đọc qua ServletContext.
- Context attribute là vùng dữ liệu dùng chung trong ứng dụng, có thể được Servlet, Filter và Listener truy cập.
- Một web application khác có ServletContext khác, kể cả khi cùng chạy trong một Tomcat instance.

## 2. ServletConfig là gì?

ServletConfig là đối tượng cấu hình được container cung cấp cho một Servlet instance. Nó chứa thông tin xác định Servlet và các init parameter dành riêng cho Servlet đó.

Các phương thức thường dùng:

| Phương thức | Mục đích |
|---|---|
| getServletName() | Lấy tên Servlet được khai báo trong deployment |
| getInitParameter(name) | Lấy giá trị init parameter theo tên |
| getInitParameterNames() | Liệt kê tên các init parameter |
| getServletContext() | Lấy ServletContext của web application |

Init parameter của Servlet phù hợp với giá trị chỉ có ý nghĩa cho một Servlet, ví dụ tên template, số bản ghi tối đa của endpoint hoặc chế độ xử lý riêng. Các giá trị này thường được khai báo trong web.xml hoặc bằng annotation WebServlet với WebInitParam.

### Khai báo init parameter trong web.xml

```xml
<servlet>
    <servlet-name>reportServlet</servlet-name>
    <servlet-class>com.example.ReportServlet</servlet-class>

    <init-param>
        <param-name>report-format</param-name>
        <param-value>csv</param-value>
    </init-param>

    <init-param>
        <param-name>max-rows</param-name>
        <param-value>5000</param-value>
    </init-param>

    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>reportServlet</servlet-name>
    <url-pattern>/reports</url-pattern>
</servlet-mapping>
```

Các giá trị init parameter được biểu diễn dưới dạng String. Nếu cần số nguyên, boolean hoặc kiểu khác, Servlet phải chuyển đổi và xác thực giá trị khi khởi tạo. Không nên mặc định dữ liệu cấu hình luôn hợp lệ.

### Khai báo bằng annotation

```java
@WebServlet(
    name = "reportServlet",
    urlPatterns = "/reports",
    loadOnStartup = 1,
    initParams = {
        @WebInitParam(name = "report-format", value = "csv"),
        @WebInitParam(name = "max-rows", value = "5000")
    }
)
public class ReportServlet extends HttpServlet {
    // ...
}
```

Khi dùng annotation và web.xml đồng thời, cần hiểu quy tắc metadata-complete và cách container kết hợp cấu hình. Tránh khai báo trùng tên Servlet hoặc mapping theo nhiều cách mà không có chủ đích.

## 3. Đọc ServletConfig trong init()

Container gọi init(ServletConfig) khi khởi tạo Servlet. Có thể đọc cấu hình tại thời điểm này, chuyển đổi kiểu và kiểm tra điều kiện trước khi Servlet bắt đầu nhận request.

Ví dụ:

```java
public class ReportServlet extends HttpServlet {

    private String reportFormat;
    private int maxRows;

    @Override
    public void init() throws ServletException {
        ServletConfig config = getServletConfig();

        reportFormat = config.getInitParameter("report-format");
        String rows = config.getInitParameter("max-rows");

        if (reportFormat == null || reportFormat.isBlank()) {
            throw new ServletException("Missing report-format");
        }

        try {
            maxRows = Integer.parseInt(rows);
        } catch (NumberFormatException ex) {
            throw new ServletException("Invalid max-rows", ex);
        }
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("text/plain");
        response.getWriter().println(
            "format=" + reportFormat + ", maxRows=" + maxRows
        );
    }
}
```

HttpServlet cung cấp phương thức init() không tham số. Trong triển khai mặc định của lớp cha, init(ServletConfig) lưu ServletConfig rồi gọi init(). Vì vậy ví dụ trên có thể dùng getServletConfig() trong init().

Nếu override trực tiếp init(ServletConfig), cần gọi super.init(config) để giữ hành vi lưu ServletConfig của lớp cha, trừ khi có lý do rõ ràng để tự quản lý hợp đồng này. Nếu bỏ qua, các lời gọi getServletConfig() và những phương thức phụ thuộc vào cấu hình có thể không hoạt động như mong đợi.

Ví dụ override trực tiếp:

```java
@Override
public void init(ServletConfig config) throws ServletException {
    super.init(config);

    String mode = config.getInitParameter("mode");
    // Xác thực và khởi tạo tài nguyên của Servlet.
}
```

## 4. ServletContext là gì?

ServletContext đại diện cho môi trường của một web application đang được triển khai. Các Servlet, Filter, Listener và thành phần web khác trong cùng Context có thể truy cập nó để lấy cấu hình ứng dụng, đọc tài nguyên, dispatch request hoặc chia sẻ attribute.

Một số phương thức quan trọng:

| Phương thức | Mục đích |
|---|---|
| getContextPath() | Lấy context path của web application |
| getInitParameter(name) | Đọc context init parameter |
| getAttribute(name) | Lấy context attribute |
| setAttribute(name, value) | Đặt hoặc thay thế context attribute |
| removeAttribute(name) | Xóa context attribute |
| getResource(path) | Lấy URL của tài nguyên trong web application |
| getResourceAsStream(path) | Mở tài nguyên dưới dạng InputStream |
| getRequestDispatcher(path) | Tạo RequestDispatcher theo đường dẫn |
| log(message) | Ghi thông điệp vào logging của container |
| getServerInfo() | Lấy thông tin container theo API |
| getMimeType(file) | Tra cứu MIME type theo tên file |

ServletContext không phải một đối tượng toàn cục cho toàn bộ JVM. Nó thuộc về một web application. Hai ứng dụng /orders và /admin có hai ServletContext độc lập, trừ khi chúng trao đổi thông qua cơ chế khác như HTTP, messaging, database hoặc tài nguyên dùng chung được cấu hình rõ ràng.

## 5. Context init parameter và context-param

Context init parameter là cấu hình ở phạm vi toàn web application. Nó phù hợp với giá trị nhiều Servlet cùng cần, ví dụ tên dịch vụ, feature flag cấp ứng dụng hoặc giới hạn mặc định.

Khai báo trong web.xml:

```xml
<context-param>
    <param-name>application-name</param-name>
    <param-value>Orders Portal</param-value>
</context-param>

<context-param>
    <param-name>default-page-size</param-name>
    <param-value>50</param-value>
</context-param>
```

Đọc qua ServletContext:

```java
ServletContext context = getServletContext();

String applicationName =
        context.getInitParameter("application-name");

String pageSizeValue =
        context.getInitParameter("default-page-size");

int pageSize = Integer.parseInt(pageSizeValue);
```

Khác với init parameter của ServletConfig, context init parameter không gắn với một Servlet cụ thể. Mọi thành phần trong cùng Context có thể đọc nó thông qua ServletContext.

Context init parameter là cấu hình khởi tạo, không phải vùng lưu trạng thái runtime. API đọc giá trị qua getInitParameter(); việc thay đổi trạng thái khi ứng dụng chạy nên được thiết kế bằng một configuration service hoặc context attribute phù hợp, thay vì xem init parameter như biến có thể cập nhật.

## 6. Context attribute: chia sẻ đối tượng trong ứng dụng

ServletContext có vùng attribute để lưu đối tượng dùng chung. Attribute thường được đặt khi ứng dụng khởi tạo và được các Servlet/Filter lấy ra khi xử lý request.

Ví dụ đăng ký một service:

```java
public class ApplicationStartupListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        OrderService orderService = new OrderService();
        context.setAttribute("orderService", orderService);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        Object service = context.getAttribute("orderService");
        if (service instanceof OrderService) {
            ((OrderService) service).close();
        }

        context.removeAttribute("orderService");
    }
}
```

Servlet có thể lấy service:

```java
OrderService orderService =
        (OrderService) getServletContext()
                .getAttribute("orderService");
```

Context attribute có thể chứa object bất kỳ. Tuy nhiên, object được chia sẻ giữa nhiều request và nhiều thread. Nếu đặt một HashMap có thể thay đổi vào context attribute rồi nhiều Servlet cùng cập nhật mà không đồng bộ, ứng dụng có thể gặp race condition hoặc dữ liệu không nhất quán.

Nên ưu tiên:

- Đặt các service có vòng đời ứng dụng và được thiết kế thread-safe.
- Dùng collection concurrent hoặc đồng bộ hóa khi trạng thái thực sự cần thay đổi.
- Khởi tạo object hoàn chỉnh trước khi đưa vào context.
- Không lưu request-specific data, thông tin người dùng riêng lẻ hoặc dữ liệu session vào context attribute.
- Xóa attribute và đóng tài nguyên khi Context dừng.

setAttribute() thay thế giá trị cũ nếu tên attribute đã tồn tại. Container có thể phát sự kiện ServletContextAttributeListener khi attribute được thêm, thay thế hoặc xóa. Listener này hữu ích để quan sát thay đổi nhưng không thay thế cơ chế đồng bộ dữ liệu.

## 7. Phân biệt init parameter và attribute

Hai loại dữ liệu thường bị nhầm vì đều có thể được đọc từ ServletConfig hoặc ServletContext.

| Tiêu chí | Init parameter | Attribute |
|---|---|---|
| Mục đích | Cấu hình khởi tạo | Lưu object/trạng thái runtime |
| Giá trị | String | Object |
| Phạm vi ServletConfig | Một Servlet | Không có vùng attribute trong ServletConfig |
| Phạm vi ServletContext | Toàn web application | Toàn web application |
| Cách đặt | Deployment descriptor hoặc annotation; context param trong web.xml | API setAttribute/removeAttribute |
| Thay đổi runtime | Không dùng như cấu hình mutable runtime | Có thể thêm, thay thế, xóa |
| Ví dụ | max-rows=5000 | orderService |

Cách chọn:

- Dùng Servlet init parameter nếu chỉ một Servlet cần cấu hình đó.
- Dùng context init parameter nếu nhiều thành phần trong cùng ứng dụng cần đọc cùng cấu hình khởi tạo.
- Dùng context attribute nếu cần chia sẻ một object runtime có vòng đời ứng dụng.
- Dùng session attribute cho dữ liệu gắn với một phiên người dùng.
- Dùng request attribute cho dữ liệu chỉ tồn tại trong một lần xử lý request.

Không đưa mật khẩu, token hoặc private key vào init parameter chỉ vì chúng tiện khai báo trong XML. Secret nên được cấp từ secret manager, biến môi trường hoặc cơ chế bảo mật của nền tảng và phải có chính sách truy cập phù hợp.

## 8. Tài nguyên web application và đường dẫn

ServletContext có thể truy cập tài nguyên đóng gói trong web application mà không cần biết ứng dụng đang được giải nén ở thư mục vật lý nào.

Ví dụ cấu trúc:

```text
orders.war
├── index.html
├── images/
│   └── logo.png
└── WEB-INF/
    ├── web.xml
    └── classes/
        └── application.properties
```

Dùng getResourceAsStream() để đọc tài nguyên:

```java
try (InputStream input =
        getServletContext().getResourceAsStream(
                "/WEB-INF/classes/application.properties")) {

    if (input == null) {
        throw new ServletException("Configuration resource not found");
    }

    Properties properties = new Properties();
    properties.load(input);
}
```

Đường dẫn của ServletContext bắt đầu bằng dấu / và được hiểu tương đối từ gốc web application. WEB-INF không được client truy cập trực tiếp qua HTTP, nhưng code phía server có thể đọc tài nguyên trong vùng này.

getRealPath() có thể trả về đường dẫn filesystem nếu container đã giải nén tài nguyên. Khi ứng dụng chạy trực tiếp từ WAR hoặc trên môi trường không có đường dẫn vật lý tương ứng, phương thức có thể trả về null. Vì vậy, dùng getResourceAsStream() hoặc getResource() khi chỉ cần đọc tài nguyên.

Không ghi file upload hoặc dữ liệu runtime vào bên trong WAR hay thư mục triển khai của ứng dụng. Những file này có thể mất khi redeploy, bị ghi đè hoặc không được chia sẻ giữa các node. Dùng vùng lưu trữ ngoài với quyền truy cập và chính sách backup phù hợp.

## 9. RequestDispatcher và điều hướng nội bộ

ServletContext cung cấp getRequestDispatcher(path) để tạo dispatcher đến một tài nguyên trong cùng web application. Có thể dùng dispatcher để forward hoặc include request.

Ví dụ:

```java
RequestDispatcher dispatcher =
        getServletContext().getRequestDispatcher(
                "/WEB-INF/views/orders.jsp");

dispatcher.forward(request, response);
```

Đường dẫn bắt đầu bằng / được hiểu tương đối với context root. Một đường dẫn đến /WEB-INF/views/orders.jsp có thể được server-side dispatcher sử dụng dù client không thể truy cập trực tiếp thư mục WEB-INF.

forward() chuyển quyền xử lý sang tài nguyên đích; response chưa được commit trước khi forward. Nếu response đã commit, forward có thể thất bại. include() chèn output của tài nguyên đích vào response hiện tại; tài nguyên được include không thể tùy ý thay đổi status hoặc header đã được thiết lập bởi phần gọi.

Dispatcher có thể làm request đi qua Filter được ánh xạ cho dispatcher type tương ứng (REQUEST, FORWARD, INCLUDE, ERROR, ASYNC). Khi điều tra Filter chạy nhiều lần, cần kiểm tra dispatcher mapping.

## 10. Đăng ký Servlet và Filter bằng ServletContext

Trong giai đoạn khởi tạo ứng dụng, ServletContext cho phép đăng ký thành phần một cách lập trình. Cách này thường được dùng bởi ServletContainerInitializer hoặc ServletContextListener để tích hợp framework và module.

Ví dụ khái niệm:

```java
public class ApiRegistrationListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        ServletRegistration.Dynamic registration =
                context.addServlet("healthServlet", HealthServlet.class);

        if (registration != null) {
            registration.addMapping("/health");
            registration.setLoadOnStartup(1);
        }
    }
}
```

Việc đăng ký động phải diễn ra trong giai đoạn ứng dụng còn được phép cấu hình thành phần. Sau khi Context đã khởi tạo xong, các API đăng ký như addServlet() hoặc addFilter() không còn được dùng để thay đổi cấu trúc ứng dụng tùy ý. Nếu tên Servlet đã tồn tại, addServlet() có thể trả về null; cần kiểm tra kết quả trước khi cấu hình mapping.

Một số API cấu hình động khác gồm:

- addFilter() đăng ký Filter.
- addListener() đăng ký Listener.
- setInitParameter() đặt context init parameter trong giai đoạn cấu hình.
- Các phương thức trên registration object để đặt mapping, async support và init parameter của thành phần.

Không nên cố đăng ký lại Servlet/Filter mỗi lần nhận request. Việc cấu hình động thuộc startup, còn request processing chỉ sử dụng cấu trúc đã được container khởi tạo.

## 11. Listener và thứ tự khởi tạo ứng dụng

ServletContext là điểm gắn với các sự kiện vòng đời web application. Một số Listener quan trọng:

| Listener | Vai trò |
|---|---|
| ServletContextListener | Nhận sự kiện Context khởi tạo và hủy |
| ServletContextAttributeListener | Theo dõi attribute được thêm, thay thế hoặc xóa |
| ServletRequestListener | Theo dõi vòng đời request |
| HttpSessionListener | Theo dõi session được tạo và hủy |

Ví dụ đăng ký listener trong web.xml:

```xml
<listener>
    <listener-class>
        com.example.ApplicationStartupListener
    </listener-class>
</listener>
```

contextInitialized() được gọi khi Context bắt đầu khởi tạo. Đây là thời điểm phù hợp để tạo service dùng chung, đọc context parameter và đưa dependency vào context attribute. contextDestroyed() là nơi giải phóng executor, scheduler, connection hoặc tài nguyên mà ứng dụng đã tạo.

Tomcat cũng khởi tạo Servlet theo cấu hình load-on-startup. Servlet có giá trị load-on-startup được khởi tạo trong startup theo thứ tự cấu hình; Servlet không được eager-load có thể được khởi tạo ở request đầu tiên. Vì vậy, một Context có thể deploy xong nhưng lỗi khởi tạo lazy Servlet chỉ xuất hiện khi endpoint tương ứng được gọi.

Nếu Listener tạo service rồi Servlet sử dụng service đó trong init(), hãy đảm bảo thứ tự và cách đăng ký thành phần đúng với Servlet specification. Tránh phụ thuộc vào thứ tự khởi tạo không được đặc tả giữa các annotation hoặc component không có quan hệ thứ tự rõ ràng.

## 12. Phạm vi chia sẻ, thread safety và nhiều instance

ServletContext attribute được chia sẻ giữa các request và các thread trong cùng web application trên cùng JVM. Điều này không đồng nghĩa object tự động thread-safe.

Ví dụ không an toàn:

```java
// Không an toàn nếu nhiều request cùng sửa map này.
Map<String, Integer> counters = new HashMap<>();
context.setAttribute("counters", counters);
```

Nếu nhiều request cập nhật cùng lúc, HashMap không cung cấp bảo vệ đồng thời. Có thể dùng cấu trúc phù hợp:

```java
Map<String, AtomicInteger> counters = new ConcurrentHashMap<>();
context.setAttribute("counters", counters);
```

Ngay cả khi dùng ConcurrentHashMap, cần xem xét thread safety của object được lưu bên trong map. Container chỉ quản lý thao tác attribute; nó không tự đồng bộ trạng thái của object mà ứng dụng đưa vào.

Phạm vi của ServletContext cũng chỉ nằm trong một JVM và một web application. Khi chạy nhiều Tomcat node sau load balancer, mỗi node có ServletContext riêng. Thay đổi context attribute trên node A không tự xuất hiện ở node B. Dữ liệu cần chia sẻ giữa node phải được lưu ở database, distributed cache hoặc hệ thống phối hợp phù hợp.

Khi ứng dụng reload hoặc redeploy, Context cũ bị hủy và Context mới được tạo. Attribute và object trong Context cũ không phải kho lưu trữ bền vững. Listener cần dừng thread, scheduler và giải phóng classloader reference để tránh rò rỉ tài nguyên khi reload.

## 13. Ví dụ tổng hợp: cấu hình riêng và cấu hình dùng chung

Giả sử web application Orders có hai Servlet:

- OrderServlet cần cấu hình riêng max-rows.
- HealthServlet cần đọc tên ứng dụng.
- Cả hai dùng chung một OrderService được tạo khi Context khởi động.

web.xml:

```xml
<web-app>
    <context-param>
        <param-name>application-name</param-name>
        <param-value>Orders Portal</param-value>
    </context-param>

    <listener>
        <listener-class>
            com.example.ApplicationStartupListener
        </listener-class>
    </listener>

    <servlet>
        <servlet-name>orderServlet</servlet-name>
        <servlet-class>com.example.OrderServlet</servlet-class>
        <init-param>
            <param-name>max-rows</param-name>
            <param-value>5000</param-value>
        </init-param>
        <load-on-startup>1</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>orderServlet</servlet-name>
        <url-pattern>/orders</url-pattern>
    </servlet-mapping>

    <servlet>
        <servlet-name>healthServlet</servlet-name>
        <servlet-class>com.example.HealthServlet</servlet-class>
    </servlet>

    <servlet-mapping>
        <servlet-name>healthServlet</servlet-name>
        <url-pattern>/health</url-pattern>
    </servlet-mapping>
</web-app>
```

Listener tạo service và đưa vào context:

```java
public class ApplicationStartupListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        context.setAttribute("orderService", new OrderService());
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();
        OrderService service =
                (OrderService) context.getAttribute("orderService");

        if (service != null) {
            service.close();
        }
    }
}
```

OrderServlet đọc cả cấu hình riêng và service dùng chung:

```java
public class OrderServlet extends HttpServlet {

    private int maxRows;
    private OrderService orderService;

    @Override
    public void init() throws ServletException {
        String value = getServletConfig()
                .getInitParameter("max-rows");

        try {
            maxRows = Integer.parseInt(value);
        } catch (RuntimeException ex) {
            throw new ServletException("Invalid max-rows", ex);
        }

        orderService = (OrderService) getServletContext()
                .getAttribute("orderService");

        if (orderService == null) {
            throw new ServletException("OrderService is unavailable");
        }
    }
}
```

HealthServlet đọc context parameter:

```java
public class HealthServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        String appName = getServletContext()
                .getInitParameter("application-name");

        response.setContentType("text/plain");
        response.setCharacterEncoding("UTF-8");
        response.getWriter().println(appName + " is running");
    }
}
```

Ví dụ thể hiện ba phạm vi:

- max-rows thuộc ServletConfig của OrderServlet.
- application-name thuộc cấu hình ServletContext.
- orderService là context attribute chia sẻ object runtime trong ứng dụng.

Trong ứng dụng thực tế, OrderService cần được quản lý đúng vòng đời và thread-safe. Cũng cần xác định cách tạo dependency, xử lý lỗi startup và đóng tài nguyên trong Listener.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| getInitParameter() trả về null | Sai tên parameter, khai báo nhầm phạm vi hoặc descriptor không được nạp | Kiểm tra servlet-name, context-param và metadata deploy |
| Servlet không lấy được ServletConfig | Override init(ServletConfig) nhưng không gọi super.init(config) | Kiểm tra init implementation |
| Servlet A đọc được parameter, Servlet B không đọc được | Parameter chỉ được khai báo cho Servlet A | Chuyển sang context-param nếu thực sự dùng chung |
| Context attribute trả về null | Listener chưa chạy, tên attribute không khớp hoặc ứng dụng khác Context | Kiểm tra startup log và nơi setAttribute |
| NullPointerException khi request đầu tiên | Service chưa được tạo hoặc init order không đúng | Kiểm tra Listener và Servlet load-on-startup |
| Giá trị attribute thay đổi bất thường | Nhiều thread cùng cập nhật object mutable | Kiểm tra thread safety và đồng bộ |
| Attribute mất sau redeploy | Context mới được tạo, attribute chỉ tồn tại trong bộ nhớ | Dùng kho lưu trữ bền vững nếu cần giữ dữ liệu |
| getRealPath() trả về null | Tài nguyên không có đường dẫn filesystem thực | Dùng getResource/getResourceAsStream |
| Dynamic registration không thành công | Đăng ký quá muộn hoặc tên thành phần đã tồn tại | Kiểm tra startup phase và giá trị trả về |
| Ứng dụng khác không thấy context attribute | ServletContext có phạm vi theo web application | Dùng giao tiếp hoặc storage dùng chung phù hợp |

Khi debug, ghi rõ tên Context, tên Servlet và thời điểm vòng đời. Không ghi toàn bộ object attribute hoặc secret vào log. Nếu lỗi xuất hiện sau redeploy, hãy kiểm tra cả việc tài nguyên cũ có được đóng và thread cũ có còn giữ classloader của Context hay không.

## 15. Checklist sử dụng ServletConfig và ServletContext

- [ ] Dùng ServletConfig cho init parameter chỉ thuộc một Servlet.
- [ ] Dùng context-param cho cấu hình khởi tạo được nhiều thành phần trong cùng ứng dụng đọc.
- [ ] Dùng context attribute cho object runtime được chia sẻ trong cùng web application.
- [ ] Đọc và xác thực cấu hình trong giai đoạn init/startup.
- [ ] Nếu override init(ServletConfig), bảo đảm giữ đúng hợp đồng khởi tạo của lớp cha.
- [ ] Tạo service dùng chung trong Listener hoặc cơ chế dependency injection có vòng đời rõ ràng.
- [ ] Bảo đảm object lưu trong context attribute an toàn khi nhiều thread truy cập.
- [ ] Không lưu request/session-specific state hoặc secret không được bảo vệ trong context attribute.
- [ ] Dùng getResourceAsStream thay vì phụ thuộc getRealPath khi đọc tài nguyên đóng gói.
- [ ] Chỉ đăng ký Servlet/Filter động trong giai đoạn startup được phép.
- [ ] Đóng executor, scheduler và tài nguyên trong contextDestroyed.
- [ ] Không coi ServletContext attribute là storage chia sẻ giữa nhiều JVM hoặc nhiều node.
- [ ] Kiểm thử startup, request đồng thời, reload và redeploy.

ServletConfig cung cấp cấu hình riêng cho một Servlet instance; ServletContext cung cấp môi trường và vùng chia sẻ của toàn web application. Init parameter mô tả cấu hình, còn attribute giữ object hoặc trạng thái runtime. Khi chọn đúng phạm vi và quản lý vòng đời, thread safety cùng tài nguyên, ứng dụng Tomcat sẽ dễ cấu hình, dễ kiểm thử và ít gặp lỗi khi triển khai hoặc redeploy.
