# Wrapper và đại diện cho một Servlet

Trong Apache Tomcat, **Wrapper** là container ở cấp thấp nhất trong cây Catalina, đại diện cho một servlet được khai báo trong một ứng dụng web. Wrapper giữ cấu hình và quản lý vòng đời của servlet: nạp class, tạo instance, gọi khởi tạo, cung cấp servlet cho request, theo dõi trạng thái và giải phóng instance khi ứng dụng dừng hoặc được reload.

Hiểu Wrapper giúp giải thích vì sao một URL được ánh xạ đến servlet nào, vì sao servlet thường chỉ được khởi tạo một lần nhưng xử lý nhiều request đồng thời, và cách Tomcat phân biệt cấu hình của từng servlet trong cùng một Context.

## 1. Wrapper nằm ở đâu trong kiến trúc Tomcat?

Cây container Catalina có cấu trúc khái quát:

~~~text
Server
└── Service
    ├── Connector
    └── Engine
        └── Host
            └── Context
                ├── Wrapper: HealthServlet
                ├── Wrapper: OrderServlet
                └── Wrapper: AdminServlet
~~~

Mỗi cấp có một phạm vi trách nhiệm:

| Thành phần | Đại diện cho | Trách nhiệm |
|---|---|---|
| Server | Một instance Tomcat | Quản lý vòng đời toàn instance và các Service |
| Service | Nhóm Connector với một Engine | Kết nối đầu vào với container xử lý |
| Engine | Bộ máy xử lý request | Chọn Host phù hợp |
| Host | Một virtual host | Chọn ứng dụng web theo context path |
| Context | Một ứng dụng web | Quản lý cấu hình, classloader, session, resource và các servlet của ứng dụng |
| Wrapper | Một servlet definition | Quản lý cấu hình và vòng đời servlet tương ứng |

Một Context có thể chứa nhiều Wrapper. Mỗi Wrapper đại diện cho một servlet definition, thường được xác định bởi một tên servlet trong deployment descriptor hoặc annotation. Một Wrapper có thể được liên kết với một hoặc nhiều URL pattern thông qua servlet mapping.

### 1.1. Wrapper, Servlet và ServletContext là ba khái niệm khác nhau

Ba đối tượng này thường bị gọi lẫn nhau trong lúc đọc log hoặc debug:

- **Wrapper** là đối tượng quản lý nội bộ của Tomcat. Nó thuộc cây Catalina, có cấu hình container và điều khiển việc nạp, khởi tạo, phục vụ, dừng servlet.
- **Servlet** là instance của class ứng dụng triển khai giao diện Servlet, ví dụ một class kế thừa `HttpServlet`. Đây là đối tượng nhận request qua `service()`.
- **ServletContext** là giao diện Servlet API đại diện cho môi trường của toàn ứng dụng web. Các servlet trong cùng Context dùng chung ServletContext để đọc resource, init parameter cấp ứng dụng và chia sẻ application attribute.

Ngoài ra, **ServletConfig** là cấu hình dành riêng cho một servlet. Nó cung cấp servlet name, các init parameter của servlet và tham chiếu đến ServletContext.

Có thể hình dung quan hệ như sau:

~~~text
Tomcat Catalina
└── Context
    ├── ServletContext (API view của ứng dụng)
    ├── Wrapper: "HealthServlet"
    │   ├── ServletConfig
    │   └── Servlet instance: HealthServlet
    └── Wrapper: "OrderServlet"
        ├── ServletConfig
        └── Servlet instance: OrderServlet
~~~

Wrapper không phải một request và cũng không phải một instance được tạo mới cho mỗi request. Trong trường hợp servlet thông thường, một Wrapper quản lý một servlet instance trong suốt thời gian instance đó được nạp. Nhiều request có thể cùng đi qua Wrapper và gọi cùng instance đó.

### 1.2. StandardWrapper là triển khai phổ biến trong Tomcat

Trong mã nguồn Catalina, interface `org.apache.catalina.Wrapper` mô tả container đại diện cho servlet. Triển khai tiêu chuẩn thường gặp là `org.apache.catalina.core.StandardWrapper`.

StandardWrapper quản lý các thông tin như:

- Tên servlet và class servlet cần nạp.
- Các init parameter và cấu hình khởi tạo.
- `load-on-startup`, trạng thái sẵn sàng và thời điểm servlet được nạp.
- Servlet instance và việc gọi các phương thức vòng đời.
- Thông tin liên quan đến async support, multipart configuration và JSP file nếu có.
- Thống kê hoạt động và trạng thái phục vụ ở cấp Wrapper.

