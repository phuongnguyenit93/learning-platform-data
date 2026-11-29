# Quá trình Spring Boot tạo và khởi động web server

## 1. Mục tiêu: Spring Boot tạo Tomcat ra sao?

Khi chạy `java -jar app.jar` với một ứng dụng Spring Boot dùng Spring MVC, người học thường thấy log “Tomcat initialized with port 8080” rồi gọi được một endpoint HTTP. Đằng sau một dòng log là nhiều bước: đọc cấu hình, chọn loại ứng dụng, tạo Spring `ApplicationContext`, kích hoạt auto-configuration, tạo Tomcat embedded, đăng ký Servlet và Filter, khởi chạy các thành phần rồi xác nhận readiness.

Hiểu chuỗi này giúp xử lý những lỗi thường gặp: Controller đã có nhưng cổng không mở, cấu hình `server.port` không có hiệu lực, port đã bind nhưng ứng dụng vẫn NOT_READY, server startup chậm vì database migration, hoặc WAR chạy trên Tomcat độc lập lại tạo thêm web server ngoài ý muốn.

Bài trong chương **Spring Boot** của module Apache Tomcat tập trung vào vòng đời của **web server sử dụng Servlet API**. Sau bài, người học có thể:

1. Lần theo tiến trình từ `SpringApplication.run` đến HTTP Connector phục vụ request.
2. Phân biệt `ServletWebServerApplicationContext`, `ServletWebServerFactory`, `TomcatServletWebServerFactory`, `TomcatWebServer` và `DispatcherServlet`.
3. Hiểu cách Spring Boot đăng ký Servlet/Filter và Controller.
4. Phân biệt các mốc server initialized, context refreshed, started và ready.
5. Cấu hình, đo kiểm, xử lý sự cố và dừng server nhúng an toàn.

**Lưu ý:** Spring Boot không đồng nghĩa Tomcat. Boot có thể dùng server khác hoặc không chạy web server; phải kiểm tra classpath, loại ứng dụng và cấu hình thực tế.

## 2. Ranh giới trách nhiệm giữa các lớp

| Thành phần | Vai trò |
|---|---|
| Spring Boot | Bootstrap, configuration binding, auto-configuration, lifecycle |
| Spring Framework `ApplicationContext` | Quản lý bean definitions, dependency injection, lifecycle |
| `ServletWebServerApplicationContext` | Spring context phục vụ ứng dụng Servlet có embedded server |
| `ServletWebServerFactory` | Hợp đồng tạo một Servlet web server |
| `TomcatServletWebServerFactory` | Tạo/configure Tomcat theo các options của Spring Boot |
| `TomcatWebServer` | Đối tượng Spring Boot điều phối vòng đời Tomcat |
| Apache Tomcat | TCP/TLS Connector, Engine/Host/Context, Servlet container, worker threads |
| `DispatcherServlet` | Spring MVC front controller, tìm handler và gọi Controller |
| `@RestController` | Xử lý nghiệp vụ và xây HTTP response qua Spring MVC |

Một Controller không tự tạo TCP listener. Ngược lại, Tomcat có thể đã mở socket mà chưa có Controller mapping đúng. Khi tìm nguyên nhân HTTP 404, cần biết lỗi nằm ở Tomcat Context path, Servlet mapping, Spring MVC route hay Security Filter.

## 3. Chuỗi khởi động tổng quan

~~~text
java -jar orders.jar
         |
         v
OrdersApplication.main()
         |
         v
SpringApplication.run(...)
         |
         +-- Prepare Environment and profiles
         +-- Determine WebApplicationType
         +-- Create an ApplicationContext
         +-- Load bean definitions / auto-configuration
         |
         v
ApplicationContext.refresh()
         |
         +-- ServletWebServerApplicationContext
         |       |
         |       +-- ServletWebServerFactory bean
         |       |         |
         |       |         v
         |       |   TomcatServletWebServerFactory
         |       |         |
         |       |   Tomcat / Connector / Host / Context
         |       |         |
         |       |   TomcatWebServer
         |       |
         |       +-- ServletContextInitializer
         |                 |
         |            DispatcherServlet + Filters
         |
         +-- Bean and lifecycle initialization
         |
         v
ApplicationStartedEvent
         |
         v
ApplicationRunner / CommandLineRunner
         |
         v
ApplicationReadyEvent
         |
         v
Client -> Tomcat Connector -> Servlet Filter Chain
       -> DispatcherServlet -> @RestController -> response
~~~

Sơ đồ là thứ tự **khái niệm**, không khẳng định mọi bean hoàn tất trước khi Tomcat Context được tạo. Spring Boot có các điểm initialize/start riêng cho Tomcat và connectors trong quá trình refresh. Readiness là mốc ứng dụng đủ khả năng phục vụ, **không đồng nghĩa** việc socket vừa bind.

## 4. Ứng dụng Spring Boot MVC tối thiểu

Ví dụ một file `src/main/java/com/example/orders/OrdersApplication.java`:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}

@RestController
class HelloController {
    @GetMapping("/hello")
    String hello() {
        return "Hello from Spring Boot and Tomcat";
    }
}
~~~

Để chạy trong một dự án có Maven Wrapper:

~~~bash
./mvnw spring-boot:run
~~~

Khi Spring MVC/Tomcat đã khởi động trên địa chỉ/cổng phù hợp:

~~~bash
curl -i http://127.0.0.1:8080/hello
~~~

Kết quả kỳ vọng là HTTP 200 với body từ Controller. Nếu port/context path đã đổi, ứng dụng nằm sau reverse proxy hoặc Spring Security yêu cầu authentication, URL/kết quả sẽ khác.

Ví dụ dùng Spring Boot 3.x và Java 17. Với Boot 3/Tomcat 10.1, Servlet APIs dùng `jakarta.servlet.*`. Một ứng dụng Spring Boot 2/Tomcat 9 thường dùng `javax.servlet.*`; không trộn hai namespace khi nâng cấp.

## 5. spring-boot-starter-web đưa Tomcat vào classpath

Một `pom.xml` minh họa cấu trúc dependency của Spring Boot 3.x:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.4.0</version>
        <relativePath/>
    </parent>
    <groupId>com.example</groupId>
    <artifactId>orders</artifactId>
    <version>0.0.1-SNAPSHOT</version>
    <properties>
        <java.version>17</java.version>
    </properties>
    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
    </dependencies>
    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Trong Spring Boot 3.x phổ biến, `spring-boot-starter-web` có Spring MVC và transitively kéo theo `spring-boot-starter-tomcat`. Các module `tomcat-embed-*` sẽ có mặt ở runtime. Spring Boot dependency management/BOM giữ các phiên bản server và Spring libraries tương thích.

**Version 3.4.0 là một ví dụ cũ để học cấu trúc**, không phải lời khuyên sử dụng release mới nhất/an toàn cho production. Cần cập nhật patch được hỗ trợ theo chính sách bảo mật và tài liệu version thực của dự án. Spring Boot 4.x hoặc bản mới có thể có tên starter/package và internals khác.

## 6. Đóng gói executable JAR

Sau khi sử dụng Spring Boot Maven/Gradle plugin, cấu trúc thường gặp trong executable JAR kiểu Spring Boot 3.x là:

~~~text
orders.jar
  META-INF/MANIFEST.MF
  Spring Boot launcher classes
  BOOT-INF/
    classes/
      com/example/orders/OrdersApplication.class
      application.properties
    lib/
      spring-boot-...
      spring-webmvc-...
      tomcat-embed-core-...
      ...
~~~

Đây là sơ đồ minh họa; layout/launcher cụ thể có thể thay đổi theo version/build plugin. Khác với Tomcat cài độc lập tại `CATALINA_HOME`, phiên bản embedded Tomcat được đóng gói cùng artifact ứng dụng.

