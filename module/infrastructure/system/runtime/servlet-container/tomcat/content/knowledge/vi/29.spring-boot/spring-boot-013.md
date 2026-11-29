# Tránh nhầm thuộc tính Spring Boot với thuộc tính Connector gốc

Một dự án Spring Boot có thể chạy bằng `java -jar app.jar` với **Tomcat nhúng (embedded Tomcat)**, hoặc được đóng gói thành `.war` rồi triển khai lên **Tomcat độc lập**. Hai kiểu chạy này đều có Servlet, Connector và HTTP requests, nhưng **ai tạo Connector và đọc cấu hình của nó hoàn toàn khác nhau**. Đây là nguyên nhân của lỗi vận hành rất phổ biến: kỹ sư đặt `server.tomcat.threads.max=300` trong `application.yml`, redeploy WAR lên Tomcat độc lập rồi ngạc nhiên vì số request-processing threads vẫn theo `server.xml`.

Bài học thuộc chương **Spring Boot** của module kiến trúc và vận hành Apache Tomcat. Mục tiêu là phân biệt **thuộc tính Spring Boot** (được Spring Environment bind và auto-configuration chuyển thành cấu hình runtime) với **thuộc tính gốc của Tomcat Connector** (được Tomcat cấu hình qua `server.xml`, Java API hoặc JMX tùy thuộc thuộc tính). Bài cung cấp bảng ánh xạ, các ví dụ embedded/external WAR, các cạm bẫy về timeout/đơn vị/queue, cách customizer hoạt động, xác minh giá trị hiệu lực và bài lab so sánh hai mô hình.

**Phạm vi phiên bản:** Ví dụ cấu hình và Java API chính của bài dùng **Spring Boot 3.5** kết hợp **Tomcat 10.1**. Spring Boot 4.x dùng baseline Servlet/Jakarta EE mới và thường đi với **Tomcat 11**; tên property/API/default có thể thay đổi. Mọi cấu hình quan trọng cần đối chiếu với *Common Application Properties*, Javadoc và Tomcat Configuration Reference của phiên bản **đúng đang triển khai**.

> **Nguyên tắc:** Đừng hỏi “thuộc tính này có trong file cấu hình không?” trước khi xác định “**tiến trình nào tạo Connector và ai sở hữu nó?**”. Boot property không phải một alias XML tự động áp dụng được trong mọi mô hình triển khai.

## 1. Hai cơ chế cấu hình khác nhau

Trong ứng dụng embedded, Spring Boot tạo `TomcatServletWebServerFactory`, rồi factory cấu hình Tomcat và Connector từ các thuộc tính đã được bind trong `Environment`.

~~~mermaid
flowchart TD
    P["application.yml / environment / CLI"] --> B["Spring Boot Environment"]
    B --> C["ServerProperties / TomcatProperties"]
    C --> F["TomcatServletWebServerFactory"]
    F --> T["Embedded Tomcat"]
    T --> N["Connector + ProtocolHandler"]
    N --> R["HTTP requests"]
~~~

Với Tomcat độc lập, container thường được khởi động từ `$CATALINA_BASE/conf/server.xml`. WAR chỉ được nạp như một ứng dụng trong Context đã có.

~~~mermaid
flowchart TD
    X["server.xml / conf / Tomcat startup"] --> S["Standalone Tomcat Service"]
    S --> N["Connector + ProtocolHandler"]
    W["Spring Boot WAR"] --> A["Spring ApplicationContext / Servlet"]
    S --> A
    N --> A
    Y["application.yml in WAR"] --> A
    Y -. "Không tự thay đổi Connector gốc" .-> N
~~~

Hai mũi tên cấu hình này là **khác chủ sở hữu**. Mặc dù WAR vẫn tải được `application.yml` để cấu hình beans, database, logging hoặc nghiệp vụ, nó không tự tạo lại HTTP Connector do container bên ngoài quản lý.

## 2. Ma trận quyền sở hữu: ai quyết định thuộc tính?

| Hình thức chạy | Ai tạo HTTP Connector? | Nơi cấu hình chính | `server.tomcat.*` có tác động lên Connector? |
|---|---|---|---|
| Boot executable JAR, embedded Tomcat | Spring Boot/Tomcat factory | `application.yml`, Boot customizers | **Có**, với property được hỗ trợ |
| Boot executable WAR chạy bằng `java -jar` | Embedded runtime do Boot khởi tạo | Boot properties/customizers | **Có** khi đang chạy ở embedded mode |
| WAR deploy vào Tomcat độc lập | Tomcat container | `$CATALINA_BASE/conf/server.xml`, container setup | **Không trực tiếp** thay Connector của container |
| Nhiều WAR trong cùng Tomcat độc lập | Tomcat container | Một hoặc nhiều Connectors do admin quản lý | Mỗi WAR không được tự thay chung Connector |
| Boot WebFlux với Reactor Netty | Netty, không phải Tomcat Servlet | `server.netty.*` và Netty customizers | Không áp dụng Tomcat properties |

**Không quyết định theo phần mở rộng file đơn thuần.** Một WAR có thể vừa hỗ trợ executable mode vừa deploy vào external container; phải biết **cách process đang được khởi chạy**.

### 2.1. Tình huống thực tế

Một hệ thống có:

- `orders.jar` trong container OCI chạy bằng `java -jar`: Boot tạo embedded Connector.
- `billing.war` trong `/opt/tomcat/webapps`: external Tomcat tạo Connector.
- Reverse proxy ở ngoài cùng terminate TLS và chuyển HTTP tới các ứng dụng.

Nếu cả hai đội thêm `server.port=9090` trong file của ứng dụng, `orders.jar` có thể đổi cổng embedded, còn `billing.war` không tự làm external Tomcat đổi cổng. Với `billing.war`, admin phải chỉnh Connector/container binding hoặc route LB theo đúng kiến trúc.

## 3. Spring Boot property là gì?

Spring Boot dùng `Environment`, `ConfigurationProperties` và auto-configuration để bind giá trị có cấu trúc, ví dụ:

~~~yaml
server:
  port: 8080
  tomcat:
    threads:
      max: 180
      min-spare: 16
    max-connections: 4000
    accept-count: 120
~~~

Các key như `server.tomcat.threads.max` là **API cấu hình của Spring Boot**, không phải tên field được Tomcat XML parser tự hiểu.

### 3.1. Tomcat Connector attribute là gì?

Trong external `server.xml`, một Connector có thể viết:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="180"
           minSpareThreads="16"
           maxConnections="4000"
           acceptCount="120" />
~~~

Các attribute như `maxThreads` hoặc `acceptCount` thuộc **Tomcat Connector/ProtocolHandler API**; không có namespace `server.tomcat.` trong XML.

### 3.2. Vì sao tên không giống hoàn toàn?

Spring Boot tổ chức cấu hình theo những nhóm có ý nghĩa về mặt ứng dụng: `server.tomcat.threads.max`, `server.tomcat.accesslog.enabled`, `server.servlet.session.*`. Tomcat tổ chức theo các components `Connector`, `Host`, `Context`, `Valve`, `Engine` và `Executor`.

Một Boot property có thể:

1. Được ánh xạ gần trực tiếp tới một Connector attribute.
2. Được bind vào một Java object/component khác, không phải Connector.
3. Trừu tượng hóa nhiều thao tác cấu hình.
4. Không có thuộc tính Connector 1–1.
5. Chỉ được áp dụng khi một embedded server factory thực sự được khởi tạo.

Vì thế không thể tự tạo property tùy ý theo quy tắc “đổi camelCase thành kebab-case rồi thêm `server.tomcat`”.

## 4. Bảng đối chiếu thuộc tính phổ biến

Các mục sau dựa trên **Spring Boot 3.5 và Tomcat 10.1**; kiểm tra version cụ thể trước khi sử dụng.

