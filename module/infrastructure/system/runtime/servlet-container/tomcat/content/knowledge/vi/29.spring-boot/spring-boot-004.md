# Cấu hình server.* và đối chiếu tài liệu đúng phiên bản

Một dự án Spring Boot có thể được đóng gói thành executable JAR với **Tomcat embedded**, hoặc thành WAR chạy trong **Tomcat cài đặt bên ngoài**. Cùng một dòng cấu hình `server.port=9090` trong `application.yaml` có thể điều khiển HTTP port của Tomcat embedded nhưng **không** thay cổng của Connector được khai báo trong `$CATALINA_BASE/conf/server.xml` của Tomcat bên ngoài. Tương tự, một đoạn blog dùng `server.forward-headers-strategy` có thể đúng với Spring Boot 3.5 nhưng trong Spring Boot 4.2 đã có khóa thay thế. Nếu chỉ copy cấu hình từ một bài viết không ghi phiên bản, ứng dụng có thể khởi động mà không hoạt động đúng như mong đợi.

Bài học thuộc chương **Spring Boot**, trong module `RUNTIME_SERVLET_CONTAINER_TOMCAT`. Mục tiêu là hiểu cách Spring Boot ánh xạ nhóm **`server.*`** sang Servlet web server, Connector, Context, Session, TLS, forwarded headers, logging và shutdown của Apache Tomcat; đồng thời xây dựng một quy trình kiểm chứng **đúng phiên bản Spring Boot, Tomcat, JDK và kiểu triển khai** trước khi áp dụng vào staging/production.

**Quy ước phiên bản:** các ví dụ mặc định trong bài dùng **Spring Boot 4.2.0 + Tomcat 11.0.x + Jakarta Servlet 6.1**. Khi so sánh, dùng **Spring Boot 3.5.16 + Tomcat 10.1.x + Servlet 6.0**. Đây là hai nhánh được tài liệu Spring Boot chính thức ghi nhận tại thời điểm đối chiếu **28/11/2026**; không lấy thông số của một nhánh áp cho nhánh khác. Mọi port, timeout và thread count trong bài lab là giá trị minh họa, không phải tuning chung cho mọi hệ thống.

**Nguyên tắc then chốt:** trước khi đổi một property, trả lời bốn câu hỏi: **đúng property name ở phiên bản hiện tại chưa?**; **Spring Boot có thực sự sở hữu thành phần đó không?**; **nguồn cấu hình nào đang thắng khi khởi động?**; và **giá trị hiệu lực ở runtime đã được đo chưa?**

## 1. Từ Spring Boot property đến Tomcat runtime

### 1.1. Spring Boot không phải một servlet container thứ hai

Trong Spring MVC/Servlet stack, Spring Boot auto-configuration thường tạo và cấu hình một Tomcat embedded khi ứng dụng chạy dạng executable process với đúng starter. Tomcat vẫn chịu trách nhiệm:

- Socket/Connector accept, HTTP parsing, TLS và keep-alive.
- Thread/executor phối hợp thực thi request.
- Servlet container Context, Filter, Servlet và Session.
- Resource loading, JSP/WebSocket nếu dependency tương ứng có.
- Application lifecycle và access logs.

Spring MVC cung cấp DispatcherServlet, routing, controller, argument binding và tầng ứng dụng. Property `server.*` là cơ chế Spring Boot **gom các tùy chọn cấu hình** cho nhiều web servers thành interface cấu hình thuận tiện; nó không thay đổi bản chất Tomcat.

### 1.2. Luồng cấu hình ở chế độ embedded

```mermaid
flowchart TD
    A[application.yaml, env, CLI, config data] --> B[Spring Environment]
    B --> C[ServerProperties và TomcatServerProperties]
    C --> D[Auto-configuration / factory customizers]
    D --> E[TomcatServletWebServerFactory]
    E --> F[Tomcat Connector / Context / Engine]
    F --> G[HTTP request: Filter → DispatcherServlet → Controller]
```

Khi application context tạo embedded server, Spring Boot đọc và bind properties vào các cấu hình tương ứng, sau đó chỉnh các components của Tomcat. Một số settings khác vẫn phải truyền qua Java customizer nếu không có property được hỗ trợ.

### 1.3. Luồng triển khai vào external Tomcat

```mermaid
flowchart TD
    A[server.xml, context.xml, Tomcat service environment] --> B[External Tomcat Connector và Host]
    B --> C[Deploy WAR → Context]
    C --> D[SpringBootServletInitializer khởi tạo Spring context]
    D --> E[Spring MVC Filter / Servlet / Application beans]
    F[WAR application.yaml] --> D
```

Trong sơ đồ thứ hai, Connector/TLS/port/acceptCount/threads được quản lý bởi **external Tomcat**, không phải một `TomcatServletWebServerFactory` do WAR tạo. Một số Spring properties ở tầng ứng dụng hoặc servlet còn có tác dụng, nhưng không được suy rằng toàn bộ `server.*` đều điều khiển container bên ngoài.

### 1.4. Phân loại theo owner

| Đối tượng | Embedded Tomcat chạy bằng Spring Boot | WAR trên external Tomcat |
|---|---|---|
| HTTP listen port/address | Thường do `server.port`, `server.address` | External `server.xml` / service |
| Connector threads, connections | `server.tomcat.*` và customizer | External Connector/Executor |
| SSL của inbound Connector | `server.ssl.*` hoặc SSL bundle | External SSLHostConfig/keystore |
| Context root | `server.servlet.context-path` | Tên WAR/Context do container deploy |
| Spring MVC routing | `spring.mvc.*` | Spring MVC vẫn quản lý |
| App log levels | `logging.*` | Logging của app; Catalina/JULI riêng |
| Servlet session state | Servlet Manager và config app/container | External Context Manager và app |
| Servlet/JSP resource mappings | Spring Boot + Tomcat | WAR/context và container |
| Forwarded headers | Spring strategy hoặc container valve | Phối hợp Tomcat valve, Spring Filter và proxy |
| Shutdown Connector | Spring Boot server lifecycle | External Tomcat/container lifecycle |

**Chú ý:** đây là phân loại thực tế, không phải bảo đảm tuyệt đối rằng mọi property đều bị bỏ qua trong WAR. Khi có nghi vấn, đối chiếu auto-configuration condition/source code của đúng phiên bản và kiểm tra runtime.

## 2. Chọn đúng nhánh tài liệu trước khi cấu hình

### 2.1. Ma trận phiên bản quan trọng

| Hạng mục | Spring Boot 3.5.16 | Spring Boot 4.2.0 |
|---|---|---|
| Spring Framework | 6.2.x | 7.1.x |
| Java tối thiểu | 17 | 17 |
| Servlet container embedded mặc định thuộc Tomcat | Tomcat 10.1.x | Tomcat 11.0.x |
| Servlet specification | 6.0 | 6.1 |
| Jakarta namespace | `jakarta.servlet.*` | `jakarta.servlet.*` |
| Tài liệu properties chuẩn | `/spring-boot/3.5/appendix/application-properties/` | `/spring-boot/4.2/appendix/application-properties/` |
| Servlet webserver customizer class | Xem import theo Boot 3.5 API | Xem import theo Boot 4.2 API |
| Forwarded header strategy property | `server.forward-headers-strategy` | `server.request.header.forwarded.strategy` |
| Redirect context root option | `server.tomcat.redirect-context-root` | `server.tomcat.servlet.redirect-context-root` |
| `server.tomcat.remoteip.internal-proxies` | Regex trust pattern theo appendix | Có thể dùng CIDR list hoặc regex theo appendix |

**Không kết luận** “Boot 3.x chạy trên Tomcat 11” chỉ vì có thể thêm một dependency mới vào build. Bản Boot được quản lý theo BOM và API Jakarta Servlet tương thích mới là điều quyết định. Spring Boot 3.5 chính thức hỗ trợ embedded Tomcat 10.1; Spring Boot 4.2 hỗ trợ embedded Tomcat 11.

### 2.2. Spring Boot phiên bản nào đang thực sự chạy?

Có thể tìm từ những nguồn đã được phép trong chính dự án:

- Maven parent/plugin/BOM version.
- Gradle Spring Boot plugin và dependency management.
- Effective dependency tree/resolved runtime classpath.
- Startup banner/log hoặc actuator build/info nếu tổ chức cấu hình.
- Package metadata của executable JAR/WAR.
- Runtime classpath hoặc báo cáo Software Bill of Materials.

Không lấy số version từ trang docs mở gần đây nhất rồi giả định nó là version của ứng dụng. Nếu một build pin version khác với BOM, phải kiểm tra resolved dependencies thực tế.

### 2.3. Truy cập tài liệu theo đường dẫn có version

Dùng đường dẫn cố định:

```text
https://docs.spring.io/spring-boot/4.2/appendix/application-properties/
https://docs.spring.io/spring-boot/4.2/how-to/webserver.html
https://docs.spring.io/spring-boot/4.2/reference/web/servlet.html
https://docs.spring.io/spring-boot/4.2/reference/features/external-config.html

https://docs.spring.io/spring-boot/3.5/appendix/application-properties/
https://docs.spring.io/spring-boot/3.5/system-requirements.html

https://tomcat.apache.org/tomcat-11.0-doc/config/http.html
https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
```

Dùng `docs.spring.io/spring-boot/reference/...` **không pin version** có thể đưa tới tài liệu stable mới hơn so với app đang chạy. Tương tự, trang Tomcat 11 và Tomcat 10.1 có thay đổi defaults, APIs và đơn vị access logging so với Tomcat 9.

### 2.4. Phân biệt Spring Boot, Spring Framework và Tomcat docs

- **Spring Boot Common Application Properties:** property có tồn tại, description, default Spring Boot, binder type.
- **Spring Boot How-To:** phương pháp customizer hoặc ngoại lệ packaging.
- **Spring Boot API:** class/method/package chính xác để viết Java config.
- **Spring Framework docs:** DispatcherServlet, MVC mappings, filters và lifecycle.
- **Apache Tomcat Connector/Context docs:** low-level behavior và thuộc tính Connector.
- **Container/runtime docs:** Docker/Kubernetes, ingress/health/shutdown/ports.
- **Bản release notes + deprecated props:** property rename hoặc bỏ chức năng.

Một property có tên tương tự Tomcat attr nhưng không có trong Boot appendix **không tự động** được bind. Phải tìm owner hoặc dùng customizer hợp lệ.

### 2.5. Không copy mặc định của Tomcat làm mặc định Spring Boot

Ví dụ Tomcat 11 tài liệu mô tả `connectionTimeout` code default 60 giây, còn `server.xml` bản phân phối thường set 20 giây. Spring Boot embedded lại có quy trình riêng để xây Connector và có thể override. Muốn biết timeout thực tế cần kiểm tra Boot config và runtime Connector, không đơn giản chọn số từ một trong hai docs.

## 3. Cú pháp `server.*` và cách Spring bind giá trị

### 3.1. Cấu hình bằng YAML

Ví dụ **Spring Boot 4.2 embedded Tomcat**:

```yaml
server:
  port: 8088
  address: 127.0.0.1
  servlet:
    context-path: /orders
    session:
      timeout: 30m
      cookie:
        http-only: true
        same-site: lax
  tomcat:
    threads:
      max: 160
      min-spare: 16
    max-connections: 4096
    accept-count: 100
    connection-timeout: 20s
    keep-alive-timeout: 15s
    max-keep-alive-requests: 100
  compression:
    enabled: true
    min-response-size: 2KB
```

