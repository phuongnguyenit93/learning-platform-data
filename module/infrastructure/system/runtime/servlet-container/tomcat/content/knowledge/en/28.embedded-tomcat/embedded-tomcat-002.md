# Khởi tạo Tomcat bằng API Java

## 1. Mục tiêu: đưa servlet container vào chính ứng dụng Java

Khi triển khai ứng dụng web Java theo mô hình truyền thống, đội vận hành cài một Apache Tomcat độc lập, cấu hình `server.xml` rồi chép WAR vào `webapps`. Với **Tomcat nhúng (embedded Tomcat)**, một chương trình Java **tự tạo và khởi động Tomcat thông qua API**, đăng ký web application, Servlet, Connector và quản lý vòng đời container ngay trong tiến trình của ứng dụng.

Điểm khác biệt quan trọng không phải Tomcat đã biến mất. Các thành phần quen thuộc như Connector, Servlet container, Context, Session, classloader, JNDI và logging vẫn tồn tại, nhưng **người tạo chương trình chịu trách nhiệm lắp ghép và vận hành** chúng thay vì dựa vào cấu hình/launcher của một bản Tomcat cài sẵn.

~~~text
Mô hình Tomcat độc lập:

OS / service manager
      |
      v
catalina.sh / Tomcat installation
      |
      v
Server -> Service -> Engine -> Host -> Context
                                   |
                                orders.war

Mô hình embedded:

OS / container runtime
      |
      v
java -jar application.jar
      |
      v
Application main()
      |
      +-- new Tomcat()
      +-- configure Connector
      +-- create Context
      +-- register Servlet
      +-- start Tomcat
      +-- manage stop/destroy
~~~

Bài trong chương **Tomcat nhúng** của module Apache Tomcat tập trung vào **khởi tạo bằng API Java thuần**. Sau bài học, người học có thể viết một ứng dụng HTTP chạy bằng Tomcat embedded, hiểu thành phần nào được tạo, chọn giữa `addContext` và `addWebapp`, tổ chức base directory, kiểm soát vòng đời, kiểm thử và tránh những lỗi thường gặp khi dùng cách triển khai này ở production.

## 2. Khi nào nên chọn embedded Tomcat?

Embedded Tomcat phù hợp khi:

- Muốn đóng gói một Java service thành ứng dụng **tự khởi động** có hàm `main()`.
- Cần chạy API/Servlet với một launcher thống nhất trong container hoặc môi trường microservice.
- Muốn tạo server tạm thời cho integration test, dùng port động và dọn dẹp sau test.
- Muốn thay đổi Connector, Context hoặc Servlet registration theo cấu hình runtime bằng mã có kiểm soát.
- Muốn giảm thao tác cài đặt server độc lập, thay bằng artifact có dependency và version rõ ràng.

Không nên mặc định embedded tốt hơn trong mọi trường hợp. Tomcat độc lập có lợi khi nhiều WAR cùng được host trong một instance có chính sách vận hành tập trung, dùng công cụ deploy/Manager sẵn có hoặc yêu cầu phân tách rõ application team với platform team.

| Quyết định | Embedded Tomcat | Tomcat độc lập |
|---|---|---|
| Ai tạo container? | `main()`/framework của ứng dụng | Bootstrap/service manager Tomcat |
| Artifact phổ biến | Executable JAR hoặc bộ JAR + launcher | WAR đưa vào một instance |
| Cấu hình | Java API, properties, framework/runtime | `server.xml`, Context descriptor, scripts |
| Dependency Tomcat | Do build của ứng dụng chọn | Do bản Tomcat được cài đặt quản lý |
| Nâng cấp Tomcat | Thay dependency rồi build/release | Thay installation/container image |
| Nhiều WAR một instance | Có thể nhưng phức tạp và ít phù hợp mô hình | Trường hợp sử dụng truyền thống |
| Tích hợp test | Có thể khởi động server tạm trong test | Cần instance test hoặc quản lý riêng |
| Security/monitoring | Ứng dụng phải cấu hình đầy đủ | Vẫn cần hardening nhưng có layout quy chuẩn |

**Không coi embedded là “Tomcat rút gọn không có Connector hoặc security”.** Dù dùng API Java, server vẫn phải được vá, cấp TLS, bảo vệ cổng, giám sát và dừng an toàn.

## 3. Cấu trúc container vẫn giữ nguyên

Các thành phần cốt lõi của Tomcat:

~~~text
Server
  |
  +-- Service
        |
        +-- Connector HTTP/1.1, HTTPS, AJP ...
        |
        +-- Engine
              |
              +-- Host
                    |
                    +-- Context /app
                          |
                          +-- Wrapper (Servlet)
                          +-- Filters / Listeners
                          +-- Sessions / Resources
~~~

Vai trò:

- **Server:** vòng đời tổng thể của Tomcat.
- **Service:** liên kết các Connector với một Engine.
- **Connector:** nhận kết nối TCP/TLS, xử lý protocol và chuyển request tới container.
- **Engine:** xử lý request theo cơ chế virtual hosts.
- **Host:** virtual host chứa một hoặc nhiều web applications.
- **Context:** một web application với context path, docBase, classloader, resources, session manager.
- **Wrapper:** thành phần Tomcat đại diện cho một Servlet và cấu hình ánh xạ của nó.

Lớp `org.apache.catalina.startup.Tomcat` là API tiện ích để dựng các thành phần cần thiết cho một Tomcat embedded phổ biến. Nó **không loại bỏ** các đối tượng Catalina ở phía dưới; các thao tác như `getConnector()`, `addContext()`, `addWebapp()` và `start()` thực chất chuẩn bị hoặc điều phối cấu trúc này.

## 4. Chọn phiên bản Tomcat và Servlet API trước khi viết code

Tomcat embedded vẫn chịu ràng buộc tương thích Java/Servlet/Jakarta EE:

| Nhánh | Servlet API chính | Namespace ứng dụng | JDK tối thiểu điển hình |
|---|---|---|---|
| Tomcat 9.0.x | Servlet 4.0 | `javax.servlet.*` | Java 8 |
| Tomcat 10.0.x | Servlet 5.0 | `jakarta.servlet.*` | Java 8; nhánh đã cũ, không chọn cho dự án mới |
| Tomcat 10.1.x | Servlet 6.0 | `jakarta.servlet.*` | Java 11 |
| Tomcat 11.0.x | Servlet 6.1 | `jakarta.servlet.*` | Java 17 |

Bảng định hướng cho các nhánh phổ biến; hãy xác nhận compatibility và trạng thái bảo trì/bản vá trên tài liệu phát hành của phiên bản sẽ triển khai.

Bài thực hành dưới đây dùng **Tomcat 10.1**, **JDK 17** và `jakarta.servlet.*`. Khi sử dụng Tomcat 9, cần đổi toàn bộ API Servlet liên quan sang `javax.servlet.*` và dependency phù hợp. Không trộn Tomcat 9 implementation với Jakarta Servlet 6 trong cùng application classpath.

Các module embedded cùng nhánh, chẳng hạn `tomcat-embed-core`, `tomcat-embed-el`, `tomcat-embed-websocket` và `tomcat-embed-jasper`, nên dùng **cùng chính xác patch version** do tổ chức phê duyệt. Không ghép `tomcat-embed-core` 10.1.x với `tomcat-embed-jasper` 11.x.

## 5. Phụ thuộc Maven tối thiểu

Để dựng server chỉ có Servlet HTTP, dependency trọng tâm là:

~~~xml
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-core</artifactId>
    <version>${tomcat.version}</version>
</dependency>
~~~

Một `pom.xml` có thể khai báo property version và Java release:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>embedded-tomcat-lab</artifactId>
    <version>1.0.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <!-- Ví dụ phiên bản cũ để học: cập nhật bản vá an toàn
             được phê duyệt trước khi dùng môi trường thật. -->
        <tomcat.version>10.1.34</tomcat.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-core</artifactId>
            <version>${tomcat.version}</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.3.0</version>
                <configuration>
                    <mainClass>com.example.EmbeddedTomcatApp</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Lưu ý phiên bản:** `10.1.34` là số phiên bản *minh họa trong bài*, không phải khuyến nghị bản vá mới nhất ở thời điểm triển khai. Trước khi dùng production, thay bằng patch release Tomcat còn được hỗ trợ, không có advisory chưa xử lý theo chính sách tổ chức và kiểm thử tương thích. Chốt version/digest thay vì dùng `LATEST` hoặc range tự nâng không kiểm soát.