| Spring Boot (embedded) | Tomcat Connector/Component | Ý nghĩa | Bẫy thường gặp |
|---|---|---|---|
| `server.port` | `Connector port` | Cổng server HTTP mặc định | WAR external không đổi cổng host |
| `server.tomcat.threads.max` | `maxThreads` | Trần worker threads của Connector nội bộ | Shared Executor/virtual threads có thể làm giới hạn này không hiệu lực |
| `server.tomcat.threads.min-spare` | `minSpareThreads` | Số worker idle tối thiểu | Không phải “min concurrent requests” |
| `server.tomcat.max-connections` | `maxConnections` | Trần connections xử lý | Không phải số requests/giây |
| `server.tomcat.accept-count` | `acceptCount` | Backlog connection do OS quản lý | OS có thể thay đổi cách áp dụng |
| `server.tomcat.connection-timeout` | `connectionTimeout` | Chờ initial request line sau accept | Không phải thời hạn xử lý business request |
| `server.tomcat.keep-alive-timeout` | `keepAliveTimeout` | Chờ request tiếp theo trên keep-alive | Khác timeout JDBC và proxy |
| `server.tomcat.max-keep-alive-requests` | `maxKeepAliveRequests` | Giới hạn số request trên connection | Không phải throughput cap |
| `server.tomcat.max-http-form-post-size` | `maxPostSize` và form parsing semantics | Giới hạn dữ liệu form body được Tomcat parse | Không thay `spring.servlet.multipart.max-file-size` |
| `server.tomcat.max-swallow-size` | `maxSwallowSize` | Dữ liệu Tomcat nuốt bỏ khi upload bị hủy | Không phải max upload size |
| `server.tomcat.accesslog.enabled` | `AccessLogValve` được tạo/bật | HTTP request access log | Không phải `logging.level.*` |
| `server.tomcat.accesslog.pattern` | `AccessLogValve.pattern` | Định dạng access log | Không nên log secrets, query có PII |
| `server.servlet.context-path` | Context path | Đường dẫn Context của embedded app | External WAR path theo deploy/context config |
| `server.forward-headers-strategy` | ForwardedHeaderFilter/RemoteIpValve theo strategy | Đọc forwarded headers từ proxy | Không tin header client ngoài trust boundary |

**Lưu ý:** Bảng thể hiện mục tiêu cấu hình tương ứng, không hứa Boot gọi một setter cố định cho mọi version/protocol. Kiểm tra **runtime effective state** thay vì chỉ so tên.

## 5. Bốn cấp cấu hình không được trộn lẫn

Cùng một hệ thống có thể cần cấu hình ở nhiều lớp:

| Lớp | Ví dụ | Owner |
|---|---|---|
| Ứng dụng Spring | `spring.datasource.hikari.maximum-pool-size`, `spring.mvc.*` | Spring Boot và thư viện |
| Embedded web server | `server.tomcat.threads.max`, `server.port` | Spring Boot khi tạo Tomcat |
| Standalone Tomcat | `server.xml` `Connector maxThreads`, `Engine`, `Host` | Container administrator |
| Infrastructure | LB idle timeout, Kubernetes Service port, ingress body size | Platform/network team |

Một thay đổi ở lớp này không nhất thiết làm lớp kia đổi:

- Tăng Tomcat `maxThreads` không mở rộng Hikari connection pool.
- Tăng Hikari pool không tăng Connector accept backlog.
- Tăng `server.tomcat.max-http-form-post-size` không làm ingress nhận file lớn hơn.
- Đổi `server.port` không sửa Kubernetes Service targetPort khi platform cấu hình sai.
- Đổi reverse proxy timeout không sửa Servlet xử lý business code lâu hơn.

### 5.1. Ví dụ bộ ba timeout

~~~text
Client timeout:         3s
Reverse proxy timeout:  5s
Tomcat connectionTimeout: 20s
DB query timeout:       30s
~~~

Các số này áp dụng cho **những sự kiện khác nhau**. `connectionTimeout=20s` ở Tomcat không có nghĩa client sẽ chờ tối đa 20 giây cho một SQL query; client có thể ngắt sau 3 giây và application vẫn tiếp tục xử lý nếu không có cancellation/deadline phù hợp.

## 6. Một mẫu application.yml cho embedded Tomcat

Ví dụ dành riêng cho **Spring Boot 3.5 + embedded Tomcat 10.1** trong lab:

~~~yaml
server:
  port: 8080

  tomcat:
    threads:
      max: 180
      min-spare: 16
    max-connections: 4000
    accept-count: 120
    connection-timeout: 20s
    keep-alive-timeout: 10s
    max-keep-alive-requests: 100

    accesslog:
      enabled: true
      directory: logs
      prefix: requests
      suffix: .log
      pattern: '%h %l %u %t "%r" %s %b %D'

spring:
  application:
    name: orders-api
~~~

**Đây là giá trị minh họa**, không phải khuyến nghị tối ưu cho production. Chỉ đo đạc và chấp nhận cấu hình khi hiểu load profile, CPU, database pool, GC và resource limits.

### 6.1. Điều kiện để mẫu có hiệu lực

- Ứng dụng chạy ở **Servlet web application** chứ không phải reactive Netty hoặc non-web mode.
- Embedded Tomcat là server được chọn bởi dependencies/auto-configuration.
- Version Boot hỗ trợ các keys này.
- Không có property source hoặc Java customizer ghi đè chúng.
- Không dùng virtual threads/shared Executor khiến thread setting bị bỏ qua.
- Đang kiểm tra **Connector thật** phục vụ traffic, không phải một port management khác.

### 6.2. Đơn vị Duration

Boot 3.5 chấp nhận `Duration` kiểu `20s`, `500ms`, `1m` cho các property được khai báo kiểu Duration. Tomcat XML tương ứng `connectionTimeout="20000"` dùng **milliseconds**.

~~~text
Boot:   server.tomcat.connection-timeout=20s
Tomcat: connectionTimeout="20000"

Boot:   server.tomcat.keep-alive-timeout=10s
Tomcat: keepAliveTimeout="10000"
~~~

Không chuyển thẳng chuỗi `20s` vào XML nếu Tomcat attribute mong đợi integer milliseconds, cũng không viết `20000` trong Boot rồi mặc nhiên cho rằng đơn vị là giây. Tra docs/default unit của từng property.

## 7. Mẫu cấu hình external Tomcat (WAR deployment)

Nếu cùng Spring Boot application được đóng gói WAR rồi đặt vào một Tomcat độc lập, cấu hình Connector nằm ở **Tomcat host**:

~~~xml
<!-- Fragment trong $CATALINA_BASE/conf/server.xml -->
<Service name="Catalina">
    <Connector port="8080"
               protocol="HTTP/1.1"
               maxThreads="180"
               minSpareThreads="16"
               maxConnections="4000"
               acceptCount="120"
               connectionTimeout="20000"
               keepAliveTimeout="10000"
               maxKeepAliveRequests="100" />

    <!-- Engine/Host/Realm cấu hình đầy đủ theo server.xml hiện có -->
</Service>
~~~

Đây chỉ là fragment minh họa; không thay nguyên `server.xml` thật bằng một đoạn thiếu Engine/Host.

Trong WAR, `application.yml` vẫn có thể dùng cho database, beans, logging, feature flags, application auth và nhiều thuộc tính Servlet-side khác; nhưng **không thể từ WAR sửa an toàn Connector đang dùng chung với những ứng dụng khác**.

### 7.1. Trách nhiệm của hai nhóm

- **Application team:** phát hành WAR tương thích container, cấu hình beans/Servlet/security, giới hạn tài nguyên theo request.
- **Platform/container team:** quản lý Tomcat version, JVM, Service/Connector/Executor, TLS, AccessLogValve, JNDI, lifecycle và reverse proxy.

