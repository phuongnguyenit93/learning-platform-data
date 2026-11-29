# Đăng ký Servlet bằng descriptor, annotation và API

Tomcat cần biết những Servlet nào thuộc ứng dụng web, tên định danh của chúng, URL pattern nào dẫn tới từng Servlet và các tham số khởi tạo cần truyền khi Servlet được tạo. Thông tin này có thể được khai báo trong deployment descriptor `web.xml`, đặt gần lớp Java bằng annotation hoặc đăng ký động qua Servlet API trong giai đoạn khởi tạo ứng dụng.

Ba cách đăng ký đều dẫn tới cùng mục tiêu: tạo cấu hình Servlet trong một Web Application Context để container quản lý vòng đời và định tuyến request tới Servlet tương ứng. Chọn cách phù hợp giúp cấu hình dễ đọc, tránh mapping xung đột và kiểm soát được thời điểm khởi tạo.

## 1. Servlet registration là gì?

Đăng ký Servlet (*Servlet registration*) là quá trình cung cấp metadata cho container. Một đăng ký thường xác định:

- Tên Servlet trong phạm vi ứng dụng web.
- Lớp Java triển khai Servlet.
- Một hoặc nhiều URL pattern.
- Các init parameter.
- Thời điểm khởi tạo qua `load-on-startup`.
- Servlet có hỗ trợ xử lý bất đồng bộ hay không.
- Cấu hình multipart nếu Servlet nhận file upload.
- Một số thuộc tính bảo mật và vai trò chạy.

Ví dụ một ứng dụng có endpoint:

| URL | Servlet |
|---|---|
| `/health` | `HealthServlet` |
| `/orders/*` | `OrderServlet` |
| `/reports/*` | `ReportServlet` |

Tomcat phải nạp metadata này khi khởi tạo Context, tạo các Wrapper tương ứng và đăng ký URL mapping. Khi request tới, Mapper sử dụng các mapping đã đăng ký để chọn Wrapper cần chạy.

Servlet registration thuộc phạm vi một ứng dụng web. Hai ứng dụng khác nhau có thể cùng có Servlet tên `HealthServlet` hoặc cùng khai báo URL pattern `/health` vì chúng nằm trong hai Context độc lập.

## 2. Ba cách đăng ký chính

| Cách đăng ký | Nơi khai báo | Phù hợp khi |
|---|---|---|
| Deployment descriptor | `WEB-INF/web.xml` | Muốn quản lý cấu hình tập trung, tường minh và dễ kiểm tra khi triển khai |
| Annotation | Trên lớp Java như `@WebServlet` | Cấu hình đơn giản, gắn metadata trực tiếp với lớp Servlet |
| Servlet API | `ServletContext.addServlet()` trong giai đoạn startup | Framework hoặc ứng dụng cần tạo đăng ký dựa trên điều kiện lúc khởi tạo |

Có thể dùng nhiều cách trong cùng một ứng dụng. Tuy nhiên, nên chọn một nguồn cấu hình chính cho mỗi Servlet và URL pattern để tránh khó xác định cấu hình cuối cùng.

## 3. Cách 1: đăng ký bằng deployment descriptor web.xml

`web.xml` nằm trong thư mục `WEB-INF` của ứng dụng web. Descriptor mô tả các thành phần triển khai như Servlet, Filter, Listener, URL mapping, security constraint và tham số cấu hình.