Đây là chi tiết nội bộ Catalina. Ứng dụng web thông thường làm việc với Servlet API như `HttpServlet`, `ServletConfig` và `ServletContext`, không cần tạo hoặc thao tác trực tiếp StandardWrapper. Tên class và một số chi tiết triển khai có thể thay đổi giữa các phiên bản Tomcat.

## 2. Từ URL đến Wrapper: servlet mapping

Khi một request đến Tomcat, container phải xác định Host, Context và servlet sẽ xử lý URL đó. Sau khi chọn Context, Tomcat dùng servlet mapping để tìm Wrapper tương ứng.

Ví dụ ứng dụng được triển khai với context path `/shop`:

| URL | Context path | Servlet mapping | Wrapper được chọn |
|---|---|---|---|
| `/shop/health` | `/shop` | `/health` | HealthServlet |
| `/shop/api/orders/42` | `/shop` | `/api/*` | OrderApiServlet |
| `/shop/report/monthly.jsp` | `/shop` | `*.jsp` | JspServlet |
| `/shop/assets/site.css` | `/shop` | `/` | DefaultServlet |

Luồng khái quát:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Connector / Coyote"]
    B --> C["Engine chọn Host"]
    C --> D["Host chọn Context"]
    D --> E["Mapper tra servlet mapping"]
    E --> F["Chọn Wrapper"]
    F --> G["Wrapper pipeline / Valve"]
    G --> H["StandardWrapperValve"]
    H --> I["Application Filter chain"]
    I --> J["Servlet.service()"]
    J --> K["HTTP response"]
~~~

Mapper là thành phần định tuyến nội bộ của Tomcat. Khi đã có Wrapper đích, pipeline ở cấp container tiếp tục xử lý request; Valve của Wrapper, trong đó có StandardWrapperValve, điều phối việc gọi chuỗi Filter và servlet.

### 2.1. Các kiểu URL pattern

Servlet API hỗ trợ các kiểu mapping phổ biến:

| Kiểu mapping | Ví dụ | Request phù hợp |
|---|---|---|
| Exact match | `/health` | Chỉ đường dẫn `/health` |
| Path mapping | `/api/*` | `/api`, `/api/orders`, `/api/orders/42` |
| Extension mapping | `*.jsp` | Các đường dẫn kết thúc bằng `.jsp` |
| Default mapping | `/` | Request không khớp mapping cụ thể khác, thường phục vụ tài nguyên tĩnh |

Thứ tự ưu tiên khi chọn mapping theo Servlet specification:

1. Exact match.
2. Path mapping cụ thể nhất, tức tiền tố dài nhất.
3. Extension mapping.
4. Default mapping.

Không nên nhầm `/` với `/*`:

- `/` là default servlet mapping, thường được Tomcat dùng cho DefaultServlet phục vụ tài nguyên tĩnh.
- `/*` là path mapping bao phủ mọi đường dẫn trong phạm vi Context và có thể bắt cả những URL vốn được dành cho servlet khác nếu mapping được cấu hình như vậy.

Một mapping quá rộng có thể khiến request đến endpoint hoặc tài nguyên tĩnh bị chuyển sang servlet không mong muốn.

### 2.2. Một Wrapper có thể nhận nhiều URL

Ví dụ một servlet phục vụ cả `/health` và `/ready`:

~~~xml
<servlet>
    <servlet-name>StatusServlet</servlet-name>
    <servlet-class>com.example.web.StatusServlet</servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>StatusServlet</servlet-name>
    <url-pattern>/health</url-pattern>
</servlet-mapping>

<servlet-mapping>
    <servlet-name>StatusServlet</servlet-name>
    <url-pattern>/ready</url-pattern>
</servlet-mapping>
~~~

Hai URL cùng trỏ đến một servlet name nên cùng dùng Wrapper tương ứng. Nếu khai báo hai servlet definition khác tên nhưng cùng trỏ đến một class Java, Tomcat quản lý chúng như hai servlet definition riêng, với cấu hình và vòng đời riêng.

Đây là lý do cần phân biệt **servlet class** với **servlet name**. Class là loại đối tượng trong Java; servlet name là định danh của một servlet definition trong ứng dụng.

### 2.3. Context path, servlet path và path info