Sửa XML Connector trên external Tomcat ảnh hưởng **mọi webapp dùng chung Connector**. Cần đánh giá tác động, maintenance window và rollback.

## 8. WAR chạy bằng java -jar và WAR deploy external khác nhau

Một ứng dụng Spring Boot có thể đóng gói executable WAR:

~~~bash
# Dùng embedded server nếu WAR được xây hỗ trợ executable mode:
java -jar orders.war
~~~

Và cũng có thể triển khai:

~~~text
$CATALINA_BASE/webapps/orders.war
~~~

Cùng artifact nhưng **cơ chế khởi động khác**. Khi chạy `java -jar`, Spring Boot bootstraps embedded server; khi triển khai lên external Tomcat, container đã có server và gọi ứng dụng theo Servlet initialization contract.

Dấu hiệu cần kiểm tra:

- Process command line có `org.apache.catalina.startup.Bootstrap` hay `java -jar`?
- Tomcat `server.xml` có Connector mà các ứng dụng cùng dùng?
- Spring Boot application có tạo `ServletWebServerApplicationContext` embedded hay chỉ khởi tạo trong external ServletContext?
- Cổng HTTP đang listen thuộc process nào?
- Có nhiều WAR cùng server không?

**Không dùng tên file hoặc Maven packaging làm bằng chứng duy nhất** để chọn chỗ chỉnh `maxThreads`.

## 9. Không thể “dịch tự do” mọi Connector attribute sang Spring Boot

Cấu hình sai về đường dẫn property (không chỉ là khác kiểu chữ):

~~~yaml
server:
  tomcat:
    worker-threads: 300
    connection:
      timeout: 20s
    socket:
      so-timeout: 5000
~~~

Đừng tự đoán rằng `Connector.fooBar` sẽ trở thành `server.tomcat.foo-bar` hoặc `server.tomcat.socket.foo-bar`. Boot chỉ bind các property mà phiên bản đó hỗ trợ, và nhiều thuộc tính Connector không có ánh xạ 1–1. **Relaxed binding** có hỗ trợ camelCase/kebab-case/underscore cho cùng một property *đã tồn tại* (ví dụ `connectionTimeout` và `connection-timeout` ở cùng cấp), nhưng không sửa được **nhầm cấu trúc namespace** như `connection.timeout` thay cho `connection-timeout`.

### 9.1. Hai tài liệu cần đối chiếu

1. **Spring Boot Common Application Properties**: key được công bố, type, default và lưu ý.
2. **Tomcat Configuration Reference**: Connector/ProtocolHandler hỗ trợ attribute nào, protocol nào và đơn vị gì.

Nếu thiếu key Boot, embedded mode có thể dùng customizer theo API chính thức; external Tomcat phải cấu hình tại container. Trước khi viết code, cần xác nhận thuộc tính thuộc Connector, Context, Host, Engine hay Valve.

### 9.2. Key legacy sau upgrade

Tên `server.tomcat.max-threads` có trong một số ví dụ Spring Boot cũ; với Boot 3.5, tên được tài liệu hóa là **`server.tomcat.threads.max`**. Không mặc định Boot 3/4 vẫn hỗ trợ mọi alias cũ.

## 10. Thứ tự ưu tiên property: application.yml chưa chắc thắng

Spring Boot có nhiều property sources như file config, profile-specific config, environment variables, system properties và command-line arguments.

~~~yaml
# application.yml
server:
  tomcat:
    threads:
      max: 180
~~~

Nhưng lệnh chạy:

~~~bash
java -jar orders.jar --server.tomcat.threads.max=240
~~~

có thể làm Boot bind giá trị **240**, không phải 180, vì command-line property có ưu tiên cao hơn file cấu hình.

Trong môi trường container, một env var dạng:

~~~text
SERVER_TOMCAT_THREADS_MAX=240
~~~

cũng có thể được relaxed binding thành property tương ứng. Nên xác minh name mapping và source thực tế, không suy từ một dòng YAML.

### 10.1. Cách tìm override

- Có `application-prod.yml` hoặc profile nào active?
- Có `spring.config.import`, config tree, system property hoặc command line?
- Có `SPRING_APPLICATION_JSON` hoặc secrets injected?
- YAML indentation đúng namespace chưa?
- Boot version có hỗ trợ key này không?
- App là embedded hay external WAR?
- Customizer/third-party library có đổi Connector?
- Runtime thực sự dùng Connector/port nào?

**Tìm chủ sở hữu cuối cùng của giá trị**, không chỉ tìm chỗ người lập trình đã gõ.

## 11. Environment có giá trị không chứng minh Connector đã đổi

Đoạn code:

~~~java
String configured = environment.getProperty(
    "server.tomcat.threads.max");
~~~

có thể trả `"240"`. Điều đó chỉ chứng minh Spring Environment chứa cấu hình, **không chứng minh runtime Connector đang dùng 240 threads**.

Các lý do:

- Chạy WAR trong external Tomcat, Connector không do Boot tạo.
- Bật virtual threads hoặc shared Executor.
- Customizer ghi đè sau khi bind.
- Có thêm Connector khác/management port riêng.
- Server thực tế là Netty/Jetty.
- Property không được auto-configuration áp dụng vì điều kiện không thỏa.

Cần đo cả:

~~~text
Effective Spring Environment
          |
          v
Boot embedded factory / configuration path
          |
          v
Actual Tomcat Connector / ProtocolHandler / Executor
~~~

## 12. Embedded Tomcat: dùng customizer khi không có Boot property

Với **Spring Boot 3.5**, `TomcatServletWebServerFactory` hỗ trợ `addConnectorCustomizers` để tùy chỉnh một Connector thuộc embedded server.

Ví dụ thay giới hạn số HTTP headers (đúng attribute của Tomcat version phải được xác minh):

~~~java
package com.example.orders.config;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class EmbeddedTomcatConfig {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            connectorLimits() {

        return factory -> factory.addConnectorCustomizers(
            connector -> {
                // Attribute gốc của Tomcat, không phải key của Boot.
                connector.setProperty("maxHeaderCount", "100");
            }
        );
    }
}
~~~

Đây là ví dụ về **API customizer**, không phải giá trị chuẩn cần đặt cho mọi hệ thống.

### 12.1. Điều kiện hiệu lực

- Customizer chạy khi Boot tạo **embedded Tomcat**.
- Không sửa HTTP Connector của external Tomcat đang host WAR.
- Với nhiều Connectors, không giả định default customizer ảnh hưởng mọi Connector.
- Với Boot 4, packages/API có thể khác; đọc Javadoc đúng release.

### 12.2. Đừng đặt một giới hạn ở hai nơi

Nếu đã có `server.tomcat.threads.max` thì không nên thêm Java customizer set `maxThreads` chỉ để đạt cùng mục tiêu mà không có lý do; việc này gây khó kiểm chứng precedence. Khi bắt buộc, ghi rõ thứ tự cấu hình và đọc runtime state để xác minh.

## 13. Nhiều Connector không dùng chung mọi setting

Một embedded Tomcat có thể có default Connector và Connector thứ hai:

~~~java
Connector extra = new Connector(
    "org.apache.coyote.http11.Http11NioProtocol");
extra.setPort(9080);

// Cần cấu hình rõ constraints và TLS/proxy policy riêng.
// addAdditionalTomcatConnectors(...) được gọi qua factory.
~~~

Một Connector mới không nhất thiết tự nhận toàn bộ `server.tomcat.*` từ default Connector. Luôn kiểm tra:

- Cổng nào nhận production traffic?
- Port 8080/9080 có các timeouts, maxConnections, backlog nào?
- Có shared Executor không?
- Có vô tình mở HTTP plaintext ra public không?
- JMX metrics được xem thuộc đúng Connector không?

## 14. Shared Executor: maxThreads của Connector có thể bị bỏ qua

Tomcat có thể dùng `<Executor>` chung cho nhiều Connectors.

~~~xml
<Service name="Catalina">
    <Executor name="sharedWorkers"
              namePrefix="tomcat-shared-"
              maxThreads="240"
              minSpareThreads="20" />

    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="sharedWorkers"
               maxThreads="180" />
</Service>
~~~

Khi Connector được gắn một Executor, Tomcat docs cho biết giới hạn threads ở Connector **không được dùng**; phải quan sát Executor. Giá trị `maxThreads=-1` trong JMX của Connector có thể biểu thị Executor quản lý worker thay vì thiếu cấu hình.

### 14.1. Embedded cũng có thể chịu tác động

Dù `server.tomcat.threads.max=180` đã được bind, customizer hoặc cấu hình đặc biệt có thể tạo shared Executor. Không chỉ đọc Boot Environment; phải xác minh worker pool thực tế.

### 14.2. Không nhầm ba thread pools

~~~text
server.tomcat.threads.max
spring.task.execution.pool.max-size
spring.task.scheduling.pool.size
~~~

Hai nhóm `spring.task.*` dùng cho async tasks/schedulers trong ứng dụng Spring, không phải cùng một request worker pool của Tomcat.

## 15. Virtual threads: một nguyên nhân khác làm giới hạn threads không còn tác dụng

Với Java 21+ và Spring Boot hỗ trợ:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
~~~

Spring Boot 3.5 docs nói rõ `server.tomcat.threads.max` và `server.tomcat.threads.min-spare` **không còn tác động như thread-pool limits thông thường khi virtual threads được bật**.

Điều đó không có nghĩa:

- CPU tự tăng khả năng xử lý.
- JDBC pool có thêm Connection.
- Downstream HTTP service có thêm capacity.
- Mọi request đều có thể chạy vô hạn.
- Không cần timeout, cancellation hoặc bulkhead.

### 15.1. Vì sao thread model quan trọng?

Virtual threads có thể giảm chi phí của nhiều blocking tasks so với platform threads trong một số workload. Nhưng JDK version, code pinning, CPU, GC và dependency waits quyết định hiệu quả thật. Nếu 1.000 request virtual threads đều mượn từ một JDBC pool chỉ có 24 Connections, bottleneck vẫn là database.

### 15.2. Đừng dùng mỗi “busy thread count” để nghiệm thu

Khi dùng virtual threads, metric số platform threads không còn phản ánh trực tiếp requests in flight. Hãy đo p95/p99, throughput, active requests, DB pool waiters, CPU/GC và tình trạng virtual-thread pinning bằng JFR/tool phù hợp.

## 16. Timeout: cùng chữ “timeout” nhưng khác đồng hồ

| Property/attribute | Đang đợi điều gì? |
|---|---|
| Boot `server.tomcat.connection-timeout` | Connector đợi initial HTTP request line sau accept |
| Tomcat `connectionTimeout` | Tương ứng ở XML, đơn vị milliseconds |
| Boot `server.tomcat.keep-alive-timeout` | Đợi request tiếp theo trên keep-alive connection |
| Tomcat `keepAliveTimeout` | Tương ứng ở XML, đơn vị milliseconds |
| Servlet async timeout | Hạn cho Servlet async request |
| DB query/socket timeout | Hạn trong JDBC/network client |
| Reverse proxy read/idle timeout | Hạn ở phía proxy/upstream |
| Client timeout | Hạn chờ tại client |

### 16.1. Hiểu sai dễ gặp

> Đặt `server.tomcat.connection-timeout=5s` để hủy mọi request mất hơn năm giây.

Sai: `connectionTimeout` của Tomcat không phải **business request execution deadline**. Một request đã bắt đầu chạy code có thể mất 30 giây trong SQL dù connectionTimeout chỉ năm giây, tùy deadline ở client, proxy, app, DB và async API.

### 16.2. Keep-alive không phải max request duration

`keepAliveTimeout` liên quan thời gian idle giữa hai HTTP requests trên cùng connection. Nếu reverse proxy cố tái sử dụng upstream connection lâu hơn Tomcat cho phép, có thể phát sinh connection resets; cần phối hợp timeout/retry policy theo topology.

## 17. TLS: Boot server.ssl.* không tự cấu hình external Connector

Với embedded Tomcat, Spring Boot có các property `server.ssl.*`, ví dụ dùng keystore trong lab:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: classpath:lab-keystore.p12
    key-store-type: PKCS12
    key-store-password: REPLACE_USING_SECRET_SOURCE
~~~

Trong embedded mode, Boot cấu hình web server/Tomcat TLS components tương ứng.

Với **external Tomcat**, TLS Connector nằm trong `server.xml` và `SSLHostConfig`/certificate setup của container, hoặc được terminate tại ingress/LB. `server.ssl.enabled=true` trong WAR không tự tạo Connector HTTPS ở host.

**Không lưu password thật trong `application.yml` hoặc đoạn code được commit**. Chọn secret management theo platform policy.

### 17.1. TLS termination ở reverse proxy

~~~text
Browser --- HTTPS ---> Load balancer
                         |
                         +--- HTTP over private network ---> Tomcat
~~~

Public origin có thể là HTTPS dù Tomcat chỉ phục vụ HTTP nội bộ. Khi đó không nên bật thêm TLS tùy tiện trong embedded Boot chỉ để “đúng public URL”; cần thống nhất forwarded headers/trust boundary.

Nếu yêu cầu end-to-end encryption, cấu hình TLS riêng cho hop LB → Tomcat.

## 18. Forwarded headers: property Boot và trust của Tomcat/proxy

Spring Boot có `server.forward-headers-strategy`. Với embedded Tomcat, mode `native` có thể dùng cơ chế container như `RemoteIpValve`; mode `framework` dùng cơ chế của Spring Framework theo điều kiện hỗ trợ.

Ví dụ embedded sau reverse proxy tin cậy:

~~~yaml
server:
  forward-headers-strategy: native
~~~

Nhưng **không được tin mọi `X-Forwarded-For` hay `X-Forwarded-Proto` do client Internet gửi**.

Checklist:

- Có một trust boundary rõ giữa Internet và proxy tin cậy.
- Proxy normalize/overwrite forwarded headers.
- Cấu hình trusted/internal proxies đúng.
- Kiểm tra `request.getScheme()`, `isSecure()`, redirect URLs, cookie `Secure`.
- Với external WAR, container `RemoteIpValve`/Connector thuộc quyền quản trị host.
- Một lỗi ở proxy có thể tạo redirect loop dù `server.tomcat.*` không có vấn đề.

### 18.1. Context path cũng phụ thuộc deployment

`server.servlet.context-path=/orders` có ý nghĩa rõ trong embedded Servlet Boot app. Với external WAR, Context path do Tomcat deployment naming/Context descriptor quyết định; proxy rewrite public path có thể yêu cầu cấu hình khác. Không sửa `server.port` hoặc `context-path` trong WAR rồi kỳ vọng Container path tự đổi.

## 19. Access logs không phải JULI và không phải logging.level

Trong embedded Boot:

~~~yaml
server:
  tomcat:
    accesslog:
      enabled: true
      directory: logs
      pattern: '%h %l %u %t "%r" %s %b %D'
~~~

Boot có thể tạo `AccessLogValve` phục vụ access logs. **Đây không phải mức logging của ứng dụng**. Những cấu hình sau là tầng khác:

~~~yaml
logging:
  level:
    root: INFO
    org.springframework.web: DEBUG
~~~