Chạy `mvn spring-boot:run` là chạy bằng build tool/classpath; để chạy `java -jar` cần executable JAR được đóng gói hợp lệ. Một JAR có Tomcat nhúng vẫn phải được quản lý dependency vulnerabilities, JDK/container limits, writable temp, secrets, TLS và network policy.

## 7. SpringApplication làm những việc gì?

Dòng:

~~~java
SpringApplication.run(OrdersApplication.class, args);
~~~

điều phối:

1. Chuẩn bị `Environment`, command-line options, profile/config data.
2. Xác định `WebApplicationType` theo classpath và overrides.
3. Tạo kiểu `ApplicationContext` tương ứng.
4. Chuẩn bị configuration classes, component scan và auto-configurations.
5. Gọi `refresh()`, khiến Servlet web server được tạo trong ứng dụng Servlet.
6. Hoàn tất context lifecycle, gọi application/command-line runners.
7. Phát các lifecycle events về started/ready hoặc failure.

Một lỗi bean creation, Connector bind hoặc ApplicationRunner có thể làm startup thất bại. Spring Boot không được coi là READY chỉ vì `main()` đã bắt đầu.

`SpringApplication.run` trả về `ConfigurableApplicationContext` nếu thành công. Dù hàm `main()` kết thúc, server threads vẫn có thể giữ JVM sống; không cần tự viết vòng lặp `while(true)` để duy trì embedded Tomcat khi framework quản lý vòng đời.

## 8. WebApplicationType: SERVLET, REACTIVE và NONE

| Loại | Context điển hình | Server |
|---|---|---|
| `SERVLET` | `ServletWebServerApplicationContext` | Tomcat/Jetty/Undertow theo runtime |
| `REACTIVE` | `ReactiveWebServerApplicationContext` | Reactor Netty hoặc reactive server tương ứng |
| `NONE` | Non-web context | Không dựng HTTP web server |

Ví dụ ép ứng dụng chạy ở chế độ không có web server:

~~~properties
spring.main.web-application-type=none
~~~

Nếu có Spring MVC và Servlet stack, Boot thường suy ra `SERVLET`. Nếu chỉ dùng WebFlux, Boot có thể sử dụng reactive server. Trong cấu hình Boot phổ biến có cả MVC và WebFlux, Servlet/MVC thường được ưu tiên trừ khi chỉ định khác.

Không suy ra chỉ từ việc trong JAR có `tomcat-embed-core` rằng một Connector chắc chắn sẽ được mở. Khi thiếu HTTP listener, hãy kiểm tra application type, context class, auto-configuration conditions và active profiles.

## 9. ServletWebServerApplicationContext là cầu nối

`ServletWebServerApplicationContext` là Spring ApplicationContext chuyên biệt cho ứng dụng Servlet có embedded web server. Nó quản lý Spring beans đồng thời tổ chức việc tạo Servlet container.

Các trách nhiệm:

- Sở hữu lifecycle Spring context và tham chiếu đến `WebServer`.
- Sử dụng một `ServletWebServerFactory` để tạo server.
- Chuẩn bị `ServletContext` khi Tomcat tạo webapp Context.
- Áp dụng các `ServletContextInitializer` để đăng ký Servlet, Filter và Listener.
- Start/stop web server theo lifecycle của Spring context.
- Cho phép lấy port thực của web server sau khi server khởi động.

Ba đối tượng dễ nhầm:

| Đối tượng | Thuộc hệ sinh thái | Mục đích |
|---|---|---|
| `ApplicationContext` | Spring | DI, cấu hình beans, lifecycle |
| `ServletContext` | Jakarta Servlet | API môi trường webapp và servlet registration |
| `org.apache.catalina.Context` | Tomcat | Container object cho web application |

Không tự gọi `new Tomcat()` thêm trong `main()` nếu Boot đã tạo embedded server; có thể vô tình mở hai HTTP servers, hai lifecycle và tài nguyên không được dừng cùng nhau.

## 10. Auto-configuration tìm ServletWebServerFactory

Spring Boot dùng auto-configuration liên quan `ServletWebServerFactoryAutoConfiguration` cho Servlet web application. Cơ chế điều kiện thường kiểm tra:

- Có đúng Servlet web application type không?
- Có classpath runtime server implementation phù hợp không?
- Đã có một `ServletWebServerFactory` bean khác do ứng dụng định nghĩa chưa?
- Có các dependency và configuration conditions mà implementation yêu cầu không?

~~~text
Servlet application?
          |
          v
Web server implementation on classpath?
          |
          v
Existing ServletWebServerFactory?
     /              \
   yes              no
    |                |
    v                v
use custom bean    auto-configure factory
                         |
                         v
                 TomcatServletWebServerFactory
~~~

Trong dự án dùng starter-web và Tomcat, một `TomcatServletWebServerFactory` thường được tạo tự động. Nếu thay Tomcat bằng Jetty hoặc Undertow và loại bỏ các dependencies cũ đúng cách, Boot sẽ chọn factory tương ứng.

Không giả định auto-configuration luôn tạo cùng một tập beans. Có thể dùng condition evaluation report (`--debug` trong lab hoặc Actuator conditions endpoint đã bảo vệ) để biết bean nào có/không có và lý do.

## 11. TomcatServletWebServerFactory dựng server

Factory nhận cấu hình đã bind từ `server.*` cùng các customizers rồi dùng API của Tomcat để tạo container nhúng.

~~~text
ServletWebServerApplicationContext
           |
           v
ServletWebServerFactory.getWebServer(initializers)
           |
           v
TomcatServletWebServerFactory
           |
           +-- Create Tomcat instance
           +-- Configure Connector port / address / protocol
           +-- Configure Engine / Host / Context
           +-- Set base directory and server options
           +-- Apply Tomcat and Context customizers
           +-- Wire ServletContextInitializers
           |
           v
TomcatWebServer
~~~

`TomcatServletWebServerFactory` có trách nhiệm **dựng server**, không trực tiếp định tuyến các `@GetMapping` tới Controller. Việc định tuyến do Servlet registration và Spring MVC `DispatcherServlet` thực hiện sau đó.

Nếu chỉ thay `server.port`, Spring Boot thường binding giá trị vào factory/Connector; không phải Java code trong `main()` gọi một `ServerSocket` thủ công.

## 12. onRefresh, server initialization và finishRefresh

Với Servlet embedded context, server thường được tạo trong tiến trình `ApplicationContext.refresh()`. Một số phương thức quan trọng trong luồng Spring Boot 3.x là `ServletWebServerApplicationContext.onRefresh()`, `createWebServer()` và `ServletWebServerFactory.getWebServer(...)`.

~~~text
SpringApplication.run
  |
Prepare bean definitions and Environment
  |
ApplicationContext.refresh()
  |
  +-- ServletWebServerApplicationContext.onRefresh()
  |       |
  |       +-- createWebServer
  |       +-- Factory.getWebServer(initializers)
  |       +-- Tomcat internal initialization
  |
  +-- Complete refresh and managed lifecycles
          |
          +-- Start web server/Connectors as configured
  |
ApplicationStartedEvent
  |
ApplicationRunner / CommandLineRunner
  |
ApplicationReadyEvent
~~~

Chi tiết nội bộ có thể khác theo Boot version: việc Tomcat **khởi tạo các đối tượng và ServletContext** không nhất thiết là thời điểm Connector **bắt đầu nhận traffic**. Trong các bản Boot 3.x, còn có thành phần quản lý start/stop web server gắn với context lifecycle.

Vì vậy, một log “Tomcat initialized” chỉ cho biết một mốc của quá trình. Không dùng nó thay cho readiness, không kết luận mọi singleton và startup runners đã hoàn thành ở mốc đó.

## 13. ServletContextInitializer đăng ký các thành phần web

Spring Boot dùng các đối tượng `ServletContextInitializer` và registration beans để cấu hình Servlet container khi Tomcat webapp Context đang khởi tạo.

