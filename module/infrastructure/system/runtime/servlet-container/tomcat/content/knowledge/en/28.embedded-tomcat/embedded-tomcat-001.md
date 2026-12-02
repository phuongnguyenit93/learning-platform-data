# Tomcat nhúng khác bản độc lập ở cách ghép nối và quản lý

Apache Tomcat có thể vận hành theo hai cách phổ biến: **bản độc lập (standalone/external Tomcat)** được cài như một server riêng rồi nhận các ứng dụng WAR, hoặc **Tomcat nhúng (embedded Tomcat)** được đưa vào dependency của một ứng dụng Java và khởi động ngay trong tiến trình do ứng dụng quản lý. Cả hai đều dựa trên các thành phần Servlet container của Tomcat — Connector, Catalina, Servlet lifecycle, classloader, session và tài nguyên — nhưng **khác nhau rất rõ ở chỗ ai lắp ghép các thành phần, ai khởi động JVM và ai chịu trách nhiệm cấu hình, nâng cấp, dừng dịch vụ**.

Ví dụ: một nhóm vận hành có Tomcat cài trong `/opt/tomcat`, triển khai `shop.war` vào `webapps` và cấu hình `server.xml`. Một nhóm khác triển khai ứng dụng dưới dạng `shop-service.jar`, bên trong chứa thư viện Tomcat nhúng; chỉ chạy `java -jar shop-service.jar`. Trong trường hợp thứ hai, Tomcat **vẫn hiện diện và xử lý HTTP như servlet container**, chứ không biến mất hoặc tự động trở thành một server không cần vận hành.

Mục tiêu bài học là hiểu hai cách ghép nối, khởi chạy Tomcat nhúng bằng Java, so sánh vòng đời và cấu hình với standalone, chỉ ra những trade-off trong Spring Boot, WAR/JAR, bảo mật, logging, session, JNDI, TLS và giải thích khi nào nên chọn từng mô hình.

## 1. Hai mô hình triển khai cùng một servlet container

**Standalone:** hệ thống hoặc nhóm platform dựng Tomcat trước, sau đó đưa ứng dụng vào.

~~~text
OS / VM / container
└── Tomcat installation (CATALINA_HOME + CATALINA_BASE)
    ├── bin/catalina.sh, startup.sh, service wrapper
    ├── conf/server.xml, context.xml, logging.properties
    ├── lib/ (shared/container libraries)
    ├── logs/, temp/, work/
    └── webapps/
        ├── shop.war
        └── admin.war
~~~

**Embedded:** ứng dụng mang thư viện Tomcat và khởi động container bằng Java code hoặc framework.

~~~text
OS / VM / container
└── Java application process
    ├── main(): bootstrap ứng dụng
    ├── Embedded Tomcat (dependencies)
    │   ├── Connector / Engine / Host / Context
    │   └── Servlet runtime
    ├── Business application
    ├── Libraries và config ứng dụng
    └── Logs, cache, temp, metrics
~~~

Sự khác biệt cốt lõi không nằm ở việc HTTP request “đi qua Tomcat hay không”: **cả hai đều có Tomcat**. Khác biệt nằm ở **deployment unit** và **quyền điều khiển vòng đời**.

## 2. Bảng so sánh nhanh

| Khía cạnh | Tomcat độc lập | Tomcat nhúng |
|---|---|---|
| Điểm khởi động | Script/service của Tomcat | `main()` hoặc framework của ứng dụng |
| Artifact thường gặp | WAR (exploded hoặc packaged) | Runnable JAR, custom distribution hoặc ứng dụng chứa Tomcat dependencies |
| Ai khởi tạo container? | Catalina bootstrap/config bên ngoài WAR | Application/framework bootstrap |
| Cấu hình Connector | Chủ yếu `server.xml`, config Tomcat | Java code, properties, framework customizers |
| Nâng cấp Tomcat | Thay server installation/image | Nâng dependency Tomcat và build/redeploy ứng dụng |
| Phạm vi nâng cấp | Có thể ảnh hưởng nhiều WAR cùng instance | Thường theo từng ứng dụng/deployment |
| Các Context | Có thể host nhiều WAR | Thường một ứng dụng, nhưng kỹ thuật vẫn có thể nhiều Context |
| Classloader | Container/common và webapp classloader theo deployment | Dependency graph/app classloader và Context classloader theo bootstrap |
| JNDI/Realm/cluster | Có vị trí cấu hình container rõ ràng | Phải cấu hình/tích hợp cụ thể, không tự có mọi resource |
| Restart | Restart Tomcat instance, có thể ảnh hưởng nhiều ứng dụng | Restart process ứng dụng, thường kèm Tomcat |
| Logging/health/metrics | Vận hành cấp server + từng webapp | Thường tích hợp với logging/health/metrics của ứng dụng |
| Lợi ích | Tách lớp platform khỏi WAR; quản lý nhiều app | Artifact tự chứa, dễ đồng bộ app/runtime và tự động deploy |
| Rủi ro | Config drift trên server, nhiều app chung failure domain | Mỗi app chịu trách nhiệm version/security/config Tomcat |

**Embedded không đồng nghĩa nhẹ hơn về runtime theo mọi phép đo**, và standalone không có nghĩa đã lỗi thời. Hiệu năng, tính sẵn sàng và bảo mật phụ thuộc **phiên bản, code, cấu hình và vận hành thực tế**.

## 3. Ranh giới ghép nối: server chứa app hay app chứa server?

Một cách ghi nhớ:

- **Standalone: server → application.** Tomcat được cài và chạy, sau đó phát hiện/deploy WAR để cung cấp ServletContext.
- **Embedded: application → server.** `main()` hoặc framework khởi tạo các thành phần Tomcat, kết nối Servlet/Filter/Listener và gọi `start()`.
- **Cả hai:** request vẫn đi qua HTTP Connector, Catalina pipeline, Context và Servlet API.

~~~mermaid
flowchart LR
    subgraph S[Standalone]
      T[Tomcat process / bootstrap] --> W[Deploy WAR]
      W --> SC[ServletContext]
    end
    subgraph E[Embedded]
      M[Application main()] --> ET[Create embedded Tomcat]
      ET --> REG[Register Servlet / webapp]
      REG --> EC[ServletContext]
    end
    SC --> H[HTTP requests qua Tomcat]
    EC --> H
~~~

Sơ đồ là luồng sở hữu/quản lý, **không có nghĩa hai hệ thống chạy chung một Tomcat instance**.

## 4. Những thành phần Tomcat không biến mất khi nhúng

Tomcat nhúng vẫn cần những lớp logic quen thuộc:

| Thành phần | Vai trò | Trạng thái trong embedded |
|---|---|---|
| `Connector` | Nhận HTTP/HTTPS, parse request, response I/O | Vẫn phải tạo và cấu hình |
| `Service`/`Engine` | Điều phối request tới Host/Context | Có thể được bootstrap tạo mặc định |
| `Host` | Virtual host và mapping Context | Tồn tại theo cấu hình bootstrap |
| `Context` | Một web application/ServletContext | Tạo bằng code hoặc framework |
| `Servlet`, `Filter`, `Listener` | Vòng đời và pipeline ứng dụng | Đăng ký bằng code/annotation/framework |
| `Session Manager` | Quản lý HttpSession | Vẫn có, nhưng tính HA phải cấu hình riêng |
| `Realm`/Security | Authentication/container security nếu dùng | Cần tích hợp và kiểm chứng |
| `Web resources`/JSP | Static resources, JSP compilation khi được cung cấp | Có thể cần dependency và cấu hình bổ sung |
| `Classloader` | Phân tách class/resource theo mô hình runtime | Bố cục có thể khác bản WAR độc lập |

