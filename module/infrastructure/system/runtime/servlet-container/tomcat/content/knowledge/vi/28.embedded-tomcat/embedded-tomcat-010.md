# Giới hạn của cấu hình khi không dùng bộ cài độc lập

## 1. Bài toán: vì sao mang `server.xml` sang ứng dụng JAR thường không có tác dụng?

Một đội phát triển từng triển khai `orders.war` vào **Apache Tomcat độc lập**. Họ chỉnh `$CATALINA_BASE/conf/server.xml` để thay cổng, cấu hình Connector TLS, giới hạn worker threads, thêm Valve và cấu hình virtual host; chỉnh `context.xml` để cung cấp JNDI DataSource; dùng `tomcat-users.xml` cho Tomcat Manager. Sau đó đội chuyển sang ứng dụng Spring Boot khởi động bằng:

~~~bash
java -jar orders.jar
~~~

Ứng dụng vẫn sử dụng **Tomcat**, nhưng các file cấu hình ở thư mục Tomcat cũ không còn tự động tác động tới process mới. Lý do: **embedded Tomcat không được khởi động qua toàn bộ bootstrap/deployment model của một bản Tomcat standalone**. Ứng dụng hoặc framework chủ động tạo server, Connector, Host, Context và đăng ký Servlet trong bộ nhớ. Phần lớn cấu hình được chuyển thành **application properties**, **Java API/customizers**, **JVM options** hoặc cấu hình của hạ tầng vận hành.

Bài này thuộc chương **Tomcat nhúng** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, trong lộ trình tìm hiểu kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng Java web, từ Connector và vòng đời Servlet, classloader và WAR đến session, JNDI, TLS, logging, giám sát, hiệu năng và troubleshooting production. Chủ đề trực tiếp là **những giới hạn, khác biệt và lựa chọn thay thế khi không dùng bộ cài Tomcat độc lập** — không phải hướng dẫn biến mọi dự án thành Spring Boot.

**Thông điệp cốt lõi:** nhiều khả năng của Tomcat **vẫn tồn tại** trong embedded mode, nhưng **cách khai báo, nguồn cấu hình, phạm vi áp dụng, API quản lý và vòng đời thay đổi**. Không tự động kết luận “Tomcat nhúng không hỗ trợ tính năng X” chỉ vì không thấy file XML hay trang Manager quen thuộc.

## 2. Kết quả cần đạt

Sau bài học, người đọc có thể:

1. Phân biệt Tomcat độc lập, Tomcat nhúng trực tiếp qua Java API và Tomcat nhúng được Spring Boot quản lý.
2. Giải thích vì sao `server.xml`, `context.xml`, `tomcat-users.xml`, `catalina.properties`, `webapps/`, `lib/` và `bin/catalina.sh` không mặc nhiên là nguồn cấu hình của executable JAR.
3. Lập bản đồ từ tính năng Tomcat standalone sang cấu hình framework, programmatic API, classpath, JVM và hạ tầng vận hành.
4. Phân biệt điều **không có mặc định**, điều **cần cấu hình thủ công** và điều **không hỗ trợ theo mô hình đóng gói cụ thể**.
5. Thiết lập Connector, Context path, servlet/filter/listener và một số tham số Tomcat qua Spring Boot hoặc Tomcat API.
6. Phân tích hạn chế của JNDI, Manager/Host auto-deployment, shared libraries, classloader, JSP, logging, TLS, session và reverse proxy.
7. Thiết kế configuration precedence, môi trường dev/staging/production, secrets và container image không phụ thuộc bản cài Tomcat ngoài.
8. Xác minh effective runtime configuration thay vì chỉ đọc một file cấu hình.
9. Di chuyển từ external WAR sang executable JAR/WAR với checklist và rollback an toàn.
10. Điều tra các lỗi “đã chỉnh file nhưng không hiệu lực”, 404 do Context path, thiếu JNDI resource, không tìm thấy JSP/driver và sai proxy/TLS headers.

## 3. Ba mô hình chạy Tomcat

| Mô hình | Ai tạo và khởi động Tomcat? | Đơn vị triển khai thường gặp | Nguồn cấu hình chủ yếu |
|---|---|---|---|
| **Tomcat standalone/external** | Startup scripts/service hoặc container image Tomcat | `.war` trong `webapps` hoặc Host descriptor | `server.xml`, `context.xml`, `web.xml`, `catalina.properties`, `lib`, Host/Manager và JVM flags |
| **Embedded Tomcat qua API** | Mã Java trực tiếp tạo `org.apache.catalina.startup.Tomcat` | Java application + Tomcat dependencies | Mã dựng Connector/Context/Servlet, JVM/system props, file tùy ứng dụng tự đọc |
| **Embedded Tomcat qua Spring Boot** | Spring Boot tạo và quản lý servlet web server factory/lifecycle | Executable JAR, hoặc executable WAR tùy build | `application.yml`/properties, environment, CLI overrides, `WebServerFactoryCustomizer`, JVM và deployment platform |

“Embedded” nói **ai sở hữu lifecycle/assembly của servlet container**, không định nghĩa một loại HTTP protocol mới: vẫn có Tomcat Connector, Catalina/Servlet pipeline, sessions, filters, TLS và classloaders. Khác biệt quan trọng nằm ở **bootstrap** và **đường đi cấu hình**.

### 3.1. Đừng đồng nhất embedded Tomcat và Spring Boot

Spring Boot là một framework tích hợp thường dùng embedded Tomcat, nhưng Tomcat **có thể được nhúng trực tiếp** từ Java API mà không có Spring. Ngược lại, Spring Boot có thể dùng Jetty/Undertow ở những phiên bản và dependency sets tương thích, nên không phải mọi thuộc tính `server.tomcat.*` đều có nghĩa nếu server thực tế không phải Tomcat.

Các ví dụ `server.tomcat.*` trong bài áp dụng cho **Spring Boot có Servlet web stack và embedded Tomcat**. Những ứng dụng dùng Tomcat API trực tiếp không tự đọc `application.yml` của Spring Boot.

### 3.2. Sơ đồ sở hữu cấu hình

~~~mermaid
flowchart TB
    subgraph EXT[Standalone deployment]
      ES[Service startup / catalina script] --> ECONF[CATALINA_BASE/conf]
      ECONF --> EC[Tomcat Server / Service / Connector / Host]
      EAPP[WAR in webapps or external Context] --> EC
    end
    subgraph EMB[Embedded deployment]
      J[Application main / SpringApplication] --> CFG[Application config + Java customizers]
      CFG --> TC[Programmatically created Tomcat]
      J --> REG[Servlet/filter/context registration]
      REG --> TC
    end
    EXT -.->|Not automatically copied| EMB
~~~

Trong embedded process vẫn có thể tồn tại các system properties kiểu `catalina.base`, temporary working directories hoặc Tomcat-specific configuration objects, nhưng **sự tồn tại của đường dẫn đó không chứng minh ứng dụng đang đọc toàn bộ `conf/server.xml`**. Mã khởi tạo/framework quyết định những phần nào thực sự được nạp.

## 4. “Không có file” khác “không có chức năng”

Một cấu hình standalone thường mang tính **khai báo qua XML** và được Tomcat bootstrap dựng thành component objects. Embedded sử dụng các object component tương tự hoặc wrapper của framework, vì thế có ba loại khác biệt:

1. **Không tự động đọc:** ví dụ copy `server.xml` tới cạnh `orders.jar` không làm embedded Tomcat nạp file đó.
2. **Vẫn có chức năng nhưng đường cấu hình khác:** cổng, Connector, TLS, thread pool, Context path, Valve, session cookie và error handling có thể dùng properties hoặc API.
3. **Phụ thuộc mô hình đóng gói hoặc cơ chế discovery:** ví dụ JSP trong Spring Boot executable JAR, automatic deployment `webapps`, Spring framework registration/Servlet scanning, hoặc resource naming cần xem support/version cụ thể.

| Thực thể trong standalone | Embedded Tomcat thường làm gì? | Hướng thay thế |
|---|---|---|
| `conf/server.xml` | Không tự động parse full file | Tạo Connector/Engine/Host bằng API hoặc Spring Boot config/customizers |
| `conf/context.xml` | Không mặc nhiên dùng làm default Context của ứng dụng | Customize Context, JNDI resource, session/loader |
| `conf/Catalina/localhost/*.xml` | Không tự deploy descriptor theo tên file trong executable JAR mặc định | Programmatic Context hoặc cấu hình framework |
| `webapps/*.war` và `autoDeploy` | Không mặc nhiên scan/deploy thêm WAR | Build/restart artifact riêng, orchestration |
| `conf/tomcat-users.xml` | Không tự cấp user/roles cho Manager của JAR | Application security/identity provider nếu cần, không mặc định bật Manager |
| Tomcat Manager/Host Manager | Không được thêm sẵn thành webapp quản trị | Health/Actuator/metrics, deployment pipeline, quản trị ngoài ứng dụng |
| `conf/catalina.properties` | Không tự động là cùng nguồn classloader config | Runtime classpath, classloader API, framework setup |
| `$CATALINA_BASE/lib` | Không phải classpath chung mặc định của executable JAR | Dependency management và classpath do launcher quyết định |
| `bin/catalina.sh` / `setenv.sh` | Không phải startup script mặc định của `java -jar` | JVM flags/env từ service manager, container manifest |
| `logs/catalina.out` / `logging.properties` | Không tự có cùng routing/log file | Application logging, stdout/stderr, JULI config nếu thực sự dùng |
| `META-INF/context.xml` trong WAR | Không bảo đảm được xử lý như external deployment | Explicit Context setup / verified framework behavior |
| `WEB-INF/web.xml` | Behavior phụ thuộc bootstrap, deployment descriptor scanning và packaging | Explicit registration hoặc cấu hình phù hợp Servlet container |
| `webapps/manager` | Không tồn tại mặc định | Không nhúng Manager nếu không có yêu cầu và kiểm soát bảo mật |

**Quan trọng:** bảng nói về **mặc định phổ biến**, nhất là Spring Boot executable JAR. Một chương trình tự nhúng Tomcat có thể chủ động tạo webapp context bằng `addWebapp`, đăng ký `ContextConfig`, thiết lập naming, resources và quét WAR descriptor. Khi đó một số hành vi truyền thống có thể được bật lại **có chủ đích**; không coi chúng là mặc định chỉ vì dependency có Tomcat.

## 5. Ranh giới của các loại cấu hình

Một cách thiết kế rõ là tách cấu hình thành bốn lớp:

| Lớp | Ví dụ | Ai quản lý? |
|---|---|---|
| **JVM/process** | `-Xmx`, garbage collector, truststore, timezone, system properties | Runtime/deployment |
| **Embedded container** | HTTP port, connectors, TLS, worker pool, Context, sessions, valves | Spring Boot hoặc code gọi Tomcat API |
| **Application** | Datasource, authn/authz, business feature flags, app log level | Framework/application |
| **Platform/network** | Ingress/proxy, load balancer, DNS, TLS termination, secret manager | Infra/orchestrator |

Ví dụ:

~~~text
server.port=8080                 -> Spring Boot web server
-Xmx2g                           -> JVM launch
spring.datasource.url=...        -> Spring app / datasource auto-config
Kubernetes Service port 80       -> cluster networking
Ingress HTTPS certificate        -> ingress controller
~~~

Không chỉnh `server.port` để thay một listener port của reverse proxy; không chỉnh `server.xml` của Tomcat cũ để thay server port của Spring Boot JAR; cũng không đặt `-Xmx` trong `application.yml` rồi giả định launcher đã cấu hình heap.