Đây là **cấu hình ví dụ lab**, không phải profile production được bảo đảm an toàn ở mọi workload. `address: 127.0.0.1` làm ứng dụng chỉ lắng nghe loopback trên máy đó, không phù hợp container nếu LB cần connect qua pod IP. `same-site: lax` cần xem chính sách session/auth/cross-site flows.

### 3.2. Dạng properties tương đương

```properties
server.port=8088
server.address=127.0.0.1
server.servlet.context-path=/orders
server.servlet.session.timeout=30m
server.servlet.session.cookie.http-only=true

server.tomcat.threads.max=160
server.tomcat.max-connections=4096
server.tomcat.accept-count=100
server.tomcat.connection-timeout=20s
server.tomcat.keep-alive-timeout=15s
server.tomcat.max-keep-alive-requests=100

server.compression.enabled=true
server.compression.min-response-size=2KB
```

Một Spring Environment có thể trộn nhiều sources nhưng nên thống nhất cách quản lý để tránh duplicate values và precedence khó hiểu.

### 3.3. Relaxed binding

Spring Boot hỗ trợ relaxed binding của configuration properties. Những ví dụ tương đương trong môi trường phù hợp:

```text
application.properties: server.tomcat.threads.max=160
application.yaml:       server.tomcat.threads.max (nested keys)
OS environment:         SERVER_TOMCAT_THREADS_MAX=160
Command-line option:    --server.tomcat.threads.max=160
```

Đối với environment variable mapping: đổi dấu chấm thành underscore, bỏ dash trong tên key và viết hoa. Các tên có digits/map/indexes cần theo quy tắc binder cụ thể, không áp regex đơn giản cho mọi property phức tạp.

### 3.4. Unit phải rõ ràng

Spring Boot binder hiểu các kiểu `Duration` và `DataSize` cho nhiều properties. Nên ghi unit:

```yaml
server:
  tomcat:
    connection-timeout: 20s
    keep-alive-timeout: 15s
  compression:
    min-response-size: 2KB
  servlet:
    session:
      timeout: 30m
```

Nếu để `connection-timeout: 20` hoặc `min-response-size: 2048`, unit mặc định phụ thuộc type/field và version. Đừng suy rằng mọi bare number là milliseconds hay bytes: đọc property appendix và binder docs của nhánh đó.

### 3.5. Giá trị âm và giá trị biên

Ví dụ:

- `server.port=0`: để OS chọn port ngẫu nhiên khi embedded server chạy, hữu ích cho integration test.
- `server.port=-1`: Spring Boot hỗ trợ chế độ không lắng nghe HTTP port nhưng có WebApplicationContext trong một số trường hợp.
- `server.tomcat.max-keep-alive-requests=-1`: không giới hạn số requests per connection theo tùy chọn.
- `server.tomcat.keep-alive-timeout=-1`: timeout vô hạn theo Tomcat/Boot documentation.

Không dùng những giá trị “đặc biệt” trong production khi chưa có mục tiêu, giới hạn tài nguyên và runbook.

### 3.6. Không phải mọi `server.*` đều dành cho Tomcat

| Namespace | Dành cho |
|---|---|
| `server.*` chung | HTTP server semantics được Boot abstraction hỗ trợ |
| `server.servlet.*` | Servlet application/Context/session/cookie |
| `server.tomcat.*` | Embedded Tomcat-specific settings |
| `server.jetty.*` | Jetty-specific; không cấu hình Tomcat |
| `server.netty.*` | Reactor Netty-specific; không cấu hình Servlet Tomcat |
| `server.reactive.*` | Reactive session/app semantics |
| `management.server.*` | Management/Actuator HTTP server trong mô hình được hỗ trợ |
| `spring.mvc.*` | Spring MVC DispatcherServlet và mappings |
| `spring.servlet.*` | Một số tiện ích Servlet như encoding/multipart theo phiên bản |
| `logging.*` | Application logging configuration |
| `spring.lifecycle.*` | Spring bean lifecycle/shutdown phases |

Việc một key nằm cùng `application.yaml` **không chứng minh** nó được consumer bởi đúng stack.

## 4. Port, bind address và application context path

### 4.1. `server.port` điều khiển cổng nào?

Ở embedded Tomcat:

```yaml
server:
  port: 9090
```

Tương ứng cổng HTTP connector của server chính. Giá trị mặc định được Spring Boot 4.2 document là `8080`. Một management HTTP connector tách riêng có thể dùng `management.server.port`.

Ở WAR external Tomcat: muốn đổi port phải thay Connector ở `server.xml` hoặc cấu hình container tương đương, không chỉ sửa `application.yaml`.

### 4.2. `server.address` và bề mặt mạng

```yaml
server:
  address: 127.0.0.1
  port: 9090
```

Bind loopback có ích cho dev hoặc khi reverse proxy cùng máy. Trong container, LB thường kết nối pod IP nên bind loopback sẽ gây `connection refused` từ bên ngoài. Mặc định khi không đặt `server.address`, bind address do server/platform xác định; kiểm tra runtime thay vì đoán.

### 4.3. `server.servlet.context-path` không phải Spring MVC route prefix

```yaml
server:
  servlet:
    context-path: /orders
```

Với embedded Tomcat, URL app có dạng:

```text
http://127.0.0.1:9090/orders/api/v1/items
                               ^ app context root
```

Controller:

```java
@RestController
@RequestMapping("/api/v1/items")
class ItemController {
    @GetMapping
    List<String> list() {
        return List.of("a", "b");
    }
}
```

Không nên cộng thủ công `/orders` vào `@RequestMapping` nếu context-path đã xử lý prefix.

### 4.4. Phân biệt bốn loại path

| Cấu hình | Phạm vi | Ví dụ |
|---|---|---|
| `server.servlet.context-path` | Servlet Context root | `/orders` |
| `spring.mvc.servlet.path` | Path mapping DispatcherServlet | `/mvc` |
| `@RequestMapping` | Path của controller | `/api/items` |
| `management.endpoints.web.base-path` | Actuator endpoints | `/actuator` |

Khi Actuator dùng **cùng** main port, base-path thường tương đối với servlet context path. Khi dùng separate `management.server.port`, quản lý base-path có scope khác; xem docs Management endpoints.

### 4.5. WAR trên external Tomcat

Tên file `orders.war` thường làm context path `/orders`; `ROOT.war` làm root context, trừ khi Context configuration override. Cấu hình Context của Host/Manager quyết định, không phải vì WAR chứa `server.servlet.context-path=/foo` mà Tomcat sẽ tự deploy vào `/foo`.

Nếu phải giữ cùng URL khi chuyển JAR→WAR, cần plan:

```text
Embedded: context-path=/orders, JAR on :8080
External: orders.war deployed as /orders, Connector :8080
Edge: preserve /orders or deliberately rewrite path
```

Không thiết lập context-path hai lần và tạo `/orders/orders` ngoài ý muốn.

## 5. Externalized configuration: vì sao YAML đúng nhưng runtime khác?

### 5.1. Không chỉ đọc file `application.yaml`

Spring Boot có nhiều `PropertySource` với thứ tự ưu tiên. Ví dụ thường gặp:

- Default values do SpringApplication thiết lập.
- Config data bên trong JAR/WAR.
- Config data external và profile-specific.
- OS environment variables.
- JVM system properties.
- Servlet init parameters/JNDI trong trường hợp deployed WAR.
- Spring `SPRING_APPLICATION_JSON`.
- Command-line arguments (nếu được bật).
- Test-specific config sources trong môi trường thử nghiệm.

Thứ tự chi tiết là **được quy định bởi versioned Externalized Configuration docs**. Đừng chỉ ghi nhớ một danh sách giản lược rồi dùng nó để phân xử case có `@PropertySource`, import, profile, test hoặc application JSON.

### 5.2. Một ví dụ override rõ ràng

Trong WAR/JAR:

```yaml
server:
  port: 8080
```

Deployment environment:

```bash
export SERVER_PORT=9090
java -jar orders.jar
```

Embedded Tomcat thường lắng nghe 9090 vì environment source override file. Nếu chạy:

```bash
java -jar orders.jar --server.port=9191
```

command-line option thắng file-based config và thông thường thắng environment source theo tài liệu. Từ đó không nên chỉ xem git version của `application.yaml` rồi khẳng định runtime đang dùng 8080.

### 5.3. Profile-specific config

```yaml
# application.yaml
server:
  port: 8080
---
spring:
  config:
    activate:
      on-profile: staging
server:
  port: 9080
```

Nếu `staging` là active profile, giá trị 9080 từ document đó có thể áp dụng, trừ khi property source khác ưu tiên hơn. Chú ý YAML multi-document separator `---` khác với ba file YAML riêng.

Không đặt cấu hình production password/keystore plaintext vào profile-specific JAR chỉ vì file mang tên “prod”.

### 5.4. Config import và location

`spring.config.location` và `spring.config.additional-location` có thể đổi vị trí nguồn config, còn `spring.config.import` đưa thêm documents vào quá trình load. Nếu thiếu external config hoặc profile activation không như mong đợi, server có thể dùng default bất ngờ.

Với deployments có nhiều layers, lưu manifest thể hiện:

```text
Build artifact: orders.jar
Spring Boot: 4.2.0
Active profiles: staging
Config locations: internal + external mounted directory
Overrides: OS env + trusted secret manager
Effective server port: 9080
Effective context path: /orders
Effective connector timeout: verified at runtime
```

Không log các giá trị config nhạy cảm.

### 5.5. Một config file có hai format

Nếu cùng location có `application.properties` và `application.yaml`, thứ tự được Spring Boot quy định; không nên sử dụng cả hai để “thử xem file nào thắng”. Chuẩn hóa vào một format để tránh maintenance confusion, hoặc chứng minh precedence bằng runtime property origin.

## 6. Connector capacity: threads, connections và accept backlog

### 6.1. Các property Tomcat embedded cơ bản

Theo Spring Boot 4.2 property appendix:

| Property | Default trong appendix | Chức năng |
|---|---:|---|
| `server.tomcat.threads.max` | 200 | Trần request worker threads trong mô hình pool tương ứng |
| `server.tomcat.threads.min-spare` | 10 | Số spare threads tối thiểu |
| `server.tomcat.max-connections` | 8192 | Số kết nối Connector accept/process đồng thời |
| `server.tomcat.accept-count` | 100 | Desired backlog khi capacity đạt limit |
| `server.tomcat.max-keep-alive-requests` | 100 | Số requests reuse mỗi HTTP/1.x connection |
| `server.tomcat.processor-cache` | 200 | Số idle processor objects được cache |
| `server.tomcat.threads.max-queue-capacity` | 2147483647 | Backing queue capacity setting theo implementation |
| `server.tomcat.mbeanregistry.enabled` | false | Bật registry MBeans của embedded Tomcat theo Boot |

Những defaults trên là **Boot 4.2 Appendix** chứ không tự là hiệu lực khi dùng shared Executor hay Spring virtual threads. Không áp chúng cho Tomcat 9 hoặc server external.

### 6.2. `maxConnections` khác `threads.max`

```mermaid
flowchart LR
    C[Clients và upstream proxies] --> S[TCP socket accept, max-connections]
    S --> I[Idle keep-alive sockets]
    S --> W[Request processing executor]
    W --> A[Servlet / Controller / JDBC]
```

Tomcat NIO có thể giữ hàng nghìn socket HTTP keep-alive **nhàn rỗi** mà không dùng một request worker thread riêng cho mỗi socket. Nếu `maxConnections` chạm trần nhưng busy threads thấp, tăng `threads.max` thường không chữa đúng bottleneck.

