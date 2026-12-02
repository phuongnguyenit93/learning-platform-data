# ServletContainerInitializer và khám phá thành phần

**ServletContainerInitializer (SCI)** là cơ chế khởi tạo ứng dụng web được chuẩn hóa từ Servlet 3.0. Nó cho phép thư viện hoặc framework tham gia vào quá trình khởi động một web application, khám phá các lớp mà ứng dụng cung cấp và đăng ký Servlet, Filter, Listener hoặc cấu hình khác bằng API của ServletContext.

Trong Tomcat, SCI là một phần của quá trình khởi tạo Context. Tomcat tìm các implementation được khai báo theo cơ chế Java Service Provider, xử lý thông tin khám phá lớp nếu SCI dùng **@HandlesTypes**, rồi gọi phương thức **onStartup** trước khi ứng dụng bắt đầu nhận request.

Cơ chế này là nền tảng cho nhiều framework Java web. Thay vì yêu cầu người phát triển khai báo mọi thành phần bằng tay trong web.xml, thư viện có thể tự phát hiện extension và đăng ký các thành phần cần thiết khi ứng dụng được triển khai.

## 1. SCI giải quyết vấn đề gì?

Trước Servlet 3.0, ứng dụng thường khai báo Servlet, Filter và Listener trực tiếp trong **WEB-INF/web.xml**. Cách này dễ hiểu và có thể kiểm soát tập trung, nhưng thư viện muốn tích hợp vào ứng dụng thường phải yêu cầu người dùng thêm nhiều đoạn XML.

Khi ứng dụng sử dụng nhiều framework, descriptor có thể trở nên dài và phụ thuộc chặt vào từng thư viện:

~~~xml
<servlet>
    <servlet-name>frameworkServlet</servlet-name>
    <servlet-class>
        com.example.framework.FrameworkServlet
    </servlet-class>
</servlet>