~~~text
Tomcat Context / ServletContext created
            |
            v
ServletContextInitializerBeans
            |
            +-- DispatcherServlet registration
            +-- ServletRegistrationBean(s)
            +-- FilterRegistrationBean(s)
            +-- Servlet listeners
            +-- Custom initializers
            |
            v
Tomcat Servlet wrappers / filter chains
~~~

Các registration beans tích hợp Spring DI và ordering với ServletContext. Một bean có thể được tạo theo nhu cầu trong quá trình initializer chạy; không giả định mọi singleton đã dựng hoàn tất trước khi Tomcat webapp initialization bắt đầu.

Một cấu hình đăng ký Filter sai URL pattern có thể khiến filter không chạy; một Servlet registration trùng URL mapping có thể gây lỗi startup hoặc hành vi không như dự định.

## 14. DispatcherServlet là front controller

Với Spring MVC, auto-configuration thường liên quan `DispatcherServletAutoConfiguration`, tạo `DispatcherServlet` và đăng ký nó vào ServletContext bằng registration bean khi cần.

~~~text
Client TCP/TLS
   |
Tomcat Connector
   |
Tomcat Host + Context
   |
Jakarta Servlet Filter Chain
   |
DispatcherServlet (thường mapping "/")
   |
HandlerMapping -> HandlerAdapter
   |
@RestController / @Controller
   |
HttpMessageConverter / view rendering
   |
Tomcat HTTP response
~~~

Tomcat quản lý TCP, HTTP parsing và worker threads; DispatcherServlet định tuyến HTTP request đã vào Servlet API. Spring Security thường là filter layer trước DispatcherServlet, nên HTTP 401/403 có thể xuất hiện dù Controller mapping chính xác.

Không hiểu nhầm `@RestController` là một Tomcat `Servlet` độc lập: đó thường là Spring bean được DispatcherServlet gọi thông qua Spring MVC HandlerMapping/HandlerAdapter.

## 15. Lifecycle events của SpringApplication

Những sự kiện quan trọng:

| Sự kiện | Mốc |
|---|---|
| `ApplicationStartingEvent` | SpringApplication bắt đầu bootstrap |
| `ApplicationEnvironmentPreparedEvent` | Environment đã được chuẩn bị |
| `ApplicationPreparedEvent` | Context sắp refresh |
| `ApplicationStartedEvent` | Context refresh hoàn tất; trước startup runners |
| `ApplicationReadyEvent` | Startup runners hoàn tất; ứng dụng sẵn sàng theo lifecycle Boot |
| `ApplicationFailedEvent` | Startup thất bại |

Spring Boot có thêm một số events/callbacks giữa các mốc trên; số lượng và timing có thể khác theo phiên bản. Không coi mỗi event như một chính sách health check tự động cho mọi dependency.

Ví dụ có `ApplicationRunner` chạy quá lâu sau context refresh: server có thể đã được tạo, nhưng Boot chưa phát ApplicationReadyEvent. Nếu proxy chỉ thử cổng TCP và bắt đầu gửi traffic ngay, request có thể đi vào khi nghiệp vụ chưa hoàn tất bootstrap.

## 16. Startup runners có thể trì hoãn readiness

Ví dụ `ApplicationRunner`:

~~~java
package com.example.orders;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class StartupTasks {
    @Bean
    ApplicationRunner checkConfiguration() {
        return args -> {
            // Kiểm tra config bắt buộc hoặc warm-up hữu hạn.
            // Không thực thi công việc kéo dài vô hạn.
        };
    }
}
~~~

Các runners được Spring Boot gọi sau khi ApplicationContext refresh và trước khi công bố ready. Nếu runner ném exception, startup có thể thất bại dù Tomcat từng initialize và thậm chí đã bind port.

Không đặt batch job kéo dài hàng giờ trong startup runner của API service. Một tác vụ lâu nên được quản lý bởi worker/scheduler/queue riêng, có timeout và graceful shutdown, thay vì chặn readiness.

## 17. Kiểm chứng bằng application logs và request

Trong một startup thành công, các log có thể cho thấy những mốc tương tự:

~~~text
Starting OrdersApplication ...
The following profiles are active: ...
Tomcat initialized with port 8080 (http)
Initializing ProtocolHandler ...
Tomcat started on port 8080 (http) with context path ''
Started OrdersApplication in ... seconds
~~~

Đây là **mẫu minh họa**, không phải output bảo đảm giống mọi phiên bản, logging level hay cấu hình. Hai dòng “initialized” và “started” có ý nghĩa khác nhau; application readiness sau runners cũng có thể là mốc riêng.

Kiểm chứng thực tế bằng cả:

1. Startup process exit code / exception / structured logs.
2. Cổng/bind address đang lắng nghe trên đúng PID.
3. HTTP request vào Controller hoặc endpoint health.
4. Actuator readiness (nếu có) thay vì chỉ TCP connect.
5. Version, profile và externalized config thực đang áp dụng.

Không mở debug log chứa toàn bộ Environment/JVM system properties ra môi trường tập trung không được phép; dữ liệu có thể chứa secret.

## 18. Cấu hình HTTP server bằng application.properties

Thay vì tự viết `new Tomcat()`, Spring Boot thường cho phép cấu hình thông qua những thuộc tính ngoại vi, ví dụ:

~~~properties
server.port=8080
server.address=127.0.0.1
server.servlet.context-path=/orders
server.tomcat.threads.max=200
server.tomcat.max-connections=5000
server.tomcat.accept-count=200
~~~

Các giá trị chỉ là **ví dụ** để diễn giải cơ chế; không phải gợi ý tuning mặc định cho mọi service. Các tên property được minh họa theo Spring Boot 3.x; khi dùng Boot 4.x hoặc một nhánh khác, phải kiểm tra configuration metadata của phiên bản thực tế.

Ý nghĩa:

- `server.port`: cổng lắng nghe của embedded server.
- `server.address`: network address để bind (ở ví dụ chỉ loopback).
- `server.servlet.context-path`: Context path của Servlet application.
- `server.tomcat.threads.max`: giới hạn worker threads liên quan Tomcat pool phù hợp.
- `server.tomcat.max-connections`: giới hạn connections theo Connector.
- `server.tomcat.accept-count`: yêu cầu TCP listen backlog (không phải Java Executor queue).

Nếu có `server.servlet.context-path=/orders`, Controller mapping `/hello` được truy cập qua `/orders/hello`. Đừng đưa `/orders` thêm một lần vào `@GetMapping` nếu không có chủ ý.

**Lưu ý:** `server.address=127.0.0.1` phù hợp lab, nhưng trong Docker/Kubernetes, client hoặc Service ở namespace mạng khác có thể không kết nối được. Production cần bind theo topology, dùng firewall/network policy/ingress bảo vệ, không đơn giản mở tất cả ports ra Internet.

## 19. Externalized configuration và thứ tự ưu tiên

Spring Boot có nhiều nguồn cấu hình: file `application.properties`/`application.yaml`, profile-specific config, biến môi trường, system properties, command-line arguments, configuration data được import, và cơ chế tùy chỉnh của tổ chức.

Ví dụ một deployment có thể dùng:

~~~bash
java -jar orders.jar --server.port=9090
~~~

Hoặc cấu hình qua biến môi trường:

~~~bash
SERVER_PORT=9090 java -jar orders.jar
~~~

Trong mô hình Boot phổ biến, command-line property có độ ưu tiên cao hơn nhiều nguồn cấu hình như file `application.properties`. Tuy nhiên toàn bộ thứ tự precedence có thể phức tạp khi dùng imported config, test properties và các nguồn đặc biệt; không kết luận chỉ dựa trên một ví dụ.

Để xác minh cấu hình **đã áp dụng**, cần kiểm tra:

1. Artifact/image và deployment revision thực.
2. Active profiles trên process.
3. Environment, command-line và cấu hình runtime (không in secrets).
4. Port thực đang listen và URL HTTP nhận được response.
5. Factory/Connector đang có hiệu lực nếu dùng customizer.

