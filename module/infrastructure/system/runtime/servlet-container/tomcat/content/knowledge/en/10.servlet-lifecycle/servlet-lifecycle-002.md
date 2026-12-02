# Khởi tạo Servlet, load-on-startup và phương thức init

Tomcat tạo và khởi tạo Servlet theo vòng đời của từng web application. Khi một Servlet được tạo, container gọi `init()` để Servlet nhận cấu hình, chuẩn bị dependency và sẵn sàng phục vụ request. Thời điểm khởi tạo có thể diễn ra trong lúc ứng dụng khởi động hoặc được trì hoãn đến request đầu tiên, tùy cấu hình `load-on-startup`.

Chọn đúng thời điểm khởi tạo ảnh hưởng trực tiếp đến thời gian startup, độ trễ request đầu tiên, khả năng phát hiện lỗi sớm và cách ứng dụng quản lý tài nguyên. Bài học này giải thích quá trình tạo Servlet, vai trò của `ServletConfig`, cách cấu hình `load-on-startup` bằng annotation và `web.xml`, quy tắc thứ tự khởi tạo, cách xử lý lỗi trong `init()` và các nguyên tắc để Servlet an toàn khi nhiều request chạy đồng thời.

## 1. Servlet trong vòng đời web application

Một Servlet không được tạo lại cho mỗi request. Với một khai báo Servlet thông thường trong một web application, Tomcat tạo instance theo nhu cầu hoặc theo cấu hình startup, gọi `init()` một lần cho instance đó, rồi sử dụng instance để xử lý nhiều request. Khi Context bị undeploy, reload hoặc dừng, container gọi `destroy()` để Servlet giải phóng tài nguyên.

~~~mermaid
flowchart TD
    A["Tomcat triển khai Web Application"] --> B["Đọc deployment metadata"]
    B --> C["Tạo ServletContext và cấu hình ứng dụng"]
    C --> D{"load-on-startup?"}
    D -->|Giá trị >= 0| E["Tạo instance trong startup"]
    D -->|Âm hoặc không khai báo| F["Chờ request đầu tiên"]
    E --> G["Gọi init(ServletConfig)"]
    F --> H["Request đầu tiên đến mapping"]
    H --> E
    G --> I["Servlet sẵn sàng"]
    I --> J["service() xử lý nhiều request"]
    J --> K["Context reload / undeploy / shutdown"]
    K --> L["Gọi destroy()"]
~~~

Sơ đồ tập trung vào vòng đời của Servlet. Quá trình triển khai còn bao gồm tạo classloader, đọc descriptor, khởi tạo listener và filter; thứ tự chi tiết của các thành phần này được quy định bởi Servlet specification và cấu hình ứng dụng.

### 1.1. Các giai đoạn chính

| Giai đoạn | Ai thực hiện | Mục đích |
|---|---|---|
| Load class | Tomcat classloader | Nạp class Servlet và dependency |
| Instantiate | Servlet container | Tạo object Servlet |
| `init(ServletConfig)` | Container gọi, Servlet thực thi | Nhận cấu hình và chuẩn bị instance |
| `service()` | Container gọi cho từng request | Xử lý request và tạo response |
| `destroy()` | Servlet container | Giải phóng tài nguyên khi unload |

`init()` không phải phương thức xử lý request. Nó không nhận `HttpServletRequest` hay `HttpServletResponse`, và không được gọi lại cho mỗi request.

### 1.2. Một instance có thể nhận nhiều request

Trong mô hình Servlet thông thường, container dùng lại một Servlet instance cho nhiều request. Sau khi `init()` hoàn tất, nhiều thread có thể gọi `service()` trên cùng instance gần như đồng thời.

Vì vậy:

- Không đặt dữ liệu riêng của request hoặc người dùng vào field mutable của Servlet.
- Object được tạo trong `init()` và dùng chung về sau phải immutable hoặc có cơ chế thread-safe.
- Không coi “một lần init” là “một request tại một thời điểm”.

Servlet cần được thiết kế cho xử lý đồng thời ngay từ đầu.

## 2. Container tạo và gọi init như thế nào?

Servlet API định nghĩa phương thức `init(ServletConfig config)` trong interface `Servlet`. Với Servlet kế thừa `GenericServlet` hoặc `HttpServlet`, lớp cha cung cấp cách triển khai chuẩn:

1. Container tạo instance Servlet.
2. Container tạo `ServletConfig` chứa tên Servlet, init parameter và tham chiếu đến `ServletContext`.
3. Container gọi `init(ServletConfig)`.
4. `GenericServlet` lưu `ServletConfig`, sau đó gọi phương thức `init()` không tham số.
5. Code ứng dụng đọc cấu hình qua `getServletConfig()`, `getServletContext()` và các helper method.

Với Servlet kế thừa `HttpServlet`, cách phổ biến là override `init()` không tham số:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;

public class CatalogServlet extends HttpServlet {
    @Override
    public void init() throws ServletException {
        // Đọc cấu hình và chuẩn bị dependency.
    }
}
~~~

### 2.1. Nếu override init(ServletConfig), phải gọi super

Có thể override trực tiếp `init(ServletConfig)`, nhưng nếu kế thừa `GenericServlet` và bỏ qua `super.init(config)`, cấu hình có thể không được lưu trong Servlet. Khi đó các lời gọi như `getServletConfig()`, `getServletContext()` hoặc `getInitParameter()` có thể không hoạt động như mong đợi.

~~~java
@Override
public void init(ServletConfig config) throws ServletException {
    super.init(config);
    String mode = getInitParameter("mode");
}
~~~

Nếu không có lý do đặc biệt, override `init()` không tham số thường đơn giản và ít lỗi hơn.

### 2.2. Constructor không thay thế init()

Constructor chạy khi Java tạo object. Ở thời điểm đó, `ServletConfig` và `ServletContext` chưa được container truyền vào qua lifecycle callback.

Không nên đọc init parameter, truy cập ServletContext hoặc khởi tạo resource phụ thuộc cấu hình container trong constructor. Hãy dùng `init()` vì đây là điểm container đã cung cấp cấu hình cho Servlet.

Constructor nên nhẹ, không thực hiện I/O hoặc công việc có thể thất bại do dependency bên ngoài. Nếu constructor ném lỗi, container không thể hoàn tất việc tạo instance; lỗi này cũng khó được xử lý theo cơ chế Servlet initialization chuẩn.

## 3. ServletConfig và ServletContext

Hai đối tượng này có phạm vi khác nhau.

| Đối tượng | Phạm vi | Dùng cho |
|---|---|---|
| `ServletConfig` | Một khai báo Servlet | Tên Servlet, init parameter riêng và ServletContext |
| `ServletContext` | Một web application trong một JVM | Thông tin chung của ứng dụng, resource, attribute và logging |

### 3.1. Đọc cấu hình từ ServletConfig

`ServletConfig` cung cấp:

- `getServletName()`: tên Servlet.
- `getInitParameter(name)`: đọc một init parameter.
- `getInitParameterNames()`: liệt kê tên các parameter.
- `getServletContext()`: lấy ServletContext của web application.

`GenericServlet` cung cấp helper như `getServletName()`, `getInitParameter()` và `getServletContext()`, vì vậy Servlet kế thừa `HttpServlet` thường không cần gọi `getServletConfig()` cho các thao tác cơ bản.

### 3.2. Đọc dữ liệu dùng chung từ ServletContext

`ServletContext` đại diện cho web application hiện tại. Một Servlet có thể đọc các attribute do listener hoặc thành phần bootstrap của ứng dụng đặt vào context.

~~~java
@Override
public void init() throws ServletException {
    Object value = getServletContext().getAttribute("catalogService");

    if (!(value instanceof CatalogService)) {
        throw new ServletException(
            "catalogService has not been initialized"
        );
    }

    this.catalogService = (CatalogService) value;
}
~~~

Trong ví dụ, Servlet nhận service do thành phần bootstrap của ứng dụng tạo. Servlet không nên tự đóng service dùng chung trong `destroy()` nếu service đó thuộc quyền sở hữu của listener hoặc application context khác.

`ServletContext` không phải nơi thích hợp để lưu trạng thái riêng của từng request. Attribute ở cấp context có thể được nhiều Servlet và nhiều thread truy cập; nếu object mutable, cần thiết kế đồng bộ phù hợp.

## 4. Cấu hình init parameter

Init parameter là cấu hình gắn với một Servlet. Có thể khai báo trong `web.xml` hoặc annotation.