Với ví dụ chỉ đăng ký Servlet HTTP, không cần thêm Jasper/JSP, WebSocket hoặc JSTL. Những khả năng đó đòi hỏi dependency và cấu hình riêng được trình bày ở phần sau.

## 6. Bố cục dự án thực hành

~~~text
embedded-tomcat-lab/
├── pom.xml
├── src/
│   └── main/
│       └── java/
│           └── com/example/
│               └── EmbeddedTomcatApp.java
└── runtime/                     # tạo lúc chạy trong lab
    ├── tomcat-base/
    └── webroot/
~~~

Giải thích:

- `pom.xml` quản lý thư viện và cách chạy bài lab.
- `EmbeddedTomcatApp.java` chứa entry point và API dựng Tomcat.
- `runtime/tomcat-base` là thư mục làm việc có thể ghi cho Tomcat instance.
- `runtime/webroot` là docBase dùng cho web application root của ví dụ.
- Bài mẫu **không cần WAR** và không cần file `server.xml` độc lập.

Trong production, không tạo ngẫu nhiên `runtime` bên dưới working directory nếu container filesystem read-only hoặc nhiều replica chia sẻ volume. Đường dẫn runtime phải có quyền, cô lập theo instance, dọn dẹp và chính sách storage riêng.

## 7. Ví dụ Java hoàn chỉnh: khởi tạo Tomcat và đăng ký Servlet

File `src/main/java/com/example/EmbeddedTomcatApp.java`:

~~~java
package com.example;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CountDownLatch;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.apache.catalina.Context;
import org.apache.catalina.Wrapper;
import org.apache.catalina.startup.Tomcat;
import org.apache.catalina.connector.Connector;

public final class EmbeddedTomcatApp {

    public static void main(String[] args) throws Exception {
        Path baseDir = Files.createDirectories(
                Path.of("runtime", "tomcat-base").toAbsolutePath());
        Path webRoot = Files.createDirectories(
                Path.of("runtime", "webroot").toAbsolutePath());

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(baseDir.toString());
        tomcat.setPort(8080);

        // Tạo Connector và chỉ bind loopback cho bài lab.
        Connector connector = tomcat.getConnector();
        connector.setProperty("address", "127.0.0.1");

        // Context path "" đại diện ứng dụng gốc.
        Context context = tomcat.addContext("", webRoot.toString());

        HttpServlet helloServlet = new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setStatus(HttpServletResponse.SC_OK);
                response.setCharacterEncoding(StandardCharsets.UTF_8.name());
                response.setContentType("text/plain");
                response.getWriter().println("Hello from embedded Tomcat");
            }
        };

        Wrapper wrapper = Tomcat.addServlet(
                context, "helloServlet", helloServlet);
        wrapper.setLoadOnStartup(1);

        context.addServletMappingDecoded("/hello", "helloServlet");

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
            } catch (Exception ex) {
                System.err.println("Tomcat stop failed: " + ex.getClass());
            }
            try {
                tomcat.destroy();
            } catch (Exception ex) {
                System.err.println("Tomcat destroy failed: " + ex.getClass());
            }
        }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println("Listening at http://127.0.0.1:8080/hello");

        // Giữ main sống khi ứng dụng không dùng Tomcat shutdown port.
        new CountDownLatch(1).await();
    }
}
~~~

**Mục đích đoạn mã:** tạo một Tomcat embedded tối thiểu, bind loopback, đăng ký Servlet với path `/hello` và dọn tài nguyên trong shutdown hook khi JVM được kết thúc bình thường. Nó chưa có TLS, authentication, access log production, health endpoints, persistent session management hay orchestrator integration.

Có hai điểm dễ bị bỏ sót:

1. Gọi `tomcat.getConnector()` **trước** `tomcat.start()` để tạo/khởi tạo default Connector theo API helper. Chỉ gọi `setPort()` mà không hề tạo Connector ở một số mẫu code có thể khiến server khởi động mà không lắng nghe cổng như mong đợi.
2. `tomcat.getServer().await()` không phải lúc nào cũng chặn theo ý muốn trong embedded deployment, đặc biệt khi shutdown port bị vô hiệu hóa. Ví dụ dùng `CountDownLatch` để giữ main thread sống. Trong ứng dụng thực, framework/service launcher có thể quản lý vòng đời bằng cách khác.

Lệnh shutdown hook là biện pháp dọn dẹp khi JVM nhận tín hiệu dừng bình thường; nó **không thể chạy** khi process bị `SIGKILL`, JVM crash nặng hoặc host mất nguồn. Ứng dụng vẫn phải chịu được đóng kết nối bất thường.

## 8. Chạy và kiểm chứng kết quả

Trong thư mục project có `pom.xml`, với Maven và JDK 17 sẵn có:

~~~bash
mvn -q compile exec:java
~~~

Ở một terminal khác trên cùng máy:

~~~bash
curl -i http://127.0.0.1:8080/hello
~~~

Kỳ vọng đại ý:

~~~http
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

Hello from embedded Tomcat
~~~

Cú pháp và cách trình bày HTTP headers thực tế có thể khác; kiểm tra quan trọng là status 200 và body từ Servlet. Nếu `curl` trả connection refused, hãy kiểm tra output khởi động, cổng đã được tạo, địa chỉ bind và tình trạng JVM thay vì đoán Servlet mapping sai.

Để dừng bài lab, kết thúc tiến trình chạy Maven/Java bằng cơ chế bình thường (ví dụ Ctrl-C ở terminal tương tác). Trong production, dùng SIGTERM/service stop và ngân sách drain hợp lý; không dùng `kill -9` làm cách dừng chuẩn.

`mvn exec:java` phù hợp bài học vì chạy `main()` trong tiến trình Maven plugin, **không** chứng minh artifact đã được đóng gói thành standalone executable JAR. Phần đóng gói được tách riêng ở dưới.

## 9. Giải phẫu từng bước của main()

| API | Tác dụng | Cần kiểm tra |
|---|---|---|
| `new Tomcat()` | Tạo helper khởi tạo embedded container | Tomcat dependency đúng phiên bản |
| `setBaseDir(path)` | Đặt thư mục làm việc/bộ dữ liệu tạm của instance | Writable, không dùng chung giữa replicas |
| `setPort(8080)` | Đặt port cho default Connector | Không xung đột port |
| `getConnector()` | Lấy/tạo default Connector | Có Connector thực được khởi động |
| `setProperty("address",...)` | Ràng buộc địa chỉ bind Connector | Chỉ loopback trong lab |
| `addContext("",docBase)` | Tạo Context root với document base | Đường dẫn tồn tại và đúng quyền |
| `Tomcat.addServlet(...)` | Tạo Wrapper và đăng ký Servlet instance | Class tương thích Jakarta Servlet |
| `addServletMappingDecoded(...)` | Ánh xạ URL vào Servlet name | Context path và mapping chính xác |
| `start()` | Khởi động các thành phần container | Lỗi lifecycle, Connector, context |
| `stop()` / `destroy()` | Dừng và giải phóng container resources | Giới hạn thời gian và xử lý lỗi |

Cấu hình phải hoàn tất **trước** khi gọi `start()` đối với các thành phần chỉ đọc lúc khởi tạo. Đổi cổng hoặc mapping sau khi Context đã chạy không phải lúc nào cũng có hiệu lực động; nên coi đó là thao tác lifecycle cần kiểm thử.

## 10. Context path khác URL pattern của Servlet

Giả sử tạo Context:

~~~java
Context context = tomcat.addContext(
    "/orders", webRoot.toString());
context.addServletMappingDecoded("/health", "healthServlet");
~~~

Nếu Servlet có tên `healthServlet` đã được đăng ký, URL thường là:

~~~text
http://127.0.0.1:8080/orders/health
              connector |--context--|--mapping--|
~~~