| Loại log | Thông tin | Được cấu hình ở đâu? |
|---|---|---|
| HTTP access log | Method, path, status, duration, bytes | Boot `server.tomcat.accesslog.*` embedded hoặc Tomcat `AccessLogValve` |
| Application log | Exception, business events, trace IDs | Spring `logging.*`, framework/backend |
| Tomcat internal JULI log | Container lifecycle, connector/protocol errors | Container `logging.properties`/JULI hoặc integration |
| Reverse proxy access log | Client-facing request/response timing | Nginx/Apache/LB config |

### 19.1. Với external Tomcat

Muốn bật access log cho host/Context, dùng `AccessLogValve` trong cấu hình container. Một WAR có `server.tomcat.accesslog.enabled=true` không mặc nhiên gắn Valve vào Tomcat độc lập.

### 19.2. Không lộ thông tin nhạy cảm

Đừng ghi raw Authorization, Cookie, session IDs, query string chứa token hoặc request body vào access log vì mục tiêu latency. Log/metric phải có retention, redaction và quyền truy cập theo policy.

## 20. Form POST, multipart, swallow size và request headers

Tên “max-http-post-size” dễ khiến người vận hành hiểu sai vì có nhiều giới hạn ở các tầng khác nhau:

| Property | Vai trò |
|---|---|
| `server.tomcat.max-http-form-post-size` | Giới hạn dữ liệu form HTTP mà Tomcat tự parse |
| `server.tomcat.max-swallow-size` | Giới hạn bytes Tomcat nuốt bỏ cho upload/request đã hủy |
| `spring.servlet.multipart.max-file-size` | Giới hạn kích thước **mỗi file** của multipart theo Spring |
| `spring.servlet.multipart.max-request-size` | Giới hạn tổng multipart request theo Spring |
| `server.max-http-request-header-size` | Giới hạn kích thước request headers theo Boot/container hỗ trợ |
| Proxy `client_max_body_size`/tương đương | Giới hạn ở ingress, có thể chặn trước Tomcat |

Với Tomcat 10.1, `maxPostSize` không phải giới hạn chung cho **mọi** body của HTTP request; nó liên quan request body được Container xử lý để parse form parameters. Muốn giới hạn JSON body ở ứng dụng cần request limits, controller validation/proxy policy hoặc cách làm thích hợp khác.

### 20.1. Phân biệt lỗi theo tầng

Nếu upload lớn trả HTTP 413 tại reverse proxy, thay `server.tomcat.max-swallow-size` có thể không sửa được vì request **chưa tới Tomcat**. Nếu multipart limit của Spring thấp hơn Tomcat, lỗi có thể xuất hiện ở MultipartResolver. Cần log response owner, status và request/ingress metrics để tìm đúng tầng.

### 20.2. Đừng chỉ tăng giới hạn

Tăng upload/header size có thể gây heap/direct buffer pressure, slow-client DoS hoặc tốn disk. Luôn có upper bound, timeout, streaming và thử nghiệm backpressure.

## 21. Phân biệt JVM tuning với Tomcat property

Cấu hình JVM như:

~~~text
-Xms512m
-Xmx2g
-XX:MaxMetaspaceSize=512m
-XX:+HeapDumpOnOutOfMemoryError
~~~

là **JVM options**, không phải `server.tomcat.*`.

Với embedded JAR, JVM options áp dụng cho process chạy `java -jar`. Với external Tomcat, chúng áp dụng cho process container Tomcat (`setenv.sh`, systemd, container JVM arguments...). Một WAR không tự tăng `-Xmx` bằng `application.yml`.

Tương tự, `spring.datasource.hikari.maximum-pool-size` là cấu hình **database connection pool**, không phải `Connector.maxConnections`. Hai giới hạn phải được thiết kế cùng workload và DB capacity.

## 22. Cơ chế kiểm chứng đúng: Environment → Factory → Runtime

Có ba bằng chứng cần thu thập theo thứ tự:

1. **Nguồn cấu hình hiệu lực**: profile, command line, env, config files đã thực sự được nạp.
2. **Server ownership**: embedded Boot factory hay external Tomcat startup?
3. **Runtime value**: Connector/ProtocolHandler/Executor nào đang phục vụ port thật và các giới hạn của nó?

Ví dụ trong lab, trước tiên kiểm tra property hiệu lực bằng `Environment` hoặc Spring Boot Actuator endpoints được bảo mật. Sau đó kiểm tra runtime qua JMX hoặc instrumentation của container.

### 22.1. Spring Actuator env/configprops không phải chứng cứ cuối

Các endpoint như `/actuator/env` và `/actuator/configprops` có thể hỗ trợ tìm property sources/bound values, nhưng chúng **không khẳng định external Connector đã được chỉnh**.

**Không expose Actuator env/configprops ra public Internet.** Các endpoint có thể làm lộ cấu hình và metadata nhạy cảm; yêu cầu authentication, authorization, filtering/redaction và audit.

### 22.2. Kiểm tra Tomcat JMX

Các dạng ObjectName thường gặp:

~~~text
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
~~~

Tên cụ thể phụ thuộc Tomcat domain, port, protocol, Executor và JMX setup. Cần browse MBeans thật; đừng hardcode một tên và coi “không tìm thấy MBean” là không có Connector.

Các thông số nên so:

- Connector port, protocol handler và local listen address.
- `maxThreads` và/hoặc shared Executor max threads.
- `maxConnections`, connections currently open.
- Busy/current thread counts, nếu thread model hỗ trợ.
- Request count/error count/processing time.
- AccessLogValve có được gắn không?
- Configured vs effective timeout values (theo JMX/API nếu được expose).

Cần so trên **đúng process/node đang nhận traffic**, nhất là khi đang có nhiều replicas và rolling deployments.

## 23. Công cụ read-only để kiểm tra trong lab

Trước tiên xác minh **process và port**. Ví dụ trên Linux lab:

~~~bash
# Liệt kê JVM trong namespace hiện tại.
jcmd -l

# TCP listeners và PID nếu có quyền.
ss -lntp

# Gọi endpoint đã được phép trên staging.
curl --silent --show-error --include \
  http://127.0.0.1:8080/actuator/health
~~~

`ss` cho thấy cổng, không chứng minh `maxThreads=180` hoặc timeout đã áp dụng. Dùng JMX/runtime API để quan sát Connector/ProtocolHandler/Executor thật.

### 23.1. Kết hợp evidence

- Boot startup log có thể hiển thị embedded port, không hiển thị mọi attribute.
- External Tomcat logs cho thấy process, Service, Connector và WAR deployments.
- JMX cho thấy thread pool, requests/connections và shared Executor.
- Load test staging giúp quan sát hành vi khi chạm giới hạn nhưng còn phải đo CPU, DB, proxy.
- Chỉ log giá trị cấu hình **không nhạy cảm**; không log keystore password, auth headers hoặc secrets.

### 23.2. Đúng node đang phục vụ

Nếu có nhiều replicas, đừng so property Environment của pod A với JMX Connector của pod B. Thu instance ID, release và routing tương ứng.

## 24. acceptCount không phải hàng đợi business request vô hạn

Ba khái niệm Tomcat thường bị gộp:

1. `maxThreads`: số worker request processing của pool nội bộ khi được dùng.
2. `maxConnections`: connections đang được Connector quản lý.
3. `acceptCount`: backlog connection của OS khi đạt các ngưỡng; **không phải** hàng đợi Java task vô hạn.

~~~mermaid
flowchart LR
    C["Clients"] --> O["OS backlog / acceptCount"]
    O --> N["Connector / maxConnections"]
    N --> T["Worker threads / Executor"]
    T --> D["Database / downstream"]
~~~

Đây là sơ đồ khái niệm; chi tiết socket handling tùy Tomcat protocol handler và OS.