### 4.1. Khai báo bằng web.xml

Ví dụ dưới đây dùng Jakarta Servlet 6.0, phù hợp với Tomcat 10.1:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <servlet>
        <servlet-name>CatalogServlet</servlet-name>
        <servlet-class>com.example.web.CatalogServlet</servlet-class>
        <init-param>
            <param-name>pageSize</param-name>
            <param-value>50</param-value>
        </init-param>
        <init-param>
            <param-name>mode</param-name>
            <param-value>read-only</param-value>
        </init-param>
        <load-on-startup>1</load-on-startup>
    </servlet>
    <servlet-mapping>
        <servlet-name>CatalogServlet</servlet-name>
        <url-pattern>/catalog</url-pattern>
    </servlet-mapping>
</web-app>
~~~

Trong `init()`, đọc và xác thực giá trị:

~~~java
@Override
public void init() throws ServletException {
    String rawPageSize = getInitParameter("pageSize");
    String mode = getInitParameter("mode");

    if (rawPageSize == null) {
        throw new ServletException("Missing init parameter: pageSize");
    }

    try {
        this.pageSize = Integer.parseInt(rawPageSize);
    } catch (NumberFormatException ex) {
        throw new ServletException("pageSize must be an integer", ex);
    }

    if (pageSize <= 0 || pageSize > 500) {
        throw new ServletException("pageSize must be between 1 and 500");
    }

    this.readOnly = "read-only".equals(mode);
}
~~~

Không nên âm thầm dùng giá trị mặc định khi cấu hình sai nếu giá trị đó ảnh hưởng đến bảo mật hoặc nghiệp vụ. Hãy phân biệt parameter bắt buộc, parameter tùy chọn và giá trị mặc định hợp lệ.

### 4.2. Khai báo bằng annotation

Có thể khai báo Servlet và init parameter ngay trong class:

~~~java
import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet(
    name = "CatalogServlet",
    urlPatterns = "/catalog",
    loadOnStartup = 1,
    initParams = {
        @WebInitParam(name = "pageSize", value = "50"),
        @WebInitParam(name = "mode", value = "read-only")
    }
)
public class CatalogServlet extends HttpServlet {
    // ...
}
~~~

Thuộc tính `loadOnStartup` trong annotation nhận giá trị số nguyên. Giá trị mặc định là `-1`, nghĩa là Servlet không được yêu cầu khởi tạo eager theo cấu hình này.

### 4.3. Chọn web.xml hay annotation

`web.xml` phù hợp khi muốn quản lý deployment metadata tập trung hoặc cần thay đổi cấu hình mà không sửa source class. Annotation phù hợp khi muốn đặt mapping và cấu hình gần Servlet.

Không nên khai báo trùng lặp một cách tùy tiện. Khi annotation và deployment descriptor cùng tham gia cấu hình, metadata của ứng dụng có thể kết hợp hoặc bị điều khiển bởi thuộc tính như `metadata-complete`. Hãy xác định nguồn cấu hình có thẩm quyền và kiểm tra cấu hình hiệu lực của ứng dụng sau deploy.

Với Tomcat 9 và các phiên bản Servlet dùng namespace cũ, package API là `javax.servlet`. Tomcat 10 trở lên dùng namespace `jakarta.servlet`; không trộn class `javax` và `jakarta` trong cùng ứng dụng.

## 5. load-on-startup: eager loading và lazy loading

`load-on-startup` quyết định container có phải tạo và gọi `init()` cho Servlet trong quá trình khởi động web application hay có thể chờ đến khi Servlet được sử dụng.

### 5.1. Giá trị không âm: khởi tạo trong startup

Khi `load-on-startup` có giá trị là số nguyên không âm (`0` hoặc lớn hơn), container phải load và initialize Servlet trong lúc web application khởi động.

~~~xml
<load-on-startup>1</load-on-startup>
~~~

Kết quả:

- Class được load và instance được tạo trong startup.
- `init()` được gọi trong quá trình khởi động ứng dụng.
- Lỗi khởi tạo được phát hiện sớm hơn request đầu tiên.
- Request đầu tiên không phải chịu toàn bộ chi phí khởi tạo Servlet.

### 5.2. Giá trị âm hoặc không khai báo: lazy loading