Chuyển từ WAR độc lập sang executable JAR không làm mất yêu cầu session fixation protection, request timeouts, TLS, thread limits hoặc lifecycle cleanup.

## 5. Vòng đời của standalone Tomcat

Một quy trình thường gặp:

~~~text
Install Tomcat runtime
    ↓
Create/configure CATALINA_BASE
    ↓
Set JAVA_HOME / JVM opts / server.xml
    ↓
Start service: catalina.sh run / systemd
    ↓
Connector, Engine, Host initialized
    ↓
Deploy WAR/exploded Context
    ↓
ServletContext / filters / listeners initialized
    ↓
Serve requests
    ↓
Undeploy/redeploy WAR hoặc stop Tomcat service
~~~

Bộ phận vận hành server có thể thay `server.xml`, cấu hình connectors và cập nhật phiên bản Tomcat mà không sửa mã nguồn WAR, **nhưng vẫn phải kiểm tra tương thích**. Nhiều WAR chia sẻ một instance nghĩa là thay JVM flags hoặc Connector có thể tác động tất cả ứng dụng.

`CATALINA_HOME` thường chỉ tới binary installation, `CATALINA_BASE` chứa cấu hình/runtime riêng của instance. Hai biến có thể trỏ cùng một nơi trong môi trường đơn giản nhưng việc tách chúng hữu ích khi vận hành nhiều instance.

## 6. Vòng đời của embedded Tomcat

Quy trình điển hình:

~~~text
Resolve Tomcat dependencies cùng ứng dụng
    ↓
Build runnable JAR / image
    ↓
Start JVM: application main()
    ↓
Load app config, create Tomcat / Connector / Context
    ↓
Register Servlet / Filter / Listener
    ↓
Start Tomcat and accept HTTP
    ↓
Publish readiness after app initialization
    ↓
Receive shutdown signal
    ↓
Stop accepting new traffic, drain, close resources
    ↓
Tomcat stop/destroy and JVM exit
~~~

Framework có thể tự làm phần lớn bước bootstrap. Nhưng **quyền sở hữu vẫn nằm trong quy trình phát hành ứng dụng**: thay dependency/runtime version là build mới; sửa connector config thường cũng đi qua app config/image và rollout.

Với embedded, deployment unit và server runtime thường cùng phiên bản phát hành, giúp giảm một loại cấu hình lệch giữa máy nhưng cũng có nghĩa **mỗi service phải theo dõi và vá phiên bản Tomcat của chính mình**.

## 7. Embedded Tomcat không đồng nghĩa Spring Boot

**Tomcat embedded là một tập thư viện/API**. Spring Boot chỉ là một trong những framework dùng Tomcat embedded để chạy web application.

Có ít nhất ba cách:

1. **Plain embedded API:** Java `main()` tạo `org.apache.catalina.startup.Tomcat`, đăng ký Servlet/Context, start và await.
2. **Framework-managed embedded:** Spring Boot hoặc framework tương tự tạo và cấu hình Tomcat bằng auto-configuration/customizer.
3. **Hybrid/custom runtime:** ứng dụng hoặc launcher khác đóng gói Tomcat theo cấu hình riêng; có thể tích hợp nhiều Context khi cần.

Phải phân biệt:

- `tomcat-embed-core` là thư viện của dự án Apache Tomcat.
- `spring-boot-starter-web` thường lựa chọn Tomcat embedded trong cấu hình Servlet-stack phổ biến, tùy dependency và phiên bản Boot.
- Spring Boot còn cung cấp auto-configuration, DI, config loading, lifecycle, actuator, metrics và nhiều tiện ích **không phải thuộc tính tự có của Tomcat embedded core**.

Không suy ra rằng “dùng embedded” đồng nghĩa “dùng Spring”, hay “đổi Tomcat sang Jetty/Undertow” không cần thay dependency/config khác.

## 8. Namespace và phiên bản API cần nhất quán

Bản Servlet API quyết định source code import:

| Runtime tiêu biểu | API Servlet | Source import |
|---|---|---|
| Tomcat 9 | Java EE Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.1 | Jakarta Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11 | Jakarta Servlet 6.1 | `jakarta.servlet.*` |

Các mức JDK tối thiểu phụ thuộc nhánh Tomcat; ví dụ Tomcat 10.1 hỗ trợ Java 11 trở lên, Tomcat 11 đòi Java 17 trở lên. Mã demo dưới đây dùng **Java 17 và Tomcat 10.1**, phù hợp về namespace. Khi triển khai phải xác nhận đúng phiên bản đang được tổ chức hỗ trợ và bản patch bảo mật.

**Không trộn `javax.servlet.HttpServlet` và `jakarta.servlet.HttpServlet` trong cùng app** rồi kỳ vọng Tomcat tự chuyển đổi. Việc di chuyển namespace có thể ảnh hưởng Servlet, Filter, Listener, WebSocket, JSP/taglibs và thư viện third-party.

Lưu ý riêng: các API Java SE như `javax.sql.DataSource` và `javax.naming.InitialContext` **vẫn thuộc namespace javax** trên Tomcat 10.1; không thay chúng thành `jakarta.sql` theo cảm tính.

## 9. Chuẩn bị một ứng dụng Tomcat nhúng thuần Java

Mục tiêu lab: build một ứng dụng Java tự khởi động Tomcat, đăng ký một Servlet tại `/hello`, thử port, dừng có kiểm soát và nhận diện thành phần server mà `main()` quản lý.

Cấu trúc dự kiến:

~~~text
embedded-tomcat-demo/
  pom.xml
  src/
    main/
      java/
        com/
          example/
            EmbeddedMain.java
~~~

Đây là **cấu trúc project minh họa bên trong bài học**, không phải yêu cầu tạo các file này trong workspace hiện tại.

Điều kiện chạy lab:

- JDK 17 và Maven tương thích.
- Một cổng HTTP trống, mặc định 8080.
- Quyền ghi thư mục temp/base directory.
- Maven tải được dependencies từ repository được cho phép.
- Không chạy trên production node.
- Chọn **Tomcat 10.1.x patch còn được duy trì và đã phê duyệt** trước khi dùng cho triển khai thực tế.

## 10. Maven dependency cho tomcat-embed-core

Ví dụ `pom.xml` tối giản để build một executable JAR bằng Maven Shade plugin:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedded-tomcat-demo</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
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
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.0</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals><goal>shade</goal></goals>
                        <configuration>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>com.example.EmbeddedMain</mainClass>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Chú ý về version:** `10.1.34` chỉ là một **bản phát hành cũ được dùng để minh họa khai báo dependency**, không phải khuyến nghị bảo mật cho thời điểm hiện tại. **Trước khi chạy hoặc đóng gói triển khai, thay bằng patch Tomcat 10.1.x còn được hỗ trợ và đã được tổ chức phê duyệt**; đặt cùng một version cho toàn bộ `tomcat-embed-*` modules. Thuộc tính `tomcat.version` trong ví dụ quản lý phiên bản dependency; phải cập nhật giá trị thuộc tính này khi nâng patch.

Một ứng dụng thực tế có nhiều thư viện khác, cần dependency management/BOM, SBOM, kiểm tra CVE và integration test. Không coi Shade plugin là cách duy nhất xây executable artifact: Spring Boot có cơ chế repackaging riêng; không kết hợp hai cơ chế đóng gói tùy tiện.

## 11. Java main tự khởi tạo Tomcat và Servlet

Tạo `src/main/java/com/example/EmbeddedMain.java`:

~~~java
package com.example;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.LifecycleException;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class EmbeddedMain {
    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(
            System.getProperty("http.port", "8080"));

        // Demo: tạo thư mục ghi được cho base và docBase.
        Path base = Files.createTempDirectory("embedded-base-");
        Path docBase = Files.createTempDirectory("embedded-web-");

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());
        tomcat.setPort(port);

        // Context rỗng là root của application này.
        Context context = tomcat.addContext(
            "", docBase.toAbsolutePath().toString());

        Tomcat.addServlet(
            context,
            "hello",
            new HttpServlet() {
                @Override
                protected void doGet(HttpServletRequest request,
                                     HttpServletResponse response)
                        throws IOException {
                    response.setContentType(
                        "text/plain;charset=UTF-8");
                    response.getWriter().println(
                        "Hello from embedded Tomcat");
                }
            });
        context.addServletMappingDecoded("/hello", "hello");

        // Bảo đảm HTTP Connector được tạo trước start.
        tomcat.getConnector();

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
                tomcat.destroy();
            } catch (LifecycleException e) {
                System.err.println(
                    "Error stopping embedded Tomcat: " + e);
            }
        }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println(
            "HTTP server started on port " + port);

        // Giữ main thread sống chờ server shutdown.
        tomcat.getServer().await();
    }

    private EmbeddedMain() { }
}
~~~

Đoạn mẫu chủ ý **không dùng web.xml, WAR hoặc Spring Boot**: app đăng ký Servlet bằng API lập trình. Nó phù hợp để hiểu quan hệ ghép nối; không cung cấp authentication, HTTPS, actuator, structured logging hay graceful drain hoàn chỉnh.

`Tomcat.addServlet(...)` thêm Servlet vào Context, còn `addServletMappingDecoded(...)` gắn URL path. `tomcat.getConnector()` khiến Connector được tạo; `tomcat.start()` khởi tạo lifecycle; `getServer().await()` giữ ứng dụng chạy theo cơ chế chờ của Tomcat; shutdown hook gọi `stop()` và `destroy()` khi JVM kết thúc có trật tự.

**Temp directories chỉ phục vụ bài lab**: nếu chạy lặp lại chúng có thể còn sót. Production cần cấu hình base/work/log/temp rõ ràng, permissions tối thiểu và cleanup/retention theo policy. Không chỉ dựa vào JVM shutdown hook cho mọi trường hợp, vì `SIGKILL` hoặc OOMKill không cho hook chạy.

## 12. Build và chạy bài lab

Từ thư mục demo khi Maven/JDK đã cài:

~~~bash
mvn -q -DskipTests package
java -Dhttp.port=8080 \
    -jar target/embedded-tomcat-demo-1.0.0.jar
~~~

Từ terminal khác:

~~~bash
curl --fail-with-body --show-error \
    "http://127.0.0.1:8080/hello"
~~~

Kết quả dự kiến:

~~~text
Hello from embedded Tomcat
~~~

Muốn chọn port khác:

~~~bash
java -Dhttp.port=9090 \
    -jar target/embedded-tomcat-demo-1.0.0.jar
~~~

Ở môi trường cần hỗ trợ phiên bản curl cũ không có `--fail-with-body`, có thể dùng `-i` hoặc `--fail`. Lệnh là ví dụ trong lab local; không mở Connector HTTP public chỉ để chứng minh embedded chạy được.

**Ghi nhớ:** file JAR chỉ chạy được khi có manifest Main-Class và dependencies được đóng gói đúng. `maven-shade-plugin` trong ví dụ tạo runnable artifact; nếu bỏ plugin, JAR thông thường không tự có mọi thư viện Tomcat.

## 13. So sánh “nhúng Servlet” và “deploy webapp”

Mã demo dùng `tomcat.addContext("", docBase)` và đăng ký Servlet trực tiếp. Nhưng Tomcat embedded cũng có thể sử dụng `addWebapp` để khởi tạo một web application theo cấu trúc WAR/exploded application:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("/var/tmp/tomcat-lab");
tomcat.setPort(8080);

Context context = tomcat.addWebapp(
    "/shop", "/opt/demo/shop-webapp");

tomcat.getConnector();
tomcat.start();
tomcat.getServer().await();
~~~

**Đây là đoạn minh họa**, đường `/opt/demo/shop-webapp` phải tồn tại và có cấu trúc webapp phù hợp. Khác `addContext`, `addWebapp` xử lý thêm logic web application deployment/configuration theo API Tomcat tương ứng; việc chạy JSP, annotation scanning, WebSocket và các thư viện cụ thể có thể cần dependency/config bổ sung.

| Cách | Phù hợp khi | Cần chú ý |
|---|---|---|
| `addContext` + `Tomcat.addServlet` | Ứng dụng nhỏ, demo, bootstrap kiểm soát thủ công | Phải tự đăng ký Servlet/Filter/resources cần thiết |
| `addWebapp` | Muốn khởi tạo webapp theo layout WAR/exploded | Cấu trúc `WEB-INF`, classloading, docBase, descriptors |
| Framework-managed embedded | Dịch vụ dùng DI/auto-configuration (ví dụ Spring Boot) | Phụ thuộc framework lifecycle và config properties |

**Không mặc định “embedded” nghĩa là “không thể chạy WAR”**: embedded có thể khởi động Context từ webapp; nhưng mục tiêu thường là tích hợp trực tiếp trong application artifact, thay vì vận hành một Tomcat installation độc lập.

## 14. Các module embedded Tomcat thường gặp

Tùy nhu cầu, Tomcat embedded có nhiều artifact:

| Module | Vai trò khái quát | Khi cần |
|---|---|---|
| `tomcat-embed-core` | Servlet container, HTTP Connector và các thành phần core | Hầu hết ứng dụng embedded |
| `tomcat-embed-jasper` | JSP compiler/runtime integration | Khi ứng dụng render JSP |
| `tomcat-embed-websocket` | WebSocket server support | Khi ứng dụng dùng Jakarta WebSocket |
| Các thư viện Jakarta/EL liên quan | Phụ thuộc theo tính năng/framework | Kiểm tra dependency tree và compatibility |

Danh sách artifact và các phụ thuộc cụ thể thay đổi theo nhánh/version Tomcat. Không ghép một module `10.1.x` với module `11.x` hoặc nạp hai Servlet API không tương thích.

Không thêm JSP/Jasper nếu ứng dụng chỉ tạo JSON API và không dùng JSP, trừ khi framework/dependency yêu cầu. Điều này giảm attack surface và dung lượng artifact không cần thiết, nhưng **không phải cam kết hiệu năng được cải thiện**.

## 15. Phân biệt executable JAR, WAR và server installation

Các cách đóng gói thường thấy:

~~~text
Standalone model:
  tomcat binary/runtime image
  + deployable shop.war
  + server configuration/environment

Embedded model:
  shop-service executable JAR (application + embedded server libs)
  + environment configuration/secrets
  + JVM runtime/container image
~~~

Với Spring Boot, executable JAR thường có cấu trúc đặc thù gồm lớp loader và các nested libraries, **không nhất thiết là cùng định dạng “flat shaded JAR”** của Maven Shade. Với ứng dụng non-Boot, có thể dùng shaded JAR hoặc packaging khác có launcher/classpath phù hợp.

WAR có thể được deploy lên Tomcat standalone; một số framework hỗ trợ cùng codebase build executable WAR chạy trực tiếp **hoặc** deploy bên ngoài nếu được cấu hình đúng. Điều này phụ thuộc framework, build plugins và scope dependency; không áp dụng máy móc.