Tomcat chọn Context trước, sau đó mới áp dụng mapping bên trong ứng dụng. Servlet API cung cấp các thành phần URL đã được phân tách:

Với request:

~~~text
https://example.com/shop/api/orders/42?detail=true
~~~

Giả sử:

- Context path: `/shop`
- Servlet mapping: `/api/*`
- Servlet path: `/api`
- Path info: `/orders/42`
- Query string: `detail=true`

Trong servlet có thể kiểm tra:

~~~java
String contextPath = request.getContextPath();
String servletPath = request.getServletPath();
String pathInfo = request.getPathInfo();
String query = request.getQueryString();
~~~

Các giá trị này hữu ích khi xây dựng routing, log request và xử lý lỗi 404. Không nên tự cắt chuỗi URL bằng cách giả định một context path cố định; ứng dụng có thể được triển khai dưới context path khác giữa development, staging và production.

## 3. Khai báo servlet để Tomcat tạo Wrapper

Tomcat tạo Wrapper từ các servlet definition mà ứng dụng khai báo. Có hai cách phổ biến: deployment descriptor `WEB-INF/web.xml` và annotation trong class Java.

### 3.1. Khai báo bằng web.xml

Ví dụ khai báo một servlet có init parameter và load-on-startup:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <servlet>
        <servlet-name>HealthServlet</servlet-name>
        <servlet-class>com.example.web.HealthServlet</servlet-class>

        <init-param>
            <param-name>mode</param-name>
            <param-value>basic</param-value>
        </init-param>

        <load-on-startup>1</load-on-startup>
        <async-supported>true</async-supported>
    </servlet>

    <servlet-mapping>
        <servlet-name>HealthServlet</servlet-name>
        <url-pattern>/health</url-pattern>
    </servlet-mapping>

</web-app>
~~~

Các thành phần chính:

- `servlet-name`: tên định danh của servlet definition.
- `servlet-class`: class mà container cần nạp.
- `init-param`: cấu hình riêng của servlet, được đọc khi khởi tạo.
- `load-on-startup`: yêu cầu nạp servlet trong giai đoạn khởi động ứng dụng.
- `async-supported`: cho biết servlet hỗ trợ asynchronous processing; các Filter trong chuỗi liên quan cũng phải được cấu hình phù hợp.
- `servlet-mapping`: liên kết URL pattern với servlet name.

Khi dùng `web.xml`, hãy kiểm tra namespace và version phù hợp với Servlet API mà phiên bản Tomcat hỗ trợ. Ví dụ trên dùng Jakarta Servlet 6.0 và phù hợp với Tomcat 10.1 trở lên. Tomcat 10.0 hỗ trợ Jakarta Servlet 5.0; Tomcat 9 và các thế hệ cũ hơn dùng namespace `javax` cùng descriptor version tương ứng.

### 3.2. Khai báo bằng annotation

Có thể khai báo tương đương ngay trên class:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(
    name = "HealthServlet",
    urlPatterns = {"/health"},
    loadOnStartup = 1,
    initParams = {
        @WebInitParam(name = "mode", value = "basic")
    }
)
public class HealthServlet extends HttpServlet {

    private String mode;

    @Override
    public void init() {
        mode = getServletConfig().getInitParameter("mode");
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("health mode: " + mode);
    }
}
~~~

Ví dụ dùng namespace `jakarta.servlet`, phù hợp với Tomcat 10 trở lên. Với Tomcat 9 trở xuống, ứng dụng thường sử dụng namespace `javax.servlet`.

Không nên khai báo trùng một servlet theo cả annotation và `web.xml` mà không hiểu quy tắc hợp nhất metadata. Khi cần cấu hình tập trung, có thể dùng descriptor; khi muốn metadata đi cùng class, annotation thường thuận tiện hơn.

## 4. Vòng đời servlet do Wrapper quản lý

Wrapper điều phối vòng đời servlet. Vòng đời cơ bản của một servlet instance gồm:

~~~mermaid
stateDiagram-v2
    [*] --> ChuaNap
    ChuaNap --> NapClass: Tomcat cần servlet
    NapClass --> TaoInstance: Khởi tạo đối tượng
    TaoInstance --> Init: gọi init()
    Init --> SanSang: khởi tạo thành công
    SanSang --> XuLyRequest: service()
    XuLyRequest --> SanSang: hoàn tất request
    SanSang --> Destroy: ứng dụng dừng / reload
    Destroy --> [*]