<servlet-mapping>
    <servlet-name>frameworkServlet</servlet-name>
    <url-pattern>/app/*</url-pattern>
</servlet-mapping>

<listener>
    <listener-class>
        com.example.framework.FrameworkContextListener
    </listener-class>
</listener>
~~~

SCI cho phép thư viện tự đăng ký những thành phần cần thiết trong giai đoạn khởi động. Ứng dụng chỉ cần đưa thư viện vào classpath và để container khám phá provider theo quy tắc của Servlet.

Các lợi ích chính:

- Giảm cấu hình XML lặp lại giữa các ứng dụng.
- Cho phép framework tích hợp với servlet container mà không cần người dùng biết toàn bộ chi tiết khởi tạo.
- Hỗ trợ khám phá extension class theo interface, superclass hoặc annotation.
- Đăng ký Servlet, Filter và Listener bằng API có kiểu dữ liệu rõ ràng.
- Cho phép thư viện đóng gói cơ chế bootstrap cùng với chính thư viện đó.

SCI không thay thế toàn bộ web.xml. Descriptor vẫn hữu ích khi cần cấu hình tường minh, dễ kiểm tra và quản lý theo ứng dụng. Một ứng dụng có thể kết hợp web.xml, annotations, web fragments và SCI.

## 2. SCI nằm ở đâu trong kiến trúc khởi động Tomcat?

Tomcat quản lý mỗi web application bằng một Context và classloader riêng. Khi triển khai ứng dụng, container cần chuẩn bị classpath, đọc deployment metadata, khám phá thành phần và hoàn tất quá trình khởi tạo trước khi nhận request.

Luồng khái quát:

~~~mermaid
flowchart TD
    Deploy["Deploy WAR / web application"]
    Context["Tạo Context và Webapp ClassLoader"]
    Scan["Quét metadata và JAR theo cấu hình"]
    Discover["Khám phá SCI qua Service Provider"]
    Types["Tìm lớp phù hợp với @HandlesTypes"]
    Startup["Gọi ServletContainerInitializer.onStartup"]
    Register["Đăng ký Servlet / Filter / Listener"]
    Listeners["Khởi tạo ServletContextListener"]
    Components["Khởi tạo Filter và Servlet theo vòng đời"]
    Ready["Context sẵn sàng nhận request"]

    Deploy --> Context
    Context --> Scan
    Scan --> Discover
    Discover --> Types
    Types --> Startup
    Startup --> Register
    Register --> Listeners
    Listeners --> Components
    Components --> Ready
~~~

Đây là mô hình khái niệm của quá trình khởi tạo. Chi tiết nội bộ, cách quét JAR và thứ tự một số bước có thể khác theo phiên bản Tomcat và cấu hình triển khai.

Điểm quan trọng là **onStartup được gọi trong giai đoạn khởi tạo ứng dụng, trước khi các ServletContextListener được gọi**. Vì vậy, SCI có thể đăng ký Listener và các thành phần khác để container sử dụng trong những bước khởi tạo tiếp theo.

Các SCI được gọi theo cơ chế của container. Không nên giả định thứ tự giữa nhiều SCI implementation là ổn định nếu ứng dụng không có một cơ chế điều phối riêng.

## 3. Cơ chế Service Provider dùng để tìm SCI

SCI được phát hiện thông qua Java Service Provider mechanism. Một thư viện cung cấp SCI cần có:

1. Một class triển khai **ServletContainerInitializer**.
2. Một file provider trong thư mục **META-INF/services**.
3. Tên class đầy đủ trong file provider.
4. Các dependency cần thiết để class SCI có thể được nạp và khởi tạo.

### 3.1. Khai báo provider file

Với ứng dụng dùng Jakarta Servlet API, tên file là:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

Nội dung file chứa tên đầy đủ của class triển khai:

~~~text
com.example.bootstrap.HealthCheckInitializer
~~~

Đây là file văn bản, mỗi provider được khai báo bằng tên class. Không đặt XML hoặc tên class đơn giản thiếu package vào file này.

Một thư viện có thể đóng gói provider file ngay trong JAR:

~~~text
health-bootstrap.jar
├── com/
│   └── example/
│       └── bootstrap/
│           └── HealthCheckInitializer.class
└── META-INF/
    └── services/
        └── jakarta.servlet.ServletContainerInitializer
~~~

Khi JAR nằm trong classpath của web application, container có thể khám phá SCI theo cơ chế pluggability của Servlet.

### 3.2. Khác biệt giữa Tomcat 9 và Tomcat 10+

Tomcat 9 sử dụng Servlet API thuộc namespace **javax.servlet**. Tomcat 10 trở lên sử dụng namespace **jakarta.servlet**.

| Dòng Tomcat | Interface SCI | Provider file |
|---|---|---|
| Tomcat 9 | javax.servlet.ServletContainerInitializer | META-INF/services/javax.servlet.ServletContainerInitializer |
| Tomcat 10.1 | jakarta.servlet.ServletContainerInitializer | META-INF/services/jakarta.servlet.ServletContainerInitializer |
| Tomcat 11 | jakarta.servlet.ServletContainerInitializer | META-INF/services/jakarta.servlet.ServletContainerInitializer |

Một SCI được biên dịch với **javax.servlet.ServletContainerInitializer** không tự động tương thích với container yêu cầu **jakarta.servlet.ServletContainerInitializer**. Khi chuyển ứng dụng hoặc thư viện từ Tomcat 9 sang Tomcat 10+, cần dùng phiên bản dependency đã chuyển đổi sang Jakarta namespace hoặc build lại thư viện tương thích.

Tên provider file cũng phải đúng namespace. Khai báo nhầm tên file có thể khiến container không tìm thấy implementation dù class đã nằm trong JAR.

## 4. ServletContainerInitializer interface

SCI là một interface trong Servlet API:

~~~java
public interface ServletContainerInitializer {
    void onStartup(
            Set<Class<?>> classes,
            ServletContext ctx
    ) throws ServletException;
}
~~~

Hai tham số có vai trò khác nhau:

- **classes** là tập các class phù hợp với khai báo **@HandlesTypes** trên implementation SCI. Nếu không có class nào phù hợp, giá trị có thể là null.
- **ctx** là ServletContext của web application đang được khởi tạo. SCI dùng đối tượng này để đăng ký thành phần và cấu hình ứng dụng.

Container tạo và gọi SCI theo cơ chế khởi tạo của nó. Implementation cần có khả năng được Service Provider mechanism nạp và khởi tạo; provider class nên là class public, có constructor không tham số theo yêu cầu của cơ chế provider.

Một SCI có thể được dùng cho nhiều web application. Mỗi application có ServletContext và classloader riêng, vì vậy không nên giữ dữ liệu riêng của một Context trong static mutable field của SCI.

### 4.1. Một implementation tối giản

~~~java
package com.example.bootstrap;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;

import java.util.Set;

public class HealthCheckInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> classes,
            ServletContext context
    ) throws ServletException {

        context.log("HealthCheckInitializer started");

        if (classes == null || classes.isEmpty()) {
            context.log("No matching extension classes found");
            return;
        }

        for (Class<?> type : classes) {
            context.log("Discovered type: " + type.getName());
        }
    }
}
~~~

Implementation trên chỉ ghi nhận các class được khám phá. Nó chưa đăng ký Servlet hay Filter.

Nếu SCI cần thực hiện bootstrap cho ứng dụng, có thể dùng ServletContext để thêm các thành phần trong giai đoạn này.

## 5. @HandlesTypes và khám phá class

**@HandlesTypes** cho container biết SCI quan tâm đến những class nào. Annotation này được đặt trên class triển khai SCI.

Có hai cách khám phá phổ biến:

- Tìm các class có quan hệ kế thừa hoặc triển khai một type được chỉ định.
- Tìm các class được đánh dấu bằng một annotation được chỉ định.

### 5.1. Khám phá implementation của interface

Giả sử thư viện định nghĩa interface extension:

~~~java
package com.example.health;

public interface HealthCheck {
    String name();
    boolean isHealthy();
}
~~~

Các module của ứng dụng có thể cung cấp implementation:

~~~java
package com.example.orders;

import com.example.health.HealthCheck;

public class DatabaseHealthCheck implements HealthCheck {

    @Override
    public String name() {
        return "database";
    }

    @Override
    public boolean isHealthy() {
        return true;
    }
}
~~~

SCI khai báo muốn nhận các class triển khai HealthCheck:

~~~java
@HandlesTypes(HealthCheck.class)
public class HealthCheckInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> classes,
            ServletContext context
    ) throws ServletException {

        if (classes == null) {
            context.log("No HealthCheck implementations found");
            return;
        }

        for (Class<?> type : classes) {
            context.log("HealthCheck candidate: " + type.getName());
        }
    }
}
~~~

Container quét classpath của ứng dụng theo cơ chế pluggability và cung cấp tập class phù hợp cho SCI.

Không nên giả định mọi phần tử trong Set đều là class cụ thể có thể khởi tạo trực tiếp. Tập kết quả có thể chứa interface hoặc abstract class phù hợp với quan hệ type. Nếu cần tạo instance, SCI phải kiểm tra modifier, constructor, dependency và quy tắc khởi tạo của framework.

### 5.2. Khám phá class bằng annotation

Một thư viện có thể định nghĩa annotation:

~~~java
package com.example.health;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface AutoHealthCheck {
}
~~~

Ứng dụng đánh dấu class:

~~~java
@AutoHealthCheck
public class DatabaseHealthCheck {
    // Implementation
}
~~~

SCI khai báo:

~~~java
@HandlesTypes(AutoHealthCheck.class)
public class HealthCheckInitializer
        implements ServletContainerInitializer {
    // onStartup(...)
}
~~~

Container sẽ tìm các class được đánh dấu bằng annotation được chỉ định và chuyển kết quả cho SCI.

Để annotation được phát hiện trong runtime, cần cấu hình retention phù hợp. Với ví dụ trên, **RetentionPolicy.RUNTIME** cho phép metadata hiện diện khi container thực hiện khám phá.

### 5.3. Xử lý Set<Class<?>> an toàn

Một số nguyên tắc khi xử lý kết quả:

- Kiểm tra null trước khi duyệt.
- Không giả định thứ tự phần tử trong Set.
- Kiểm tra interface và abstract class trước khi tạo instance.
- Kiểm tra class có thể truy cập và có dependency cần thiết.
- Tránh khởi tạo extension tùy tiện nếu framework có lifecycle riêng.
- Nếu cần thứ tự xác định, sắp xếp class theo tên hoặc theo metadata ưu tiên của ứng dụng.
- Không giữ reference tới classloader của ứng dụng trong static field dùng chung giữa các Context.

Ví dụ sắp xếp tên class để log ổn định:

~~~java
List<String> names = new ArrayList<>();

if (classes != null) {
    for (Class<?> type : classes) {
        names.add(type.getName());
    }
}

Collections.sort(names);

for (String name : names) {
    context.log("Discovered: " + name);
}
~~~

Việc sắp xếp chỉ giúp kết quả xử lý hoặc log có thứ tự ổn định. Nó không làm thay đổi thứ tự gọi các SCI implementation của container.

## 6. Đăng ký Servlet bằng ServletContext

SCI có thể đăng ký Servlet theo chương trình bằng **ServletContext.addServlet**.

Ví dụ:

~~~java
ServletRegistration.Dynamic registration =
        context.addServlet(
                "healthServlet",
                HealthServlet.class
        );

if (registration == null) {
    context.log("healthServlet already exists");
} else {
    registration.setLoadOnStartup(1);
    registration.addMapping("/internal/health");
}
~~~

Một số thao tác cấu hình thường dùng:

| API | Mục đích |
|---|---|
| addServlet(name, class) | Đăng ký Servlet theo class |
| addServlet(name, instance) | Đăng ký Servlet instance |
| addServlet(name, className) | Đăng ký bằng tên class |
| setLoadOnStartup(value) | Đặt thứ tự khởi tạo sớm |
| setInitParameter(name, value) | Cấu hình init parameter |
| setAsyncSupported(true) | Cho phép Servlet hỗ trợ async |
| addMapping(patterns...) | Ánh xạ URL pattern |
| setMultipartConfig(config) | Cấu hình multipart upload |
| setServletSecurity(element) | Cấu hình security constraint cho mapping |

### 6.1. Xử lý tên Servlet bị trùng

Nếu tên Servlet đã tồn tại, **addServlet** có thể trả về null. SCI cần kiểm tra kết quả thay vì giả định đăng ký luôn thành công.

Không nên tự ý thay đổi Servlet đã được ứng dụng khai báo trong web.xml nếu không có thiết kế tích hợp rõ ràng.

### 6.2. Xử lý mapping xung đột

**addMapping** trả về tập URL pattern đang xung đột với mapping đã tồn tại:

~~~java
Set<String> conflicts =
        registration.addMapping("/internal/health");

if (!conflicts.isEmpty()) {
    throw new ServletException(
            "Health servlet mapping conflicts: " + conflicts
    );
}
~~~

Nếu có xung đột, hãy quyết định rõ thành phần nào sở hữu URL pattern. Không nên bỏ qua kết quả trả về vì Servlet có thể không nhận được mapping mong muốn.

## 7. Đăng ký Filter và Listener

SCI cũng có thể thêm Filter và Listener vào ứng dụng.

### 7.1. Đăng ký Filter

~~~java
FilterRegistration.Dynamic filter =
        context.addFilter(
                "requestIdFilter",
                RequestIdFilter.class
        );

if (filter != null) {
    filter.setAsyncSupported(true);
    filter.addMappingForUrlPatterns(
            EnumSet.of(DispatcherType.REQUEST),
            false,
            "/*"
    );
}
~~~

Filter có thể áp dụng cho URL pattern hoặc servlet name. Các dispatcher type như REQUEST, FORWARD, INCLUDE, ERROR và ASYNC quyết định loại dispatch nào kích hoạt Filter.

Tham số **isMatchAfter** trong addMappingForUrlPatterns ảnh hưởng vị trí mapping mới so với các mapping đã khai báo trong descriptor. Cần đọc API và xác định thứ tự Filter mong muốn, đặc biệt khi có Filter xác thực, phân quyền và logging.

### 7.2. Đăng ký Listener

Ví dụ:

~~~java
context.addListener(
        ApplicationLifecycleListener.class
);
~~~

Listener có thể nhận các sự kiện như khởi tạo/hủy ServletContext, tạo/hủy session hoặc request lifecycle tùy interface triển khai.

SCI được gọi trước các ServletContextListener. Vì vậy, nó có thể đăng ký listener để container gọi trong quá trình hoàn tất khởi tạo Context.

### 7.3. Các giới hạn về thời điểm đăng ký

Các API đăng ký thành phần chỉ được dùng trong giai đoạn cấu hình ứng dụng mà Servlet specification cho phép. Sau khi ServletContext đã khởi tạo xong, việc thêm Servlet, Filter hoặc Listener sẽ không còn hợp lệ và có thể ném IllegalStateException.

Không nên lưu ServletContext rồi gọi addServlet từ một request đang chạy. SCI cần hoàn tất đăng ký trong onStartup.

## 8. SCI, web.xml, annotations và web-fragment.xml

Đây là các cơ chế metadata khác nhau nhưng có thể cùng tham gia quá trình cấu hình một ứng dụng.

| Cơ chế | Vị trí | Cách hoạt động |
|---|---|---|
| web.xml | WEB-INF/web.xml | Khai báo deployment metadata tường minh |
| Annotations | Trên class ứng dụng | Container khám phá annotation theo Servlet specification |
| web-fragment.xml | META-INF/web-fragment.xml trong thư viện | Thư viện đóng góp metadata cho web application |
| SCI | META-INF/services/... | Container khám phá provider và gọi onStartup |
| @HandlesTypes | Trên SCI implementation | Yêu cầu container tìm các class phù hợp |

### 8.1. SCI không phải web-fragment.xml

Một JAR có thể chứa web-fragment.xml nhưng không có SCI. Một JAR khác có thể chứa SCI provider file nhưng không có web-fragment.xml.

Hai cơ chế giải quyết các nhu cầu khác nhau:

- web-fragment.xml đóng góp deployment metadata.
- SCI thực thi logic bootstrap bằng Java code.

Framework có thể dùng cả hai để cung cấp cấu hình mặc định và đăng ký các thành phần cần thiết.

### 8.2. SCI không đồng nghĩa với annotation scanning

Annotation như **@WebServlet**, **@WebFilter** và **@WebListener** có thể được container khám phá theo quy tắc Servlet.

SCI lại được phát hiện bằng Service Provider mechanism. Nếu SCI dùng @HandlesTypes, container còn thực hiện khám phá class theo type hoặc annotation mà SCI chỉ định.

Do đó, việc không thấy @WebServlet có hiệu lực và việc SCI không được gọi có thể là hai lỗi khác nhau. Cần kiểm tra đúng cơ chế tương ứng.

### 8.3. metadata-complete và ordering

Thuộc tính **metadata-complete** trong web.xml và phần tử **absolute-ordering** ảnh hưởng quá trình xử lý metadata, annotations hoặc web fragments theo quy tắc Servlet specification.

Không nên xem các thuộc tính này như một công tắc chung tắt mọi cơ chế bootstrap. SCI provider discovery là một cơ chế riêng; khi ứng dụng có cấu hình ordering hoặc tối ưu quét JAR, cần kiểm tra tài liệu Servlet và Tomcat đúng phiên bản để xác định chính xác JAR nào được xử lý.

## 9. Tomcat khám phá SCI và quét JAR như thế nào?

Trong Tomcat, việc khám phá thành phần liên quan đến classloader của web application và cơ chế quét JAR.

Các nguồn quan trọng:

- **WEB-INF/classes**: class và resource trực tiếp của ứng dụng.
- **WEB-INF/lib**: các JAR được đóng gói cùng WAR.
- **Container classpath**: các thư viện và thành phần do Tomcat cung cấp.
- **META-INF/services**: provider resource của Java Service Provider mechanism.
- **META-INF/web-fragment.xml**: deployment fragment trong thư viện web.
- Class metadata cần thiết cho @HandlesTypes và annotation discovery.

Tomcat sử dụng cơ chế JarScanner và JarScanFilter để quản lý việc quét JAR cho các mục đích như pluggability và TLD scanning.

### 9.1. Pluggability scan

Pluggability scan liên quan đến việc tìm metadata và thành phần tích hợp theo Servlet, trong đó có SCI và web fragments.

Nếu một thư viện cần SCI nhưng JAR bị loại khỏi phạm vi quét, initializer có thể không được phát hiện như mong đợi. Cần kiểm tra danh sách JAR được scan/skip và log khởi động.

### 9.2. TLD scan

JSP tag library sử dụng TLD metadata. Việc quét TLD có mục đích khác với pluggability scan.

Không nên tắt mọi JAR scan chỉ để giảm thời gian startup nếu ứng dụng còn phụ thuộc vào JSP tag library, SCI hoặc web fragments.

### 9.3. JarScanFilter và tối ưu startup

Tomcat cho phép cấu hình các bộ lọc quét JAR. Tùy phiên bản, có thể dùng các thuộc tính liên quan đến JAR được bỏ qua hoặc bắt buộc quét cho từng loại scan.

Trước khi thay đổi danh sách scan:

1. Xác định JAR nào cung cấp SCI hoặc web fragment.
2. Xác định JAR nào chứa TLD cần thiết cho JSP.
3. Kiểm tra cấu hình JarScanner/JarScanFilter của Context.
4. Kiểm tra các thuộc tính scan trong cấu hình Tomcat.
5. Thử deploy và kiểm tra log để xác nhận thành phần vẫn được khám phá.
6. So sánh thời gian startup trước và sau thay đổi.

Không nên sao chép một danh sách skip rộng từ môi trường khác mà chưa xác định dependency của ứng dụng. Việc loại nhầm một JAR có thể khiến framework không đăng ký Servlet hoặc Filter.

## 10. Ví dụ hoàn chỉnh: tự động đăng ký Health Servlet

Ví dụ sau sử dụng Jakarta Servlet API và phù hợp với ứng dụng nhắm đến Tomcat 10.1.

### 10.1. Cấu trúc thư viện

~~~text
health-bootstrap.jar
├── com/
│   └── example/
│       └── bootstrap/
│           ├── HealthCheckInitializer.class
│           └── HealthServlet.class
└── META-INF/
    └── services/
        └── jakarta.servlet.ServletContainerInitializer
~~~

### 10.2. Provider file

~~~text
com.example.bootstrap.HealthCheckInitializer
~~~

### 10.3. SCI implementation

~~~java
package com.example.bootstrap;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRegistration;
import jakarta.servlet.annotation.HandlesTypes;
import com.example.health.HealthCheck;

import java.util.Collections;
import java.util.Set;
import java.util.TreeSet;

@HandlesTypes(HealthCheck.class)
public class HealthCheckInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> classes,
            ServletContext context
    ) throws ServletException {

        Set<String> discovered = new TreeSet<>();

        if (classes != null) {
            for (Class<?> type : classes) {
                discovered.add(type.getName());
            }
        }

        context.setAttribute(
                "com.example.health.discovered",
                Collections.unmodifiableSet(discovered)
        );

        ServletRegistration.Dynamic registration =
                context.addServlet(
                        "healthServlet",
                        HealthServlet.class
                );

        if (registration == null) {
            context.log("healthServlet is already registered");
            return;
        }

        registration.setLoadOnStartup(1);
        registration.setAsyncSupported(false);

        Set<String> conflicts =
                registration.addMapping("/internal/health");

        if (!conflicts.isEmpty()) {
            throw new ServletException(
                    "Health mapping conflicts: " + conflicts
            );
        }

        context.log(
                "Health servlet registered; discovered "
                + discovered.size()
                + " extension types"
        );
    }
}
~~~

### 10.4. Servlet sử dụng danh sách extension

~~~java
package com.example.bootstrap;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.Set;

public class HealthServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {

        @SuppressWarnings("unchecked")
        Set<String> discovered = (Set<String>)
                getServletContext().getAttribute(
                        "com.example.health.discovered"
                );

        response.setContentType("text/plain;charset=UTF-8");
        response.setStatus(HttpServletResponse.SC_OK);
        response.getWriter().println("Tomcat application is running");

        if (discovered != null) {
            response.getWriter().println(
                    "Discovered extensions: " + discovered.size()
            );
        }
    }
}
~~~

### 10.5. Đóng gói và triển khai

Đưa JAR vào classpath của ứng dụng, ví dụ:

~~~text
orders.war
└── WEB-INF
    └── lib
        └── health-bootstrap.jar
~~~

Khi Tomcat deploy ứng dụng, container khám phá provider file, nạp HealthCheckInitializer, tìm các class phù hợp với @HandlesTypes và gọi onStartup.

SCI đăng ký HealthServlet với mapping **/internal/health**. Sau khi Context hoàn tất khởi tạo, request đến endpoint này có thể được xử lý bởi servlet đã đăng ký.