Nếu giá trị âm hoặc không có phần tử `load-on-startup`, container được phép khởi tạo Servlet khi cần, thường là khi request đầu tiên được ánh xạ đến Servlet.

~~~xml
<load-on-startup>-1</load-on-startup>
~~~

Lợi ích:

- Giảm thời gian khởi động nếu Servlet ít được sử dụng.
- Tránh tạo ngay những dependency hoặc cache không cần thiết.
- Có thể giảm tài nguyên ban đầu của ứng dụng lớn.

Đổi lại, request đầu tiên có thể chậm do phải load class, tạo instance, kết nối dependency và chạy `init()`. Lỗi cấu hình hoặc dependency cũng chỉ xuất hiện khi Servlet được gọi lần đầu.

### 5.3. So sánh hai cách

| Tiêu chí | Eager (`>= 0`) | Lazy (âm hoặc bỏ trống) |
|---|---|---|
| Thời điểm init | Khi web application startup | Khi container cần Servlet |
| Thời gian startup | Có thể tăng | Thường thấp hơn |
| Độ trễ request đầu tiên | Thường thấp hơn | Có thể cao do init |
| Phát hiện lỗi | Sớm hơn trong startup | Có thể muộn, tại request đầu |
| Tài nguyên ban đầu | Tạo cả Servlet eager dù chưa dùng | Chỉ tạo khi cần |
| Phù hợp | Servlet quan trọng, cần warm-up hoặc fail-fast | Servlet hiếm dùng hoặc tốn tài nguyên |

Không có lựa chọn đúng cho mọi ứng dụng. Hãy chọn dựa trên mức độ quan trọng của Servlet, thời gian init, tải startup và yêu cầu readiness.

## 6. Thứ tự khởi tạo khi có nhiều Servlet

Nếu nhiều Servlet được cấu hình `load-on-startup` với giá trị không âm, container phải khởi tạo Servlet có giá trị thấp hơn trước Servlet có giá trị cao hơn.

~~~xml
<servlet>
    <servlet-name>HealthServlet</servlet-name>
    <servlet-class>com.example.HealthServlet</servlet-class>
    <load-on-startup>0</load-on-startup>
</servlet>
<servlet>
    <servlet-name>CatalogServlet</servlet-name>
    <servlet-class>com.example.CatalogServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
<servlet>
    <servlet-name>AdminServlet</servlet-name>
    <servlet-class>com.example.AdminServlet</servlet-class>
    <load-on-startup>2</load-on-startup>
</servlet>
~~~

Thứ tự là `HealthServlet`, `CatalogServlet`, rồi `AdminServlet`.

Nếu hai Servlet có cùng giá trị, container được quyền chọn thứ tự khởi tạo giữa chúng. Không dựa vào thứ tự khai báo trong file để tạo dependency ngầm giữa các Servlet có cùng giá trị.

### 6.1. Không dùng load-on-startup để thay thế application bootstrap

Giả sử `CatalogServlet.init()` cần một cache do `AdminServlet.init()` tạo. Nếu hai Servlet có giá trị load-on-startup giống nhau, thứ tự không được bảo đảm. Nếu đặt số khác nhau, dependency vẫn gắn chặt giữa hai Servlet và khó kiểm thử.

Thiết kế tốt hơn:

- Tạo service dùng chung ở một thành phần bootstrap rõ ràng.
- Dùng `ServletContextListener` hoặc cơ chế dependency injection của framework để quản lý application-level resource.
- Đưa service vào `ServletContext` hoặc container quản lý dependency.
- Servlet chỉ lấy dependency đã được chuẩn bị khi `init()`.

`ServletContextListener.contextInitialized()` được gọi trước khi các filter và Servlet của web application được khởi tạo. Đây là điểm phù hợp để chuẩn bị tài nguyên dùng chung; listener cần cleanup tương ứng trong `contextDestroyed()`.

## 7. init() nên làm gì?

`init()` là nơi chuẩn bị một Servlet instance trước khi nó phục vụ request. Công việc nên có thời hạn, có thể xác thực và có quyền sở hữu tài nguyên rõ ràng.

Những việc phù hợp:

- Đọc và xác thực init parameter.
- Lấy dependency đã được application bootstrap tạo.
- Tạo object helper hoặc cache riêng của Servlet.
- Chuẩn bị serializer, validator hoặc parser dùng chung.
- Mở resource mà chính Servlet sở hữu và có thể đóng trong `destroy()`.
- Thực hiện warm-up nhỏ, có giới hạn và đo được.