- **Connector port:** nơi Tomcat nhận HTTP request.
- **Context path:** phần đường dẫn chọn web application (ví dụ `/orders`).
- **Servlet mapping:** phần đường dẫn bên trong Context (ví dụ `/health`).

Trong ví dụ đầu, Context path `""` là root application và servlet mapping `/hello` nên URL chỉ có `/hello`. Dùng `addContext("/orders",...)` nhưng vẫn gọi `/hello` là một lỗi test thường gặp.

Không tự thêm context path vào `addServletMappingDecoded` nếu nó đã được áp vào `addContext`; nếu ghi `/orders/health` vào mapping của Context `/orders`, URL thực có thể bị lặp thành `/orders/orders/health`.

## 11. baseDir, docBase, appBase và tempDir không phải một

Tomcat dùng một số đường dẫn với mục đích khác nhau:

| Khái niệm | Chức năng |
|---|---|
| `Tomcat.setBaseDir` | Thư mục làm việc của Tomcat embedded, liên quan runtime/config/work theo cách API khởi tạo |
| `Context docBase` | Nguồn tài nguyên của web application: thư mục triển khai hoặc WAR |
| `Host appBase` | Vùng Host có thể tìm web applications khi auto-deploy được bật |
| `ServletContext.TEMPDIR` | Thư mục tạm do container cung cấp cho web application |
| `java.io.tmpdir` | Vùng tạm của JVM/process, không nhất thiết trùng tempDir webapp |

Đừng lấy `setBaseDir("/data")` làm bằng chứng mọi static file sẽ được phục vụ từ `/data`; ứng dụng vẫn có `docBase` riêng. Và đừng đặt `docBase` trỏ đến thư mục chứa secret chỉ vì cần một đường dẫn có tồn tại.

Trên container:

- Dùng runtime directory có thể ghi trong vùng được cho phép.
- Khi filesystem read-only, mount volume/tmpfs cần thiết cho work/temp nếu framework cần.
- Tránh để nhiều replicas cùng ghi vào một thư mục work do shared volume.
- Đặt permissions theo user không phải root.
- Lập kế hoạch cleanup, giới hạn dung lượng và quota.

## 12. Tại sao cần phân biệt addContext và addWebapp?

Đây là quyết định API quan trọng khi tạo Tomcat embedded.

**`addContext(contextPath, docBase)`** phù hợp để tạo Context có tính lập trình cao. Bạn thường sẽ tự đăng ký Servlet, Filters, listeners và những thành phần cần thiết. Đặc biệt, không nên mặc định `addContext` thực hiện toàn bộ công việc quét cấu hình của một web application hoàn chỉnh.

**`addWebapp(contextPath, docBase)`** phù hợp hơn khi muốn triển khai một web application có bố cục tiêu chuẩn, WAR/exploded directory, `WEB-INF/web.xml`, Servlet annotations và các khía cạnh webapp scanning/lifecycle theo cơ chế Tomcat.

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.getConnector();

// Một Context tạo và cấu hình Servlet bằng Java API.
Context apiContext = tomcat.addContext(
    "/api", "/srv/app/api-docroot");

// Một web application hiện hữu cần web.xml/annotation scanning.
Context legacyContext = tomcat.addWebapp(
    "/legacy", "/srv/apps/legacy.war");
~~~

Các đường dẫn trong code là **địa chỉ ví dụ**, phải được thay bằng đường dẫn có thật mà service được phép truy cập. Nếu gọi hai lần với cùng context path trên cùng Host, có thể xung đột Context; các Context phải được đặt tên và quản lý rõ ràng.

Sự khác biệt còn nằm ở classloader, resource scanning, JSP/tag libraries và deployment descriptor. Với `addContext`, một Servlet tạo thủ công hoạt động không có nghĩa rằng mọi `@WebServlet`, `@WebFilter` và `web.xml` sẽ tự được xử lý đầy đủ như khi `addWebapp`.

## 13. Đăng ký Servlet bằng class thay vì instance

Có hai hướng thường gặp:

~~~java
// Tạo sẵn Servlet instance:
Tomcat.addServlet(context, "hello", new HelloServlet());

// Hoặc đăng ký Servlet class:
Tomcat.addServlet(context, "hello",
                  "com.example.web.HelloServlet");
~~~

Với class name, Tomcat cần có thể nạp class bằng classloader phù hợp và khởi tạo Servlet theo quy định. Với instance được tạo sẵn, ứng dụng có thể chủ động xây dựng object nhưng phải hiểu lifecycle và dependency injection: Tomcat không tự tiêm mọi dependency của một DI framework vào một object do người dùng tạo.

Chọn một cách có chủ đích. Trong môi trường thực tế, nếu Servlet phụ thuộc DataSource hoặc service nghiệp vụ, nên dùng cơ chế khởi tạo/injection rõ ràng và không giữ mutable request state trong Servlet singleton.

Servlet instance thường xử lý nhiều request đồng thời. Không tạo field kiểu `currentRequestId` hoặc `currentUser` trong Servlet để lưu dữ liệu của một request; dùng local variables, request attributes hoặc context có thread-safety phù hợp.

## 14. Lifecycle của Servlet và container

~~~text
Create Tomcat / Context / Wrapper
              |
         tomcat.start()
              |
        Servlet.init()
              |
   HttpServlet.service(request)
              |
       doGet/doPost/...
              |
      More requests / async
              |
         tomcat.stop()
              |
       Servlet.destroy()
              |
       tomcat.destroy()
~~~

Các điểm lưu ý:

- `init()` được gọi theo lifecycle Servlet. `setLoadOnStartup(1)` yêu cầu container tải/khởi tạo sớm; nếu không, Servlet có thể khởi tạo khi nhận request đầu tiên, tùy registration.
- `service()`/`doGet()` có thể được gọi đồng thời từ nhiều worker threads.
- `destroy()` là điểm dọn tài nguyên theo Servlet lifecycle, không phải nơi để bảo đảm commit dữ liệu khi process bị kill.
- `stop()` dừng container; `destroy()` giải phóng những resources container đã tạo.
- `@PreDestroy` của một object DI framework không mặc nhiên đồng nghĩa Servlet `destroy()`; cần biết framework nào quản lý object.

Khi có WebSocket connections, long requests, JDBC transactions hoặc background schedulers, một lệnh `stop()` có thể làm chúng bị gián đoạn. Cần định nghĩa **graceful shutdown/drain** ở tầng ứng dụng và orchestrator, không chỉ dựa vào Java shutdown hook.

## 15. Cấu hình qua API trước khi khởi động

Một quy tắc dễ thực hành: chuẩn bị mọi thứ cần thiết rồi mới `start()`.

~~~text
1. Đọc và xác thực runtime configuration
2. Tạo writable baseDir, xác định docBase
3. Tạo Tomcat, Service/Host/Context
4. Cấu hình Connector: port, address, limits, TLS khi cần
5. Đăng ký Servlet/Filter/listener, mappings, resources
6. Đăng ký shutdown handling/health signals
7. tomcat.start()
8. Chỉ READY sau khi startup và dependencies ổn
9. Chờ stop signal, drain rồi stop/destroy
~~~

Đừng chọn default bind address ngẫu nhiên trong production. Với bài lab, chỉ bind `127.0.0.1`. Nếu đặt sau reverse proxy trong container khác, cần bind đúng interface nội bộ và dùng firewall/network policy bảo vệ backend. Bind `0.0.0.0` mà không có authentication hoặc network segmentation có thể lộ toàn bộ endpoint.

Ví dụ cổng:

~~~java
tomcat.setPort(8080);
Connector connector = tomcat.getConnector();
connector.setProperty("address", "127.0.0.1");
connector.setProperty("connectionTimeout", "20000");
~~~

Thuộc tính của Connector/ProtocolHandler có thể khác theo nhánh Tomcat và giao thức; kiểm tra API/version trước khi áp một giá trị production. Không tăng `maxThreads`, `maxConnections` hoặc `acceptCount` chỉ để làm server “nhanh hơn” nếu chưa đo bottleneck.

## 16. Lập trình vs cấu hình: nơi lưu tham số môi trường

Một executable embedded app thường đọc port, bind address, profile và đường dẫn runtime từ nguồn bên ngoài JAR. Ví dụ:

~~~java
String portText = System.getenv().getOrDefault(
    "APP_HTTP_PORT", "8080");