Ví dụ này minh họa luồng bootstrap. Trong hệ thống production, endpoint health cần được bảo vệ theo chính sách truy cập, tránh làm lộ thông tin nội bộ và nên phân biệt liveness với readiness nếu kiến trúc triển khai yêu cầu.

## 11. Vòng đời và giới hạn của SCI

SCI là thành phần bootstrap, không phải nơi xử lý request thông thường.

| Giai đoạn | SCI có thể làm gì? |
|---|---|
| Container đang khởi tạo Context | Được gọi onStartup |
| Đang cấu hình ứng dụng | Đăng ký Servlet, Filter, Listener và metadata được ServletContext hỗ trợ |
| ServletContext đã initialized | Không còn được phép thêm thành phần động |
| Ứng dụng đang phục vụ request | SCI không được gọi lại cho từng request |
| Context dừng hoặc redeploy | SCI không phải callback destroy; Listener và cơ chế lifecycle khác xử lý việc dọn dẹp |

Không có phương thức onShutdown trong ServletContainerInitializer. Nếu framework cần giải phóng tài nguyên khi Context dừng, hãy đăng ký ServletContextListener hoặc dùng lifecycle callback phù hợp.

Không nên tạo thread nền trong SCI rồi bỏ mặc khi ứng dụng redeploy. Nếu tạo executor, scheduler hoặc resource riêng, cần có thành phần lifecycle sở hữu nó và shutdown đúng lúc.