Đừng coi “JAR” là bằng chứng chắc chắn app dùng Tomcat embedded: một JAR có thể chỉ là thư viện hoặc app CLI, còn một WAR có thể vẫn được một launcher nhúng dùng.

## 16. Classloader thay đổi khi chuyển mô hình

Standalone Tomcat thường có sự phân tách giữa:

- **Bootstrap/System/Common classloaders:** JVM và thư viện dùng chung của container.
- **Webapp classloader:** mã và dependencies thuộc từng Context/WAR theo chính sách classloading Tomcat.
- **Các classloader bổ sung** do framework hoặc ứng dụng tạo.

Với embedded JAR, server code và application code có thể cùng nằm trong dependency graph/classloader của launcher, trong khi Context vẫn có cơ chế webapp classloader tùy cách tạo. Cách tải resource/JSP/classpath có thể khác ứng dụng WAR cũ.

Rủi ro khi migrate:

- Code dùng `getRealPath()` giả định có filesystem cố định.
- Resource trong `WEB-INF/classes` không còn được tìm theo cùng layout.
- JSP compiler không thấy đường web resources hoặc thiếu Jasper.
- JDBC driver/library được đặt trong `CATALINA_HOME/lib` trước đây không còn trên classpath.
- Thread context classloader không phù hợp khi chạy asynchronous tasks.
- ServiceLoader/annotation scanning cần kiểm tra với nested JAR packaging.
- Nhiều version trùng nhau của Servlet API hoặc logging libraries.

**Không copy toàn bộ `lib/` của standalone vào embedded JAR**. Hãy khai báo dependency rõ ràng, loại bỏ xung đột và chạy integration tests dựa trên artifact thực tế.
## 17. Nơi quản lý cấu hình thay đổi như thế nào?

Ở standalone, cấu hình server thường đặt trong `CATALINA_BASE`. Với embedded, cùng quyết định có thể được biểu diễn bằng **Java API, framework properties, environment variables và externalized configuration**.

| Quyết định | Standalone Tomcat | Embedded Tomcat |
|---|---|---|
| HTTP port | `server.xml` Connector | `tomcat.setPort(...)` hoặc framework property |
| Worker threads | Connector/Executor trong `server.xml` | Java API/Executor hoặc properties |
| HTTPS/TLS | SSLHostConfig/Certificate hoặc proxy | Programmatic TLS/framework hoặc proxy |
| Context path | WAR name, Context descriptor | `addContext`, `addWebapp` hoặc framework config |
| Servlet/Filter | `web.xml`, annotation, registration | Programmatic registration hoặc framework |
| JNDI Resource | Context/GlobalNamingResources/ResourceLink | Tự cấu hình resource hoặc dùng framework DataSource |
| Logging | JULI `logging.properties`, AccessLogValve | App/framework logging, Tomcat access log setup |
| Session Manager | Context/Cluster configuration | Embedded manager config hoặc session store integration |
| JVM heap/GC | setenv.sh/service wrapper | `java -Xmx... -jar`, runtime/image flags |
| Security patches | Nâng Tomcat installation | Nâng dependency, rebuild và redeploy app |

Điểm thường gây lỗi khi migrate: **sửa `server.xml` cũ nhưng executable JAR không hề đọc file ấy**. Một launcher tạo Tomcat hoàn toàn bằng Java sẽ không tự sử dụng `/opt/tomcat/conf/server.xml`.

Tương tự, application properties có thể bị environment/profile overrides; cần kiểm chứng cấu hình **đã áp dụng thực tế**, không chỉ đọc một file.

## 18. Spring Boot tích hợp Tomcat embedded

Trong ứng dụng Spring Boot chạy **Servlet web stack**, framework tạo web server factory, cấu hình Tomcat/Connector/Context và quản lý startup cùng application context:

~~~text
java -jar shop-service.jar
    |
    v
SpringApplication.run(...)
    |
    +-- Configuration / dependency injection
    +-- TomcatServletWebServerFactory
    |       +-- Connector / Context
    |       +-- Servlet / Filter / Listener
    +-- Health / metrics / lifecycle
    |
    v
Application ready
~~~

Ví dụ `application.properties` với các phiên bản Spring Boot hỗ trợ:

~~~properties
server.port=8080
server.servlet.context-path=/shop
server.tomcat.threads.max=200
server.tomcat.threads.min-spare=20
server.tomcat.max-connections=8192
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
management.endpoint.health.probes.enabled=true
~~~

Các số chỉ minh họa, không phải sizing mặc định cho production. Property names/defaults có thể thay đổi theo Spring Boot version, đặc biệt nếu app tùy biến server factory hoặc dùng server khác. Luôn đối chiếu tài liệu version đã khóa trong build.

Lưu ý: `server.tomcat.threads.max` là **Spring Boot configuration**, không phải cú pháp `server.xml`. Spring Boot cung cấp DI, auto-config, metrics/actuator và nhiều khả năng khác **không có sẵn chỉ bằng việc thêm `tomcat-embed-core`**.

## 19. Tùy biến Connector bằng framework extension

Framework có hook/customizer nếu cần cấu hình sâu hơn properties. Ví dụ trong Spring Boot Servlet stack:

~~~java
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TomcatServerConfiguration {
    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tomcatCustomizer() {
        return factory -> factory.addConnectorCustomizers(
            connector -> connector.setProperty(
                "maxParameterCount", "1000")
        );
    }
}
~~~

Đoạn mã minh họa **điểm mở rộng**. Không mặc định mọi field trong `server.xml` có thể được truyền qua `setProperty`. Có thuộc tính thuộc ProtocolHandler, Context, Valve hoặc Executor và API có thể thay đổi giữa versions.

Khi có cả properties, environment overrides và customizers:

1. Xác định thứ tự ưu tiên của cấu hình framework.
2. Kiểm tra final Connector/Context settings bằng integration tests hoặc metrics/JMX.
3. Đặt ownership rõ cho mỗi customizer.
4. Tránh nhiều thư viện cùng điều chỉnh một field.
5. Kiểm thử sau khi nâng Spring Boot/Tomcat.

Embedded **không tự tạo mọi Realm, JNDI, security Valve hoặc clustering config** của standalone instance đã dùng trước đây.

## 20. JVM options vẫn được quản lý ngoài Servlet API

Embedded không có nghĩa bỏ JVM tuning hoặc OS-level service management. Ví dụ:

~~~bash
java \
  -Xms512m \
  -Xmx2g \
  -XX:+ExitOnOutOfMemoryError \
  -Dhttp.port=8080 \
  -jar shop-service.jar
~~~

Con số này chỉ để học cấu trúc JVM flags. Cần xem chính sách OOM, restart và crash evidence khi bật `ExitOnOutOfMemoryError`.

Standalone có thể lấy JVM options từ `setenv.sh` hoặc service wrapper; embedded thường lấy từ container/image entrypoint, launcher command, systemd unit hoặc environment. Những yếu tố chung:

- Heap chỉ là một phần của RSS/native memory.
- CPU quota quyết định số CPU thực tế khả dụng.
- GC pause ảnh hưởng latency.
- Thread stacks, metaspace, code cache và direct buffers vẫn cần ngân sách.
- JFR/`jcmd` hữu ích khi điều tra cả hai mô hình.

Không chỉnh `-Xmx` của một Tomcat service cũ nếu app hiện được chạy bằng một JVM command độc lập.

## 21. JNDI DataSource và application-managed pool

Trong standalone, ứng dụng có thể lookup `java:comp/env/jdbc/OrdersDB` vì Tomcat Context khai báo Resource:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="EXAMPLE_ONLY"
        maxTotal="30"
        maxWaitMillis="3000" />