### 24.1. Cấu hình dễ gây hiểu sai

~~~yaml
server:
  tomcat:
    threads:
      max: 500
    accept-count: 5000
~~~

Không thể suy “hệ thống chịu 5.500 requests đồng thời” từ tổng hai số. Số sockets, idle keep-alive, requests in flight, worker threads, CPU, JDBC connections và OS backlog là những tài nguyên khác nhau.

Nếu DB pool chỉ 20 connections, tăng threads/backlog có thể làm latency p99 và timeout tăng mà goodput không đổi.

## 25. Các tầng có thể cắt request ở những thời điểm khác nhau

Ví dụ:

~~~text
Client timeout:                  5s
Reverse proxy upstream timeout: 10s
Tomcat connectionTimeout:       20s
Database query timeout:         30s
~~~

Nếu SQL chạy 15 giây, client có thể timeout sau năm giây; proxy đóng upstream sau 10 giây; JVM vẫn có thể tiếp tục xử lý đến khi query hoàn tất tùy cancellation policy. Không sửa tình huống này bằng việc tăng `server.tomcat.connection-timeout`.

### 25.1. Trình tự tìm đúng timeout

1. Xác định phase: accept, request-line parsing, body reading, keep-alive idle, app execution, JDBC, proxy, client.
2. Thu timestamps client/LB/Tomcat access log/tracing.
3. Xác định HTTP status và timeout do thành phần nào tạo.
4. Nếu request chưa vào Servlet, xem Connector, proxy, header/body limits.
5. Nếu đã vào controller, xem query/remote calls/executor/deadline.
6. Điều chỉnh đúng tầng, không đặt mọi timeout thành một con số.

## 26. Ma trận chẩn đoán “đặt property mà không có tác dụng”

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm chứng |
|---|---|---|
| `server.port=9000` nhưng WAR ở 8080 | External Tomcat quyết định port | Process startup và `server.xml` |
| `server.tomcat.threads.max=300` nhưng JMX 200 | External WAR, override, customizer | Ownership + Env + JMX |
| JMX Connector `maxThreads=-1` | Shared Executor | Xem Executor MBean |
| Bật virtual threads, threads.max không cap workload | Virtual thread model | JVM/JFR, runtime state |
| connection-timeout=5s nhưng controller chạy 30s | Sai loại timeout | Trace phase request |
| keepalive chỉnh mà proxy vẫn reset | LB idle timeout khác | Cả hai phía kết nối |
| accesslog.enabled=true nhưng không có log | External WAR, path, permissions | Valve và file placement |
| Form limit tăng nhưng upload vẫn 413 | Proxy/multipart limit | Xác định bên trả 413 |
| server.ssl.enabled trong WAR không có HTTPS | External Connector do host quản lý | Tomcat/LB TLS |
| Redirect HTTP sau LB HTTPS | Forwarded headers/trust sai | Proxy + RemoteIpValve |
| server.tomcat.* không tác dụng WebFlux | Reactor Netty không dùng Tomcat | Web server runtime |
| Customizer bean không chạy | External WAR/bean không tạo | Bootstrap model |
| Port 8080 đổi nhưng 9080 không đổi | Multiple connectors | Inventory/JMX |
| application.yml đã sửa nhưng runtime giá trị cũ | Profile/env/CLI precedence | Effective property sources |
| Sau upgrade values/default đổi | Boot/Tomcat version khác | Release notes/docs |

**Khi thiếu hiệu lực, dừng thêm key tùy đoán.** Truy từ property source tới runtime owner rồi mới thay đổi.

## 27. Bài lab 1: thay đổi Connector của embedded Tomcat

**Mục tiêu:** chứng minh Boot `application.yml` có thể cấu hình Connector do embedded server tạo.

Chuẩn bị Spring Boot **3.5** servlet application sử dụng embedded Tomcat, chỉ trên máy lab/staging.

### Bước 1 — Cấu hình

~~~yaml
server:
  port: 9080
  tomcat:
    threads:
      max: 48
      min-spare: 8
    max-connections: 512
    accept-count: 60
    connection-timeout: 15s
    keep-alive-timeout: 8s
~~~

Các giới hạn này chỉ minh họa để dễ quan sát, không phải production recommendation.

### Bước 2 — Khởi động và đo

~~~bash
java -jar orders-lab.jar
~~~

Ghi lại:

~~~text
Process command line:
Spring Boot version:
Tomcat version:
Active Spring profiles:
Embedded/External mode:
Connector port:
Connector maxThreads:
Connector minSpareThreads:
Connector maxConnections:
Connector acceptCount:
Connector timeouts:
~~~

Xác minh port 9080 bằng startup log và socket listener; xác minh worker limits bằng JMX/runtime instrumentation của process đúng.

### Bước 3 — Property precedence

Khởi động lại với:

~~~bash
java -jar orders-lab.jar --server.tomcat.threads.max=64
~~~

Nếu không có customizer override, giá trị runtime của default embedded Connector phải phản ánh 64 thay vì 48. Ghi screenshot/metrics đã redact và config version để tái lập.

### Bước 4 — Dọn lab

Dừng app, đóng cổng debug/JMX chỉ dành cho lab, xóa config secrets tạm và lưu kết quả dưới dạng không nhạy cảm.

## 28. Bài lab 2: WAR trên Tomcat độc lập

**Mục tiêu:** chứng minh giá trị Boot Environment có thể xuất hiện nhưng **không tự sửa external Connector**.

### Bước 1 — Chuẩn bị

- Tomcat 10.1 độc lập với HTTP Connector port 8080 và `maxThreads=80` được đặt trong lab `server.xml`.
- Một Spring Boot 3.5 WAR tương thích, triển khai theo quy trình Servlet của external container.
- Trong `application.yml` của WAR:

~~~yaml
server:
  port: 9999
  tomcat:
    threads:
      max: 999
~~~

### Bước 2 — Deploy và quan sát

Khởi động external Tomcat, triển khai WAR. Dự kiến:

~~~text
External Tomcat vẫn lắng nghe: 8080
External Connector maxThreads: 80

WAR Spring Environment có thể chứa:
  server.port = 9999
  server.tomcat.threads.max = 999

Nhưng hai giá trị không đổi port hoặc pool của
Connector bên ngoài đang do Tomcat quản lý.
~~~

Nếu kết quả khác, kiểm tra có thực sự chạy `java -jar` hay có custom container hooks không; không suy ownership chỉ từ extension WAR.

### Bước 3 — Thay đúng owner

Trong lab có quyền, sửa `maxThreads` ở external `server.xml`, thực hiện restart/change process thích hợp, xem JMX thực tế. Việc này ảnh hưởng các WAR khác dùng cùng Connector; không làm tùy tiện trên production.

## 29. Bài lab 3: shared Executor và virtual threads

Hai kịch bản **độc lập**:

### 29.1. External Tomcat shared Executor

- Cấu hình `Executor maxThreads=96`.
- Connector sử dụng `executor` đó và khai báo `maxThreads=40`.
- Quan sát Executor MBean, Connector MBean và actual busy workers.

Kỳ vọng `maxThreads` của Connector không còn là limit áp dụng cho shared pool. Đây không phải bug Spring Boot.

### 29.2. Embedded Boot virtual threads

Với Java 21+ và Boot 3.5, bật:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
server:
  tomcat:
    threads:
      max: 32
~~~

Trong lab cô lập, so sánh actual thread model, p95/p99, request in flight và saturation khi chạy workload blocking giả có giới hạn. Không kết luận tối đa 32 requests đồng thời chỉ vì property ghi 32.

Kiểm tra thời gian xử lý, JDBC pool/remote dependency và vấn đề pinning nếu cần. Dừng test ở ngưỡng an toàn, không gây tải lên dịch vụ không được phép.