int port = Integer.parseInt(portText);

if (port < 1 || port > 65535) {
    throw new IllegalArgumentException("Invalid port");
}
tomcat.setPort(port);
~~~

Mã trên chỉ minh họa cách đọc/kiểm tra port. Trong thực tế cần xử lý sai định dạng, chọn policy về default/fail-fast, và kiểm tra rằng startup log không vô tình in các environment variables nhạy cảm.

Có thể có nhiều nguồn:

| Nguồn | Thường chứa | Cảnh báo |
|---|---|---|
| CLI arguments | Port, profile, mode | Process args có thể bị quan sát |
| Environment variables | Port, bind address, nonsecret config; secret reference | Không coi env là vault tuyệt đối |
| Config file ngoài JAR | Các tham số runtime | Đảm bảo permissions/versioning |
| Secret manager hoặc mounted secret | Credential/trust material | Cần integration và rotation |
| JVM system properties | Một số flags và app properties | Tránh truyền password dạng `-D...` |

**Một JAR nhiều môi trường** không có nghĩa phải nhúng credentials của mọi môi trường vào mã. Tách config/secret giống nguyên tắc của Tomcat độc lập, chỉ khác điểm đọc và gắn vào API.

## 17. Thêm static resource: docBase phải là vùng được phép public

Khi `docBase` có tài nguyên tĩnh, cần xác định resource nào có thể được phục vụ qua DefaultServlet hoặc mapping tương ứng. Với `addContext` lập trình, không mặc định mọi resource sẽ được phục vụ nếu chưa đăng ký DefaultServlet cần thiết.

Ví dụ:

~~~java
Context context = tomcat.addContext(
    "", webRoot.toAbsolutePath().toString());

Tomcat.addServlet(context, "static",
                  "org.apache.catalina.servlets.DefaultServlet");
context.addServletMappingDecoded("/assets/*", "static");
~~~

Đây là minh họa **cơ chế** đăng ký DefaultServlet; việc mapping cho một prefix có thể có semantics khác với resource root/mapping khác, vì vậy phải kiểm tra URL thực và cách Servlet resolve path. Với webapp đầy đủ qua `addWebapp`, default servlet/resource processing thường được cấu hình theo cơ chế chuẩn của Host.

Không chọn `docBase` là home directory, repository root, thư mục chứa private key hoặc mounted secrets. Nếu dùng default servlet sai, có thể vô tình làm lộ những file không intended public.

## 18. Embedded không tự thêm các framework conveniences

Tomcat cung cấp Servlet container, **không tự động** có:

- Spring MVC hoặc bất kỳ dependency injection framework nào.
- Spring Boot Actuator hay health endpoints.
- JSON binding, validation và auth middleware cho ứng dụng.
- Database migrations hoặc JDBC connection pool cấu hình sẵn đúng nhu cầu.
- Access logs, metrics exporter, distributed tracing và SLO dashboard đầy đủ.
- TLS certificate management, secret rotation hay graceful rollout.
- JSP/EL/WebSocket/JSTL runtime nếu không thêm đúng module và config.

Spring Boot có thể dùng embedded Tomcat nhưng tự tổ chức nhiều bước cấu hình. Bài này chủ động dùng **Tomcat API thuần** để thấy rõ những công việc framework thường che khuất. Không nhầm “gọi `new Tomcat()` thành công” với “ứng dụng đã sẵn sàng production”.

## 19. Thêm Filter và Listener: trách nhiệm thuộc về người dựng Context

Khi dùng `addContext`, một phần cấu hình filter/listener có thể được đăng ký bằng API Catalina thay vì trông chờ `web.xml` được quét tự động.

Ví dụ khung đăng ký Filter:

~~~java
import org.apache.tomcat.util.descriptor.web.FilterDef;
import org.apache.tomcat.util.descriptor.web.FilterMap;

FilterDef filterDef = new FilterDef();
filterDef.setFilterName("requestLogging");
filterDef.setFilterClass("com.example.web.RequestLoggingFilter");
context.addFilterDef(filterDef);

FilterMap filterMap = new FilterMap();
filterMap.setFilterName("requestLogging");
filterMap.addURLPattern("/*");
context.addFilterMap(filterMap);
~~~

Filter class phải tồn tại, có constructor/cơ chế tạo phù hợp và được classloader load được. Một request logging Filter production phải tránh in Authorization header, session cookies, body chứa PII hoặc secrets. Không biến ví dụ này thành hướng dẫn log toàn bộ request.

Với listener, có thể dùng các cơ chế đăng ký listener được Context/Tomcat version hỗ trợ hoặc xử lý trong `ServletContextListener`. Hãy kiểm tra thứ tự khởi tạo so với Servlet, tài nguyên và lúc Context bị dừng.

Nếu chuyển một WAR cũ sang embedded bằng cách thay `addWebapp` thành `addContext`, cần rà soát đủ Servlet mappings, listeners, filters, initializers, annotation scanning và JSP; thiếu một thành phần có thể dẫn đến lỗi chức năng hoặc bảo mật âm thầm.

## 20. Kịch bản cấu hình root Context và nhiều Context

Có thể tạo nhiều Context trên cùng Host:

~~~java
Context api = tomcat.addContext("/api",
        "/srv/runtime/api-docroot");
Context admin = tomcat.addContext("/admin",
        "/srv/runtime/admin-docroot");
~~~

Các Context phải có đường dẫn duy nhất trong cùng Host. Mỗi Context có thể có webapp classloader, Servlet registration, session config, JNDI resources và lifecycle riêng.

Tuy nhiên, nhiều Context cùng một embedded JVM **không có biên giới bảo mật mạnh** như tách thành hai process/Pod. Một application bị lỗi CPU, memory hoặc RCE có thể ảnh hưởng tới container chung.

Nếu /admin cần quyền quản trị, không nên mở trực tiếp nó ra Internet chỉ vì có Context path riêng. Phân tách theo mạng, authentication/authorization và có thể tách process khi mức tin cậy khác nhau.

Đối với microservice, một Context root hoặc một app Context thường đơn giản hơn và dễ quản lý rolling release. Chỉ tạo nhiều Context khi có nhu cầu kiến trúc được chứng minh.

## 21. Đăng ký Connector và nhiều cổng

Một Tomcat `Service` có thể có nhiều Connector cùng chuyển request vào Engine. Embedded app có thể thêm một Connector trước khi gọi `start()`:

~~~java
import org.apache.catalina.connector.Connector;

Connector internal = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
internal.setPort(9090);
internal.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(internal);
~~~

Đoạn này chỉ là mảnh mã để đặt trong hàm khởi tạo đã có đối tượng `tomcat`. Nó không thay default Connector; nếu đã gọi `getConnector()` trước đó, hai Connector có thể cùng hoạt động.

Cần xác định chính xác Connector nào dành cho public, private/metrics, TLS termination, readiness và traffic nghiệp vụ. Một endpoint `/admin` trong cùng Engine có thể vẫn truy cập được qua Connector public nếu không có biện pháp authorization/network segregation tương ứng.

Thêm cổng không tạo boundary bảo mật tự động. Nếu muốn tách đặc quyền, dùng network policy và authentication hoặc tách process/container khi cần. Cần kiểm tra conflict cổng, bind address và giới hạn worker/connection thực tế cho mỗi Connector.

## 22. Bảo vệ giao tiếp HTTPS

Embedded Tomcat vẫn cần TLS nếu trực tiếp nhận HTTPS. Có thể cấu hình Connector và `SSLHostConfig`/Certificate bằng API Catalina, nhưng cú pháp/khả năng hỗ trợ thay đổi theo Tomcat version, TLS provider và deployment model.

Hai mô hình:

~~~text
Client -- HTTPS:443 --> Reverse proxy -- HTTP --> Embedded Tomcat
                                      private network

Client ----------- HTTPS:8443 -------> Embedded Tomcat
                                      direct TLS termination
~~~

Nếu reverse proxy kết thúc TLS, cần:

- Giới hạn mạng giữa proxy và Tomcat; không cho client bypass proxy.
- Kiểm tra `X-Forwarded-Proto` và headers bằng trust policy phù hợp.
- Xác định có cần TLS/mTLS cho chặng backend hay không.
- Quản lý certificate, expiry, rotation và authentication ở đúng tầng.
- Không trả redirect sang HTTP chỉ vì Tomcat nhận backend protocol HTTP.

Nếu Tomcat phục vụ TLS trực tiếp, phải cấu hình key material, certificate SAN/chain, TLS versions/ciphers, permissions và test handshake. Đừng public Connector HTTP của bài lab chỉ vì nó chạy trong cùng JAR với ứng dụng đã có endpoint login.

## 23. RemoteIpValve và forwarded headers

Sau reverse proxy, `request.getRemoteAddr()` có thể trả proxy IP thay vì client IP; `request.getScheme()` có thể là `http` dù client đang dùng `https`. Một cách xử lý là `RemoteIpValve` với danh sách proxy tin cậy.

~~~java
import org.apache.catalina.valves.RemoteIpValve;

RemoteIpValve remoteIpValve = new RemoteIpValve();
remoteIpValve.setRemoteIpHeader("x-forwarded-for");
remoteIpValve.setProtocolHeader("x-forwarded-proto");

// Chỉ minh họa proxy trên loopback; cập nhật đúng hạ tầng.
remoteIpValve.setInternalProxies("127\\.0\\.0\\.1");
tomcat.getEngine().getPipeline().addValve(remoteIpValve);
~~~

Chỉ dùng khi topology thực có proxy tin cậy và đã giới hạn đường truy cập backend. Header forward do client Internet đưa vào **không đáng tin** nếu proxy không xóa/ghi đè; cho phép spoofed IP có thể phá audit, IP allowlist, rate limiting và redirect scheme.

Chuỗi regex `internalProxies` phải được thiết kế theo chính sách mạng thực, không đặt pattern tin mọi IP để sửa nhanh vấn đề log client address. Kiểm tra qua integration test với request đi qua proxy và request có header spoof từ nguồn không tin cậy.

## 24. Naming/JNDI Resource vẫn cần cấu hình

Embedded app có thể cần `java:comp/env/jdbc/Orders` như ứng dụng chạy trên Tomcat độc lập. Nhưng Resource không tự xuất hiện khi gọi `new Tomcat()`.

Mô hình:

~~~text
Servlet code -> InitialContext.lookup("java:comp/env/jdbc/Orders")
                             |
                       Tomcat naming
                             |
                      Context Resource
                             |
                         DataSource pool
                             |
                          Database
~~~

Tomcat helper có API `enableNaming()`; Resource cho Context có thể được tạo qua `ContextResource`:

~~~java
import org.apache.tomcat.util.descriptor.web.ContextResource;

tomcat.enableNaming();

ContextResource resource = new ContextResource();
resource.setName("jdbc/Orders");
resource.setType("javax.sql.DataSource");
resource.setAuth("Container");
resource.setProperty("factory",
        "org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory");
resource.setProperty("driverClassName", "org.postgresql.Driver");
context.getNamingResources().addResource(resource);
~~~

Đây là ví dụ **chưa đủ để lấy connection**. URL, secret, pool limits, JDBC driver/classloader và khởi tạo naming đúng thứ tự đều phải được cấu hình thêm trong hệ thống thực. Không hardcode password trong Java source hoặc log.

`javax.sql.DataSource` là interface thuộc Java SE, **không đổi thành** `jakarta.sql.DataSource` khi chạy Tomcat 10.1; trong khi Servlet API của Tomcat 10.1 dùng `jakarta.servlet.*`.

## 25. HTTP Session trong embedded Tomcat

Về cơ bản, `HttpSession` vẫn do Context/Manager quản lý. Embedded Tomcat không tự biến HTTP session thành state được lưu ở bên ngoài JVM.

Cần hỏi:

- Session có phải tồn tại qua JVM restart không?
- Có nhiều replicas không, có sticky routing hay session persistence/replication không?
- Session cookie đã đặt `Secure`, `HttpOnly`, `SameSite` phù hợp chưa?
- Khi login có session ID rotation để tránh session fixation không?
- Serialization compatibility và quyền truy cập session state được xử lý thế nào?
- Khi WebSocket mở, có cơ chế reconnect/re-subscribe thay vì nghĩ socket tự di chuyển không?

Nếu app cần stateless scaling, tránh lưu state nghiệp vụ bền vững trong HttpSession heap. Nếu cần state server-side nhiều node, chọn session store/persistence phù hợp và kiểm tra dưới rolling deployment.

## 26. JSP, EL, JSTL và WebSocket không mặc định có đủ

Ví dụ Servlet tối thiểu chỉ cần `tomcat-embed-core`. Nếu dùng JSP/Jakarta Pages hoặc WebSocket, thêm các embedded dependencies phù hợp **cùng patch version**:

~~~xml
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-jasper</artifactId>
    <version>${tomcat.version}</version>
</dependency>

<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-websocket</artifactId>
    <version>${tomcat.version}</version>
</dependency>
~~~

Jasper phục vụ JSP; các tag libraries như JSTL/Jakarta Tags có dependencies riêng, không tự có đầy đủ chỉ vì thêm Jasper. WebSocket endpoints cần discovery/registration theo startup model. Một Context dựng bằng `addContext` có thể không quét ứng dụng như `addWebapp`.

Không trộn `javax.websocket.*` của Java EE cũ với Tomcat 10.1 Jakarta WebSocket API. Nếu ứng dụng chỉ chạy REST, giảm dependency JSP/WebSocket cũng giảm bề mặt cập nhật và startup complexity.

## 27. Classloader, dependency và shading

Với embedded, thư viện của Tomcat thường đi cùng classpath ứng dụng hoặc packaging tool, thay vì chỉ nằm ở một `CATALINA_HOME/lib` bên ngoài. Điều này có thể phát sinh:

- Hai versions của `tomcat-embed-core` qua transitive dependency.
- Namespace `javax.servlet.*` và `jakarta.servlet.*` bị trộn.
- `tomcat-embed-jasper` và `tomcat-embed-core` không trùng patch version.
- JDBC driver không ở classloader nhìn thấy bởi JNDI DataSource factory.
- Fat JAR gộp sai `META-INF/services`, TLD, annotations hoặc duplicated resources.
- Framework tự tạo servlet container khác với instance bạn đã khởi động.

Khi cần chạy WAR truyền thống bằng `addWebapp`, hãy kiểm tra `WEB-INF/lib` không mang bản Tomcat implementation xung đột với container. Với reload nhiều lần, custom threads/ThreadLocal/JDBC drivers giữ classloader cũ có thể tạo metaspace leak như trên Tomcat độc lập.

Trước khi phát hành, xem dependency tree và SBOM, cố định version các embedded modules, kiểm tra compatibility với JDK và cập nhật security patches.

## 28. Đóng gói thành executable JAR

`mvn compile exec:java` khởi chạy chương trình thông qua Maven, **không** tự biến output thành executable JAR. Để chạy `java -jar app.jar`, cần có Main-Class trong manifest và dependency packaging.

Một ví dụ Maven Shade Plugin cho bài lab Servlet đơn giản:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-shade-plugin</artifactId>
    <version>3.6.0</version>
    <executions>
        <execution>
            <phase>package</phase>
            <goals>
                <goal>shade</goal>
            </goals>
            <configuration>
                <transformers>
                    <transformer
                        implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer" />
                    <transformer
                        implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                        <mainClass>com.example.EmbeddedTomcatApp</mainClass>
                    </transformer>
                </transformers>
            </configuration>
        </execution>
    </executions>
</plugin>
~~~

Trong ví dụ, thêm plugin vào `<build><plugins>` của `pom.xml` rồi chạy `mvn package`. Sau đó xác minh JAR có manifest, thư viện cần thiết và chạy được bằng Java 17 của môi trường đích.

**Cảnh báo:** shading có thể làm mất/ghi đè trùng `META-INF/services`, taglib resources hoặc metadata dùng cho webapp scanning. Một application dùng JSP/WebSocket/ServiceLoader cần integration tests sau đóng gói. Có thể dùng thin JAR + thư mục dependency hoặc framework packaging nếu việc gộp JAR gây xung đột.