### 5.1. Cấu hình không tự động “đi xuyên” mọi lớp

Hệ thống có thể dùng TLS ở ingress và HTTP nội bộ tới Tomcat, hoặc TLS end-to-end tới embedded Connector. Những hai phương án đó có **những vị trí cấu hình certificate, proxy headers và trust** khác nhau. Việc thêm `server.ssl.*` chỉ tác động embedded server phù hợp; nó không quản lý certificate của ingress/controller bên ngoài.

## 6. Cổng, Context path và Connector

### 6.1. Spring Boot: cấu hình thường dùng

Ví dụ cho một ứng dụng dùng Spring Boot với embedded Tomcat, theo các property keys thông dụng ở các bản Boot hiện đại:

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 200
      min-spare: 20
    max-connections: 8192
    accept-count: 100
~~~

Đây là **giá trị minh họa**, không phải đề xuất performance tối ưu. Tên thuộc tính và behavior có thể thay đổi theo Spring Boot major/minor version, và có thể khác giữa Tomcat NIO, NIO2, HTTP/2 hoặc khi tùy chỉnh Executor.

Khi cấu hình `server.servlet.context-path=/orders`, endpoint Controller mapping `/api/products` thường có URL từ phía embedded server là `/orders/api/products`; nếu reverse proxy có path rewriting, public URL có thể khác. Không nhầm **Tomcat Context path** với **MVC Controller route** hoặc **ingress rewrite rule**.

### 6.2. Port 8080 của JAR không phải port 8080 của standalone

Nếu một bản Tomcat standalone đang giữ port 8080, tiến trình `java -jar` khác muốn bind cùng IP/port sẽ thất bại, thường vì `Address already in use`. Nó không “dùng ké” Connector cũ. Hai processes có runtime, classpath, sessions và lifecycle riêng.

### 6.3. Cấu hình Connector trực tiếp bằng Java

Khi Spring Boot không có property cho một thuộc tính connector, có thể dùng `WebServerFactoryCustomizer`:

~~~java
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EmbeddedTomcatConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory> connectorCustomizer() {
        return factory -> factory.addConnectorCustomizers(connector ->
                connector.setProperty("maxKeepAliveRequests", "100"));
    }
}
~~~

Trong ví dụ này:

- Framework vẫn tạo/khởi động Tomcat; callback chỉ **tùy chỉnh Connector** trước khi server chạy.
- `setProperty` là API của Tomcat Connector, nhưng thuộc tính cần được protocol handler thật hỗ trợ.
- Không xem việc không có exception khi set là bằng chứng thuộc tính đã có hiệu lực: phải kiểm tra logs, runtime/JMX và behavior.
- Một số cấu hình cần loại connector, ssl host config hoặc executor customizer khác; không dồn mọi thứ vào `setProperty`.

### 6.4. Giới hạn thực tế của thuộc tính Spring Boot

Spring Boot chỉ expose một tập lựa chọn để dễ cấu hình. Tomcat có **nhiều cấu trúc nội bộ** hơn — Engine, Host, Context, Resources, Valve, Executor, Realm, Cluster, SSLHostConfig, ProtocolHandler. Một số tính năng không có property một-một; cần customizer/API, hoặc không phù hợp với mô hình Boot.

**Không nên** dùng reflection truy cập private fields của Tomcat chỉ để tái tạo `server.xml`; có thể vỡ khi nâng version. Ưu tiên supported public APIs và quản lý version compatibility.

## 7. Ví dụ nhúng Tomcat trực tiếp, không dùng Spring Boot

Để thấy bản chất, ví dụ Java khởi tạo Tomcat bằng embedded API (minh họa dùng Servlet package `jakarta.servlet.*` của Tomcat 10.1/11 generation):

~~~java
package com.example.embedded;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Main {
    public static void main(String[] args) throws Exception {
        Path work = Files.createTempDirectory("embedded-tomcat-");
        Path docBase = Files.createDirectories(work.resolve("webroot"));

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(work.resolve("tomcat").toString());
        tomcat.setPort(8080);

        Context context = tomcat.addContext("", docBase.toString());
        Tomcat.addServlet(context, "hello", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response) throws IOException {
                response.setContentType("text/plain; charset=UTF-8");
                response.getWriter().println("Hello embedded Tomcat");
            }
        });
        context.addServletMappingDecoded("/hello", "hello");

        tomcat.getConnector(); // Ensure a Connector exists.
        tomcat.start();
        tomcat.getServer().await();
    }
}
~~~

**Giới hạn của ví dụ:**

- Cần dependency `tomcat-embed-core` đúng version và Java/Jakarta Servlet API tương thích; code không tự cung cấp Maven/Gradle build.
- `addContext` đơn giản, không tự tạo trải nghiệm deploy một WAR đầy đủ với `web.xml` và tự động scanning theo mọi chuẩn.
- Working directory được tạo tạm, **không tự nạp** `$CATALINA_BASE/conf/server.xml` từ máy.
- Đường dẫn `/hello` được đăng ký trực tiếp bằng API; chưa có JNDI, TLS, access log, Manager, session persistence hay graceful shutdown hooks production.
- Khi ứng dụng kết thúc, cần cleanup resources/temporary dirs có kiểm soát; `await()` chỉ giúp giữ main thread phục vụ tới khi server dừng.

Để chạy production, cần thêm **process lifecycle**, exception handling, signal handling, health/readiness, config/secrets, TLS/proxy và observability. Mục đích là thấy rõ *Tomcat được tạo bằng object graph*, không phải copy bản cài Apache Tomcat vào trong ứng dụng.

## 8. `server.xml`: không có một bản ánh xạ 1:1

Trong Tomcat độc lập, một `server.xml` có thể chứa cấu trúc:

~~~xml
<Server port="-1">
    <Service name="Catalina">
        <Executor name="sharedThreads" namePrefix="worker-" />
        <Connector port="8080" protocol="HTTP/1.1" />
        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost" appBase="webapps" />
        </Engine>
    </Service>
</Server>
~~~

Đây chỉ là **sơ đồ cấu trúc XML rút gọn**, chưa đủ thông số để khởi chạy an toàn; không sao chép đè `server.xml` thực tế. Với Spring Boot executable JAR, framework dựng một cấu trúc Tomcat phục vụ ứng dụng qua `TomcatServletWebServerFactory` và customizers. **Không có một thuộc tính “đọc toàn bộ server.xml của bản cài ngoài” được mặc định bật**.

### 8.1. Di chuyển từng thành phần

| Thành phần standalone | Bản chất | Cách tiếp cận embedded |
|---|---|---|
| `<Server>`, shutdown port | Toàn JVM/container lifecycle | Java process lifecycle, signal handler, graceful shutdown |
| `<Service>` và Connectors | Cấu hình transport/protocol | Server factory/Connector customizers |
| `<Executor>` | Thread pool chia sẻ | Custom Executor/Connector setup, hoặc properties được hỗ trợ |
| `<Engine>` | Container/Valve/Realm level | Programmatic API, factory engine customizer |
| `<Host>` | Virtual hosts, appBase, autoDeploy | Explicit Host configuration nếu cần; không auto-scanning mặc định |
| `<Context>` | Một web application | Spring Boot servlet Context/factory customizer hoặc `Tomcat.addContext` |
| `<Valve>` | Request pipeline components | `addEngineValves`, context customizers/other APIs |
| `<Realm>` | Container-managed authentication | Cân nhắc app/framework security hoặc cấu hình Realm bằng API |
| `<Cluster>` | Tomcat clustering/session replication | Programmatic setup nếu cần và được hỗ trợ, hoặc external session store |
| `<GlobalNamingResources>` | JNDI global definitions | Enable naming và register resources explicit, nếu phù hợp |

Đối với các thành phần hiếm (Cluster, Realm, multiple Hosts, engine-specific valves), embedded **không bắt buộc loại bỏ** chúng, nhưng Spring Boot không có nghĩa vụ expose mọi XML attribute. Độ phức tạp programmatic có thể cao, cần test integration/redeployment và version-specific behavior.

### 8.2. Đừng tạo hai nguồn có thẩm quyền

Ví dụ cấu hình port ở `application.yml` và cũng hardcode `connector.setPort(9090)` trong customizer có thể tạo thứ tự override khó hiểu. Cần quy ước rõ:

1. Giá trị mặc định nằm ở đâu?
2. Environment override ra sao?
3. Customizer có đọc một typed property object hay luôn ghi đè?
4. Khi nhiều customizers cùng chạm một Connector, thứ tự thực thi đã được kiểm chứng chưa?
5. Effective port/TLS/threads được kiểm tra bằng runtime hay chỉ bằng code review?

Trong Spring Boot, **property source precedence** khác một chút giữa các phiên bản và loại nguồn; nên theo tài liệu version hiện tại, không giả định một customizer sẽ “thắng mọi cấu hình” trong mọi trường hợp.

## 9. Context, Servlet registration và web.xml

### 9.1. Context path trong embedded mode

Spring Boot:

~~~properties
server.servlet.context-path=/orders
~~~

Tomcat API trực tiếp:

~~~java
Context context = tomcat.addContext("/orders", docBasePath);
Tomcat.addServlet(context, "orders", new OrdersServlet());
context.addServletMappingDecoded("/api/*", "orders");
~~~

Ví dụ Java thứ hai chỉ là snippet: cần định nghĩa `OrdersServlet`, `tomcat` và `docBasePath` như ví dụ trước. Trong Servlet mapping, `/api/*` là pattern trong Context; public URL trực tiếp sẽ có tiền tố `/orders`.

### 9.2. `web.xml` có tự được đọc không?

Câu trả lời phụ thuộc **cách bạn dựng Context và đóng gói ứng dụng**:

- Một WAR deploy vào standalone Tomcat thường được xử lý deployment descriptors, annotations và web fragments qua cơ chế webapp deployment tương ứng.
- `Tomcat.addWebapp(...)` và việc thiết lập `ContextConfig` có thể kích hoạt nhiều cơ chế deployment truyền thống.
- Một `Tomcat.addContext(...)` tối giản và các explicit servlet mappings **không nên được giả định** tự quét toàn bộ `WEB-INF/web.xml`, fragments, SCI và annotations theo cách external WAR.
- Spring Boot thường quản lý Servlet, Filter, Listener qua registration beans, annotations và framework configuration; việc Spring Boot xử lý `web.xml` của một executable JAR/WAR **không đồng nhất** với external WAR deployment.

Nếu một legacy application lệ thuộc nhiều `web.xml` mappings, ServletContainerInitializers, JAR web fragments hoặc TLD scanning, hãy làm integration test đúng packaging/runtime thay vì chỉ thấy Tomcat đã start rồi coi compatibility hoàn tất.

### 9.3. Spring Boot registration

Ví dụ một Servlet được framework quản lý qua explicit bean:

~~~java
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import jakarta.servlet.http.HttpServlet;

@Configuration
public class ServletRegistration {
    @Bean
    ServletRegistrationBean<HttpServlet> helloServlet() {
        HttpServlet servlet = new HttpServlet() {
            @Override
            protected void doGet(
                    jakarta.servlet.http.HttpServletRequest request,
                    jakarta.servlet.http.HttpServletResponse response)
                    throws java.io.IOException {
                response.getWriter().println("hello");
            }
        };
        return new ServletRegistrationBean<>(servlet, "/hello");
    }
}
~~~