### 6.3. `accept-count` không là request queue của ứng dụng

`server.tomcat.accept-count` map tới Tomcat/OS listen backlog semantics; OS có thể giới hạn giá trị thực qua kernel settings. Nó không đồng nghĩa một Spring MVC business queue lưu 100 HTTP requests đã parse. Tăng backlog có thể khiến client chờ lâu hơn chứ không làm ứng dụng xử lý nhanh hơn.

### 6.4. Mối quan hệ với JDBC pool

Một ví dụ:

```text
Tomcat threads.max          = 200
JDBC pool max               = 20
Average requests waiting DB = 120
CPU                         = 20%
p99 request latency         = 4 seconds
```

Đây có thể là DB pool bottleneck, không phải Tomcat thiếu threads. Tăng threads lên 400 có thể tăng queue ở DB và làm p99 tệ hơn. Luôn đo CPU, busy threads, request latency, DB pool pending/acquire time và downstream timeouts.

### 6.5. Virtual threads

Spring Boot 4.2 có `spring.threads.virtual.enabled=true`; các properties `server.tomcat.threads.max` và `server.tomcat.threads.min-spare` được documentation ghi **không có tác dụng khi virtual threads được bật**.

```yaml
spring:
  threads:
    virtual:
      enabled: true
```

Không coi virtual threads là unlimited compute/memory hoặc tự làm JDBC non-blocking. Cần đặt concurrency limits/backpressure ở downstream, đo GC, pinning/CPU và thread-related instrumentation theo JDK/version.

## 7. Connection timeout và HTTP keep-alive

### 7.1. Đừng nhầm hai timer

- `server.tomcat.connection-timeout`: khoảng Connector chờ request URI line sau khi accept (theo Tomcat/Boot docs).
- `server.tomcat.keep-alive-timeout`: khoảng chờ **request tiếp theo** trên một HTTP connection đã hoàn tất request trước.

Khi không đặt keep-alive timeout riêng, nó kế thừa connection timeout theo docs. Nó **không phải thời gian thực thi tối đa của Controller method**.

### 7.2. Cấu hình minh họa

```yaml
server:
  tomcat:
    connection-timeout: 20s
    keep-alive-timeout: 15s
    max-keep-alive-requests: 100
```

Giữ HTTP keep-alive lâu giảm connect/handshake churn khi traffic liên tục, nhưng tốn socket/FD/native state khi nhiều clients idle. Nếu Nginx upstream cache TTL dài hơn backend keep-alive, có thể gặp stale reuse/reset; cần phối hợp proxy và backend timeouts.

### 7.3. Một số timeout không nằm dưới server.tomcat.*

| Sự kiện | Cấu hình tương ứng cần xem |
|---|---|
| JDBC connection acquisition | DataSource/pool config, JDBC driver |
| HTTP outbound call | HTTP client connect/read/request timeout |
| Async Servlet lifecycle | Servlet async timeout/Connector customizer |
| WebSocket inactivity | Jakarta WebSocket session idle + proxy |
| Nginx waiting response | `proxy_read_timeout` |
| LB HTTP idle | Cloud LB/ingress config |
| Business deadline | App service timeout/cancellation |
| Graceful shutdown phase | `spring.lifecycle.timeout-per-shutdown-phase` |

Không tăng connection timeout để chữa một database query chậm 30 giây.

### 7.4. Giá trị `-1` không phải tối ưu mặc định

`server.tomcat.keep-alive-timeout=-1` có thể đợi vô hạn. Trong một public service nó có thể giữ idle connections lâu, làm tăng FD/resource pressure và cản drain. Chọn timeout hữu hạn qua benchmark, không nhân bản những giá trị “vô hạn” từ một bài blog.

## 8. HTTP/2, TLS và SSL bundles

### 8.1. `server.http2.enabled`

Spring Boot 4.2 document:

```yaml
server:
  http2:
    enabled: true
```

Property này yêu cầu hỗ trợ HTTP/2 **nếu environment/server supports it**; không bảo đảm mọi khách hàng ngoài Internet đều nói HTTP/2. HTTP/2 phụ thuộc TLS/ALPN, protocol support và proxy chain.

Nếu client→CDN là HTTP/2 nhưng CDN→Tomcat là HTTP/1.1, bật HTTP/2 ở Tomcat không thay đổi HTTP/2 ở edge. Xác minh tại đúng hop bằng `curl --http2 -I ...`, reverse proxy status và Tomcat config.

### 8.2. Spring Boot SSL

Những khái niệm:

- `server.ssl.*`: cấu hình TLS inbound ở embedded web server.
- `server.ssl.bundle`: tên SSL bundle đã khai báo ở `spring.ssl.bundle.*`.
- `server.ssl.client-auth`: chế độ mTLS client authentication khi trust material hợp lệ.
- `management.server.ssl.*`: TLS riêng cho management server nếu nó chạy ở cổng riêng.

Không nhầm `server.ssl.enabled=true` trong bảng default với một server luôn tự dùng HTTPS — cần certificate/key material và Connector được cấu hình phù hợp; nếu chưa cấu hình TLS, service có thể vẫn dùng HTTP.

### 8.3. Ví dụ SSL bundle khái niệm

```yaml
spring:
  ssl:
    bundle:
      pem:
        orders:
          keystore:
            certificate: /run/secrets/tls/tls.crt
            private-key: /run/secrets/tls/tls.key

server:
  port: 8443
  ssl:
    bundle: orders
  http2:
    enabled: true
```

Đây là **minh họa Spring Boot 4.x**. Trước khi sử dụng, đối chiếu SSL Bundle docs của đúng version, định dạng secrets và quyền filesystem. Không để private keys trong Git/JAR, không tự cấp chứng chỉ self-signed cho production.

### 8.4. TLS terminate ở reverse proxy

Phổ biến hơn:

```text
Public client --HTTPS--> LB/Ingress --HTTP or TLS/mTLS--> embedded Tomcat
```

Nếu TLS chấm dứt tại LB, có thể không cần bật `server.ssl.*` tại app trừ khi đường backend phải mã hóa. Nhưng Spring MVC vẫn cần biết public scheme là `https` khi tạo redirects, cookies và absolute URLs — giải quyết bằng forwarded headers **từ proxy tin cậy**, không bằng giả lập server HTTPS sai.

## 9. Reverse proxy và forwarded headers theo Boot version

### 9.1. Tình huống hay gặp

Client truy cập:

```text
https://shop.example.test/orders
```

Proxy chuyển request vào:

```text
http://10.0.2.15:8080/orders
```

Nếu ứng dụng không xử lý forwarded headers đúng, redirect có thể thành `http://10.0.2.15:8080/login`, cookie `Secure` không được áp như mong đợi, CSRF/OAuth callback URI sai hoặc WebSocket upgrade fail.

### 9.2. Property khác giữa nhánh 3.5 và 4.2

**Spring Boot 3.5:**

```yaml
server:
  forward-headers-strategy: native
```

**Spring Boot 4.2:**

```yaml
server:
  request:
    header:
      forwarded:
        strategy: native
```

Giá trị thường dùng: `native` (container-specific handling), `framework` (Spring ForwardedHeaderFilter/stack), `none`. Không bật `native` và `framework` chồng nhau tùy tiện hoặc coi nó là thay thế việc bảo vệ trust boundary.

### 9.3. Phải bảo vệ proxy trust chain

Headers như `X-Forwarded-For`, `X-Forwarded-Proto` và `Forwarded` có thể do client tự gửi nếu edge không strip/sanitize. Vì vậy:

1. Không expose port backend trực tiếp ra untrusted network.
2. Chỉ tin những proxies thuộc danh sách đã kiểm tra.
3. Edge overwrite/strip forwarded headers do client gửi không tin cậy.
4. Proxy gửi proto/host/port đúng chuẩn, tránh Host header injection.
5. Chọn một chiến lược xử lý forwarded headers.
6. Kiểm tra `request.isSecure()`, scheme, remote IP, redirects và cookie flags.

Không đơn giản cấu hình “trust all proxies” để hết redirect loop.

### 9.4. `remoteip.internal-proxies` thay đổi cách biểu đạt

Spring Boot 3.5 appendix mô tả `server.tomcat.remoteip.internal-proxies` dưới dạng **regex**. Boot 4.2 appendix cho phép **comma-separated CIDR list hoặc regex**, với mặc định mới mô tả bằng CIDRs.

Không copy nguyên một regex dài từ hướng dẫn Boot 3.5 rồi coi nó tương đương tất cả CIDR trong Boot 4.2. Hãy kiểm tra version và đường proxy thực: Kubernetes/ingress CIDR khác private networks của VM. Luôn kiểm tra lớp nào đang đứng trước Tomcat và lớp nào sanitize headers.

### 9.5. Redirect context root property được đổi tên

Boot 3.5:

```properties
server.tomcat.redirect-context-root=false
```

Boot 4.2:

```properties
server.tomcat.servlet.redirect-context-root=false
```

Tomcat có cơ chế redirect thêm slash ở Context root; ở topology TLS terminated at proxy, tài liệu Boot lưu ý nên xem xét đặt false để xử lý scheme/redirect đúng. Nhưng quyết định phải gắn với routing thực tế, không đổi để che lỗi `X-Forwarded-*`.

### 9.6. Khi nào dùng `framework`?

Nếu application cần Spring handling thay vì container native (chẳng hạn áp semantics forwarded headers cho một số APIs theo Spring Framework), có thể chọn:

```yaml
server:
  request:
    header:
      forwarded:
        strategy: framework
```

Đây là cú pháp Boot 4.2. Đừng chồng nhiều `ForwardedHeaderFilter` custom và RemoteIpValve nếu không hiểu thứ tự; double processing có thể làm request scheme/client IP sai và tăng bề mặt spoofing.

## 10. Headers, URL parser và body limits

### 10.1. Request header limit của Boot 4.2

```yaml
server:
  max-http-request-header-size: 8KB
```

Appendix mô tả default **8KB**. Với Tomcat, limit này áp vào phần combined request line + header names/values theo semantics Tomcat, khác với một số implementations. Tăng tới 1MB vì cookie lớn có thể tạo memory pressure khi nhiều requests đồng thời.

### 10.2. HTTP response header limit

```yaml
server:
  tomcat:
    max-http-response-header-size: 8KB
```

Giới hạn response header khác request header. Nếu app tạo nhiều `Set-Cookie` hoặc Content-Security-Policy quá dài, cần xác định nhu cầu thật trước khi tăng. Không coi response header limit là giải pháp cho HTTP body payload lớn.

### 10.3. Số form fields, parameter và multipart parts

Ví dụ các keys có trong Boot 4.2 appendix:

```yaml
server:
  tomcat:
    max-http-form-post-size: 2MB
    max-parameter-count: 1000
    max-part-count: 50
    max-part-header-size: 512B
    max-swallow-size: 2MB
```

Các giá trị theo Boot 4.2 appendix dùng làm **minh họa defaults**, không nhất thiết phù hợp với mọi form. Đặc biệt `max-parameter-count` của Boot 3.5 appendix ghi **10000**, trong Boot 4.2 là **1000** — một thay đổi có thể ảnh hưởng app nhận form/query có nhiều parameters sau upgrade.

### 10.4. Multipart có namespace khác

Một upload thường cần:

```yaml
spring:
  servlet:
    multipart:
      max-file-size: 10MB
      max-request-size: 15MB
```