Không nhúng Tomcat version lỗi thời vào một fat JAR rồi nghĩ nâng JDK trên máy sẽ tự cập nhật thư viện Tomcat. Version của embedded server do artifact quản lý.

## 29. Container image: immutable artifact, runtime tách biệt

Một cách phát hành embedded Tomcat là đóng gói ứng dụng thành executable JAR rồi chạy trong container:

~~~dockerfile
FROM eclipse-temurin:17-jre

WORKDIR /opt/app
COPY target/embedded-tomcat-lab-1.0.0-SNAPSHOT.jar app.jar

USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
~~~

Đây là **mẫu cấu trúc**, không phải Dockerfile production đã hardening. Cần lưu ý:

- JAR phải thực sự có Main-Class và dependencies sau bước package.
- Thư mục runtime dùng bởi `setBaseDir` phải ghi được bởi UID đang chạy.
- Có thể cần mount volume hoặc tmpfs cho work/temp; tránh ghi vào image layer read-only.
- Java heap và native memory phải phù hợp container memory limit.
- Base image cần được chọn bản vá hỗ trợ, ghim digest và scan vulnerabilities.
- Không copy secret, keystore private key hoặc dữ liệu production vào image.

**Quan trọng:** code lab bind `127.0.0.1`. Khi chạy Kubernetes/Docker với client ở network namespace khác, một Container/Pod Service có thể **không truy cập được** Connector nếu vẫn chỉ listen loopback. Hãy định nghĩa bind address từ runtime config và chặn mạng backend theo policy, không mở toàn bộ endpoint công khai.

Trong thiết kế immutable, application classes và Tomcat library version đi cùng artifact. URL database, port, secret và các giới hạn vận hành cần là cấu hình runtime có kiểm soát.

## 30. Quản lý vòng đời: startup, readiness, drain, stop

Embedded app cần xác định vòng đời thay vì chỉ gọi `tomcat.start()` và bỏ mặc process:

~~~text
CREATED
   |
CONFIGURING
   | configure Tomcat, Context, Servlet, Connector
   v
STARTING
   | start container; initialize required dependencies
   v
READY
   | serve new HTTP requests
   |
   | deployment / scale-in / admin drain
   v
DRAINING
   | stop advertising readiness
   | refuse new work when appropriate
   | wait bounded time for in-flight requests
   v
STOPPING
   | stop() -> destroy()
   v
STOPPED
~~~

Để phối hợp với orchestrator, nên có cơ chế nhận tín hiệu **drain trước JVM shutdown** nếu nghiệp vụ cần hoàn tất request. Chỉ shutdown hook trong `main()` không bảo đảm client nhận response, WebSocket close frame hoặc transaction cuối.

Một thứ tự thường phù hợp:

1. Mark node NOT_READY.
2. Chờ propagation để proxy/LB dừng cấp traffic mới.
3. Chặn/giảm admission tại app nếu có request mới đến trong thời gian propagation.
4. Đóng các kết nối sống lâu theo policy, hoàn tất in-flight jobs trong deadline.
5. Dừng Tomcat và tài nguyên phụ thuộc.
6. Process thoát với mã đúng; platform dọn Pod/service.

Đừng chờ vô hạn các WebSocket connections có thể tồn tại hàng giờ. Grace period cần hữu hạn, cùng chiến lược client reconnect, retry và state recovery.

## 31. Readiness khác liveness và “cổng đã bind”

Một HTTP port đang lắng nghe không chứng minh ứng dụng có thể phục vụ đầy đủ.

| Trạng thái | Ý nghĩa |
|---|---|
| TCP port open | Connector đã bind một socket |
| Tomcat started | Container đã qua một số bước lifecycle khởi động |
| Application readiness | Servlet, config, secret, DB và dependencies thiết yếu đủ khả dụng |
| Liveness | Process có thể tiếp tục chạy; không nhất thiết mọi dependency đều khỏe |
| Draining | Không nên nhận request mới dù process còn chạy |

Một ứng dụng embedded nên có một ready flag hoặc health component quản lý lifecycle. Readiness servlet có thể trả `200` khi đủ điều kiện phục vụ và `503` khi chưa sẵn sàng/đang drain. Không đặt health endpoint public trả toàn bộ environment, JDBC URL hay secret.

Trong Kubernetes, nếu liveness probe liên tục gọi DB và đánh dấu Tomcat không sống khi DB outage, có thể tạo restart storm trên nhiều replicas. Liveness nên phản ánh khả năng tiến triển nội tại; readiness có thể xét dependency thiết yếu theo policy.

Đặt readiness READY **sau** `tomcat.start()` và sau bước bootstrap nghiệp vụ cần thiết, không chỉ vì method `main()` đã bắt đầu chạy.

## 32. Access logging và application logging

Tomcat embedded vẫn có `Valve` để ghi access logs. Ví dụ đăng ký `AccessLogValve` qua API:

~~~java
import org.apache.catalina.valves.AccessLogValve;

AccessLogValve accessLog = new AccessLogValve();
accessLog.setDirectory("logs");
accessLog.setPrefix("access");
accessLog.setSuffix(".log");
accessLog.setPattern("%h %l %u %t \"%r\" %s %b %D");

tomcat.getHost().getPipeline().addValve(accessLog);
~~~

Đây chỉ là **fragment minh họa**. Pattern `%r` có thể bao gồm URL query string, làm lộ session token hoặc dữ liệu cá nhân nếu ứng dụng đặt secret trong URL. Trong production phải review format, retention, permissions, masking và ingestion.

Có thể chọn structured access logs đi vào collector tập trung hoặc stdout/stderr trong container. Nếu ghi file, chọn đường dẫn writable có quota/rotation; không để hai replicas ghi chồng cùng một log file trên shared volume.

Application logging phải có correlation ID, mức log hợp lý và không ghi raw Authorization/Cookie headers. Đừng dùng `System.out.println` của bài lab làm chiến lược logging production.

## 33. JMX, metrics và hiệu năng embedded

Các thành phần Connector/Executor của embedded Tomcat có giới hạn giống bản độc lập. Để vận hành cần đo:

| Nhóm | Ví dụ metric |
|---|---|
| Traffic | Request rate, 4xx/5xx, bytes, p95/p99 |
| Connector | Open connections, new connections, maxConnections |
| Workers | Busy/current/max threads, queue depth nếu implementation có |
| JVM | Heap, GC pause, CPU/throttling, RSS, file descriptors |
| Downstream | JDBC pool wait/active, SQL latency, remote API timeout |
| Sessions/WebSocket | Active sessions, close codes, reconnect rates |
| Lifecycle | Startup time, readiness, restarts, OOMKilled |

Tomcat có MBeans liên quan `ThreadPool`, `GlobalRequestProcessor` và `Manager` khi được đăng ký phù hợp. ObjectName và attributes tùy version/Connector/Executor; đừng mặc định một `queueSize` luôn tồn tại.

Không expose JMX remote hay Tomcat Manager public chỉ để thu thập metrics. Ưu tiên exporter/agent nội bộ và mạng có kiểm soát. Các metric labels không nên chứa raw session IDs, user tokens hoặc URL có PII.

Tăng `maxThreads` để đạt RPS cao hơn chỉ hợp lý nếu điểm nghẽn là worker concurrency **và** database, CPU, network còn headroom. Embedded Tomcat không loại bỏ dependency bottleneck.

## 34. Failure handling: đừng báo ready khi startup hỏng

Một số lỗi startup hay gặp:

- Port bind thất bại do đã có process khác lắng nghe.
- Class `jakarta.servlet.*` thiếu hoặc xung đột bản `javax.servlet.*`.
- Tomcat/JDK không tương thích.
- `docBase` trỏ sai thư mục hoặc `baseDir` không writable.
- Servlet class không load được hoặc `init()` ném exception.
- Filter/Listener mapping sai hoặc cấu hình bảo mật chưa được áp dụng.
- JDBC resource/secret/keystore không tồn tại.
- Một Context khác đã chiếm context path.
- Connector bị tạo trễ, không hề listen cổng mong muốn.

Khi `tomcat.start()` hoặc bootstrap thất bại, process nên ghi lỗi đã được làm sạch và kết thúc với mã lỗi thích hợp. **Không bắt exception rồi tiếp tục phát tín hiệu READY**.