Mẫu dành cho Spring Boot dùng Jakarta Servlet và yêu cầu các dependency tương ứng. Với ứng dụng MVC, không cần biến mọi Controller thành `ServletRegistrationBean`; Spring MVC tự có cơ chế `DispatcherServlet` và HandlerMappings.

### 9.4. DefaultServlet, static resources, welcome pages

Tomcat standalone có cấu hình DefaultServlet và webapp docBase/WelcomeFileList đặc thù. Trong Spring Boot, static resources thường được ánh xạ bởi framework từ classpath (chẳng hạn `classpath:/static/` hoặc locations được cấu hình), **không tự lấy nội dung từ `$CATALINA_BASE/webapps/ROOT`**.

Nếu ảnh, JavaScript hoặc trang tĩnh hiển thị 404 sau migration:

- Kiểm tra artifact có chứa resource đúng path.
- Kiểm tra Spring MVC static resource handling/Controller route conflicts.
- Kiểm tra Context path và reverse proxy path prefix/rewrite.
- Kiểm tra DefaultServlet nếu dự án tự nhúng Tomcat không có Spring MVC.
- Phân biệt static resource classpath với webapp docBase.

## 10. `context.xml` và JNDI: không tự có môi trường naming giống standalone

Trong Tomcat độc lập, đội vận hành có thể khai:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.test:5432/orders"
        username="orders_app"
        password="LAB_ONLY_REPLACE_WITH_SECRET" />
</Context>
~~~

Nếu ứng dụng chuyển sang Spring Boot executable JAR, **đặt XML trên vào `conf/context.xml` của một bản Tomcat độc lập khác không làm JNDI resource xuất hiện trong process JAR**. Naming phải được embedded runtime bật và resource phải được đăng ký đúng Context, hoặc ứng dụng nên chuyển sang framework-managed DataSource.

### 10.1. Lựa chọn thông thường: Spring-managed DataSource

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.test:5432/orders
    username: orders_app
    password: LAB_ONLY_REPLACE_WITH_SECRET
~~~

Đoạn này **chỉ dùng trong lab**. Không commit mật khẩu thật trong `application.yml`. Với Spring Boot và JDBC pool dependency phù hợp, framework có thể tự tạo `DataSource` từ các properties và sử dụng HikariCP hoặc implementation được cấu hình theo dependency/version.

Khi đó:

- Pool được **Spring/application** quản lý, không phải resource khai trong Tomcat `Context`.
- JDBC driver thường được đóng gói trong dependencies/classpath của ứng dụng.
- Metrics/transaction management thuộc Spring/app stack.
- Việc thay DB configuration có thể qua externalized configuration/secrets.

**Không mặc định** có cả Spring-managed pool và Tomcat-managed pool cùng lúc; hai pools riêng gây khó tính connection budget và quản lý credential.

### 10.2. Nếu buộc phải giữ JNDI API

Legacy code có thể lookup:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/OrdersDB");
~~~

Trong embedded Tomcat cần:

1. **Bật naming subsystem** nếu chương trình/framework khởi tạo Tomcat với naming disabled.
2. **Đăng ký Resource** với Context naming resources trước giai đoạn phù hợp của lifecycle.
3. Đảm bảo resource factory và JDBC driver **có thể được classloader nhìn thấy** theo cấu hình embedded thực tế.
4. Cấu hình credentials/secrets, TLS tới database, pool cap/timeouts.
5. Xác minh lookup **và** `getConnection()` qua phép thử bounded, không chỉ xem startup 200.

Một chương trình dùng Tomcat embedded API trực tiếp có thể gọi `tomcat.enableNaming()` theo API của phiên bản Tomcat đó rồi đăng ký `ContextResource`; với Spring Boot, thứ tự khởi tạo và integration cần được thiết kế riêng. Không coi việc thêm `spring.datasource.jndi-name` sẽ **tự tạo** JNDI resource: thuộc tính ấy chỉ nói Spring **lookup một tên đã tồn tại**, nếu auto-configuration hỗ trợ.

### 10.3. Vì sao không sao chép literal `CATALINA_BASE/lib`?

Standalone Tomcat thường dùng thư viện ở Common loader cho container-managed JNDI factory. Executable JAR có launcher/classloader và dependency layout riêng. Một JAR driver dưới `/opt/tomcat/lib` không tự xuất hiện trong embedded process trừ khi startup classpath/programmatic loader được cấu hình để thấy nó.

Nếu dùng Spring-managed DataSource, đặt driver trong build dependencies thường dễ kiểm soát. Nếu giữ Tomcat JNDI resource, phải test classloader visibility cụ thể thay vì mặc định “dependency có trong ứng dụng nghĩa là Tomcat naming factory chắc chắn tải được”.

### 10.4. `javax.sql.DataSource` vẫn là đúng

Tomcat 10/11 dùng `jakarta.servlet.*`, nhưng JDBC `DataSource` vẫn thuộc `javax.sql.DataSource` của Java SE. **Không** đổi thành `jakarta.sql.DataSource` khi migration Jakarta Servlet. Đó là hai hệ API khác nhau.

## 11. Classloader, dependencies và thư viện dùng chung

Một standalone Tomcat thường có các phạm vi:

~~~text
Bootstrap / System
Common loader (CATALINA_BASE/lib, etc.)
Webapp loader (WEB-INF/classes, WEB-INF/lib)
~~~

Một executable Spring Boot JAR có thể có layout:

~~~text
orders.jar
├── META-INF/
├── org/springframework/boot/loader/...
└── BOOT-INF/
    ├── classes/
    └── lib/
~~~

Đây là mô hình layout phổ biến, không phải yêu cầu của **mọi** Spring Boot version hoặc custom packaging. Trong executable WAR, các vị trí thư viện có thể khác (`WEB-INF/classes`, `WEB-INF/lib` và `WEB-INF/lib-provided` khi hỗ trợ chế độ chạy dual).

### 11.1. Không có “thư viện Tomcat chung” giống trước

Nếu trước đây người vận hành copy `postgresql.jar` hoặc một custom Realm implementation vào `$CATALINA_BASE/lib`, executable JAR không tự nhìn thấy chúng. Cần quyết định:

- Đóng gói dependency vào artifact theo build system.
- Cung cấp external classpath theo launcher/runtime được hỗ trợ.
- Chuyển logic container-global thành application-level configuration.
- Nếu thư viện thực sự cần container/common classloader, xem có nên duy trì external WAR.

**Không khuyên** nhét tùy tiện `CATALINA_BASE/lib` và tất cả JARs cũ vào executable JAR: có thể tạo duplicate Servlet/Jakarta APIs, JDBC driver, logging backend hoặc Tomcat implementation không tương thích.

### 11.2. Phiên bản Tomcat đi theo dependency graph

Với embedded Spring Boot, Tomcat thường được kéo theo dependency của web starter/framework. Độ tương thích của Tomcat API, Servlet API, JDK và Spring Boot cần được quản lý **theo dependency management của dự án**.

Việc thay bản Tomcat standalone trên máy **không nâng cấp** embedded Tomcat đã nằm trong artifact. Khi cần vá CVE, thường phải cập nhật dependency hoặc phiên bản framework tương thích, build/test và **phát hành artifact mới**.

### 11.3. Chi phí isolation

Trong external Tomcat, nhiều WARs có thể cùng dùng một JVM/common libraries nhưng có webapp loaders riêng. Trong mô hình một executable JAR mỗi service, mỗi JVM/process độc lập về heap, flags, memory/CPU quota và lifecycle; đổi lại mỗi process cần được patch/monitor/restart riêng.

Một chương trình embedded có thể cố chạy nhiều Context trong cùng JVM, nhưng đây là thiết kế **khác** với thói quen copy WAR vào `webapps` và cần explicit deployment/resource management.

## 12. JSP, JSTL và tài nguyên web: khác biệt do packaging

Một ứng dụng Servlet/JSP truyền thống phụ thuộc JSP compilation, Jasper, taglibs, TLD discovery và một **webapp document base**. Không phải mọi kiểu executable archive hỗ trợ chúng theo cách giống external WAR.

### 12.1. Spring Boot executable JAR và JSP

Trong nhiều Spring Boot versions, **JSP không được hỗ trợ trong executable JAR packaging**, trong khi executable WAR hoặc deploy WAR vào external Tomcat có cách hỗ trợ thích hợp khi đủ dependencies. Cần tra đúng hướng dẫn packaging của **Spring Boot/Tomcat version** được dùng và thử end-to-end render JSP; đừng chỉ thêm Jasper dependency rồi khẳng định JAR đã chạy JSP được.

Nếu dự án bắt buộc nhiều JSP/JSTL legacy, cân nhắc:

- Executable WAR với cấu trúc/resources được hỗ trợ.
- External Tomcat WAR như trước.
- Di chuyển view rendering dần sang template engine/static UI phù hợp.

### 12.2. Namespace Servlet/JSP compatibility

Tomcat 9 thường thuộc generation `javax.servlet.*`, còn Tomcat 10+ sử dụng `jakarta.servlet.*`. Việc đổi mô hình standalone sang embedded **không** tự chuyển đổi bytecode của WAR cũ; cần đồng bộ Servlet/JSP dependencies và namespace theo Tomcat version.

JSTL/tag libraries cũng có các thế hệ Java EE/Jakarta EE khác nhau. Kết quả lỗi có thể là `ClassNotFoundException`, lỗi TLD/taglib resolution hoặc runtime JSP compile failure — không nhất thiết lỗi do một thuộc tính Context bị bỏ qua.

### 12.3. Static assets trong executable JAR

Không dựa vào absolute file path tới `webapps/ROOT`. Static resources nên được đóng gói và tham chiếu qua cơ chế framework/classpath/resource locations được hỗ trợ. Với external storage, xác định volume mounts/path access/security riêng và không để directory traversal hoặc file upload ngoài ý muốn có thể bị phục vụ công khai.

## 13. Tomcat Manager, Host Manager và autoDeploy

Standalone Tomcat có thể được triển khai cùng các webapps quản trị như Manager/Host Manager, thường có cấu hình users/roles và chính sách giới hạn truy cập riêng. Một ứng dụng nhúng Tomcat thông thường **không kèm Manager** và cũng **không tự có Host autoDeploy**.

### 13.1. Không copy một WAR vào thư mục rồi kỳ vọng deployment

Trong Spring Boot JAR:

~~~text
copy newapp.war to /opt/app/webapps/
~~~

không mặc nhiên làm embedded Tomcat scan, tạo Context và deploy WAR mới. Quy trình thông thường là:

~~~text
Build application artifact
 -> publish versioned image/JAR
 -> deploy new application process
 -> pass readiness checks
 -> shift traffic/drain old instance
 -> retire old process
~~~

Muốn dynamic deployment trong embedded runtime phải tự thiết kế và kiểm chứng deployment API, isolation, lifecycle, classloader, security và management. Đa số microservices không cần chức năng này.

### 13.2. Không tự mang tomcat-users.xml

`tomcat-users.xml` của bản cài Tomcat dùng cho cấu hình user/role container ở mô hình tương ứng. Nó **không tự cấu hình user đăng nhập ứng dụng Spring Security** và không tự làm xuất hiện một Manager endpoint trong executable JAR.

Nếu cần quản trị deployment, dùng CI/CD, platform API và quyền RBAC. Nếu cần authentication cho application endpoints, dùng framework security/identity provider được thiết kế riêng, không nhúng Tomcat Manager làm shortcut.