</Context>
~~~

**Dùng embedded không tự khiến JNDI Resource trên xuất hiện**. Nếu launcher chỉ tạo `addContext()` và `addServlet()`, chưa có resource thì lookup thất bại.

Hai hướng lựa chọn:

- **Giữ JNDI:** cấu hình naming/Context Resource trong embedded runtime hoặc framework tích hợp tương ứng và kiểm tra lookup/lifecycle.
- **Application-managed DataSource:** framework tạo JDBC pool, ví dụ HikariCP, từ application configuration rồi inject vào service/DAO.

Không vô tình tạo **hai pool** trỏ cùng database. Kiểm tra pool nào được code dùng, số kết nối toàn cluster và cách đóng pool khi app stop.

`javax.sql.DataSource` và `javax.naming.InitialContext` là Java SE APIs vẫn mang namespace `javax` trong Tomcat 10.1, dù Servlet dùng `jakarta`.

## 22. HTTPS/TLS và reverse proxy

Ở standalone có thể cấu hình TLS ở Connector `server.xml`. Embedded dùng Java/framework TLS settings hoặc đặt proxy/ingress terminate TLS.

~~~text
Browser -- HTTPS --> Reverse proxy / ingress
                          |
                          | HTTP hoặc HTTPS backend
                          v
                    Embedded Tomcat
                          |
                          v
                     Servlet API
~~~

Cần kiểm tra:

- Certificate/keystore rotation đúng tầng TLS termination.
- Backend không truy cập trực tiếp ngoài network policy.
- `Host`, scheme, port gốc được ứng dụng nhận đúng để sinh redirects.
- `Forwarded`/`X-Forwarded-*` chỉ được tin từ proxy đáng tin cậy.
- Session cookie Secure, HttpOnly và SameSite phù hợp.
- HSTS, TLS versions, cipher policies và certificate validation.
- Nếu proxy→app qua mạng không tin cậy, bảo vệ hop đó bằng TLS/mTLS theo threat model.
- Không cho client tự đặt trusted identity/forwarded headers để bypass authentication.

Spring Boot có thể hỗ trợ `server.forward-headers-strategy` và Tomcat `RemoteIpValve` tùy version. **Không bật tin cậy arbitrary forwarded headers từ Internet** chỉ để giải quyết lỗi redirects.

## 23. Logging và monitoring: nhu cầu giống, owner khác

Cả hai mô hình đều cần:

- Startup/stop logs và access log.
- Structured application logging/correlation IDs.
- GC/JVM logs/JFR khi chẩn đoán.
- Metrics cho Connector/Executor, HttpSession, JDBC pool.
- Log rotation/retention và bảo vệ secrets.

Standalone thường dùng JULI config và `AccessLogValve` ở server configuration. Embedded có thể dùng logging framework của app, stdout/stderr collector và settings của framework.

Ví dụ Spring Boot:

~~~properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.pattern=%h %l %u %t "%r" %s %b
~~~

Pattern mang tính minh họa. Production cần tránh log token, session ID, Authorization headers và raw query chứa dữ liệu nhạy cảm; cân nhắc thêm request duration và correlation ID.

Một executable JAR có thể không tạo `catalina.out` như script standalone, vì logs được gửi tới stdout, journal của systemd hoặc container collector. Không chẩn đoán “Tomcat không log” chỉ vì tìm sai nơi.

## 24. Process alive không bằng application ready

Với embedded cũng cần phân biệt:

- **Process:** JVM còn chạy.
- **Liveness:** instance còn có thể tiến triển hay cần restart?
- **Readiness:** app có đủ điều kiện nhận traffic mới?
- **Dependency health:** DB/queue/identity service phục vụ được?
- **Business SLI:** user request success/latency có đạt mục tiêu?

Ví dụ:

~~~text
Process               RUNNING
Embedded Connector    LISTEN :8080
GET /health/live      200
GET /health/ready     503
DB primary            unavailable
~~~

Liveness 200 và readiness 503 có thể **đồng thời đúng**. Đừng restart vô hạn mọi embedded Tomcat khi sự cố chung nằm ở database.

Với plain embedded, developer phải tự đăng ký health Servlet/metric exporter hoặc tích hợp thư viện. Spring Boot Actuator có thể hỗ trợ nếu được đưa vào dependency/config, nhưng endpoint exposure, security và health indicators cần kiểm tra theo version.

## 25. Graceful shutdown và lifecycle ownership

Ở standalone, service manager khởi động/dừng Tomcat bootstrap. Trong embedded, application/framework quản lý Tomcat lifecycle và những resource thuộc ứng dụng.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A as Application
    participant LB as Load balancer
    participant T as Embedded Tomcat
    participant D as DataSource / jobs

    O->>A: Shutdown signal
    A->>A: Mark NOT_READY
    LB->>A: Readiness probe
    A-->>LB: 503
    LB->>LB: Stop routing new requests
    O->>A: Grace period
    A->>T: Stop serving / drain according to policy
    A->>D: Close pools and schedulers
    A->>T: stop / destroy
    A-->>O: Exit
~~~

Sơ đồ mô tả **mục tiêu** chứ không cam kết thứ tự cụ thể của mọi framework. Một JVM shutdown hook không tự bảo đảm việc drain WebSocket, long-polling, requests đang chạy hay sticky sessions.

Yêu cầu quan trọng:

1. Đặt readiness false trước khi dừng.
2. Cho load balancer thời gian loại node.
3. Có deadline hợp lý cho inflight requests.
4. Dừng scheduler, executors, consumer loops và đóng DataSource.
5. Xử lý SIGTERM, grace period và trường hợp SIGKILL/OOMKill không chạy hook.
6. Không đóng connection pool trước khi các tác vụ đang dùng nó hoàn tất nếu có thể tránh.
7. Quan sát liveness, readiness, active requests và error rate lúc rollout.

Restart **một executable JAR** thường dừng cả app và embedded Tomcat. Restart **standalone instance** có thể ảnh hưởng nhiều WAR đang dùng chung JVM.

## 26. HttpSession, sticky routing và replication

Embedded vẫn dùng `HttpSession` của Tomcat. Nếu có nhiều replicas, các phiên cục bộ mặc định nằm trong từng process:

~~~text
             Load balancer
              /        \
             v          v
       shop-service-A  shop-service-B
       Embedded Tomcat Embedded Tomcat
       Local session   Local session
~~~

Lựa chọn:

- Sticky sessions/affinity ở load balancer.
- Tomcat cluster manager/Tribes replication nếu chủ động cấu hình đúng.
- External session store qua framework/library tương thích.
- Stateless authentication và durable business state.

**Embedded không tự bật DeltaManager/BackupManager.** Một số framework có session-store integration, nhưng cần xác minh TTL, logout, serialization, failover và tải trên store. Replication cũng không chuyển WebSocket đang mở, JDBC transactions hoặc request đang thực thi giữa hai JVM.

## 27. Worker threads và downstream capacity

Các nguyên tắc performance không thay đổi:

- `maxThreads` điều phối worker count khi không dùng shared Executor.
- `maxConnections` không bằng số concurrent servlet requests.
- NIO keep-alive socket không giữ worker liên tục khi idle.
- JDBC pool và outbound HTTP pool có giới hạn riêng.
- Async Servlet/virtual threads không làm database capacity vô hạn.
- CPU-bound không tự nhanh hơn nhờ nhiều workers.
- Blocking I/O cần xem wait time và downstream headroom.
- `acceptCount` không phải queue nghiệp vụ vô hạn.