Không đưa database password, API keys hoặc token qua command line rồi ghi nguyên vào application logs. Cấu hình cần được quản lý như runtime data có phân quyền, không gắn cứng vào JAR.

## 20. Profile và việc cùng JAR chạy nhiều môi trường

Một artifact có thể dùng nhiều profile:

~~~properties
# application.properties (cấu hình chung)
server.port=8080
~~~

~~~properties
# application-staging.properties
server.tomcat.threads.max=100
~~~

~~~properties
# application-production.properties
server.tomcat.threads.max=200
~~~

Chọn profile khi triển khai qua cơ chế được phê duyệt:

~~~bash
java -jar orders.jar --spring.profiles.active=staging
~~~

Ví dụ chỉ để giải thích cách profile ảnh hưởng đến cấu hình, không nên giữ mật khẩu production trong profile file đóng gói cùng JAR.

Một lỗi khó phát hiện: build artifact đã đổi nhưng Pod vẫn chạy profile khác với dự kiến. Hãy ghi nhận active profile và effective web server properties trong deployment metadata an toàn; không chỉ nhìn vào repository source.

Các profile không thay thế secrets management. URL DB, credential, certificate và trust material có lifecycle khác application code; cần mount hoặc secret source an toàn và có kế hoạch rotation.

## 21. Dùng WebServerFactoryCustomizer thay vì tạo Tomcat thứ hai

Khi cần tinh chỉnh Tomcat ngoài các `server.*` properties có sẵn, Spring Boot hỗ trợ `WebServerFactoryCustomizer`. Ví dụ cho Spring Boot 3.x:

~~~java
package com.example.orders;

import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class TomcatConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tomcatCustomizer() {
        return factory -> factory.addConnectorCustomizers(connector -> {
            connector.setProperty("maxKeepAliveRequests", "100");
        });
    }
}
~~~

Đây là ví dụ tùy chỉnh một property của Tomcat Connector, **không phải baseline performance** và không đảm bảo mọi Connector implementation hỗ trợ cùng thuộc tính. Phải kiểm tra API và property semantics của Tomcat/Boot version thực tế.

Cơ chế customizer cho phép Boot tiếp tục quản lý factory, lifecycle và port, tránh việc lập trình viên tự khởi tạo thêm một embedded Tomcat bằng `new Tomcat()` song song với server mà Spring Boot đang vận hành.

Nên ưu tiên property chính thức như `server.tomcat.*` khi nó đã giải quyết nhu cầu. Chỉ viết customizer khi cần cấu hình ở tầng API và đã có test kiểm chứng hiệu lực. Đừng dùng customizer để âm thầm override những cấu hình production mà vận hành không biết.

## 22. Định nghĩa ServletWebServerFactory bean riêng

Spring Boot có thể lùi auto-configuration nếu người dùng tự cung cấp `ServletWebServerFactory` bean. Ví dụ một ứng dụng muốn tạo factory tùy biến:

~~~java
package com.example.orders;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class ExplicitWebServerFactoryConfig {

    @Bean
    TomcatServletWebServerFactory servletWebServerFactory() {
        TomcatServletWebServerFactory factory =
                new TomcatServletWebServerFactory();
        factory.setPort(8080);
        return factory;
    }
}
~~~

Đây là lựa chọn có tác động lớn hơn customizer. Với một factory bean do người dùng khai báo, phải hiểu Boot vẫn áp dụng các customizers nào và thứ tự hiệu lực; đồng thời phải tránh có nhiều bean factory xung đột hoặc khiến auto-configuration không match như dự kiến.

Không tạo factory tùy biến chỉ để đổi port. Hãy dùng `server.port` trừ khi cần một cấu trúc server đặc biệt mà property chính thức không diễn đạt được.

Nếu ứng dụng đang ở Spring Boot 4 hoặc đã đổi các package APIs, ví dụ import của Boot 3 có thể khác. Kiểm tra version trước khi copy code.

## 23. Đăng ký Servlet riêng qua ServletRegistrationBean

Ngoài `DispatcherServlet` của Spring MVC, một ứng dụng có thể cần Servlet trực tiếp. Spring Boot cung cấp `ServletRegistrationBean`:

~~~java
package com.example.orders;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.boot.web.servlet.ServletRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.io.IOException;

@Configuration
class ExtraServletConfig {

    @Bean
    ServletRegistrationBean<HttpServlet> diagnosticsServlet() {
        HttpServlet servlet = new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest req,
                                 HttpServletResponse resp)
                    throws IOException {
                resp.setStatus(200);
                resp.setContentType("text/plain;charset=UTF-8");
                resp.getWriter().print("OK");
            }
        };
        return new ServletRegistrationBean<>(servlet, "/internal/diag");
    }
}
~~~

Chỉ dùng Servlet diagnostics trong mạng nội bộ được bảo vệ; ví dụ cố ý không trả environment, credentials hay thread dump. Nếu cần một endpoint đơn giản cho ứng dụng MVC, nhiều trường hợp chỉ cần `@RestController`.

Một Servlet đăng ký trực tiếp có URL mapping riêng; nó không bắt buộc đi qua `DispatcherServlet`. Tuy nhiên Servlet Filters mapping `/*` có thể vẫn chạy, tùy registration. Hãy kiểm tra chính sách Spring Security với endpoint này, đừng nghĩ một Servlet nằm ngoài DispatcherServlet sẽ tự được bảo vệ.

## 24. Đăng ký Filter qua FilterRegistrationBean

Các Filter của Jakarta Servlet là một phần trong Tomcat FilterChain trước khi tới Servlet mục tiêu. Ví dụ cách đăng ký:

~~~java
package com.example.orders;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.io.IOException;

@Configuration
class FilterConfiguration {

    @Bean
    FilterRegistrationBean<Filter> requestMarkerFilter() {
        Filter filter = new Filter() {
            @Override
            public void doFilter(ServletRequest request,
                                 ServletResponse response,
                                 FilterChain chain)
                    throws IOException, ServletException {
                chain.doFilter(request, response);
            }
        };

        FilterRegistrationBean<Filter> bean =
                new FilterRegistrationBean<>(filter);
        bean.addUrlPatterns("/*");
        bean.setOrder(10);
        return bean;
    }
}
~~~

Đây là Filter pass-through để minh họa registration và ordering; nó không ghi log hoặc thêm request attribute. Các Filters thực tế có thể xử lý authentication, security headers, request correlation và metrics.

**Tránh double registration:** nếu cùng Filter đã được đăng ký thông qua `FilterRegistrationBean` và một cơ chế Servlet component scan khác, nó có thể chạy hai lần hoặc gây conflicts. Cần xác định một nguồn registration có thẩm quyền.

Không đặt logic chặn authentication tự chế trong một Filter đơn lẻ mà bỏ qua security chain của framework; việc phối hợp Spring Security, dispatcher types, async/error dispatch và exception handling cần được thiết kế/kiểm thử theo threat model.

## 25. @ServletComponentScan và servlet annotations

Spring Boot có thể hỗ trợ Servlet component annotations như `@WebServlet`, `@WebFilter`, `@WebListener` trong ứng dụng embedded khi sử dụng `@ServletComponentScan` đúng cách:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.web.servlet.ServletComponentScan;

@SpringBootApplication
@ServletComponentScan
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Không đồng nhất `@ServletComponentScan` với Spring `@ComponentScan`. Một annotation dành cho Servlet container không nhất thiết trở thành Spring bean với cùng quy tắc injection.

Trong executable JAR và external WAR, cách discovery/Servlet annotations có thể khác nhau; với executable JAR, `@ServletComponentScan` là cơ chế thường dùng khi cần quét Servlet components. Khi porting WAR cũ, phải test Servlet/Filter/Listener mappings, load-on-startup, lifecycle và classloader compatibility.