Khi đổi phiên bản Tomcat embedded, kiểm tra migration của Servlet namespace, TLD, classpath, Jakarta API compatibility và các config attributes. Nhiều lỗi chỉ xuất hiện khi init Servlet hoặc request đầu tiên, không nhất thiết khi JVM vừa tạo process.

## 35. Test port động để tránh xung đột

Với integration test, hardcode port 8080 làm test chạy song song dễ đụng cổng. Có thể cấu hình port 0 để hệ điều hành chọn cổng còn trống:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir(tempBaseDir.toString());
tomcat.setPort(0);

Connector connector = tomcat.getConnector();
connector.setProperty("address", "127.0.0.1");

// Tạo Context và đăng ký Servlet ở đây.
tomcat.start();

int actualPort = connector.getLocalPort();
if (actualPort <= 0) {
    throw new IllegalStateException("Port binding failed");
}
~~~

Phần mã này là fragment cho một test đã có `tempBaseDir` và các registrations, không chạy độc lập. Sau startup, client test gọi `http://127.0.0.1:<actualPort>/hello` với actualPort thật.

Yêu cầu:

- Dùng temp baseDir/docBase riêng cho mỗi test.
- Đặt connect/read timeout cho HTTP client test.
- Test HTTP status, headers, body và error behavior.
- Luôn gọi `stop()/destroy()` trong teardown, kể cả khi assertion lỗi.
- Không dùng production DB/secret trong test.
- Không để test chạy xong mà giữ static thread hoặc HTTP listener.

## 36. Unit test, integration test và smoke test

Không nên coi mọi loại test là như nhau:

| Loại | Kiểm tra | Cần Tomcat thật? |
|---|---|---|
| Unit test service | Quy tắc nghiệp vụ và validation | Thường không |
| Servlet unit test với mock | Mapping logic hoặc response behavior đơn vị | Không nhất thiết |
| Embedded integration test | Real Connector, Servlet lifecycle và HTTP round-trip | Có |
| WAR compatibility test | `web.xml`, annotations, Filters, JSP, sessions theo WAR | Có, chọn `addWebapp` khi phù hợp |
| Container image smoke test | Entrypoint, port, file permissions, JDK và readiness | Có |
| Production canary | TLS/proxy/security/metrics và real dependency | Có, trong môi trường quản trị |

Một test `new Tomcat(); start(); stop();` chỉ xác nhận container bắt đầu/dừng ở mức nào đó. Nó không thay thế test request qua network, authentication/authorization, concurrent access và behavior lúc restart.

Với một ứng dụng có POST tạo đơn hàng, kiểm tra idempotency/retry và trạng thái sau khi connection bị ngắt. Tomcat embedded chỉ là transport/container, không bảo đảm nghiệp vụ được commit chính xác nếu client mất response.

## 37. Bài thực hành: tự dựng Tomcat có Context riêng

**Mục tiêu:** từ một project Maven với Tomcat embed-core, khởi động HTTP server, tạo Context path, đăng ký hai Servlet và xác minh request.

### Bước 1 — Tạo môi trường

1. Dùng JDK 17, Maven tương thích và một thư mục project riêng.
2. Khai báo dependency `tomcat-embed-core` cùng patch version đã phê duyệt.
3. Tạo entry point `EmbeddedTomcatApp` theo mục 7.
4. Tạo runtime baseDir và webRoot do user chạy app có quyền ghi.
5. Bind Connector chỉ trên `127.0.0.1` cho bài lab, không công khai qua Internet.
6. Xác nhận cổng 8080 không bị process khác sử dụng.

### Bước 2 — Thêm Servlet thứ hai

Giả sử có một Servlet tên `healthServlet`, thực hiện:

~~~java
HttpServlet health = new HttpServlet() {
    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp)
            throws IOException {
        resp.setStatus(HttpServletResponse.SC_OK);
        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().print("READY");
    }
};
Tomcat.addServlet(context, "healthServlet", health);
context.addServletMappingDecoded("/health", "healthServlet");
~~~

Fragment dùng các imports `HttpServlet`, `HttpServletRequest`, `HttpServletResponse`, `IOException` từ ví dụ trước. Nó chỉ minh họa health endpoint đơn giản; trong production readiness phải phản ánh trạng thái bootstrap/drain và dependencies thiết yếu.

### Bước 3 — Kiểm chứng

~~~bash
mvn -q compile exec:java

# Ở terminal khác:
curl -i http://127.0.0.1:8080/hello
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/missing
~~~

Kỳ vọng:

- `/hello` trả 200 và nội dung Servlet.
- `/health` trả 200, nội dung `READY`.
- `/missing` không khớp mapping và trả 404.
- Đổi context path từ `""` sang `/orders` phải đổi URL thành `/orders/hello` và `/orders/health`.
- Nếu cố tình chiếm cổng 8080 trước khi chạy, startup phải báo lỗi chứ không tiếp tục như server khỏe.

### Bước 4 — Khởi động lại

Dừng tiến trình bằng cách bình thường, kiểm tra Connector đã đóng. Khởi động lại rồi lặp các request. Nếu dùng file runtime được tạo tự động, xác nhận app không cần quyền root và không vô tình để secret trong docBase.

Bài thực hành này kiểm chứng **cấu trúc** embedded Tomcat, không đo throughput hoặc coi kết quả là production readiness.

## 38. Bài thực hành mở rộng: so sánh addContext và addWebapp

Tạo một WAR thử nghiệm chứa `WEB-INF/web.xml` với mapping servlet và một `@WebServlet`. Dùng hai cấu hình riêng:

**Cấu hình A:**

~~~java
Context context = tomcat.addContext(
        "/demo", "/path/to/exploded-webroot");
// Đăng ký Servlet và Filter thủ công.
~~~

**Cấu hình B:**

~~~java
Context context = tomcat.addWebapp(
        "/demo", "/path/to/demo.war");
// Để Tomcat xử lý webapp descriptor/scan phù hợp.
~~~

Thử nghiệm ở hai lần chạy khác nhau vì cùng Host không nên có hai Context cùng `/demo`:

1. Kiểm tra Servlet mapping nào tồn tại.
2. Kiểm tra `web.xml` đã được xử lý như dự kiến chưa.
3. Kiểm tra annotation scanning và `@WebServlet`.
4. Nếu có JSP, xác minh Jasper/tag library modules.
5. So sánh classloader, resource access và startup time.
6. Kiểm tra Context stop/redeploy có đóng hết custom threads không.

**Bài học:** `addContext` thuận tiện cho registration bằng Java, còn `addWebapp` phù hợp hơn khi muốn chạy một webapp theo quy ước WAR. Không giả định hai API cùng xử lý mọi metadata webapp một cách giống nhau.

## 39. Embedded Tomcat khác gì Spring Boot dùng Tomcat?

Một ứng dụng Spring Boot dùng Servlet stack có thể nhúng Tomcat, nhưng Spring Boot thường tự tổ chức:

- Tạo `ServletWebServerApplicationContext` và web server factory tương ứng.
- Đọc cấu hình port, context path, SSL, thread limits từ properties.
- Đăng ký DispatcherServlet, filters, application listeners.
- Quản lý startup/shutdown theo framework lifecycle.
- Cung cấp health/metrics qua các thành phần bổ sung khi được bật.
- Đóng gói executable archive theo build plugin của framework.

Vì vậy, nếu ứng dụng đã dùng Spring Boot, **không tạo thêm một `new Tomcat()` song song** trong `main()` chỉ để chỉnh port hoặc đăng ký Servlet; làm vậy có thể mở cổng thứ hai và tạo hai application contexts ngoài ý muốn.

Ví dụ Java API thuần trong bài giúp hiểu những gì nằm bên dưới framework. Khi ứng dụng có framework, nên dùng API cấu hình/customizer chính thức của framework cho embedded server theo đúng version, tránh chỉnh trực tiếp các đối tượng Tomcat khi framework đã quản lý lifecycle.