## 12. Lỗi thường gặp khi SCI không được gọi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| SCI không chạy | Thiếu provider file | Kiểm tra META-INF/services trong JAR |
| SCI không chạy trên Tomcat 10+ | Provider file còn dùng javax namespace | Kiểm tra tên file jakarta.servlet.ServletContainerInitializer |
| ClassNotFoundException | Thiếu class hoặc dependency | Kiểm tra WEB-INF/lib, WEB-INF/classes và classloader |
| NoClassDefFoundError hoặc LinkageError | Thư viện dùng Servlet API không tương thích | Kiểm tra javax/jakarta và phiên bản dependency |
| onStartup nhận null | Không tìm thấy class phù hợp với @HandlesTypes | Kiểm tra type, annotation, retention và phạm vi scan |
| Thiếu một số extension class | JAR bị skip hoặc class không nằm trong phạm vi ứng dụng | Kiểm tra JarScanner và classpath |
| Ứng dụng startup thất bại | Exception trong onStartup | Đọc stack trace trong log Context |
| Servlet không xuất hiện | addServlet trả null hoặc đăng ký không hoàn tất | Kiểm tra servlet name và log |
| URL trả 404 | Mapping chưa được thêm hoặc bị xung đột | Kiểm tra kết quả addMapping và context path |
| Filter không chạy | Filter mapping hoặc dispatcher type sai | Kiểm tra addMappingForUrlPatterns |
| Startup chậm | Quét quá nhiều JAR hoặc @HandlesTypes rộng | Kiểm tra scan configuration và thời gian deploy |
| Ứng dụng lỗi sau redeploy | SCI giữ static reference hoặc resource không được dọn | Kiểm tra classloader leak và lifecycle cleanup |