### 13.3. Quản trị vận hành bằng health/metrics, không nhầm Manager

Spring Boot Actuator (khi được thêm dependency và cấu hình) có thể cung cấp health, readiness, metrics, info hoặc các endpoint khác. **Actuator không phải Tomcat Manager**, không có cùng chức năng deploy/undeploy WAR và có bề mặt bảo mật khác.

Chỉ expose endpoints thật cần thiết; health public chỉ nên tiết lộ kết quả tối thiểu, còn metrics/management chi tiết cần authentication, authorization, network restrictions và audit.

## 14. Logging: không tự có `catalina.out` hoặc chính sách JULI như trước

Trong standalone Tomcat, log thường nằm ở `$CATALINA_BASE/logs` và container JULI được cấu hình qua `conf/logging.properties`; môi trường dùng startup script có thể ghi stdout/stderr vào `catalina.out`. Với executable JAR:

- `java -jar` đưa stdout/stderr tới nơi service manager/container runtime thu nhận; **không mặc định tạo `catalina.out`**.
- Application thường dùng SLF4J/Logback/Log4j hoặc framework logging, không nhất thiết theo JULI config ở máy.
- Embedded Tomcat vẫn có logging nội bộ, nhưng routing/bridging và logger levels do classpath/integration thực tế quyết định.
- Access log Tomcat có thể **không bật mặc định**; thiếu access file không chứng minh request không tới Tomcat.
- Logging policy ở proxy, application, Servlet container và APM là các điểm độc lập.

### 14.1. Ví dụ Spring Boot bật Tomcat access log

~~~yaml
server:
  tomcat:
    accesslog:
      enabled: true
      directory: logs
      pattern: '%t %m %s %D'
~~~

Ví dụ chỉ chọn timestamp, method, status và duration. Nó **cố ý không ghi** `%r`/`%q`, `Authorization`, `Cookie` hay raw request body. Pattern/đơn vị `%D` thuộc Tomcat, còn cấu hình property do Spring Boot áp vào Valve; cần xác nhận đúng version và output thực tế.

Relative `directory: logs` có thể được resolve theo **base directory của embedded server**, working directory hoặc behavior của framework theo phiên bản, không nhất thiết là `/opt/tomcat/logs` hay `CATALINA_BASE/logs`. Trong container, cần quản lý volume/rotation/retention nếu ghi file; một lựa chọn phổ biến là **structured logs ra stdout**, còn access log riêng nếu chính sách yêu cầu.

### 14.2. Không chỉ đổi cấu hình file cũ

Nếu Tomcat standalone đã dừng, chỉnh:

~~~text
/opt/apache-tomcat/conf/logging.properties
~~~

không tự điều chỉnh mức logger của process `java -jar`. Kiểm tra Spring Boot logging properties (ví dụ `logging.level.*`), logging backend và JULI bridge/handler nếu có. Tránh duplicate appenders khiến một exception bị ghi nhiều lần.

### 14.3. Java stack trace và dữ liệu nhạy cảm

Không bật debug/trace rộng rãi chỉ để tìm lỗi cấu hình; SQL parameters, cookies, OAuth headers, request path và DB URLs có thể bị ghi. Với embedded application, trách nhiệm che dữ liệu đặt ở **ứng dụng và các hop logging**: Tomcat, reverse proxy, framework, telemetry agent, central logging.

## 15. HTTPS/TLS và HTTP/2: tính năng còn nhưng nơi khai báo đổi

Tomcat embedded có thể lắng nghe HTTPS, cấu hình certificate, keystore/PEM/SSLHostConfig theo API/khả năng framework, và hỗ trợ HTTP/2 theo JDK/Tomcat/Connector phù hợp. Nhưng một `<Connector SSLEnabled="true">` trong `server.xml` của bản cài ngoài **không tự nạp** vào executable JAR.

### 15.1. Spring Boot TLS minh họa

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/tomcat-server.p12
    key-store-password: LAB_ONLY_REPLACE_WITH_SECRET
    key-store-type: PKCS12
  http2:
    enabled: true
~~~

**Cấu hình minh họa, không dùng password trong source repository.** Cần certificate/key hợp lệ, file mount/permissions, đúng tên property theo Spring Boot version, JDK và Connector support. Với các Spring Boot releases có SSL Bundles, có thể dùng cơ chế bundles thay cho cặp keystore properties theo tài liệu phiên bản.

### 15.2. TLS termination ở ingress

Một triển khai phổ biến:

~~~mermaid
flowchart LR
    B[Browser HTTPS] --> I[Ingress / Reverse proxy TLS]
    I -->|HTTP private network| E[Embedded Tomcat port 8080]
    E --> A[Servlet / MVC]
~~~

Trong kiến trúc này certificate TLS của public hostname thuộc ingress, không phải embedded Tomcat `server.ssl.*`. Nếu policy yêu cầu mã hóa hop ingress→Tomcat, cần TLS/mTLS trên hop ấy; không coi private network luôn an toàn.

### 15.3. Proxy headers và scheme

Sau TLS termination, ứng dụng có thể nhìn request tới Tomcat như `http` và port 8080, trong khi người dùng truy cập `https://service.example.test`. Nếu ứng dụng tạo redirects/cookies từ scheme sai, có thể xuất hiện:

- Redirect loop từ http sang https.
- Absolute URL sai host/port.
- OAuth callback/redirect URI sai.
- Session cookie không có `Secure` như dự kiến.
- Mixed content hoặc URL metadata sai.

Spring Boot có các lựa chọn forwarded headers như:

~~~yaml
server:
  forward-headers-strategy: native
~~~

Các strategy `native`/`framework` và Tomcat `RemoteIpValve` integration phải kiểm tra theo framework version và proxy topology. **Không được tin bất kỳ header `X-Forwarded-*` do client trực tiếp tự gửi**: ingress phải xóa/ghi đè headers không tin cậy và trust boundary phải được cấu hình đúng.

### 15.4. Không sao chép AJP Connector cũ

Một standalone Tomcat có thể dùng AJP giữa Apache HTTP Server và Tomcat. Embedded setup **không tự có AJP Connector** chỉ vì bản cài cũ có. Nếu cần giao thức AJP trong môi trường mới, phải đánh giá security, secrets, network exposure và supported connector API; với nhiều hệ thống, HTTP(S) reverse proxy đơn giản hơn.

**Không mở AJP listener công khai** như shortcut để tương thích.

## 16. Sessions, persistence và replication

Tomcat embedded vẫn có `HttpSession` và session cookie, nhưng các cấu hình `<Manager>`/`<Cluster>` trong `context.xml` hoặc `server.xml` standalone **không tự có hiệu lực**.

### 16.1. Spring Boot session basics

Ví dụ:

~~~yaml
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        http-only: true
        secure: true
~~~

Lưu ý:

- `secure: true` hợp lý nếu site dùng HTTPS từ phía client và proxy headers/trust được cấu hình đúng; phải kiểm tra hành vi cookie thực tế.
- Session timeout có thể có những giới hạn/rounding theo Servlet container/framework version.
- Cấu hình trên **không tạo distributed session store**.
- `SameSite`, cookie path/domain, session fixation/rotation cần xem framework và browser policy.

### 16.2. Không dùng Manager file cũ để tự lưu session

Standalone Tomcat có thể có `PersistentManager`/`StandardManager` hoặc các cluster components. Khi dùng executable JAR, việc restart process thường làm mất **in-memory sessions** nếu không có persistence/replication được cấu hình rõ ràng.

Với nhiều replicas:

| Chiến lược | Ưu điểm | Rủi ro |
|---|---|---|
| Session local + sticky routing | Đơn giản, ít external dependencies | Node chết có thể mất session |
| Tomcat session replication | Có thể chia sẻ session theo tính năng container | Complexity, serialization, cluster configuration/version |
| External session store | Tách state khỏi JVM, hỗ trợ failover | Network/dependency capacity và session serialization |
| Stateless token-based design | Dễ scale khi phù hợp kiến trúc | Revocation, token lifetime, security tradeoffs |

Spring Session là một lựa chọn ở một số Spring applications, nhưng **không tự xuất hiện** chỉ vì sử dụng Spring Boot; cần dependency/configuration và kiểm tra TTL, security, failure behavior. Không assume Tomcat cluster replication enabled trong embedded mode.

### 16.3. Rolling deployments và graceful draining

Khi chạy standalone, có thể deploy/redeploy một Context trong JVM mà không dừng toàn bộ Tomcat, tùy cấu hình. Với một service executable JAR chứa một Context chính, cập nhật thường là **thay cả process**. Điều này ảnh hưởng:

- In-flight HTTP requests và long-lived WebSocket connections.
- Session state local.
- Database pool và background jobs trong JVM.
- Startup warm-up (JIT, caches, classloading).
- Khả năng đạt readiness trước khi nhận traffic.

Thiết kế rollout: đưa instance cũ sang draining, đợi requests hoàn tất trong giới hạn, khởi động instance mới, readiness pass, chuyển traffic, sau đó tắt process cũ. Cấu hình Spring Boot graceful shutdown (nếu phiên bản hỗ trợ) chỉ là một phần; **load balancer và orchestrator cũng phải hợp tác**.

## 17. Process lifecycle, shutdown và filesystem

### 17.1. Từ catalina.sh sang app process

Standalone:

~~~bash
$CATALINA_BASE/bin/catalina.sh start
$CATALINA_BASE/bin/catalina.sh stop
~~~

Embedded Spring Boot:

~~~bash
java -jar orders.jar
~~~

Lệnh đầu gắn với bản cài/service scripts của Tomcat. Lệnh thứ hai khởi động ứng dụng Java, framework tạo Tomcat trong process ấy. Tập tin `catalina.sh` của bản cài không kiểm soát process JAR, trừ khi đội vận hành chủ động tạo wrapper riêng.

### 17.2. Graceful shutdown qua Spring Boot

Ví dụ một số phiên bản Spring Boot có thể dùng:

~~~yaml
server:
  shutdown: graceful
spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Phải đối chiếu default/support của **đúng Spring Boot version**. Graceful shutdown có thể ngừng nhận new requests và chờ in-flight trong giới hạn, nhưng không tự bảo đảm:

- Proxy đã ngừng route traffic tới node.
- WebSocket clients đã reconnect an toàn.
- Background job dùng Executor ngoài framework đã cleanup.
- Database transactions dở dang đã rollback đúng.
- Shutdown signal và container termination grace period đủ dài.

Khi dùng Docker/Kubernetes/systemd, cần phối hợp SIGTERM, process PID 1/signal forwarding, readiness và termination deadline.

### 17.3. Không tự có shutdown port giống standalone

Một `<Server port="8005" shutdown="SHUTDOWN">` là cơ chế cấu hình lifecycle ở mô hình standalone tương ứng, không có nghĩa mọi embedded runtime tự mở listener đó. Với executable JAR thường để **process/service manager** điều phối dừng/chạy, không dựng một cổng shutdown không được bảo vệ.

### 17.4. Temporary directory và docBase

Embedded Tomcat có thể cần thư mục tạm để làm việc với uploads, sessions, JSP, work files hoặc nội bộ container:

~~~text
java.io.tmpdir
servlet multipart temporary storage
Tomcat embedded base/workdir
application writable volumes
~~~

Không giả định `CATALINA_BASE/work` cũ tồn tại hay được mount trong container. Khi chạy filesystem read-only, phải xác định chính xác những vị trí cần quyền ghi và cấp temporary volume/size limits phù hợp.

### 17.5. Mỗi replica là một process độc lập

