# Classpath ứng dụng và khả năng khám phá thư viện

Khi nhúng **Apache Tomcat** trực tiếp trong một chương trình Java, một câu hỏi thường xuất hiện: **vì sao JAR đã nằm trong dependency của ứng dụng nhưng Tomcat không tìm thấy servlet, filter, listener, ServletContainerInitializer, JSP tag library hoặc tài nguyên tĩnh?** Ở chiều ngược lại, có trường hợp class được nạp thành công từ launcher classpath nhưng khi webapp chạy lại gặp ClassCastException, NoClassDefFoundError hoặc xung đột hai phiên bản thư viện.

Nguyên nhân thường không nằm ở việc thiếu một dòng Maven dependency. Một Tomcat nhúng có ít nhất hai góc nhìn khác nhau:

- **Classpath của tiến trình khởi chạy**: nơi JVM nạp Main class, mã bootstrap và các Tomcat embedding libraries.
- **Không gian class/resource của web application**: nơi Tomcat nhìn thấy các nội dung tương đương WEB-INF/classes, WEB-INF/lib và resource sets, chịu sự điều phối của webapp classloader cùng quy trình khám phá Servlet.

Bài học thuộc chương **Tomcat nhúng** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, với phạm vi học kiến trúc và vận hành servlet container cho ứng dụng Java: Connector, lifecycle, classloader, WAR, session, JNDI, TLS, logging, giám sát và xử lý sự cố production. Trọng tâm của bài là **classpath ứng dụng và khả năng khám phá thư viện**, không mặc định sử dụng Spring Boot hay một kiểu đóng gói duy nhất.

Sau khi học, bạn có thể phân biệt JVM/application classpath với WEB-INF/classes và WEB-INF/lib; hiểu vì sao một class có thể load được nhưng annotation hoặc service provider lại không được phát hiện; dùng Tomcat.addWebapp, Tomcat.addContext và WebResourceRoot đúng mục đích; cấu hình JarScanner có kiểm soát; xử lý executable JAR/nested JAR; và xác minh hành vi trên artifact chạy thực tế.

## 1. Mô hình lớp: JVM, Tomcat nhúng và web application

Một chương trình khởi chạy Tomcat có thể có cấu trúc:

~~~mermaid
flowchart TD
    Main["Main class / bootstrap"]
    AppCP["Application launch classpath"]
    Embed["Tomcat embedded libraries"]
    Tomcat["Tomcat lifecycle / Connector"]
    Context["Web application Context"]
    WebLoader["Webapp classloader"]
    Classes["WEB-INF/classes"]
    Lib["WEB-INF/lib/*.jar"]
    JarScan["JarScanner + deployment processing"]
    Discover["Servlet / Filter / SCI / TLD / resources"]

    Main --> AppCP
    AppCP --> Embed
    Main --> Tomcat
    Embed --> Tomcat
    Tomcat --> Context
    Context --> WebLoader
    WebLoader --> Classes
    WebLoader --> Lib
    Context --> JarScan
    JarScan --> Discover
    Classes --> Discover
    Lib --> Discover
~~~

Các mũi tên khái niệm không có nghĩa mọi embedded application đều có webapp classloader độc lập với launcher. Cấu hình Context, parent classloader, resource layout và cơ chế launcher có thể thay đổi cách class được tìm thấy.

### 1.1. Hai câu hỏi hoàn toàn khác nhau

**Câu hỏi A:** JVM có nạp được class này không?

~~~java
Class<?> type = Class.forName("com.example.feature.MyServlet");
~~~

**Câu hỏi B:** Tomcat có tự khám phá class đó như một servlet, SCI, web fragment hoặc JSP tag library của webapp không?

Không thể trả lời B chỉ bằng kết quả của A.

- Class.forName kiểm tra một đường nạp class cụ thể.
- Servlet annotation scanning tuân theo quy tắc deployment.
- SCI discovery dựa trên service provider metadata và các nguồn được scanner duyệt.
- JSP TLD lookup đọc các thư mục/JAR được coi là web resources.
- META-INF/resources của một library phải được đặt trong phạm vi web resource được hỗ trợ.

**Class loadable** không luôn bằng **webapp component discoverable**.

### 1.2. Bộ ba quyết định hành vi

Khi chẩn đoán, luôn đặt ba câu hỏi:

1. **ClassLoader nào?** Launcher/application loader, Tomcat common loader, webapp loader, hay loader do framework tạo?
2. **Resource location nào?** WEB-INF/classes, WEB-INF/lib, classpath URL, nested JAR URL, module path, hoặc một ResourceSet thêm bằng API?
3. **Khám phá bằng cơ chế nào?** Class loading thông thường, ServiceLoader, JarScanner, annotation processing, web-fragment, TLD scanning hay code đăng ký programmatic?

Không gom mọi vấn đề thành một khái niệm "Tomcat không thấy JAR".

## 2. Classpath trong Java là gì?

Classpath là tập đường dẫn/nguồn để một classloader có thể tìm class và resource. Trong ứng dụng không sử dụng module system, JVM có thể nhận classpath từ tham số dòng lệnh, JAR manifest hoặc cơ chế launcher.

Ví dụ:

~~~bash
java -cp "target/classes;target/dependency/*" com.example.Main
~~~

Đường dẫn trên dùng dấu chấm phẩy cho Windows; trên Linux/macOS thường dùng dấu hai chấm. Đây là ví dụ cho một **exploded dependency layout**, không phải cách chạy phổ quát cho executable JAR.

### 2.1. Maven dependency không tự đảm bảo runtime classpath

Một dependency có thể mang scope:

| Scope | Ảnh hưởng thông thường |
|---|---|
| compile | Dùng lúc compile và thường ở runtime |
| runtime | Cần runtime, không nhất thiết dùng để compile source |
| provided | Compile được nhưng thường **không đóng gói** vào artifact deploy; runtime khác phải cung cấp |
| test | Chỉ dành cho test classpath |
| system | Tránh dùng; phụ thuộc đường dẫn máy, làm build thiếu di động |

Nếu thêm một thư viện chỉ ở test scope, IDE test có thể chạy nhưng packaged application không có thư viện đó.

Với Tomcat nhúng, phải xem **ai cung cấp Servlet/Tomcat APIs tại runtime**. Không mặc định mọi dependency marked provided vẫn hiện diện nếu ứng dụng thực sự đóng gói một executable JAR tự chạy.

### 2.2. Module path khác classpath

Ứng dụng Java hiện đại có thể dùng JPMS module path. Module boundaries, readability và reflection access có thêm quy tắc riêng, không phải tất cả URL được xử lý như classpath cũ.

Nếu library nằm trên module path nhưng Tomcat/JarScanner dự kiến classpath/JAR URLs, việc discover cần kiểm tra cụ thể theo launcher và phiên bản; không giả định cứ import compile thành công là scanner sẽ nhìn thấy module đó.

## 3. Các layout đóng gói thường gặp

### 3.1. External Tomcat và WAR

~~~text
CATALINA_BASE/
  lib/
  webapps/
    orders/
      index.html
      WEB-INF/
        classes/
          com/example/orders/OrderServlet.class
        lib/
          orders-service.jar
          json-library.jar
        web.xml
~~~

Trong layout cổ điển, nội dung WEB-INF/classes và WEB-INF/lib thuộc webapp, còn thư viện trong Tomcat lib có phạm vi common/container tùy cấu hình.

### 3.2. Bare embedded Tomcat trong một project Java

~~~text
project/
  target/
    classes/
      com/example/Main.class
      com/example/OrdersServlet.class
    dependency/
      tomcat-embed-core.jar
      orders-service.jar
      third-party.jar
  src/
    main/
      webapp/
        index.html
        WEB-INF/web.xml
~~~

Ở đây **target/classes và target/dependency** là phần của launch classpath nếu người dùng thực sự khởi chạy như vậy. Điều đó chưa tự đặt tất cả JAR vào **WEB-INF/lib** của webapp.

### 3.3. Executable shaded/uber JAR

~~~text
orders-app-all.jar
  com/example/Main.class
  com/example/OrdersServlet.class
  org/apache/catalina/...
  META-INF/services/...
  META-INF/resources/...
~~~

Nhiều JAR được gộp thành một ZIP/JAR. Đường dẫn và service provider files có thể bị trùng, bị ghi đè hoặc không được merge đúng. Việc shade có thể ảnh hưởng khả năng discover ServletContainerInitializer hoặc SPI.

### 3.4. Nested-JAR executable layout

~~~text
orders-app.jar
  BOOT-INF/classes/
  BOOT-INF/lib/library-a.jar
  BOOT-INF/lib/library-b.jar
  org/springframework/boot/loader/...
~~~

Đây là dạng thường thấy ở Spring Boot executable archive, sử dụng launcher và classloader chuyên biệt. Nested JAR không giống một JAR riêng rẽ trên classpath file system truyền thống.

**Không giả định bare Tomcat.addWebapp hiểu trực tiếp mọi nested-JAR URL.** Framework có thể có bộ thích nghi và cơ chế scan/resource riêng để khắc phục khác biệt này.

## 4. Phân biệt launcher classloader và webapp classloader

Tomcat có mô hình class loading riêng cho web application. Một cách nhìn khái quát:

~~~text
Bootstrap / Java SE classes
          |
System / Application classloader
          |
Common/container classloader (phụ thuộc launcher/Tomcat layout)
          |
Web application classloader
    |                 |
