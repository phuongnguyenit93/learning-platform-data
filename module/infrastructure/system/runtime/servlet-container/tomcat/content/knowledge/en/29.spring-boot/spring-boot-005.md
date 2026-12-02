# WebServerFactoryCustomizer và tùy biến Tomcat

Trong ứng dụng **Spring Boot** chạy trên nền Servlet, một cách thông dụng để phục vụ HTTP là đóng gói **Apache Tomcat Embedded** cùng ứng dụng. Spring Boot tự tạo Web Server Factory, khởi động Connector và Servlet Context; người phát triển chủ yếu viết Controller, Filter và các bean nghiệp vụ. Tuy nhiên, khi hệ thống cần tinh chỉnh thread pool, timeout, connection limits, Servlet Context hoặc Valve, chỉ sử dụng các mặc định của framework có thể không đủ.

**`WebServerFactoryCustomizer`** là extension point của Spring Boot cho phép can thiệp vào **factory tạo embedded web server trước khi server được khởi động**. Khi ứng dụng dùng Tomcat, một customizer có thể nhắm tới **`TomcatServletWebServerFactory`** để truy cập API của Tomcat; còn các cấu hình đơn giản như port, context path, threads và access log thường đã có sẵn **`server.*` properties**.

Mục tiêu của bài là hiểu ranh giới giữa cấu hình Spring Boot và Tomcat gốc, viết customizer an toàn, lý giải thứ tự áp dụng cấu hình, quản lý Connector/Context/Valve đúng lifecycle, rồi kiểm chứng trên HTTP endpoint, JMX/metrics và log thực tế. Nội dung nằm trong phạm vi module `RUNTIME_SERVLET_CONTAINER_TOMCAT`: dù Spring Boot cung cấp auto-configuration, Servlet lifecycle, thread processing, classloader, session, TLS, logging và hiệu năng vẫn là các đặc tính của **Tomcat đang chạy bên trong JVM**.

> Các ví dụ Java chọn **Spring Boot 3.x, Java 17 và Tomcat 10.1/Jakarta Servlet** làm nền minh họa. Tên API và danh mục configuration properties có thể khác ở các dòng Boot/Tomcat; hãy kiểm tra version được tổ chức phê duyệt, BOM và runtime thực tế trước khi đưa vào production. Bài không dùng hoặc khuyến nghị một patch release cố định chưa được kiểm chứng.

## 1. Vì sao cần tùy biến embedded Tomcat?

Trong môi trường production, team có thể cần:

- Giới hạn số HTTP worker threads, số kết nối, keep-alive và thời gian chờ phù hợp tải đo được.
- Đặt Servlet Context path khác `/` hoặc thêm các setting riêng cho Context.
- Gắn Tomcat `Valve` để ghi access log, chuẩn hóa trusted proxy metadata hoặc xử lý chức năng container-level phù hợp.
- Kích hoạt HTTPS/HTTP/2, kết nối quản trị nội bộ hoặc giao diện khác, nhưng không mở thêm listener trái với chính sách mạng.
- Cấu hình điều kiện theo môi trường mà `application.properties` không biểu diễn được.
- Đảm bảo Tomcat nhận các resource/Connector customizers trước khi Context và Connector start.

**Không phải nhu cầu nào cũng cần Java customizer.** Boot đã có property binding cho nhiều thiết lập. Nếu có thể biểu đạt bằng một cấu hình rõ ràng, kiểm thử được và không chồng chéo, nên ưu tiên property thay vì viết code đụng trực tiếp vào container internals.

### 1.1. Ví dụ yêu cầu

Dịch vụ `orders` phục vụ REST API sau Nginx. Bạn muốn:

1. Port chính là 8080, Context path `/orders`.
2. HTTP worker pool tối đa 200 threads, accept backlog setting 100, giới hạn connections có cơ sở.
3. Giới hạn keep-alive requests trong những kết nối kéo dài.
4. Ghi access log với request ID do trusted ingress tạo.
5. Chỉ nhận `X-Forwarded-*` từ proxy đáng tin và trả HTTPS redirects đúng.
6. Không lộ các cổng phụ, actuator, JMX và thông tin nhạy cảm ra Internet.

Những mục đầu nên xem **`server.*` properties**. Những tùy biến chưa được framework expose hoặc có điều kiện phức tạp mới dùng **`WebServerFactoryCustomizer<TomcatServletWebServerFactory>`**.

## 2. Spring Boot tạo Tomcat bằng cách nào?

Khi trên classpath có Spring MVC/Servlet runtime và embedded Tomcat phù hợp, Spring Boot kích hoạt servlet web application context và cấu hình factory của Tomcat. Luồng đơn giản hóa:

~~~mermaid
flowchart TD
    A[SpringApplication.run] --> B[Servlet WebApplicationContext]
    B --> C[Auto-configuration]
    C --> D[TomcatServletWebServerFactory bean]
    P[server.* properties] --> E[Boot WebServerFactoryCustomizers]
    U[User WebServerFactoryCustomizer beans] --> E
    D --> E
    E --> F[Configured Tomcat factory]
    F --> G[Tomcat + Connector + Context]
    G --> H[Servlet/Filter/Listener registration]
    H --> I[Web server running]
~~~

Các thành phần cần phân biệt:

| Thành phần | Vai trò |
|---|---|
| `ServletWebServerApplicationContext` | Spring ApplicationContext dành cho Servlet web server, phối hợp tạo/khởi động server |
| `ServletWebServerFactory` | Contract tạo web server cho Servlet stack |
| `ConfigurableServletWebServerFactory` | API cấu hình chung như port, context path, error pages |
| `TomcatServletWebServerFactory` | Implementation tạo embedded Tomcat |
| `WebServerFactoryCustomizer<T>` | Gọi `customize(T factory)` để tinh chỉnh factory trước khi server start |
| `TomcatConnectorCustomizer` | Callback áp lên Tomcat Connector được factory quản lý |
| `TomcatContextCustomizer` | Callback áp lên Tomcat `Context` |
| `Valve` | Thành phần container pipeline, ví dụ `AccessLogValve` |
| `WebServerInitializedEvent` | Tín hiệu web server đã khởi tạo, có thể đọc cổng thực tế |

Ở dòng Boot tương ứng, auto-configuration tạo factory theo điều kiện **không có bean factory tương đương đã khai báo**. Nếu ứng dụng tự định nghĩa một `TomcatServletWebServerFactory`, phần tạo factory mặc định có thể nhường chỗ cho bean đó. Tuy nhiên, các `WebServerFactoryCustomizer` phù hợp vẫn có thể được áp dụng trên factory do người dùng tạo; không nên nhầm “tự cung cấp factory” với “Boot không chạy customizers nữa”.

### 2.1. Customizer được gọi khi nào?

Trong quy trình tạo bean, Boot sử dụng cơ chế post-processing để gọi các factory customizers **trước khi factory sinh ra web server**. Vì vậy:

- `customize(...)` là bước **cấu hình lúc startup**, không phải callback cho từng HTTP request.
- Không nên gọi `tomcat.start()`, `connector.start()` hoặc tự quản lý server lifecycle bên trong customizer.
- Không giả định có thể sửa mọi property của Connector sau khi đã bind/start.
- Thay đổi cấu hình bean qua một API runtime khác không tự động gọi lại toàn bộ customizers.
- Với thay đổi cần restart/redeploy, nên thực hiện rolling rollout và xác minh setting ở instance mới.

### 2.2. Servlet stack và reactive stack