Những việc nên tránh:

- Chạy migration database hoặc batch lớn trong init.
- Chờ dịch vụ ngoài vô hạn.
- Tạo thread hoặc executor không có cơ chế shutdown.
- Giữ request, response, session hoặc dữ liệu người dùng trong field.
- Gọi API ngoài theo chuỗi dài làm startup không có giới hạn.
- Tự khởi tạo lại một service đã được application context quản lý.

### 7.1. Ví dụ Servlet có init an toàn

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet(
    name = "CatalogServlet",
    urlPatterns = "/catalog",
    loadOnStartup = 1,
    initParams = {
        @WebInitParam(name = "pageSize", value = "50")
    }
)
public class CatalogServlet extends HttpServlet {

    private int pageSize;
    private CatalogService catalogService;

    @Override
    public void init() throws ServletException {
        String rawPageSize = getInitParameter("pageSize");

        try {
            pageSize = Integer.parseInt(rawPageSize);
        } catch (RuntimeException ex) {
            throw new ServletException(
                "Invalid pageSize init parameter",
                ex
            );
        }

        if (pageSize < 1 || pageSize > 500) {
            throw new ServletException(
                "pageSize must be between 1 and 500"
            );
        }

        Object service =
            getServletContext().getAttribute("catalogService");

        if (!(service instanceof CatalogService)) {
            throw new ServletException(
                "catalogService is not available"
            );
        }

        catalogService = (CatalogService) service;
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        String category = request.getParameter("category");
        catalogService.writePage(category, pageSize, response);
    }
}
~~~

Trong ví dụ, `catalogService` là field dùng chung giữa các request. Service phải thread-safe hoặc tự quản lý đồng thời. `pageSize` được gán trong init và không thay đổi sau đó nên có thể xem là cấu hình bất biến của instance.

Servlet không đóng `catalogService` trong `destroy()` vì service được lấy từ `ServletContext` và được giả định thuộc quyền sở hữu của application bootstrap. Nếu Servlet tự tạo resource, nó phải đóng resource đó trong `destroy()`.

## 8. Lỗi trong init() và trạng thái ứng dụng

Nếu `init()` ném `ServletException` hoặc lỗi khởi tạo không thể phục hồi, Servlet không đạt trạng thái sẵn sàng để xử lý request. Tomcat ghi nhận lỗi trong log và không thể phục vụ request bằng instance khởi tạo thất bại.

Không nên bắt exception rồi bỏ qua:

~~~java
@Override
public void init() {
    try {
        connectToRequiredService();
    } catch (Exception ex) {
        // Sai: bỏ qua lỗi, Servlet vẫn có thể được xem là đã init.
    }
}
~~~

Nếu dependency bắt buộc không sẵn sàng, hãy ném `ServletException` để báo initialization thất bại:

~~~java
@Override
public void init() throws ServletException {
    try {
        initializeRequiredClient();
    } catch (Exception ex) {
        throw new ServletException(
            "Cannot initialize required client",
            ex
        );
    }
}
~~~

### 8.1. UnavailableException

Servlet API có `UnavailableException` để biểu thị Servlet tạm thời hoặc vĩnh viễn không thể phục vụ. Container có thể dùng thông tin này để xử lý request đến Servlet trong thời gian unavailable.

Có thể dùng khi Servlet có một điều kiện không sẵn sàng được xác định rõ. Không nên dùng nó để che giấu lỗi cấu hình hoặc dependency bắt buộc bị hỏng ngay từ startup.

### 8.2. Init thất bại có làm toàn bộ Tomcat dừng không?

Không nên mặc định một Servlet init thất bại sẽ luôn làm toàn bộ JVM Tomcat dừng. Phạm vi lỗi phụ thuộc lifecycle của Context, cách triển khai và cơ chế quản lý ứng dụng. Hãy xác minh:

- Log startup có ghi lỗi khởi tạo Servlet hay không.
- Context có đạt trạng thái sẵn sàng hay không.
- Servlet nào đang unavailable.
- Health endpoint có phát hiện chức năng thiết yếu không hoạt động hay không.
- Readiness của node có cho phép load balancer gửi traffic hay không.