Ví dụ dưới đây dùng Servlet 6.0 descriptor, phù hợp với Tomcat 10.1 triển khai API Jakarta Servlet 6.0:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <servlet>
        <servlet-name>ReportServlet</servlet-name>
        <servlet-class>com.example.web.ReportServlet</servlet-class>

        <init-param>
            <param-name>defaultFormat</param-name>
            <param-value>json</param-value>
        </init-param>

        <load-on-startup>1</load-on-startup>
        <async-supported>true</async-supported>
    </servlet>

    <servlet-mapping>
        <servlet-name>ReportServlet</servlet-name>
        <url-pattern>/reports/*</url-pattern>
    </servlet-mapping>

</web-app>
```

Phần tử `servlet` khai báo Servlet và metadata. Phần tử `servlet-mapping` liên kết tên Servlet với URL pattern. Tách hai phần này giúp người vận hành có thể đọc danh sách Servlet và mapping tập trung.

### Các trường quan trọng trong servlet declaration

| Phần tử | Ý nghĩa |
|---|---|
| `servlet-name` | Tên định danh duy nhất của Servlet trong ứng dụng |
| `servlet-class` | Tên đầy đủ của lớp triển khai Servlet |
| `init-param` | Tham số khởi tạo dạng tên/giá trị |
| `load-on-startup` | Yêu cầu container khởi tạo Servlet khi Context khởi động |
| `async-supported` | Khai báo Servlet cho phép xử lý bất đồng bộ |
| `multipart-config` | Giới hạn và thư mục tạm cho multipart upload |
| `run-as` | Vai trò bảo mật mà Servlet sử dụng trong môi trường có container-managed security |

Tên Servlet phải nhất quán giữa `servlet-name` và phần `servlet-name` trong `servlet-mapping`. Nếu hai tên không khớp, mapping không thể tham chiếu tới declaration mong muốn.

### Khai báo nhiều URL pattern

Một Servlet có thể phục vụ nhiều URL:

```xml
<servlet-mapping>
    <servlet-name>ReportServlet</servlet-name>
    <url-pattern>/reports/*</url-pattern>
    <url-pattern>/analytics/*</url-pattern>
</servlet-mapping>
```

Cả hai pattern đều trỏ tới cùng một Servlet. Điều này hữu ích khi hai nhóm URL dùng chung logic xử lý. Nếu các URL có chính sách bảo mật hoặc hành vi khác nhau, nên cân nhắc tách Servlet hoặc Filter để cấu hình rõ ràng.

### Đọc init parameter trong Servlet

Giá trị khai báo bằng `init-param` được lấy qua `ServletConfig`:

```java
public class ReportServlet extends HttpServlet {
    private String defaultFormat;

    @Override
    public void init() throws ServletException {
        defaultFormat = getServletConfig()
            .getInitParameter("defaultFormat");

        if (defaultFormat == null) {
            throw new ServletException(
                "Missing defaultFormat configuration");
        }
    }
}
```

Init parameter thuộc về một Servlet cụ thể. Nếu muốn chia sẻ tham số cho toàn bộ ứng dụng web, có thể dùng `context-param` trong `web.xml` và đọc qua `ServletContext.getInitParameter()`.

## 4. load-on-startup và thời điểm tạo Servlet

Nếu không khai báo `load-on-startup`, Servlet thường được khởi tạo khi request đầu tiên cần tới nó. Đây là khởi tạo lười (*lazy initialization*).

Nếu khai báo giá trị không âm, container khởi tạo Servlet trong quá trình khởi động ứng dụng. Các giá trị nhỏ hơn thường được khởi tạo trước các giá trị lớn hơn. Khi nhiều Servlet có cùng giá trị, không nên dựa vào thứ tự khởi tạo cụ thể giữa chúng.

Ví dụ:

```xml
<servlet>
    <servlet-name>HealthServlet</servlet-name>
    <servlet-class>com.example.web.HealthServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.web.ReportServlet</servlet-class>
    <load-on-startup>2</load-on-startup>
</servlet>
```

Khởi tạo khi startup giúp phát hiện sớm lỗi cấu hình, thiếu thư viện hoặc dependency không sẵn sàng. Đổi lại, thời gian khởi động Context có thể tăng và lỗi khởi tạo có thể làm ứng dụng không deploy thành công.

Không nên dùng `load-on-startup` để thực hiện công việc nền kéo dài hoặc giữ kết nối không cần thiết. Nếu cần khởi động tài nguyên dùng chung, hãy quản lý vòng đời rõ ràng bằng Listener hoặc cơ chế khởi tạo phù hợp.

## 5. Cách 2: đăng ký Servlet bằng annotation

Annotation giúp đặt metadata ngay trên lớp Java. Với Jakarta Servlet, annotation phổ biến là `@WebServlet`.

Ví dụ:

```java
package com.example.web;

import jakarta.servlet.annotation.WebInitParam;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

@WebServlet(
    name = "ReportServlet",
    urlPatterns = {"/reports/*", "/analytics/*"},
    loadOnStartup = 1,
    asyncSupported = true,
    initParams = {
        @WebInitParam(
            name = "defaultFormat",
            value = "json"
        )
    }
)
public class ReportServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException {

        String format = getServletConfig()
            .getInitParameter("defaultFormat");

        response.setContentType("application/json");
        response.getWriter().write(
            "{\"format\":\"" + format + "\"}");
    }
}
```

Các thuộc tính chính:

| Thuộc tính | Ý nghĩa |
|---|---|
| `name` | Tên đăng ký Servlet; nếu bỏ qua, tên mặc định thường là tên lớp đầy đủ |
| `urlPatterns` | Danh sách URL pattern |
| `value` | Alias của `urlPatterns`; chỉ dùng một trong hai |
| `loadOnStartup` | Giá trị khởi tạo lúc startup |
| `asyncSupported` | Cho phép Servlet tham gia async processing |
| `initParams` | Các tham số khởi tạo |
| `displayName` | Tên hiển thị trong công cụ quản trị |

Một lớp Servlet có thể khai báo nhiều URL pattern trong một annotation. Không nên khai báo cả `value` và `urlPatterns` trong cùng một `@WebServlet`, vì hai thuộc tính này là alias cho cùng thông tin.

### Namespace javax và jakarta

Namespace Servlet phụ thuộc phiên bản Tomcat:

| Nền tảng | Import API |
|---|---|
| Tomcat 9 và Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.1 và Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11 và Servlet 6.1 | `jakarta.servlet.*` |

Ví dụ annotation ở trên dùng `jakarta.servlet`, phù hợp với Tomcat 10.1 trở lên. Nếu ứng dụng chạy trên Tomcat 9, cần dùng import `javax.servlet` và descriptor theo Servlet 4.0. Chỉ đổi import không đủ nếu các thư viện phụ thuộc hoặc descriptor cũng đang dùng namespace khác.

### Các annotation liên quan

Ngoài `@WebServlet`, ứng dụng có thể dùng:

- `@WebInitParam`: khai báo init parameter cho Servlet.
- `@MultipartConfig`: cấu hình Servlet nhận multipart request.
- `@ServletSecurity`: khai báo security constraint cho Servlet.
- `@WebFilter`: đăng ký Filter.
- `@WebListener`: đăng ký Listener.

Ví dụ cấu hình upload:

```java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;

@WebServlet("/uploads")
@MultipartConfig(
    location = "/var/tmp/tomcat-upload",
    maxFileSize = 10 * 1024 * 1024,
    maxRequestSize = 20 * 1024 * 1024,
    fileSizeThreshold = 1024 * 1024
)
public class UploadServlet extends HttpServlet {
    // Xử lý Part trong doPost()
}
```

Thư mục tạm phải tồn tại hoặc được tạo theo yêu cầu của container, và tài khoản chạy Tomcat phải có quyền cần thiết. Không dùng thư mục upload công khai làm thư mục tạm nếu chưa kiểm soát quyền truy cập và chính sách dọn file.

## 6. Annotation scanning và metadata-complete

Tomcat phát hiện annotation trong các lớp ứng dụng khi xử lý metadata của web application. Việc quét này giúp container tìm `@WebServlet`, `@WebFilter`, `@WebListener` và các annotation triển khai khác.

Trong descriptor, thuộc tính `metadata-complete` có thể điều khiển việc xử lý metadata:

```xml
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    version="6.0"
    metadata-complete="true">
    <!-- Khai báo triển khai tường minh -->
</web-app>
```

Khi `metadata-complete="true"`, descriptor được xem là đầy đủ và container không xử lý annotation hoặc web-fragment metadata theo quy tắc của Servlet specification. Vì vậy, một Servlet chỉ được khai báo bằng `@WebServlet` có thể không được đăng ký nếu ứng dụng bật chế độ này.

Chỉ bật `metadata-complete` khi muốn quản lý deployment metadata hoàn toàn bằng descriptor và đã khai báo đầy đủ các thành phần cần thiết. Nếu ứng dụng dựa vào annotation hoặc thư viện cung cấp `web-fragment.xml`, hãy kiểm tra ảnh hưởng trước khi bật.

Việc quét annotation cũng có thể ảnh hưởng thời gian khởi động, nhất là ứng dụng có nhiều JAR. Nên loại trừ hoặc giới hạn quét theo cấu hình được hỗ trợ khi có bằng chứng startup scan là nút thắt; tránh tắt annotation scanning một cách tùy tiện vì có thể làm mất Servlet, Filter hoặc Listener.

## 7. Web fragment và thứ tự kết hợp metadata

Thư viện trong `WEB-INF/lib` có thể chứa deployment metadata riêng tại:

```text
META-INF/web-fragment.xml
```

Web fragment cho phép thư viện tự khai báo Servlet, Filter, Listener hoặc cấu hình liên quan. Container kết hợp metadata từ `web.xml`, annotation và các web fragment để tạo cấu hình cuối cùng của ứng dụng.

Khi thứ tự fragment quan trọng, descriptor hỗ trợ `absolute-ordering`:

```xml
<absolute-ordering>
    <name>security-library</name>
    <name>metrics-library</name>
    <others/>
</absolute-ordering>
```

Thứ tự tương đối có thể được khai báo trong `web-fragment.xml` bằng `ordering`. Việc sắp xếp fragment giúp kiểm soát thứ tự kết hợp metadata và các thành phần cần được nạp.

Khi dùng fragment từ nhiều thư viện, cần kiểm tra tên fragment, thứ tự và mapping có xung đột không. Một thư viện có thể đăng ký Filter hoặc Servlet mà ứng dụng không nhận ra nếu chỉ đọc `web.xml`.

## 8. Cách 3: đăng ký động bằng ServletContext API

Servlet API cung cấp `ServletContext.addServlet()` để thêm Servlet trong giai đoạn khởi tạo ứng dụng. Cách này thường được framework hoặc thư viện sử dụng khi cần đăng ký Servlet dựa trên cấu hình hoặc môi trường.

Ví dụ đăng ký trong `ServletContextListener`:

```java
package com.example.bootstrap;

import com.example.web.ReportServlet;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.ServletRegistration;
import jakarta.servlet.annotation.WebListener;

import java.util.Set;

@WebListener
public class ServletRegistrationListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        ServletRegistration.Dynamic registration =
            context.addServlet(
                "dynamicReportServlet",
                ReportServlet.class
            );

        if (registration == null) {
            throw new IllegalStateException(
                "Servlet name is already registered");
        }

        registration.setLoadOnStartup(1);
        registration.setAsyncSupported(true);
        registration.setInitParameter("defaultFormat", "json");

        Set<String> conflicts =
            registration.addMapping("/dynamic-reports/*");

        if (!conflicts.isEmpty()) {
            throw new IllegalStateException(
                "URL patterns already mapped: " + conflicts);
        }
    }
}
```

Đăng ký động cần diễn ra trong giai đoạn khởi tạo Context. Không gọi `addServlet()` từ phương thức xử lý request hoặc sau khi ứng dụng đã hoàn tất startup. Nếu tên Servlet đã tồn tại, `addServlet()` trả về `null`; nếu URL pattern đã được Servlet khác sử dụng, `addMapping()` trả về tập hợp pattern bị xung đột.

Các thuộc tính có thể cấu hình qua `ServletRegistration.Dynamic` gồm:

- URL mapping qua `addMapping()`.
- Init parameter qua `setInitParameter()` hoặc `setInitParameters()`.
- Startup order qua `setLoadOnStartup()`.
- Async support qua `setAsyncSupported()`.
- Multipart config qua `setMultipartConfig()`.
- Security metadata qua `setServletSecurity()`.
- Run-as role qua `setRunAsRole()`.

Nếu có xung đột mapping, hãy xử lý rõ ràng thay vì bỏ qua tập hợp được trả về. Nếu một số pattern đã được đăng ký bởi descriptor hoặc annotation, việc đăng ký động không tự động ghi đè chúng.

## 9. ServletContainerInitializer cho thư viện và framework

Một thư viện cần tích hợp vào ứng dụng có thể dùng `ServletContainerInitializer` để đăng ký thành phần trong lúc container khởi tạo ứng dụng. Container phát hiện implementation thông qua Java Service Provider mechanism.

Ví dụ:

```java
package com.example.bootstrap;

import com.example.web.ReportServlet;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRegistration;

import java.util.Set;

public class ReportsInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> classes,
            ServletContext context)
            throws ServletException {

        ServletRegistration.Dynamic registration =
            context.addServlet(
                "reportsServlet",
                ReportServlet.class
            );

        if (registration == null) {
            throw new ServletException(
                "reportsServlet is already registered");
        }

        registration.setLoadOnStartup(1);
        registration.addMapping("/reports/*");
    }
}
```

Trong JAR chứa initializer, khai báo provider tại:

```text
META-INF/services/jakarta.servlet.ServletContainerInitializer
```

Nội dung file là tên đầy đủ của implementation:

```text
com.example.bootstrap.ReportsInitializer
```

Đối với ứng dụng dùng Servlet API cũ, tên service provider và import phải dùng namespace `javax.servlet`. Không trộn initializer biên dịch cho `javax.servlet` vào môi trường chỉ có `jakarta.servlet`.

Nếu dùng annotation `@HandlesTypes`, container có thể cung cấp tập lớp phù hợp cho tham số `classes` trong `onStartup()`. Cơ chế này hữu ích để framework tìm lớp có annotation hoặc implement interface mà không yêu cầu ứng dụng khai báo từng Servlet.

## 10. So sánh cấu hình cuối cùng và xử lý xung đột

Một ứng dụng có thể nhận metadata từ nhiều nguồn. Khi đó cần xác định cấu hình cuối cùng mà container sử dụng.

Một số nguyên tắc thực hành:

- Descriptor có thể bổ sung hoặc ghi đè metadata annotation theo quy tắc của Servlet specification.
- `metadata-complete="true"` thay đổi việc container xử lý annotation và web fragment.
- Web fragment có thể đóng góp Servlet, Filter và Listener từ thư viện.
- Servlet API dynamic registration thêm metadata trong giai đoạn startup; API trả về kết quả khi tên hoặc mapping xung đột.
- Một URL pattern không nên được cấu hình cho nhiều Servlet khác nhau trong cùng Context.
- Tên Servlet phải duy nhất trong phạm vi ứng dụng.

Ví dụ lỗi mapping:

```xml
<servlet-mapping>
    <servlet-name>OrderServlet</servlet-name>
    <url-pattern>/orders/*</url-pattern>
</servlet-mapping>

<servlet-mapping>
    <servlet-name>LegacyOrderServlet</servlet-name>
    <url-pattern>/orders/*</url-pattern>
</servlet-mapping>
```

Hai Servlet cùng nhận một pattern sẽ gây cấu hình không hợp lệ hoặc xung đột khi triển khai. Hãy chọn một Servlet sở hữu pattern đó, hoặc thiết kế mapping riêng cho từng endpoint.

Để dễ vận hành, có thể áp dụng quy ước:

| Thành phần | Nguồn đăng ký ưu tiên |
|---|---|
| Servlet nghiệp vụ chính của ứng dụng | `web.xml` hoặc `@WebServlet`, chọn một nguồn làm chuẩn |
| Servlet do framework tạo | `ServletContainerInitializer` hoặc API startup |
| Filter bảo mật và logging | Descriptor hoặc cơ chế bootstrap được quản lý tập trung |
| Tham số theo môi trường | Environment/configuration provider; tránh hard-code secret trong annotation |
| Mapping dùng chung của thư viện | Web fragment hoặc initializer có tài liệu rõ ràng |

Không có yêu cầu mọi ứng dụng phải dùng một phương thức duy nhất. Điều quan trọng là đội ngũ có thể tìm ra nguồn khai báo, kiểm tra xung đột và dự đoán kết quả sau deploy.

## 11. Kiểm tra đăng ký Servlet sau khi triển khai

Sau khi deploy WAR, hãy kiểm tra cả log khởi động và hành vi endpoint.

Checklist cơ bản:

1. Xác nhận Tomcat đã nạp đúng Context.
2. Kiểm tra log có lỗi class loading, annotation scanning hoặc deployment descriptor không.
3. Xác nhận Servlet được khởi tạo nếu dùng `load-on-startup`.
4. Gọi từng URL pattern đã khai báo.
5. Kiểm tra init parameter được đọc đúng.
6. Thử async endpoint nếu bật `async-supported`.
7. Thử multipart upload nếu có `@MultipartConfig` hoặc `multipart-config`.
8. Kiểm tra mapping không xung đột với Servlet do framework hoặc thư viện đăng ký.
9. Xác nhận namespace API khớp phiên bản Tomcat.

Có thể kiểm tra endpoint bằng curl:

```bash
curl -i http://localhost:8080/myapp/health
curl -i http://localhost:8080/myapp/reports/monthly
```

Nếu nhận 404, kiểm tra context path và servlet mapping. Nếu nhận 405, URL có thể đã vào đúng Servlet nhưng HTTP method chưa được xử lý. Nếu Context không khởi động, xem log để tìm lỗi descriptor, class name, dependency hoặc đăng ký động.

## 12. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Servlet annotation không có hiệu lực | `metadata-complete="true"`, annotation scanning hoặc class packaging sai | `web.xml`, cấu trúc WAR, log startup |
| `ClassNotFoundException` khi deploy | Sai tên lớp, thiếu JAR hoặc namespace không tương thích | `WEB-INF/classes`, `WEB-INF/lib`, import API |
| 404 dù Servlet đã compile | URL pattern hoặc Context path không khớp | `servlet-mapping`, `@WebServlet`, URL thực tế |
| Servlet không khởi tạo khi startup | Thiếu hoặc sai `load-on-startup` | Descriptor, annotation và startup log |
| `addServlet()` trả về null | Tên Servlet đã được đăng ký | Tìm declaration trong descriptor, annotation, fragment hoặc initializer |
| `addMapping()` báo conflict | URL pattern đã thuộc Servlet khác | Kiểm tra mapping trong mọi nguồn metadata |
| Async request ném `IllegalStateException` | Servlet hoặc một Filter trên chain không hỗ trợ async | `async-supported` ở Servlet và Filter |
| Tomcat không nhận API class | Ứng dụng dùng `javax.servlet` trên container Jakarta hoặc ngược lại | Phiên bản Tomcat, dependency và namespace |
| Framework không được khởi tạo | Thiếu service provider hoặc initializer không được phát hiện | `META-INF/services`, JAR packaging và startup log |

Khi có nhiều nguồn đăng ký, hãy tìm cả `web.xml`, annotation, `web-fragment.xml` và initializer. Chỉ kiểm tra một file có thể bỏ sót Servlet được framework thêm vào lúc startup.

## 13. Quy trình lựa chọn phương thức đăng ký

Có thể quyết định theo nhu cầu:

- Dùng **web.xml** khi cần cấu hình tập trung, dễ review và kiểm soát triển khai bằng file descriptor.
- Dùng **@WebServlet** khi Servlet đơn giản và metadata nên nằm cạnh lớp Java.
- Dùng **ServletContext API** khi cần tạo đăng ký động dựa trên cấu hình hoặc điều kiện lúc startup.
- Dùng **ServletContainerInitializer** khi phát triển thư viện hoặc framework cần tự tích hợp với ứng dụng web.
- Dùng **web-fragment.xml** khi một thư viện cần đóng gói metadata triển khai cùng JAR.

Dù chọn cách nào, hãy bảo đảm tên Servlet, URL pattern, namespace API, thời điểm đăng ký và các tham số khởi tạo đều nhất quán. Sau khi triển khai, kiểm tra log startup và gọi thử từng endpoint để xác nhận Mapper đã định tuyến request tới đúng Wrapper.

Đăng ký Servlet là bước khai báo để Tomcat quản lý và gọi Servlet trong vòng đời ứng dụng. Descriptor cung cấp cấu hình tập trung, annotation gắn metadata với mã nguồn, còn Servlet API cho phép framework và ứng dụng đăng ký động trong startup. Hiểu ranh giới và thứ tự kết hợp của ba cách này giúp triển khai ứng dụng rõ ràng, hạn chế xung đột mapping và dễ chẩn đoán lỗi trên production.