Bài này tập trung vào **Spring MVC/Servlet với TomcatServletWebServerFactory**. Nếu ứng dụng dùng WebFlux thuần với Reactor Netty, loại factory là **ReactiveWebServerFactory**, và một customizer chỉ nhắm `TomcatServletWebServerFactory` sẽ không áp dụng. WebFlux cũng có thể chạy với một servlet-based runtime theo topology cụ thể, nên hãy xác minh **web application type và server factory thực tế**, không quyết định chỉ bằng tên starter trong POM.

## 3. Cấu hình nào nên dùng `application.properties`?

Trước khi viết Java code, xem những settings Spring Boot expose cho Tomcat. Ví dụ minh họa với Boot 3.x:

~~~properties
spring.application.name=orders-service

server.port=8080
server.servlet.context-path=/orders

# Worker threads/connection capacity.
server.tomcat.threads.max=200
server.tomcat.threads.min-spare=20
server.tomcat.max-connections=8192
server.tomcat.accept-count=100

# HTTP/1.1 keep-alive và connection timeout.
server.tomcat.connection-timeout=20s
server.tomcat.keep-alive-timeout=20s
server.tomcat.max-keep-alive-requests=100

# HTTP access log (cần writable directory và log collection).
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.pattern=%h %t "%m %U" %s %b %D

# Servlet session: chính sách thực tế tùy ứng dụng.
server.servlet.session.timeout=30m
server.servlet.session.cookie.http-only=true

# Chỉ dùng nếu proxy phía trước thực sự đáng tin và cấu hình đầy đủ.
# server.forward-headers-strategy=native
~~~

**Giải thích:**

- `server.port` và `server.servlet.context-path` là cấu hình ở tầng Boot.
- `server.tomcat.threads.max/min-spare` cấu hình Tomcat worker capacity trong topology tương ứng. Nếu ứng dụng khai báo shared Executor/connector đặc biệt, cần kiểm tra pool **thực sự** xử lý request.
- `server.tomcat.max-connections` khác `server.tomcat.threads.max`: HTTP keep-alive connections không nhất thiết giữ worker trong toàn bộ thời gian idle.
- `server.tomcat.accept-count` là thiết lập accept backlog, **không phải đồng hồ đo số request đang queue**.
- `connection-timeout`, `keep-alive-timeout` và `max-keep-alive-requests` giải quyết các thời điểm khác nhau của connection, không phải business request deadline.
- `accesslog.enabled` chỉ bật access log của Tomcat. Application logging, proxy logs và request correlation ID còn cần cấu hình riêng.
- `http-only` làm cookie khó bị đọc bởi browser JavaScript, nhưng không thay yêu cầu HTTPS/Secure/SameSite và bảo vệ session fixation.

**Quan trọng:** các property names và default values có thể thay đổi giữa các dòng Boot. Một property không được binding vì sai tên có thể để Tomcat chạy với default; phải quan sát **effective runtime config** thay vì suy từ sự hiện diện của dòng text.

### 3.1. Phân biệt property, bean customizer và direct Tomcat API

| Nhu cầu | Cách ưu tiên | Khi nào dùng code |
|---|---|---|
| Port, context path, session timeout | `server.*` properties | Khi phải tính theo profile/logic không biểu diễn được |
| Thread/connection limits, basic timeout | `server.tomcat.*` | Khi cần một option chưa được expose hoặc sửa theo Connector cụ thể |
| Access log | `server.tomcat.accesslog.*` | Khi cần Valve khác hoặc pattern behavior ngoài cấu hình sẵn |
| Trusted proxy forwarding | `server.forward-headers-strategy` + trusted proxy settings | Khi cần custom chain, sau đánh giá security |
| Servlet-level Filters/Listeners | `@Bean FilterRegistrationBean`/Servlet registration | Khi xử lý request ở ứng dụng, không phải container Valve |
| Tomcat Connector options nâng cao | `TomcatConnectorCustomizer` | Khi không có property tương đương |
| Context-level Tomcat settings | `TomcatContextCustomizer` | Khi có lý do container-specific đã kiểm chứng |
| Truy vấn port thực sau startup | Event hoặc test `@LocalServerPort` | Không dùng factory customizer để đo port đã bind |

**Đặt cùng một setting ở hai nơi có thể tạo xung đột.** Ví dụ `server.tomcat.max-connections=8192` nhưng user customizer lại gọi `setMaxConnections(10000)`. Giá trị thực tế phụ thuộc thứ tự customizer và việc Connector được tạo; cấu hình “source of truth” phải rõ ràng, không nên dựa vào thứ tự ngẫu nhiên.

## 4. Tạo một `WebServerFactoryCustomizer` đầu tiên

Generic customizer nhắm API Servlet web server:

~~~java
package com.example.orders.config;

import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.boot.web.servlet.server.ConfigurableServletWebServerFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class GenericWebServerConfig {

    @Bean
    WebServerFactoryCustomizer<ConfigurableServletWebServerFactory>
    genericServerCustomizer() {
        return factory -> {
            factory.setPort(8080);
            factory.setContextPath("/orders");
        };
    }
}
~~~

Mục đích của ví dụ là cho thấy **cú pháp và nơi extension point được gọi**, không phải khuyến nghị hardcode port/context path trong mọi môi trường. Với hai settings này, sử dụng `server.port` và `server.servlet.context-path` trong external configuration thường tốt hơn.

### 4.1. Generic type quyết định phạm vi

`WebServerFactoryCustomizer<ConfigurableServletWebServerFactory>` áp dụng cho factory tương thích contract đó trong Servlet stack; nó không có API Tomcat-specific như `addConnectorCustomizers(...)`. Khi cần dùng Tomcat classes, hãy nhắm trực tiếp:

~~~java
WebServerFactoryCustomizer<TomcatServletWebServerFactory>
~~~

Điều đó giúp:

- Compiler biết kiểu factory, không cần cast không an toàn.
- Rõ ứng dụng đang phụ thuộc Tomcat; nếu đổi sang Jetty/Undertow, customizer này không còn phù hợp và cần được xem xét.
- Không làm framework phải ép mọi web server implementation hiểu Tomcat Connector/Valve.

### 4.2. Customizer không phải `TomcatServletWebServerFactory` bean

Đừng viết một bean factory mới chỉ để đổi một tham số:

~~~java
// Cần cân nhắc kỹ: tự định nghĩa factory có thể làm auto-configuration
// mặc định backing-off và buộc bạn đảm nhận thêm trách nhiệm.
@Bean
TomcatServletWebServerFactory replacementFactory() {
    return new TomcatServletWebServerFactory();
}
~~~

Nếu chỉ cần thêm Connector setting, ưu tiên customizer trên factory do Boot tạo. Chỉ cung cấp factory bean đầy đủ khi cần **thay chiến lược tạo server** và đã hiểu tất cả auto-configuration đang bị thay thế.

## 5. Tùy biến Tomcat Connector bằng Java code

Một Connector có `ProtocolHandler` thực hiện HTTP parsing, quản lý sockets và tương tác với worker threads/Executor. Với Tomcat HTTP/1.1 NIO phổ biến, protocol handler có thể là subtype của `AbstractHttp11Protocol`.

Ví dụ một customizer cho `TomcatServletWebServerFactory`:

~~~java
package com.example.orders.config;

import org.apache.coyote.http11.AbstractHttp11Protocol;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TomcatConnectorTuning {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tomcatConnectorCustomizer() {
        return factory -> factory.addConnectorCustomizers(connector -> {
            var handler = connector.getProtocolHandler();

            if (handler instanceof AbstractHttp11Protocol<?> http11) {
                http11.setConnectionTimeout(20_000);
                http11.setMaxConnections(8192);
                http11.setMaxKeepAliveRequests(100);
            }
        });
    }
}
~~~