WEB-INF/classes    WEB-INF/lib/*.jar
~~~

Đây là **mô hình khái niệm**, không phải cam kết mọi embedded deployment đều tạo đúng chuỗi loader như external CATALINA_HOME. Với một executable launcher, classloaders do công cụ đóng gói tạo ra có thể thay đổi hierarchy.

### 4.1. Webapp thường ưu tiên nguồn cục bộ

Trong nhiều cấu hình Tomcat, webapp classloader sử dụng chiến lược local-first cho các classes webapp, có ngoại lệ quan trọng đối với Java SE và APIs được container bảo vệ.

Vì vậy, cùng class name có thể tồn tại ở parent và WEB-INF/lib, dẫn tới việc một nơi nhận type từ parent, nơi khác từ child. Trong Java, **định danh class gồm tên class và ClassLoader đã định nghĩa nó**.

### 4.2. Java SE và Servlet API là các ngoại lệ cần hiểu

Các lớp nền tảng Java SE không được webapp override theo ý muốn. Các Servlet/JSP/EL/WebSocket specification APIs do Tomcat cung cấp trong phạm vi hỗ trợ cũng có ràng buộc delegation/ownership.

Với Tomcat 10.1+, Servlet types dùng **jakarta.servlet**; với Tomcat 9 là **javax.servlet**. Nhưng Java SE API như **javax.sql.DataSource** và **javax.naming.InitialContext** vẫn dùng namespace javax.

Không đưa một bản servlet-api JAR khác version vào WEB-INF/lib để "sửa" ClassNotFoundException; việc làm đó có thể tạo conflict và không biến Tomcat 9 thành Jakarta Servlet runtime.

### 4.3. Classloader và isolation trong embedded Tomcat

Nếu chỉ có một webapp, việc các classes ứng dụng cùng nằm trên launcher classpath có thể khiến hệ thống **trông như vẫn hoạt động**. Nhưng với nhiều Context, thư viện khác version và redeploy/hot reload, việc thiếu isolation rõ ràng dễ gây xung đột hoặc leak.

Một thiết kế embedded Tomcat tốt phải chủ động quyết định dependency nào:

- Dành cho **launcher/container**.
- Dành cho **một Context/webapp cụ thể**.
- Có thể dùng chung an toàn.
- Không được phép bị nạp trùng.

## 5. addContext và addWebapp khác nhau ở đâu?

Tomcat embedded API có hai đường đăng ký Context thường gặp:

- **Tomcat.addContext(path, docBase)** tạo Context tối giản, thích hợp đăng ký servlet/filter và mapping **bằng code**.
- **Tomcat.addWebapp(path, docBase)** triển khai một web application theo mô hình directory/WAR, với nhiều xử lý cấu hình webapp tiêu chuẩn hơn.

Hai đường này không phải hai overload chỉ khác tên.

### 5.1. Ví dụ chạy được với addContext và servlet programmatic

Ví dụ cho Tomcat embedded **10.1+**, giả sử project có dependency tomcat-embed-core cùng phiên bản thích hợp:

~~~java
package com.example.embedded;

import java.io.File;
import java.io.IOException;

import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;

public class EmbeddedMain {
    public static void main(String[] args) throws Exception {
        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir("target/embedded-work");
        tomcat.setPort(8080);

        File documentRoot = new File("src/main/webapp");

        Context context = tomcat.addContext(
                "/orders", documentRoot.getAbsolutePath());

        Tomcat.addServlet(context, "hello", new HttpServlet() {
            @Override
            protected void doGet(
                    HttpServletRequest request,
                    HttpServletResponse response) throws IOException {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().write("Hello from embedded Tomcat");
            }
        });

        context.addServletMappingDecoded("/hello", "hello");

        tomcat.getConnector();
        tomcat.start();
        tomcat.getServer().await();
    }
}
~~~

Truy cập **http://localhost:8080/orders/hello** trong môi trường thử nghiệm.

Giả thiết: thư mục **src/main/webapp** tồn tại. Ví dụ chỉ đăng ký servlet cụ thể; không cần auto-discovery từ annotation. Khi build production, phải dùng đường dẫn docBase hợp lệ trong artifact/deployment, không lệ thuộc working directory của IDE.

### 5.2. Vì sao không thấy @WebServlet trong addContext?

Một lỗi hiểu nhầm phổ biến:

~~~java
@WebServlet("/auto")
public class AutoServlet extends HttpServlet {
    // ...
}
~~~

Sau đó chỉ gọi **tomcat.addContext(...)** và kỳ vọng annotation tự được xử lý.

Trong cách sử dụng tối giản, **addContext không có nghĩa toàn bộ webapp deployment/annotation scanning pipeline đã được kích hoạt**. Cần dùng addWebapp hoặc cấu hình xử lý Context phù hợp, hay đăng ký servlet bằng code.

Không kết luận annotation bị Tomcat bỏ qua do bug chỉ từ triệu chứng này.

### 5.3. Khi nào nên dùng addWebapp?

Khi muốn sử dụng deployment conventions như WEB-INF/web.xml, WEB-INF/classes, WEB-INF/lib, annotation discovery và ServletContainerInitializer theo cấu hình webapp chuẩn, **addWebapp** thường là điểm bắt đầu gần với ngoại Tomcat.

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.setBaseDir("target/tomcat-work");

String webappPath =
        new java.io.File("target/orders-webapp").getAbsolutePath();

tomcat.addWebapp("/orders", webappPath);

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

Ở đây **target/orders-webapp** phải là exploded webapp hợp lệ mà build/deploy pipeline đã tạo. Chỉ có một thư mục rỗng không tự chứa servlet code và dependencies.

### 5.4. Đừng đánh đồng addWebapp với spring-boot

Spring Boot quản lý embedded Tomcat qua web server factory, auto-configuration, ServletContextInitializer và executable packaging. Ví dụ addWebapp trần và bootstrapping Spring Boot có lifecycle/scan/discovery khác nhau dù đều chạy Tomcat ở cùng JVM.

## 6. WEB-INF/classes và WEB-INF/lib có vai trò gì?

Trong mô hình web application chuẩn:

~~~text
/orders/
  WEB-INF/
    classes/
      com/example/orders/OrdersServlet.class
      application.properties
    lib/
      orders-domain.jar
      some-library.jar
    web.xml
~~~

- **WEB-INF/classes**: nơi đặt các class và resource riêng của webapp.
- **WEB-INF/lib/*.jar**: các JAR libraries thuộc webapp, được webapp classloader và các quy trình scan tương ứng xử lý.
- **WEB-INF/web.xml**: deployment descriptor, có thể cấu hình servlet/filter/listener, scan metadata và thứ tự fragments.

Một JAR trên **launcher classpath** chưa nhất thiết là JAR nằm trong **WEB-INF/lib**. Ngược lại, một JAR WEB-INF/lib không có nghĩa Main class của launcher sẽ thấy nó theo parent-first class lookup.

### 6.1. Các tài nguyên ngoài file .class

WEB-INF/classes có thể chứa resource như:

~~~text
WEB-INF/classes/
  com/example/messages.properties
  META-INF/services/com.example.Plugin
  log-config.xml
~~~

Một ClassLoader có thể tìm resource bằng **getResource/getResources** khi path và loader phù hợp. Tuy nhiên, metadata phục vụ Servlet discovery vẫn tuân theo Servlet scanning rules, không chỉ theo khả năng đọc một file bất kỳ.

### 6.2. Nhiều phiên bản cùng tên thư viện

Ví dụ:

~~~text
launcher classpath:
  json-library-v1.jar

webapp WEB-INF/lib:
  json-library-v2.jar
~~~

Một class có cùng fully qualified name từ hai loader khác nhau không tự tương thích. Kết quả có thể là:

- NoSuchMethodError khi code gọi method khác version.
- LinkageError vì ràng buộc classloader.
- ClassCastException dù tên class trong log trông giống nhau.
- ServiceLoader không tìm/ép kiểu provider được vì SPI type bị load hai lần.

Để tránh, thống nhất dependency ownership và loại trừ bản trùng không chủ đích.

## 7. WebResourceRoot và WebResourceSet trong embedded Tomcat

Khi không có exploded WAR đầy đủ, có thể cần gắn một directory chứa class files vào **/WEB-INF/classes** của Context.

Tomcat cung cấp WebResourceRoot và WebResourceSet cho việc bổ sung nguồn tài nguyên, ví dụ **StandardRoot** và **DirResourceSet**.

~~~java
import java.io.File;

import org.apache.catalina.Context;
import org.apache.catalina.WebResourceRoot;
import org.apache.catalina.startup.Tomcat;
import org.apache.catalina.webresources.DirResourceSet;
import org.apache.catalina.webresources.StandardRoot;

Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("target/tomcat-work");
tomcat.setPort(8080);

Context context = tomcat.addWebapp(
        "/orders",
        new File("src/main/webapp").getAbsolutePath()
);

WebResourceRoot resources = new StandardRoot(context);

resources.addPreResources(
        new DirResourceSet(
                resources,
                "/WEB-INF/classes",
                new File("target/classes").getAbsolutePath(),
                "/"
        )
);

context.setResources(resources);

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

Ví dụ này minh họa cách **expose target/classes như webapp resource classes** khi phát triển với layout không phải exploded WAR hoàn chỉnh.

### 7.1. Hiểu đúng webAppMount, base và internalPath

Đối với DirResourceSet:

| Thành phần | Ý nghĩa trong ví dụ |
|---|---|
| webAppMount | **/WEB-INF/classes**: vị trí gắn vào namespace webapp |
| base | Directory trên filesystem, ví dụ target/classes |
| internalPath | **/**: bắt đầu từ root của directory đó |
| PreResource | Thứ tự tra cứu resource có thể được ưu tiên theo kiểu resource set |

Mount sai path có thể khiến các class/resources tồn tại trên đĩa nhưng không được webapp classloader tìm thấy đúng nơi.

### 7.2. PreResource không đồng nghĩa mọi JAR tự trở thành WEB-INF/lib

Gắn một directory classes vào WEB-INF/classes không tạo ra layout WEB-INF/lib hoàn chỉnh. Nếu muốn webapp nhận các JAR, cần đóng gói trong WEB-INF/lib hoặc sử dụng các resource-set APIs và scan rules phù hợp.

### 7.3. Không dùng source directory làm production docBase theo cảm tính

Trong container production, source tree thường không tồn tại. Đường dẫn src/main/webapp trong ví dụ chỉ phù hợp môi trường phát triển/test có cấu trúc đó.

Sản phẩm chạy được từ IDE chưa chắc chạy được từ executable JAR hoặc container image. Kiểm tra layout thật sau đóng gói.

## 8. Vì sao một class load được nhưng Tomcat không tự khám phá?

Có ba nhóm cơ chế khác nhau:

| Cơ chế | Input chính | Kết quả |
|---|---|---|
| ClassLoader.loadClass | Class name và loader | Một Class object |
| JarScanner/ContextConfig | Webapp JARs, classpath được phép, metadata | Các candidate cho web fragments, SCI, TLD hoặc annotation processing |
| ServiceLoader | META-INF/services và loader | Provider implementations của một SPI |
| Servlet annotation processing | @WebServlet, @WebFilter, @WebListener và Servlet metadata | Component registration |
| JSP TLD scanning | TLD files và nguồn JAR/resource hỗ trợ | JSP tag library có thể sử dụng |
| Programmatic registration | ServletContext hoặc Tomcat APIs | Servlet/filter/listener được đăng ký trực tiếp |

Class load thành công qua **Class.forName** chỉ chứng minh loader đang dùng tìm được class; nó không bảo đảm ContextConfig/JarScanner đã xét metadata của JAR đó.

### 8.1. Những yếu tố điều khiển discovery

- Đường tạo Context: addContext hay addWebapp.
- WEB-INF/classes và WEB-INF/lib có được tạo đúng không.
- Webapp resource hierarchy và parent classloader.
- JarScanner options: scanClassPath, skip/scan patterns.
- metadata-complete và web.xml ordering.
- META-INF/services còn nguyên không.
- Nested JAR URL có được scanner hiểu không.
- Tomcat/Servlet API namespace đúng không.
- Library có thực sự là **implementation** hay chỉ API stubs.

## 9. JarScanner: khám phá JAR và directory

Tomcat sử dụng **JarScanner** để duyệt các nguồn cần thiết phục vụ các loại scan như:

- **PLUGGABILITY**: ServletContainerInitializer, web fragments và các quy tắc Servlet pluggability.
- **TLD**: JSP Tag Library Descriptors.
- Các bước xử lý liên quan annotation/container startup theo deployment logic.

Một implementation phổ biến là **StandardJarScanner**; bộ lọc tên JAR là **StandardJarScanFilter**.

~~~mermaid
flowchart TD
    Context["Webapp Context"]
    Scanner["StandardJarScanner"]
    Classes["WEB-INF/classes"]
    Lib["WEB-INF/lib JARs"]
    Parent["Additional classpath locations<br/>if enabled/supported"]
    Plug["PLUGGABILITY processing"]
    TLD["TLD processing"]
    SCI["ServletContainerInitializer"]
    Frags["web-fragment.xml / annotations"]
    JSP["JSP tag libraries"]

    Context --> Scanner
    Scanner --> Classes
    Scanner --> Lib
    Scanner --> Parent
    Scanner --> Plug
    Scanner --> TLD
    Plug --> SCI
    Plug --> Frags
    TLD --> JSP
~~~

Sơ đồ cho thấy các nhóm **nguồn có thể được xét**; hành vi duyệt cụ thể tùy scan type, Tomcat version, config và resource layout.

### 9.1. scanClassPath không giải quyết mọi thứ

Một số cấu hình JarScanner cho phép xét cả các URL trên classpath của webapp/cha. Nhưng:

- URL phải ở dạng scanner hỗ trợ.
- Những JAR bị skip bởi filter vẫn có thể không được xử lý.
- metadata-complete/web fragments ordering có thể ảnh hưởng discovery.
- Một dependency trong nested archive có thể không giống regular file: JAR.
- Class visibility và registration rules vẫn là hai bước khác nhau.

Do đó, bật scanClassPath không phải phép sửa chung cho mọi lỗi ClassNotFoundException hay @WebServlet không xuất hiện.

### 9.2. Scanning có chi phí

Khi boot, Tomcat phải liệt kê JARs/resources và có thể đọc metadata/class entries. Với nhiều dependency và JAR lớn, startup bị chậm.

Tối ưu scan cần dựa trên startup profiling và whitelist/skip patterns có kiểm chứng; không tắt mọi scanning chỉ để cải thiện thời gian khởi động.

## 10. ServletContainerInitializer là gì?

**ServletContainerInitializer (SCI)** cho phép library tham gia khởi tạo một web application ở thời điểm container startup. Một SCI có thể đăng ký Servlet, Filter, Listener hoặc thực hiện cấu hình theo contract của Servlet specification.

Với Tomcat 10.1+/Jakarta Servlet:

~~~java
package com.example.bootstrap;

import java.util.Set;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;

public final class ExampleInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> discovered,
            ServletContext context) throws ServletException {
        context.log("ExampleInitializer was called");
    }
}
~~~

Để được tìm dưới cơ chế service provider, JAR cần metadata tương ứng:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

Nội dung file là **fully qualified name** của implementation:

~~~text
com.example.bootstrap.ExampleInitializer
~~~

### 10.1. Class hiện diện nhưng META-INF/services mất

Một shaded JAR có thể vẫn chứa ExampleInitializer.class nhưng gộp sai service descriptor khi build. Kết quả:

- Class.forName tìm được implementation.
- Tomcat không có provider declaration phù hợp.
- onStartup không được gọi.

Cần kiểm tra **JAR entries** và cách tool đóng gói gộp service files, không chỉ grep class name.

### 10.2. SCI không phải Java ServiceLoader tự động nào cũng giống nhau

SCI sử dụng metadata kiểu Java SPI, nhưng lifecycle do **Servlet container** điều phối với classloader/scan rules riêng. Một code tự gọi ServiceLoader.load(Plugin.class) có thể dùng loader khác với SCI scanning.

Cùng META-INF/services convention không làm hai đường khám phá có hành vi hoàn toàn đồng nhất.

## 11. @HandlesTypes và chi phí khám phá classes

SCI có thể sử dụng **@HandlesTypes**:

~~~java
package com.example.bootstrap;

import java.util.Set;
import jakarta.servlet.HandlesTypes;
import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;

@HandlesTypes(MyPlugin.class)
public final class PluginInitializer
        implements ServletContainerInitializer {

    @Override
    public void onStartup(
            Set<Class<?>> types,
            ServletContext context) throws ServletException {
        if (types == null) {
            return;
        }

        for (Class<?> type : types) {
            context.log("Plugin candidate: " + type.getName());
        }
    }
}
~~~

Ở đây **MyPlugin** là interface hoặc type ứng dụng phải định nghĩa trước. Ví dụ chỉ minh họa; đây không phải một file Java hoàn chỉnh độc lập.

### 11.1. @HandlesTypes không phải classpath enumeration tuyệt đối

Container phải xét những classes nằm trong phạm vi scan theo spec/config, và có thể gặp type loading/annotation errors nếu dependencies thiếu.

Danh sách nhận được trong onStartup có thể là null/rỗng khi không tìm thấy candidate. Không giả định mọi class của launcher classpath đều được truyền vào bất kể đóng gói.

### 11.2. Quét class có thể làm startup chậm

Một SCI yêu cầu nhiều annotation/interface matches có thể làm Tomcat kiểm tra nhiều class definitions. Nếu thư viện nặng hoặc classpath lớn, startup tăng.

Không tùy tiện exclude JAR của SCI khỏi pluggability scanning để tối ưu, vì có thể khiến framework không được khởi tạo.

## 12. @WebServlet, @WebFilter và @WebListener

Ví dụ servlet được đánh dấu annotation:

~~~java
package com.example.web;

import java.io.IOException;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet(urlPatterns = "/api/hello")
public class HelloServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.getWriter().write("Hello");
    }
}
~~~

Để Tomcat tự đăng ký HelloServlet, class phải nằm trong phạm vi deployment scanning thích hợp. Không chỉ vì application Main loader load được HelloServlet mà Context nào cũng tự đăng ký nó.

### 12.1. web.xml có thể ảnh hưởng annotation processing

Các thuộc tính và cấu trúc như **metadata-complete**, **absolute-ordering**, cùng thứ tự web fragments có ảnh hưởng đến cách container xử lý annotations, fragments và SCI discovery.

Ví dụ:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0"
         metadata-complete="true">
    <!-- Servlet/filter/listener mappings có thể khai báo tại đây -->
</web-app>
~~~

Trong một webapp có metadata-complete=true, không nên kỳ vọng các Servlet component annotations được xử lý như trong chế độ mặc định. Phạm vi chính xác còn phụ thuộc Servlet spec và cách fragments/SCIs được áp dụng.

### 12.2. Một chiến lược khác: đăng ký explicit

Đối với embedded app nhỏ, đăng ký Servlet programmatically đôi khi dễ hiểu và tránh scan toàn bộ JAR:

~~~java
Tomcat.addServlet(context, "hello", new HelloServlet());
context.addServletMappingDecoded("/api/hello", "hello");
~~~

Cách này chỉ đăng ký component được chỉ định; không tự khởi tạo mọi ServletContainerInitializer hoặc web fragment của những library khác.

**Đăng ký code và discovery không loại trừ nhau**, nhưng cần biết library/framework phụ thuộc vào cơ chế nào.

## 13. web-fragment.xml và thư viện có thể tham gia deployment

Một thư viện Web có thể đóng gói **META-INF/web-fragment.xml**, mô tả một phần cấu hình Servlet web application. Ví dụ một fragment:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-fragment
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    version="6.0">
    <name>audit-feature</name>

    <listener>
        <listener-class>
            com.example.audit.AuditStartupListener
        </listener-class>
    </listener>
</web-fragment>
~~~

Với Tomcat 10.1/Servlet 6.0, fragment thuộc JAR ứng dụng hợp lệ thường được xử lý trong webapp deployment. Không phải mọi JAR đặt trên Main classpath sẽ tự động trở thành một web-fragment của Context.

### 13.1. Fragment và main web.xml

Main web.xml có thể sử dụng **absolute-ordering** để lựa chọn hoặc sắp xếp fragments. Khi webapp giới hạn tập JAR fragments được xét, một library có thể chứa đúng file META-INF/web-fragment.xml nhưng không được xử lý do chính sách ordering.

Ví dụ cấu trúc mang tính minh họa:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <absolute-ordering>
        <name>audit-feature</name>
        <others/>
    </absolute-ordering>
</web-app>
~~~

Không mặc định thêm **others** luôn tương đương mọi thứ được scan như ban đầu; cần xét cả độ ưu tiên, excluded fragments và hành vi SCI theo Servlet specification.

### 13.2. Trùng tên fragment, trùng mapping

Nếu hai JAR chứa fragment có cùng tên hoặc có các servlet/filter mappings xung đột, deployment có thể lỗi hoặc bị xử lý theo rules của specification.

Khi startup thất bại sau khi thêm dependency, xem:

- Tomcat ContextConfig/deployment logs.
- Các META-INF/web-fragment.xml thực có.
- Thứ tự và chính sách absolute-ordering.
- Trùng tên servlet/filter/listener.
- Classloading/serialization exceptions do dependency mismatch.

Không bỏ qua lỗi bằng cách tắt mọi scan mà không xác định cơ chế cần được giữ.

## 14. JSP, TLD và thư viện JSP trong Tomcat nhúng

Chạy **Servlet** thành công không có nghĩa JSP có thể compile/render. JSP cần một **JSP engine** thích hợp ngoài khả năng xử lý HTTP cơ bản.

Trong cấu hình Tomcat embedded thường gặp, phần JSP được cung cấp qua artifact như **tomcat-embed-jasper**, đồng phiên bản tương thích với tomcat-embed-core. Nếu ứng dụng sử dụng WebSocket, artifact như **tomcat-embed-websocket** có thể cần thiết. Phải xác minh dependency graph của Tomcat version được chọn.

### 14.1. JSP taglib cần TLD scanning

Một JAR thư viện tag có thể chứa:

~~~text
custom-tags.jar
  META-INF/
    mytags.tld
  com/example/tags/FormatPriceTag.class
~~~

Khi JSP dùng taglib URI/prefix, container cần tìm được TLD theo quy tắc JSP resource scanning. Nếu JAR nằm trong WEB-INF/lib đúng cách, TLD thường thuộc vùng scan hỗ trợ. Nếu chỉ nằm trong launcher classpath hoặc nested JAR không được loader/scanner hỗ trợ, TLD có thể không được thấy.

### 14.2. Phân biệt lỗi JSP

| Triệu chứng | Nguyên nhân cần kiểm tra |
|---|---|
| JSP không được biên dịch | Thiếu hoặc không khởi tạo JSP engine |
| ClassNotFoundException của tag handler | Class/JAR không ở loader phù hợp |
| Taglib URI không tìm thấy | TLD scan, jar layout, resource path |
| JSP compile lỗi javax/jakarta | Version API/JSP tag library không tương thích |
| JSP chạy ở IDE nhưng lỗi trong executable JAR | Nested resource URL, docBase hoặc packaging |
| Startup chậm vì scan nhiều JAR | JarScanner TLD scope quá rộng |

Không thêm ngẫu nhiên nhiều phiên bản servlet-api/jsp-api JAR vào executable artifact. Chọn Tomcat/Jakarta artifacts thống nhất.

### 14.3. Đóng gói JSP đúng nơi

Trong WAR truyền thống:

~~~text
webapp/
  views/
    index.jsp
  WEB-INF/
    lib/
      custom-tags.jar
~~~

Nếu JSP chỉ tồn tại dưới **src/main/webapp** trong source tree nhưng executable JAR production không bao gồm thư mục đó, JSP sẽ 404 hoặc thiếu resource.

Cần kiểm tra **artifact sau build**, không kết luận từ việc chạy được qua IDE.

## 15. META-INF/resources và static resources trong JAR

Servlet specification cho phép tài nguyên web trong thư viện JAR ở một số vị trí chuẩn, thường là:

~~~text
ui-widgets.jar
  META-INF/
    resources/
      widgets/
        widget.css
        widget.js
~~~

Khi JAR được coi là thư viện webapp phù hợp (ví dụ WEB-INF/lib), container có thể phục vụ resource đó qua resource namespace của ứng dụng.

### 15.1. Static resource hiện diện không có nghĩa được serve

Nếu JAR chỉ nằm trong launch classpath của Main, hoặc nested-JAR layout không được web resource provider hiểu, resource có thể đọc được bằng:

~~~java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

java.net.URL url =
        loader.getResource("META-INF/resources/widgets/widget.css");
~~~

nhưng không truy cập được qua **/orders/widgets/widget.css**.

