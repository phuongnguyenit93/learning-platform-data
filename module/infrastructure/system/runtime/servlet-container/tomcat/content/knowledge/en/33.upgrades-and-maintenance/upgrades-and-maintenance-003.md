# javax.servlet và jakarta.servlet trong tương thích ứng dụng

Một ứng dụng Java web có thể biên dịch thành công trên máy phát triển nhưng không khởi động được sau khi chuyển từ **Tomcat 9 sang Tomcat 10**, dù file WAR, URL và cấu hình Connector gần như giữ nguyên. Một lỗi thường gặp là NoClassDefFoundError: javax/servlet/Servlet; ở ứng dụng khác, Servlet Filter không được đăng ký, JSP/tag library không được nạp hoặc một thư viện bảo mật ném ClassCastException. Gốc rễ thường không nằm ở một property Tomcat mà ở **ranh giới tương thích giữa Java EE và Jakarta EE**: nhiều API đã đổi package từ javax.* sang jakarta.*, khiến bytecode cũ không còn khớp với container mới.

Bài thuộc chương **Nâng cấp và bảo trì** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**. Module học kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng Java, bao gồm Connector, vòng đời Servlet, classloader, WAR, session, JNDI, TLS, logging, giám sát và xử lý sự cố production. Bài này tập trung vào cách đánh giá và di chuyển ứng dụng giữa **javax.servlet và jakarta.servlet**, cách chọn phiên bản Tomcat/framework/dependency, nhận diện lỗi liên kết nhị phân và triển khai nâng cấp có kiểm soát.

## 1. Vì sao namespace thay đổi?

Trong Java EE, các API web được phân phối dưới những package như javax.servlet, javax.persistence, javax.validation và javax.ws.rs. Sau khi quyền quản lý Java EE chuyển sang Eclipse Foundation, nền tảng được đổi tên thành **Jakarta EE**. Từ Jakarta EE 9, các API thuộc nền tảng chuyển từ namespace javax.* sang jakarta.*.

Đây là thay đổi có ảnh hưởng đến tương thích nhị phân. Một class được biên dịch với method nhận javax.servlet.ServletRequest không tương đương với một method nhận jakarta.servlet.ServletRequest. Hai tên package tạo thành hai kiểu Java khác nhau, dù các kiểu có cấu trúc hoặc mục đích gần giống nhau.

~~~java
// Java EE / Servlet cũ
import javax.servlet.Filter;
import javax.servlet.FilterChain;
import javax.servlet.ServletRequest;
import javax.servlet.ServletResponse;

// Jakarta Servlet
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
~~~

Chỉ đổi import trong một file chưa đủ nếu dependency đã biên dịch, XML descriptor, service provider, annotation scanner, JSP tag library hoặc reflection strings vẫn tham chiếu namespace cũ.

### Đây không phải là đổi tên toàn bộ Java

**Không phải mọi package bắt đầu bằng javax đều đổi thành jakarta.** javax.sql, javax.naming, javax.crypto, javax.net, javax.management, javax.xml và nhiều API thuộc Java SE vẫn dùng namespace javax. Phải xác định package thuộc Java SE hay thuộc Java EE/Jakarta EE trước khi thay.

Ví dụ:

| Package | Phạm vi | Khi migrate |
|---|---|---|
| javax.servlet | Java EE Servlet API | Đổi sang jakarta.servlet |
| javax.persistence | Java EE Persistence API | Đổi sang jakarta.persistence |
| javax.validation | Bean Validation | Đổi sang jakarta.validation |
| javax.ws.rs | Jakarta RESTful Web Services trước namespace change | Đổi sang jakarta.ws.rs |
| javax.transaction | JTA API | Đổi sang jakarta.transaction |
| javax.naming | Java SE JNDI | Giữ javax.naming |
| javax.sql | Java SE JDBC extension APIs | Giữ javax.sql |
| javax.crypto | Java SE cryptography | Giữ javax.crypto |
| javax.xml.parsers | Java SE XML | Giữ javax.xml.parsers |
| javax.transaction.xa | Java SE XA/JDBC APIs | Giữ javax.transaction.xa |

Danh sách trên chỉ là các ví dụ tiêu biểu. Một package có tên javax không tự chứng minh nó là Java EE. Kiểm tra module/JDK documentation và dependency thực tế; **không chạy replace-all javax. sang jakarta. trên toàn repository**.

Đặc biệt, javax.annotation là một vùng cần phân loại: một số annotation thuộc Java EE được chuyển sang jakarta.annotation, trong khi javax.annotation.processing thuộc Java SE vẫn giữ nguyên. Tương tự, javax.transaction.xa vẫn được dùng cho XA APIs của Java SE; không thay thế máy móc mọi tên bắt đầu bằng javax.transaction.

## 2. Namespace là một phần của binary contract

Java compiler lưu tên kiểu đầy đủ vào bytecode. Ví dụ một method được biên dịch với tham số javax.servlet.ServletRequest sẽ tham chiếu chính xác tới class đó trong constant pool và descriptor của method. Khi runtime chỉ có jakarta.servlet.ServletRequest, JVM không tự suy ra hai class là tương đương.

~~~text
Bytecode của thư viện cũ:
  method doFilter(
    javax.servlet.ServletRequest,
    javax.servlet.ServletResponse,
    javax.servlet.FilterChain
  )

Container mới:
  jakarta.servlet.ServletRequest
  jakarta.servlet.ServletResponse
  jakarta.servlet.FilterChain

Kết quả:
  Hai chữ ký không tương thích nhị phân.
~~~

Một ứng dụng có thể chứa cả class cũ và class mới nếu đóng gói nhiều dependency, nhưng điều đó **không làm chúng thay thế được cho nhau**. Container Jakarta gọi một interface Jakarta; một filter cũ chỉ triển khai interface Java EE không phải là instance của interface mới.

### Bốn lớp tương thích cần kiểm tra

1. **Source compatibility:** source code có biên dịch với API/import mới không?
2. **Binary compatibility:** bytecode và method descriptors có tham chiếu đúng package/version không?
3. **Runtime/container compatibility:** framework, servlet container và SPI có cùng thế hệ API không?
4. **Behavioral compatibility:** semantics, defaults, validation, security, serialization và deployment behavior có giữ đúng không?

Một dự án chỉ pass compile chưa chứng minh ba lớp còn lại.

## 3. Tomcat 9, 10.0, 10.1 và 11 gắn với Servlet API nào?

Khi chọn Tomcat, phải bắt đầu từ **major version và Servlet specification** mà ứng dụng/framework hỗ trợ.

| Tomcat major | Servlet API | Namespace chính | Hướng tương thích |
|---|---:|---|---|
| Tomcat 9 | Servlet 4.0 | javax.servlet | Ứng dụng Java EE 8 cũ |
| Tomcat 10.0 | Servlet 5.0 | jakarta.servlet | Thế hệ Jakarta EE 9 |
| Tomcat 10.1 | Servlet 6.0 | jakarta.servlet | Thế hệ Jakarta EE 10 |
| Tomcat 11 | Servlet 6.1 | jakarta.servlet | Thế hệ Jakarta EE mới hơn |

**Tomcat 10 là ranh giới namespace quan trọng**: ứng dụng javax.servlet không thể chạy nguyên bytecode như cũ trên Tomcat 10 chỉ nhờ đổi Connector hoặc Context path. Tomcat 10.0 và 10.1 đều dùng jakarta.servlet, nhưng khác phiên bản specification, Java baseline và các thay đổi API/implementation; không nên coi hai minor line là giống hệt.

Tomcat là **Servlet/JSP container**, không phải một server cung cấp đầy đủ toàn bộ Jakarta EE platform. Ví dụ, một ứng dụng phụ thuộc Jakarta Enterprise Beans, CDI hoặc Jakarta Persistence server-managed không tự động có đầy đủ runtime chỉ vì chạy trên Tomcat. Những API ngoài phạm vi Tomcat cần implementation/library phù hợp hoặc một application server có hỗ trợ tương ứng.

### Chọn container từ yêu cầu ứng dụng

Không nâng Tomcat độc lập trước khi biết framework và API tối thiểu của WAR:

- WAR dùng javax.servlet và framework Java EE 8: Tomcat 9 thường là thế hệ phù hợp.
- WAR đã chuyển sang jakarta.servlet: cần Tomcat 10+ tương thích với Servlet API version mà WAR yêu cầu.
- WAR dùng API Jakarta EE 10: chọn container hỗ trợ Servlet 6.0 và kiểm tra các API khác.
- WAR dùng API Servlet 6.1: cần Tomcat 11 tương thích, đồng thời kiểm tra Java runtime và framework.

Các bảng version chỉ định hướng. **Chốt phiên bản cụ thể bằng ma trận hỗ trợ của Spring/framework, JDK, thư viện và Tomcat release được chọn**, không chỉ dựa trên package import.

## 4. Spring Framework và Spring Boot nằm ở đâu trong ma trận?

Framework web thường là nơi ứng dụng tiếp xúc nhiều nhất với Servlet API. Khi namespace đổi, thế hệ framework cũng cần đổi theo.

| Nhánh hệ sinh thái | Namespace thường dùng | Ghi chú |
|---|---|---|
| Spring Framework 5.x / Spring Boot 2.x | javax.servlet | Hệ sinh thái Java EE cũ |
| Spring Framework 6.x / Spring Boot 3.x | jakarta.servlet | Chuyển sang Jakarta EE 9+ |
| Spring Framework 6.x / Boot 3.x trên Tomcat 10.1 | Jakarta Servlet 6.0 | Cấu hình phổ biến của thế hệ Boot 3 |
| Spring Framework/Boot thế hệ mới hơn | Jakarta | Kiểm tra baseline JDK và Tomcat cụ thể |

**Không chỉ đổi một dependency servlet-api để chuyển Spring Boot 2 sang Tomcat 10.** Framework, Spring Security, validation, persistence provider, JSON integration, JSP/tag libraries, APM agents và các starter phải cùng thế hệ tương thích.

Một số thư viện có nhiều artifact hoặc release line: bản cũ cung cấp class javax.*, bản mới cung cấp class jakarta.*. Chọn nhầm version có thể làm compile pass nhờ một API transitively có mặt nhưng runtime lại nạp nhầm package.

## 5. Servlet API dependency phải do đúng container cung cấp

Một WAR thông thường khai báo Servlet API ở scope **provided** (Maven) hoặc **compileOnly** (Gradle), vì Tomcat cung cấp API lúc runtime. Không nên đóng gói một servlet API khác phiên bản vào WEB-INF/lib rồi kỳ vọng classloader tự chọn đúng.

### Maven với Java EE Servlet API

~~~xml
<dependency>
    <groupId>javax.servlet</groupId>
    <artifactId>javax.servlet-api</artifactId>
    <version>4.0.1</version>
    <scope>provided</scope>
</dependency>
~~~

### Maven với Jakarta Servlet API

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Các version ở đây minh họa một nhánh Servlet API tương ứng, không phải khuyến nghị luôn dùng bản đó cho mọi Tomcat. Chọn API version đúng với container/framework mục tiêu.

### Gradle

~~~kotlin
// Dự án javax.servlet
dependencies {
    compileOnly("javax.servlet:javax.servlet-api:4.0.1")
}

// Dự án jakarta.servlet (dùng trong một build/artifact tương ứng)
dependencies {
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.0.0")
}
~~~

Hai khai báo trên là **hai lựa chọn cho hai thế hệ artifact**, không phải lời khuyên đưa cả hai vào cùng một WAR. Tránh đóng gói cả javax.servlet-api lẫn jakarta.servlet-api trong WEB-INF/lib; điều đó làm tăng nguy cơ duplicate APIs và che giấu lỗi dependency.

### Kiểm tra scope và WAR thực tế

~~~bash
mvn dependency:tree
mvn dependency:tree -Dincludes=javax.servlet:*,jakarta.servlet:*

# Xem cấu trúc WAR đã build
jar tf target/orders.war
~~~

Với Maven, dependency tree cần được đọc cùng scope và dependency mediation. Nếu WAR có WEB-INF/lib/javax.servlet-api-*.jar hoặc jakarta.servlet-api-*.jar, hãy xác định vì sao API container lại bị đóng gói. Không xóa file bằng tay trong WAR cuối; sửa build dependency và build lại artifact tái lập được.

## 6. Classloader của Tomcat không chuyển namespace hộ ứng dụng

Tomcat có classloader hierarchy riêng cho bootstrap/common/server/shared/web application tùy cấu hình. Web application classloader nạp classes trong WEB-INF/classes và libraries trong WEB-INF/lib; container cung cấp Servlet API và các lớp container ở vùng phù hợp.

**Parent delegation và classloader isolation không biến class javax.servlet.Filter thành jakarta.servlet.Filter.** Chúng chỉ quyết định class nào được tìm thấy/nạp từ đâu. Một thư viện đóng gói bản Servlet API cũ có thể bị container ngăn hoặc tạo ra kiểu không tương thích; cách giải quyết là chọn artifact đúng namespace, không tùy tiện sửa classloader order.

Các dấu hiệu classloader thường gặp:

- NoClassDefFoundError: bytecode tham chiếu package/class runtime không có.
- ClassNotFoundException: một code path cố nạp class theo tên nhưng classloader không tìm thấy.
- ClassCastException: hai class cùng tên hiển thị nhưng do hai classloader khác nhau, hoặc object thực hiện interface khác namespace.
- LinkageError / NoSuchMethodError: class đã nạp nhưng API binary/version không khớp.
- ServiceConfigurationError: provider khai báo trong META-INF/services không tồn tại hoặc không triển khai đúng SPI.

Khi thấy lỗi, hãy ghi **class name đầy đủ và classloader**, không chỉ package rút gọn. Ví dụ javax.servlet.ServletException và jakarta.servlet.ServletException là hai kiểu riêng.

## 7. Chuyển source code đúng phạm vi

Với ứng dụng do đội phát triển kiểm soát source, cách bền vững nhất là **nâng dependency rồi biên dịch lại** bằng API Jakarta phù hợp. Trước khi thay package, lập inventory các imports và các module phụ thuộc vào chúng.

~~~java
// Trước: Java EE Servlet
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;

public final class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, java.io.IOException {
        response.setContentType("text/plain");
        response.getWriter().println("ok");
    }
}
~~~

Sau khi chuyển sang Jakarta Servlet:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

public final class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response)
            throws ServletException, java.io.IOException {
        response.setContentType("text/plain");
        response.getWriter().println("ok");
    }
}
~~~

Ví dụ minh họa cùng một hành vi Servlet. Khi migrate thật, cần nâng đồng bộ API dependency và mọi library mà method signatures sử dụng. Không đưa cả hai class vào một source set bằng cách import wildcard hoặc tạo adapter giả chỉ để compiler hết lỗi.

### Package phải inventory theo dependency

Những nhóm thường gặp ngoài Servlet:

| Nhóm API | Namespace cũ thường gặp | Namespace Jakarta |
|---|---|---|
| Servlet | javax.servlet | jakarta.servlet |
| Persistence | javax.persistence | jakarta.persistence |
| Bean Validation | javax.validation | jakarta.validation |
| JAX-RS | javax.ws.rs | jakarta.ws.rs |
| CDI | javax.enterprise.* / javax.inject | jakarta.enterprise.* / jakarta.inject |
| JTA | javax.transaction | jakarta.transaction |
| WebSocket | javax.websocket | jakarta.websocket |
| JAXB | javax.xml.bind | jakarta.xml.bind |
| Mail | javax.mail | jakarta.mail |
| Annotation API thuộc Java EE | javax.annotation.* (các API tương ứng) | jakarta.annotation.* |

Đây không phải bảng replace-all: các package javax.annotation thuộc Java SE như annotation processing vẫn giữ nguyên; javax.inject là API riêng cần dependency đúng. Xác định **artifact, specification và package cụ thể**, tránh suy ra chỉ từ prefix.

## 8. web.xml, web-fragment.xml và descriptor schema

Namespace đổi không chỉ xuất hiện trong Java source. Deployment descriptor có thể khai báo Servlet version, listener, filter, servlet mapping, security constraints và metadata-complete. Một web.xml cũ có thể vẫn parse được trong một số tình huống, nhưng **không nên dựa vào việc container tự nâng semantics**.