Đây là **đoạn minh họa cú pháp Boot 3.x/Tomcat 10.1**; các số 20.000 ms/8.192/100 không phải khuyến nghị cấu hình chung. Cần kiểm tra đúng API trong Tomcat artifact và runtime đã chọn trước khi phát hành.

### 5.1. Vì sao dùng `addConnectorCustomizers`?

`TomcatServletWebServerFactory` sẽ tạo các Connector theo lifecycle của nó. `addConnectorCustomizers(...)` cho phép đăng ký callback xử lý Connector **trước khi Tomcat start**, thay vì tìm Connector sau startup rồi sửa qua side effect.

Các lợi ích:

- Boot vẫn sở hữu factory/server lifecycle và nhiều setting mặc định.
- Có thể kiểm tra `ProtocolHandler` rồi chỉ áp dụng tùy chỉnh cho loại tương thích.
- Không tự tạo một Tomcat server thứ hai trong ApplicationContext.
- Tùy chỉnh được mô tả bằng một bean dễ kiểm thử/review.

### 5.2. Tránh cast thẳng sang class implementation

Ví dụ rủi ro:

~~~java
// KHÔNG KHUYẾN NGHỊ: giả định mọi Connector đều là NIO HTTP/1.1.
var protocol = (org.apache.coyote.http11.Http11NioProtocol)
        connector.getProtocolHandler();
~~~

Nếu Connector được đổi sang handler khác, cast có thể thất bại lúc khởi động. Dùng `instanceof` với API chung phù hợp hoặc thất bại có kiểm soát nếu **yêu cầu của ứng dụng thực sự bắt buộc** handler cụ thể. Đừng im lặng bỏ qua một tuning critical rồi báo đã áp dụng thành công.

### 5.3. Đơn vị và phạm vi của các settings

| Option | Ý nghĩa | Giới hạn của cách diễn giải |
|---|---|---|
| `setConnectionTimeout(20000)` | Timeout kết nối/đọc ở những giai đoạn Tomcat định nghĩa, đơn vị milliseconds | Không thay business transaction timeout |
| `setMaxConnections(8192)` | Giới hạn concurrent connections quản lý bởi ProtocolHandler | Không đồng nghĩa 8192 threads chạy Servlet |
| `setMaxKeepAliveRequests(100)` | Giới hạn requests tái sử dụng trên connection | Không phải giới hạn tổng HTTP requests/second |
| `maxThreads` hoặc shared Executor | Worker concurrency | Có thể thuộc Executor ngoài ProtocolHandler |
| `acceptCount` | Accept/backlog configuration | Không phải queue-depth metric |
| `maxPostSize` | Form/parameter parsing scope theo Connector | Không phải global raw-body upload cap |

Nếu một request giữ worker lâu vì database/API chậm, tăng `maxConnections` không tăng năng lực database. Ngược lại, keep-alive sockets nhiều có thể tiêu thụ file descriptors/native memory dù worker busy thấp.

### 5.4. Option không được Spring Boot expose

Trong một số use case, container có setter hỗ trợ nhưng Boot không có property tương ứng. Có thể dùng `connector.setProperty("name", "value")` hoặc setter trực tiếp trên handler, **sau khi xác nhận option/property trên phiên bản Tomcat**. Chỉ gọi `setProperty` rồi không kiểm tra hiệu lực rất dễ tạo cấu hình im lặng không áp dụng do typo, alias hoặc option không thuộc handler đó.

### 5.5. Tại sao nên giữ phần lớn settings trong property?

Nếu hệ thống dùng `server.tomcat.threads.max` từ environment, người vận hành có thể điều chỉnh bằng configuration pipeline và so sánh giữa environments. Một customizer Java hardcode same setting khiến effective value khó dự đoán, đòi rebuild artifact và dễ gây drift. Với những option Boot đã hỗ trợ, **property-first, code-second** là nguyên tắc giảm chi phí vận hành.

## 6. Tùy biến Servlet Context và Valve

Tomcat có nhiều điểm mở rộng khác nhau. Cần phân biệt:

- **Connector:** giao thức/network và connection/worker behavior.
- **Context:** một web application, ServletContext, session, resources, lifecycle và deployment settings.
- **Valve:** thành phần trong Catalina pipeline của Engine/Host/Context, có thể thấy request **trước hoặc sau** khi vào Servlet Filter tùy vị trí.
- **Servlet Filter:** chạy trong pipeline của Servlet application, có quyền xử lý application request/response.
- **Spring MVC HandlerInterceptor:** được gọi trong dispatch của Spring MVC, không bao phủ mọi Container-level request/error.

### 6.1. Tomcat Context customizer

Ví dụ một Context-level setting Tomcat-specific, khi **đã quyết định không sử dụng property tương đương**:

~~~java
package com.example.orders.config;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TomcatContextConfig {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tomcatContextCustomizer() {
        return factory -> factory.addContextCustomizers(context -> {
            context.setUseHttpOnly(true);
        });
    }
}
~~~

`useHttpOnly` liên quan HTTP-only session cookies trong Context. **Trong Spring Boot, property `server.servlet.session.cookie.http-only=true` thường là cách rõ ràng hơn.** Ví dụ chỉ cho thấy API `addContextCustomizers(...)` và phạm vi của nó. Các session cookie flags khác như Secure/SameSite/domain/path cũng cần cấu hình phù hợp TLS proxy, browser và security policy; HttpOnly không phải cơ chế xác thực.

### 6.2. Tomcat AccessLogValve

Tomcat hỗ trợ `AccessLogValve` để ghi HTTP access log theo pattern. Nếu cần tự tạo Valve thay vì property:

~~~java
package com.example.orders.config;

import org.apache.catalina.valves.AccessLogValve;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TomcatAccessLogConfig {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    accessLogValveCustomizer() {
        return factory -> {
            AccessLogValve valve = new AccessLogValve();
            valve.setDirectory("logs");
            valve.setPrefix("orders_access");
            valve.setSuffix(".log");
            valve.setPattern(
                "%h %t \"%m %U %H\" %s %b %D rid=%{X-Request-ID}i");
            valve.setRotatable(true);

            factory.addContextValves(valve);
        };
    }
}
~~~

**Không bật đồng thời `server.tomcat.accesslog.enabled=true` và tự gắn một `AccessLogValve` mà không có chủ đích**: có thể tạo hai access logs cho cùng request, tăng I/O và gây nhiễu collector. Chọn một chủ sở hữu logging config.

Pattern `%{X-Request-ID}i` lấy request header do ingress cung cấp. Header này **không được tin chỉ vì có tên X-Request-ID**: Internet client có thể giả mạo. Trusted edge nên tạo/chuẩn hóa, giới hạn ký tự và ghi đè header; Tomcat backend cần được bảo vệ khỏi bypass. Không dùng request ID làm session credential, RBAC hay quyền tra cứu log.

**Vị trí Valve có ý nghĩa.** Context Valve có thể quan sát khác Engine/Host Valve với lỗi xảy ra trước mapping Context. Với mục tiêu access logging toàn server hoặc các lỗi 404 trước Servlet, cần đánh giá việc gắn Valve ở scope phù hợp. Những khác biệt này không được sửa bằng cách tùy tiện gắn thêm ba Valve trùng chức năng.

### 6.3. Engine Valve và trusted reverse proxy

`TomcatServletWebServerFactory` có cơ chế thêm Engine Valve; `RemoteIpValve` thuộc nhóm xử lý remote IP, scheme/host và trusted proxy semantics. Tuy nhiên, **không nên vừa bật forward headers handling của Boot, vừa tạo một RemoteIpValve tùy biến khác mà chưa kiểm chứng**. Cấu hình trùng có thể làm sai scheme, tạo redirect loop hoặc tin địa chỉ do client giả.