~~~

### 4.1. Nạp class và tạo instance

Khi cần servlet, Wrapper dùng classloader của ứng dụng để nạp class được khai báo trong `servlet-class`, sau đó tạo instance. Việc nạp class có thể phát sinh lỗi nếu:

- Class không tồn tại trong `WEB-INF/classes` hoặc thư viện trong `WEB-INF/lib`.
- Dependency cần thiết không có hoặc sai phiên bản.
- Class tham chiếu API không tương thích với Servlet API mà Tomcat cung cấp.
- Constructor hoặc static initializer của class phát sinh exception.

Lỗi ở bước này có thể khiến servlet không khởi tạo được. Cần đọc nguyên nhân gốc trong stack trace, vì thông báo phía ngoài có thể chỉ nói servlet không load được.

### 4.2. Gọi init() một lần cho mỗi instance

Sau khi tạo instance, container gọi `init()` và truyền cấu hình qua ServletConfig. Đây là nơi servlet chuẩn bị những tài nguyên cần thiết cho vòng đời của nó.

Ví dụ:

~~~java
@Override
public void init() throws ServletException {
    String mode = getServletConfig().getInitParameter("mode");

    if (mode == null || mode.isBlank()) {
        throw new ServletException("Missing servlet init parameter: mode");
    }

    // Khởi tạo cấu hình hoặc tài nguyên dùng chung cho servlet.
}
~~~

Nếu `init()` thất bại, servlet chưa sẵn sàng nhận request. Với servlet khởi tạo sớm, lỗi có thể làm ứng dụng không khởi động thành công tùy trường hợp và cấu hình. Với servlet khởi tạo trễ, lỗi có thể chỉ xuất hiện khi request đầu tiên chạm đến servlet.

### 4.3. load-on-startup và lazy initialization

`load-on-startup` quyết định thời điểm servlet được khởi tạo:

- Giá trị không âm yêu cầu container nạp servlet khi ứng dụng khởi động. Các giá trị số được dùng để xác định thứ tự ưu tiên khởi tạo.
- Nếu không cấu hình hoặc dùng giá trị âm, servlet thường được nạp khi có request đầu tiên cần đến nó.

Khởi tạo sớm giúp phát hiện lỗi cấu hình và dependency trước khi nhận traffic, đồng thời tránh độ trễ ở request đầu tiên. Tuy nhiên, nếu có nhiều servlet khởi tạo tốn thời gian, startup của ứng dụng có thể kéo dài.

Khởi tạo trễ rút ngắn giai đoạn startup khi nhiều servlet ít được dùng, nhưng lỗi chỉ xuất hiện khi endpoint tương ứng được gọi. Chọn cách phù hợp với yêu cầu readiness, thời gian khởi động và mức độ quan trọng của servlet.

### 4.4. service() xử lý request

Khi request được ánh xạ đến Wrapper, Tomcat lấy servlet instance đã sẵn sàng và gọi `service()`. Với `HttpServlet`, `service()` phân phối request theo HTTP method đến các phương thức như `doGet()`, `doPost()`, `doPut()` hoặc `doDelete()`.

Một điểm quan trọng: **Wrapper không tạo một servlet instance mới cho mỗi request**. Với servlet thông thường, nhiều request có thể gọi đồng thời cùng một instance. Do đó:

- Không lưu dữ liệu riêng của request vào instance field có thể thay đổi.
- Dùng biến cục bộ cho dữ liệu chỉ tồn tại trong một lần xử lý.
- Nếu có trạng thái chia sẻ, cần cấu trúc thread-safe và đồng bộ đúng cách.
- Không giữ JDBC Connection hoặc tài nguyên request lâu hơn cần thiết.
- Với async processing, quản lý rõ thời điểm hoàn tất request và vòng đời tài nguyên liên quan.

Ví dụ không an toàn:

~~~java
public class UnsafeServlet extends HttpServlet {
    private String currentUser;

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        currentUser = request.getParameter("user");
        response.getWriter().println(currentUser);
    }
}
~~~

Hai request đồng thời có thể ghi đè `currentUser` của nhau, dẫn đến dữ liệu sai hoặc rò rỉ thông tin giữa người dùng.

Cách an toàn hơn:

~~~java
public class SafeServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        String currentUser = request.getParameter("user");
        response.getWriter().println(currentUser);
    }
}
~~~