### 12.1. Kiểm tra provider file trong JAR

Có thể kiểm tra nội dung JAR bằng công cụ JDK:

~~~bash
jar tf health-bootstrap.jar
~~~

Kết quả cần có:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
com/example/bootstrap/HealthCheckInitializer.class
~~~

Đọc nội dung provider file để xác nhận tên class chính xác và kiểm tra class có nằm trong JAR hoặc classpath mà ứng dụng truy cập được.

### 12.2. Kiểm tra log startup

Nếu SCI không được gọi:

1. Xác nhận ứng dụng deploy đúng WAR.
2. Xác nhận JAR nằm trong WEB-INF/lib hoặc classpath phù hợp.
3. Xác nhận provider resource có đúng tên và nội dung.
4. Xác nhận implementation dùng đúng Servlet namespace.
5. Kiểm tra JAR có bị loại khỏi pluggability scan.
6. Kiểm tra lỗi class loading và exception trong quá trình khởi tạo.
7. Kiểm tra SCI có được gọi nhưng không tìm thấy class phù hợp hay không.

Phân biệt hai tình huống: **SCI không được phát hiện** và **SCI được gọi nhưng Set<Class<?>> rỗng**. Hai tình huống này có nguyên nhân và cách xử lý khác nhau.

## 13. Hiệu năng và bảo mật khi dùng SCI