Một thiết kế an toàn cần:

1. Nhận diện Nginx/CDN/LB nào thực sự đáng tin.
2. Chặn truy cập trực tiếp vào embedded Tomcat backend nếu không phải public listener.
3. Xác định headers được proxy ghi đè (`X-Forwarded-For`, `X-Forwarded-Proto` hoặc chuẩn `Forwarded`).
4. Giới hạn dải trusted proxy/internal proxy rõ ràng.
5. Kiểm tra IP thật, `request.isSecure()`, redirect URL, cookie Secure flag và access logs qua từng hop.

### 6.4. Đừng dùng Valve thay toàn bộ security filter chain

Valve thường ở lớp container. Authentication/authorization, CSRF, session fixation defense và quyền nghiệp vụ vẫn nên do security framework/app thực hiện đúng chỗ. Một custom Valve không tự có các bảo đảm của Spring Security; phải hiểu lifecycle và order để tránh bỏ qua những request/error paths.

## 7. Phân biệt các điểm mở rộng theo luồng request

~~~mermaid
flowchart TD
    C[Client] --> P[Trusted reverse proxy]
    P --> K[Tomcat Connector & ProtocolHandler]
    K --> E[Catalina Engine/Host Valves]
    E --> X[Catalina Context Valves]
    X --> F[Servlet Filter chain]
    F --> DS[DispatcherServlet]
    DS --> I[Spring MVC Interceptor]
    I --> H[Controller/Service]
    H --> DB[(Database / downstream)]
~~~

Bảng chọn điểm can thiệp:

| Công việc | Nên đặt tại | Vì sao |
|---|---|---|
| Connection timeout, max connections | Connector/ProtocolHandler | Áp dụng trước Servlet dispatch |
| HTTP access log cho container requests | AccessLogValve hoặc ingress | Có thể bao phủ request không đi tới Controller |
| Request ID gắn vào MDC ứng dụng | Servlet Filter | Có `try/finally`, cleanup trên worker |
| Authentication/authorization | Spring Security/Servlet security | Scope phù hợp identity/permissions |
| MVC request transformations | Interceptor, argument resolvers | Thuộc logic Spring MVC |
| Servlet init/session/context settings | Context/Servlet registration | Lifecycle/context-specific |
| HTTP-to-HTTPS, public body limit | Edge/proxy và backend policy | Bảo vệ trước khi request tới app |
| Metric HTTP business operation | Spring/Micrometer/custom instrumentation | Hiểu SLI nghiệp vụ |

Một customizer **không** là nơi tốt để ghi log từng request hoặc đọc JWT, vì `customize(factory)` chạy một lần lúc startup. Muốn request correlation ID trong MDC, dùng Filter có cleanup, không giữ `HttpServletRequest` trong singleton customizer.

## 8. Thứ tự áp dụng customizers và xung đột cấu hình

Spring Boot có các customizers từ auto-configuration và customizers do người dùng khai báo. Thứ tự được quy định bởi cơ chế ordering/BeanPostProcessor của framework, không nên giả định “class được scan sau thì giá trị thắng”.

Ví dụ có hai nguồn:

~~~properties
server.tomcat.max-connections=8192
~~~

và:

~~~java
// Trong Tomcat Connector customizer khác:
http11.setMaxConnections(4096);
~~~

Một trong hai giá trị sẽ là **effective value**, nhưng dựa vào văn bản POM hoặc số thứ tự dòng trong source để dự đoán là không đáng tin khi nâng cấp Spring Boot hoặc bổ sung thêm customizer.

### 8.1. `@Order` hoặc `Ordered` có thể hỗ trợ, nhưng không là thiết kế tối ưu

Nếu nhiều customizers cần phối hợp, có thể dùng `Ordered` hoặc order metadata theo cơ chế Boot đang hỗ trợ. Tuy nhiên:

- `HIGHEST_PRECEDENCE` thông thường được áp dụng trước trong order sorting; nó không có nghĩa “luôn ghi đè cuối cùng”.
- Không tự giả định class tùy biến chạy trước/sau `ServerProperties` hoặc Tomcat auto customizers nếu chưa kiểm chứng startup implementation.
- Các customizers khác nhau có thể thay nhau ghi vào cùng field hoặc đăng ký thêm callback được gọi sau.
- Cách ít lỗi nhất là **mỗi setting có một owner**; tránh cùng thay một option ở property, customizer và factory bean.

Nếu cần đảm bảo một policy bắt buộc, hãy viết **integration test/diagnostic** kiểm tra effective value sau khi factory khởi tạo/server start. Thứ tự customizer chỉ là cơ chế, không thay bằng chứng runtime.

### 8.2. Cảnh giác với bean initialization sớm

Factory customizers được dùng trong giai đoạn khởi tạo web server và application context. Đừng đặt công việc nặng/side effects trong `customize()`:

- Không query database để suy `maxThreads` nếu DB có thể chưa sẵn sàng.
- Không tạo background threads, schedulers hoặc JDBC pools mới chỉ để set Connector field.
- Không giữ reference lâu dài tới mutable Tomcat server internals trong singleton app bean.
- Không tự khởi động Connector hoặc gọi `refresh()` context.
- Không log secret config hoặc thay đổi hệ thống bên ngoài lúc auto-configuration đang chạy.

Khi cần giá trị theo môi trường, inject một cấu hình immutable đã được validate hoặc dùng property binding; thất bại rõ ở startup khi config không hợp lệ tốt hơn khởi động với setting sai rồi gặp lỗi production.

## 9. Giới hạn thread/connection và bài toán hiệu năng

Tùy biến Tomcat nên xuất phát từ **đo tải và hiểu bottleneck**, không từ việc sao chép những con số “tối ưu” trên Internet.

### 9.1. Worker threads, sockets và backlog là ba thứ khác nhau

- **Worker threads:** thực thi code request/Servlet. Blocking DB/HTTP call có thể giữ worker mà không dùng CPU.
- **Open connections:** các TCP connections được Connector quản lý. NIO keep-alive idle connections không mặc nhiên giữ worker thread liên tục.
- **Accept backlog/`acceptCount`:** tham số tác động lên khâu chấp nhận connection tùy OS/Connector, **không phải metric đo queue depth tại thời điểm hiện tại**.

Nếu một ứng dụng giữ JDBC connection trong 3 giây rồi chờ API khác, tăng threads từ 200 lên 800 có thể làm nhiều request cùng chờ DB và gây timeout nặng hơn. Cần đo p95/p99 latency, busy threads, HTTP errors, JDBC pool waiters, SQL locks, dependency latency và proxy upstream timing.

### 9.2. Một ví dụ về concurrency

Giả sử dịch vụ nhận 500 requests/s ở peak, mỗi request giữ một worker trung bình 0,2 giây khi đồng bộ. Theo **Little's Law** ở trạng thái ổn định, concurrency trung bình xấp xỉ:

\[
L \approx \lambda W = 500 \times 0.2 = 100
\]

Điều này không có nghĩa đặt `maxThreads=100` sẽ an toàn: tail latency, burst, GC pauses, kết nối dài và failure mode cần headroom, còn `L` không đo đúng mọi resource. Nhưng nó chỉ ra **khi một dependency kéo request time lên gấp 5 lần**, số tác vụ đang chạy/chờ có thể tăng tương ứng ngay cả khi ingress RPS không đổi.

Một load test hữu ích phải đo **throughput, p95/p99, 5xx, worker busy, TCP connections, GC, JDBC acquisition latency và saturation của downstream** ở nhiều concurrency levels. Chỉ thay một setting mỗi lần, ghi version/config và có rollback plan.