Khi scale từ 1 tới 5 embedded JAR instances, mỗi instance có JVM heap, process threads, application cache, connection pool và thường là ephemeral local filesystem riêng. Đây **không** phải 5 Contexts dùng chung một Tomcat Server. Tính budget connections tới DB và memory/CPU theo tổng replicas.

## 18. Monitoring, JMX và thông tin runtime

Trong standalone Tomcat, operator có thể quen dùng Manager/JMX/MBeans để xem Connector threads, sessions và deploy contexts. Embedded Tomcat vẫn có thể expose JMX MBeans, JVM metrics và server instrumentation **nếu runtime/flags/framework bật và đăng ký phù hợp**, nhưng **không được suy ra chúng có cùng tên hoặc endpoint quản trị**.

### 18.1. Những số liệu nên xem

| Nhóm | Ví dụ | Chú ý |
|---|---|---|
| HTTP | RPS, 4xx/5xx, p95/p99 latency, in-flight | Phân biệt ingress và Tomcat metrics |
| Connector | Busy/current threads, connection count, queued work nếu có | Tên MBean khác theo protocol/version |
| JVM | Heap, GC pauses, process CPU, RSS, thread counts | Container limits là ranh giới riêng |
| Sessions | Active session count, timeout/expiry rate nếu exposed | Không export session ID |
| Dependencies | JDBC pool active/idle/wait, DB/query latency | Không mặc định có Tomcat JNDI pool |
| Lifecycle | Startup readiness, graceful shutdown, deploy version | Version theo artifact, không theo thư mục webapps |

### 18.2. Management ports

Spring Boot Actuator có thể được cấu hình trên port/path riêng khi được hỗ trợ; **không tự mặc định an toàn** chỉ vì nó là embedded mode. Đặt security policy rõ ràng cho metrics, heapdump, env, loggers hoặc các endpoint chẩn đoán khác; đặc biệt `env` và heap dumps có thể lộ secrets/data.

JMX remote cũng cần được bảo vệ bằng authentication/TLS, network boundaries và audit. Không bật remote JMX công khai chỉ để bù việc không có Tomcat Manager.

### 18.3. Kiểm tra gì khi thiếu metric?

- Spring Boot Actuator/Micrometer/JMX exporter đã có dependency/configuration chưa?
- `TomcatServletWebServerFactory` thực tế có dùng Tomcat không?
- MBeans có được đăng ký bởi embedded server version/current flags không?
- Các metric cũ từng lấy từ Tomcat Manager có bản tương đương ở framework/Prometheus hay cần custom instrumentation?
- Endpoint metrics có bị ràng buộc bởi management security/network không?

Thiếu một metric không chứng minh Connector không tồn tại; cần xác minh instrumentation.

## 19. Externalized configuration: application.yml không thay mọi file XML

Spring Boot có hệ thống cấu hình ngoài cho properties/YAML, environment, system properties, command-line arguments và các cơ chế cấu hình được hỗ trợ khác. Cần phân biệt **giá trị ứng dụng biết đọc** với **file container tự parse**.

### 19.1. Ví dụ cùng một artifact qua nhiều môi trường

File trong artifact (chỉ chứa default vô hại):

~~~yaml
server:
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 200
~~~

Deployment có thể override bằng environment:

~~~text
SERVER_PORT=9090
SERVER_TOMCAT_THREADS_MAX=160
~~~

Đây là ví dụ relaxed binding phổ biến của Spring Boot; phải kiểm tra binding/property precedence của version đang chạy. Không dùng environment variable name theo quy tắc tự chế mà không xác minh rằng framework map đúng.

### 19.2. Không hardcode credentials

Không viết:

~~~yaml
spring:
  datasource:
    password: production-password-here
~~~

trong source repository. Dùng secret provisioning được phê duyệt: container secret mounts, external configuration, secret managers và key rotation. Lưu ý secret trong **environment variables** vẫn có thể bị lộ qua diagnostic endpoints/process inspection/dumps theo quyền; không tự động an toàn tuyệt đối chỉ vì chuyển từ XML sang environment.

### 19.3. Cấu hình ưu tiên và thứ tự khởi tạo

Khi cùng một property có ở `application.yml`, environment và command line, Spring Boot quyết định precedence theo loại nguồn/version. Nhưng một Java customizer hardcode property có thể thay đổi kết quả cuối cùng theo **customizer ordering và lifecycle**.

Để cấu hình reviewable:

1. Định nghĩa property key và chủ sở hữu rõ ràng.
2. Dùng typed `@ConfigurationProperties` cho những tham số mới.
3. Định nghĩa default vô hại, yêu cầu/validate secrets và ports.
4. Tránh customizers lặp hoặc thay đổi cùng một property bất ngờ.
5. Xác minh runtime value qua phương pháp an toàn; không expose credentials qua actuator env.

### 19.4. Cấu hình không phải tất cả đều hot-reload

Thay `application.yml` trên disk không bảo đảm Connector mới lắng nghe port/TLS khác **mà không restart process**. Nhiều tham số server socket, thread pool, certificate, Context và classloader cần tái khởi tạo một phần hoặc toàn server; framework có thể có cơ chế refresh riêng cho một số properties nhưng không phải cho tất cả. Hãy định nghĩa restart/rollout requirement cụ thể.

## 20. Ranh giới bảo mật khác biệt khi embedded

### 20.1. Không có Manager có thể giảm một số bề mặt tấn công

Một executable JAR một service thường không có mặc định các webapps Manager/Host Manager hoặc autoDeploy. Đây có thể là lợi thế giảm attack surface, **nhưng không đồng nghĩa embedded an toàn hơn trong mọi trường hợp**.

Ứng dụng vẫn cần:

- Patch Tomcat/JDK/Spring và dependencies.
- TLS/proxy trust/Host header validation.
- Session cookie flags, CSRF, authn/authz và input validation.
- Giới hạn request body/header, connector timeouts.
- Secure logging không ghi Authorization/cookies/PII.
- Secrets management, least privilege và filesystem/container permissions.
- Health/metrics exposure policy và rate limiting.

### 20.2. Tomcat CVEs theo embedded dependency

Nếu một CVE ảnh hưởng Tomcat version được nhúng, vá `/opt/tomcat` trên host (hoặc cập nhật một standalone container image khác) **không sửa** JAR đang chạy. Cần kiểm tra **SBOM/dependency tree của artifact**, Spring Boot dependency BOM, JDK runtime base image và bản Tomcat embed thực tế.

Không tự override `tomcat-embed-core` lên một bản rất mới mà bỏ qua tương thích của `tomcat-embed-websocket`, Jasper và framework; ưu tiên bộ dependency được hỗ trợ, nâng cùng nhóm libraries có kiểm thử.

### 20.3. File permissions và read-only filesystem

Một embedded JAR có thể chạy non-root trên image tối giản/read-only filesystem, nhưng cần kiểm tra temp directories, multipart uploads, keystores, access log output, JFR/heap dumps và truststore paths. **Không mount thư mục cấu hình Tomcat cũ vào container chỉ để hy vọng XML được đọc**, vì vừa không chắc hiệu lực vừa làm lộ secrets.

## 21. Executable JAR, executable WAR và WAR cho external Tomcat

“Embedded” thường được nhắc cạnh “executable JAR”, nhưng **định dạng artifact và cách khởi chạy là hai khía cạnh khác nhau**. Một số Spring Boot projects có thể xây dựng **executable WAR** vừa chạy bằng `java -jar`, vừa có khả năng deploy vào external Tomcat khi đáp ứng các điều kiện tương thích.

### 21.1. Ba tình huống

| Artifact / khởi chạy | Tomcat đến từ đâu? | Ai đọc server.xml/context.xml? |
|---|---|---|
| Spring Boot executable JAR: `java -jar orders.jar` | Embedded dependencies trong/đi cùng artifact | Không tự đọc bản standalone khác; Boot/programmatic config |
| Spring Boot executable WAR: `java -jar orders.war` | Embedded server dependencies phù hợp với kiểu executable WAR | Embedded server config; không tự có external server.xml |
| WAR deploy vào external Tomcat | Tomcat runtime đang được vận hành bên ngoài artifact | External Tomcat bootstrap/Host/Context deployment |

Với executable WAR, cấu trúc thư viện có thể dùng `WEB-INF/lib` và `WEB-INF/lib-provided` theo plugin/framework. Thư viện server dùng khi chạy executable WAR phải không xung đột với container classes khi deploy external. **Không tự sao chép mọi dependency của external Tomcat vào WEB-INF/lib** rồi mong chạy được cả hai chế độ.

### 21.2. SpringBootServletInitializer

Một Spring Boot application hướng tới WAR deployment trên external Tomcat có thể có:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return builder.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Ví dụ cho Spring Boot generation hỗ trợ Jakarta Servlet. Phần build cần cấu hình packaging `war` và server dependency theo hướng dẫn Spring Boot Maven/Gradle plugin tương ứng; không chỉ đổi extension từ `.jar` thành `.war`. Với external Tomcat, phải kiểm tra Servlet API compatibility:

- Tomcat 9: Java EE / `javax.servlet` generation.
- Tomcat 10.1+: Jakarta Servlet generation với `jakarta.servlet`.
- Tomcat 11: generation Servlet/Jakarta mới hơn, cần JDK/framework hỗ trợ tương ứng.

Không giả định một WAR dùng `javax.servlet` sẽ tự chạy trên Tomcat 10/11 chỉ nhờ thay packaging, hoặc một WAR dựa trên framework mới sẽ chạy trên Tomcat 9.

### 21.3. Cùng WAR nhưng hai runtime config khác nhau

Nếu cùng một executable WAR vừa chạy qua `java -jar` vừa được deploy vào external Tomcat:

- Ở **embedded mode**, framework tạo Tomcat, nhận `server.port` và customizers.
- Ở **external WAR mode**, Tomcat độc lập đã có Connector/Host/Server; những property chỉ cấu hình embedded server **không thể tự thay thế** external `server.xml` của JVM đang chạy.
- Ứng dụng có thể vẫn đọc `spring.datasource.*`, `logging.level.*` và business properties ở cả hai mô hình, nhưng classloader/JNDI/security context khác nhau.

Một số properties có ý nghĩa tại application layer ở cả hai trường hợp; một số chỉ áp dụng khi server do Boot tạo. **Phân biệt nguồn cấu hình theo ai sở hữu thành phần**, thay vì mong mọi `application.yml` properties đều tác động external Tomcat.

### 21.4. Startup command không chứng minh runtime

Đối với executable WAR chạy với `java -jar`, file có extension `.war` nhưng vẫn có **embedded runtime**. Ngược lại khi WAR được copy vào external Tomcat, nó chạy bằng **external servlet container**; process và quản lý server nằm ở Tomcat ngoài. Xác minh bằng process command line, startup logs, listening sockets, deployment route và dependency packaging.

## 22. Di chuyển một cấu hình từ standalone: bản đồ thay thế

Giả sử hệ thống cũ có:

~~~text
CATALINA_BASE/conf/server.xml
  Connector 8080, maxThreads 250, HTTPS Connector 8443
  RemoteIpValve
  AccessLogValve

CATALINA_BASE/conf/Catalina/localhost/orders.xml
  Context /orders
  Resource jdbc/OrdersDB

CATALINA_BASE/conf/logging.properties
CATALINA_BASE/lib/postgresql-driver.jar
CATALINA_BASE/webapps/orders.war
CATALINA_BASE/webapps/manager
~~~