Đây là khác biệt giữa **classpath resource lookup** và **web resource publication**.

### 15.2. Kiểm tra static resource qua HTTP

Khi chạy embedded Tomcat:

1. Xác minh JAR chứa path META-INF/resources chính xác.
2. Xác minh JAR nằm trong vùng web resources của Context hoặc được mount hợp lệ.
3. Xác minh có DefaultServlet hoặc resource handling thích hợp.
4. Gửi GET tới URL qua đúng Context path.
5. Kiểm tra status, content type, caching headers và response body.
6. Xem proxy rewrite/Host khi backend trực tiếp thành công nhưng public URL 404.

Không dùng classloader.getResource() làm bằng chứng cuối cùng rằng resource đã được công khai đúng URL.

## 16. Jakarta vs javax: tương thích thư viện discovery

Một số ngữ cảnh dễ nhầm:

| Runtime | Servlet API package | SCI service file |
|---|---|---|
| Tomcat 9 / Servlet 4 | javax.servlet | META-INF/services/javax.servlet.ServletContainerInitializer |
| Tomcat 10.1 / Servlet 6 | jakarta.servlet | META-INF/services/jakarta.servlet.ServletContainerInitializer |
| Tomcat 11 / Servlet 6.1 | jakarta.servlet | META-INF/services/jakarta.servlet.ServletContainerInitializer |

Dù Tomcat 10.1 và 11 cùng dùng jakarta.servlet, version specification/API vẫn có khác biệt. Không đánh đồng cùng package là tương thích mọi tính năng.

### 16.1. Mismatch giữa API và implementation

Giả sử một thư viện compile cho Tomcat 9, có:

~~~text
META-INF/services/javax.servlet.ServletContainerInitializer
~~~

Khi ứng dụng chạy Tomcat 10.1, container tìm cơ chế Jakarta Servlet tương ứng; service file cũ **không phải** khai báo provider Jakarta tương thích. Implementation cũng có thể import javax.servlet, gây ClassNotFoundException hoặc linkage errors.

Cần nâng thư viện lên bản Jakarta tương thích hoặc migrate code và metadata đúng cách. Không chỉ đổi tên file dịch vụ mà không biên dịch lại implementation theo API tương ứng.

### 16.2. Java SE vẫn là javax

Các loại sau vẫn thuộc Java SE:

- javax.sql.DataSource.
- javax.naming.InitialContext.
- javax.crypto.
- javax.net.ssl.

Đừng tự động thay mọi tiền tố javax bằng jakarta trong mã khi nâng Tomcat.

### 16.3. Tomcat không tự cung cấp toàn bộ Jakarta EE

Tomcat chủ yếu là Servlet container và hỗ trợ các web specifications tương ứng. Không giả định một library phụ thuộc CDI, JPA, JAX-RS hoặc full application server service sẽ tự hoạt động chỉ vì Tomcat nhúng khởi động.

Phải có implementation và bootstrap logic phù hợp với framework/dependency đã chọn.

## 17. Fat JAR: vấn đề của JAR merging

Shaded/uber JAR thường gộp class files và resources từ nhiều dependency vào một archive. Điều này làm giảm số file cần triển khai nhưng có nguy cơ:

- **META-INF/services** của nhiều JAR bị ghi đè, thay vì merge.
- Duplicate resources mất thứ tự ưu tiên dự kiến.
- web-fragment.xml từ nhiều library bị đụng tên hoặc không thể gộp đơn giản.
- TLD/resource URL thay đổi so với WEB-INF/lib.
- Chữ ký JAR trong META-INF không còn hợp lệ nếu nội dung bị sửa.
- Relocation packages làm sai fully qualified names trong descriptor.
- Framework dựa trên danh sách JAR resources không còn nhìn thấy layout gốc.

### 17.1. Kiểm tra service files sau shade

Ví dụ hai library có:

~~~text
lib-a.jar:
  META-INF/services/com.example.spi.Plugin
  -> com.example.plugins.PluginA

lib-b.jar:
  META-INF/services/com.example.spi.Plugin
  -> com.example.plugins.PluginB
~~~

Sau shade, file service descriptor mong đợi có thể cần chứa **cả hai** provider names. Nếu chỉ còn PluginB, ServiceLoader hoặc cơ chế SPI có thể bỏ qua PluginA.

### 17.2. Merge META-INF/services không giải quyết mọi thứ

Các build tool có thể có transformer/merge facility riêng. Với servlet web-fragment, TLD, signed JARs hoặc dynamic classpath scanning, không thể mặc định gộp một cách cơ học là đúng.

Phải kiểm tra artifact và chạy startup/functional tests tương ứng với đúng packaging mode.

### 17.3. Khuyến nghị chẩn đoán

Khi dev exploded layout chạy nhưng shaded JAR lỗi:

1. So thư mục classes/resources trước và sau package.
2. Kiểm tra META-INF/services còn đúng từng provider.
3. Kiểm tra đường dẫn JAR/TLD/static resources.
4. Kiểm tra relocation và duplicate classes.
5. Kiểm tra launcher classloader và Context resources.
6. So bootstrap logs và SCI discovery.
7. Test executable artifact độc lập với IDE.

## 18. Nested JAR: khác với classpath JAR thông thường

Với nested JAR:

~~~text
app.jar
  BOOT-INF/classes/
  BOOT-INF/lib/a.jar
  BOOT-INF/lib/b.jar
~~~

Những JAR bên trong không nhất thiết có URL **file:/path/a.jar**. Chúng có thể được truy cập bằng loader và URL scheme/handler chuyên biệt của framework.

### 18.1. Vấn đề phổ biến

Một thư viện tự viết:

~~~java
java.net.URL resource =
        Thread.currentThread()
              .getContextClassLoader()
              .getResource("META-INF/services/com.example.Plugin");

java.io.File file = new java.io.File(resource.toURI());
~~~

Cách chuyển mọi resource URL thành java.io.File có thể chạy với file: URL nhưng **không đúng** với jar:, nested URL hoặc resource được cấp bởi custom ClassLoader.

Thay vì giả định resource là file, ưu tiên API phù hợp:

~~~java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

try (java.io.InputStream input =
        loader.getResourceAsStream("config/default.properties")) {
    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }
    java.util.Properties properties = new java.util.Properties();
    properties.load(input);
}
~~~

Ví dụ đọc resource dạng stream không phụ thuộc file path. Tuy nhiên những API thực sự cần RandomAccessFile hoặc container-specific JAR scanning vẫn phải được hỗ trợ bằng resource handler tương ứng.

### 18.2. Spring Boot có launcher/resources riêng

Một Spring Boot executable JAR thường sử dụng Boot loader cùng classloader/resource adapter; các servlet components được Spring Boot cấu hình bằng factory/initializers và quy tắc của framework.