## 10. Timeout của Tomcat không phải một deadline chung

Một lỗi rất phổ biến là tăng `server.tomcat.connection-timeout` rồi hy vọng khắc phục HTTP `504 Gateway Timeout` hoặc SQL query chạy hàng phút. Thực tế, timeout có phạm vi khác nhau:

| Vị trí | Ví dụ | Công việc được giới hạn | Không giải quyết |
|---|---|---|---|
| Edge proxy | `proxy_connect_timeout` | Đợi kết nối tới upstream | SQL query chậm sau khi đã kết nối |
| Proxy upstream read | `proxy_read_timeout` | Chờ dữ liệu từ upstream giữa các lần đọc theo semantics proxy | Tổng deadline toàn bộ request trong mọi trường hợp |
| Tomcat connection | `server.tomcat.connection-timeout` | Các giai đoạn chờ I/O connection theo Connector/ProtocolHandler | Business transaction timeout |
| Tomcat keep-alive | `server.tomcat.keep-alive-timeout` | Chờ request tiếp theo trên một keep-alive connection | Thời gian controller được phép chạy |
| Servlet async | `AsyncContext.setTimeout` / framework | Timeout xử lý Servlet async tương ứng | Mọi blocking task/SDK tự động bị hủy |
| Outbound HTTP client | Connect/read/response timeout | Lời gọi HTTP từ service sang dependency | Kết nối inbound client tới Tomcat |
| JDBC pool | Connection acquisition wait | Mượn connection từ pool | SQL execution lâu sau khi đã mượn |
| JDBC/SQL | Query/transaction timeout | Query/transaction theo driver/database | Proxy chờ response nếu chưa có rollback/cancel |
| Overall business deadline | App policy | Thời gian tối đa để hoàn tất nghiệp vụ | Có thể cần propagate/cancel downstream riêng |

Ví dụ request `POST /orders/checkout` đang đợi payment provider 40 giây. Nếu Nginx có upstream timeout 30 giây, người dùng có thể thấy `504` dù Tomcat worker tiếp tục chạy thêm. Tăng `Tomcat connectionTimeout` từ 20 lên 60 giây thường **không** sửa lỗi payment provider chậm mà còn có thể tăng rủi ro giữ sockets.

### 10.1. Timeout quá dài cũng là vấn đề tài nguyên

Nếu mỗi request chờ một dependency 60 giây và lưu lượng lớn, worker threads có thể bị chiếm đến ngưỡng, tăng queue và kéo sập những endpoint khác. Cần:

1. Đặt deadline phù hợp SLO của endpoint.
2. Tạo timeout và retry budget cho downstream calls.
3. Giới hạn số requests đang chờ bằng bulkheads/admission control.
4. Có circuit breaker/backpressure khi dependency lỗi.
5. Tránh retry có tác dụng phụ nếu chưa có idempotency key.
6. Đo latency tại edge, Tomcat, JDBC pool và downstream thay vì đổi một thông số theo cảm tính.

### 10.2. HTTP body lớn cần giới hạn khác

`maxPostSize` trong Tomcat tập trung vào phạm vi parameter/form parsing; nó **không** phải tường chắn kích thước toàn bộ raw JSON/binary upload. `maxSwallowSize` lại liên quan body còn lại khi request bị từ chối, không phải “max upload size”. Với Spring Boot, có các properties cho multipart request/file size ở cấp Spring/Servlet, cùng chính sách `client_max_body_size` tại proxy.

Nếu endpoint nhận file lớn, phải kết hợp giới hạn tại ingress, parser/Servlet, byte-counting khi streaming raw body, timeout/concurrency, temp disk quota và antivirus/content validation phù hợp. Một customizer Connector không thay thế toàn bộ upload security policy.

## 11. Proxy forwarding, HTTPS và cookie security

Một ứng dụng Spring Boot đứng sau Nginx/LB thường nhận kết nối HTTP nội bộ trong khi browser sử dụng HTTPS. Nếu không chuẩn hóa thông tin về request gốc, ứng dụng có thể:

- Sinh redirect `http://` thay vì `https://`.
- Thiết lập cookie Secure/SameSite sai.
- Ghi sai client IP trong access log.
- Chuyển hướng lặp vô tận giữa proxy và app.
- Tin header giả mạo do client tự gửi và tạo URL/cookie sai.

### 11.1. Chuỗi trust phải rõ ràng

~~~mermaid
flowchart LR
    U[Browser HTTPS] --> E[Trusted edge / LB]
    E -->|HTTP nội bộ hoặc mTLS| T[Tomcat embedded]
    T --> F[Remote IP / forwarding handling]
    F --> A[Spring MVC / Spring Security]
    E --> EL[(Edge logs)]
    T --> TL[(Tomcat access logs)]
~~~

Cấu hình Boot 3.x có thể sử dụng:

~~~properties
# Chỉ khi hệ thống có proxy đáng tin và policy trusted peers phù hợp.
server.forward-headers-strategy=native
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
~~~

`native` thường chọn cơ chế xử lý forwarded headers ở container (Tomcat), còn chiến lược `framework` có semantics khác khi Spring xử lý. **Không copy `native` vào một server public nhận header trực tiếp từ Internet rồi tin mọi `X-Forwarded-*`.** Phải cấu hình trusted proxies/internal networks theo topology, đồng thời xác nhận proxy ghi đè inbound spoofed headers.

Không tự thêm một `RemoteIpValve` trong customizer khi Boot cũng đã thêm forwarding handling, trừ khi đã kiểm chứng chính xác thứ tự và chỉ có một lớp tin cậy. Với nhiều proxies/CDN/LB nối tầng, cần kiểm tra địa chỉ peer, danh sách trusted hops và thông tin thực tế của request.

### 11.2. TLS termination ở proxy hoặc trong Tomcat

TLS có thể kết thúc tại Nginx/LB và chuyển traffic nội bộ tới Tomcat, hoặc embedded Tomcat tự terminate HTTPS. Nếu terminate ở embedded Tomcat, thông thường nên dùng **`server.ssl.*`** hoặc cơ chế được framework hỗ trợ để cấu hình certificate/keystore, thay vì tự xây Tomcat SSLHostConfig khi không cần.

Nếu chuyển traffic nội bộ qua HTTP, cần đảm bảo mạng/private ingress đáng tin và phù hợp yêu cầu tổ chức. Với môi trường yêu cầu mã hóa end-to-end, dùng TLS/mTLS giữa proxy và Tomcat và kiểm chứng chứng chỉ. Không bật HTTP listener phụ trong customizer để “debug” mà vô tình mở đường bypass authentication/TLS của edge.

### 11.3. Tomcat Connector không phải nơi tự động bảo vệ ứng dụng

Tùy biến Connector có thể cải thiện timeout/connection limits và TLS behavior, nhưng security còn nằm ở nhiều lớp: network policies, Spring Security, authorization rules, CSRF theo loại client, session management, cookies, CORS và rate limiting. Không lấy việc có một `Valve` hoặc giới hạn max connections làm bằng chứng ứng dụng an toàn.

## 12. Cấu hình động theo môi trường mà không hardcode

Một lợi ích của Spring Boot là phân tách artifact và environment config. Nếu phải đưa một setting Tomcat-specific vào customizer, nên có nguồn cấu hình rõ và validate đầu vào.

Ví dụ cấu hình riêng dành cho một setting khi team có lý do không dùng thuộc tính `server.tomcat.max-keep-alive-requests` sẵn có:

~~~properties
# Ví dụ cách truyền giá trị ứng dụng, không khuyến nghị
# tạo một alias cho built-in property nếu chưa có nhu cầu đặc biệt.
orders.connector.keep-alive-requests=100
~~~

Một POJO cấu hình:

~~~java
package com.example.orders.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders.connector")
public record ConnectorPolicy(int keepAliveRequests) {
    public ConnectorPolicy {
        if (keepAliveRequests < 1 || keepAliveRequests > 10_000) {
            throw new IllegalArgumentException(
                "keepAliveRequests must be in range 1..10000");
        }
    }
}
~~~

Và sử dụng trong customizer:

~~~java
package com.example.orders.config;

import org.apache.coyote.http11.AbstractHttp11Protocol;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(ConnectorPolicy.class)
public class ValidatedConnectorConfig {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tunedKeepAlive(ConnectorPolicy policy) {
        return factory -> factory.addConnectorCustomizers(connector -> {
            var handler = connector.getProtocolHandler();
            if (handler instanceof AbstractHttp11Protocol<?> http11) {
                http11.setMaxKeepAliveRequests(
                    policy.keepAliveRequests());
            }
        });
    }
}
~~~

**Ví dụ chủ yếu giải thích binding và validation.** Bản thân `max-keep-alive-requests` đã có property Boot ở những dòng tương ứng, vì vậy trong dự án thực, sử dụng trực tiếp property sẵn có thường tốt hơn dựng `ConnectorPolicy`. Custom policy có ý nghĩa khi cần tính/kiểm tra nhiều điều kiện liên quan mà framework chưa hỗ trợ bằng properties.

### 12.1. Những điều cần tránh với configuration

- Không hardcode production secrets/keystore password vào Java customizer.
- Không lấy config từ database vào startup customizer nếu phụ thuộc DB sẽ khiến server không thể khởi tạo lúc có sự cố.
- Không dựa vào `Environment` mutable rồi kỳ vọng Connector tự thay đổi khi property refresh.
- Không bắt tất cả exceptions, log warning rồi tiếp tục startup với một security-critical setting không áp dụng.
- Không để một property cùng lúc bị override bởi profile, environment, command line và customizer mà không biết effective value.
- Không sử dụng reflection truy cập private fields Tomcat để sửa thứ mà API công khai đã hỗ trợ.

Nếu cần cấu hình thay đổi nóng, phải thiết kế tính an toàn và kiểm chứng riêng; trong đa số trường hợp thay Connector/SSL/threads là công việc **rollout một instance mới**, không phải request-level hot reload.

## 13. Nhiều Connector, management port và phạm vi mở cổng

`TomcatServletWebServerFactory` có thể hỗ trợ thêm Connector ngoài HTTP Connector chính, nhưng **thêm một listener là quyết định bảo mật và vận hành**, không chỉ một dòng Java thuận tiện.

Ví dụ Java minh họa API, **không khuyến nghị triển khai nguyên mẫu này trên public host**:

~~~java
package com.example.orders.config;

import org.apache.catalina.connector.Connector;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class AdditionalConnectorExample {

    // Chỉ kích hoạt khi có yêu cầu và network policy đã được review.
    // @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    optionalLoopbackConnector() {
        return factory -> {
            Connector additional = new Connector(
                "org.apache.coyote.http11.Http11NioProtocol");
            additional.setPort(18080);
            additional.setProperty("address", "127.0.0.1");

            factory.addAdditionalTomcatConnectors(additional);
        };
    }
}
~~~

Trong ví dụ, `@Bean` được comment chủ ý để **không vô tình kích hoạt listener phụ** nếu người học copy class. Nếu cần mở secondary Connector thật:

- Kiểm tra bind address, firewall, container port publishing và Kubernetes Service.
- Xác định listener có plaintext HTTP, TLS/mTLS và đường đi qua security controls nào.
- Không giả định `server.ssl.*` của Connector chính tự áp dụng cho Connector phụ.
- Kiểm tra actuator/management endpoint có lộ trên listener phụ không.
- Tính thêm connection/thread/FD capacity, access logs, probes và termination behavior.
- Xác nhận cách secondary Connector được tùy biến theo factory/Boot version. Không giả định mọi setting ở main Connector tự được clone.

### 13.1. `management.server.port` khác tự thêm Connector

Với Spring Boot Actuator, thuộc tính `management.server.port` có thể tạo management web server/context riêng theo cấu hình. Đây **không giống** một Connector phụ được thêm cùng một webapp Context. Tùy web stack và management settings, factory lifecycle/customizers có thể tác động lên hơn một server context.

Vì vậy khi có management port riêng:

1. Xác định các ApplicationContext/server factory được tạo trong topology thực tế.
2. Kiểm tra customizer nào chạy trên application server và management server.
3. Không tính sai port, request log hoặc metric giữa hai listener.
4. Giới hạn truy cập actuator/metrics/heap dump/health details theo security policy.
5. Không expose `/actuator/env`, JMX, thread dumps hoặc config secrets ra Internet.

Khi không cần một management listener riêng, giữ đơn giản và chỉ expose những endpoints cần thiết. **Security boundary phải được kiểm chứng bằng kết nối từ bên ngoài mạng**, không chỉ bằng việc đặt một port “nội bộ”.

## 14. Cách xác minh hiệu lực thay vì đoán từ source

Một customizer compile được không chứng minh setter đã tác động lên đúng Connector, thứ tự ghi đè và web server thực sự mở đúng port.

### 14.1. Verify runtime port

Nếu `server.port=0` trong test, OS sẽ cấp một port ngẫu nhiên. `WebServerFactoryCustomizer` chỉ biết yêu cầu cấu hình trước start; **không** nên dùng nó để báo port được cấp thực tế.

Có thể quan sát sự kiện sau khi web server khởi tạo:

~~~java
package com.example.orders.monitoring;

import org.springframework.boot.web.servlet.context.ServletWebServerInitializedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class StartedServerLogger {

    @EventListener
    public void onInitialized(ServletWebServerInitializedEvent event) {
        int actualPort = event.getWebServer().getPort();
        System.out.println("Embedded servlet port=" + actualPort);
    }
}
~~~

Đoạn code chỉ minh họa event API. Production logging nên dùng logger với service/version/instance metadata thay `System.out`; nếu có management web server riêng, cần biết event thuộc context nào. Trong integration test có thể dùng `@LocalServerPort` để lấy port thật, tránh hardcode 8080.

### 14.2. Thêm một endpoint đơn giản để thử request

~~~java
package com.example.orders;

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
class HealthController {
    @GetMapping("/healthz")
    public Map<String, String> ready() {
        return Map.of("status", "ok");
    }
}
~~~

Ví dụ `/healthz` chỉ xác nhận request tới Spring MVC. Nó không phải readiness endpoint kiểm tra mọi dependency. Với `server.servlet.context-path=/orders`, URL sẽ là `/orders/healthz`.

### 14.3. Integration test dùng random port

~~~java
package com.example.orders;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class EmbeddedTomcatIntegrationTest {
    @LocalServerPort
    int port;

    @Test
    void servesHealthEndpointWithContextPath() throws Exception {
        var client = HttpClient.newHttpClient();
        var request = HttpRequest.newBuilder(
            URI.create("http://127.0.0.1:" + port + "/orders/healthz"))
            .GET()
            .build();

        var response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
    }
}
~~~

Test giả định `server.servlet.context-path=/orders` đã được cấu hình trong profile/test properties tương ứng. Nó có thể phát hiện sai port/mapping và verify embedded server startup, nhưng **chưa tự xác minh** `maxConnections`, `maxKeepAliveRequests` hay thời gian chờ. Với các setting đó, cần thêm introspection có kiểm soát (JMX/Connector metadata), test protocol tương ứng hoặc load test.