## 26. Đường đi thực của một request và context path

Giả sử:

~~~properties
server.port=9090
server.servlet.context-path=/orders
~~~

Controller:

~~~java
@RestController
class CatalogController {
    @GetMapping("/catalog")
    String catalog() { return "catalog"; }
}
~~~

URL:

~~~text
http://127.0.0.1:9090/orders/catalog
                    |-----| |-----|
                     context  MVC mapping
~~~

Nếu thêm một Servlet registration `/internal/diag`, URL bên ngoài sẽ là `/orders/internal/diag`. Tomcat chọn Context theo context path trước; Filter chain và DispatcherServlet mapping sau đó mới chọn Servlet/Controller.

Khi bị HTTP 404, kiểm tra đúng thứ tự: upstream proxy path rewrite, `server.servlet.context-path`, servlet mapping, Spring MVC `@RequestMapping`/`@GetMapping`, HTTP method và security. Không sửa Controller khi lỗi thực ra do proxy strip/duplicate path.

## 27. Bind address và server.port=0

Spring Boot cho phép chọn cổng động để giảm xung đột trong integration tests:

~~~properties
server.port=0
server.address=127.0.0.1
~~~

Khi chọn cổng 0, OS cấp một cổng khả dụng và cổng hiệu dụng chỉ biết sau khi web server bind thành công.

Một bean có thể quan sát web server đã được khởi tạo bằng các APIs sự kiện phù hợp, ví dụ `WebServerInitializedEvent`, nhưng đừng đọc cổng từ một property tĩnh quá sớm trong constructor trước khi server khởi chạy.

Trong test Boot 3.x, `@LocalServerPort` thường được dùng với `@SpringBootTest(webEnvironment=RANDOM_PORT)` để inject cổng HTTP thực. Không mở cổng 0 trên production rồi mong load balancer tự tìm ra port nếu không có cơ chế service discovery.

## 28. WebServerInitializedEvent cho biết server thực đã có

Spring Boot phát sự kiện liên quan đến `WebServerInitializedEvent` khi một WebServer đã được initialize/start theo lifecycle. Có thể dùng nó để ghi lại port thực được cấp trong test hoặc khi `server.port=0`.

Ví dụ trong Spring Boot 3.x:

~~~java
package com.example.orders;

import org.springframework.boot.web.servlet.context.ServletWebServerInitializedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class WebServerPortLogger {

    @EventListener
    void onWebServerStarted(ServletWebServerInitializedEvent event) {
        int actualPort = event.getWebServer().getPort();
        System.out.println("Web server port: " + actualPort);
    }
}
~~~

Ở production, dùng logging framework thay vì `System.out` và không xuất lộ các thông tin nhạy cảm. Chú ý tên event/package khác nhau theo Spring Boot version.

Một deployment có management web server riêng có thể có **nhiều web server initialization events**; muốn ghi đúng cổng ứng dụng cần phân biệt context tương ứng. Sự kiện server initialized không có nghĩa tất cả `ApplicationRunner` đã hoàn tất hoặc readiness đã chuyển sang ACCEPTING_TRAFFIC.

## 29. Readiness và ApplicationAvailability

Spring Boot có khái niệm application availability. Về nguyên tắc:

- **Liveness:** ứng dụng có đang ở trạng thái có khả năng tiếp tục xử lý công việc nội tại?
- **Readiness:** ứng dụng có thể nhận traffic theo hợp đồng dịch vụ hay chưa?
- **Startup completion:** context refresh và các runners đã hoàn thành theo lifecycle Boot.

Sơ đồ:

~~~text
Application starting
      |
      v
Liveness not yet established / readiness refuses traffic
      |
Context refreshed; server initialized
      |
ApplicationStartedEvent
      |
Runners
      |
ApplicationReadyEvent
      |
ReadinessState.ACCEPTING_TRAFFIC
      |
      | shutdown signal / drain
      v
ReadinessState.REFUSING_TRAFFIC
      |
Web server shutdown
~~~

Các availability state và thời điểm chuyển có thể chịu sự chi phối bởi lifecycle/phiên bản Boot; không dùng một biểu đồ khái niệm để suy rằng mọi biến đã được đặt ngay khi JVM bắt đầu.

Một lệnh `curl http://localhost:8080/hello` trả 200 có thể xảy ra trước khi toàn bộ startup logic đã hoàn tất. Trên Kubernetes/Ingress, cần readiness probe dựa vào tín hiệu có ý nghĩa, thay vì dùng TCP socket check như bảo đảm nghiệp vụ.

## 30. Actuator health probes trong Servlet app

Khi cần readiness/liveness endpoints, thêm Actuator starter:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
~~~

Một cấu hình minh họa:

~~~properties
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
~~~

Trong cấu hình Boot 3.x phù hợp, có thể gọi:

~~~bash
curl -i http://127.0.0.1:8080/actuator/health/liveness
curl -i http://127.0.0.1:8080/actuator/health/readiness
~~~

Đường dẫn thực còn phụ thuộc Actuator base path, context path, security config, management context và version. Không mặc định hai URL trên tồn tại nếu Actuator chưa được bật hoặc nằm tại một management port khác.

Quan trọng:

- Liveness không nên luôn gọi database: DB outage có thể khiến tất cả Pod restart tạo thác lỗi.
- Readiness có thể phản ánh dependency thiết yếu, nhưng kiểm tra phải nhẹ, có timeout và tránh làm DB quá tải.
- Health endpoint không nên trả datasource URL, secrets, stack trace hoặc cấu hình nhạy cảm.
- Endpoint health/readiness không cần expose public; ingress/orchestrator có thể truy cập qua mạng nội bộ.

## 31. Management port riêng là một web server riêng

Spring Boot có thể tách management endpoints sang một port khác, ví dụ:

~~~properties
server.port=8080
management.server.port=9090
management.endpoints.web.exposure.include=health,info
~~~

Trong mô hình hỗ trợ, điều này có thể dẫn đến một management web context/server riêng, với connector và lifecycle tương ứng. Nó hữu ích để tách traffic quản trị khỏi public API, nhưng phải quan sát đúng hai đường đi.

Một rủi ro: quản trị port 9090 vẫn trả health 200 khi server chính trên 8080 không phục vụ traffic như mong đợi, vì chúng có thể dùng network/connector resources khác nhau. Do đó:

- Nếu chính sách yêu cầu probe trên đường chính, cấu hình additional health probe paths ở main port khi version hỗ trợ.
- Kiểm tra bằng request thực vào cổng ứng dụng bên cạnh Actuator probe.
- Bảo vệ management port bằng mạng/identity.
- Đừng nhầm management connector metrics với Tomcat HTTP connector của nghiệp vụ.

`management.server.port` khác với `server.port` nhưng không thay đổi mặc định Servlet mapping hay Controller path của ứng dụng chính.

## 32. Startup failure: lỗi có thể xảy ra ở giai đoạn nào?

| Giai đoạn | Lỗi điển hình | Dấu hiệu |
|---|---|---|
| Đọc config/profiles | File thiếu, property invalid, secret source lỗi | Không tạo được Environment/bean config |
| Web type/auto-config | Thiếu server factory, dependency xung đột | Servlet web server factory not found |
| Bean creation | Constructor/`@PostConstruct` ném exception | BeanCreationException/circular dependency |
| Tomcat Connector | Port đang bị process khác dùng, address không hợp lệ | BindException / PortInUseException |
| Tomcat Context | Servlet/filter registration hoặc classloader lỗi | Context startup failure |
| Database migration | Flyway/Liquibase hoặc DataSource lỗi | Startup phụ thuộc DB thất bại |
| ApplicationRunner | Runner ném exception hoặc treo | Context có thể đã refresh nhưng chưa READY |
| Readiness/routing | App chạy nhưng gateway gửi traffic quá sớm | 502/503/timeout từ edge |