Trước khi chuyển sang executable JAR, lập bảng **mỗi năng lực có thật sự cần nữa không** và sẽ được quản lý ở đâu:

| Cấu hình cũ | Mục đích thật | Thiết kế mới gợi ý | Phép xác minh |
|---|---|---|---|
| Connector `port=8080` | HTTP listener | `server.port` hoặc Connector API | Port thực tế/listening socket |
| `maxThreads=250` | Giới hạn workers | `server.tomcat.threads.max` hoặc Executor config | JMX/throughput/queue dưới tải |
| TLS keystore 8443 | HTTPS | `server.ssl.*`/SSL bundle hoặc ingress TLS | HTTPS handshake/certificate/ALPN |
| `RemoteIpValve` | Phục hồi client scheme/IP qua proxy | Forwarded headers strategy + trusted proxy | Redirect scheme, client IP provenance |
| `AccessLogValve` | HTTP access audit | `server.tomcat.accesslog.*` hoặc structured logs | Entry thực tế, không lộ token |
| `Context path=/orders` | URL prefix | `server.servlet.context-path`/Context customizer | HTTP route + proxy rewrite |
| `jdbc/OrdersDB` | JDBC pool | Spring-managed DataSource hoặc explicit JNDI | Có connection, transaction, metrics |
| `logging.properties` | Container log levels | Spring logging/JULI bridge khi cần | Logger level và output sink |
| Driver ở `lib` | JDBC implementation | Build dependency và classpath phù hợp | Load driver, create connection |
| `webapps/orders.war` | Triển khai phiên bản | Versioned JAR/container image | Artifact checksum/version, rollout |
| Manager | Deploy/start/stop/metrics | CI/CD, orchestration, health/Actuator | Quyền truy cập, deploy + rollback |
| Session Manager/Cluster | Session storage/failover | External session store/explicit cluster | Node restart/failover test |
| Shutdown port | Lifecycle server | SIGTERM/process manager/graceful shutdown | Draining/in-flight requests |

### 22.1. Ưu tiên tối giản, không cố dựng lại toàn bộ server.xml

Một hệ thống chuyển sang “một microservice = một JVM” thường không cần Engine với nhiều Hosts/Contexts, JMX remote rộng, Tomcat Manager hoặc host autoDeploy. Đừng tái tạo những thành phần đó chỉ vì chúng tồn tại trong bản cài cũ. Giảm cấu hình làm giảm bề mặt lỗi và tăng khả năng reproducible deployment.

### 22.2. Nếu vẫn cần nhiều virtual hosts

Tomcat có Engine/Host/Context API cho virtual hosting. Nhưng Spring Boot application mặc định thường thiết kế quanh một primary servlet web application. Nếu nghiệp vụ cần nhiều Hosts/Contexts hoặc dynamic WAR deployment trong cùng process, hãy đánh giá:

- Nhúng Tomcat trực tiếp và tự quản lý nhiều Contexts.
- Dùng external Tomcat phù hợp hơn.
- Tách thành nhiều services và để ingress định tuyến host.

Không mặc định `server.servlet.context-path` tạo được nhiều independent virtual hosts giống một `Engine` cấu hình phức tạp trong `server.xml`.

## 23. Kiểm chứng cấu hình có hiệu lực

Việc ghi một property là **một hành động cấu hình**, không phải bằng chứng runtime đã áp dụng. Một phép kiểm tra có hệ thống nên đi từ artifact → startup → runtime behavior → monitoring.

### 23.1. Kiểm tra quá trình khởi động

Ở staging:

~~~bash
java -jar orders.jar --server.port=9090
~~~

Tùy Spring Boot version/configuration, startup logs thường thông báo embedded server port và context path. Không dựa hoàn toàn vào một chuỗi log; kiểm tra listener thực tế trên host/container.

Trên Linux có quyền:

~~~bash
# Tìm listener theo port đã chọn
ss -ltn

# Gửi request từ cùng network namespace nếu ứng dụng đang nghe ở loopback
curl --silent --show-error --include \
  http://127.0.0.1:9090/orders/actuator/health
~~~

Endpoint `/orders/actuator/health` chỉ tồn tại nếu ứng dụng có Actuator, path/context/management port phù hợp và security cho phép. Nếu không có Actuator, dùng một endpoint lab `/orders/hello` đã đăng ký; **không coi HTTP 404 là server không khởi động** khi đang gọi sai route.

### 23.2. Kiểm chứng Context path qua request thật

Gửi:

~~~bash
curl -i http://127.0.0.1:9090/orders/hello
curl -i http://127.0.0.1:9090/hello
~~~

Với cấu hình Context `/orders` và servlet/Controller route `/hello`, URL đầu mới là route kỳ vọng nếu không có proxy rewrite; URL thứ hai có thể 404 bình thường.

### 23.3. Kiểm tra Tomcat thực sự đang nhúng

Quan sát startup logs/actuator info hoặc ứng dụng expose runtime version theo cách an toàn. Có thể dùng Java API trong diagnostic code nội bộ:

~~~java
String serverInfo = org.apache.catalina.util.ServerInfo.getServerInfo();
~~~

Chỉ dùng metadata nội bộ; không trả server version chi tiết công khai trong HTTP error page. Artifact `tomcat-embed-core` version nên được kiểm tra bằng build dependency tree/SBOM của chính dự án, **không** suy từ Tomcat standalone đang được cài trên host.

### 23.4. Kiểm tra thread/Connector settings

Nếu đặt `server.tomcat.threads.max`, đo effective pool thông qua JMX/metrics nếu exposed theo version, so với thread count thực tế dưới tải có kiểm soát. Một cấu hình shared/custom Executor có thể tạo behavior khác dự kiến; không chỉ nhìn giá trị property file.

### 23.5. Kiểm tra log destination

Truy vấn một request lab, xác định record xuất hiện ở đâu:

- stdout/stderr của service.
- Application log file nếu được cấu hình.
- Tomcat access log file nếu enabled.
- Reverse proxy access log.
- Central log store/APM.

Đặc biệt kiểm tra không có request URL chứa token, Authorization headers và cookies bị ghi nguyên văn; **không sử dụng credential thật để kiểm thử**.

### 23.6. Kiểm tra JNDI bằng hành vi, không phải startup 200

Một application có thể start dù DataSource chưa mở connection (lazy initialization). Nếu cần JNDI, phải:

1. Lookup đúng `java:comp/env/jdbc/...`.
2. Xác định object được trả là `javax.sql.DataSource`.
3. Mượn connection thử nghiệm có timeout.
4. Xác minh quyền DB/schema, TLS và closed-resource behavior.

Thực hiện phép thử bounded, không mở connection/transaction dài trên production.

## 24. Troubleshooting khi “đã chỉnh nhưng không hiệu lực”

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh |
|---|---|---|
| Chỉnh `conf/server.xml` nhưng port không đổi | Executable JAR không tự đọc standalone server.xml | Process startup, `server.port`, Connector customizer |
| Chỉnh `setenv.sh` nhưng JVM heap không đổi | `java -jar` không chạy qua catalina.sh | `jcmd VM.flags`, launcher/service manifest |
| Copy JAR vào `webapps` mà không deploy | Standalone autoDeploy phục vụ WAR/context, không tự chạy arbitrary JAR | Packaging, deployment mechanism |
| Copy WAR vào thư mục cạnh JAR mà không deploy | Embedded server không scan webapps mặc định | Explicit Context deployment hoặc CI/CD process rollout |
| Đặt `web.xml` nhưng mappings không chạy | Boot/embedded startup không dùng WAR descriptor scan như dự kiến | Explicit servlet registration và packaging |
| `java:comp/env/jdbc/OrdersDB` not bound | Embedded naming/resource chưa cấu hình | Enable naming, ContextResource registration, classloader |
| `No suitable driver` | Driver không có trên effective classpath | Dependency tree, fat JAR layout, JNDI factory classloader |
| Static assets 404 | Tài nguyên không ở classpath/docBase mà framework phục vụ | Artifact contents, MVC static path |
| JSP lỗi render | Executable JAR packaging/Jasper/TLD support không phù hợp | Dùng WAR packaging phù hợp hoặc external server |
| `Manager` trả 404 | Không có Manager webapp mặc định | Không coi Manager là endpoint bắt buộc |
| `catalina.out` không tồn tại | Process JAR ghi stdout/stderr khác | Service/container logs, logging configuration |
| `logging.properties` Tomcat cũ không đổi logger | Framework log backend/JULI integration khác | Runtime loggers, app properties |
| TLS certificate không đúng | TLS thực tế terminate ở ingress hoặc server.ssl sai | Kiểm tra handshake từng hop |
| Redirect sang `http://` | Forwarded headers/trust/proxy scheme sai | Proxy normalization, Boot strategy |
| HTTP/2 không được thương lượng | Connector/JDK/TLS/ALPN chưa hỗ trợ/cấu hình | `curl -v --http2` nếu client hỗ trợ, protocol negotiated |
| Session mất khi restart | Local in-memory session không persisted | Session design/failover test |
| Config `server.tomcat.*` không tác dụng | Boot version khác, server khác Tomcat hoặc customizer override | Check actual server/dependency and property names |
| Port bind lỗi | Hai processes dùng cùng IP/port | OS listener/process mapping |
| Permission denied ở temp | Embedded workdir/container filesystem read-only | `java.io.tmpdir`, workdir mounts/permissions |
| JVM OOMKilled dù Xmx nhỏ hơn limit | Non-heap/direct/thread memory thiếu headroom | RSS/cgroup metrics, NMT nếu có |
| Health 200 nhưng DB lỗi | Health endpoint không kiểm DB, pool lazy-init | Bounded DB readiness/integration test |
| Access log bị ghi trùng | Nhiều Valves/appenders hoặc proxy + app logging | Log configuration tree và correlation ID |

### 24.1. Lỗi do version property khác nhau

Một ví dụ trên blog cũ có thể dùng property `server.tomcat.max-threads`, trong khi một Spring Boot generation khác dùng `server.tomcat.threads.max`. Binding errors hoặc unknown properties có thể được bỏ qua hoặc phát cảnh báo tùy framework/binder; kết quả là server dùng default mà operator không biết.

Giải pháp: kiểm tra **configuration metadata hoặc reference docs của đúng Spring Boot version**, và viết một integration test/metric assertion cho giới hạn quan trọng. Không suy “cùng tên gần giống” sẽ tự tương thích.

### 24.2. Lỗi do “thấy Tomcat nên tưởng cùng runtime”

Máy có thể đang chạy:

~~~text
Process A: /opt/tomcat/bin/catalina.sh (standalone, port 8081)
Process B: java -jar orders.jar      (embedded, port 8080)
~~~

Chỉnh `Process A` không tác động `Process B`. Khi điều tra, luôn xác định **PID, port, process command, image/version, listening socket và deployment target** trước khi chỉnh file.

### 24.3. Lỗi do proxy rewrite

Public URL `https://api.example.test/orders/hello` có thể được ingress chuyển thành `http://orders-svc:8080/hello`, trong khi embedded Context vẫn là `/orders`. Nếu cả proxy và embedded đều thêm/bỏ prefix mà không thống nhất, xuất hiện 404 hoặc redirect loops. Vẽ sơ đồ từng hop và test **direct embedded** so với **via ingress**.

## 25. Bài thực hành staging/lab

### Bài 1 — Chứng minh `server.xml` bên ngoài không có tác dụng tự động