Với ứng dụng production, cần có health/readiness check ở cấp ứng dụng. Chỉ việc Tomcat process đang chạy không chứng minh mọi Servlet quan trọng đã khởi tạo thành công.

## 9. init(), destroy() và quyền sở hữu resource

Nếu Servlet tự tạo resource trong `init()`, nó cần đóng resource trong `destroy()`. Quyền sở hữu phải rõ ràng để tránh đóng hai lần hoặc bỏ quên resource.

~~~java
public class InventoryServlet extends HttpServlet {

    private InventoryClient client;

    @Override
    public void init() throws ServletException {
        try {
            this.client = InventoryClient.connect(
                getInitParameter("endpoint")
            );
        } catch (Exception ex) {
            throw new ServletException(
                "Cannot create inventory client",
                ex
            );
        }
    }

    @Override
    public void destroy() {
        if (client != null) {
            client.close();
        }
    }
}
~~~

Ví dụ này giả định client thuộc quyền sở hữu riêng của Servlet. Nếu client được chia sẻ trong toàn ứng dụng, việc đóng nên do thành phần đã tạo client thực hiện.

`destroy()` được container gọi khi Servlet bị unload trong lifecycle bình thường. Nếu JVM bị kill cưỡng bức hoặc máy chủ mất điện, không thể dựa vào callback này để bảo đảm cleanup.

### 9.1. Không tạo executor mà quên shutdown

Nếu `init()` tạo `ExecutorService`, `Timer`, scheduler hoặc thread riêng, `destroy()` hoặc listener sở hữu tài nguyên đó phải yêu cầu dừng và chờ có giới hạn. Task cần phản ứng với interrupt và có timeout cho I/O.

Đối với executor dùng chung toàn ứng dụng, quản lý bằng `ServletContextListener` thường rõ ràng hơn việc để từng Servlet tự tạo pool riêng.

## 10. Tác động của eager loading đến startup và vận hành

Khi có nhiều Servlet eager, tổng thời gian startup có thể tăng đáng kể. Nếu mỗi `init()` gọi database, HTTP service, đọc file lớn hoặc warm-up cache, các tác vụ này có thể cộng dồn hoặc tạo burst lên hệ thống phụ thuộc.

Ví dụ:

| Servlet | Công việc trong init | Thời gian đo |
|---|---|---:|
| HealthServlet | Kiểm tra cấu hình và tạo helper | 20 ms |
| CatalogServlet | Chuẩn bị cache nhỏ | 300 ms |
| SearchServlet | Kết nối search backend | 1.200 ms |
| ReportServlet | Nạp metadata báo cáo | 800 ms |

Tổng thời gian thực tế phụ thuộc thứ tự và mức độ tuần tự/đồng thời của container cùng các dependency. Không nên cộng số liệu một cách máy móc để dự đoán startup; hãy đo trên môi trường tương tự production.

### 10.1. Những nguyên tắc giảm startup time

- Chỉ eager-load Servlet cần sẵn sàng ngay khi ứng dụng được nhận traffic.
- Đặt timeout cho kết nối và warm-up.
- Không tải toàn bộ dữ liệu lớn nếu có thể nạp theo nhu cầu.
- Dùng cache warm-up có giới hạn và có thể quan sát.
- Tránh nhiều Servlet đồng thời tạo connection hoặc gọi API ngoài theo burst.
- Đưa công việc dài sang job hoặc quy trình riêng.
- Ghi log thời gian init của từng Servlet và dependency.

### 10.2. Readiness phải theo trạng thái thực tế

Nếu một Servlet quan trọng được lazy-load, health check có thể trả OK trước khi Servlet đó từng được khởi tạo. Khi request thật đầu tiên đến, init mới chạy và có thể thất bại.

Nếu chức năng đó là điều kiện bắt buộc để nhận traffic, hãy cân nhắc eager-load hoặc chủ động warm-up và kiểm tra readiness. Nếu là chức năng phụ, lazy-load có thể phù hợp hơn.

Readiness nên thể hiện ứng dụng có thể xử lý nhóm request quan trọng, không chỉ thể hiện Tomcat đã mở cổng HTTP.