Khi không thấy Connector bind, đừng tìm lỗi `@GetMapping` trước. Khi đã có HTTP 404, đừng mặc định Connector chưa start; có thể sai context path hoặc MVC mapping.

Một số server failure có thể bị framework log theo thứ tự nhiều exceptions. Hãy đọc root cause và context do Spring Boot failure analyzer cung cấp, không chỉ dòng cuối của stack trace.

## 33. PortInUseException và lỗi bind cổng

Một trong những lỗi phổ biến là có process khác lắng nghe trên cổng đã cấu hình:

~~~text
Configured:
  server.port=8080

Actual:
  Another process already listens on port 8080

Result:
  Tomcat Connector fails to bind
  Application startup fails
~~~

Trên Linux, các lệnh chỉ đọc tham khảo:

~~~bash
ss -ltnp '( sport = :8080 )'
ps -eo pid,comm,args
~~~

Trên Windows có thể dùng công cụ quản trị socket/process tương ứng theo quyền. Không tự kill mọi process chiếm 8080 khi chưa xác minh owner, service hoặc hệ thống khác đang dùng cổng.

Cách xử lý:

1. Xác minh cổng hiệu dụng: có property/env/CLI override không?
2. Xác định PID/service đang listen cổng đó.
3. Nếu do replica/instance thừa, giải quyết lifecycle/deployment.
4. Nếu chỉ là integration test, dùng random port.
5. Nếu thay port, đồng bộ với proxy/Service/health probes.
6. Restart có kiểm soát và kiểm chứng server thật sự bắt đầu nhận HTTP.

Đừng coi việc app startup fail là tín hiệu nên tự động chuyển sang cổng tùy ý ở production, vì gateway/service discovery có thể vẫn trỏ tới cổng cũ.

## 34. Startup chậm: bean initialization hay Tomcat?

Tổng startup time có thể bao gồm rất nhiều việc ngoài tạo Connector:

~~~text
JVM process start
  |
Spring Environment/config import
  |
Component scanning / bean definitions
  |
Web server / Tomcat initialization
  |
JPA entity scanning / DataSource / DB migration
  |
Bean init callbacks
  |
ApplicationRunner / warm-up
  |
ApplicationReadyEvent
~~~

Thời gian kéo dài có thể do:

- Dependency resolution/config server hoặc secret manager chậm.
- Classpath lớn, reflection/scanning nhiều, jar resources.
- Bean khởi tạo trong constructor hoặc `@PostConstruct` gọi remote API.
- DataSource tạo connection hoặc migration DB chậm.
- Cache warm-up quá dài.
- Tomcat JSP/TLD scan trong ứng dụng có JSP.
- CPU throttling/GC/IO ở Pod.
- ApplicationRunner chạy synchronous workload.

Không kết luận “Tomcat khởi động chậm” chỉ vì dòng “Started application in 40 seconds”. Phải chia mốc Environment, context refresh, Tomcat init, bean init và runners để tìm đoạn thời gian tốn nhất.

## 35. Spring ApplicationStartup và startup instrumentation

Spring Framework có `ApplicationStartup` để giúp thu thông tin về các startup steps. Trong một cấu hình Boot 3.x phù hợp, có thể dùng `BufferingApplicationStartup`:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.core.metrics.buffering.BufferingApplicationStartup;

public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(OrdersApplication.class);
        application.setApplicationStartup(
                new BufferingApplicationStartup(2048));
        application.run(args);
    }
}
~~~

**Đây là biến thể entry point thay cho `main()` ban đầu, không tạo thêm file/class `OrdersApplication` cùng tên trong project thật.** Cần giữ `@SpringBootApplication` trên class entry point chính như ví dụ gốc.

Với Actuator và cấu hình thích hợp, startup data có thể được thu/truy xuất qua kênh quản trị phù hợp; không có nghĩa `/actuator/startup` tự xuất hiện công khai khi chỉ thêm dòng code trên.

Buffer có giới hạn; quan sát startup có overhead, dữ liệu có thể tiết lộ internal bean names/config. Không bật các diagnostic endpoints công khai và không coi startup instrumentation là benchmark throughput HTTP.

## 36. Bean initialization và lỗi “server đã start nhưng ứng dụng chưa READY”

Một tình huống minh họa:

~~~text
12:00:00 SpringApplication.run begins
12:00:02 Tomcat initialized
12:00:05 Spring context refreshed
12:00:05 ApplicationStartedEvent
12:00:05 ApplicationRunner begins remote warm-up
12:00:35 ApplicationRunner completes
12:00:35 ApplicationReadyEvent
~~~

Nếu proxy chỉ chờ port 8080 mở, nó có thể gửi request trước 12:00:35, trong lúc một dependency hoặc cache chưa sẵn sàng.

Các hướng giải quyết:

- Không đưa network traffic đến node trước readiness ACCEPTING_TRAFFIC.
- Giữ runner hữu hạn, có timeout và failure policy.
- Với warm-up kéo dài, cân nhắc chạy nền có readiness gate riêng.
- Chỉ đánh dấu ready khi các dependencies thiết yếu đã được xác minh.
- Đối chiếu proxy log và Spring startup events để giải thích các lỗi 503 đầu deployment.

Dữ liệu timeline là ví dụ học tập, không thể dùng như timing mặc định của Spring Boot.

## 37. Graceful shutdown: Spring Boot dừng Tomcat như thế nào?

Lúc ứng dụng nhận tín hiệu dừng, cần phân biệt **đóng Spring context**, **dừng cấp request mới**, **đợi request đang chạy** và **giải phóng Tomcat resources**. Spring Boot có cơ chế graceful shutdown trên các embedded web servers được hỗ trợ.

Ví dụ cấu hình rõ ràng:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

Đây là cấu hình minh họa với Spring Boot 3.x. Kiểm tra thuộc tính/default/behavior của bản Boot đang chạy; không giả định mọi phiên bản có cùng default graceful shutdown.

Chuỗi mong muốn:

~~~text
SIGTERM / application context close
          |
          v
Readiness -> refusing new traffic
          |
          v
Web server graceful shutdown phase
          |-- Stop admitting new work as supported
          |-- Allow bounded in-flight requests to complete
          |
          v
Stop managed Spring lifecycle beans
          |
          v
Tomcat stop/destroy and resource cleanup
          |
          v
JVM/process exits
~~~

Hành vi nhận request mới/keep-alive trong graceful shutdown có thể khác giữa các server implementations. Spring lifecycle timeout là giới hạn một pha dừng, không bảo đảm mọi HTTP client được phản hồi thành công nếu Pod bị `SIGKILL` hoặc upstream timeout ngắn hơn.

Một transaction DB đang chạy có thể bị gián đoạn nếu process chết; idempotency/retry correctness vẫn phải được thiết kế ở tầng nghiệp vụ. Graceful shutdown giúp giảm gián đoạn, **không thay thế** persistent storage hay distributed transactions.

## 38. Kubernetes và hệ thống điều phối phải phối hợp readiness/drain

Một rolling deployment điển hình:

~~~text
New Pod starts
   -> configuration and context refresh
   -> Tomcat initialized
   -> startup runners complete
   -> readiness = true
   -> load balancer routes traffic

Old Pod receives termination
   -> readiness = false / endpoint removal
   -> stop allocating new requests
   -> bounded in-flight drain
   -> graceful shutdown
   -> process terminated
~~~

Các tình huống cần xét:

- Readiness update có propagation delay qua Kubernetes Service/Ingress/LB.
- Proxy có thể còn giữ upstream keep-alive connections tới Pod cũ.
- Một WebSocket hoặc long-running HTTP stream có thể sống lâu hơn shutdown grace period.
- Container termination grace period có thể hết trước khi Spring Boot graceful shutdown hoàn tất.
- Nếu tất cả Pod rollout cùng lúc, backend có thể tạm hết năng lực xử lý.
- Nếu readiness phụ thuộc DB chung đang down, tất cả Pod có thể cùng bị đánh NOT_READY.