1. Khởi động một Spring Boot executable JAR trong staging, đặt `server.port=9090`.
2. Tạo một bản `server.xml` thử nghiệm **không nằm trong bootstrap path của JAR** với port 8181; không sửa bản cài production.
3. Quan sát JAR vẫn nghe 9090.
4. Chuyển `SERVER_PORT=9091` qua deployment environment nếu version hỗ trợ property binding; restart và xác minh listener đổi.

**Kết luận mong đợi:** embedded process phản ánh nguồn config mà framework thực sự đọc, không phải file của một Tomcat standalone bất kỳ.

### Bài 2 — Java API không dùng framework

Dùng ví dụ `Tomcat.addContext` ở mục 7, đăng ký Servlet `/hello`. So với phương án `Tomcat.addWebapp` trong một lab có WAR đơn giản và quan sát khác biệt descriptor/annotation discovery. Ghi lại thứ tự khởi tạo Context, Servlet và Connector; không suy behavior của `addWebapp` từ `addContext`.

### Bài 3 — JNDI vs Spring-managed DataSource

Đặt hai cấu hình riêng trong staging:

1. Spring-managed datasource từ `spring.datasource.*` và repository dùng injected DataSource.
2. Legacy JNDI resource được bật/đăng ký explicit trong embedded Tomcat.

Không dùng cả hai pools cùng một lúc nếu không có mục đích thử nghiệm rõ. So sánh nơi driver được tải, ai sở hữu pool lifecycle, source secrets và cách quan sát connection metrics.

### Bài 4 — JSP packaging

Với legacy JSP sample không chứa dữ liệu thật, thử packaging theo những kiểu mà framework hỗ trợ (executable JAR, executable WAR, external WAR). Ghi lại render success/error, Jasper dependency, JSTL/TLD loading và docBase. Không suy từ việc một JSP chạy trên external Tomcat rằng nó phải chạy trong executable JAR.

### Bài 5 — TLS termination và forward headers

Trong staging có ingress:

1. Cho client gọi HTTPS public endpoint.
2. Đo embedded Connector có HTTP hay HTTPS ở hop backend.
3. Kiểm tra redirect URL, secure cookie, `X-Forwarded-Proto`/`Forwarded` từ trusted ingress.
4. Gửi một forwarded header giả từ client và xác nhận ingress không để client spoof scheme/IP.

Không bật trust-all proxies hoặc chấp nhận forwarded headers từ Internet để “sửa redirect”.

### Bài 6 — Session failover

Tạo session state giả trên node A, deploy hai instances rồi chuyển routing sang node B. So sánh sticky-local session với external session store hoặc stateless design; xác định liệu state còn hay mất sau node restart. Không sử dụng session cookies của người dùng thật.

### Bài 7 — Logging và effective base directory

Bật access log qua cấu hình Spring Boot phù hợp, gửi một synthetic request và xác định file/stdout thực tế. Kiểm tra log rotation, permissions và không log Authorization/Cookie/query chứa canary. Xác định xem directory relative được resolve thế nào trong runtime hiện tại, không đoán từ `CATALINA_BASE` của một bản Tomcat khác.

### Bài 8 — Graceful restart và in-flight requests

Tạo endpoint lab có response delay ngắn, bounded và không có side effect. Gửi traffic nhẹ tới hai replicas, drain một replica, gửi SIGTERM qua service manager và xem request nào hoàn tất/rejected. Kiểm tra readiness, termination timeout, client retries và session state. Không chạy load stress trên production.

### Bài 9 — So sánh operational capabilities

Lập bảng chức năng của một external Tomcat hiện tại và equivalent embedded setup: dynamic WAR deployment, Manager, JSP, multiple Host, JNDI, TLS, logs, JMX, sessions. Đánh dấu từng mục: “dùng”, “không còn cần”, “framework property”, “programmatic integration”, “giữ external Tomcat”.

### Bài 10 — Kiểm thử bản vá Tomcat nhúng

Trong staging, thay đổi một phiên bản dependency theo bom/framework support được phép, rebuild artifact, kiểm tra SBOM/version và smoke test: Servlet/Jakarta API, WebSocket, TLS, Context path, database, JSP nếu có và graceful shutdown. Xác minh **version Tomcat bên trong artifact** thay đổi; không chỉ cập nhật standalone Tomcat trên host.

## 26. Khi nào nên giữ external Tomcat thay vì nhúng?

**Không có một lựa chọn đúng cho mọi tổ chức.** Embedded Tomcat thuận tiện khi mỗi ứng dụng sở hữu process và deployment artifact, nhưng external Tomcat vẫn hợp lý khi kiến trúc cần rõ ràng những chức năng container-level hoặc có quy trình vận hành tập trung.

| Tiêu chí | Embedded Tomcat thường thuận lợi | Standalone/external Tomcat thường thuận lợi |
|---|---|---|
| Đơn vị triển khai | Một application + server trong một artifact/process | Nhiều WARs vào một container được vận hành riêng |
| Quản lý phiên bản | Tomcat đi theo build dependency của ứng dụng | Tomcat runtime có thể được patch độc lập với WAR (cần kiểm thử tương thích) |
| Config ownership | Application team có quyền cấu hình server theo release | Platform team kiểm soát central server config |
| Dynamic WAR deployment | Không mặc định, cần custom management | Host/Manager deployment model khi được bật và bảo vệ |
| Nhiều Context/Host | Cần programmatic setup, hoặc tách services | Mô hình truyền thống hỗ trợ cấu hình nhiều Contexts/Hosts |
| JNDI/cross-webapp resources | Cần explicit setup hoặc chuyển sang app-managed | Naming resources/container-managed pools quen thuộc |
| JSP legacy | Phụ thuộc executable packaging/Jasper support | WAR/JSP deployment truyền thống khi được hỗ trợ |
| JVM isolation | Một service/JVM dễ đặt quota và rollback riêng | Nhiều WARs có thể chia sẻ heap/CPU, lỗi của một WAR có thể ảnh hưởng khác |
| Infrastructure patterns | Phù hợp container/Kubernetes/immutable images | Phù hợp một số môi trường app server truyền thống |
| Operations | Process health, readiness, CI/CD, artifact rollout | Host, Manager, Tomcat service config và WAR lifecycle |

### 26.1. Những điều kiện nên cân nhắc external Tomcat

- Ứng dụng hiện tại phụ thuộc sâu vào JNDI, Realm, Catalina Valve, Host/Engine, multi-context và dynamic deployment.
- Tổ chức có tách biệt trách nhiệm quản trị container và vòng đời WAR rõ ràng.
- JSP/TLD và classloader isolation legacy khó tương thích executable JAR.
- Cần một hạ tầng vận hành nhiều WAR trong một JVM theo thiết kế đã có.
- Chi phí viết/kiểm thử programmatic Tomcat customization lớn hơn lợi ích deployment mới.

### 26.2. Những điều kiện thuận lợi cho embedded Tomcat

- Một ứng dụng/service được triển khai độc lập, scale theo replicas.
- CI/CD xây dựng artifact và quản lý runtime/dependencies có thể kiểm tra.
- Server configuration chủ yếu là port, TLS, threads, sessions, logs, proxy headers.
- Không cần Tomcat Manager/autoDeploy hoặc nhiều virtual hosts trong một JVM.
- Có observability, secret management và graceful rolling deploy ở platform.

### 26.3. Tránh chuyển đổi chỉ vì “embedded mới hơn”

Nếu chưa có business/operational benefit rõ, việc di chuyển một hệ thống JSP/Realm/JNDI phức tạp sang embedded có thể tạo nhiều mã tùy chỉnh dễ vỡ và làm khó việc nâng cấp. Ngược lại, duy trì shared standalone Tomcat với nhiều apps có thể làm phát hành từng service khó độc lập. Quyết định dựa trên **mục tiêu kiến trúc, khối lượng migration, support matrix và khả năng vận hành**, không chỉ tên framework.

## 27. Runbook migration và rollout an toàn

### 27.1. Inventory trước khi sửa code

Liệt kê tất cả những thứ trong bản cài Tomcat đang được ứng dụng thật sự dùng:

~~~text
Tomcat/version/JDK:
  connector protocols, ports, TLS keys/certificates
  context paths and virtual hosts
  realms, valves, filters and listeners
  external contexts and web.xml descriptors
  JNDI resources and JDBC drivers
  session persistence/cluster settings
  logging/JMX/monitoring
  JSP/JSTL/tag libraries/static resources
  file storage/temp dirs
  lifecycle/startup/rollback procedures
~~~

Đừng chỉ copy `server.xml` và bỏ qua `catalina.properties`, Host-specific Context descriptor, logging, keystore và credentials. Nhưng **không đọc các file ngoài phạm vi** trong quy trình worker viết bài này; runbook là hướng dẫn dành cho đội thực thi migration trong môi trường được phép.

### 27.2. Chọn runtime và artifact

Xác định một trong ba phương án:

1. **Giữ WAR + external Tomcat** nếu config/legacy compatibility yêu cầu.
2. **Executable WAR** khi cần duy trì khả năng external WAR deployment và embedded execution theo framework support.
3. **Executable JAR** khi có thể bỏ phụ thuộc vào một webapp docBase/WAR lifecycle và các tính năng legacy không tương thích.

Chọn target JDK/Tomcat/Spring Boot versions như một **compatibility set**. Việc đổi từ `javax.servlet` sang `jakarta.servlet` là một migration API riêng, không nên bị che dưới lý do “đổi cách đóng gói”.

### 27.3. Viết lại cấu hình theo quyền sở hữu

~~~mermaid
flowchart TD
    INV[Inventory standalone config] --> DEP{Is capability still needed?}
    DEP -->|No| DROP[Do not copy old setting]
    DEP -->|Yes| OWN{Who should own it?}
    OWN -->|JVM| JVM[JVM flags / runtime manifest]
    OWN -->|Connector / Tomcat| TOM[Boot property or supported Tomcat API]
    OWN -->|Application| APP[Spring/app config and components]
    OWN -->|Network/platform| INF[Ingress / secret store / orchestrator]
    JVM --> TEST[Verify effective behavior]
    TOM --> TEST
    APP --> TEST
    INF --> TEST
    TEST --> CAN[Canary rollout / rollback]
~~~

Mỗi setting nên có một **source of truth**, một owner, một test chấp nhận và một rollback. Không lập một “embedded-server.xml” thủ công nếu ứng dụng không có mã đọc/áp nó.

### 27.4. Kiểm thử các điểm dễ vỡ

| Nhóm | Acceptance criteria |
|---|---|
| HTTP | Đúng port, Context path, URL mappings, 404/405 behavior |
| TLS/proxy | Redirect/cookie flags, Host/proto trust, HTTP/2 nếu cần |
| Database | DataSource/driver/factory, authentication/TLS, pool limits |
| Application | Servlet/Filter/Listener lifecycle, transactions và business routes |
| Static/JSP | Resource/Jasper/JSTL hoạt động theo packaging |
| Session | TTL, fixation/rotation, node failover và restart behavior |
| Logging | Access/app/JULI sinks, request IDs, không lộ secrets |
| Monitoring | Health/readiness, metrics, trace/exporter, alerts |
| Shutdown | In-flight requests, graceful termination, background cleanup |
| Performance | CPU, heap/RSS, threads, connection pools, p95/p99 under same load |
| Security | Dependency patching, no Manager exposure, secrets/permissions |

### 27.5. Canary và rollback