## 30. Bài lab 4: phân biệt các timeout và giới hạn upload

Các thí nghiệm trên lab:

| Test | Thay đổi | Điều phải quan sát |
|---|---|---|
| Client gửi request line chậm | `connection-timeout` | Giai đoạn đợi request line, không phải controller |
| Idle keep-alive | `keep-alive-timeout` | Khi nào connection nhàn rỗi đóng |
| Controller xử lý chậm | Deadline/DB/client timeout | Không tự bị hủy bởi `connection-timeout` |
| Form-urlencoded body lớn | `max-http-form-post-size` | Tomcat form parsing limit |
| Multipart upload quá lớn | `spring.servlet.multipart.max-file-size` | Multipart limit của app |
| Proxy max body nhỏ | Ingress body limit | Có thể bị chặn trước khi vào Tomcat |

Ghi response status, server source, logs, thời gian và metric. Không phát malformed traffic vào production hoặc một dịch vụ bên thứ ba.

## 31. Bài lab 5: kiểm tra forward headers và HTTPS ở proxy

Topology lab:

~~~text
Browser -- HTTPS --> Proxy -- HTTP private --> Tomcat
~~~

Kiểm tra:

1. `server.forward-headers-strategy` trên embedded Boot; với external WAR kiểm tra Valve/config của Tomcat.
2. Browser nhận redirect `https://...` đúng, không bị vòng lặp HTTP ↔ HTTPS.
3. `request.getScheme()` và `isSecure()` có semantics đúng theo trust policy.
4. Cookie session có `Secure`, `HttpOnly` và `SameSite` phù hợp.
5. Gửi spoofed `X-Forwarded-Proto` trực tiếp từ một nguồn không tin cậy trong lab; bảo đảm nó không được app tin theo cách vượt trust boundary.
6. Kiểm tra Host headers/forwarded prefix không gây open redirect hoặc sai Context path.

Không mở external Connector ra Internet chỉ để thử forwarded headers; dùng lab proxy được cô lập và quyền kiểm thử rõ.

## 32. Mẫu báo cáo so sánh trước/sau

| Hạng mục | Embedded JAR | External WAR | Evidence |
|---|---|---|---|
| Process command line | `java -jar` | Tomcat `Bootstrap` | PID/command |
| Connector owner | Boot factory | Tomcat container | Runtime inspection |
| `server.port` effect | Có khi supported | Không quyết định cổng external | Listener/JMX |
| `server.tomcat.threads.max` effect | Có nếu thread model phù hợp | Không cấu hình Connector external | JMX/Executor |
| `server.tomcat.connection-timeout` | Boot chuyển sang embedded Connector | Config ngoài qua `connectionTimeout` | Runtime/timeout lab |
| `server.tomcat.accesslog.enabled` | Boot tạo config access log | Host/Context Valve quyết định | Runtime Valve/files |
| TLS ownership | `server.ssl.*` hoặc proxy | `SSLHostConfig` hoặc proxy | Effective listener |
| Context path | Boot Servlet property | Tomcat deployment/Context | HTTP routes |
| DB pool | Spring/JNDI theo app | Spring/JNDI theo app | Datasource metrics |

Báo cáo phải ghi **version**, **profile**, **deployment mode**, **node/port**, **giá trị cấu hình**, **giá trị runtime**, **kết quả HTTP test** và nhận định “đúng owner hay chưa”. Không ghi số đo giả vào kết quả production.

## 33. Runbook khi cấu hình Spring Boot “không hiệu lực”

### Bước A — Xác nhận sự cố

- Thu tên property, giá trị mong muốn, behavior thực tế, thời điểm và release.
- Xác định đang đo gì: socket listener, request workers, latency, access logs, redirects, TLS hay upload limit.
- Tách sự cố cấu hình khỏi performance bottleneck của JDBC, CPU, GC hoặc proxy.
- Đảm bảo test dùng đúng node/port/context.

### Bước B — Xác định ai tạo Connector

1. Xem process command line: `java -jar` hay Tomcat `Bootstrap`?
2. Xác định servlet embedded hay external WAR; không dựa chỉ vào packaging.
3. Kiểm tra Tomcat version, Spring Boot version và các dependency server.
4. Nếu WebFlux Netty, bỏ giả thuyết Tomcat Connector property.
5. Nếu external Tomcat, xác định admin/`CATALINA_BASE/conf/server.xml` và những WAR cùng dùng Connector.

### Bước C — Kiểm tra config source

1. Key có xuất hiện trong Common Application Properties phiên bản đó?
2. YAML indentation và Duration/size unit đúng chưa?
3. Profile nào active?
4. Có environment, CLI, system properties hoặc config import override?
5. Có embedded factory/customizer can thiệp không?
6. Có shared Executor/virtual threads hoặc Connector khác không?

### Bước D — Kiểm tra hiệu lực

1. Xem effective property trong Spring Environment (nếu cần, dùng Actuator đã bảo vệ).
2. Xem runtime Connector/ProtocolHandler/Executor bằng JMX/API.
3. Nếu cần, so sánh behavior ở lab cùng workload.
4. Đối chiếu network/proxy và JVM/container limits.
5. Ghi nguyên nhân là **wrong property**, **wrong owner**, **override**, **wrong thread model**, **multiple connectors** hay **wrong timeout layer**.

### Bước E — Sửa và nghiệm thu

- Chỉnh **một tầng sở hữu đúng** và dùng đúng property/attribute.
- Test staging, canary và rollback theo policy.
- Ghi runtime value trước/sau, latency/errors/throughput và side effects.
- Nếu sửa shared external Tomcat, đánh giá mọi WAR bị ảnh hưởng.
- Thêm automated regression check hoặc dashboard cho tình huống đã gặp.
- Không kết luận hoàn thành chỉ khi YAML “trông đúng”.

## 34. Đổi phiên bản Spring Boot/Tomcat có thể làm thay đổi tên và semantics

### 34.1. Spring Boot 3.5 và Tomcat 10.1

Đây là cặp phiên bản dùng làm cơ sở ví dụ trong bài. Spring Boot 3.5 công bố `server.tomcat.threads.max`, `server.tomcat.accept-count`, `server.tomcat.connection-timeout`, `server.tomcat.keep-alive-timeout`, các property access log và nhiều key khác.

Tomcat 10.1 có các Connector/ProtocolHandler attribute `maxThreads`, `acceptCount`, `connectionTimeout`, `keepAliveTimeout`, v.v. Java API customizer ví dụ ở mục 12 được viết theo package Boot 3.5.

### 34.2. Spring Boot 4.x và Tomcat 11

Spring Boot 4 nâng baseline Jakarta Servlet lên **Servlet 6.1** và mặc định dùng dòng **Tomcat 11** cho embedded Servlet container. Nhiều property tên quen thuộc vẫn tồn tại nhưng default, packages, deprecated settings, Servlet requirements và cấu trúc extension API cần kiểm tra lại.

**Không dùng Tomcat 10.1 standalone để deploy Spring Boot 4 WAR** chỉ vì cả hai đều thuộc Jakarta namespace; trước hết phải đáp ứng yêu cầu Servlet baseline của Boot release.

### 34.3. Một quy trình nâng cấp an toàn

1. Chốt version tuple: Java, Spring Boot, Tomcat embedded/external, Servlet API.
2. So sánh Common Application Properties của hai phiên bản.
3. Kiểm tra deprecations, renamed properties và Java imports.
4. Kiểm tra Reactor Netty/Jetty nếu server type thay đổi.
5. So sánh runtime default Connector settings, không đoán từ config cũ.
6. Chạy lab embedded và external WAR nếu hệ thống hỗ trợ cả hai.
7. Test HTTP keepalive, timeouts, header/form limits, access logs, TLS/forwarded headers.
8. Đánh giá performance và security regression.
9. Có rollback và release-specific runbook.