Điều này **không có nghĩa** có thể lấy bare Tomcat.addWebapp và truyền trực tiếp BOOT-INF/lib như một WEB-INF/lib của WAR truyền thống. Cần chọn packaging/runtime theo framework đang sử dụng.

### 18.3. Không dùng java.class.path làm bằng chứng duy nhất

Dưới custom launcher, giá trị:

~~~java
System.getProperty("java.class.path")
~~~

có thể chỉ nêu outer executable JAR hoặc launcher entries, không liệt kê mọi nested dependency đã được custom loader cấp cho ứng dụng.

Phải quan sát **thực tế ClassLoader và resource URLs**, không chỉ in java.class.path.

## 19. Quản lý dependencies của embedded Tomcat

Những artifact có thể gặp trong cấu hình Tomcat embedded:

| Mục đích | Artifact điển hình |
|---|---|
| Core Servlet container | org.apache.tomcat.embed:tomcat-embed-core |
| JSP compilation/runtime | org.apache.tomcat.embed:tomcat-embed-jasper |
| WebSocket support | org.apache.tomcat.embed:tomcat-embed-websocket |
| Tomcat EL implementation | org.apache.tomcat.embed:tomcat-embed-el khi cấu hình cần và artifact có sẵn |
| API/bundle bổ sung | Chọn theo Tomcat version và tính năng thực tế |

Không thêm mọi artifact chỉ vì chúng tồn tại. Dùng dependency management/BOM tương ứng và xác minh artifacts đang được runtime nạp.

### 19.1. Maven dependency snippet

Một ví dụ Maven để biểu diễn quan hệ dependency và khóa cùng version:

~~~xml
<properties>
    <!-- Thay bằng Tomcat 10.1.x được phê duyệt và đã vá -->
    <tomcat.version>REPLACE_WITH_APPROVED_PATCH_VERSION</tomcat.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-core</artifactId>
        <version>&#36;{tomcat.version}</version>
    </dependency>

    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-jasper</artifactId>
        <version>&#36;{tomcat.version}</version>
    </dependency>
</dependencies>
~~~

**Lưu ý:** trong ví dụ hiển thị, phần version dùng dạng XML entity của ký hiệu đô-la để tránh nhầm cú pháp trong tài liệu; khi viết POM thật, biểu thức property phải được Maven hiểu đúng. Đây là snippet cần điều chỉnh theo bản Tomcat đã duyệt, không phải POM build được nguyên trạng với placeholder.

Khi project sử dụng Spring Boot dependency management, ưu tiên quản lý Tomcat version theo BOM/framework đã được kiểm thử. Không tự override một thành phần Tomcat mà bỏ các thành phần liên quan ở version khác.

### 19.2. Compile scope và runtime scope phải khớp

Với **external Tomcat WAR**, Servlet API thường được container cung cấp nên có thể compile với provided dependency.

Với **bare embedded executable**, Tomcat runtime libraries phải thực sự có ở runtime classpath hoặc được đóng trong artifact đúng cách. Dependency scope provided trên tất cả embedded modules có thể khiến executable thiếu Tomcat classes.

Cần xác định rõ **deployment target** trước khi chọn scopes.

### 19.3. Tránh hai bộ Tomcat khác version trong cùng JVM

Không gộp:

~~~text
tomcat-embed-core version A
tomcat-embed-jasper version B
tomcat-embed-websocket version C
~~~

rồi giả định các internal APIs luôn tương thích. Hãy pin bộ artifacts theo phiên bản phù hợp và kiểm tra dependency resolution để tránh duplicate/transitive conflicts.

## 20. JarScanner configuration trong Tomcat nhúng

Một cách cấu hình JarScanner programmatic cho Context:

~~~java
import org.apache.catalina.Context;
import org.apache.tomcat.util.scan.StandardJarScanner;

StandardJarScanner scanner = new StandardJarScanner();
scanner.setScanClassPath(true);

context.setJarScanner(scanner);
~~~

Ví dụ phải được đặt **trước khi Context khởi động và scan deployment diễn ra**. Nếu chỉnh scanner sau khi application đã started, không nên kỳ vọng những SCI/annotations đã bị bỏ qua sẽ tự xuất hiện.

### 20.1. scanClassPath: cân bằng khả năng discover và startup

Khi bật quét classpath bổ sung, số thư viện phải kiểm tra có thể lớn hơn. Đối với executable app với nhiều dependencies, startup cost có thể tăng.

Nếu library cần scan nằm ở WEB-INF/lib chuẩn, không nhất thiết phải quét mọi parent classpath. Nếu library chỉ có ở launcher classpath, cần hiểu nó có thuộc scope hợp lệ của scan type và resource loader hay không.

### 20.2. JarScanFilter phân biệt pluggability và TLD

Ví dụ:

~~~java
import org.apache.tomcat.util.scan.StandardJarScanFilter;
import org.apache.tomcat.util.scan.StandardJarScanner;

StandardJarScanFilter filter = new StandardJarScanFilter();

// Pattern chỉ minh họa: phải đo và kiểm chứng JAR thực tế.
filter.setTldSkip("some-plain-utility-*.jar");
filter.setPluggabilitySkip("some-plain-utility-*.jar");

StandardJarScanner scanner = new StandardJarScanner();
scanner.setJarScanFilter(filter);
context.setJarScanner(scanner);
~~~

Đây là ví dụ **tối ưu có chủ đích** cho một utility JAR được xác nhận không mang TLD, web fragment hay SCI cần dùng. Tên và matching behavior của patterns cần kiểm tra theo Tomcat version.

### 20.3. TLD skip khác pluggability skip

- **tldSkip** nhằm tránh tìm JSP TLD ở những JAR không cần.
- **pluggabilitySkip** ảnh hưởng các bước Servlet pluggability scanning.

Một JAR không có JSP TLD vẫn có thể chứa ServletContainerInitializer hoặc web-fragment. Không áp dụng cùng skip list lên cả hai loại một cách vô thức.

### 20.4. Skip quá mạnh có thể gây lỗi im lặng

Nếu thư viện cần SCI bị skip, app có thể khởi động nhưng framework component không đăng ký. Nếu tag library bị skip, JSP có thể compile lỗi taglib. Nếu web fragment bị bỏ qua, Filter/Listener cần thiết có thể vắng mặt.

Cần có integration tests xác nhận những thành phần được khám phá trước và sau tuning.

## 21. Thread Context ClassLoader và ServiceLoader

Nhiều thư viện Java dùng **Thread Context ClassLoader (TCCL)** để khám phá implementations mà chính thư viện API không biết trước.

~~~java
ClassLoader tccl =
        Thread.currentThread().getContextClassLoader();

System.out.println(
        "TCCL = " + String.valueOf(tccl)
);
~~~

Với servlet request thread, Tomcat thường thiết lập classloader phù hợp webapp Context. Nhưng một thread được ứng dụng tự tạo, một ExecutorService hoặc thread chạy trước Context initialization có thể có TCCL khác.

### 21.1. Ví dụ ServiceLoader

~~~java
import java.util.ServiceLoader;

ServiceLoader<MyPlugin> plugins =
        ServiceLoader.load(MyPlugin.class);

for (MyPlugin plugin : plugins) {
    System.out.println(plugin.getClass().getName());
}
~~~

Với cách gọi này, ServiceLoader sử dụng TCCL theo API tương ứng. Nếu cần kiểm soát nguồn, có thể truyền loader tường minh:

~~~java
ServiceLoader<MyPlugin> plugins =
        ServiceLoader.load(
                MyPlugin.class,
                MyPlugin.class.getClassLoader()
        );
~~~

**MyPlugin** là một interface ứng dụng định nghĩa. Cần bảo đảm provider descriptor và type MyPlugin được nạp bởi các classloaders tương thích.

### 21.2. Vấn đề khi chuyển sang background worker

Một job:

~~~java
executor.submit(() -> {
    ServiceLoader<MyPlugin> loader =
            ServiceLoader.load(MyPlugin.class);
    // ...
});
~~~

có thể dùng TCCL được thừa hưởng khi Executor thread được tạo, chứ không nhất thiết là webapp loader hiện hành sau redeploy. Kết quả là thiếu provider hoặc giữ tham chiếu tới old classloader.

Không sửa bằng cách đặt webapp ClassLoader vào một static/global TCCL sống vô hạn; cần thiết kế lifecycle rõ và giải phóng threads lúc Context shutdown.

### 21.3. SPI type duplicated across loaders

Nếu interface MyPlugin có một bản trên launcher classpath và một bản khác trong WEB-INF/lib, một class implementation có thể không thể cast về SPI type của caller dù class name giống nhau.

Cần chọn một nơi sở hữu SPI API types; tránh nạp trùng định nghĩa interface qua parent/child.

## 22. Resource lookup không phải một API duy nhất

Ba cách đọc thường gặp:

~~~java
// Dùng loader của class hiện tại:
java.net.URL a =
        MyService.class.getClassLoader()
        .getResource("config/default.properties");

// Dùng TCCL:
java.net.URL b =
        Thread.currentThread().getContextClassLoader()
        .getResource("config/default.properties");

// Dùng Class resource lookup (có quy tắc relative path):
java.net.URL c =
        MyService.class.getResource("/config/default.properties");
~~~

Các API có thể trả những URL khác nhau nếu MyService class loader khác với TCCL và resources tồn tại nhiều bản.

### 22.1. Class.getResource có quy tắc path khác

- Path bắt đầu bằng **/**: được hiểu từ root của resource namespace liên quan.
- Path không bắt đầu bằng **/**: relative theo package của class.

Một lỗi "resource missing" có thể đơn giản là dùng path sai mà không liên quan Tomcat scanning.

### 22.2. getResources có thể trả nhiều bản

~~~java
ClassLoader loader =
        Thread.currentThread().getContextClassLoader();

java.util.Enumeration<java.net.URL> all =
        loader.getResources("META-INF/services/com.example.Plugin");

while (all.hasMoreElements()) {
    System.out.println(all.nextElement());
}
~~~

Đây là cách hữu ích để kiểm tra trùng service descriptors và nguồn provider. Tuy nhiên output có thể là nested URLs; không giả định java.io.File có thể mở trực tiếp mọi URL trả về.

### 22.3. Tomcat web resources có API riêng