### 13.1. Giữ onStartup ngắn

SCI chạy trong giai đoạn startup của Context. Nếu thực hiện truy vấn database, gọi HTTP service hoặc tải cấu hình từ hệ thống bên ngoài trong onStartup, thời gian deploy có thể tăng và ứng dụng có thể không khởi động khi dependency gặp sự cố.

Nên giới hạn công việc ở việc khám phá metadata và đăng ký thành phần. Các kết nối hoặc kiểm tra phụ thuộc bên ngoài cần có timeout, xử lý lỗi và lifecycle phù hợp.

### 13.2. Hạn chế quét class quá rộng

@HandlesTypes có thể khiến container phải quét và kiểm tra nhiều class. Nếu ứng dụng có nhiều JAR, quá trình này có thể làm tăng thời gian khởi động và chi phí nạp class.

Hãy chỉ yêu cầu type hoặc annotation cần thiết, giữ classpath gọn và cấu hình JarScanner có chủ đích.

### 13.3. Kiểm soát dependency

SCI có thể được cung cấp bởi thư viện bên thứ ba. Chỉ đưa các thư viện đáng tin cậy vào WEB-INF/lib vì SCI có thể chạy code trong quá trình khởi động ứng dụng với quyền của tiến trình Tomcat.

Kiểm tra nguồn gốc dependency, phiên bản, lỗ hổng bảo mật và hành vi bootstrap trước khi triển khai.