Không chạy test này dưới `@SpringBootTest(webEnvironment = MOCK)` rồi tuyên bố đã kiểm chứng Connector; MOCK web environment thường không khởi động HTTP server thật.

### 14.4. Kiểm chứng timeout/connection values

Các bước khi review một customizer Connector:

1. Ghi Java, Spring Boot và embedded Tomcat dependency versions.
2. Bật cấu hình và khởi động một instance sạch trong staging.
3. Đọc effective configuration/metadata của đúng ProtocolHandler/Connector bằng công cụ được hỗ trợ.
4. Kiểm tra behavior qua HTTP client/proxy ở các tình huống giữ kết nối, timeout và slow requests.
5. Load test có giới hạn để theo dõi worker threads, open connections, errors và p95/p99.
6. Cố ý đưa một giá trị configuration không hợp lệ trong môi trường test để kiểm tra fail-fast policy.
7. Test shutdown và startup trên nhiều instances, tránh lỗi port conflict hay resource leak.

**Không thử tăng tải ác ý hoặc làm cạn connections trên production** chỉ để chứng minh một property có hiệu lực. Dùng staging, canary và giới hạn test theo năng lực thực tế.

## 15. Logging, metrics và kiểm tra hậu triển khai

### 15.1. Tách các nguồn log

- **Ingress/proxy access log:** status người dùng nhận, upstream address, proxy latency và request ID ở trusted edge.
- **Tomcat AccessLogValve:** request đã đến Connector/Context, method, path, status và server-side duration.
- **Tomcat internal/JULI logs:** start/stop, Connector, classloader và container events theo logging pipeline.
- **Spring application logs:** controller/service/DB/downstream business context.
- **Tracing:** trace/span IDs nếu hệ thống dùng OpenTelemetry.

Một `AccessLogValve` không tự thêm request ID vào mọi dòng Spring application log; cần Filter/MDC và request propagation riêng. Cũng không nên đặt raw `JSESSIONID` hoặc Authorization headers trong access log để “dễ debug”.

### 15.2. Metrics cần theo dõi sau khi đổi Connector

| Tín hiệu | Mục đích |
|---|---|
| Edge HTTP error ratio / p95/p99 | Đo ảnh hưởng người dùng |
| Tomcat `currentThreadsBusy` và max worker | Xác định saturation ở Executor |
| Open connections và accept failures | Phát hiện network/Connector pressure |
| Keep-alive reuse và connection resets | Đánh giá keep-alive policy |
| JVM CPU/GC/heap/RSS | Đánh giá chi phí của threads và buffers |
| JDBC pool active/wait/acquisition timeout | Tránh giải bài toán DB bằng cách tăng Connector threads |
| Downstream timeout/retry | Xác định bottleneck ngoài Tomcat |
| Release/build version và instance | So sánh canary, node lỗi và rollback |

MBean names và exporter metrics series tùy Tomcat/Boot/Exporter version; không hardcode PromQL metric name chưa được kiểm tra. Quan sát **thực tế sau rollout** quan trọng hơn việc code có setter đúng cú pháp.

### 15.3. Alert nên dựa vào user-facing SLO

Một máy có worker busy 90% trong vài giây nhưng p95 và error ratio ổn chưa chắc cần page. Ngược lại, CPU thấp nhưng request timeout hàng loạt do DB vẫn là sự cố người dùng. Nên page theo SLI/SLO và dùng saturation metrics làm bằng chứng chẩn đoán. Nếu một customizer làm tăng 5xx sau deploy, có cơ chế canary/rollback thay vì tiếp tục tăng resource limits bừa bãi.

## 16. Lỗi thường gặp khi sử dụng WebServerFactoryCustomizer

| Triệu chứng | Khả năng nguyên nhân | Cách kiểm tra/khắc phục |
|---|---|---|
| Bean customizer được khai báo nhưng không chạy | Không thuộc component scan hoặc configuration không được import | Kiểm tra package, condition và bean registration |
| Cast `TomcatServletWebServerFactory` thất bại | Ứng dụng dùng Jetty/Undertow/reactive factory | Xác nhận actual server factory; dùng generic type đúng |
| Property có nhưng setting thực tế khác | Customizer khác ghi đè, sai key hoặc profile precedence | Xác định source of truth và effective runtime value |
| Có HTTP server nhưng `404` mọi endpoint | Sai context path/mapping | Kiểm tra URL, `server.servlet.context-path` và route |
| App fail với `ClassNotFoundException` | Tomcat/Jakarta dependencies/Boot BOM không tương thích | Kiểm tra dependency tree và Servlet namespace |
| Khởi động lỗi `Port already in use` | Đụng main/secondary/management port | Kiểm tra listeners và port config |
| Tăng `maxConnections` nhưng p99 không cải thiện | Nghẽn SQL/HTTP dependency, worker/GC | Đọc DB pool waiters, tracing, thread dumps |
| `acceptCount` cao nhưng không có queue-depth metric | Nhầm configuration với current queue length | Đo OS backlog/proxy connect errors bằng telemetry phù hợp |
| Access log ghi hai dòng mỗi request | Vừa bật Boot accesslog vừa gắn custom AccessLogValve | Chỉ định một logging owner |
| Spring redirect thành `http://` sau proxy HTTPS | Forwarded headers không được xử lý đúng | Kiểm tra trusted proxy chain, `request.isSecure()` |
| Redirect loop hoặc sai client IP | Duplicate RemoteIpValve/filter, tin header giả | Gỡ duplication, giới hạn trusted peers |
| Cổng phụ bị truy cập từ Internet | Thêm Connector nhưng thiếu firewall/NetworkPolicy | Đóng/bind đúng interface, security review |
| Actuator hiện trên cổng không mong muốn | Separate management context hoặc sai port exposure | Xác minh management web server và security |
| Tùy biến thành công nhưng rollout chậm | Startup task nặng trong customizer | Chuyển sang phase đúng, cache cấu hình validated |
| Tắt JVM mà background job còn gây vấn đề | Tự tạo Executor không shutdown đúng | Graceful lifecycle, cancel/close/await + idempotency |
| Setting đổi trong config nhưng process cũ không cập nhật | Customizer chỉ chạy lúc startup | Rolling restart/redeploy và kiểm chứng instance |
| Test pass với MockMvc nhưng runtime lỗi | Test không mở HTTP Connector thật | Dùng RANDOM_PORT test và smoke test qua proxy |
| Không thấy access log trong container | File path không writable hoặc collector không theo dõi | Cấu hình stdout/file collection, permissions, rotation |
| Cookie Secure/SameSite sai | TLS termination/proxy scheme và session cookie policy | Kiểm tra qua browser/proxy, không chỉ unit test |

## 17. Incident mẫu: tăng maxThreads nhưng timeout càng nhiều

Một đội triển khai customizer đổi `maxThreads` từ 200 lên 800 sau khi thấy Tomcat worker busy cao. Sau release:

~~~text
HTTP incoming RPS:         gần như không đổi
Tomcat busy threads:       600 / 800
JDBC pool active:          32 / 32
JDBC connection wait p99:  6 giây
HTTP 5xx / timeout:        tăng
Database CPU / locks:      tăng
~~~

**Giả thuyết:** HTTP workers chủ yếu bị block chờ database connection hoặc SQL; tăng thread count chỉ cho nhiều request vào đoạn code đang nghẽn, không tăng capacity của database.

Quy trình:

1. Xác nhận user-facing impact tại proxy/SLI, không chỉ nhìn 600 threads.
2. Kiểm tra thread dumps và JDBC pool active/wait/acquire latency.
3. Xem SQL query/transaction duration, locks và DB connection budget **toàn cụm**.
4. Đối chiếu change/commit khiến threads tăng; nếu regression, rollback theo policy.
5. Sửa đường giữ connection lâu, giới hạn admission/concurrency hoặc tăng capacity đúng tầng sau load test.
6. Verify p95/p99, 5xx, DB waits và saturation phục hồi.
7. Điều chỉnh alert để không page chỉ vì busy ratio và ngăn tự động “tăng threads” thiếu bằng chứng.

**Không dùng một Connector customizer như công cụ giải quyết mọi latency.** Servlet worker chỉ là một tầng của chuỗi xử lý request.

## 18. Incident mẫu: HTTPS redirect loop sau khi thêm RemoteIpValve

Một ứng dụng Spring Boot đứng sau Nginx terminate TLS. Ban đầu cấu hình `server.forward-headers-strategy=native` hoạt động đúng. Sau đó team thêm một custom `RemoteIpValve` khác và đổi `internalProxies` quá rộng để “lấy IP thật”.

Triệu chứng:

- Redirect HTTP→HTTPS lặp.
- URL sinh ra có scheme/host sai.
- Access log hiển thị địa chỉ client bất thường.
- Browser có cookie Secure hoặc SameSite không khớp mong đợi.
- Đường gọi trực tiếp backend và đường qua ingress trả kết quả khác nhau.

Hướng điều tra:

1. Vẽ topology thật: CDN → LB → Nginx → Tomcat, những hop nào đáng tin?
2. Xác minh proxy nào **ghi đè** `X-Forwarded-Proto`/`X-Forwarded-For`, header có thể bị Internet client giả.
3. Kiểm tra Boot native/framework strategy và các Valve/filters custom có chạy trùng không.
4. Quan sát request scheme, server name, remote address **ở từng hop**.
5. Gỡ cấu hình trùng; giới hạn trusted proxy ranges theo network policy.
6. Test URL redirect/cookie qua public HTTPS và qua đường nội bộ được phép.
7. Rollout canary, kiểm tra auth/session/callback URLs và access logs.

Không khắc phục bằng cách tin mọi địa chỉ IP từ forwarded headers hoặc tắt TLS validation; đó là mở rộng bề mặt tấn công.

## 19. Runbook thay đổi cấu hình Tomcat an toàn

~~~mermaid
flowchart TD
    R[Yêu cầu cấu hình hiệu năng/bảo mật] --> P{Có server.* property phù hợp?}
    P -->|Có| C[Chọn property làm source of truth]
    P -->|Không| X[WebServerFactoryCustomizer theo đúng Tomcat API]
    C --> V[Kiểm tra binding/version/units]
    X --> V
    V --> I[Integration test: RANDOM_PORT, runtime effective config]
    I --> L[Staging load/negative tests và graceful stop]
    L --> S{SLI/Security/Resource budgets đạt?}
    S -->|Không| B[Rollback / sửa cấu hình]
    S -->|Có| D[Canary rollout có giám sát]
    D --> F[Verify và cập nhật runbook]
~~~

Một runbook thay đổi nên có:

1. **Mục đích:** cần giải quyết triệu chứng nào, bằng chứng hiện tại là gì?
2. **Setting:** tên API/property, version và đơn vị (milliseconds, bytes, number of connections, count).
3. **Owner:** property hay một customizer duy nhất.
4. **Tác động:** heap/native/threads/FDs/DB/downstream, session/SSL/access logs.
5. **Validation:** functional, security, negative tests và metric để xác minh.
6. **Rollback:** revert configuration/JAR version, cách drain/stop instance cũ.
7. **Hậu kiểm:** quan sát SLO, alerts, performance và updated documentation.

Hãy ghi lại **giá trị trước/sau** theo instance và release. Chỉ so sánh `application.properties` trước/sau là chưa đủ nếu các deployment profiles, environment variables và customizer beans có thể ghi đè.

## 20. Checklist production

### A. Cấu hình và phiên bản

- [ ] Đã xác định Boot/Tomcat/Jakarta/JDK versions và dependency BOM tương thích.
- [ ] Từng option có một owner: `server.*` property hoặc customizer có lý do rõ.
- [ ] Các biến cấu hình quan trọng có validation và fail-fast policy.
- [ ] Không hardcode secrets, keystore passwords hoặc trusted proxy CIDRs bừa bãi trong JAR.
- [ ] Không dựa vào thứ tự bean scan để quyết định final Connector value.
- [ ] Các customizers không start Connector hoặc tạo uncontrolled threads khi cấu hình.

### B. Connector/Context/Valve

- [ ] HTTP threads, max connections, keep-alive và accept backlog có baseline/load-test.
- [ ] Đã phân biệt connection timeout, upstream timeout, SQL timeout và business deadline.
- [ ] `TomcatConnectorCustomizer` dùng đúng ProtocolHandler subtype.
- [ ] `TomcatContextCustomizer` chỉ sửa Context settings thực sự cần thiết.
- [ ] Không gắn AccessLogValve trùng với Boot accesslog config.
- [ ] Proxy forwarding được giới hạn theo trusted hop, không chấp nhận spoofed headers.
- [ ] Secondary connectors/management port không expose trái phép.
- [ ] Session cookie flags, HTTPS và redirect logic đã kiểm tra qua public ingress.

### C. Kiểm thử và observability

- [ ] Có integration test `@SpringBootTest(RANDOM_PORT)` mở server thật.
- [ ] Đã kiểm tra context path, HTTP status, readiness và failure cases.
- [ ] Đã đọc effective port/Connector settings, không chỉ các dòng trong source.
- [ ] Có request correlation ID giữa ingress, Tomcat access log và Spring app logs.
- [ ] JMX/Micrometer metrics/alerts theo đúng series thực, không copy tên giả định.
- [ ] Có load-test so sánh trước/sau trên latency, errors, busy threads, DB pool và GC.
- [ ] Có canary rollout, rollback plan và metrics theo build/version/instance.

### D. Vận hành lâu dài

- [ ] Cấu hình phải restart có quy trình rolling rollout rõ.
- [ ] Application-owned Executors/HTTP clients/DB pools được cleanup khi stop.
- [ ] Có shutdown/draining và kiểm tra in-flight request, session/WebSocket khi thay instance.
- [ ] Không public actuator internals, JMX hoặc logs chứa token/session secrets.
- [ ] Đã ghi lại lý do customizer khác property thông thường, người chịu trách nhiệm và test bảo vệ khi nâng Boot/Tomcat.

## Kết luận

**`WebServerFactoryCustomizer` là điểm mở rộng quan trọng của Spring Boot để tùy biến embedded web server trước lúc khởi động.** Với Servlet/Tomcat, nên nhắm đúng `TomcatServletWebServerFactory` và sử dụng `addConnectorCustomizers`, `addContextCustomizers` hoặc Valve APIs khi cần thao tác mà Boot chưa expose bằng property. Với những cấu hình phổ biến như port, context path, thread/connection limits, keep-alive và access logs, **`server.*` properties thường rõ ràng, dễ audit và ít rủi ro hơn**.

Tùy biến Tomcat đúng không dừng ở việc gọi một setter. Cần hiểu Connector/Executor/Context/Valve chạy ở lớp nào, tránh cấu hình trùng hoặc trust proxy sai, đo effective values sau startup, kiểm chứng bằng HTTP integration tests và load tests, rồi theo dõi user-facing SLO khi rollout. **Một customizer chỉ có giá trị khi cấu hình tạo ra đúng hành vi vận hành, không làm giảm bảo mật và vẫn có cách kiểm thử/rollback rõ ràng.**