Các tài nguyên phục vụ web có thể được truy cập qua ServletContext:

~~~java
java.net.URL webResource =
        servletContext.getResource("/assets/app.css");

java.io.InputStream input =
        servletContext.getResourceAsStream("/WEB-INF/web.xml");
~~~

Đây là **webapp resource namespace**, không đồng nghĩa classpath resource lookup. Sự khác biệt rất quan trọng khi gắn DirResourceSet/JarResourceSet hoặc đóng gói executable JAR.

## 23. Quan sát class thực sự được nạp từ đâu

Khi nghi trùng thư viện hoặc sai classloader, hãy in nguồn định nghĩa class theo cách có kiểm soát:

~~~java
package com.example.diagnostics;

import java.net.URL;
import java.security.CodeSource;
import java.security.ProtectionDomain;

public final class ClassOrigin {
    private ClassOrigin() { }

    public static void print(String label, Class<?> type) {
        ClassLoader owner = type.getClassLoader();
        ProtectionDomain domain = type.getProtectionDomain();
        CodeSource code = domain == null ? null : domain.getCodeSource();
        URL location = code == null ? null : code.getLocation();

        System.out.println(label + ": " + type.getName());
        System.out.println("  loader=" + owner);
        System.out.println("  location=" + location);
    }
}
~~~

Ví dụ sử dụng:

~~~java
ClassOrigin.print("Servlet API", jakarta.servlet.http.HttpServlet.class);
ClassOrigin.print("Application", com.example.orders.OrdersServlet.class);

ClassLoader tccl = Thread.currentThread().getContextClassLoader();
System.out.println("TCCL=" + tccl);
~~~

**CodeSource có thể null** với một số class/module hoặc classloader. Null không tự chứng minh class vắng mặt.

### 23.1. Cùng class name có thể có hai Class objects

~~~java
Class<?> fromLauncher =
        Class.forName("com.example.spi.PluginApi", false,
                      EmbeddedMain.class.getClassLoader());

Class<?> fromWebapp =
        Class.forName("com.example.spi.PluginApi", false,
                      webappClassLoader);

System.out.println(fromLauncher == fromWebapp);
~~~

**webappClassLoader** là một biến tượng trưng, phải lấy từ Context khi đã initialized. Nếu phép so trả false, class có cùng tên được hai loaders định nghĩa độc lập. Điều này có thể giải thích ClassCastException và lỗi ServiceLoader provider type mismatch.

### 23.2. Lấy loader từ Context

~~~java
org.apache.catalina.Loader webappLoader = context.getLoader();

if (webappLoader != null) {
    ClassLoader loader = webappLoader.getClassLoader();
    System.out.println("Webapp loader = " + loader);
}
~~~

Trước khi Context được start và loader được initialized, các giá trị có thể chưa như mong đợi. Chẩn đoán tại lifecycle phù hợp và luôn kiểm tra null.

### 23.3. Bảo mật log chẩn đoán

Class location/classpath có thể chứa đường dẫn nội bộ hoặc thông tin nhạy cảm. Chỉ log theo scope debug có kiểm soát, tránh đẩy nguyên system properties và secrets lên dashboard công khai.

## 24. Phân biệt lỗi classloading và discovery

| Triệu chứng | Nguyên nhân có thể | Bước điều tra |
|---|---|---|
| ClassNotFoundException | Loader hiện tại không tìm được class | Runtime dependency, loader, resource layout |
| NoClassDefFoundError | Dependency thiếu khi link/init hoặc class init đã lỗi | Cause chain, library versions |
| NoSuchMethodError | API/library runtime khác bản compile | CodeSource, dependency convergence |
| ClassCastException | Class identity khác do loader khác | So hai Class objects và loaders |
| LinkageError | Nạp/link classes không tương thích | Duplicate definitions, dependency graph |
| ServiceConfigurationError | Provider invalid, không load/instantiate/cast được | Service metadata, SPI API loader |
| @WebServlet không xuất hiện | Không có deployment scan/registration | addContext/addWebapp, WEB-INF/classes |
| SCI onStartup không chạy | Service file thiếu/namespace sai/scan skip | META-INF/services và ContextConfig logs |
| JSP taglib không tìm thấy | Thiếu Jasper/TLD scan/WEB-INF/lib | TLD, JSP engine, classpath |
| Static asset HTTP 404 | Resource chưa publish hoặc mapping sai | META-INF/resources, Context path |
| Chạy IDE được, executable lỗi | Layout shaded/nested khác | Archive entries và launcher |
| Lỗi sau redeploy | Loader cũ bị giữ | Threads, ThreadLocal, registries, cleanup |

### 24.1. Phân biệt lỗi Java thường gặp

ClassNotFoundException thường là kết quả reflective loading của một class không tìm thấy theo loader được yêu cầu.

NoClassDefFoundError có thể xuất hiện vì dependency bắt buộc thiếu hoặc JVM nhớ class initialization trước đó thất bại. NoSuchMethodError thường gợi ý compile/runtime version mismatch.

Không giải quyết cả ba bằng cách nhét cùng JAR vào nhiều classpath khác nhau; có thể tạo conflict nghiêm trọng hơn.

### 24.2. ServiceLoader lỗi có thể xuất hiện khi duyệt

ServiceLoader.load(...) có thể tạo một iterable lười. Lỗi provider có thể chỉ xuất hiện khi gọi iterator/for-each, không phải ngay lúc tạo ServiceLoader.

Khi debug, log cause chain, tên provider, ClassLoader và classpath entry chứa service descriptor.

### 24.3. Module access không phải thiếu JAR

InaccessibleObjectException hay IllegalAccessError có thể do JPMS exports/opens/reflection rules. scanClassPath không tự mở Java modules hoặc sửa những restriction đó.

## 25. Quy trình chẩn đoán từng bước

### Bước 1: Xác định đúng kiểu discovery cần có

Bạn đang muốn:

- Load một Java class?
- Khám phá @WebServlet/@WebFilter?
- SCI gọi onStartup?
- web-fragment.xml có hiệu lực?
- JSP TLD được tìm thấy?
- Static files META-INF/resources được serve?
- Custom ServiceLoader provider xuất hiện?

Mỗi loại có input và lifecycle khác nhau.

### Bước 2: Xem Context creation

Ghi lại:

~~~text
Tomcat.addContext(...) hoặc Tomcat.addWebapp(...)
Context path / docBase thật
ResourceSets đã mount
WEB-INF/classes / WEB-INF/lib có đúng không
ContextConfig/JarScanner có hoạt động trước startup không
~~~

### Bước 3: Kiểm tra artifact cuối

Các entries cần đối chiếu khi phù hợp:

~~~text
WEB-INF/classes/
WEB-INF/lib/
WEB-INF/web.xml
META-INF/services/
META-INF/web-fragment.xml
META-INF/resources/
META-INF/*.tld
~~~

Không phải tất cả archives đều phải có đủ những entry này.

### Bước 4: Kiểm tra loader và nguồn class

Dùng ClassOrigin, TCCL và getResources của service descriptors để phân biệt missing class, duplicate class và missing metadata.

### Bước 5: Kiểm tra scan và startup logs

- JarScanner scanClassPath, pluggabilitySkip, tldSkip.
- metadata-complete/absolute-ordering trong web.xml.
- javax.servlet vs jakarta.servlet.
- ContextConfig/SCI lifecycle logs.
- JSP/Jasper và DefaultServlet nếu liên quan.

### Bước 6: Test artifact đúng như production

Chạy WAR/executable JAR qua đúng launcher và working directory, sau đó gọi HTTP endpoint, xác minh SCI event, JSP taglib và static asset. Không chỉ dựa vào IDE run.

## 26. Kiểm tra JAR/WAR bằng JDK

Lệnh jar có thể liệt kê archive entries:

~~~bash
jar --list --file target/orders.war
~~~

Hoặc một library JAR:

~~~bash
jar --list --file target/dependency/custom-library.jar
~~~

Đối chiếu các mục:

~~~text
WEB-INF/classes/
WEB-INF/lib/
META-INF/services/
META-INF/resources/
META-INF/web-fragment.xml
META-INF/*.tld
~~~

### 26.1. Nested JAR cần được kiểm tra riêng

Một outer executable JAR chỉ hiển thị entry như BOOT-INF/lib/custom-library.jar; danh sách outer JAR không tự mở nội dung bên trong nested JAR.

Cần kiểm tra dependency artifact gốc hoặc công cụ đọc nested entry phù hợp khi cần xác minh META-INF/services nằm trong JAR con.

### 26.2. Thấy .class chưa chứng minh servlet đã được đăng ký

Có file HelloServlet.class nhưng không có deployment scan hoặc mapping thì HTTP request vẫn có thể trả 404. Classpath visibility, discovery và HTTP mapping là ba bước phải xác minh độc lập.

### 26.3. Không sửa archive trực tiếp trong incident

Lưu artifact hash/log bằng chứng, tái hiện trên staging và sửa qua build pipeline. Không thay JAR/WAR đang chạy thủ công khiến trạng thái runtime khó kiểm toán.

## 27. Các chế độ packaging cần kiểm thử riêng

Điểm quan trọng không phải Maven/Gradle khai báo dependency nào mà là **artifact cuối và ClassLoader nào truy cập nó**.

| Runtime/packaging | Trọng tâm kiểm tra |
|---|---|
| External Tomcat + WAR | WEB-INF/classes/lib, Servlet API provided, deployment scanning |
| Bare embedded + exploded directory | addWebapp, docBase, ResourceSets, runtime dependencies |
| Bare embedded + shaded JAR | Merge META-INF/services, relocate metadata, resource URLs |
| Spring Boot nested executable | Framework loader, BOOT-INF/classes/lib, starter configuration |
| Container image | WORKDIR, file permissions, mount paths, image contents |

### 27.1. Câu hỏi trước khi package

1. Output là WAR, JAR executable, shaded JAR hay directory?
2. Ai cung cấp Servlet/Tomcat APIs?
3. Có hai phiên bản Tomcat internals hoặc javax/jakarta Servlet API không?
4. JSP/WebSocket/EL dependencies có tương thích không?
5. META-INF/services/web-fragment/TLD có được giữ đúng?
6. Có relocation hoặc filter loại mất metadata không?
7. Code có phụ thuộc resource ở dạng java.io.File không?
8. Có dependency chỉ nằm ở test/provided scope nhưng runtime thật vẫn cần không?
9. Launcher có cung cấp classpath URLs theo kiểu scanner hỗ trợ không?

### 27.2. Dependency convergence

Một dependency transitively kéo Servlet API hoặc Tomcat internals khác version có thể gây NoSuchMethodError và ClassCastException.

Chỉ chọn **một tập runtime dependency nhất quán** theo Tomcat/JDK/framework được hỗ trợ. Loại bản trùng và xác minh graph cuối; không giải quyết bằng cách chép thêm cùng JAR vào cả launcher và WEB-INF/lib.

## 28. Bare embedded Tomcat và Spring Boot khác nhau

Spring Boot dùng Tomcat làm servlet container nhưng bổ sung:

- Embedded web server factory và customizers.
- ApplicationContext cùng auto-configuration.
- ServletRegistrationBean/ServletContextInitializer.
- Component scanning do Spring thực hiện.
- Executable launcher cùng nested-JAR classpath support.
- Health/metrics và shutdown lifecycle của framework.

Bare embedded Tomcat cần ứng dụng tự điều phối nhiều phần trong danh sách đó.

### 28.1. Không chuyển một Boot app bằng một dòng addWebapp

Một Boot executable JAR có thể chứa:

~~~text
@SpringBootApplication
ServletRegistrationBean
ServletContextInitializer
BOOT-INF/classes/
BOOT-INF/lib/*.jar
~~~

Chỉ gọi **new Tomcat().addWebapp(...)** không tự khởi động Spring ApplicationContext hoặc đăng ký Servlet beans do Spring quản lý.

### 28.2. Spring annotations khác Servlet annotations

- @RestController/@Component được **Spring component scanning** tìm.
- @WebServlet/@WebFilter/@WebListener được xử lý bởi **Servlet deployment scanning** khi cấu hình cho phép.
- Một @RestController không tự trở thành @WebServlet.
- Tomcat có thể phục vụ DispatcherServlet được Spring đăng ký, nhưng khám phá controllers do Spring điều phối.

Khi thiếu Spring bean, không mặc định StandardJarScanner là nơi phải chỉnh.

### 28.3. Chẩn đoán đúng tầng

Đầu tiên xem framework bootstrap/auto-config khi lỗi thuộc Spring. Chỉ chuyển tới Tomcat JarScanner/SCI/web fragments nếu lỗi thực sự thuộc Servlet container discovery.

## 29. Startup performance và scan scope

Những nguồn làm embedded application khởi động chậm:

- JVM classloading/JIT.
- JarScanner duyệt nhiều JAR.
- @HandlesTypes yêu cầu kiểm tra classes.
- JSP TLD scanning.
- Framework component scanning.
- Nested-JAR URL handlers hoặc filesystem I/O.
- DB/JNDI initialization.
- Cache warm-up và migrations.

### 29.1. Chia startup thành các giai đoạn

~~~text
T0 Java main bắt đầu
T1 Tomcat instance chuẩn bị
T2 Context deployment bắt đầu
T3 JarScanner / pluggability processing
T4 Servlet/filter/listener initialization
T5 Ứng dụng và dependencies ready
T6 HTTP readiness PASS
~~~

Các mốc là cấu trúc đo đề xuất, không phải tất cả Tomcat versions xuất log y hệt.

### 29.2. Tối ưu mà không phá discovery

1. Đo thời gian startup của artifact trước.
2. Xác định JAR cần SCI/TLD/fragment và JAR không cần.
3. Loại dependencies trùng/không dùng.
4. Thu hẹp scan filters có căn cứ.
5. Không skip library cung cấp security filter hoặc framework initializer.
6. Chạy integration tests cho startup/endpoint/JSP/SPI.
7. So kết quả trong môi trường đóng gói giống production.

**Startup nhanh hơn không phải thành công nếu security filter hoặc ServletInitializer không còn chạy.**

## 30. Bảo mật và lifecycle của ClassLoader

### 30.1. Classpath rộng làm tăng rủi ro

JAR không cần thiết có thể tạo vulnerability, duplicate definitions, service providers không mong muốn và tăng chi phí scan. Pin dependencies có kiểm soát, chỉ nhận artifact từ nguồn tin cậy.

### 30.2. Không mount untrusted JAR vào WEB-INF/lib

SCI hoặc SPI provider có thể được khởi tạo/thực thi khi Tomcat startup. Không biến WEB-INF/lib hoặc launcher classpath thành vị trí upload plugin từ người dùng không tin cậy nếu không có trust model và isolation.

### 30.3. Redeploy ClassLoader leak

Những nguồn giữ classloader cũ:

- ExecutorService, Timer hoặc background thread chưa shutdown.
- ThreadLocal giữ application object.
- JDBC driver/connection pool ứng dụng tự đăng ký.
- Static registry trong parent loader giữ listener/provider.
- Old TCCL của thread sống lâu.
- Cache hoặc observability agent giữ Class reference.

Embedded launcher có thể chạy lâu hơn từng Context; khi stop/redeploy phải giải phóng tài nguyên theo lifecycle.

### 30.4. Restart không thay sửa cấu hình

Restart có thể reset loader state nhưng duplicate APIs và packaging sai vẫn tồn tại. Sửa root cause tại dependency ownership, ResourceSets hoặc bootstrap logic.

## 31. Regression tests theo cơ chế discovery

| Chức năng | Điều kiện PASS |
|---|---|
| Programmatic Servlet | Servlet mapping/response đúng |
| Annotation servlet | @WebServlet được đăng ký khi scan hợp lệ |
| SCI | onStartup được gọi đúng Context |
| @HandlesTypes | Candidate types được tìm trong phạm vi |
| web-fragment.xml | Listener/filter fragment có hiệu lực |
| ServiceLoader | Providers có đủ và loader đúng |
| JSP/TLD | JSP dùng taglib render thành công |
| META-INF/resources | HTTP serve đúng static resource |
| ClassLoader resource | getResource/getResources thấy đúng nguồn |
| ServletContext resource | getResourceAsStream thấy đúng webapp path |
| Packaged artifact | Khởi chạy ở layout/working directory production |
| Redeploy | Không giữ loader cũ hoặc thread leak |
| Namespace migration | Không trộn javax.servlet và jakarta.servlet |

### 31.1. Health check không đủ

/health/live có thể trả 200 dù SCI chưa chạy, JSP không render hoặc security filter không được đăng ký. Mỗi cơ chế quan trọng nên có assertion riêng.

### 31.2. Chạy từ working directory khác

Nếu Main sử dụng:

~~~java
new java.io.File("src/main/webapp")
~~~

thì một working directory khác sẽ khiến docBase tương đối sai. Thử executable artifact độc lập khỏi source tree để tìm hardcoded paths.

### 31.3. Kiểm tra request đầu tiên

Một Servlet lazy-initialized có thể chỉ lỗi khi nhận request đầu. Sau startup, gọi endpoint/JSP/asset thật và đối chiếu logs.

## 32. Thực hành A: addContext so với addWebapp

Mục tiêu: hiểu vì sao @WebServlet có thể không được phát hiện trong một Context được tạo tối giản.

### 32.1. Chuẩn bị

- Một project dùng Tomcat embedded tương thích với Servlet API.
- HelloServlet có @WebServlet("/hello").
- Thư mục src/main/webapp làm docBase cho thử nghiệm.
- Một launcher addContext, một launcher addWebapp.
- Không chạy hai Tomcat instances trên cùng port cùng lúc.

### 32.2. Launcher addContext

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.setBaseDir("target/tomcat-a");

Context context = tomcat.addContext(
        "/demo",
        new java.io.File("src/main/webapp").getAbsolutePath()
);

Tomcat.addServlet(context, "hello", new HelloServlet());
context.addServletMappingDecoded("/hello", "hello");

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

**Kỳ vọng:** GET /demo/hello thành công nhờ **programmatic registration**.

Nếu bỏ hai dòng đăng ký, không được giả định @WebServlet sẽ được tự scan qua Context tối giản. Hãy ghi kết quả thực nghiệm và log.

### 32.3. Launcher addWebapp

Tạo exploded webapp hợp lệ:

~~~text
target/demo-webapp/
  WEB-INF/
    classes/
      com/example/web/HelloServlet.class
    web.xml
~~~

Sau đó:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.setBaseDir("target/tomcat-b");

tomcat.addWebapp(
        "/demo",
        new java.io.File("target/demo-webapp").getAbsolutePath()
);

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

**Kỳ vọng:** khi annotation scanning được bật và class ở đúng WEB-INF/classes, Tomcat có thể phát hiện @WebServlet và map /hello.

Nếu web.xml metadata-complete=true hoặc scan rules giới hạn, kết quả có thể khác. Phải ghi cấu hình tương ứng trong báo cáo.

### 32.4. Ghi lại bằng chứng

| Kiểm tra | addContext | addWebapp |
|---|---|---|
| Class ở launcher classpath | Ghi nhận | Ghi nhận |
| Class ở WEB-INF/classes | Theo ResourceSets | Đúng layout |
| Deployment annotation scanning | Không mặc định | Theo ContextConfig/rules |
| Programmatic Servlet | Có | Không bắt buộc |
| HTTP /demo/hello | Thực nghiệm | Thực nghiệm |
| Logs | Context startup | ContextConfig/scan + HTTP |

## 33. Thực hành B: kiểm tra SCI và ServiceLoader sau đóng gói

Mục tiêu: phân biệt thư viện **class-loadable** với thư viện **discoverable**.

### 33.1. Tạo library có SCI

Ví dụ JAR:

~~~text
demo-initializer.jar
  com/example/bootstrap/ExampleInitializer.class
  META-INF/services/
    jakarta.servlet.ServletContainerInitializer
~~~

Service descriptor chứa:

~~~text
com.example.bootstrap.ExampleInitializer
~~~

SCI ghi một startup marker trong onStartup để test có thể xác nhận.

### 33.2. Lặp với ba cách đóng gói

1. Đưa JAR vào WEB-INF/lib của một exploded webapp.
2. Đưa JAR chỉ vào launcher classpath, không nằm trong WEB-INF/lib.
3. Đưa JAR vào một shaded/nested executable layout.

Ở mỗi chế độ, giữ cùng Context setup nếu có thể và ghi:

- SCI implementation class có load được không?
- Service descriptor có tồn tại đúng đường dẫn không?
- JarScanner có đi qua nguồn resource đó không?
- onStartup marker có xuất hiện không?
- App Context có started/ready không?
- Loader và resource URL thực tế là gì?

### 33.3. Các tình huống cố ý gây lỗi trên staging

**Tình huống 1: xóa service descriptor khi package.**

Implementation class vẫn còn nhưng SCI không được khai báo đúng. Đây là minh họa cho **missing SPI metadata**, không phải thiếu .class.

**Tình huống 2: đổi namespace không đúng.**

Chỉ có file META-INF/services/javax.servlet.ServletContainerInitializer trong một application Tomcat 10.1 dùng Jakarta Servlet. SCI Jakarta tương ứng sẽ không được phát hiện từ metadata cũ như mong đợi.

**Tình huống 3: cấu hình pluggabilitySkip không phù hợp.**

Một JAR chứa SCI bị bỏ khỏi scope scan. Startup có thể không báo ClassNotFoundException, nhưng component không được đăng ký.

### 33.4. Tiêu chí PASS

- Chỉ rõ cơ chế nào khiến SCI được tìm thấy.
- Lấy được evidence từ artifact entries, ClassLoader URLs và startup marker.
- Không nhầm loading class thủ công với Servlet container initialization.
- Khi đổi packaging, phát hiện được khác biệt và cách sửa mà không mở scan tất cả libraries vô điều kiện.

## 34. Thực hành C: JSP, static resources và nested JAR

### 34.1. Bộ dữ liệu thử

Chuẩn bị một webapp có:

~~~text
WEB-INF/
  classes/
    com/example/web/HelloServlet.class
  lib/
    custom-tags.jar

views/
  catalog.jsp

assets/
  common.css
~~~

JAR custom-tags.jar có META-INF chứa TLD và tag handler classes; một JAR khác có META-INF/resources/widgets/widget.css nếu cần test static resource convention.

### 34.2. Các phép kiểm tra

1. Request tới /demo/views/catalog.jsp: JSP engine có render không?
2. JSP import một taglib URI: Tomcat có tìm thấy TLD không?
3. GET /demo/assets/common.css: filesystem web resource có serve không?
4. GET /demo/widgets/widget.css: JAR static resource có được publish không?
5. In ClassLoader.getResource của một resource: có thể đọc ở loader nào?
6. In ServletContext.getResource cho URL web: có thấy tài nguyên tương ứng không?
7. Đóng gói thành executable JAR: có giữ nguyên các kết quả không?
8. Nếu không, nguyên nhân do docBase, nested JAR, JSP engine hay JarScanner filter?

### 34.3. Đọc kết quả bằng ma trận

| Hiện tượng | Classpath lookup | ServletContext lookup | Hướng xử lý |
|---|---|---|---|
| Classpath thấy CSS, HTTP 404 | Có | Không | Publish qua web resource namespace |
| JSP có file nhưng 500 | Không liên quan trực tiếp | Có thể có | Kiểm tra Jasper và JSP compile error |
| TLD nằm trong JAR nhưng URI không thấy | Có thể | Tùy layout | TLD scanning và WEB-INF/lib |
| Resource chỉ lỗi trong shaded JAR | Có thể | Có thể mất | Kiểm tra merge/resource layout |
| Resource chỉ lỗi dưới Boot nested JAR | Tùy Boot loader | Tùy framework mapping | Dùng Boot-supported resource handling |

Không có một chỉnh sửa JarScanner duy nhất giải quyết mọi hàng của bảng.

## 35. Ma trận lựa chọn cách tích hợp thư viện

| Nhu cầu | Cách ưu tiên | Điều cần tránh |
|---|---|---|
| Servlet rất ít, tự điều khiển mappings | addContext + programmatic registration | Mong @WebServlet tự scan không điều kiện |
| WAR webapp theo chuẩn | addWebapp + exploded WAR/WEB-INF | Bỏ quên docBase và WEB-INF/lib |
| Library cung cấp SCI | META-INF/services + đúng scan scope | Chỉ kiểm tra .class tồn tại |
| Library cung cấp web fragment | META-INF/web-fragment.xml trong vùng hợp lệ | Skip pluggability JAR đó |
| JSP/taglib | Jasper và TLD resources đúng layout | Chỉ thêm tomcat-embed-core rồi mong JSP chạy |
| Static assets trong library | META-INF/resources như webapp resource | Dùng getResource làm bằng chứng HTTP |
| Java SPI thuần | ServiceLoader với loader thích hợp | Nhân đôi SPI interface ở parent/child |
| Spring Boot app | Boot-supported web server bootstrap | Thay hoàn toàn bằng bare addWebapp |
| Executable nested JAR | Launcher/resource handlers phù hợp | Chuyển mọi URL sang File |
| Multi-context isolation | Định nghĩa webapp ClassLoader ownership | Đặt mọi dependency trong parent và webapp |
| Startup tối ưu | Scan filters dựa trên đo đạc | Tắt mọi SCI/TLD processing |
| Hot redeploy | Quản lý lifecycle và cleanup threads | Giữ TCCL/Context reference trong static cache |

### 35.1. Các điều kiện quyết định chính

1. **Application packaging** và launcher type.
2. **Nơi library thực sự tồn tại** ở runtime.
3. **Cơ chế discovery mà library sử dụng**.
4. **ClassLoader ownership** của API và implementation.
5. **Tính tương thích version/spec**.
6. **Startup/security budget**.
7. **Mức độ kiểm soát được phép khi Context stop/redeploy**.

## 36. Checklist kiểm tra production

- [ ] Phân biệt Java launch classpath và webapp resource/classloader scope.
- [ ] Xác định đúng Tomcat/JDK/Servlet specification version.
- [ ] Không trộn javax.servlet và jakarta.servlet.
- [ ] Không đưa duplicate Servlet/Tomcat API JAR vào WEB-INF/lib.
- [ ] Biết rõ Context được tạo bằng addContext hay addWebapp.
- [ ] Với addContext, đăng ký Servlet/Filter/Listener cần thiết rõ ràng.
- [ ] Với addWebapp, docBase là directory/WAR layout hợp lệ.
- [ ] WEB-INF/classes chứa đúng classes/resources.
- [ ] WEB-INF/lib chứa đúng webapp libraries và versions.
- [ ] Các ClassLoader parent/child có dependency ownership rõ.
- [ ] Kiểm tra ClassLoader, CodeSource, TCCL khi có classloading conflict.
- [ ] Không suy scan result từ Class.forName thành công.
- [ ] SCI có descriptor META-INF/services đúng namespace.
- [ ] @HandlesTypes chỉ dùng trong scan scope hợp lệ.
- [ ] web-fragment.xml và absolute-ordering được kiểm tra.
- [ ] metadata-complete không vô tình bỏ qua annotations cần thiết.
- [ ] TLD scan hoạt động khi ứng dụng dùng JSP/taglib.
- [ ] Jasper/JSP artifacts đồng phiên bản Tomcat được chọn.
- [ ] META-INF/resources được serve đúng URL qua ServletContext.
- [ ] ResourceSet webAppMount/base/internalPath được kiểm tra.
- [ ] scanClassPath và JarScanFilter có lý do, đã đo và test.
- [ ] Không skip JAR mang security SCI/filter/listener.
- [ ] Shaded JAR merge META-INF/services đúng.
- [ ] Nested-JAR resource URLs không bị ép thành java.io.File vô điều kiện.
- [ ] Dependency scopes phải phù hợp runtime embedded/external.
- [ ] Spring Boot bootstrap không bị nhầm với Servlet auto-discovery.
- [ ] Chạy test trên packaged artifact thực, từ working directory độc lập.
- [ ] Kiểm thử SCI, annotations, JSP/TLD, static resources và ServiceLoader.
- [ ] Ghi application startup/scan markers và Context readiness.
- [ ] Không log JSESSIONID, secrets hoặc full system properties khi debug.
- [ ] Libraries đến từ nguồn tin cậy và có version được kiểm soát.
- [ ] Executor/ThreadLocal/JDBC resources được cleanup lúc Context stop.
- [ ] Có regression tests sau khi đổi packaging, Tomcat version hoặc scan filters.

## 37. Tổng kết

**Classpath ứng dụng và khả năng khám phá thư viện trong Tomcat nhúng** cần được hiểu như một hệ thống gồm nhiều ranh giới:

~~~text
JVM launcher classpath
    |
    +-- Tomcat embedded libraries
    |
    +-- Web application Context
          |
          +-- Webapp ClassLoader
          |     +-- WEB-INF/classes
          |     +-- WEB-INF/lib
          |
          +-- WebResourceRoot / ResourceSets
          |
          +-- ContextConfig + JarScanner
                +-- Servlet annotations
                +-- ServletContainerInitializer
                +-- web-fragment.xml
                +-- JSP TLD metadata
~~~

Bảy điều cần nhớ:

1. **Class loadable không đồng nghĩa discoverable.** Tomcat chỉ đăng ký component khi đúng cơ chế deployment/scanning hoạt động.
2. **addContext và addWebapp phục vụ mục đích khác nhau.** Bare programmatic registration không mặc định tương đương full webapp deployment.
3. **WEB-INF/classes và WEB-INF/lib là ranh giới quan trọng.** Một dependency trên Main classpath không tự trở thành webapp library.
4. **SCI, web fragments, Servlet annotations, TLD và ServiceLoader là những cơ chế khác nhau.** Chẩn đoán phải xác định cơ chế thật.
5. **Shaded và nested JAR thay đổi resource layout.** Classpath URL, metadata merge và custom launchers có thể làm discovery khác với IDE.
6. **Tối ưu JarScanner phải có bằng chứng.** Scan filters quá rộng có thể làm bảo mật, JSP hoặc framework initialization lỗi.
7. **Kiểm thử packaged artifact mới là quyết định cuối.** Dùng startup logs, ClassLoader/resource diagnostics và HTTP/JSP/SPI integration tests.

Một embedded Tomcat được cấu hình đúng không chỉ khởi động thành công, mà còn **nạp đúng class từ đúng nơi, khám phá đúng thư viện cần thiết, không nhân đôi các API quan trọng và giữ được hành vi tương đương giữa môi trường phát triển và bản đóng gói production**.