Một executable JAR không tự tối ưu thông số. Nếu có 10 replicas và mỗi replica dùng JDBC pool 30 connections, database có thể thấy **300 connections tối đa** trước khi cộng các ứng dụng khác và rolling surge. Phải tính toàn cluster.

## 28. Filesystem, static assets, JSP và uploads

Standalone WAR thường được expand dưới `webapps`. Embedded executable JAR có thể đặt nội dung trong nested libraries hoặc classpath resources.

Cần kiểm tra:

- `ServletContext.getRealPath()` có thể `null` hoặc không đại diện một path writable.
- Không ghi upload hay business state vào JAR hoặc application resources.
- Static assets phải được serve từ classpath hoặc storage được cấu hình phù hợp.
- JSP cần Jasper/compiler và web resource/classloader integration.
- Temporary directories và multipart upload phải có path writable, permissions tối thiểu.
- Container read-only filesystem cần mount đúng vùng ghi cache/temp/log.
- Dữ liệu bên trong container có thể mất khi restart nếu không dùng durable volume/store.

**Đổi WAR thành executable JAR không bảo đảm mọi JSP/taglib/WebSocket/static resource hoạt động y hệt.** Regression test asset resolution và context path.

## 29. Runtime layout trong container images

~~~text
Standalone image:
  /usr/local/tomcat/...
  /usr/local/tomcat/webapps/shop.war
  CMD catalina.sh run

Embedded image:
  /opt/app/shop-service.jar
  ENTRYPOINT java -jar /opt/app/shop-service.jar
~~~

Đây là sơ đồ file, không phải Dockerfile production. Cả hai cần JVM được vá, non-root OS user, CPU/memory limits, health probes, secret injection, TLS/network policy, logging, SBOM, signal handling và graceful termination.

Embedded thuận tiện khi app/runtime cùng một versioned artifact/image; standalone thuận tiện khi nhóm platform vận hành một Tomcat installation chung và quy trình WAR riêng.

## 30. Một hay nhiều web applications trong cùng JVM?

Standalone có thể deploy nhiều Context:

~~~text
Tomcat process
  /shop
  /admin
  /report
~~~

Các app có thể dùng chung JVM heap, GC, Connector, Executor và failure domain. Một app leak hoặc gây nghẽn có thể ảnh hưởng các Context khác.

Embedded thường chọn **một service/một JVM**:

~~~text
shop-service.jar   -> Tomcat + /shop
admin-service.jar  -> Tomcat + /admin
report-service.jar -> Tomcat + /report
~~~

Ưu điểm: scale/release riêng và isolation cấp process. Trade-off: tổng số JVM lớn hơn, dùng thêm bộ nhớ, cần service discovery/observability/patching riêng.

**Embedded không bị giới hạn kỹ thuật ở một Context**; API có thể tạo nhiều Context. Chọn số ứng dụng/JVM là quyết định kiến trúc, không phải tính năng cứng của distribution.

## 31. Ownership cập nhật bảo mật

| Công việc | Standalone | Embedded |
|---|---|---|
| Vá Tomcat CVE | Nâng server binary/instance image | Nâng dependency, build/redeploy artifact |
| Servlet API compatibility | Platform phối hợp WAR teams | App team kiểm thử dependency/app |
| Vá JDK/runtime | Ops/Platform | App/Platform quản lý image/launcher |
| TLS certificate/keystore | Tomcat/proxy owner | App/proxy owner |
| Access logs/security headers | Server pipeline + app | Framework config + proxy |
| Network isolation | Firewall/host | Container/Service network policy |
| SBOM/CVE inventory | Runtime installation + WAR | Application dependency graph + image |
| Rollback | WAR và/hoặc server installation | App image/artifact tag |

**Embedded Tomcat không được vá chỉ vì host có một Tomcat standalone mới hơn**. Thư viện `tomcat-embed-*` nằm trong artifact phải được nâng qua pipeline riêng.

Ngược lại, nâng standalone Tomcat không tự vá library do WAR đóng gói. Cần inventory và trách nhiệm rõ ràng cho từng nơi Tomcat được sử dụng.

## 32. Tránh dependency/API version mismatch

Một build có thể sai khi trộn:

~~~text
Application code:           Jakarta Servlet API 6.x
tomcat-embed-core:          10.1.x
tomcat-embed-jasper:        11.x
legacy framework:           javax.servlet.* dependent
~~~

Triệu chứng: `ClassCastException`, `NoSuchMethodError`, `NoClassDefFoundError`, JSP startup failure, filter/servlet không đăng ký đúng.

Cần:

1. Dùng dependency management/BOM do framework khuyến nghị.
2. Giữ `tomcat-embed-*` cùng nhánh và patch tương thích.
3. Kiểm tra dependency tree và runtime classpath.
4. Không coi `javax.servlet` và `jakarta.servlet` hoán đổi được.
5. Kiểm thử JSP, WebSocket, session/authentication sau nâng cấp.
6. Không override version do framework quản lý nếu chưa xác minh support.
7. Theo dõi security advisories/CVE và lập SBOM.

Không loại bỏ dependency trùng lặp bằng exclusion mù quáng khi chưa xác định classloader/runtime đang nạp class nào.
## 33. Embedded có nhanh hơn standalone không?

Không có kết luận mặc định. Cùng phiên bản Tomcat/JDK, cùng Connector, cùng Servlet code và cùng cấu hình tài nguyên, hai mô hình có thể có hiệu năng gần tương đương. Chênh lệch thực tế thường đến từ:

- Framework auto-configuration, Filter chain và middleware.
- Số Context trong cùng JVM và tải từ ứng dụng khác.
- Thread pool/Executor, JDBC pool và outbound HTTP pool.
- CPU/memory quota của VM/container.
- GC, JIT warm-up, classloading và cấu hình JVM.
- Session state, JSP compilation hoặc resource resolution.
- Reverse proxy, TLS termination và network topology.
- Cách đóng gói dependencies, classpath scanning, startup initialization.

Embedded có thể giảm các thao tác deploy WAR thủ công và giúp version runtime/app thống nhất hơn; điều đó **không đồng nghĩa mọi request nhanh hơn hoặc dùng ít RAM hơn**. Một standalone instance host nhiều WAR đôi khi dùng tổng resources ít hơn so với ba JVM riêng nhưng tạo failure domain chung.

### Một benchmark hợp lệ phải kiểm soát biến

Khi so sánh:

1. Cùng Tomcat/JDK patch, cùng hardware/CPU quota.
2. Cùng phiên bản application business code.
3. Cùng thread/connection limits và JVM options.
4. Cùng số instance, DB pool và downstream conditions.
5. Cùng HTTP/TLS proxy path.
6. Warm up JVM/JIT và connection pools.
7. Đo RPS, p50/p95/p99, 5xx, CPU, heap/GC và startup time.
8. Lặp nhiều lượt và ghi kết quả theo workload.
9. Tách ảnh hưởng của Spring Boot/framework khỏi ảnh hưởng của Tomcat packaging.

Không kết luận từ “chạy local thấy embedded start nhanh hơn” rằng toàn bộ production sẽ có throughput cao hơn.

## 34. Khi nào chọn standalone và khi nào chọn embedded?