1. Build artifact bất biến có version/SBOM.
2. Kiểm tra staging, chạy smoke/load tests đại diện.
3. Deploy một embedded instance mới ở canary route với tỷ lệ traffic nhỏ.
4. Đo status/latency, DB sessions, session state, logs và TLS/proxy redirects.
5. Chỉ mở rộng traffic khi đạt ngưỡng; tránh chuyển toàn bộ cùng lúc.
6. Nếu có sự cố, route trở lại external WAR/phiên bản trước nếu **database schema/session protocols** vẫn tương thích.
7. Ghi lại lessons learned và bỏ cấu hình stale để không có hai sources of truth.

Rollback application không tự rollback database migrations, cache/session schema hoặc secret rotation. Đây là một ràng buộc chung của deployment, không chỉ embedded Tomcat.

## 28. Những nhầm lẫn thường gặp

**“Embedded Tomcat không có server.xml nên không cấu hình được Connector.”** Sai. Connector vẫn có API, nhưng file XML của bản standalone không tự được đọc; Spring Boot có properties/customizers.

**“Spring Boot chính là Tomcat.”** Sai. Spring Boot là framework/application runtime; Tomcat là một trong các embedded servlet containers được dùng khi dependency tương ứng có mặt.

**“Đặt server.xml cạnh JAR thì Tomcat sẽ tự nhận.”** Không mặc định; cần code/bootstrap thực sự đọc và áp dụng file.

**“Có CATALINA_BASE nghĩa là conf/context.xml được xử lý giống bản cài ngoài.”** Không chắc. Cần xem cách embedded runtime tạo Host/Context và property/file loaders.

**“Thay catalina.sh hoặc setenv.sh trên host sẽ đổi Xmx của java -jar.”** Sai nếu process không được khởi động qua các scripts ấy.

**“server.tomcat.* properties có tác dụng với mọi web server.”** Sai. Chúng chủ yếu dành cho Tomcat-managed embedded runtime theo version; không phải cấu hình Jetty/Netty hay external Tomcat chung.

**“server.port thay được port của external WAR deployment.”** Không. Port của external Tomcat do container runtime/Connector của nó quản lý.

**“Đổi executable JAR sang WAR chỉ là đổi phần mở rộng.”** Sai. Build packaging, classloader layout và servlet initialization khác.

**“WAR chạy external Tomcat và executable WAR chạy java -jar dùng cùng server.xml.”** Không. Hai chế độ có server/bootstrap ownership khác.

**“Tomcat nhúng không thể làm TLS hay HTTP/2.”** Sai. Tính năng tồn tại nếu JDK, Tomcat, framework và Connector phù hợp, nhưng khai báo khác.

**“Tomcat nhúng tự bật JNDI DataSource khi có spring.datasource.jndi-name.”** Sai. Lookup name không tự tạo naming Resource.

**“Bỏ lib của standalone thì JDBC driver không thể dùng.”** Sai. Driver có thể nằm trong application dependencies nếu pool được ứng dụng sở hữu; JNDI pool cần kiểm tra classloader.

**“Tất cả javax package phải đổi thành jakarta.”** Sai. JDBC `javax.sql.DataSource` vẫn thuộc Java SE; Servlet API mới đổi namespace.

**“Boot executable JAR luôn chạy được JSP như WAR ngoài.”** Không. Spring Boot executable JAR có giới hạn JSP support theo packaging; cần kiểm chứng đúng version.

**“Đã có application.yml thì không cần Java code cho bất kỳ Tomcat tính năng nào.”** Sai. Một số Valve/Realm/Context/Cluster/Executor cấu hình phức tạp có thể cần API hoặc lựa chọn kiến trúc khác.

**“Tăng maxThreads là đủ để hệ thống chịu thêm tải.”** Không. CPU, memory, JDBC pool, DB/network và Executor topology cũng quyết định capacity.

**“Không có catalina.out nghĩa là embedded server không ghi log.”** Sai. Logs có thể đi stdout/stderr, framework appenders và platform logging.

**“Không có Manager thì không giám sát được Tomcat.”** Sai. Có thể dùng JMX, framework metrics, health và instrumentation phù hợp.

**“Actuator là phiên bản Tomcat Manager của Spring Boot.”** Sai. Actuator không cung cấp toàn bộ chức năng deploy/undeploy WAR của Manager.

**“Sticky sessions bảo đảm không mất phiên khi node chết.”** Không. Local session vẫn có thể mất nếu không có persistence/replication.

**“Đổi application.yml là hot reload mọi Socket/SSL settings.”** Không bảo đảm; nhiều tham số chỉ áp dụng lúc startup/redeploy.

**“Patch Tomcat standalone trên máy cũng vá được Tomcat embed trong JAR.”** Sai. Cần cập nhật artifact dependency và runtime base image tương ứng.

**“Embedded Tomcat tự động an toàn hơn external Tomcat.”** Không. Mỗi mô hình có threat surface và trách nhiệm quản trị khác nhau; auth, TLS, logs, dependencies và secrets vẫn cần hardening.

## 29. Checklist production

- [ ] Đã xác định runtime thực tế: external WAR, embedded Java API, Spring Boot executable JAR hay executable WAR.
- [ ] Có inventory của tất cả standalone server.xml/context.xml/Realm/Valve/JNDI/JSP/session config đang dùng.
- [ ] Chỉ di chuyển cấu hình cần thiết và chỉ định source of truth cho từng tham số.
- [ ] Không giả định executable JAR đọc `CATALINA_BASE/conf/server.xml` của máy.
- [ ] Port, Context path, Connector protocol và worker pool được kiểm tra bằng runtime behavior.
- [ ] Customizers dùng public APIs phù hợp Tomcat/framework version.
- [ ] Servlet/Filter/Listener/annotation scanning và web.xml dependencies đã được tích hợp/kiểm thử.
- [ ] Nếu cần JNDI, naming/resource factory/driver classloader đã được bật và kiểm chứng.
- [ ] Nếu dùng Spring-managed DataSource, không vô tình tạo pool container thứ hai.
- [ ] JSP/JSTL, Jasper và static assets được kiểm thử với đúng packaging.
- [ ] Đã loại bỏ phụ thuộc Manager/autoDeploy nếu không cần; không expose admin endpoints ngoài ý muốn.
- [ ] Logging đã được thiết kế cho stdout/files/collector; không phụ thuộc `catalina.out`.
- [ ] Access logs/trace/exception không ghi tokens, cookies hoặc bí mật trong URL/query.
- [ ] TLS certificate owner rõ: ingress hay embedded Connector; hop TLS/mTLS phù hợp policy.
- [ ] Forwarded headers chỉ tin từ proxy được cho phép; redirect URL và secure cookie đúng.
- [ ] Session store/replication, TTL và failover behavior rõ ràng.
- [ ] Graceful shutdown được phối hợp với ingress/load balancer và termination grace period.
- [ ] Không dựa vào Tomcat shutdown port hoặc catalina.sh trong java-jar deployment.
- [ ] Temporary workdir, uploads, keystore và log paths hoạt động trên read-only/non-root container.
- [ ] CPU/memory quotas, JVM `-Xmx`, GC và DB pool budget tính theo replicas thực tế.
- [ ] Spring Boot/embedded Tomcat version trong SBOM được cập nhật theo support và vulnerability policy.
- [ ] JDK/Tomcat/Servlet `javax`/`jakarta` compatibility đã xác nhận.
- [ ] Management/Actuator/JMX endpoints được giới hạn quyền và network.
- [ ] Config precedence và environment overrides được kiểm chứng, không có hardcoded secrets.
- [ ] Có startup/health/readiness tests và integration test cho route, JNDI, TLS, session, logging.
- [ ] Có canary rollout, p95/p99/5xx dashboards, load test representative và rollback.
- [ ] Không chỉnh các config files của Tomcat độc lập khác rồi tưởng đã vá embedded process.

## 30. Ghi nhớ

**Giới hạn quan trọng nhất của Tomcat nhúng không phải Tomcat thiếu tính năng, mà là không còn mặc nhiên sử dụng toàn bộ mô hình cấu hình và triển khai của bản cài Tomcat độc lập.** `server.xml`, `context.xml`, `tomcat-users.xml`, `catalina.properties`, `webapps`, `lib` và `catalina.sh` chỉ tác động nếu chương trình khởi tạo thực sự thiết kế để đọc/sử dụng chúng. Với Spring Boot, nguồn cấu hình là application properties, environment, Java customizers và nền tảng triển khai; với Tomcat API trực tiếp, lập trình viên tự dựng container objects.

**Phải phân biệt nguồn sở hữu chức năng.** Cổng, threads và TLS của embedded Connector khác cổng/TLS của ingress hoặc external Tomcat. JNDI resource khác Spring-managed DataSource; local session khác distributed session; Actuator khác Tomcat Manager; executable WAR khi chạy `java -jar` khác WAR được external Tomcat triển khai. Những khác biệt đó quyết định chỗ đặt config, cách xác nhận hiệu lực và rollback.

Khi chuyển đổi, đừng copy file XML cũ sang cạnh JAR rồi hy vọng “Tomcat sẽ hiểu”. Hãy inventory khả năng thực sự cần, ánh xạ từng cấu hình sang **framework property, supported API, JVM flag hoặc platform component**, kiểm tra artifact/versions/packaging và xác minh qua request, JMX/metrics, logs, TLS/session tests. Chỉ phát hành sau khi staging và canary chứng minh latency, bảo mật và vòng đời ứng dụng được giữ đúng.

## Tài liệu tham khảo

- [Apache Tomcat – Embedded Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/startup/Tomcat.html): Java API tạo container, Context và Servlet.
- [Apache Tomcat – Configuration Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/): Server, Service, Connector, Engine, Host, Context, Executor, Realm và Valves trong model Tomcat.
- [Apache Tomcat – Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html): Context resources, docBase, lifecycle và deployment configuration.
- [Apache Tomcat – JNDI Resources HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html): resource naming và DataSource trong container.
- [Apache Tomcat – Class Loader HOW-TO](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html): Common vs webapp classloader, classpath boundaries.
- [Apache Tomcat – Servlet Specification Support](https://tomcat.apache.org/whichversion.html): Tomcat/Servlet/Jakarta EE/JDK compatibility matrix.
- [Spring Boot – Embedded Web Servers](https://docs.spring.io/spring-boot/reference/web/servlet.html#web.servlet.embedded-container): cấu hình, customizer và embedded servlet containers.
- [Spring Boot – Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence và environment variables.
- [Spring Boot – Traditional Deployment](https://docs.spring.io/spring-boot/reference/packaging/traditional-deployment.html): external WAR deployment và `SpringBootServletInitializer`.
- [Spring Boot – Executable Jar Format](https://docs.spring.io/spring-boot/specification/executable-jar/index.html): classloader/archive layout.
- [Spring Boot – Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): shutdown lifecycle.
- [Spring Boot – Production-ready Features](https://docs.spring.io/spring-boot/reference/actuator/): health, metrics, management và security considerations.
- [OWASP – Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): bảo vệ credentials và secret provisioning.

**Lưu ý về phiên bản:** ví dụ Java sử dụng `jakarta.servlet.*` thuộc thế hệ Tomcat 10.1/11, còn Tomcat 9 sử dụng `javax.servlet.*`. Cách đóng gói executable archive, thuộc tính `server.tomcat.*`, SSL bundles, JVM/JDK requirements, JSP support và API customizers phụ thuộc **Spring Boot/Tomcat version cụ thể**. Luôn đối chiếu reference docs của runtime thật, không đưa các giá trị ví dụ hoặc placeholder credentials vào production.