## 11. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Request đầu tiên rất chậm | Servlet lazy-load và init tốn thời gian | Kiểm tra log init và latency request đầu |
| Tomcat startup chậm | Quá nhiều Servlet eager hoặc init gọi dependency chậm | Đo thời gian từng init và startup log |
| Servlet không nhận init parameter | Sai tên parameter hoặc khai báo nhầm phạm vi | Kiểm tra `servlet-name`, `init-param` và `ServletConfig` |
| getServletContext() trả null hoặc lỗi | Override `init(ServletConfig)` mà không gọi `super.init(config)` | Kiểm tra override và gọi super |
| Servlet init thất bại | Cấu hình sai, dependency không sẵn sàng hoặc exception bị ném | Đọc root cause trong Catalina/application log |
| Hai Servlet khởi tạo sai thứ tự mong đợi | Cùng giá trị load-on-startup hoặc phụ thuộc ngầm | Dùng giá trị riêng nếu cần thứ tự, tốt hơn là chuyển dependency sang bootstrap |
| Request đồng thời gây lỗi dữ liệu | Field mutable trong Servlet không thread-safe | Kiểm tra shared state và thread dump |
| Resource bị tạo nhiều lần sau reload | Resource không được đóng hoặc bootstrap tạo trùng | Kiểm tra init/destroy và owner |
| Tomcat chạy nhưng API quan trọng lỗi | Init thất bại hoặc lazy Servlet chưa được khởi tạo | Kiểm tra Context state, log và readiness |
| Startup tạo burst lên database | Nhiều Servlet cùng eager-load và mở pool/client | Giới hạn warm-up, connection và tốc độ gọi dependency |

### 11.1. Log thời gian init

Có thể ghi thời gian trong `init()` để xác định Servlet nào làm startup chậm:

~~~java
@Override
public void init() throws ServletException {
    long startedAt = System.nanoTime();

    try {
        initializeDependencies();
    } finally {
        long elapsedMillis =
            (System.nanoTime() - startedAt) / 1_000_000;

        getServletContext().log(
            "CatalogServlet init took " + elapsedMillis + " ms"
        );
    }
}
~~~

Nếu init thất bại, log thời gian vẫn hữu ích để xác định phần chuẩn bị đã mất bao lâu. Không ghi secret, token hoặc dữ liệu nhạy cảm vào log.

### 11.2. Kiểm tra cấu hình hiệu lực

Khi dùng annotation và `web.xml`, hãy kiểm tra:

- Servlet có được scan annotation không.
- `metadata-complete` có vô hiệu hóa annotation scanning hay không.
- `servlet-name` trong mapping có khớp khai báo không.
- Init parameter nằm đúng trong phần tử Servlet tương ứng không.
- `load-on-startup` là giá trị số nguyên không âm nếu muốn eager-load.
- Ứng dụng dùng đúng namespace `jakarta.servlet` hoặc `javax.servlet` theo phiên bản Tomcat.

Có thể dùng Tomcat Manager hoặc JMX để quan sát trạng thái Context và các component nếu môi trường đã cấu hình công cụ quản trị an toàn. Không bật hoặc công khai giao diện quản trị chỉ để kiểm tra một lỗi đơn giản.

## 12. Bài lab: so sánh eager loading và lazy loading

Mục tiêu là quan sát thời điểm `init()` chạy, độ trễ request đầu tiên và ảnh hưởng đến startup.

### Bước 1: Tạo hai Servlet

Tạo `EagerServlet` với `loadOnStartup = 1` và `LazyServlet` với `loadOnStartup = -1`. Mỗi Servlet ghi timestamp khi bắt đầu và kết thúc `init()`.

~~~java
@WebServlet(urlPatterns = "/eager", loadOnStartup = 1)
public class EagerServlet extends HttpServlet {
    @Override
    public void init() throws ServletException {
        getServletContext().log("EagerServlet init");
        simulateWarmup();
    }
}
~~~

~~~java
@WebServlet(urlPatterns = "/lazy", loadOnStartup = -1)
public class LazyServlet extends HttpServlet {
    @Override
    public void init() throws ServletException {
        getServletContext().log("LazyServlet init");
        simulateWarmup();
    }
}
~~~

Trong lab, `simulateWarmup()` chỉ nên chờ một khoảng thời gian ngắn có kiểm soát. Không dùng sleep hoặc tải dữ liệu lớn trong ứng dụng production.

### Bước 2: Khởi động Tomcat

Deploy ứng dụng và quan sát log:

- `EagerServlet init` xuất hiện trong quá trình startup.
- `LazyServlet init` chưa xuất hiện nếu chưa có request ánh xạ đến Servlet.

Ghi lại thời gian Tomcat và Context hoàn tất startup.

### Bước 3: Gọi request đầu tiên

Gọi `/eager` và `/lazy`:

- Request `/eager` không phải khởi tạo Servlet nếu init đã hoàn tất.
- Request `/lazy` kích hoạt init trước khi Servlet xử lý request đầu tiên.
- So sánh latency của hai request.

### Bước 4: Thử lỗi cấu hình

Đổi một init parameter thành giá trị không hợp lệ và cho `init()` kiểm tra giá trị đó.

- Với eager Servlet, quan sát lỗi xuất hiện khi deploy/startup.
- Với lazy Servlet, quan sát lỗi chỉ xuất hiện khi request đầu tiên kích hoạt Servlet.
- Kiểm tra log, trạng thái ứng dụng và response thực tế.

### Bước 5: Thử nhiều Servlet có thứ tự

Tạo ba Servlet eager với `load-on-startup` lần lượt là 0, 1 và 2. Ghi log timestamp và xác minh thứ tự. Sau đó đặt hai Servlet cùng giá trị và không giả định thứ tự giữa chúng.

### Bước 6: Ghi kết quả

| Chỉ số | Eager Servlet | Lazy Servlet |
|---|---|---|
| Thời điểm init | Startup | Request đầu tiên |
| Ảnh hưởng startup | Có | Thường không |
| Latency request đầu | Thường thấp hơn | Có thể cao hơn |
| Thời điểm phát hiện lỗi init | Sớm | Khi được gọi |

## 13. Checklist trước khi đưa Servlet vào production

- Servlet có constructor nhẹ và không phụ thuộc ServletConfig chưa được cấp?
- `init()` có xác thực tất cả init parameter bắt buộc?
- Giá trị cấu hình có giới hạn hợp lệ và thông báo lỗi rõ ràng?
- Đã chọn eager hay lazy theo yêu cầu startup và first-request latency?
- Các giá trị `load-on-startup` có thứ tự rõ ràng khi cần?
- Dependency dùng chung được bootstrap trước khi Servlet cần đến?
- Resource do Servlet sở hữu có được đóng trong `destroy()`?
- Executor và thread nền có lifecycle shutdown riêng?
- Field được dùng chung giữa các request có thread-safe?
- Init có timeout cho I/O và không tạo startup burst?
- Readiness check có phản ánh khả năng phục vụ chức năng quan trọng?
- Đã kiểm tra log startup, init duration và lỗi khi deploy/reload?

## 14. Kết quả cần đạt sau bài học

Sau khi hoàn thành bài này, người học cần có thể:

- Mô tả cách Tomcat tạo Servlet instance và gọi `init(ServletConfig)`.
- Phân biệt constructor, `init()`, `service()` và `destroy()`.
- Giải thích vai trò của `ServletConfig` và `ServletContext`.
- Khai báo init parameter bằng `web.xml` và annotation.
- Phân biệt eager loading và lazy loading.
- Áp dụng quy tắc thứ tự `load-on-startup` và không dựa vào thứ tự khi các giá trị bằng nhau.
- Xử lý lỗi init, `UnavailableException` và readiness của ứng dụng.
- Quản lý resource theo quyền sở hữu và thiết kế Servlet an toàn khi nhiều request đồng thời.
- Đo thời gian khởi tạo và tối ưu startup của Tomcat.

## Tài liệu tham khảo

- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): quy định lifecycle, deployment descriptor, annotation và startup behavior.
- [Jakarta Servlet API – Servlet](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servlet): `init`, `service` và `destroy`.
- [Jakarta Servlet API – ServletConfig](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servletconfig): tên Servlet, init parameter và ServletContext.
- [Jakarta Servlet API – GenericServlet](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/genericservlet): triển khai mặc định của `init(ServletConfig)` và helper method.
- [Apache Tomcat 10.1 – Application Developer's Guide](https://tomcat.apache.org/tomcat-10.1-doc/appdev/): hướng dẫn phát triển và triển khai web application trên Tomcat.
- [Apache Tomcat 10.1 – Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): cấu hình Context và triển khai ứng dụng.