### 13.4. Tránh giữ classloader qua redeploy

Nếu SCI lưu Class, ServletContext hoặc object của ứng dụng vào static field thuộc classloader dùng chung, reference đó có thể giữ classloader cũ sau redeploy.

Giữ state theo Context, giải phóng listener/executor khi Context dừng và tránh đăng ký callback toàn cục mà không có cơ chế hủy.

## 14. SCI và framework bootstrap

Nhiều framework sử dụng SCI để tích hợp với servlet container. Một thư viện có thể dùng SCI để:

- Khám phá class được đánh dấu bằng annotation.
- Tìm extension triển khai một interface.
- Đăng ký DispatcherServlet hoặc Servlet trung tâm.
- Đăng ký Filter phục vụ security, encoding hoặc request context.
- Đăng ký Listener quản lý lifecycle.
- Tạo cấu hình runtime ban đầu cho framework.

Trong hệ sinh thái Jakarta, một số framework có thể kết hợp SCI với web fragments và annotations. Người vận hành Tomcat không cần biết mọi chi tiết nội bộ của framework, nhưng cần biết nơi kiểm tra khi framework không bootstrap: provider file, JAR scan, classloader, namespace và log khởi động.

Không nên tự thêm một Servlet hoặc Filter có cùng tên/mapping với thành phần framework đã đăng ký nếu chưa hiểu thứ tự và quy tắc xung đột.