Đây là Spring Servlet multipart config, **không phải** `server.tomcat.max-http-form-post-size`. Cần xác định Content-Type (multipart vs urlencoded), proxy max body size, disk temp directory và thresholds ở tất cả hops. Đừng chỉ tăng một giá trị rồi nghĩ upload 100MB đã hoạt động.

### 10.5. URI encoding và relaxed chars

`server.tomcat.uri-encoding` default `UTF-8`. Các tùy chọn `relaxed-path-chars`, `relaxed-query-chars` chỉ cho phép một tập ký tự bị ràng buộc bởi Tomcat; không nên bật vô tội vạ để bypass HTTP parser validation. Nếu client gửi URI chưa encode, sửa client encoding trước.

HTTP request smuggling và parser ambiguity không được giải quyết bằng “cho phép mọi ký tự đặc biệt”.


## 11. Compression, charset và response behavior

### 11.1. Response compression

Spring Boot có nhóm chung:

```yaml
server:
  compression:
    enabled: true
    min-response-size: 2KB
    mime-types:
      - text/html
      - text/plain
      - text/css
      - application/json
      - application/javascript
```

Mặc định `server.compression.enabled=false` theo Boot 4.2 appendix. Kích hoạt nén có thể giảm bandwidth nhưng tăng CPU và độ trễ nhỏ đối với response quá ngắn. Đo thực tế trên JSON, HTML, streaming và file/download.

**Không nén mọi response một cách mù quáng**: content đã nén (PNG, ZIP), response có secrets xen với input do attacker điều khiển và traffic TLS cần đánh giá nguy cơ như BREACH. Với CDN/reverse proxy nén sẵn, tránh nén hai lần và xác minh `Content-Encoding` thực tế.

### 11.2. Charset: thay đổi namespace từ Boot 3.5 sang 4.2

Boot 3.5:

```properties
server.servlet.encoding.charset=UTF-8
server.servlet.encoding.force-request=true
```

Boot 4.2:

```properties
spring.servlet.encoding.charset=UTF-8
spring.servlet.encoding.force-request=true
```

Trong Boot 4.2, `server.servlet.encoding.mapping.*` vẫn là servlet-specific mapping, còn cấu hình chính của HTTP encoding filter nằm dưới `spring.servlet.encoding.*`. Đừng tự tìm/đặt `server.servlet.encoding.charset` trong Boot 4.2 vì nhìn thấy nó ở blog cũ.

### 11.3. URI encoding không phải response body encoding

- `server.tomcat.uri-encoding`: decode URI theo Connector/Tomcat.
- `spring.servlet.encoding.charset`: HTTP Servlet request/response character encoding của Spring Boot.
- `Content-Type: application/json;charset=UTF-8`: negotiated content type/serialization contract.
- `server.compression.*`: content compression, không liên quan encoding charset.

Một payload tiếng Việt hiển thị sai có thể do serializer/header/browser, không nhất thiết do Tomcat URI encoding.

### 11.4. Caching resources

Boot 4.2 có:

```yaml
server:
  tomcat:
    resource:
      allow-caching: true
      cache-ttl: 5s
      cache-max-size: 10MB
```

Đây là Tomcat static resource cache, không phải Spring Cache abstraction hoặc CDN cache. Đừng dùng nó để thay `Cache-Control`, ETag, phiên bản asset path hay chính sách CDN. Khi deploy WAR mới, kiểm tra client cache invalidation riêng.

## 12. HttpSession và session cookie

### 12.1. Session timeout

```yaml
server:
  servlet:
    session:
      timeout: 30m
```

Theo Boot 4.2 appendix, default `30m`. Đây là **Servlet session inactivity timeout**, không phải thời gian server được phép xử lý một request. Session sẽ hết hạn nếu không có tương tác theo semantics Servlet Manager.

Nếu app dùng external Spring Session/Redis hoặc SSO token, cần phân biệt lifetime của HttpSession, session store TTL và access token. Chỉ chỉnh timeout của một tầng có thể gây logout bất ngờ hoặc session không bao giờ thu hồi đúng.

### 12.2. Cookie attributes quan trọng

```yaml
server:
  servlet:
    session:
      cookie:
        http-only: true
        secure: true
        same-site: lax
        path: /orders
```

Ý nghĩa:

- `HttpOnly`: giảm truy cập cookie bằng JavaScript.
- `Secure`: chỉ gửi cookie qua HTTPS theo browser semantics.
- `SameSite`: hạn chế gửi cookie trong cross-site contexts, cần xem OAuth/OIDC redirects và embedding.
- `Path`: phạm vi cookie phù hợp Context/route.
- `Domain`: tránh mở rộng phạm vi cookie sang subdomains ngoài nhu cầu.

**Đừng mặc định `secure: true` làm app có TLS ở backend**; cookie Secure là chính sách trình duyệt. Với HTTPS ở LB và HTTP backend, app cần forwarded-proto/secure request handling đúng.

### 12.3. `server.servlet.session.persistent` không phải HA

Boot 4.2 có `server.servlet.session.persistent=false` mặc định và `server.servlet.session.store-dir` cho tùy chọn persistence được container hỗ trợ. Bật persistence trong một embedded Tomcat **không tự tạo cluster replication**, không thay shared session store và không tự bảo đảm session sống khi Pod/storage node bị mất.

Với cluster nhiều Tomcat, cần kiến trúc rõ: stateless/JWT, Sticky + replication, hoặc external Spring Session/shared store. Không đồng nhất “session survives process restart on same disk” với “session survives instance failure”.

### 12.4. Session và actuator

Actuator health endpoint trả `UP` không bảo đảm HttpSession từ node A có thể đọc ở B. Với business flows dựa trên session, thực hiện phép thử cookie jar/marker qua LB, đối chiếu authentication và user state.

## 13. Access logging, JULI và thư mục Tomcat embedded

### 13.1. Log ứng dụng khác access log

- `logging.level.*`: điều khiển application/framework loggers.
- `server.tomcat.accesslog.*`: cấu hình Tomcat AccessLogValve cho request/response metadata.
- `catalina.*.log`/JULI: Tomcat internal logging trong external deployment.
- Reverse proxy access log: một nguồn riêng, có thể thấy 502/504 trước khi request tới Tomcat.
- Tracing/metrics: mỗi request latency/error histograms, không thay thế raw log.

Không tăng `logging.level.org.apache.catalina=DEBUG` rồi nghĩ đã bật HTTP access log.

### 13.2. Boot 4.2 access log example

```yaml
server:
  tomcat:
    basedir: /var/lib/orders/tomcat
    accesslog:
      enabled: true
      directory: logs
      prefix: orders_access
      suffix: .log
      pattern: '%h %t "%r" %s %b %{ms}T'
      rotate: true
      max-days: 14
```

Các giá trị log path/retention chỉ minh họa; container images thường có immutable root filesystem, nên cần writable volume hoặc chuyển sang log collector. Nếu `basedir` không được chỉ rõ, Boot embedded Tomcat có thể dùng **temporary directory**; đừng coi log file ở temp là durable hoặc luôn được collector đọc.

### 13.3. Tomcat 11 duration token phải có đơn vị

Trong Tomcat 11 AccessLogValve:

- `%D`: processing duration **microseconds**.
- `%T`: processing duration **seconds**.
- `%{ms}T`: duration **milliseconds**.
- `%F`: time until response commit **milliseconds**.

Mẫu dùng `%{ms}T` nên pipeline nhập cột thành milliseconds rồi chuyển sang seconds nếu lưu Prometheus metrics. Đây **không** là browser end-to-end latency nếu phía trước còn LB/network.

### 13.4. Xử lý secrets và retention

Không ghi Cookie, Authorization, query string, session IDs hay JWT vào access log trừ khi được phép và có masking/sanitization. Cần retention và ACL phù hợp; rotate theo ngày không tự bảo đảm xóa sau đúng số ngày nếu collector hoặc external log pipeline còn bản sao.

### 13.5. External Tomcat sẽ khác

Khi chạy WAR bên ngoài, cấu hình `server.tomcat.accesslog.*` trong WAR **không thay thế** AccessLogValve ở Host/Engine/Context của external Tomcat. Cần sửa đúng `server.xml`, `context.xml` hoặc config được platform team quản lý, theo quy trình change. Có thể tồn tại application request logging qua Filter/Micrometer độc lập với container access log.

## 14. Graceful shutdown và vòng đời ứng dụng

### 14.1. `server.shutdown` và timeout phase

Boot 4.2 và Boot 3.5 appendix đều ghi `server.shutdown=graceful` là mặc định ở chế độ server hỗ trợ. Có thể khai báo:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`spring.lifecycle.timeout-per-shutdown-phase` điều chỉnh deadline của từng nhóm lifecycle phase trong Spring. **Không** coi con số này là tổng thời gian chắc chắn mọi WebSocket/DB transaction hoàn thành, cũng không là cấu hình của cloud LB drain.

### 14.2. Đường đi của một deployment restart

```mermaid
sequenceDiagram
    participant O as Orchestrator
    participant L as Load balancer
    participant S as Spring Boot / embedded Tomcat
    participant D as Database
    O->>L: Remove or mark instance not ready
    Note over L,S: Wait for routing propagation
    O->>S: SIGTERM / graceful application stop
    S->>S: Stop accepting new requests; drain in-flight
    S->>D: Finish or rollback active transactions
    S-->>O: JVM process exits
    O->>L: Add replacement only after readiness
```

Đây là sơ đồ mục tiêu. Ingress/Kubernetes readiness propagation và signal handling khác nhau theo môi trường. Không mặc định một Spring Boot property thay việc LB ngừng gửi request mới.

### 14.3. Hard crash không giống graceful

Nếu container bị `SIGKILL`, OOMKilled hoặc host crash, lifecycle callbacks không được bảo đảm chạy. HttpSession in-memory, sockets và in-flight request state có thể mất. Với stateful app cần session replication/external store; với transactions cần idempotency và recovery logic.

### 14.4. WebSocket/SSE và long-running requests

WebSocket connections và SSE streams có thể sống hàng giờ. HTTP graceful shutdown không thể di chuyển live sockets sang node khác. Client phải reconnect/re-auth, có retry backoff và replay theo business requirements. Không kéo `timeout-per-shutdown-phase` lên vô hạn để giữ không giới hạn sessions.

### 14.5. Embedded vs external

- Embedded: Spring Boot tham gia điều khiển lifecycle của web server.
- External: Tomcat service/Connector/Host lifecycle do container quản lý; `server.shutdown` trong WAR không phải công tắc restart toàn bộ Tomcat.
- Kubernetes/VM: readiness, drain timeout, stop signal và kill deadline có mức ưu tiên riêng.

Phải xác minh **thời gian thực tế từ SIGTERM đến ngừng socket** và tỷ lệ 5xx khi rollout.

## 15. Bật Actuator và quan sát cấu hình thực tế

### 15.1. Dùng Actuator với phạm vi hợp lý

Actuator cung cấp thông tin health, metrics, `env`, `configprops`, `conditions` và endpoints khác tùy dependencies/permissions.

Với production chỉ expose những endpoints cần thiết, ví dụ:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

Đây là fragment ứng dụng có dependency Actuator; không có Actuator starter thì HTTP endpoints không tự xuất hiện. Không mở `env,configprops,beans,heapdump,threaddump` ra Internet vì rất nhạy cảm.

### 15.2. `env` và `configprops` để phân biệt source với bound state

- `/actuator/env`: thuộc tính trong Spring Environment, property source/origin nếu có.
- `/actuator/configprops`: các `@ConfigurationProperties` beans đã bind.
- `/actuator/conditions`: auto-configuration conditions, lý do match/no-match.
- `/actuator/health`: health contributors, không phải toàn bộ runtime connector settings.