| Bối cảnh | Thường nghiêng về | Lý do và điều kiện |
|---|---|---|
| Nhiều WAR legacy đang cùng chạy ổn định | Standalone | Có sẵn quản trị Catalina, JNDI/Realm, WAR deployment |
| Một microservice Java Servlet được build thành image riêng | Embedded | Một artifact/version rõ, autoscaling và rollout theo service |
| Team đã chuẩn hóa Spring Boot deployment | Embedded theo framework | Framework quản lý startup/config/metrics; cần theo dõi patches |
| Cần cấu hình server trung tâm do platform team kiểm soát | Standalone hoặc platform-managed image | Phân chia owner rõ; kiểm soát tác động chung |
| Muốn release từng ứng dụng không làm app khác restart | Embedded hoặc standalone nhiều instance | Isolation thường tốt khi mỗi app/JVM |
| Có JSP/taglib/JNDI/Realm/classloader assumptions cũ | Cần thử nghiệm trước khi chọn | Không nên migrate chỉ vì xu hướng |
| K8s/autoscaling với mỗi app image riêng | Embedded thường thuận tiện | Nhưng vẫn cần health probes, session strategy, resource budgets |
| Yêu cầu patch Tomcat xuyên toàn bộ nhiều app | Tùy ownership | Central patching có lợi thế vận hành; embedded cần pipeline tự động |
| Một process cần tạo nhiều Context tùy runtime | Cả hai đều có thể | Quản lý application lifecycle phải được thiết kế rõ |

**Câu hỏi đúng không phải “embedded hiện đại hơn?”**, mà là “mô hình nào phù hợp trách nhiệm đội ngũ, luồng phát hành, dependency graph, isolation, bảo mật và SLO của hệ thống?”

## 35. Chuyển từ WAR standalone sang embedded: checklist kỹ thuật

Giả sử ban đầu có:

~~~text
Standalone Tomcat 10.1
  /conf/server.xml
  /conf/Catalina/localhost/shop.xml
  /lib/postgresql-driver.jar
  /webapps/shop.war
  /logs/
  external LB
~~~

Khi chuyển sang app tự khởi động embedded, hãy làm theo từng bước:

1. **Kiểm kê runtime hiện tại:** Tomcat/JDK version, Connector/Executor, TLS, Context path, Host, redirects, Valves, Realm, session manager và deployed WARs.
2. **Kiểm kê dependencies của WAR:** Servlet/Jakarta API, JSP/EL, WebSocket, JDBC drivers, logging, security libraries và libraries chỉ có trong `CATALINA_HOME/lib`.
3. **Chọn mô hình bootstrap:** plain embedded API hay framework-managed (ví dụ Spring Boot), xác định ai gọi start/stop và ai tạo Context.
4. **Khóa versions:** chọn một nhánh Tomcat/JDK tương thích và patch được phê duyệt; dùng BOM/dependency management.
5. **Chuyển cấu hình Connector:** port, threads, max connections, timeouts, proxy metadata, TLS strategy và AccessLogValve.
6. **Chuyển cấu hình Context:** path, resources, encoding, session timeout, cookies, MIME/static assets, Filter/Servlet/Listener registration.
7. **Thiết kế lại DataSource/JNDI:** quyết định giữ JNDI hay dùng app-managed pool, không tạo hai pool vô tình.
8. **Kiểm tra classloader và tài nguyên:** JSP, TLD, `WEB-INF`, static files, multipart uploads, `getRealPath()`, ServiceLoader.
9. **Xác nhận bảo mật:** authentication, authorization, CSRF, Secure/HttpOnly cookies, trusted proxy headers và security response headers.
10. **Thiết kế session strategy:** sticky, replication/external store hoặc stateless; kiểm thử logout/failover.
11. **Định nghĩa health và shutdown:** readiness, liveness, startup grace, SIGTERM drain, close pools/threads.
12. **Đóng gói artifacts:** executable JAR/image với Java runtime, non-root user, SBOM và vulnerability scanning.
13. **Tạo integration tests:** endpoint/status/TLS/cookies, failover, JSP/WebSocket, startup/shutdown, health.
14. **Canary rollout:** dùng node mới với traffic nhỏ, đo p95/p99, errors, heap/GC, JDBC pool, logs.
15. **Rollback được:** giữ artifact/image cũ, xác minh tương thích session/database schema, không chỉ thay binary.
16. **Cập nhật runbook:** nơi đặt config, cách start/restart, logs/metrics/JFR, owners và quy trình vá Tomcat.

**Không bỏ qua các cấu hình ẩn** như global JDBC Resource, custom Realm, AccessLogValve, classloader library hoặc JvmRoute: chúng có thể là những phần quan trọng giúp WAR cũ hoạt động mà executable JAR chưa mang theo.

## 36. Chuyển theo chiều ngược: embedded app sang WAR standalone

Một ứng dụng framework-managed embedded có thể được chuyển để deploy dưới một Tomcat external **nếu framework hỗ trợ và ứng dụng được cấu hình thích hợp**:

- Chọn WAR packaging thay vì JAR.
- Cấu hình Servlet initializer/bootstrapping theo framework.
- Đánh dấu embedded Tomcat dependency theo scope phù hợp, tránh đóng gói trùng server classes.
- Đảm bảo Servlet/Jakarta API version khớp container ngoài.
- Chuyển các setting của embedded Connector sang server-side config hoặc giữ những setting thuộc application Context.
- Loại bỏ giả định rằng app tự mở port hoặc sở hữu lifecycle toàn JVM.
- Kiểm thử Context path, security filters, logging, external DataSource và graceful deploy.
- Theo dõi các tính năng chỉ có trong framework executable launcher có thể cần cấu hình khác khi deploy WAR.

Ví dụ dự án Spring Boot có thể có một đường cấu hình WAR riêng được framework hỗ trợ; **không chỉ đổi phần mở rộng file `.jar` thành `.war`**. Phải kiểm chứng packaging/launcher, dependencies và bootstrap của version framework đang dùng.

## 37. Bài thực hành: đối chiếu hai cách chạy cùng API

**Mục tiêu:** hiểu ở đâu đặt trách nhiệm quản lý Tomcat, không phải so tài benchmark.

### Phần A — standalone

Trong một Tomcat lab do bạn được phép vận hành:

1. Tạo một WAR nhỏ có Servlet `GET /hello`.
2. Deploy qua `webapps` hoặc cơ chế deploy được nhóm cho phép.
3. Kiểm tra Context path của WAR (ví dụ `/demo/hello`).
4. Xem Connector port và thread settings từ cấu hình Tomcat.
5. Quan sát startup/stop logs, AccessLogValve và nơi quản lý JVM flags.
6. Dừng Tomcat server và kiểm tra endpoint không còn đáp ứng.

### Phần B — embedded

1. Dùng cấu trúc Maven và `EmbeddedMain` ở phần trước.
2. Chọn patch Tomcat 10.1.x được phê duyệt trong `pom.xml`.
3. Build executable JAR với dependencies.
4. Chạy `java -Dhttp.port=8080 -jar ...`.
5. Gọi `GET /hello`, kiểm tra status/body.
6. Thử đổi `-Dhttp.port=9090` để quan sát cấu hình được lấy từ launcher.
7. Dừng process có trật tự và quan sát shutdown hook/log.
8. Thử gọi lại endpoint để xác nhận Connector đã stop.

### Phần C — đối chiếu

| Quan sát | Standalone | Embedded |
|---|---|---|
| Ai mở JVM? | Tomcat service/bootstrap | Application launcher |
| Ai mở Connector? | `server.xml`/Catalina bootstrap | `main()`/framework |
| App được nạp từ đâu? | WAR/Context deployment | Code/dependency artifact |
| Nơi đổi port? | Server config | Java/property/launcher |
| Nơi nâng Tomcat patch? | Server installation | Build dependencies |
| Khi stop? | Có thể dừng nhiều Context | Dừng application + container |
| App request path? | Có Context path WAR | Theo Context do code/config tạo |