Không chỉ đặt `server.shutdown=graceful` rồi tuyên bố zero-downtime deployment. Phải kiểm thử request đang chạy, client retry, persistent session/connection behavior và điều kiện load balancer dừng gửi traffic.

## 39. Tomcat Connector/Executor vẫn quyết định khả năng phục vụ

Khi Spring Boot tạo embedded Tomcat, giới hạn tài nguyên không biến mất:

| Tầng | Cấu hình/metric cần kiểm tra |
|---|---|
| Connector | Port, address, maxConnections, acceptCount |
| Worker pool/Executor | Busy threads, max threads, queue semantics |
| Servlet processing | Sync/async, long requests, FilterChain |
| JVM | CPU, heap, GC pause, native buffers và FD |
| JDBC pool | Active/idle/waiters, max pool size, timeout |
| Reverse proxy | Pending requests, upstream connections, retries |
| HTTP/2/WebSocket | Streams, long-lived connections, memory |

`server.tomcat.threads.max` không tăng database throughput khi worker đang chờ JDBC connection. `server.tomcat.accept-count` liên quan TCP accept backlog, không phải số HTTP requests xếp hàng trong Java.

Một request có thể chờ tại proxy trước khi Tomcat nhận nó. Vì vậy, khi p99 tăng, cần đặt edge latency, Tomcat busy threads và dependency waits trên cùng timeline.

## 40. Spring Boot executable JAR khác WAR trên external Tomcat

Trong mô hình executable JAR, Spring Boot tạo embedded Tomcat từ `ServletWebServerFactory`. Với mô hình WAR chạy trên **Tomcat độc lập**, server đã tồn tại và do container quản lý.

Một cấu trúc cho WAR theo các phiên bản Boot hỗ trợ có thể dùng `SpringBootServletInitializer`:

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

Đây là pattern minh họa của Spring Boot 3.x. Build phải chọn WAR packaging, xử lý Tomcat starter scope phù hợp (ví dụ provided trong cấu hình truyền thống) và tương thích Servlet API/JDK của **external Tomcat**.

Trong tình huống Servlet container đã tồn tại, Spring web application context được khởi tạo/đính kèm theo cơ chế do container điều phối. Không mặc định mỗi WAR sẽ gọi `new Tomcat()` hay mở một Connector thứ hai.

Khi chuyển từ JAR sang WAR, phải kiểm tra context path, classloader và `WEB-INF/lib`. Một dependency Tomcat implementation bị đóng vào WAR sai cách có thể xung đột với container của server.

## 41. Spring WebFlux có thể không tạo Tomcat

Nếu dự án dùng `spring-boot-starter-webflux` với Reactor Netty, cơ chế startup khác với Servlet MVC:

~~~text
SpringApplication.run
     |
 ReactiveWebServerApplicationContext
     |
 ReactiveWebServerFactory
     |
 Reactor Netty WebServer (if selected)
     |
 HttpHandler / WebFlux handler chain
~~~

Trong mô hình WebFlux reactive thuần, không có `DispatcherServlet` làm front controller của Spring MVC và cũng không nhất thiết có Servlet Context/`TomcatServletWebServerFactory`.

Một số hệ thống WebFlux có thể triển khai lên Servlet container tương thích, nhưng không nên áp sơ đồ Reactor Netty cho mọi app chỉ vì project có dependency `spring-webflux`.

Nếu cả MVC và WebFlux nằm trên classpath, việc Spring Boot chọn web application type cần được xác minh. Đừng chẩn đoán Reactor Netty request thread model bằng các thuộc tính `server.tomcat.*` khi app không hề chạy Tomcat.

## 42. Integration test RANDOM_PORT: kiểm tra cả Tomcat thật

Một `@WebMvcTest` thường kiểm tra Spring MVC slice với mock environment; nó không thay thế bài test Connector/embedded Tomcat startup. Để tạo **server thực** trong Spring Boot 3.x integration test, dùng:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpStartupTest {

    @LocalServerPort
    int port;

    @Test
    void helloEndpointWorksOverHttp() throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:" + port + "/hello"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals(
                "Hello from Spring Boot and Tomcat",
                response.body());
    }
}
~~~

Cần thêm `spring-boot-starter-test` ở test scope và giữ ứng dụng minh họa `HelloController` như mục 4. Nếu test profile có context path `/orders` hoặc Spring Security, phải sửa URL/auth/assertions theo hợp đồng. Không coi một đoạn test không khớp cấu hình runtime là lỗi Tomcat.

`RANDOM_PORT` dùng server trên cổng do OS chọn để tránh xung đột trong các bài test chạy song song. `@LocalServerPort` ở Boot 3.x inject cổng hiệu dụng; package annotation có thể khác với các bản Boot cũ/mới.

## 43. MOCK, DEFINED_PORT và NONE trong SpringBootTest

`@SpringBootTest` hỗ trợ nhiều kiểu môi trường test, trong đó:

| WebEnvironment | Ý nghĩa |
|---|---|
| `MOCK` | Web ApplicationContext theo kiểu mock nếu stack hỗ trợ, không nhất thiết chạy embedded HTTP listener |
| `RANDOM_PORT` | Khởi động server thật trên cổng ngẫu nhiên |
| `DEFINED_PORT` | Khởi động server thật theo `server.port` đã cấu hình |
| `NONE` | ApplicationContext không có web server |

Với `MOCK`, có thể test MVC bằng MockMvc mà không mở TCP socket. Điều đó tốt cho unit/slice testing, nhưng không chứng minh Tomcat Connector bind, TLS, servlet container startup hay request scheduling hoạt động.

Với `DEFINED_PORT`, các test song song có thể xung đột cổng hoặc vô tình gọi sang một instance khác. Với `RANDOM_PORT`, phải lấy cổng runtime thay vì hardcode 8080.

Một bộ test chất lượng nên có cả test nghiệp vụ nhanh và ít nhất một bài test end-to-end đi qua HTTP server thật cho các ranh giới quan trọng: filter registration, context path, security, encoding và xử lý error response.

## 44. Quan sát startup và request ở production

Một dashboard vận hành nên ghi:

- Application start duration và lần restart.
- Spring profile/deployment revision (không chứa secret).
- WebServerInitializedEvent hoặc port/bind hiệu dụng khi phù hợp.
- Readiness/liveness/health state theo timeline.
- Tomcat request count, error rate, HTTP p95/p99.
- Connector connections, thread utilization, queue khi có metric.
- JVM heap/native memory, CPU, GC pauses và container limits.
- JDBC/remote dependency latency, migration/warm-up thời gian.
- Proxy pending/upstream errors, TLS termination và route.
- Số requests đang chạy trong giai đoạn shutdown/draining.

Không suy rằng chỉ có một Tomcat Connector khi `management.server.port` khác application port. JMX/Actuator metric names có thể thay đổi theo Boot/Tomcat/exporter version; cần xác minh trên runtime thực và phân biệt counter/gauge.

Không mở Actuator toàn bộ bằng `management.endpoints.web.exposure.include=*` trên Internet. Health/metrics có thể chứa thông tin nội bộ và một số endpoints mang khả năng quản trị. Dùng security, network policy và permission phù hợp.

## 45. Bảng chẩn đoán sự cố startup