Những endpoints này hữu ích khi YAML có `server.port:8080` nhưng process lại nghe 9090 do CLI/env override. **Tuy nhiên** thấy `server.tomcat.max-connections=4096` ở Spring Environment không tự chứng minh external Tomcat Connector thực sự dùng 4096.

### 15.3. Sanitization và security

Spring Boot Actuator mặc định sanitize các values nhạy cảm trong `env/configprops`. Không chuyển `management.endpoint.env.show-values=always` trong production chỉ để debug. Ngay cả khi endpoint có authentication, cấu hình cho thấy property values có thể chứa secrets và URLs nội bộ.

Nếu cần inspect, dùng đường admin được bảo vệ, role chặt, chỉ expose tạm thời theo change process và có access audit.

### 15.4. Separate management port

```yaml
management:
  server:
    port: 9091
    address: 127.0.0.1
```

Spring Boot có thể tạo management server riêng trong mô hình hỗ trợ. Khi đó `management.endpoints.web.base-path` không nhất thiết có cùng prefix `server.servlet.context-path` như khi shared port; cần kiểm tra URL thực tế. `management.server.address` được docs mô tả yêu cầu management port riêng.

Nếu chạy trong container và muốn Prometheus scrape qua network, bind loopback có thể làm mất khả năng scrape; bảo vệ bằng NetworkPolicy/Service/ACL thay vì công khai management port.

## 16. MBeans, metrics và tương quan Tomcat runtime

### 16.1. Tomcat MBean Registry có thể chưa được bật

Theo Boot 4.2 appendix:

```properties
server.tomcat.mbeanregistry.enabled=false
```

là default. Nếu cần Tomcat JMX MBeans, cân nhắc:

```yaml
server:
  tomcat:
    mbeanregistry:
      enabled: true
```

Không bật remote JMX công khai. Bật registry có overhead/management attack surface và không thay sự hiện diện của Micrometer metrics.

### 16.2. GlobalRequestProcessor khác metrics application

Tomcat JMX có `requestCount`, `errorCount`, `processingTime`, `maxTime`. Trong Tomcat `errorCount` là counter lỗi theo container semantics, bao gồm các response status từ 400 trở lên, **không phải public 5xx SLO**.

Spring Boot/Micrometer HTTP request metrics có thể theo normalized routes/status/outcomes khi instrumentation phù hợp, thường hữu ích hơn để tính p95/5xx theo API. Proxy logs cung cấp 502/504 không đến được Tomcat.

### 16.3. Đừng nhầm `thread.max` với actual throughput

Những runtime metrics cần đặt cạnh nhau:

```text
RPS at edge and Tomcat
p50/p95/p99 request duration
HTTP status counts, 5xx and proxy timeouts
Tomcat busy threads/executor queue
Open TCP connections and keep-alive
JDBC pool pending/acquisition time
GC pauses, CPU, RSS, direct memory
TLS handshakes and connection churn
```

Một workload có 200 Tomcat threads nhưng DB pool chỉ 20 có thể nghẽn ở database trước khi CPU cao. Không tăng `server.tomcat.threads.max` nếu chưa biết điểm nghẽn.

### 16.4. JMX ở external WAR

Trong external Tomcat, MBeans chủ yếu được Tomcat container đăng ký theo cấu hình riêng; Boot `server.tomcat.mbeanregistry.enabled` bên trong WAR không thay thế logic đó. Đối chiếu trực tiếp JMX ObjectNames đang tồn tại trên JVM và quyền truy cập.

## 17. Khi property không đủ: TomcatServletWebServerFactory customizer

### 17.1. Lý do cần customizer

Boot không thể có một property cấp cao cho mọi option của mọi Tomcat version. Nếu muốn điều chỉnh Connector, Context, Valve hoặc thread pool option mà appendix không expose, Spring Boot cung cấp `WebServerFactoryCustomizer<TomcatServletWebServerFactory>` cho embedded servlet server.

**Cần dùng import đúng Boot version**. Trong Spring Boot 4.2, Tomcat factory nằm ở package `org.springframework.boot.tomcat.servlet`; nhiều ví dụ Boot 3.x dùng package cũ có thể không compile trên Boot 4.x.

### 17.2. Ví dụ Java Boot 4.2 — Connector async timeout

```java
package com.example.orders.config;

import java.time.Duration;
import org.springframework.boot.tomcat.servlet.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.stereotype.Component;

@Component
public final class TomcatAsyncTimeoutCustomizer
        implements WebServerFactoryCustomizer<TomcatServletWebServerFactory> {

    @Override
    public void customize(TomcatServletWebServerFactory factory) {
        factory.addConnectorCustomizers(connector ->
                connector.setAsyncTimeout(Duration.ofSeconds(20).toMillis()));
    }
}
```

Ví dụ này áp vào **embedded Tomcat**. Nó đặt default timeout của Connector async request theo Tomcat API, **không đồng nhất** với timeout nghiệp vụ hay một database query. Application có thể đặt `AsyncContext.setTimeout()` riêng. Không bê class này vào WAR external rồi mong nó sửa Connector của Tomcat service.

### 17.3. Chú ý thứ tự customizer

Spring Boot có các auto-configured customizers; user-defined customizer cũng được áp dụng theo order. Tài liệu Embedded Web Servers 4.2 cho biết auto-configured customizers có order `0` và thường chạy trước customizer do app định nghĩa nếu không gắn explicit order.

Nếu nhiều customizers ghi cùng attribute, kết quả phụ thuộc ordering và logic của factory; đừng dựa vào “application.yaml luôn thắng customizer”. Kiểm tra order và **effective Connector attribute** bằng test/runtime inspection.

### 17.4. Khi nào cần custom factory bean?

Một custom `TomcatServletWebServerFactory` bean có thể thay default factory do auto-configuration tạo, nhưng Boot docs lưu ý các auto-configured customizers vẫn được áp dụng lên factory đó. Đây là giải pháp **cuối cùng** khi properties và customizer không đủ.

Trước khi dùng custom factory, hỏi:

1. Option có sẵn trong Boot appendix không?
2. Có mapping property tới Tomcat attr nào?
3. Có thể dùng customizer nhỏ và có test không?
4. Có cần loại bỏ default Valve/Connector không?
5. Khi Boot/Tomcat upgrade, API/hook có đổi không?
6. Có đang chạy external Tomcat, khiến factory không hoạt động không?

### 17.5. Mọi customizer nên có integration test

Một unit test của Spring `Environment` chỉ chứng minh property được parse. Test muốn xác nhận connector effect phải **khởi động embedded Tomcat** với cấu hình thật, đọc runtime attributes qua JMX hoặc giao thức, không chỉ assert property bean.

Ví dụ set `keepAliveTimeout=15s` rồi thử reuse HTTP/1.1 và xem socket idle close; kết quả có thể bị ảnh hưởng bởi HTTP client pool/proxy và timing nên thiết kế test cô lập.

## 18. Traditional WAR deployment: không mang cấu hình sai tầng

### 18.1. Khi nào chọn WAR external?

Một tổ chức có sẵn Tomcat service phục vụ nhiều WAR, quản trị TLS/JNDI/Connector centrally hoặc yêu cầu hot deploy có thể chọn WAR thay vì executable JAR.

Spring Boot hỗ trợ traditional deployment với `SpringBootServletInitializer`, build packaging `war` và Tomcat starter ở scope `provided`/`providedRuntime` theo đúng phiên bản.

### 18.2. Entry point minh họa

```java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(SpringApplicationBuilder builder) {
        return builder.sources(OrdersApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

Đây là skeleton code; cần đúng Spring Boot version, Servlet API và build dependencies. Nếu WAR có thể chạy bằng `java -jar` theo build plugin support, việc đó là **embedded startup path**, khác khi Tomcat external deploy cùng WAR.

### 18.3. Maven scope provided

Ví dụ đoạn dependencies, kiểm tra starter name theo Boot version:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-tomcat</artifactId>
    <scope>provided</scope>
</dependency>
```

Trong Boot 4.x có các starter chuyên biệt (Web MVC/Servlet/runtime) với tên dependency thay đổi so với Boot 3.x. Đọc **Traditional Deployment** và Dependency Versions theo đúng 4.2/3.5. Không copy nguyên dependency coordinates từ một dự án 3.x và tự gộp với BOM 4.2.

### 18.4. Điều gì vẫn thuộc WAR?

Các phần sau thường vẫn do Spring application quản lý:

- Spring MVC controllers, filters, validation.
- Application business beans/lifecycles.
- Datasource config do app tạo; nhưng có thể dùng JNDI container DataSource.
- `logging.level.*` cho app logger theo framework.
- `management.endpoint.*` theo Actuator integration.
- `spring.mvc.*` / serialization / multipart phù hợp.

Những gì thuộc Tomcat service/Context, như Connector port và server-level Valve, cần cấu hình ngoài.

### 18.5. Các đường dẫn khi WAR external

Ví dụ:

```text
Tomcat Connector: :8080
WAR file: orders.war
Tomcat Context: /orders
Spring Controller: @GetMapping("/api/items")
Effective URL: http://host:8080/orders/api/items
```

Không đặt `server.servlet.context-path=/orders` bên trong WAR rồi kỳ vọng container dùng nó làm tên Context. Cần xem deployment descriptors và `server.xml`/`context.xml`.

### 18.6. JSP limitations khi embedded JAR

Spring Boot docs lưu ý JSPs **không được hỗ trợ trong executable JAR** khi dùng embedded Tomcat; sử dụng WAR packaging nếu cần JSP theo cấu trúc được hỗ trợ. Đây là quyết định packaging, không có property `server.*` kỳ diệu giúp mọi JSP trong executable JAR hoạt động.

## 19. Bảng mapping Boot property ↔ Tomcat component

| Mục đích | Spring Boot 4.2 property | Thành phần Tomcat liên quan |
|---|---|---|
| Listen port | `server.port` | Connector port |
| Bind interface | `server.address` | Connector address |
| Context root | `server.servlet.context-path` | Context path (embedded) |
| Session idle | `server.servlet.session.timeout` | Servlet Session Manager |
| Cookie flags | `server.servlet.session.cookie.*` | Servlet session cookie settings |
| HTTP/2 enable | `server.http2.enabled` | HTTP/2 UpgradeProtocol/ALPN |
| TLS inbound | `server.ssl.*` / `server.ssl.bundle` | Connector SSLHostConfig |
| Worker threads | `server.tomcat.threads.max` | Internal executor/threads |
| Connection limit | `server.tomcat.max-connections` | Endpoint maxConnections |
| Listen backlog | `server.tomcat.accept-count` | Connector acceptCount |
| Initial request timeout | `server.tomcat.connection-timeout` | Connector connectionTimeout |
| Idle keep-alive | `server.tomcat.keep-alive-timeout` | Connector keepAliveTimeout |
| Reuse request count | `server.tomcat.max-keep-alive-requests` | Connector maxKeepAliveRequests |
| Request header size | `server.max-http-request-header-size` | Tomcat HTTP parser/header limit |
| Response header size | `server.tomcat.max-http-response-header-size` | Connector header limit |
| URL parameter count | `server.tomcat.max-parameter-count` | Connector parameter parser |
| Access log | `server.tomcat.accesslog.*` | AccessLogValve (embedded) |
| Request logging levels | `logging.level.*` | Spring/JUL/SLF4J loggers |
| Cache static resource | `server.tomcat.resource.*` | Tomcat WebResource cache |
| Forwarded headers | `server.request.header.forwarded.strategy` | RemoteIpValve or Spring handling |
| Servlet charset | `spring.servlet.encoding.*` | Spring encoding filter |
| Graceful shutdown | `server.shutdown` | Embedded server lifecycle |
| JMX MBeans | `server.tomcat.mbeanregistry.enabled` | Embedded Tomcat MBean registry |