## 35. Các anti-pattern cần tránh

| Anti-pattern | Vì sao sai | Thay bằng |
|---|---|---|
| Thêm `server.tomcat.*` vào WAR rồi kỳ vọng đổi shared Tomcat | WAR không sở hữu Connector ngoài | Sửa external container theo change process |
| Tự bịa key từ XML camelCase | Boot không bind mọi Tomcat attribute | Tra property metadata/docs hoặc customizer |
| Dùng key Spring Boot 2 cũ không kiểm chứng | Rename/deprecation có thể thay đổi | Tra đúng release |
| Đọc Environment rồi nói runtime đã đổi | Value có thể không được áp dụng | JMX/Connector/Executor evidence |
| Tăng `maxThreads` để chữa DB pool exhaustion | Chuyển backlog sang JDBC | Đo DB waits/queries, set concurrency limits |
| Dùng `connectionTimeout` như deadline controller | Sai giai đoạn request | Business/DB/client/proxy timeout riêng |
| Bật virtual threads nhưng vẫn tin `threads.max` cap | Thread model đã đổi | Runtime metrics và backpressure |
| Không kiểm tra shared Executor | Connector attribute có thể bị ignored | Tune/observe Executor |
| Bật Boot access log trên external WAR | Valve ở container có owner khác | Host/Context AccessLogValve |
| Đặt keystore password thật trong YAML | Rò secrets qua repo/log | Secret manager/property source bảo mật |
| Tin mọi forwarded header từ Internet | Host/scheme spoofing | Trust proxy boundaries |
| Chỉ tăng upload limit ở Tomcat | Proxy/Spring multipart vẫn có trần | Kiểm tra toàn chuỗi |
| Xem PID/port của node khác | Sai evidence, false diagnosis | Correlate đúng node/release |
| Không có test sau upgrade | Default/API/property semantics có thể đổi | Regression tests và JMX validation |

## 36. Checklist trước khi áp dụng production

### Xác định owner

- [ ] Đã xác định embedded JAR, executable WAR hay WAR trong external Tomcat.
- [ ] Đã xác định Servlet Tomcat hay reactive Netty/Jetty.
- [ ] Boot version, Tomcat version và Servlet baseline phù hợp.
- [ ] Biết process, cổng, Context và Connector phục vụ traffic thật.
- [ ] Nếu external, đã xác định `CATALINA_BASE`, `server.xml` và các WAR dùng chung Connector.

### Property và units

- [ ] Key tồn tại trong Common Application Properties của Boot version đang dùng.
- [ ] Không tự đổi XML camelCase thành Boot kebab-case nếu chưa tra docs.
- [ ] Đã kiểm tra profile/config import/env/CLI override.
- [ ] Đơn vị `Duration` của Boot khác integer milliseconds ở Tomcat XML được hiểu đúng.
- [ ] Không nhầm `server.tomcat.threads.max` với `spring.task.execution.*`.
- [ ] Không nhầm `maxConnections`, `acceptCount` và `maxThreads`.
- [ ] Đã kiểm tra multiple Connectors, shared Executor, virtual threads.
- [ ] Không nhầm form POST, multipart, maxSwallowSize và proxy body limit.
- [ ] Đã phân biệt connectionTimeout, keepAliveTimeout, business/DB/proxy timeout.

### Security và vận hành

- [ ] TLS được cấu hình ở embedded Connector, external Tomcat hoặc proxy theo architecture thật.
- [ ] Forwarded headers chỉ được tin từ proxy được phép.
- [ ] Cookie path/secure/redirect không lỗi sau TLS termination.
- [ ] Không để credential/keystore password trong repo, startup log hoặc Actuator public.
- [ ] AccessLogValve/logging config thuộc đúng container và không ghi PII/token.
- [ ] JVM memory/GC options và JDBC pool được quản lý ở tầng riêng.

### Kiểm chứng

- [ ] Đã xác minh effective Spring property source.
- [ ] Đã xác minh **runtime** Connector/ProtocolHandler/Executor bằng JMX/API.
- [ ] Có test cho port, timeouts, header/body limits, access logs và health.
- [ ] Kiểm thử staging trên đúng version và workload.
- [ ] Có canary/rollback; thay đổi external Connector đã đánh giá tác động tất cả WAR.
- [ ] Monitoring p95/p99, errors, CPU/GC, busy threads và JDBC waits sau thay đổi.
- [ ] Có evidence trước/sau và người chịu trách nhiệm duyệt cấu hình.

## 37. Kết quả cần đạt sau bài học

Sau khi hoàn thành, người học có thể:

1. Giải thích Spring Boot property binding khác Tomcat Connector XML attributes thế nào.
2. Chỉ ra owner của Connector trong embedded JAR, executable WAR và external WAR.
3. Đọc bản đồ ánh xạ từ `server.tomcat.threads.max` sang `maxThreads` và các key tương tự.
4. Phân biệt `maxThreads`, `maxConnections`, `acceptCount`, keepalive và initial request timeout.
5. Hiểu rằng tên property không nhất thiết là camelCase → kebab-case.
6. Dùng `application.yml` đúng nơi và biết property source có thể override.
7. Tạo `TomcatServletWebServerFactory` customizer trong embedded Boot 3.5 khi thực sự cần.
8. Giải thích vì sao shared Executor/virtual threads làm thread-pool property không còn là giới hạn mong đợi.
9. Phân biệt cấu hình TLS, forwarded headers, AccessLogValve và upload limits ở các tầng khác nhau.
10. Kiểm tra Spring Environment **và** runtime JMX để có bằng chứng property hiệu lực.
11. Tự làm lab so sánh embedded Tomcat với WAR trong external container.
12. Thiết kế regression test và runbook khi nâng cấp Boot/Tomcat.

**Kết luận:** Cấu hình đúng không chỉ là viết đúng key. Bạn phải biết **ai sở hữu thành phần**, **property thuộc lớp nào**, **đơn vị/semantics của nó** và **giá trị thực tế đã được runtime áp dụng hay chưa**. Phân biệt rạch ròi Spring Boot properties với Tomcat Connector attributes giúp tránh tuning vô hiệu, giảm sự cố trong môi trường nhiều WAR và cải thiện khả năng vận hành production.

## Tài liệu tham khảo

- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/): `server.tomcat.*`, `server.ssl.*`, `server.forward-headers-strategy` và defaults.
- [Spring Boot 3.5 — Embedded Web Servers](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html): cấu hình embedded server, thêm Connectors và customizers.
- [Spring Boot 3.5 API — TomcatServletWebServerFactory](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/web/embedded/tomcat/TomcatServletWebServerFactory.html): `addConnectorCustomizers` và extension points.
- [Spring Boot 3.5 — Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html): Environment, profile, property precedence và relaxed binding.
- [Spring Boot 3.5 — SpringApplication / Virtual Threads](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html): `spring.threads.virtual.enabled` và hiệu lực thread-pool settings.
- [Spring Boot 4.0 — Common Application Properties](https://docs.spring.io/spring-boot/4.0/appendix/application-properties/): đối chiếu tên/default khi nâng cấp.
- [Spring Boot 4 — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Servlet baseline và embedded Tomcat 11.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `maxThreads`, `maxConnections`, `acceptCount`, `connectionTimeout`, `keepAliveTimeout` và form limits.
- [Apache Tomcat 10.1 — Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): shared Executor và thread limits.
- [Apache Tomcat 10.1 — SSL/TLS Configuration](https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html): TLS Connector/`SSLHostConfig`.
- [Apache Tomcat 10.1 — AccessLogValve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): access log và container Valves.
- [Apache Tomcat 10.1 — Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html): JMX và runtime verification.