| Triệu chứng | Khả năng chính | Kiểm tra |
|---|---|---|
| Controller bean tồn tại nhưng không có port | `WebApplicationType.NONE`/REACTIVE hoặc không có factory | web type, classpath, conditions |
| Không tìm được `ServletWebServerFactory` | Thiếu dependency hoặc custom factory config sai | dependency tree, auto-config report |
| Port 8080 đang bị dùng | Process khác listen | OS socket/PID, `server.port` effective |
| Tomcat initialized nhưng request chưa chạy | Đang refresh/runners hoặc readiness chưa đạt | startup events, probe, logs |
| App started nhưng `/hello` 404 | Context path, MVC mapping hoặc proxy rewrite sai | `server.servlet.context-path`, route |
| HTTP 401/403 | Security Filter xử lý | filter chain, auth/authorization |
| Actuator health OK, main API timeout | Management port/connector riêng hoặc dependency path khác | test main port, proxy, threads |
| `@WebServlet` không nhận request | Thiếu component scanning/registration | `@ServletComponentScan`, registration bean |
| Filter chạy hai lần | Double registration | Filter bean/registration/annotations |
| Startup rất chậm | Bean initialization, DB migration, runner | startup steps, DB logs, profiles |
| Tomcat bind thất bại sau upgrade | Connector/config/JDK incompatibility | root cause, supported versions |
| Không graceful drain | Immediate shutdown, timeouts hoặc LB chưa drain | `server.shutdown`, phase timeout, ingress |
| Khởi chạy có hai servers | Custom `new Tomcat()` và Boot auto factory cùng tồn tại | main, beans, listening ports |
| Đã sửa YAML nhưng Pod vẫn dùng port cũ | Config precedence/revision chưa rollout | env/CLI, actual process, Pod revision |

Trình tự chẩn đoán: **classpath và WebApplicationType → SpringApplication/Environment → ApplicationContext → WebServerFactory → Tomcat Connector/Context → Servlet registrations → MVC routes → readiness/proxy → dependencies**.

Không vội sửa `@GetMapping` khi server chưa listen, và không tăng maxThreads khi nguyên nhân là database migration chưa hoàn tất.

## 46. Bài thực hành: quan sát các mốc khởi động

**Mục tiêu:** tự tạo một Spring Boot MVC application nhỏ, phân biệt thời điểm server khởi tạo với thời điểm application ready.

### Chuẩn bị

1. Tạo project Spring Boot 3.x/JDK 17 có `spring-boot-starter-web`.
2. Sử dụng `OrdersApplication`/`HelloController` của mục 4.
3. Thêm Actuator để có health/readiness theo cấu hình phù hợp.
4. Bật log startup có mức đủ dùng nhưng không lộ secret.
5. Chạy trong môi trường local/staging được phép, không cần truy cập database production.

### Kịch bản A — Startup bình thường

~~~bash
./mvnw spring-boot:run
curl -i http://127.0.0.1:8080/hello
~~~

Ghi thời điểm log Tomcat initialized, Tomcat started, Started OrdersApplication, ApplicationReadyEvent (nếu instrumented) và response của HTTP request.

### Kịch bản B — Đổi port/context path

~~~properties
server.port=9090
server.servlet.context-path=/orders
~~~

Kiểm tra `/orders/hello` trên 9090 trả 200; `/hello` trên 9090 không còn là đường đúng theo ví dụ. Không nhầm lỗi mapping với app chưa khởi động.

### Kịch bản C — Startup runner hữu hạn

Tạo runner có delay ngắn **chỉ trong lab** và đo chênh lệch giữa Tomcat initialization, `ApplicationStartedEvent` và `ApplicationReadyEvent`. Không thêm artificial delay vào production.

### Kịch bản D — Port bị chiếm

Khởi động một process test chiếm cổng 9090 (trong môi trường được phép), sau đó khởi động lại ứng dụng. Xem root cause và exit status; không cho app báo READY giả.

### Kịch bản E — RANDOM_PORT test

Chạy `HttpStartupTest` của mục 42, kiểm tra test thực sự dùng cổng runtime và HTTP request tới server thật. So sánh với `@WebMvcTest` để hiểu hai loại kiểm thử.

Kết quả mong đợi là một **timeline kiểm chứng** thay vì chỉ ảnh chụp màn hình endpoint 200.

## 47. Checklist rollout Spring Boot trên Tomcat embedded

**Xây dựng và cấu hình**

- Chọn Spring Boot/JDK/Tomcat versions tương thích, còn được hỗ trợ và đã vá.
- Không trộn `javax.servlet.*` và `jakarta.servlet.*` sai thế hệ.
- Xác nhận `spring-boot-starter-web` và web type đúng với kiến trúc.
- Chỉ có một nguồn ServletWebServerFactory có thẩm quyền.
- Dùng `server.*` properties cho cấu hình chuẩn, customizer cho nhu cầu đặc biệt.
- Đối chiếu actual port/context path/bind address sau rollout.
- Không nhúng credential, keystore secrets hoặc token trong artifact.

**Lifecycle và availability**

- Phân biệt context refreshed, Tomcat initialized, started và ready.
- Runners có timeout/giới hạn, không thực hiện batch job kéo dài vô hạn.
- Readiness bảo đảm traffic chỉ đến khi app sẵn sàng.
- Liveness không tạo restart storm khi DB chung down.
- Graceful shutdown và termination grace period đủ cho in-flight work.
- Có client retry/idempotency policy cho yêu cầu có side effects.

**Observability và bảo mật**

- Có startup/GC/JVM/Tomcat metrics và proxy end-to-end latency.
- Theo dõi port chính và management port riêng khi có.
- Không public JMX hoặc toàn bộ Actuator endpoints.
- Có security filters, TLS/forwarded header trust, body/header limits.
- Kiểm tra session/JNDI/data source và dependency capacity khi scale.
- Có canary/rollback và test HTTP thật trên artifact/container runtime.

## 48. Những hiểu lầm cần tránh

**“Spring Boot luôn sử dụng Tomcat.”** Sai. Web type và dependencies quyết định server, hoặc không có server.

**“Có @RestController thì tự mở port HTTP.”** Sai. Controller cần Servlet/DispatcherServlet và web server hoạt động.

**“Tomcat initialized nghĩa là application ready.”** Sai. Refresh và startup runners/readiness còn có mốc riêng.

**“Một bean Servlet tự động đi qua DispatcherServlet.”** Không nhất thiết. ServletRegistrationBean có mapping riêng.

**“Cứ dùng @ServletComponentScan là mọi @Component được quét giống nhau.”** Sai. Servlet component scanning và Spring component scanning có vai trò khác nhau.

**“server.port=0 là cổng 0 mà client sẽ gọi.”** Sai. OS chọn cổng thực tại runtime.

**“Actuator management health trả 200 chứng minh public API trên cổng chính ổn.”** Không luôn đúng khi management web server riêng hoặc đường mạng khác.

**“Đổi server.tomcat.threads.max chữa mọi timeout.”** Không. CPU, DB pool, proxy và queues có thể mới là bottleneck.

**“Có graceful shutdown là không mất request trong mọi tình huống.”** Không. Deadline, client timeout, process kill và nghiệp vụ cần được thiết kế riêng.

**“Boot JAR và WAR external Tomcat có cùng cơ chế tạo server.”** Sai. Embedded server factory khác container-managed WAR initialization.

## 49. Kết luận

**Spring Boot tạo và khởi động web server bằng cách kết nối vòng đời ApplicationContext với một WebServerFactory phù hợp.** Trong ứng dụng Spring MVC dùng Tomcat embedded, luồng thường đi từ `SpringApplication.run` tới `ServletWebServerApplicationContext`, auto-configure `TomcatServletWebServerFactory`, dựng các cấu trúc Tomcat/ServletContext và đăng ký `DispatcherServlet` cùng các Filters để tiếp nhận request.

Nhưng khởi tạo Tomcat không phải toàn bộ startup. Spring beans, Servlet lifecycle, startup runners, readiness và graceful shutdown vẫn có mốc riêng. Khi vận hành production, cần **xác minh server type, effective port/config, HTTP endpoint và health state**, đồng thời đo startup duration, worker/connection limits và dependencies. Hiểu đúng các mốc này giúp triển khai Spring Boot trên Tomcat an toàn, chẩn đoán chính xác các lỗi khởi động và giảm gián đoạn khi rolling release.