### 4.5. destroy() và giải phóng tài nguyên

Khi ứng dụng dừng, được reload hoặc Wrapper unload servlet, container gọi `destroy()` để servlet giải phóng tài nguyên. Đây là nơi đóng các tài nguyên do servlet tự quản lý như executor riêng, client kết nối lâu dài hoặc bộ nhớ đệm có vòng đời gắn với servlet.

`destroy()` không nên chờ vô hạn hoặc thực hiện công việc dài không có giới hạn. Với tài nguyên được quản lý ở cấp ứng dụng, có thể dùng ServletContextListener để tổ chức khởi tạo và đóng tài nguyên chung cho toàn Context.

## 5. ServletConfig, init parameter và ServletContext

Wrapper quản lý cấu hình riêng cho servlet. Ứng dụng truy cập cấu hình đó thông qua ServletConfig:

~~~java
ServletConfig config = getServletConfig();

String servletName = config.getServletName();
String mode = config.getInitParameter("mode");
ServletContext context = config.getServletContext();
~~~

Phạm vi của các loại cấu hình:

| Loại | Phạm vi | Cách truy cập |
|---|---|---|
| Servlet init parameter | Một servlet definition | `ServletConfig.getInitParameter()` |
| Context init parameter | Toàn ứng dụng web | `ServletContext.getInitParameter()` |
| ServletContext attribute | Toàn ứng dụng web trong thời gian chạy | `ServletContext.getAttribute()` / `setAttribute()` |
| Request attribute | Một request hoặc luồng dispatch liên quan | `HttpServletRequest.getAttribute()` / `setAttribute()` |
| Session attribute | Một phiên người dùng | `HttpSession.getAttribute()` / `setAttribute()` |

Ví dụ cùng một Context có hai servlet:

- `HealthServlet` đọc init parameter `mode=basic`.
- `OrderServlet` đọc init parameter `pageSize=50`.
- Cả hai đều có thể đọc context parameter `environment=staging` nếu ứng dụng khai báo.
- Cả hai có thể truy cập cùng một ServletContext attribute nếu ứng dụng chủ động chia sẻ.

Không nên dùng ServletContext attribute như một kho dữ liệu không giới hạn. Các giá trị được chia sẻ cần có quy tắc đồng bộ, vòng đời và chính sách xóa rõ ràng.

## 6. Wrapper đặc biệt: DefaultServlet và JspServlet

Không phải mọi Wrapper đều đại diện cho servlet do nhóm ứng dụng tự viết. Tomcat thường cung cấp một số servlet mặc định trong mỗi web application:

- **DefaultServlet:** phục vụ tài nguyên tĩnh như HTML, CSS, JavaScript, ảnh và file công khai. Nó thường được gắn với default mapping `/`.
- **JspServlet:** tiếp nhận JSP request và phối hợp với Jasper để dịch JSP thành servlet Java, biên dịch và chạy mã được tạo ra.

Điều này giải thích vì sao một request đến file CSS không nhất thiết đi qua servlet nghiệp vụ, và vì sao JSP có cơ chế xử lý khác với tài nguyên tĩnh.

Không nên xóa hoặc thay đổi cấu hình servlet mặc định chỉ để sửa một lỗi mapping khi chưa hiểu tác động đến toàn ứng dụng. Nếu cần tùy biến DefaultServlet hoặc JSP, hãy đối chiếu cấu hình với phiên bản Tomcat đang chạy.

## 7. Filter, Valve và vị trí của Wrapper trong pipeline

Wrapper quản lý servlet, nhưng servlet không phải thành phần duy nhất xử lý request.

- **Valve** thuộc pipeline của Tomcat, có thể được gắn ở Engine, Host, Context hoặc Wrapper. Valve can thiệp vào request ở cấp container.
- **Filter** thuộc Servlet API và được khai báo trong ứng dụng web. Filter tạo thành chuỗi trước và sau khi servlet được gọi.
- **Servlet** thực hiện xử lý nghiệp vụ hoặc trả nội dung.

Một luồng đơn giản:

1. Tomcat chọn Context và Wrapper theo request mapping.
2. Pipeline container chạy các Valve ở những cấp tương ứng.
3. StandardWrapperValve chuẩn bị Filter chain.
4. Các Filter phù hợp chạy theo thứ tự mapping.
5. Filter cuối cùng gọi servlet thông qua `chain.doFilter()`.
6. Servlet xử lý request và tạo response.
7. Response quay lại qua Filter chain và các lớp container để gửi cho client.