**Giới hạn của bảng:** không phải mọi property được áp trong external Tomcat. Các thuộc tính cần kiểm tra ở runtime có thể được customizer khác override, hoặc biến mất khi đổi web server engine.

## 20. Những property đã đổi tên hoặc thay đổi giữa 3.5 và 4.2

### 20.1. Bảng migration đặc biệt cần nhớ

| Spring Boot 3.5 | Spring Boot 4.2 | Lưu ý |
|---|---|---|
| `server.forward-headers-strategy` | `server.request.header.forwarded.strategy` | Boot 4.2 rename/deprecation |
| `server.tomcat.redirect-context-root` | `server.tomcat.servlet.redirect-context-root` | Moved to servlet-specific group |
| `server.tomcat.use-relative-redirects` | `server.tomcat.servlet.use-relative-redirects` | Moved to servlet-specific group |
| `server.tomcat.additional-tld-skip-patterns` | `server.tomcat.servlet.additional-tld-skip-patterns` | Moved to servlet-specific group |
| `server.servlet.encoding.charset` | `spring.servlet.encoding.charset` | Encoding filter namespace moved |
| `server.servlet.encoding.force-request` | `spring.servlet.encoding.force-request` | Xác minh các sibling properties |
| `server.tomcat.remoteip.internal-proxies` regex | Same key, CIDR list hoặc regex | Semantics và default description đổi |
| `server.tomcat.max-parameter-count` default 10000 | Same key, default 1000 | Nguy cơ reject form/query lớn |
| `server.tomcat.use-relative-redirects` default false | `server.tomcat.servlet.use-relative-redirects` default true | Xem redirects/canonical URLs sau upgrade |
| `server.tomcat.threads.max` default 200 | Same key, default 200 | Không tác dụng với virtual threads |

Một số tên cũ vẫn có thể nằm trong **Deprecated Application Properties** của 4.2 và tạm hoạt động nhờ compatibility/migration. Điều đó **không** làm chúng thành property nên tiếp tục dùng. Hãy sửa về tên chuẩn của version đích và loại legacy config sau khi kiểm thử.

### 20.2. Dependency/API changes khác property rename

Khi nâng cấp Boot 3.5 → 4.2 còn phải xem:

- Spring Framework 6.2 → 7.1 compatibility.
- Tomcat 10.1 → 11 và Servlet 6.0 → 6.1 behavior.
- Starter packaging/module splits và dependency names.
- Java imports của embedded Tomcat factory/customizers.
- Jackson/serialization framework version.
- Spring Security/session/CSRF behavior.
- Native/AOT build pipeline, nếu có.
- Jakarta APIs do WAR external cung cấp.
- Test/runtime tooling và Gradle/Maven plugin support.

Đừng đánh giá nâng cấp chỉ bằng việc mọi `server.*` đều không báo lỗi trong IDE.

### 20.3. Properties migrator hỗ trợ nhưng không thay review

Spring Boot có thư viện `spring-boot-properties-migrator` giúp chẩn đoán renamed/unsupported properties khi upgrade; có option kiểm soát mức fail khi warning/error. Đây là trợ giúp **tạm thời**, cần loại bỏ khi đã hoàn tất migration theo docs.

Không dùng migrator để ép Boot 4.2 hỗ trợ vĩnh viễn cấu hình của 3.5. Cũng không nghĩ nó phát hiện mọi lỗi semantic như changed defaults, Tomcat connector behavior hoặc external container ownership.


## 21. Quy trình đối chiếu tài liệu trước khi chỉnh một property

### 21.1. Sáu bước kiểm tra nguồn

**Bước 1 — Ghi version thực.** Xác định Spring Boot plugin/BOM, resolved embedded Tomcat dependency, JDK và Servlet version. Phân biệt application deployment mode `java -jar` hay external WAR.

**Bước 2 — Chọn tài liệu có version trong URL.** Ví dụ nếu build thực sự chạy Boot 4.2, dùng `https://docs.spring.io/spring-boot/4.2/appendix/application-properties/` chứ không dùng một bài tổng hợp “Spring Boot latest” hoặc Boot 2.7.

**Bước 3 — Tìm exact key.** Tìm `server.tomcat.keep-alive-timeout` nguyên văn, không suy từ một key gần giống. Nếu không tìm thấy, xem **Deprecated Application Properties**, migration guide và Configuration Metadata.

**Bước 4 — Xác định owner của key.** Nó thuộc Spring Boot webserver factory, Spring MVC, Actuator, JDBC pool hay Tomcat external service? Nếu ứng dụng là WAR external thì kiểm tra nơi container thực sự cấu hình Connector.

**Bước 5 — Đọc unit/default và phụ thuộc.** Ví dụ Duration có đơn vị mặc định, `keepAliveTimeout` có thể kế thừa connectionTimeout, forwarded headers cần proxy trust, `threads.max` không có tác dụng khi virtual threads enabled.

**Bước 6 — Chứng minh bằng runtime/test.** Dùng startup logs, actuator env/configprops/conditions (bảo vệ), JMX, HTTP probes và hiệu năng trước/sau. Chỉ báo deploy PASS khi outcome phù hợp, không vì app khởi động không báo lỗi.

### 21.2. Bảng ghi quyết định cấu hình

| Trường | Giá trị minh họa |
|---|---|
| Issue | Proxy HTTPS → app redirect về HTTP |
| App version | Boot 4.2.0, Tomcat 11 |
| Deployment | Embedded JAR |
| Property | `server.request.header.forwarded.strategy` |
| Nguồn docs | Boot 4.2 Common Application Properties + reverse proxy docs |
| Owner | Boot embedded server / Spring request handling |
| Trust constraint | Chỉ ingress được phép ghi X-Forwarded-* |
| Proposed change | `strategy: native` trong staging |
| Validation | Browser Location, isSecure, remote IP, OAuth callback |
| Rollback | Revert config value / release |
| Evidence | Curl headers + proxy/access logs + config origin |

Nếu dùng Boot 3.5, field property trong bảng này sẽ khác; đó là lý do phải gắn version với mọi change record.

### 21.3. Dùng metadata không thay hỏi nguồn

`spring-configuration-metadata.json` được các thư viện/starter cung cấp giúp IDE gợi ý tên, kiểu, deprecated replacement. Tuy nhiên:

- Không phải mọi `@Value` custom property được metadata sinh tự động.
- IDE metadata của dependency chưa update có thể khác runtime.
- A third-party starter có property ngoài danh sách Common Application Properties.
- Khóa sai có thể **không làm ứng dụng fail-fast mặc định**; một số binders bỏ qua unknown keys.

Do đó dùng metadata để phát hiện lỗi sớm nhưng phải kiểm tra startup/runtime và deprecated properties.

## 22. Lab 1 — Chứng minh port, context path và precedence

### 22.1. Mục tiêu

Trên staging/local Spring Boot 4.2 dùng Tomcat embedded:

1. Đặt port 8088 và context-path `/orders`.
2. Gửi request, kiểm tra URL thật.
3. Override bằng OS environment và CLI.
4. Xác nhận property có origin đúng.
5. Reset config và xác nhận không còn override rơi rớt.

### 22.2. Ứng dụng thử nghiệm tối giản

```java
package com.example.orders;

import jakarta.servlet.http.HttpServletRequest;
import java.util.LinkedHashMap;
import java.util.Map;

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
class ServerInfoController {
    @GetMapping("/_lab/server")
    Map<String, Object> serverInfo(HttpServletRequest request) {
        Map<String, Object> details = new LinkedHashMap<>();
        details.put("contextPath", request.getContextPath());
        details.put("scheme", request.getScheme());
        details.put("serverPort", request.getServerPort());
        details.put("secure", request.isSecure());
        details.put("requestURI", request.getRequestURI());
        return details;
    }
}
```

**Chỉ dùng controller này trong lab**, không expose detailed internal topology ra public production. App cần dependencies Spring MVC + embedded Tomcat đúng Boot 4.2; đây không phải toàn bộ build file.

### 22.3. `application.yaml` cho lab

```yaml
spring:
  application:
    name: orders-lab

server:
  port: 8088
  address: 127.0.0.1
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 80
    max-connections: 2048
    connection-timeout: 15s
```

Các số chỉ dùng để minh họa; không khuyến nghị maxConnections 2048 cho production.

### 22.4. Kiểm tra bằng HTTP

```bash
curl --silent --show-error --fail-with-body \
  'http://127.0.0.1:8088/orders/_lab/server'
```

Kỳ vọng có:

```json
{
  "contextPath": "/orders",
  "scheme": "http",
  "serverPort": 8088,
  "secure": false,
  "requestURI": "/orders/_lab/server"
}
```

Đây là output mẫu; Jackson serialization và header forwarding có thể làm giá trị khác trong môi trường proxy. Nếu URL `/orders/orders/_lab/server` mới trả kết quả, kiểm tra có duplicate path tại proxy hoặc @RequestMapping không.

### 22.5. Override bằng CLI

```bash
java -jar orders-lab.jar --server.port=9090
```

Khi chạy theo cách này, URL được bind bởi `server.port=9090` nếu OS/service và lớp cấu hình khác không chặn. Nếu port cũ vẫn đang chiếm bởi process trước, hãy dừng đúng process rồi chạy lại, không khởi động hai instances và kết luận bị override sai.

### 22.6. Override bằng environment

```bash
SERVER_PORT=9191 java -jar orders-lab.jar
```

Ví dụ Bash trên Linux; PowerShell/Windows có cú pháp set environment khác. Sau test, xóa override environment và xác nhận baseline. Trên Kubernetes, các values có thể đến từ ConfigMap/Secret, Helm/Kustomize hoặc container env; phải phân biệt generated manifest với giá trị thực process nhận.

### 22.7. Bài học từ lab

Nếu `application.yaml` ghi 8088 nhưng process nghe 9191, đó là **đúng** khi `SERVER_PORT=9191` thắng. Không sửa source file để “fix” một override hợp lệ; cần xác định config owner và deployment spec.

## 23. Lab 2 — Phân biệt Boot `server.*` với external WAR

### 23.1. Mục tiêu

Đóng cùng ứng dụng Servlet thành WAR, deploy vào Tomcat 11 external qua Context. Cần xác nhận:

- Spring MVC controller vẫn chạy.
- HTTP port/Connector thuộc Tomcat external.
- WAR context-path do Tomcat deployment quyết định.
- AccessLogValve của external Host khác với logging properties trong WAR.
- Boot server factory customizer không điều khiển Connector bên ngoài.

### 23.2. Chuẩn bị

1. Dùng Spring Boot 4.2 và servlet WAR packaging đúng docs.
2. Spring application extends `SpringBootServletInitializer`.
3. Embedded Tomcat starter là provided dependency theo build tool/version.
4. Deploy `orders.war` lên Tomcat 11 tương thích, giữ Connector `8080` do Tomcat quản lý.
5. Xác minh service không expose admin Manager/JMX public.
6. Dùng tài khoản staging và không sửa shared production Context.

### 23.3. Đặt một property cố ý khác port

Trong WAR có:

```yaml
server:
  port: 9999
  servlet:
    context-path: /different
  tomcat:
    threads:
      max: 17
```