Ví dụ descriptor theo Servlet 4.0 / Java EE:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="http://xmlns.jcp.org/xml/ns/javaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://xmlns.jcp.org/xml/ns/javaee
           http://xmlns.jcp.org/xml/ns/javaee/web-app_4_0.xsd"
         version="4.0">
    <display-name>Orders</display-name>
</web-app>
~~~

Ví dụ descriptor theo Jakarta Servlet 6.0:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <display-name>Orders</display-name>
</web-app>
~~~

Đây là hai descriptor tối giản để so sánh, không phải file hoàn chỉnh của ứng dụng có filters/security/session settings. Dùng schema tương ứng Servlet API mà target Tomcat hỗ trợ. **Đừng đổi version number trong XML mà không nâng API và kiểm tra semantics**.

### Các descriptor và metadata khác

Kiểm tra toàn WAR và các dependency:

- WEB-INF/web.xml.
- WEB-INF/lib/*/META-INF/web-fragment.xml.
- META-INF/services/*.
- TLD (Tag Library Descriptor), JSP tag files và tag handlers.
- Persistence/validation/JAX-RS/CDI descriptors nếu ứng dụng dùng các API đó.
- XML cấu hình Spring Security, JPA provider, ORM, messaging và thư viện tích hợp.

Một web-fragment trong dependency cũ có thể khai báo listener/filter dùng javax.servlet. Dù web.xml chính đã chuyển sang Jakarta, fragment cũ vẫn có thể làm deploy thất bại hoặc bị bỏ qua.

## 9. Annotation scanning và Servlet registration

Các annotation như WebServlet, WebFilter, WebListener thuộc Servlet API. Khi đổi namespace, import và bytecode của class khai báo annotation phải đổi theo. Tomcat scan classes để tìm annotations và web fragments theo quy tắc của container; một class cũ không tự trở thành Jakarta component.

~~~java
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.ServletException;
import java.io.IOException;

@WebFilter(urlPatterns = "/*")
public final class RequestMarkerFilter implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        chain.doFilter(request, response);
    }
}
~~~

Nếu ứng dụng dùng Spring Boot, framework có thể đăng ký Filter/Servlet qua bean hoặc ServletContextInitializer thay vì annotation scan trực tiếp. Cần kiểm tra **cơ chế registration thực**: class đã được component scan chưa, filter order có đúng không, dispatcher types có còn giống trước không và URL patterns có còn khớp context path không.

### Vì sao deploy thành công nhưng filter không chạy?

- Descriptor metadata-complete hoặc fragment ordering làm thay đổi annotation scanning.
- Filter class còn triển khai javax.servlet.Filter, không phải jakarta.servlet.Filter.
- Dependency chứa web-fragment cũ bị bỏ qua hoặc lỗi parse.
- Spring Security filter chain được tạo từ version cũ hoặc không tương thích.
- URL pattern/dispatcher type hoặc registration order đổi khi nâng framework.

Đừng chỉ kiểm tra rằng Tomcat báo Context started. Hãy gửi request thực qua từng dispatcher path (REQUEST, FORWARD, ERROR, ASYNC nếu ứng dụng dùng) và xác minh filter/listener thực sự hoạt động.

## 10. ServletContainerInitializer và Service Provider Interface

Nhiều framework/thư viện tích hợp với Servlet container qua **ServletContainerInitializer (SCI)**. Container phát hiện provider theo SPI, thường qua file dưới META-INF/services. Namespace của interface thay đổi nên tên file service và provider implementation cũng phải đổi.

Java EE cũ có thể khai báo:

~~~text
META-INF/services/javax.servlet.ServletContainerInitializer
~~~

Jakarta Servlet dùng:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

Nội dung file service là tên fully qualified của implementation class. Nếu file vẫn có tên cũ hoặc implementation chỉ triển khai javax.servlet.ServletContainerInitializer, Tomcat Jakarta sẽ không nhận nó như provider của SPI mới.

### Các SPI khác cũng cần kiểm tra

- Listener, initializer và pluggability scanning của framework.
- ServiceLoader provider trong META-INF/services.
- Tên class được cấu hình bằng string trong XML/properties.
- Reflection qua Class.forName, loadClass, method signature string.
- Agent/instrumentation hooks và framework auto-configuration.
- JSP tag handler và thư viện EL tích hợp.

Không chỉ grep imports. **Tên package có thể nằm trong file text, binary constant pool, service descriptor, XML, TLD hoặc configuration được sinh ra trong build**.

## 11. JSP, EL và tag libraries

Ứng dụng dùng JSP có thêm nhiều điểm liên kết ngoài Servlet class:

- JSP compiler/Jasper phải tương thích Servlet API và JSP specification của Tomcat.
- Tag handler classes trong TLD phải biên dịch với namespace phù hợp.
- EL resolvers, functions và listeners có thể phụ thuộc API version.
- JSTL hoặc thư viện tag có thể cần artifact Jakarta riêng.
- Custom JSP tag classes, validators và listeners phải chuyển import/package đúng.

Một ứng dụng REST-only không có JSP có thể không gặp các vấn đề này. Nhưng với WAR có JSP, kiểm tra cả **biên dịch JSP lúc runtime** và request thực đầu tiên tới từng JSP quan trọng. JSP compile thành công ở môi trường cũ không chứng minh Tomcat mới dùng đúng tag library.

Nếu có JSP precompile ở build, bảo đảm Jasper/compiler plugin và target Servlet/JSP version tương thích với container runtime. Không chép generated classes từ Tomcat 9 sang Tomcat 10 rồi giả định bytecode vẫn hợp lệ.

## 12. Reflection strings, configuration và generated metadata

Các công cụ thay import tự động thường bỏ sót package nằm trong chuỗi:

~~~java
// Các ví dụ sau không được compiler kiểm tra như một import:
Class<?> filterType = Class.forName("javax.servlet.Filter");
String apiName = "javax.servlet.http.HttpServletRequest";
~~~

Khi chuyển sang Jakarta, những string thuộc API Jakarta tương ứng phải được cập nhật. Tuy nhiên, không được thay các tên javax thuộc Java SE hoặc một dependency chưa migrate. Reflection có thể nằm trong:

- XML bean definitions và class-name properties.
- JSON/YAML cấu hình plugin/extension.
- Script khởi tạo, build plugin hoặc test harness.
- Service registry, plugin manifest và OSGi metadata.
- Bytecode instrumentation, APM agent hoặc code sinh tự động.

Hãy kiểm tra cả **artifact cuối cùng**, không chỉ source tree. Build có thể sinh descriptor từ template, annotation processor hoặc plugin, khiến file trong WAR khác file đã sửa trong repository.

## 13. Dùng Apache Tomcat Jakarta EE Migration Tool khi nào?

Apache Tomcat cung cấp **Jakarta EE Migration Tool** để hỗ trợ chuyển ứng dụng Java EE sang Jakarta EE bằng cách biến đổi artifact. Công cụ hữu ích khi cần chuyển một WAR cũ hoặc dependency không có source, nhưng không nên xem nó như phép nâng cấp đảm bảo toàn bộ ứng dụng chạy đúng.

Một migration tool có thể biến đổi những tham chiếu namespace trong class files và các resource phù hợp như descriptor/configuration, JSP hoặc service metadata tùy phiên bản công cụ. Mục tiêu điển hình là chuyển ứng dụng Java EE 8 sang namespace Jakarta EE 9. Hãy đọc README/release notes của **đúng phiên bản tool**, vì danh sách file được xử lý và phạm vi chuyển đổi có thể khác.

### Quy trình dùng tool theo cách có thể kiểm soát

1. Lưu artifact WAR gốc, checksum, dependency manifest và cấu hình triển khai.
2. Chạy tool trên **bản sao** của WAR trong build pipeline riêng.
3. Xuất WAR đã chuyển đổi thành artifact mới, không ghi đè file nguồn.
4. Liệt kê diff/nội dung đã biến đổi và kiểm tra các service descriptors/XML/TLD/JSP.
5. Deploy trên Tomcat Jakarta mục tiêu ở staging.
6. Kiểm thử toàn bộ luồng ứng dụng, đặc biệt authentication, filters, listeners, persistence, transactions và sessions.
7. Lưu lại phiên bản tool, options, log và checksum của input/output để tái lập.

Ví dụ dòng lệnh ở mức khái niệm:

~~~bash
# Tên JAR và cú pháp cụ thể phải lấy từ release của tool đã chọn.
java -jar jakartaee-migration-tool.jar \
  orders-javaee.war \
  orders-jakarta.war
~~~

Không coi tên file ở ví dụ là tên phát hành cố định. Artifact tool thường được phân phối với version/suffix cụ thể; tải từ nguồn chính thức, pin version và kiểm tra checksum.

### Tool không làm những việc sau

- Không tự nâng Spring, Hibernate, Security, logging hoặc mọi thư viện bên thứ ba lên release Jakarta tương thích.
- Không tự sửa business logic hoặc thay đổi semantics của API đã được nâng specification.
- Không bảo đảm custom reflection strings, encrypted/binary configuration hoặc mọi format độc quyền đều được biến đổi đúng.
- Không biến Tomcat thành Jakarta EE application server có đầy đủ CDI, EJB, JPA server-managed hay messaging runtime.
- Không thay thế compile, integration tests, security review hoặc performance tests.
- Không bảo đảm serialized sessions, cache entries hay dữ liệu trao đổi giữa hai thế hệ application có thể đọc lẫn nhau.

**Ưu tiên source migration và build lại** khi source được kiểm soát. Migration tool phù hợp như một bước chuyển đổi có kiểm soát cho artifact, hoặc để giảm khối lượng thay đổi thủ công trong giai đoạn chuyển tiếp. Không chạy tool lặp nhiều lần lên cùng một WAR đã được chuyển đổi; namespace có thể bị biến đổi sai hoặc artifact khó truy nguyên.

## 14. Nâng các dependency bên thứ ba theo namespace

Một WAR thường có hàng chục thư viện. Việc Servlet API đổi namespace chỉ là một phần của migration; các dependency khác có thể cần release line Jakarta riêng.

| Thành phần | Việc cần kiểm tra |
|---|---|
| Spring Framework / Spring Boot | Chọn nhánh hỗ trợ jakarta.servlet và JDK/container mục tiêu |
| Spring Security | Filter chain, servlet integration, OAuth/SAML adapters, config API |
| Persistence provider | javax.persistence hay jakarta.persistence; mapping/DDL/runtime behavior |
| Bean Validation provider | Annotation namespace và provider tương thích |
| JAX-RS implementation | API namespace, servlet integration và provider discovery |
| JSON/XML binding | Jackson modules, JAXB API/runtime và generated classes |
| JSP/JSTL/taglibs | Jakarta artifacts, tag handlers, TLD và EL compatibility |
| Logging/APM/monitoring agents | Servlet instrumentation, bytecode transformation và supported Tomcat |
| Authentication/SSO SDK | Filters/listeners, session integration, container APIs |
| Custom shared libraries | Method signatures, service descriptors, reflection và classloading |

Không chỉ tìm thư viện nào compile được. Một agent APM có thể attach lúc runtime và instrument javax.servlet APIs; nếu agent chưa hỗ trợ Jakarta, ứng dụng có thể chạy nhưng mất tracing hoặc startup lỗi. Tương tự, một thư viện authentication filter cũ có thể bị container từ chối vì interface khác namespace.

### Dependency tree không đủ để phát hiện mọi tham chiếu

Maven:

~~~bash
mvn dependency:tree -Dverbose
mvn dependency:tree -Dincludes=javax.servlet:*,jakarta.servlet:*
~~~

Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency servlet-api --configuration runtimeClasspath
~~~

Đọc cả **compileClasspath, runtimeClasspath và WAR contents**. Dependency có thể được thêm bởi plugin, profile, shaded JAR hoặc build task riêng.

### Dùng jdeps và javap để soi bytecode

~~~bash
# Phân tích phụ thuộc class của một thư viện/JAR.
jdeps --recursive --verbose:class path/to/legacy-library.jar

# Xem method descriptor và constant pool của class đã biên dịch.
javap -classpath path/to/legacy-library.jar -verbose \
  com.example.LegacyServletFilter
~~~

jdeps giúp phát hiện class-level dependencies mà công cụ có thể phân tích; javap cho thấy class descriptors/constant pool. **Không công cụ nào trong hai lệnh này bảo đảm phát hiện tất cả reflection strings, cấu hình XML, service descriptors hoặc generated files**. Kết hợp với grep source/resources, unzip WAR và runtime integration tests.

## 15. Quét artifact và repository trước khi migration

Lập inventory theo từng loại bằng chứng:

| Nơi tìm | Dấu vết | Công cụ/kiểm tra |
|---|---|---|
| Source Java/Kotlin | Imports và fully qualified names | IDE search, grep/ripgrep |
| Build descriptors | Maven/Gradle coordinates, plugin versions | dependency tree, dependencyInsight |
| WAR libraries | API/framework cũ được đóng gói | jar tf, dependency analysis |
| Class files | Constant pool/method descriptors | jdeps, javap |
| META-INF/services | SPI interface và provider | unzip/jar tf, đọc file |
| XML/TLD/JSP | Namespace/schema/class names | XML inspection, text search |
| Properties/YAML | Reflection class names, package strings | Search và config review |
| Runtime agent | Instrumentation theo Servlet API | Vendor compatibility matrix |
| External integrations | API contract/session/cache/serialized objects | Integration inventory và test |

Một lệnh search source minh họa trên repository:

~~~bash
rg -n "javax\\.servlet|javax\\.persistence|javax\\.validation|javax\\.ws\\.rs" \
  src pom.xml build.gradle settings.gradle
~~~

Đây là tìm kiếm ban đầu, không phải migration script. Có thể còn package trong subprojects, generated sources, buildSrc, plugin, file XML hoặc tên class được lưu trong binary. Ngược lại, một số match javax.persistence trong tài liệu lịch sử/test fixture có thể không thuộc runtime. **Phân loại từng match trước khi sửa**.

### Lưu manifest compatibility

Tạo bảng nội bộ theo từng artifact:

| Artifact | Version hiện tại | API namespace | Phiên bản đích | Chủ sở hữu |
|---|---|---|---|---|
| orders.war | 4.8.x | javax.servlet | Jakarta Servlet 6.0 | Team Orders |
| security adapter | 2.x | javax.servlet | Release Jakarta tương thích | IAM |
| custom taglib | 1.x | javax.servlet/JSP cũ | Jakarta taglib build | Web Platform |
| APM agent | 1.x | Vendor-specific | Bản hỗ trợ Tomcat mục tiêu | SRE |

Các giá trị là ví dụ để lập inventory, không phải version recommendation. Đừng nâng tất cả thư viện một lượt nếu chưa biết dependency nào thay đổi API hoặc behavior.

## 16. Một WAR cho Tomcat 9 và Tomcat 10 có khả thi không?

Thông thường, **một binary WAR không thể trực tiếp triển khai nguyên trạng trên cả hai container** nếu nó dùng Servlet API cụ thể: Tomcat 9 yêu cầu javax.servlet còn Tomcat 10 yêu cầu jakarta.servlet. Việc đưa cả hai API vào WAR không giải quyết được vì một Filter/Servlet phải triển khai đúng interface mà container gọi.

Có ba hướng kiến trúc:

### A. Hai artifact từ source dùng chung

Tách business logic và domain/service code khỏi web adapter:

~~~text
orders-domain/
orders-service/
orders-web-javax/       -> WAR cho Tomcat 9
orders-web-jakarta/     -> WAR cho Tomcat 10+
~~~

Hai web modules có thể dùng chung domain/service JAR không phụ thuộc Servlet API. Adapter/controller/filter/Servlet-specific code được build riêng cho từng namespace. Cách này tăng chi phí build/test nhưng tạo ranh giới rõ và có thể duy trì trong giai đoạn chuyển tiếp.

### B. Một source tree, hai build profiles/source sets

Có thể dùng Maven profiles hoặc Gradle source sets để chọn dependencies và source adapter. Cần đảm bảo mỗi profile tạo artifact độc lập, reproducible và không để cả hai API cùng nằm trên classpath runtime. Tránh các điều kiện runtime phức tạp kiểu reflection để tự phát hiện javax hay jakarta ở mọi lớp.

### C. Chuyển đổi WAR ở pipeline

Build WAR Java EE, dùng migration tool tạo WAR Jakarta, rồi test/deploy riêng. Đây có thể là bước chuyển tiếp hữu ích khi source khó đổi ngay; vẫn phải kiểm tra dependency và behavior. Giữ WAR gốc như artifact có version riêng.

### Không nên làm

- Đóng gói hai Servlet API vào cùng WEB-INF/lib và hy vọng classloader chọn đúng.
- Dùng shading/relocation tùy tiện trên toàn bộ dependency mà không hiểu SPI và reflection.
- Cho hai phiên bản app dùng chung cache/session serialized data khi class names khác.
- Dùng một WAR đã migrate để rollback về Tomcat 9 mà không giữ artifact javax gốc.

## 17. Session và serialized data trong thời gian rolling upgrade

Đây là rủi ro dễ bị bỏ qua. Một HttpSession có thể chứa object được serialize, cache entry, distributed session record hoặc message payload với class names và serialVersionUID cụ thể. Khi ứng dụng cũ dùng javax ecosystem còn ứng dụng mới dùng jakarta ecosystem, **các kiểu API và một số object graph có thể không tương thích**.

Ví dụ, session attribute chứa object của thư viện authentication hoặc framework có field/type tham chiếu javax.servlet. Phiên bản mới không thể deserialize object đó như một class Jakarta chỉ vì package gần giống. Một external Redis session store không tự giải quyết vấn đề nếu nó chỉ giữ serialized Java objects.

### Chiến lược an toàn

1. **Drain sessions:** cho user đăng nhập lại hoặc chờ session cũ hết hạn theo policy trước cutover.
2. **Versioned session schema:** chỉ lưu dữ liệu nghiệp vụ đơn giản/ổn định, không lưu container-specific objects.
3. **Explicit migration:** chuyển dữ liệu qua DTO/schema trung lập thay vì deserialize tùy tiện class cũ trong app mới.
4. **Isolated session namespace/store:** dùng namespace/cache key khác giữa hai release trong giai đoạn rollout.
5. **Rollback policy:** nếu rollback về app javax, bảo đảm session do app Jakarta tạo không gây lỗi khi app cũ đọc.

Không xóa toàn bộ session production chỉ để đơn giản hóa rollout nếu chưa đánh giá tác động người dùng. Lựa chọn giữa forced re-login, dual-store và drain cần dựa trên mức độ quan trọng của session, security và khả năng phục hồi.

### Kiểm tra những dữ liệu khác ngoài HttpSession

- Cache distributed có serialized DTO/entity.
- Message queue payload chứa tên class Java.
- Scheduled jobs/checkpoints lưu object Java.
- HTTP session replication giữa Tomcat nodes.
- SSO/security context và remember-me tokens.
- JNDI resource bindings và custom factories.

Ưu tiên payload/schema versioned, JSON/Avro/Protobuf hoặc định dạng trung lập có compatibility rules khi các phiên bản ứng dụng cần giao tiếp trong thời gian rollout.

## 18. Tương thích giữa các node trong rolling deployment

Một rolling deployment có thể tạm thời chạy đồng thời **Tomcat 9 + WAR javax** và **Tomcat 10 + WAR Jakarta**. Điều đó chỉ an toàn khi các node không phụ thuộc việc chia sẻ trực tiếp Servlet objects, session serialized classes hoặc container-specific cache.

Đừng nghĩ một load balancer có thể biến hai loại WAR thành một ứng dụng tương thích. Load balancer chỉ route request; nó không chuyển đổi Java object, servlet filter, session class hay dependency namespace.

### Những gì có thể chia sẻ giữa hai thế hệ

| Tài nguyên | Có thể chia sẻ? | Điều kiện |
|---|---|---|
| Stateless REST API | Thường có | Contract, authentication và response semantics tương thích |
| Database schema | Có thể | Expand/contract migration, app cũ và mới cùng đọc/ghi trong giai đoạn chuyển |
| Object storage | Có thể | Object key, metadata và ACL độc lập container |
| Message queue | Có thể | Payload schema versioned, consumer tương thích ngược/tiến |
| Redis key/value JSON | Có thể | Schema ổn định, versioning và TTL rõ |
| Java serialized HttpSession | Rủi ro cao | Cùng class graph/serialVersionUID, thường không nên giả định |
| Tomcat internal session manager state | Không nên chia sẻ tùy tiện | Phụ thuộc container/version/config |
| Compiled JSP/work directory | Không | Work files riêng theo container và webapp |
| WAR/webapp directory | Không dùng làm shared mutable area | Artifact triển khai immutable |

### Triển khai theo mô hình expand/contract

1. Mở rộng API/database contract để cả app cũ và app mới cùng hoạt động.
2. Deploy Jakarta version ở một nhóm canary tách session/work namespace.
3. Xác nhận downstream integrations và message payload tương thích.
4. Chuyển dần traffic, drain sessions hoặc buộc đăng nhập lại theo kế hoạch.
5. Sau khi app cũ đã ngừng, mới xóa compatibility code/schema cũ trong release sau.

Nếu cần rollback, database/message contract vẫn phải tương thích với phiên bản cũ. **Rollback WAR không tự rollback schema hoặc external session data**.

## 19. Chiến lược migration theo từng giai đoạn

Một migration lớn nên được chia thành các cổng kiểm soát để xác định lỗi phát sinh ở đâu.

~~~mermaid
flowchart TD
    A["1. Inventory WAR, JDK, Tomcat, dependencies"] --> B["2. Chọn target Servlet/Jakarta versions"]
    B --> C["3. Nâng framework và third-party libraries"]
    C --> D["4. Chuyển source, descriptors, SPI, JSP"]
    D --> E["5. Build WAR Jakarta và inspect artifact"]
    E --> F["6. Unit + integration tests trên Tomcat target"]
    F --> G{"Gate đạt?"}
    G -->|Không| C
    G -->|Có| H["7. Canary và traffic/session strategy"]
    H --> I["8. Theo dõi, chuyển traffic"]
    I --> J["9. Retire Java EE nodes, giữ rollback window"]
    J --> K["10. Xóa compatibility code ở release sau"]
~~~

### Giai đoạn 1 — Baseline và inventory

Ghi nhận JDK, Tomcat, Servlet/JSP spec, framework, dependency tree, build plugins, runtime agents, WAR checksum, startup options, context descriptors và những external stores. Lưu baseline của startup time, memory, request latency, error rate và throughput để so sánh sau migration.

### Giai đoạn 2 — Chọn target đồng bộ

Chọn JDK/Tomcat/Servlet/framework/API versions theo ma trận hỗ trợ. Đừng nâng đồng thời JDK major, Tomcat major, Spring major, database driver và logging stack nếu không có test coverage đủ để khoanh vùng. Nếu buộc phải nâng nhiều thành phần, lập các release gates độc lập.

### Giai đoạn 3 — Dependency trước, source sau

Nâng framework và libraries lên các release Jakarta tương thích; sau đó chuyển imports, annotations, descriptors, SPI, reflection strings và JSP/TLD. Compile lại tất cả modules và integration adapters. Không giữ API cũ như một runtime dependency ngầm.

### Giai đoạn 4 — Artifact và runtime validation

Inspect WAR, kiểm tra bytecode, service descriptors, dependency scopes và startup logs. Deploy trên đúng Tomcat/JDK mục tiêu với cấu hình production-like. Chạy smoke tests, authentication, session, database, file upload, JSP, JNDI, TLS và monitoring.

### Giai đoạn 5 — Canary và rollout

Deploy một nhóm nhỏ có routing tách biệt, theo dõi 5xx, classloading, memory, GC, latency, thread pools, session failures, message lag và external dependency behavior. Chỉ tăng traffic khi gate đạt. Giữ rollback artifact gốc và runbook có owner.

## 20. Build pipeline cho artifact Jakarta có thể tái lập

Build phải pin version của JDK, compiler, framework, Tomcat target API, plugins và migration tool nếu có. Artifact output cần phân biệt rõ namespace để không deploy nhầm WAR.

Ví dụ Maven WAR:

~~~xml
<packaging>war</packaging>

<properties>
    <maven.compiler.release>17</maven.compiler.release>
    <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    <jakarta.servlet.version>6.0.0</jakarta.servlet.version>
</properties>

<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>\${jakarta.servlet.version}</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
~~~

Đây là fragment build minh họa cho một target tương thích Servlet 6.0; compiler release 17 và API version phải khớp JDK/framework/container thực tế. **Không coi đây là pom.xml hoàn chỉnh**: plugin WAR, Spring/framework, tests và dependency constraints còn tùy ứng dụng.

### Kiểm tra trước khi publish artifact nội bộ

~~~bash
mvn clean verify
jar tf target/orders.war
sha256sum target/orders.war
~~~

Trên Windows có thể dùng công cụ checksum tương ứng. Mục đích là build từ source sạch, kiểm tra WAR và lưu checksum/manifest; không dùng lệnh này để thay thế deploy test. Nếu build pipeline chạy cả Java EE và Jakarta profiles, **đặt tên output khác nhau** và kiểm tra metadata của từng artifact.

### Build gates cần có

- Dependency tree không có Servlet API runtime scope bị đóng gói sai.
- Không còn source imports Jakarta/Java EE lẫn lộn trong module runtime target.
- SPI service descriptors dùng tên interface đúng namespace.
- XML/TLD/JSP schema và provider versions hợp lệ.
- Static analysis/dependency scanning không phát hiện dependency cũ chưa được chấp thuận.
- Integration tests chạy qua embedded/external Tomcat tương ứng, không chỉ MockMvc.
- WAR startup và undeploy sạch, không rò rỉ thread/classloader.

## 21. Kiểm thử nào chứng minh migration thành công?

Không nên dừng ở unit test. Namespace migration tác động đến **ranh giới container**, nên test phải chạy với đúng Tomcat runtime và WAR đã build.

| Nhóm test | Kiểm tra | Dấu hiệu đạt |
|---|---|---|
| Deployment | WAR deploy/start/stop | Context start không có class/SPI errors |
| Servlet | Servlet, Filter, Listener, async | Được register và chạy đúng mapping/order |
| Security | Authentication/authorization/CSRF | Login, logout, session và denied access đúng |
| Session | Create, invalidate, expiry, serialization | Không mất hoặc đọc nhầm session ngoài policy |
| JSP/EL | JSP compile, taglibs, expression | Không thiếu tag handler/EL classes |
| Persistence | ORM, transaction, validation | CRUD/commit/rollback đúng |
| JNDI | DataSource/resource lookup | Name, factory và connection pool hoạt động |
| REST/API | JSON/XML, validation, exception mapping | Contract và status codes không đổi ngoài dự kiến |
| File handling | Multipart, upload/download | Kích thước, charset, temp cleanup đúng |
| TLS/proxy | HTTPS, forwarded headers, redirects | Scheme/host/security headers đúng |
| Observability | Logs, metrics, traces | APM agent hỗ trợ Jakarta và không mất spans |
| Lifecycle | Redeploy, undeploy, shutdown | Không leak threads, executors, classloaders |
| Performance | Load/soak tests | Latency/throughput/resource trong SLO |

### Test qua container thật

MockMvc hoặc unit tests hữu ích để kiểm tra controller, nhưng có thể không chạy Coyote parser, Tomcat annotation scanning, JSP compiler, Connector hoặc container classloader. Tạo integration environment chứa **Tomcat target và WAR cuối cùng**. Với embedded Tomcat, khởi động đúng Spring Boot artifact và xác minh actual embedded version.

### Kiểm tra lỗi tiêu cực

- Thử endpoint yêu cầu auth với anonymous user.
- Thử role không được phép và CSRF policy.
- Gửi malformed multipart/JSON, file quá lớn và Unicode.
- Kiểm tra không có servlet/filter cũ bị bỏ qua một cách âm thầm.
- Kiểm tra session từ release cũ theo policy migration.
- Kiểm tra startup fail fast nếu dependency bắt buộc không tương thích, thay vì deploy nửa hoạt động.

## 22. Lỗi runtime thường gặp khi javax/jakarta không khớp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| NoClassDefFoundError: javax/servlet/... | WAR/dependency cũ chạy trên Tomcat Jakarta | Nâng/rebuild dependency hoặc migration tool có kiểm chứng |
| NoClassDefFoundError: jakarta/servlet/... | Artifact Jakarta chạy trên Tomcat 9 hoặc thiếu API runtime | Chọn Tomcat Jakarta tương thích, kiểm tra scope |
| ClassCastException giữa javax và jakarta | Hai namespace bị trộn hoặc classloader duplicate | Kiểm tra interface đầy đủ, WAR libs và dependency tree |
| NoSuchMethodError / AbstractMethodError | API/implementation version không khớp | Align versions, kiểm tra method descriptors |
| ServletContainerInitializer không chạy | META-INF/services dùng tên cũ/provider cũ | Cập nhật SPI và provider implementation |
| Filter/listener không được gọi | Annotation, fragment, registration hoặc namespace cũ | Kiểm tra web.xml, scanning và startup logs |
| JSP/tag handler class not found | JSP/JSTL/taglib cũ | Dùng Jakarta-compatible taglib và compile lại |
| Bean Validation không hoạt động | javax.validation/jakarta.validation mismatch | Nâng API và provider đồng bộ |
| Persistence provider lỗi lúc bootstrap | JPA API/ORM namespace mismatch | Chọn ORM/provider hỗ trợ Jakarta |
| APM mất servlet spans | Agent chưa hỗ trợ Servlet/Jakarta target | Nâng agent và kiểm thử instrumentation |
| Session deserialize failure | Serialized object graph cũ không tương thích | Drain/migrate/expire theo policy |
| Deploy thành công nhưng 404 route | Registration/annotation/context mapping thay đổi | Test actual mappings và startup diagnostics |

Không fix bằng cách thêm mọi JAR API vào WEB-INF/lib. Điều đó có thể che một lỗi NoClassDefFoundError nhưng tạo lỗi classloader khó hơn và có thể làm runtime không an toàn.

## 23. Phân biệt lỗi namespace với lỗi Java/JDK hoặc Servlet specification

Sau migration, không phải mọi lỗi startup đều do javax/jakarta. Tomcat major mới cũng có thể nâng **minimum Java version**, Servlet specification, JSP/EL behavior, TLS defaults và thư viện nội bộ. Một dependency có thể yêu cầu JDK mới hơn, method Servlet đã thay đổi hoặc API đã deprecated/removed.

Khi gặp lỗi, phân nhóm:

| Lỗi | Dấu hiệu | Hướng xác minh |
|---|---|---|
| Namespace mismatch | ClassNotFound/NoClassDefFound có javax hoặc jakarta | Dependency tree, bytecode, Tomcat API |
| Java baseline mismatch | UnsupportedClassVersionError hoặc API JDK không có | Java runtime version, compiler release |
| Servlet spec mismatch | NoSuchMethodError, method/API không tồn tại | Servlet API target và Tomcat specification |
| Third-party binary mismatch | AbstractMethodError/LinkageError | Framework/provider versions |
| Descriptor schema mismatch | Parse/deploy warning hoặc deployment failure | web.xml schema/version |
| Runtime behavior change | Request/security/encoding behavior khác | Spec release notes và regression tests |
| TLS/default security change | Handshake hoặc client compatibility failure | JDK/Tomcat TLS configuration |

### Không chỉ đổi namespace rồi giữ nguyên JDK

Ví dụ build target Java 17 nhưng production JVM vẫn Java 11 sẽ gây lỗi class version dù mọi imports Jakarta đúng. Ngược lại, nâng JDK mà không nâng Tomcat/framework tương thích có thể tạo lỗi khác. Ghi rõ compiler release, runtime JDK, Tomcat release và framework baseline trong deployment manifest.

### Đọc release notes và migration guides

Khi đổi Tomcat major, đọc migration guide cho các thay đổi Connector, Host/Context, logging, classloader, TLS và default values. Khi đổi Servlet specification, xem API additions/removals/deprecations và behavioral changes. **Namespace migration là một phần của nâng cấp nền tảng, không phải toàn bộ nội dung nâng cấp**.

## 24. API javax và jakarta có thể cùng tồn tại trong một JVM không?

Về mặt JVM, hai package là hai tập class khác nhau và có thể xuất hiện cùng lúc nếu dependencies mang chúng vào. Nhưng điều đó không tạo ra một cầu nối tự động:

~~~java
// Hai interface khác nhau:
javax.servlet.Filter legacyFilter = ...;
jakarta.servlet.Filter jakartaFilter = ...;

// Không thể gán trực tiếp:
// jakartaFilter = legacyFilter;
~~~

Một adapter chỉ có thể chuyển đổi nếu **định nghĩa rõ ranh giới và chuyển đổi semantics**. Servlet request/response có nhiều lifecycle rules, async behavior, dispatch types, stream ownership và security attributes; việc viết wrapper chung rất dễ thiếu hành vi hoặc tạo lỗ hổng. Không xây adapter tổng quát chỉ bằng cách wrap vài method cùng tên.

### Khi cùng tồn tại có thể chấp nhận?

- Một tiến trình có hai web applications độc lập, mỗi app có runtime/bridge được thiết kế và kiểm thử rõ.
- Một migration tool chuyển đổi một WAR thành Jakarta artifact, trong khi WAR cũ vẫn được triển khai ở Tomcat 9 khác.
- Một hệ thống tách service/process để hai thế hệ API giao tiếp qua HTTP/message contract trung lập.

### Khi không nên cố gắng?

- Một Servlet Filter cũ được kỳ vọng đăng ký trực tiếp vào Tomcat 10.
- Một library dùng javax.servlet trong method signature được gọi từ framework Jakarta mà không có adapter tương thích.
- Hai ứng dụng dùng chung session objects serialized qua class namespace.
- Một WAR đóng gói cả hai Servlet API và trông chờ container tự chọn.

**Ranh giới process/API contract thường dễ kiểm soát hơn ranh giới classloader để trộn hai thế hệ Servlet.**

## 25. JNDI, DataSource và các resource factories

JNDI core nằm trong Java SE và package javax.naming vẫn giữ nguyên. Tuy nhiên, **resource factory hoặc framework tích hợp JNDI có thể phụ thuộc Java EE/Jakarta APIs**. Đừng đổi tất cả javax.naming sang jakarta.naming; package Jakarta Naming API không phải là cách thay thế JNDI của JDK.

Kiểm tra:

- Resource factory class trong server.xml/Context descriptor.
- DataSource implementation và JDBC driver version.
- Transaction manager/JTA integration nếu dùng.
- Naming references trong web.xml và annotation.
- Custom ObjectFactory/InitialContextFactory.
- Framework có tạo resource binding hay chỉ lookup qua JNDI.

Tomcat có thể cung cấp JNDI naming cho web applications và quản lý một số resources như DataSource, nhưng không tự trở thành full Jakarta EE transaction server. Nếu ứng dụng phụ thuộc JTA hoặc một container-managed service ngoài phạm vi Tomcat, cần chọn implementation và lifecycle đúng.

Ví dụ lookup JNDI core vẫn dùng javax.naming:

~~~java
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public DataSource lookupDataSource() throws NamingException {
    InitialContext context = new InitialContext();
    return (DataSource) context.lookup("java:comp/env/jdbc/Orders");
}
~~~

Đoạn trên dùng JNDI/JDBC Java SE nên package javax.naming và javax.sql là đúng, kể cả khi Servlet application đã chuyển sang Jakarta. DataSource implementation, transaction integration và descriptor vẫn cần kiểm tra compatibility riêng.

## 26. JAX-RS, JPA và Validation: package chuyển nhưng semantics cũng cần test

Một ứng dụng có thể chuyển Servlet thành công nhưng vẫn thất bại khi khởi tạo ORM hoặc REST framework. Lý do là các API khác cũng có namespace riêng và provider phải tương thích.

### Persistence

- Kiểm tra imports/entity annotations từ javax.persistence sang jakarta.persistence nếu dùng Jakarta Persistence.
- Nâng provider (ví dụ ORM) sang release hỗ trợ API Jakarta mục tiêu.
- Kiểm tra persistence.xml schema/version, converters, listeners, custom types và enhancement plugins.
- Kiểm thử schema validation, migration, transaction boundaries, lazy loading và query behavior.
- Không chạy database schema destructive migration cùng lúc với namespace rollout nếu chưa có rollback strategy.

### Bean Validation

- Kiểm tra javax.validation annotations trong DTO/entity và jakarta.validation tương ứng.
- Nâng provider và integration module cùng version.
- Kiểm tra message interpolation, custom ConstraintValidator và dependency injection.
- Test cả request validation lẫn validation khi persist entity.

### JAX-RS

- Nâng API và implementation cùng namespace.
- Kiểm tra Servlet integration/filter/initializer.
- Kiểm tra provider discovery, MessageBodyReader/Writer và exception mappers.
- Test media types, multipart, JSON/XML và authentication filters.

### JAXB và các API khác

Một số API từng được phân phối trong Java EE nhưng không còn đi kèm JDK ở các phiên bản Java mới; cần khai báo API/runtime dependency riêng. Xác minh artifact đúng namespace, không dựa vào JDK của máy developer có thể vô tình chứa module cũ.

## 27. Kiểm soát thay đổi security khi chuyển framework

Nâng Spring Security hoặc thư viện authentication cùng namespace migration có thể làm thay đổi filter chain, default CSRF, request matcher, cookie/session behavior và method authorization. Một ứng dụng vẫn trả 200 cho health check **không chứng minh security behavior giữ nguyên**.

Kiểm thử:

1. Anonymous user gọi endpoint protected phải bị từ chối theo policy.
2. User authenticated nhưng thiếu role/scope không truy cập được resource khác.
3. Session fixation protection, logout và cookie flags vẫn hoạt động.
4. CSRF policy cho browser/session-based endpoints không bị vô tình tắt.
5. CORS preflight và allowed origins/methods/headers giữ đúng contract.
6. TLS termination/forwarded headers không làm ứng dụng tin proxy không đáng tin.
7. Error pages không lộ stack trace, package path hoặc dependency versions.
8. APM/security agents hỗ trợ Jakarta và không instrument sai classloader.

Không chuyển các lỗi migration thành “allow all” để test pass. Đặc biệt, một filter security cũ có thể không được đăng ký sau khi đổi namespace; cần **xác minh filter chain thực tế** qua logs/test thay vì chỉ kiểm tra file cấu hình.

## 28. Rollback: giữ artifact, session và data contract tương thích

Rollback từ Jakarta/Tomcat 10+ về Java EE/Tomcat 9 không phải lúc nào cũng chỉ đổi image tag. App mới có thể đã ghi session, cache hoặc message payload mà app cũ không hiểu; database schema cũng có thể đã được mở rộng hoặc thay đổi.

### Chuẩn bị trước rollout

- Lưu WAR javax gốc, image digest, dependency manifest và cấu hình Tomcat/JDK cũ.
- Xác minh build/redeploy được artifact cũ trong thời gian rollback window.
- Giữ database schema backward-compatible theo expand/contract.
- Tách session namespace/store hoặc xác định forced re-login strategy.
- Giữ message payload có version và consumer tương thích.
- Ghi rõ các thao tác external side effects cần reconcile.

### Khi cần rollback

1. Dừng tăng traffic cho Jakarta nodes.
2. Giữ lại logs/metrics/traces và artifact lỗi để phân tích.
3. Chuyển routing về Java EE nodes nếu database/API contract còn tương thích.
4. Không để app cũ đọc session/cache mới nếu serialized schema không tương thích.
5. Reconcile jobs/messages/transactions phát sinh trong thời gian rollout.
6. Kiểm tra health, authentication, request error rate và database behavior sau rollback.
7. Giữ namespace và build metadata để không deploy nhầm artifact ở lần sau.

Nếu migration đã thực hiện một thay đổi dữ liệu không thể rollback trực tiếp, dùng **forward fix hoặc data migration có kế hoạch** thay vì khôi phục binary cũ một cách mù quáng.

## 29. Runbook chẩn đoán sau khi chuyển sang Tomcat Jakarta

Khi ứng dụng không deploy hoặc hoạt động thiếu chức năng, xử lý theo thứ tự:

### Bước 1 — Xác định target runtime

Ghi JDK version, Tomcat version, Servlet specification, Spring/framework version, WAR checksum, classloader configuration và startup command. Xác nhận đúng instance/container đã nhận request.

### Bước 2 — Phân loại exception đầu tiên

| Exception/dấu hiệu | Hướng điều tra đầu tiên |
|---|---|
| NoClassDefFoundError javax/servlet | Dependency cũ trên Tomcat Jakarta |
| NoClassDefFoundError jakarta/servlet | WAR Jakarta trên Tomcat 9 hoặc API scope thiếu |
| ClassCastException | Namespace hoặc classloader duplication |
| NoSuchMethodError | Servlet/framework/provider version lệch |
| ServiceConfigurationError | META-INF/services và provider class |
| XML parse/schema error | web.xml, web-fragment, TLD, persistence descriptor |
| JSP compile error | Jasper/JSP/taglib compatibility |
| UnsupportedClassVersionError | JDK runtime thấp hơn build target |
| Session deserialization error | Object graph/session schema giữa releases |

Tìm **exception đầu tiên** trong chuỗi cause. Lỗi phía sau có thể chỉ là hệ quả khi framework không khởi tạo được.

### Bước 3 — Inspect WAR và dependencies

~~~bash
jar tf target/orders.war
mvn dependency:tree -Dverbose
jdeps --recursive --verbose:class target/orders.war
~~~

jdeps có thể cần phân tích các JAR đã giải nén/thêm classpath phù hợp; lệnh trên là ví dụ kiểm tra ban đầu, không bảo đảm phân tích toàn bộ nested dependencies trong mọi WAR. Kiểm tra riêng WEB-INF/lib, META-INF/services, web.xml, TLD/JSP và bytecode.

### Bước 4 — Xác nhận SPI/registration

- Filter/Servlet/Listener có namespace Jakarta đúng không?
- ServletContainerInitializer service file có tên Jakarta không?
- Web fragments và annotation scanning có bị metadata-complete/order ảnh hưởng không?
- Spring Security và framework initializers có được gọi không?
- JNDI resources và factories có load đúng không?

### Bước 5 — Reproduce trên runtime cô lập

Deploy WAR cuối vào đúng Tomcat/JDK target ở staging. Test startup, endpoints, JSP, security, session, database, multipart, TLS, redeploy và shutdown. So với baseline cũ, không chỉ xác nhận HTTP 200.

### Bước 6 — Chọn fix ở đúng lớp

- Source imports/bytecode cũ: nâng/recompile hoặc chuyển artifact.
- Third-party dependency cũ: nâng release Jakarta tương thích hoặc thay thế.
- Descriptor/SPI cũ: sửa metadata và rebuild.
- JDK thấp: nâng runtime/build baseline đồng bộ.
- Session incompatibility: drain/expire/migrate theo policy.
- Agent chưa hỗ trợ: nâng agent hoặc tạm tắt instrumentation trong change đã đánh giá, không bỏ qua security controls.

## 30. Checklist hoàn tất migration javax.servlet → jakarta.servlet

1. Xác định Tomcat/JDK/Servlet/JSP versions hiện tại và mục tiêu.
2. Xác nhận framework và toàn bộ dependency hỗ trợ namespace Jakarta mục tiêu.
3. Lập inventory mọi package javax thuộc Java EE; phân biệt với javax thuộc Java SE.
4. Kiểm tra Maven/Gradle dependency tree ở compile và runtime scopes.
5. Đảm bảo Servlet API có scope provided/compileOnly và không bị đóng gói sai trong WAR.
6. Nâng Spring Framework/Boot, Security, ORM, Validation, JAX-RS và libraries liên quan.
7. Chuyển imports và source annotations sang Jakarta.
8. Kiểm tra web.xml, web-fragment.xml và schema versions.
9. Kiểm tra ServletContainerInitializer và META-INF/services.
10. Kiểm tra JSP/JSTL/TLD/tag handlers/EL nếu ứng dụng dùng JSP.
11. Kiểm tra reflection strings, XML/properties, generated code và plugin metadata.
12. Kiểm tra JNDI factories, DataSource và transaction integration.
13. Kiểm tra APM/security agents và vendor support matrix.
14. Dùng migration tool chỉ trên bản sao artifact, pin version và inspect output.
15. Build WAR mới từ source sạch; lưu checksum và dependency manifest.
16. Dùng jdeps/javap và inspect WAR để tìm binary references còn sót.
17. Deploy trên đúng Tomcat/JDK target ở staging.
18. Test Servlet/Filter/Listener/async/JSP/REST và mapping.
19. Test authentication, authorization, CSRF, CORS và cookies.
20. Test JPA/transactions/validation/JNDI và downstream integrations.
21. Test session serialization, cache, queue payload và rollback compatibility.
22. Test TLS, forwarded headers, logs, metrics và tracing.
23. Test redeploy/undeploy/shutdown để phát hiện thread/classloader leaks.
24. Chạy performance/soak tests và so sánh baseline.
25. Canary với session/work namespace tách biệt và đủ rollback capacity.
26. Theo dõi startup exceptions, 4xx/5xx, latency, memory, GC và business errors.
27. Chuyển traffic theo từng bước, giữ API/database contract tương thích.
28. Có runbook rollback và xử lý session/message/cache data.
29. Retire Tomcat 9/Java EE nodes sau khi xác nhận không còn consumer cũ.
30. Xóa compatibility adapters/migration workaround ở release sau khi không còn cần.

## 31. Tài liệu tham khảo

- Apache Tomcat 10 Migration Guide: https://tomcat.apache.org/migration-10.html
- Apache Tomcat 10.1 Migration Guide: https://tomcat.apache.org/migration-10.1.html
- Apache Tomcat 11 Migration Guide: https://tomcat.apache.org/migration-11.html
- Apache Tomcat 10.1 Servlet API documentation: https://tomcat.apache.org/tomcat-10.1-doc/servletapi/
- Apache Tomcat 10.1 Class Loader HOW-TO: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 Application Developer's Guide: https://tomcat.apache.org/tomcat-10.1-doc/appdev/
- Apache Tomcat Jakarta EE Migration Tool: https://github.com/apache/tomcat-jakartaee-migration
- Jakarta Servlet specifications: https://jakarta.ee/specifications/servlet/
- Jakarta EE specifications and platform releases: https://jakarta.ee/specifications/
- Spring Boot Reference Documentation: https://docs.spring.io/spring-boot/reference/
- Spring Framework Reference Documentation: https://docs.spring.io/spring-framework/reference/
- Maven Dependency Plugin — dependency:tree: https://maven.apache.org/plugins/maven-dependency-plugin/tree-mojo.html
- Java jdeps tool: https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html
- Java javap tool: https://docs.oracle.com/en/java/javase/21/docs/specs/man/javap.html

Các tài liệu trên dùng để kiểm chứng **đúng release đang triển khai**. Tomcat 9, 10.0, 10.1 và 11 có Java baseline, Servlet/JSP specifications, defaults và migration notes khác nhau. Spring Boot/Spring Framework cũng có ma trận JDK/container riêng. Không lấy hướng dẫn của Tomcat 10.1 để suy ra mọi hành vi của Tomcat 10.0 hoặc 11.

## Kết luận

**javax.servlet và jakarta.servlet là hai API namespace khác nhau, không thể thay thế nhị phân cho nhau.** Ranh giới này xuất hiện khi hệ sinh thái Java EE chuyển thành Jakarta EE, và trở thành điểm quyết định khi nâng Tomcat từ nhánh 9 sang 10 trở lên. Tomcat 9 phục vụ Servlet API javax; Tomcat 10+ dùng Jakarta Servlet, với specification version khác nhau giữa các nhánh.

Một migration an toàn phải đồng bộ **Tomcat, JDK, Servlet specification, framework, dependency và build artifact**. Kiểm tra source imports nhưng cũng phải inspect bytecode, dependency tree, web.xml/web fragments, SPI, JSP/TLD, reflection strings, agents và serialized session data. Migration tool có thể hỗ trợ biến đổi WAR cũ, nhưng không nâng third-party libraries hay bảo đảm business behavior. Giữ Servlet API ở scope provided/compileOnly, tránh đóng gói hai namespace vào một WAR và không replace-all các package javax thuộc Java SE.

Trước production rollout, build lại artifact Jakarta, deploy trên đúng Tomcat/JDK mục tiêu, test qua container thật, đánh giá session/cache/message compatibility, triển khai canary và giữ rollback path cho cả binary lẫn dữ liệu. **Thành công không chỉ là WAR khởi động**, mà là Servlet/filter/security/JSP/JNDI và nghiệp vụ hoạt động đúng, không mất session ngoài kế hoạch, không có dependency cũ bị bỏ sót và có thể rollback trong giới hạn vận hành đã thống nhất.