Nếu Filter không gọi `chain.doFilter()`, servlet có thể không được gọi. Nếu Wrapper không thể nạp servlet, lỗi xảy ra trước khi xử lý nghiệp vụ. Nếu servlet chạy nhưng trả status 500, cần kiểm tra logic và dependency của ứng dụng.

## 8. Theo dõi Wrapper và chẩn đoán sự cố

Wrapper là một điểm quan sát hữu ích khi phân tích request và servlet. Tùy phiên bản Tomcat, cấu hình quản trị và MBean được expose, thông tin ở cấp Wrapper có thể cho biết trạng thái servlet, thời gian nạp, số request, thời gian xử lý, số lỗi hoặc các chỉ số liên quan.

Nên kết hợp dữ liệu ở nhiều lớp:

| Dấu hiệu | Lớp cần kiểm tra | Câu hỏi chẩn đoán |
|---|---|---|
| 404 | Host, Context, Mapper, Wrapper mapping | URL có vào đúng ứng dụng và khớp URL pattern không? |
| Servlet không khởi tạo | Wrapper, classloader, dependency | Class có tồn tại, constructor và init() có thành công không? |
| Request đầu tiên rất chậm | Lazy initialization, JSP compilation, dependency | Có công việc khởi tạo hoặc biên dịch lần đầu không? |
| 500 khi gọi endpoint | Filter, Servlet, application log | Exception nào xảy ra trong chuỗi xử lý? |
| 503 hoặc servlet unavailable | Trạng thái Wrapper và lỗi init | Servlet có đang bị đánh dấu unavailable không? |
| Dữ liệu giữa request bị lẫn | Servlet instance và shared state | Có mutable field hoặc object dùng chung không an toàn không? |
| Request chậm kéo dài | Thread pool, servlet, downstream | Servlet đang chạy, chờ database hay chờ dịch vụ khác? |
| Reload làm tăng bộ nhớ | Classloader, static reference, thread, ThreadLocal | Tài nguyên hoặc thread cũ có còn giữ tham chiếu đến webapp không? |

### 8.1. Các nguyên nhân thường gặp

**ClassNotFoundException hoặc NoClassDefFoundError**

Kiểm tra `servlet-class`, package name, nội dung WAR và các JAR trong `WEB-INF/lib`. Xác định classloader nào đang nạp class và dependency có tương thích với Java/Tomcat hay không.

**Servlet init thất bại**

Kiểm tra init parameter, file cấu hình, kết nối database, quyền đọc file và exception trong `init()`. Nếu dùng `load-on-startup`, lỗi có thể xuất hiện ngay trong log triển khai.

**404 dù class servlet tồn tại**

Class tồn tại không có nghĩa URL đã được ánh xạ. Kiểm tra servlet name, URL pattern, context path, thứ tự mapping và request thực tế mà proxy chuyển đến Tomcat.

**503 sau khi servlet báo unavailable**

Servlet có thể chủ động ném `UnavailableException` hoặc bị container đánh dấu không sẵn sàng sau lỗi khởi tạo. Xem log và thời gian unavailable; xử lý nguyên nhân gốc trước khi tăng timeout hoặc restart liên tục.

**Ứng dụng lỗi sau reload**

Một classloader cũ có thể còn được tham chiếu bởi thread, ThreadLocal, static registry, JDBC driver hoặc executor không được đóng. Kiểm tra log cảnh báo memory leak của Tomcat và bảo đảm ứng dụng dừng tài nguyên theo đúng vòng đời.

### 8.2. Cách kiểm tra một endpoint từ đầu đến cuối

Khi endpoint `/shop/health` trả về lỗi:

1. Xác minh request đến đúng Connector và Host.
2. Xác minh Context `/shop` đã được deploy và đang ở trạng thái hoạt động.
3. Kiểm tra mapping `/health` trỏ đến servlet name nào.
4. Kiểm tra Wrapper có nạp đúng class và gọi `init()` thành công không.
5. Kiểm tra Filter chain có chặn hoặc thay đổi request không.
6. Đọc application log và stack trace trong thời điểm request.
7. Đối chiếu access log, status code và thời gian xử lý.

Cách tiếp cận này giúp xác định lỗi nằm ở định tuyến, cấu hình servlet, vòng đời hay logic ứng dụng.