Khi WAR chạy **trong external Tomcat**, đừng kỳ vọng nó tạo port 9999, Context /different hoặc Connector threads.max=17. Ứng dụng thường vẫn chạy tại `http://localhost:8080/orders/_lab/server` nếu Tomcat config và Context path như trên.

**Lưu ý:** đây là thử nghiệm để hiểu ownership, không phải khuyến cáo giữ các property gây nhầm lẫn trong WAR production. Sau lab cần xóa settings không thuộc quyền app để tránh người vận hành hiểu sai.

### 23.4. Kiểm tra runtime thuộc tính ở đúng owner

- Xem external `$CATALINA_BASE/conf/server.xml` có Connector port nào.
- Xem Tomcat Manager (được bảo vệ) hoặc Context naming.
- Qua JMX, xem `Catalina:type=ThreadPool` và Connector metrics.
- Gọi Controller lab để xem `contextPath`/`serverPort` thực tế.
- Gọi access log của Tomcat Host để kiểm tra request, không dùng app logger.
- Nếu external Tomcat đã có shared Executor, xem đúng Executor attributes, không suy từ `maxThreads` của Connector.

### 23.5. Ghi lại khác biệt

```text
application.yaml server.port:       9999
external server.xml Connector.port: 8080
observed HTTP listen:              8080

application.yaml context-path:      /different
deployed WAR Context:               /orders
observed request contextPath:       /orders
```

Nếu kết quả khác, điều tra deployment descriptors, reverse proxy path rewrites, extra Connectors hoặc app-generated redirects. Mục đích là chứng minh bằng dữ liệu, không ép output phải giống ví dụ.

## 24. Lab 3 — Bảo vệ forwarded headers qua proxy

### 24.1. Hai đường đi cần phân biệt

Test cùng một endpoint:

```text
Direct (controlled local): http://127.0.0.1:8088/orders/_lab/server
Proxy HTTPS:               https://staging.example.test/orders/_lab/server
```

Mong đợi qua proxy là app hiểu external scheme/host/port phù hợp, không lộ backend address trong redirects.

### 24.2. Bước test

1. Trong staging chỉ cho LB/proxy được phép gọi backend.
2. Cấu hình proxy strip untrusted incoming forwarded headers.
3. Proxy thiết lập `X-Forwarded-Proto=https`, Host/Port đúng public endpoint.
4. Boot 4.2 dùng `server.request.header.forwarded.strategy=native` (hoặc framework theo nhu cầu).
5. Gọi endpoint qua proxy, kiểm tra `scheme=https` và `secure=true` nếu ứng dụng sử dụng forwarded data đúng.
6. Kiểm tra redirect `Location` từ login/trailing slash và Set-Cookie flags.
7. Thử một client không tin cậy gửi giả `X-Forwarded-Proto:http` tới edge; edge phải overwrite/ignore.
8. Kiểm tra proxy log và Spring request attributes không bị double processed.

### 24.3. Các lỗi thường gặp

| Lỗi | Nguyên nhân có thể |
|---|---|
| Redirect từ HTTPS về HTTP | Chưa nhận/trust forwarded proto |
| Login callback sai port | Forwarded Host/Port mismatch |
| Spring thấy IP proxy thay vì client | RemoteIpValve/header trust chưa đúng |
| Client tự đổi Host qua header | Proxy chưa sanitize input |
| Mọi request bị redirect loop | Scheme processed hai lần hoặc sai trust config |
| Cookie Secure không được gửi | Public scheme thực không HTTPS hoặc flags/path sai |

Không mở tin tưởng toàn bộ `X-Forwarded-For` bằng cấu hình “trust all” để sửa log IP. Đây là lỗi bảo mật, không chỉ là lỗi observability.

## 25. Lab 4 — Tuning threads và timeouts có chứng cứ

### 25.1. Thiết kế baseline

Chạy trên staging với workload đại diện:

```text
Request mix: 60% GET, 30% POST form, 10% upload
Steady rate: 100 RPS
Burst rate: 200 RPS for 30 s
Concurrent users: fixed test cohort
External dependencies: staging DB, no real payments
Metrics: edge RPS/5xx/p95/p99; Tomcat threads/conn;
         JDBC pool acquire latency; CPU/GC/RSS
```

Các số là **test fixture minh họa**. Không load test shared production systems hoặc third-party endpoints khi chưa có phê duyệt.

### 25.2. Thử từng thay đổi

| Vòng | Thay đổi | Câu hỏi |
|---|---|---|
| Baseline | Config hiện tại | RPS/p95/5xx/headroom là gì? |
| 1 | `threads.max` 80 → 160 | Có cải thiện throughput hay DB wait tăng? |
| 2 | `keep-alive-timeout` 15s → 30s | Connection churn giảm, idle FD tăng bao nhiêu? |
| 3 | `max-connections` 2048 → 4096 | Có phải đang nghẽn connection slots thật? |
| 4 | `max-parameter-count` 1000 → 2000 | Form hợp lệ cần thêm bao nhiêu parameters? |
| 5 | `server.compression.enabled` false → true | Bandwidth giảm, CPU/p99 tăng không? |

Lặp mỗi vòng với traffic/data tương đương và có cooldown/rollback. Nếu bật `spring.threads.virtual.enabled=true`, `threads.max` không còn cùng semantics, phải lập test suite riêng.

### 25.3. Không tuning theo một request

Một lần `curl` không đo được p99. Sử dụng load tool được phép, đo histogram theo route/status. Kết hợp JFR/GC/DB pool metrics khi latency tăng dù CPU thấp.

### 25.4. Tiêu chí chấp nhận thay đổi

PASS khi:

- RPS đạt mục tiêu với 5xx không tăng.
- p95/p99 ổn hoặc cải thiện.
- Busy threads/DB pool/FD/heap headroom còn đủ.
- Không tạo mới nguy cơ timeout, partial uploads hoặc parser abuse.
- Cấu hình mới được ghi rõ version và owner.
- Có rollback dễ thực hiện và kết quả có thể tái lập.

## 26. Các tình huống troubleshooting thường gặp

### 26.1. Port vẫn là 8080 dù YAML ghi 9090

Các giả thuyết:

1. App là **WAR external Tomcat**, port do `server.xml` quyết định.
2. `SERVER_PORT` hoặc `--server.port` đang override.
3. File `application.yaml` không được load vì profile/location.
4. Có nhiều process/services, request đang tới instance cũ.
5. Main/management port bị nhầm.
6. Application chạy WebFlux/Reactor Netty khác Tomcat.

Đường giải quyết: xác định deployment mode → check runtime startup args/profiles → actuator env origin (secure) → actual listening sockets/Connector.

### 26.2. `server.tomcat.threads.max=500` mà request vẫn chậm

Kiểm tra:

- Virtual threads có đang bật không (thuộc tính không tác dụng như pool max).
- Shared Executor/customizer đang override không.
- JDBC pool, outbound HTTP client, broker có bottleneck không.
- Thread busy hay chỉ đang idle connection pressure.
- CPU, GC pauses, request route latency theo histogram.
- App có code synchronous blocking trong request workers không.

Không tăng maxThreads/DB pool hàng loạt khi chưa đo, vì hệ thống có thể tệ hơn.

### 26.3. Properties từ blog Boot 3.5 bị bỏ qua ở Boot 4.2

Kiểm tra exact key ở Boot 4.2 appendix, deprecated list và configprops. Ví dụ `server.forward-headers-strategy` đã được thay bởi `server.request.header.forwarded.strategy`; `server.tomcat.redirect-context-root` đã chuyển dưới `server.tomcat.servlet.*`.

Sửa tên, chạy integration tests proxy redirects, loại migrator sau khi hoàn tất. Đừng chỉ tin IDE autocomplete nếu resolved build version khác.

### 26.4. HTTP 400 sau upgrade

Phân loại:

- Headers quá lớn: `server.max-http-request-header-size`.
- Form/query có quá nhiều parameters: `server.tomcat.max-parameter-count` (default Boot 4.2 khác 3.5).
- Multi-part parts quá nhiều: `server.tomcat.max-part-count`.
- Invalid path/query chars: client chưa encode URI.
- Proxy body/header limit khác backend.

Đọc Tomcat access logs và Spring controller logs để xác định request bị từ chối **trước hay sau MVC**. Không nới toàn bộ parser limits để che một client bug.

### 26.5. Boot Actuator không truy cập được

Có thể thiếu dependency Actuator, endpoint chưa được expose, security rules chặn, management port/address khác, context path sai hoặc probe tới public proxy không route management endpoint.

Không mở `management.endpoints.web.exposure.include=*` công khai để “debug nhanh”. Dùng least privilege, firewall, TLS và chỉ mở endpoints cần thiết.

### 26.6. Access logs không xuất hiện

- `server.tomcat.accesslog.enabled` có bật không?
- App embedded hay WAR external?
- Directory dựa trên `server.tomcat.basedir` nào, filesystem có writable không?
- Log writer có permission/disk space không?
- Pattern và collector path có khớp không?
- External Host đã có AccessLogValve khác chưa?
- Logs có đang bị giữ trong ephemeral temp path không?

Không tự xóa/kéo logs nhạy cảm ra ngoài môi trường được phê duyệt.

### 26.7. Session cookie không hoạt động qua HTTPS proxy

- Secure/SameSite/Path/Domain có phù hợp không?
- Forwarded proto xử lý đúng chưa?
- Context path của embedded hoặc WAR external có đúng không?
- LB sticky/session replication/external store đã được cấu hình chưa?
- Key/cookie name có trùng với app khác trên cùng domain không?
- Browser có chặn third-party cookie hay policy SameSite quá chặt không?

HTTP 200 không có nghĩa session continuity; thử bằng cùng cookie jar và marker.

### 26.8. Graceful shutdown vẫn gây 502/504

- LB đã ngừng đưa **new requests** tới instance trước SIGTERM chưa?
- Kubernetes endpoint removal/termination grace có đủ không?
- `spring.lifecycle.timeout-per-shutdown-phase` có đủ cho in-flight tasks không?
- Có WebSocket/SSE/live uploads không?
- SIGTERM có đến đúng Java process PID 1 không?
- DB/broker consumers có stop/commit/rollback an toàn không?
- Replacement node có warm-up/readiness đúng không?

Dùng rolling drain/canary với error-budget metric, không chỉ nhìn process exit code.

## 27. Production review: mẫu cấu hình Boot 4.2 sau khi đã xác minh

### 27.1. Ví dụ triển khai qua reverse proxy nội bộ

Giả sử:

```text
Internet clients -> HTTPS ingress -> HTTP/1.1 Tomcat embedded :8080
Spring Boot 4.2, Java 21+, Tomcat 11
Session via external store or stateless identity
Management port only on private admin network
```

YAML minh họa (các giới hạn phải được benchmark):