## 15. Checklist triển khai SCI trên Tomcat

Trước khi đưa thư viện có SCI vào môi trường triển khai, kiểm tra:

1. Class implementation có triển khai đúng ServletContainerInitializer của namespace mục tiêu không?
2. Provider file có đúng đường dẫn và tên interface không?
3. Provider file có tên class đầy đủ, đúng package không?
4. Class và dependency có nằm trong classpath mà ứng dụng truy cập được không?
5. @HandlesTypes có trỏ đến type hoặc annotation đúng không?
6. Logic xử lý Set<Class<?>> có chấp nhận null, interface và abstract class không?
7. Các đăng ký Servlet/Filter có kiểm tra kết quả null và mapping conflict không?
8. SCI có đăng ký thành phần trước khi ServletContext initialized không?
9. JarScanner có vô tình bỏ qua thư viện cần thiết không?
10. Có phân biệt pluggability scan với TLD scan không?
11. Có kiểm tra tương thích javax/jakarta theo phiên bản Tomcat không?
12. onStartup có tránh I/O kéo dài và xử lý lỗi rõ ràng không?
13. Có lifecycle cleanup cho executor, thread hoặc resource được tạo không?
14. Log startup có ghi nhận thành công và số extension được khám phá không?

## 16. Ghi nhớ

**ServletContainerInitializer** là điểm mở rộng bootstrap của Servlet container. Java Service Provider mechanism giúp Tomcat tìm implementation; **@HandlesTypes** yêu cầu khám phá các class phù hợp; **onStartup** cho phép SCI đăng ký Servlet, Filter, Listener và cấu hình ứng dụng thông qua ServletContext.

- SCI được phát hiện bằng provider file trong META-INF/services.
- Provider file phải khớp namespace javax hoặc jakarta của Tomcat.
- @HandlesTypes hỗ trợ khám phá class theo type hoặc annotation.
- Set<Class<?>> có thể null và không nên được giả định chỉ chứa class cụ thể có thể khởi tạo.
- ServletContext chỉ cho phép đăng ký thành phần trong giai đoạn khởi tạo thích hợp.
- SCI khác web.xml, annotations và web-fragment.xml, dù các cơ chế có thể phối hợp.
- Tomcat JarScanner và cấu hình scan có thể ảnh hưởng khả năng khám phá thành phần.
- Lỗi trong onStartup có thể làm ứng dụng không khởi động.
- Tài nguyên được tạo trong startup cần có lifecycle cleanup khi Context dừng.

Khi hiểu cơ chế khám phá và thời điểm gọi SCI, người phát triển có thể xây dựng thư viện tích hợp Tomcat gọn hơn, còn người vận hành có thể chẩn đoán lỗi startup, classloading và JAR scanning theo đúng ranh giới của servlet container.