## 40. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| `mvn compile exec:java` lỗi compile import Servlet | Dependency/version hoặc namespace sai | Tomcat 10.1 dùng `jakarta.servlet.*` |
| Chương trình chạy nhưng không mở port | Chưa tạo Connector hoặc bind sai | `getConnector()` trước start, địa chỉ/port |
| Port 8080 already in use | Process khác đang listen | OS socket/process listing, chọn port khác |
| `/hello` trả 404 | Context path/mapping sai | `addContext` path, `addServletMappingDecoded` |
| `/orders/hello` trả 404 nhưng `/hello` OK | Context đang root thay vì `/orders` | Kiểm tra Context path thực |
| Servlet không chạy `init()` tại startup | Chưa cấu hình load-on-startup hoặc class init lỗi | Wrapper, lifecycle logs |
| `@WebServlet` không được quét | Dùng `addContext` nhưng kỳ vọng full webapp scan | Xem `addWebapp` và discovery policy |
| JSP trả lỗi compiler/taglib | Thiếu Jasper/EL/JSTL hoặc config sai | Dependency versions, TLD scanning |
| WebSocket endpoint không tồn tại | Thiếu websocket module hoặc endpoint discovery | Jakarta API và startup model |
| `ClassNotFoundException` khi chạy fat JAR | Shading/classpath làm mất class/resources | JAR entries, META-INF/services, manifests |
| Container health OK nhưng service không truy cập được | Bind loopback trong Pod | Socket bind address, Service/network policy |
| 502 từ ingress | Backend chưa READY, port mismatch, reset | Proxy upstream, Tomcat logs, readiness |
| Redirect sai sang http | Forwarded headers/trust policy chưa chuẩn | `RemoteIpValve`, TLS termination |
| Không lookup được JNDI | Naming chưa bật/resource chưa đăng ký | `enableNaming()`, ContextResource |
| `OutOfMemoryError` sau khi tăng connections | Heap/native/FD/thread buffers bão hòa | JVM/GC/OS metrics |
| App không thoát khi dừng | Non-daemon threads, latch/stop lifecycle sai | Thread dumps, shutdown hook, timeouts |
| App thoát ngay sau start | Main kết thúc hoặc shutdown await không chặn | Lifecycle wait/CountDownLatch |
| Session mất sau restart | Session chỉ ở local heap | Manager/persistence/replication policy |
| Metrics không có queue depth | Executor/exporter không expose | MBean inventory, instrumentation |

Một thứ tự điều tra hữu ích là **Java process/entrypoint → dependency/runtime → Connector/bind → Host/Context → Servlet mapping → Filters/security → downstream resources → readiness/proxy**. Đừng sửa Servlet mapping nếu client còn chưa kết nối được tới port.

## 41. Hardening riêng cho ứng dụng embedded

Mô hình embedded chuyển trách nhiệm quản lý container vào ứng dụng và pipeline. Một checklist bảo mật:

- Cố định và cập nhật bản vá Tomcat embedded/JDK; theo dõi CVE/advisories.
- Giảm dependency không cần thiết (JSP, WebSocket, admin components nếu không dùng).
- Không tự bật Tomcat Manager/Host Manager hoặc trang quản trị public.
- Bind Connector theo topology, chặn truy cập backend bypass reverse proxy.
- Dùng HTTPS/TLS policy hợp lệ ở edge hoặc Tomcat; quản lý certificate/keys an toàn.
- Chỉ tin forwarded headers từ proxy đã kiểm soát.
- Kiểm tra authentication/authorization trên **từng endpoint** và role chính xác.
- Cấu hình session cookie, CSRF, CORS và security headers theo threat model.
- Giới hạn request/body/header size, connections, threads, timeouts và upload paths.
- Không phục vụ docBase chứa repository, config, secret, heap dump hoặc log.
- Chạy process bằng tài khoản tối thiểu, filesystem read-only khi phù hợp và runtime volume giới hạn quyền.
- Không expose JMX, debug endpoints, thread dumps hoặc environment properties public.
- Có logs/metrics/correlation nhưng không thu thập credential, cookie và dữ liệu nhạy cảm tùy tiện.

Một embedded app có thể vận hành an toàn như Tomcat độc lập khi thiết kế đầy đủ những lớp này. Ngược lại, câu lệnh `new Tomcat(); tomcat.start()` chỉ chứng minh có một HTTP server, không phải security posture production.

## 42. Kế hoạch release, canary và rollback

Với Tomcat embedded, nâng phiên bản Tomcat thường là nâng **dependency của ứng dụng** rồi build/redeploy:

~~~text
Source + pinned Tomcat dependency
              |
              v
Build / dependency scan / SBOM
              |
              v
Integration tests using real HTTP
              |
              v
Executable artifact + digest
              |
              v
Staging / security / load tests
              |
              v
Canary replica(s)
              |
              v
Rolling rollout + metrics
              |
              v
Complete or rollback
~~~

Trước khi thay Tomcat major/minor hoặc JDK:

1. Kiểm tra matrix Servlet/Jakarta compatibility.
2. Rà soát thuộc tính Connector, Session Manager, SSL và classloader.
3. Chạy tests có HTTP request thật, Servlet init/destroy, Filter, JSP/WS nếu có.
4. Kiểm tra security headers, TLS, forwarded headers và static files.
5. Đo p95/p99, throughput, memory/GC, startup time.
6. Thử rolling shutdown, retry của client và session behavior.
7. Ghi artifact digest, config version và image digest.
8. Có rollback artifact/config tương thích, không chỉ rollback version string.

Một lợi ích của embedded là ứng dụng và container version đi cùng nhau, nhưng cũng là một rủi ro: **mỗi service phải chủ động cập nhật** thư viện nhúng. Nếu tổ chức có hàng chục microservices, cần quy trình inventory và patch rollout, không nghĩ đội platform cập nhật một Tomcat cài chung là đủ.

## 43. Checklist trước khi đưa vào production

**Khởi tạo và đóng gói**

- Có `main()` hoặc framework launcher duy nhất; không vô tình tạo hai Tomcat instances.
- Các modules Tomcat embedded dùng cùng version đã được phê duyệt.
- Java/Jakarta Servlet API tương thích với Tomcat đang nhúng.
- `baseDir`/`docBase`/temp dirs đúng quyền và không chứa secrets.
- Connector được tạo trước `start()`, bind/port đúng topology.
- Servlet/Filter/listener/JNDI registration đầy đủ.
- Executable JAR/image chạy độc lập, không chỉ chạy được qua Maven.

**Vận hành và độ tin cậy**

- Liveness/readiness và quá trình draining phù hợp.
- Startup error khiến process fail, không trả READY giả.
- Shutdown dọn Tomcat, worker threads, scheduler và JDBC resources.
- Có bounded timeout cho in-flight work và client reconnect.
- Session persistence/replication/affinity được xác định, không dựa vào giả định.
- Có integration tests trên đúng artifact và môi trường runtime.
- Có access logs, metrics, GC/process diagnostics và dashboard.
- Có canary, rollback, dependency/security scanning và version inventory.

**Bảo mật**

- Backend Connector và admin endpoints được bảo vệ bằng mạng/identity.
- TLS/forwarded headers/host routing đúng trust boundary.
- Không có credential trong JAR, command line, docBase hoặc logs.
- Access logs không để lộ URL chứa token/PII.
- Không public JMX, Manager, shutdown API hoặc debug information.
- Container chạy least privilege, có quota cho files/memory/FD.
- Session cookies, upload limits và authorization được kiểm thử.

## 44. Kết luận

**Khởi tạo Tomcat bằng API Java** cho phép xây một ứng dụng tự chạy với `Tomcat`, `Connector`, `Context`, `Wrapper/Servlet` và vòng đời `start() → stop() → destroy()`. Đây là cách hữu ích để làm microservice Java, dựng integration test và hiểu rõ những thành phần mà framework thường cấu hình thay.

Điểm cốt lõi là không dừng ở việc khởi động server rồi nhận HTTP 200. Cần chọn đúng `addContext` hoặc `addWebapp`, kiểm soát baseDir/docBase, classloader và dependency versions, cấu hình TLS và nguồn secret, giám sát hiệu năng, đặt readiness/draining và thử shutdown/rollback. **Embedded Tomcat vẫn là Apache Tomcat với đầy đủ trách nhiệm bảo mật và vận hành production; thay đổi nằm ở người dựng và quản lý lifecycle của container.**