## 9. Bài lab: quan sát Wrapper qua một servlet

Mục tiêu của lab là tạo một servlet, gắn URL mapping và quan sát thời điểm servlet được khởi tạo.

### Bước 1: Tạo servlet

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet(
    name = "HealthServlet",
    urlPatterns = {"/health"},
    loadOnStartup = 1
)
public class HealthServlet extends HttpServlet {

    @Override
    public void init() throws ServletException {
        super.init();
        getServletContext().log("HealthServlet initialized");
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("application/json;charset=UTF-8");
        response.getWriter().println("{\"status\":\"UP\"}");
    }

    @Override
    public void destroy() {
        getServletContext().log("HealthServlet destroyed");
    }
}
~~~

Ví dụ dùng Jakarta Servlet API. Khi build WAR, Servlet API được cung cấp bởi container và thường phải khai báo dependency ở scope phù hợp thay vì đóng gói bản runtime của API vào `WEB-INF/lib`.

### Bước 2: Triển khai ứng dụng

Giả sử WAR có tên `monitor.war` và được deploy vào appBase của Host. Context path mặc định thường là `/monitor`, do đó endpoint có URL:

~~~text
http://localhost:8080/monitor/health
~~~

Tên WAR, Context descriptor hoặc cấu hình Host có thể thay đổi context path thực tế. Hãy xác minh đường dẫn được deploy thay vì giả định tên file luôn là URL cuối cùng.

### Bước 3: Kiểm tra hành vi

Gọi endpoint:

~~~bash
curl -i http://localhost:8080/monitor/health
~~~

Quan sát:

- Log `HealthServlet initialized` xuất hiện khi ứng dụng khởi động vì `loadOnStartup=1`.
- Request `/monitor/health` được ánh xạ đến Wrapper của `HealthServlet`.
- Servlet trả status thành công và body JSON.
- Khi ứng dụng dừng hoặc reload, log `HealthServlet destroyed` xuất hiện nếu quá trình dừng diễn ra bình thường.

### Bước 4: Thử lazy initialization

Bỏ `loadOnStartup=1`, triển khai lại ứng dụng và khởi động Tomcat. So sánh thời điểm log `HealthServlet initialized` xuất hiện trước và sau request đầu tiên.

Ghi lại khác biệt về thời gian khởi động ứng dụng, độ trễ request đầu tiên và cách phát hiện lỗi cấu hình. Đây là cơ sở để quyết định servlet nào nên khởi tạo sớm.

### Bước 5: Thử mapping và concurrency

- Thêm mapping `/ready` vào cùng servlet và xác minh cả hai URL dùng chung cấu hình servlet.
- Gửi nhiều request đồng thời để quan sát việc cùng servlet instance xử lý request.
- Thử một mutable instance field trong môi trường lab để thấy race condition, sau đó chuyển dữ liệu request về biến cục bộ.
- Cố ý đổi `servlet-class` thành tên class không tồn tại, xem log Wrapper và xác định lỗi khởi tạo.

Không dùng ví dụ gây lỗi hoặc dữ liệu thử nghiệm này trên production.

## 10. Những điểm cần nhớ khi thiết kế Servlet

1. Mỗi servlet definition được Tomcat quản lý qua một Wrapper.
2. Wrapper quản lý cấu hình và vòng đời của servlet; Servlet instance thực hiện xử lý request.
3. Nhiều URL pattern có thể trỏ đến cùng một servlet name và Wrapper.
4. Servlet instance thường được dùng lại cho nhiều request đồng thời; phải thiết kế thread-safe.
5. `load-on-startup` ảnh hưởng thời điểm khởi tạo và khả năng phát hiện lỗi trước khi nhận traffic.
6. ServletConfig chứa cấu hình riêng; ServletContext đại diện cho phạm vi ứng dụng web.
7. Filter, Valve và servlet đảm nhận các vai trò khác nhau trong pipeline.
8. Khi điều tra lỗi, cần kiểm tra cả mapping, Wrapper lifecycle, classloader, Filter chain và logic servlet.

Sau bài học, người học cần có khả năng giải thích đường đi từ URL đến Wrapper, xác định cấu hình tạo ra một servlet definition, mô tả vòng đời instance và chẩn đoán lỗi khởi tạo hoặc xử lý request. Đây là nền tảng để đi sâu hơn vào Filter, Listener, classloader và cách Tomcat vận hành một ứng dụng web trong production.