```yaml
spring:
  application:
    name: orders-api
  threads:
    virtual:
      enabled: false
  servlet:
    encoding:
      charset: UTF-8

server:
  port: 8080
  servlet:
    context-path: /orders
    session:
      timeout: 30m
      cookie:
        http-only: true
        secure: true
        same-site: lax

  request:
    header:
      forwarded:
        strategy: native

  tomcat:
    threads:
      max: 200
      min-spare: 10
    max-connections: 8192
    accept-count: 100
    connection-timeout: 20s
    keep-alive-timeout: 15s
    max-keep-alive-requests: 100
    max-parameter-count: 1000
    servlet:
      redirect-context-root: false
    accesslog:
      enabled: true
      pattern: '%h %t "%r" %s %b %{ms}T'
      rotate: true
      max-days: 14

  compression:
    enabled: true
    min-response-size: 2KB

  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

Những dòng ở đây không phải copy-ready production config. Phải kiểm tra:

- Ingress CIDRs và header sanitize; policy `native` đúng chỉ khi proxy trust được khóa.
- Backend port chỉ reachable từ ingress; nếu hop backend không tin cậy cần TLS/mTLS.
- Paths/redirect/cookies sau HTTPS termination.
- Access log directory writable, có collector và policy dữ liệu.
- JDBC thread/pool capacity và latency khi mất một instance.
- Session store hoặc token model bên ngoài.
- Readiness/probes và shutdown grace ở orchestration layer.
- Header/form limits đáp ứng contract khách hàng hợp lệ.
- Root/management endpoints không public.

### 27.2. Profile khác không nên copy một khối nguyên

Staging có thể đặt port hoặc logging level khác production; local có thể bind 127.0.0.1, production Pod thường cần lắng nghe Pod interface. Dùng profile-specific config để override có kiểm soát, kèm policy tránh bật verbose logs hoặc actuator env endpoint trên production.

### 27.3. Snapshot version cho mỗi release

Để một người on-call về sau đối chiếu đúng docs, lưu metadata:

```text
Spring Boot version: 4.2.0
Spring Framework version: 7.1.x
Embedded Tomcat: 11.0.x (resolved exact patch)
JDK: 21.x or supported
Packaging: executable JAR
HTTP server: Tomcat NIO
Application profile: production
Config sources: mounted file + env + secret manager
Service/ingress routing: versioned manifest
Relevant docs: /spring-boot/4.2/, /tomcat-11.0-doc/
```

Không chỉ ghi “Spring Boot 4” hoặc “Tomcat latest”; khi sự cố xảy ra, minor/patch version có thể ảnh hưởng compatibility và CVE mitigation.

## 28. Checklist cấu hình và nâng cấp `server.*`

### Xác định version và quyền sở hữu

- [ ] Đã xác định chính xác Boot version từ build/runtime.
- [ ] Đã xác định resolved Tomcat patch, JDK và Servlet spec.
- [ ] Biết app chạy embedded JAR, executable WAR hay external WAR.
- [ ] Đã mở docs có version đúng, không chỉ “latest”.
- [ ] Có phân loại property chung/Servlet/Tomcat/Actuator.
- [ ] Không áp `server.port` để cấu hình external Tomcat Connector.
- [ ] Không dùng customizer embedded cho WAR external mà kỳ vọng hiệu lực.
- [ ] Đã kiểm tra deprecated/renamed property khi nâng cấp.
- [ ] Đã xem effective dependency tree và BOM/plugin compatibility.

### HTTP Connector, networking và security

- [ ] Port và bind address đúng với ingress/container network.
- [ ] Context path/DispatcherServlet path/Controller mappings không chồng lặp.
- [ ] Thông số threads/connections/backlog có benchmark/headroom.
- [ ] Virtual threads có được bật không và thread settings còn hiệu lực không.
- [ ] Phân biệt connection timeout, keep-alive và business timeout.
- [ ] Header/form/multipart limits không nới quá mức.
- [ ] HTTP/2 được xác minh ở đúng hop.
- [ ] TLS terminate ở đúng layer, certificate/key được quản lý an toàn.
- [ ] Forwarded headers chỉ được trust từ proxy đáng tin.
- [ ] Không lộ management, JMX và Tomcat backend port public.
- [ ] Session cookie Secure/HttpOnly/SameSite/Path phù hợp.
- [ ] Compression/encoding/caching không phá contract hay tạo side effects.

### Runtime verification

- [ ] Biết active profiles và config data sources thực tế.
- [ ] Đã đối chiếu Env origin/Configprops với runtime settings.
- [ ] Đã xác minh actual listening socket/Connector port.
- [ ] Đã đo context path, scheme, redirects, forwarded IP tại staging.
- [ ] Đã xác minh session timeout/cookie và failover state.
- [ ] Access logs ghi đúng status/latency unit, không rò secrets.
- [ ] Có public 5xx, p95/p99, RPS và saturation dashboard.
- [ ] Đã xác nhận các giá trị mặc định khác nhau giữa Boot 3.5/4.2.
- [ ] Đã kiểm tra graceful shutdown với LB drain.
- [ ] Có rollback và recorded config diff sau rollout.

### Migration 3.5 → 4.2

- [ ] Thay `server.forward-headers-strategy` bằng `server.request.header.forwarded.strategy`.
- [ ] Thay `server.tomcat.redirect-context-root` bằng `server.tomcat.servlet.redirect-context-root`.
- [ ] Thay `server.tomcat.use-relative-redirects` bằng `server.tomcat.servlet.use-relative-redirects`.
- [ ] Thay `server.tomcat.additional-tld-skip-patterns` bằng `server.tomcat.servlet.additional-tld-skip-patterns`.
- [ ] Xem lại `server.servlet.encoding.*` và `spring.servlet.encoding.*`.
- [ ] Kiểm tra `remoteip.internal-proxies` trust list/regex semantics.
- [ ] Kiểm tra `max-parameter-count` default thay đổi (10000 → 1000).
- [ ] Test redirect relative/absolute changes và OAuth/cookie flows.
- [ ] Update package imports của Tomcat customizers cho Boot 4.2.
- [ ] Test request parsing, multipart, client uploads và proxy.
- [ ] Loại bỏ properties migrator sau khi hoàn thành chuyển đổi.
- [ ] Đánh giá startup, health, shutdown, capacity và session continuity.

## 29. Những điểm cần nhớ

1. `server.*` của Spring Boot là **lớp cấu hình** web server, không tự thay thế Apache Tomcat hoặc các file cấu hình của external container.
2. Boot embedded và WAR external có **quyền sở hữu Connector/Context/TLS khác nhau**; trước khi chỉnh property phải xác định mode.
3. Spring Boot 4.2.0 dùng Tomcat 11/Servlet 6.1; Boot 3.5.16 dùng Tomcat 10.1/Servlet 6.0 theo official system requirements.
4. Luôn pin docs bằng version trong URL; property appendix, how-to, API, migration và Tomcat docs giải quyết các câu hỏi khác nhau.
5. `server.port` không điều khiển external Tomcat; `server.servlet.context-path` không tự đặt tên Context khi WAR được container deploy.
6. `server.tomcat.threads.max`, `max-connections` và `accept-count` là ba giới hạn khác nhau; 200 threads không đồng nghĩa 200 sockets.
7. `connection-timeout` không phải timeout nghiệp vụ; `keep-alive-timeout` là chờ request HTTP tiếp theo.
8. `server.http2.enabled=true` chỉ có hiệu lực khi đúng environment/protocol và không bảo đảm mọi hop đều HTTP/2.
9. HTTPS tại LB đòi hỏi forwarded-proto/Host handling có trust boundary; không chấp nhận spoofed X-Forwarded headers.
10. Spring Boot 4.2 dùng `server.request.header.forwarded.strategy` thay cho `server.forward-headers-strategy` của 3.5.
11. Một số Tomcat properties chuyển vào `server.tomcat.servlet.*`; defaults như `max-parameter-count` và redirect behavior có thể thay đổi.
12. Ở Boot 4.2, Servlet encoding filter dùng `spring.servlet.encoding.*`, khác `server.servlet.encoding.*` của Boot 3.5.
13. Boot `server.ssl.bundle` và `server.ssl.*` điều khiển TLS inbound ở embedded server, không thay TLS config external Tomcat.
14. `server.servlet.session.persistent=true` không tự tạo cluster HA; cần state architecture có chủ đích.
15. `server.tomcat.accesslog.*` là Tomcat access log embedded, khác `logging.level.*` và proxy logs.
16. `TomcatServletWebServerFactory` customizer là cho **embedded Tomcat**; API/import đúng Boot version.
17. `server.shutdown=graceful` vẫn cần LB drain, deadline, readiness và cleanup của ứng dụng; hard crash là vấn đề khác.
18. `/actuator/env` và `/actuator/configprops` giúp tìm nguồn config nhưng phải bảo vệ secrets và không thay runtime Connector inspection.
19. Khóa sai/legacy có thể bị bỏ qua hoặc tạm hỗ trợ; startup success **không** là bằng chứng config có hiệu lực.
20. Mọi thay đổi phải có **bằng chứng**: phiên bản, config source, unit, runtime observation, test và rollback.

## Tài liệu tham chiếu chính thức và phạm vi phiên bản

Những tên property, defaults và khác biệt đã được đối chiếu với tài liệu chính thức được công bố ngày **28/11/2026**. Các URLs cố định theo nhánh giúp người đọc tránh nhầm tài liệu khi Spring Boot có bản stable mới hơn. Khi dùng patch/feature release khác, kiểm tra lại release notes, dependency versions và deprecated property list trước khi áp dụng.

### Spring Boot 4.2

- [Spring Boot 4.2 — System Requirements](https://docs.spring.io/spring-boot/4.2/system-requirements.html)
- [Spring Boot 4.2 — Common Application Properties](https://docs.spring.io/spring-boot/4.2/appendix/application-properties/)
- [Spring Boot 4.2 — Deprecated Application Properties](https://docs.spring.io/spring-boot/4.2/appendix/deprecated-application-properties/)
- [Spring Boot 4.2 — Embedded Web Servers How-To](https://docs.spring.io/spring-boot/4.2/how-to/webserver.html)
- [Spring Boot 4.2 — Servlet Web Applications](https://docs.spring.io/spring-boot/4.2/reference/web/servlet.html)
- [Spring Boot 4.2 — Traditional WAR Deployment](https://docs.spring.io/spring-boot/4.2/how-to/deployment/traditional-deployment.html)
- [Spring Boot 4.2 — Externalized Configuration](https://docs.spring.io/spring-boot/4.2/reference/features/external-config.html)
- [Spring Boot 4.2 — Actuator Endpoints](https://docs.spring.io/spring-boot/4.2/reference/actuator/endpoints.html)
- [Spring Boot 4.2 — Upgrading and Properties Migrator](https://docs.spring.io/spring-boot/4.2/upgrading.html)
- [Spring Boot 4.2 — SSL](https://docs.spring.io/spring-boot/4.2/reference/features/ssl.html)
- [Spring Boot 4.2 — Dependency Versions](https://docs.spring.io/spring-boot/4.2/appendix/dependency-versions/)

### Spring Boot 3.5 để đối chiếu

- [Spring Boot 3.5 — System Requirements](https://docs.spring.io/spring-boot/3.5/system-requirements.html)
- [Spring Boot 3.5 — Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
- [Spring Boot 3.5 — Embedded Web Servers](https://docs.spring.io/spring-boot/3.5/how-to/webserver.html)
- [Spring Boot 3.5 — Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html)
- [Spring Boot 3.5 — Traditional Deployment](https://docs.spring.io/spring-boot/3.5/how-to/deployment/traditional-deployment.html)

### Apache Tomcat

- [Apache Tomcat 11 — HTTP Connector Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — HTTP/2 Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http2.html)
- [Apache Tomcat 11 — Context Reference](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — Valve Reference / AccessLogValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — SSL/TLS Configuration](https://tomcat.apache.org/tomcat-11.0-doc/ssl-howto.html)
- [Apache Tomcat 11 — Monitoring and JMX](https://tomcat.apache.org/tomcat-11.0-doc/monitoring.html)
- [Apache Tomcat 10.1 — HTTP Connector Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html)