Bài lab **không được tạo hay sửa cấu hình server production**. Dùng máy lab/staging với dữ liệu giả, không mở cổng Internet hoặc chia sẻ session tokens.

## 38. Tích hợp test cho embedded Tomcat

Một ứng dụng tự ghép server nên có integration tests ở mức HTTP thật, không chỉ unit tests gọi Servlet trực tiếp.

Một chiến lược:

1. Bootstrap embedded Tomcat trên một port test không xung đột (có thể dùng port 0 và đọc local port sau khi start).
2. Tạo base/docBase tạm trong thư mục test.
3. Gắn Servlet/Filter/Listener như ứng dụng thực.
4. Khởi động server trước test.
5. Gửi HTTP requests bằng client test tới `127.0.0.1:<actual-port>`.
6. Assert status, content type, body, cookies, redirects và lỗi.
7. Test concurrent requests và session isolation nếu ứng dụng dùng state.
8. Tắt Tomcat và release thread/pool/socket trong `finally` hoặc test lifecycle cleanup.
9. Đảm bảo test không để lộ JVM thread hay port sang bộ test tiếp theo.
10. Kiểm tra behavior qua reverse proxy hoặc integration environment riêng cho TLS/forwarded headers.

Ví dụ Java API để lấy port đã bind sau khi start:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(0); // Cho OS chọn cổng trống.
tomcat.getConnector();

tomcat.start();
int actualPort = tomcat.getConnector().getLocalPort();
System.out.println("Test HTTP port: " + actualPort);

// Gửi HTTP request từ client test tới 127.0.0.1:actualPort.
// Cuối cùng gọi tomcat.stop() rồi tomcat.destroy().
~~~

Đây là excerpt, cần Context/Servlet setup trước start như code demo. Các phiên bản/config khác nhau có thể cần điều chỉnh cách nhận port, nhưng mục tiêu là **không hard-code 8080 cho nhiều test chạy song song**.

Nếu dùng framework Boot, integration test có thể sử dụng cơ chế random port của framework thay vì tự tạo Tomcat lần thứ hai.

## 39. Troubleshooting khi chuyển sang embedded

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| `java -jar` báo thiếu Main-Class | Artifact không có executable manifest/launcher | Maven Shade/Boot packaging |
| `NoClassDefFoundError: jakarta.servlet...` | Sai Servlet API/version/classpath | Dependency tree, Tomcat branch |
| Lỗi `javax.servlet...` | Thư viện legacy chưa migrate | Jakarta compatibility |
| Port 8080 đã dùng | App không đổi port hoặc có JVM khác | Connector bind, process ownership |
| Bản JAR trả 404 | Sai Context path/Servlet mapping | `addContext`, mappings, Host |
| JSP không render | Thiếu Jasper hoặc resource mapping | `tomcat-embed-jasper`, webapp layout |
| Static assets 404 | Tài nguyên nằm sai vị trí trong executable JAR | Classpath/nested JAR/resource handler |
| JNDI `NameNotFoundException` | Context Resource không được tạo | JNDI naming setup, DataSource bean |
| Không thấy AccessLogValve logs | Logging config không được load | Framework access log, stdout path |
| TLS redirect thành HTTP | Proxy metadata scheme/secure sai | Host/Forwarded/RemoteIpValve trust |
| Login mất sau restart | HttpSession local trong process | Session store, sticky policy |
| Shutdown giữ JVM không thoát | Scheduler/threads không cleanup | Thread dump, executor shutdown |
| PID active nhưng health 503 | Dependency/bootstrap chưa ready | Readiness indicators, JDBC/DB |
| Cấu hình trong `server.xml` không tác dụng | Embedded launcher không đọc file ấy | Java/framework effective config |
| App nâng Tomcat nhưng CVE scan vẫn báo | Dependency khác kéo version cũ | BOM, transitive deps/SBOM |
| CPU/heap tăng sau migrate | Framework/packaging/config khác | Profiling, GC, workload parity |
| Container crash khi write temp | Read-only filesystem hoặc permission | CATALINA_BASE/temp/work mounts |
| Tests chạy song song bị lỗi port | Hard-code port chung | Port 0/random port, cleanup |

Đừng chữa lỗi khởi động bằng cách xóa toàn bộ dependencies hoặc tắt bảo mật. Bắt đầu từ effective classpath, Tomcat version, bootstrap logs và đúng owner của từng thành phần.

## 40. Checklist chọn và vận hành mô hình

- [ ] Đã xác định rõ application dùng **standalone Tomcat hay embedded Tomcat** và ai chịu trách nhiệm.
- [ ] Hiểu cả hai cùng dùng Catalina, Connector, Servlet API và JVM.
- [ ] Biết ai tạo Context, Connector, Filter/Servlet và ai gọi start/stop.
- [ ] Artifact được phân biệt: WAR deployable, executable JAR, executable WAR hoặc image.
- [ ] Tomcat/Jakarta Servlet API/JDK và framework versions tương thích.
- [ ] Đã kiểm tra dependency graph, BOM, classloader và nested JAR behavior.
- [ ] Không giả định server.xml/CATALINA_BASE cũ tự được embedded launcher đọc.
- [ ] Có cấu hình port, threads, timeouts, proxy/TLS và application Context path.
- [ ] JNDI/Realm/Valves được tích hợp lại hoặc thay thế có kiểm thử nếu app cũ phụ thuộc.
- [ ] Database pool không bị tạo trùng hoặc mở quá số connection budget.
- [ ] Session strategy rõ ràng: sticky, replication, external store hoặc stateless.
- [ ] Session cookie/auth/CSRF/security headers được bảo vệ.
- [ ] Có access logs, metrics, JMX/JFR access policy, GC logs khi cần.
- [ ] Health probes tách liveness/readiness và gắn đúng application path.
- [ ] Graceful stop/drain, close JDBC pools/schedulers, SIGTERM timeout được kiểm thử.
- [ ] Embedded app không ghi dữ liệu bền vững vào JAR hoặc temp volume dễ mất.
- [ ] JSP/static files/WebSocket/multipart upload đã có regression tests nếu sử dụng.
- [ ] Build reproducible, artifact provenance, SBOM và vulnerability scanning có owner.
- [ ] Quy trình nâng Tomcat patch embedded có build/redeploy riêng, không dựa bản server ngoài.
- [ ] Container/JVM memory, CPU quota, thread limits và downstream capacity đã được đo.
- [ ] Có integration tests HTTP thật, startup/shutdown và random-port isolation.
- [ ] Có canary, rollback và chính sách session/schema compatibility trong rolling deploy.
- [ ] Mô hình được chọn theo SLO, nhóm sở hữu vận hành và yêu cầu isolation, không theo trào lưu.

**Kết luận:** Tomcat nhúng và Tomcat độc lập **không phải hai servlet container hoàn toàn khác nhau**, mà là hai cách **ghép nối và sở hữu cùng nền tảng Tomcat**. Standalone đặt bootstrap, runtime và nhiều cấu hình ở lớp server riêng để WAR được đưa vào; embedded đưa Tomcat thành dependency và để ứng dụng/framework quản lý Connector, Context, lifecycle cùng bản phát hành. Lựa chọn phù hợp phụ thuộc nhu cầu cô lập service, khả năng tự động hóa phát hành, classloader/dependency compatibility và ai chịu trách nhiệm cập nhật bảo mật, cấu hình và vận hành. Dù chọn cách nào, chất lượng production vẫn đến từ kiểm thử HTTP, TLS, session, logging, readiness, shutdown, metrics và kế hoạch vá lỗi rõ ràng.





