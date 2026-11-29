# Thêm Connector, Valve và cấu hình session

## 1. Vấn đề cần giải quyết

Một ứng dụng **Spring Boot sử dụng embedded Apache Tomcat** thường chỉ cần khai báo `server.port` để nhận HTTP request. Khi yêu cầu vận hành phức tạp hơn, đội phát triển có thể cần thêm một Connector HTTPS hoặc HTTP nội bộ, bổ sung một `AccessLogValve` hay `RemoteIpValve`, thay đổi session timeout/cookie, cấu hình Session Manager hoặc dùng session store chia sẻ giữa các replicas.

Nếu trước đây triển khai WAR vào Tomcat độc lập, các nhu cầu này thường được giải quyết qua `server.xml`, `context.xml` hoặc `web.xml`. Trong Spring Boot chạy `java -jar`, **Spring Boot tạo và sở hữu vòng đời Tomcat**, nên cần dùng **configuration properties, Java customizers và Servlet API**. Sửa `server.xml` của một Tomcat cài bên ngoài không tự làm thay đổi embedded server.

Bài học thuộc chương **Spring Boot** của module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, trong lộ trình học kiến trúc và vận hành Apache Tomcat như Servlet container cho ứng dụng web Java: từ Connector, Servlet lifecycle, classloader, WAR, session/JNDI đến TLS, logging, giám sát và xử lý sự cố production. Phạm vi trực tiếp là **thêm Connector, lắp Valve đúng cấp và cấu hình HTTP session** cho Spring Boot chạy trên Tomcat.

**Nguyên tắc xuyên suốt:** dùng Spring Boot properties khi có thể; chỉ can thiệp Tomcat API khi thực sự cần; giữ một nguồn cấu hình có thẩm quyền; xác minh cấu hình đã có hiệu lực qua runtime và test request. Thêm một listener hay Valve mới có thể thay đổi security boundary cho **mọi endpoint**, không chỉ tính năng bạn định bổ sung.

## 2. Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Mô tả cách Spring Boot tạo `TomcatServletWebServerFactory` và cấu hình Tomcat trong quá trình startup.
2. Phân biệt **primary Connector**, **additional Connector**, virtual Host, Context, Executor và đường đi của HTTP request.
3. Thiết lập port, address, threads, connection limits và TLS/HTTP/2 qua properties hoặc Connector customizer.
4. Thêm một Connector bổ sung bằng `addAdditionalTomcatConnectors`, hiểu tác động tới mọi ứng dụng/routes và giới hạn mạng.
5. Giải thích thứ tự Catalina pipeline và phân biệt **Engine Valve**, **Host Valve**, **Context Valve** với **Servlet Filter**.
6. Cấu hình `AccessLogValve`, `RemoteIpValve` và một số Valve khác có chủ đích, tránh ghi secrets hay tin forwarded headers giả.
7. Đặt session timeout, cookie name/path/Secure/HttpOnly/SameSite và session tracking bằng Spring Boot properties hoặc Servlet API.
8. Phân biệt Tomcat in-memory sessions, persistence qua restart, sticky sessions và Spring Session/external store.
9. Hiểu session fixation, session ID rotation, logout invalidation, expiry và những giới hạn của SameSite.
10. Thiết kế integration tests, JMX/metrics và runbook xử lý cấu hình sai trong production.

## 3. Khung tương thích và thuật ngữ

Các ví dụ Java trong bài nhắm tới **Spring Boot 3.x với embedded Tomcat 10.1.x và Jakarta Servlet API**, là một bộ phiên bản tham khảo. Spring Boot 4.x, Tomcat 11, JDK mới hoặc một dependency set tùy chỉnh có thể sử dụng API/property tương tự nhưng **không nên giả định tất cả đều giống nhau**. Tomcat 9 và Spring Boot 2.x thuộc giai đoạn `javax.servlet.*`; Tomcat 10+ dùng `jakarta.servlet.*`. Riêng JDBC `javax.sql.DataSource` là Java SE API, không đổi thành `jakarta.sql`.

| Thành phần | Vai trò | Không nhầm với |
|---|---|---|
| **Connector** | Giao thức, socket/listener, HTTP parsing và request processing | Spring MVC controller hoặc port của ingress |
| **Executor** | Pool xử lý tasks/requests cho Connector theo cấu hình | JDBC connection pool |
| **Engine** | Catalina container chứa Hosts, pipeline cấp Engine | Servlet Context |
| **Host** | Virtual host chứa một hoặc nhiều Contexts | DNS/Ingress Host rule |
| **Context** | Một web application và Catalina pipeline của nó | Spring `ApplicationContext` |
| **Valve** | Tomcat Catalina pipeline component | Jakarta Servlet `Filter` |
| **Manager** | Tomcat component quản lý `HttpSession` cho Context | Tomcat Manager webapp hoặc Spring Boot Actuator |
| **CookieProcessor** | Tomcat cookie parsing/generation behavior | Browser cookie store hoặc servlet Cookie object |
| **Session store** | Nơi lưu trạng thái session | JPA persistence context hoặc Spring bean scope |

### 3.1. Dòng khởi tạo

~~~mermaid
flowchart TD
    MAIN[SpringApplication.run] --> CTX[Servlet application context]
    CTX --> FACT[TomcatServletWebServerFactory]
    PROPS[server.* configuration properties] --> FACT
    CUST[WebServerFactoryCustomizer beans] --> FACT
    FACT --> TOM[Embedded Tomcat Server]
    TOM --> CON[Primary and additional Connectors]
    TOM --> EN[Engine and Host]
    EN --> WEB[Servlet Context]
    WEB --> PIPE[Valves, Filters, Servlets]
    WEB --> SM[Session Manager and cookies]
~~~

Giản đồ minh họa các mối quan hệ, không phải thứ tự chính xác của mọi callback khởi tạo. Một số customizers, registration beans và ServletContext initializers được chạy ở các giai đoạn khác nhau; không giả định mọi thành phần có thể sửa sau khi Connector đã bind.

### 3.2. Khác Tomcat độc lập ở đâu?

Trong standalone Tomcat, bạn có thể viết:

~~~xml
<Connector port="8443" SSLEnabled="true" ... />
<Engine ...>
    <Valve className="org.apache.catalina.valves.AccessLogValve" ... />
</Engine>
~~~

Trong embedded Spring Boot, **không copy XML đó vào cạnh JAR rồi chờ Tomcat nạp**. Có hai cách:

- **Properties**: `server.port`, `server.ssl.*`, `server.tomcat.threads.*`, `server.servlet.session.*`, `server.tomcat.accesslog.*`.
- **Programmatic**: `WebServerFactoryCustomizer<TomcatServletWebServerFactory>`, `TomcatConnectorCustomizer`, `TomcatContextCustomizer` và Servlet/Filter registration.

Đội phát triển cần biết chính xác **chỗ nào do Spring Boot quản lý và chỗ nào do Tomcat API quản lý**, để tránh đặt hai giá trị mâu thuẫn.

## 4. Cấu hình Connector chính bằng Spring Boot

Đây là ví dụ `application.yml` cho ứng dụng web dùng Tomcat NIO:

~~~yaml
server:
  address: 0.0.0.0
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 200
      min-spare: 20
    max-connections: 8192
    accept-count: 100
    connection-timeout: 20s
~~~

Các con số **chỉ minh họa**, không phải baseline tối ưu cho production. Property keys và kiểu dữ liệu phải được kiểm tra trong **Spring Boot Reference/Configuration Metadata của phiên bản đang triển khai**.

| Thuộc tính | Ý nghĩa | Điều phải kiểm chứng |
|---|---|---|
| `server.address` | IP/interface cho listener chính khi được hỗ trợ | Bind thực tế trong container/OS |
| `server.port` | Port Connector chính | Host-port mapping và ingress/service ports |
| `server.servlet.context-path` | Context path của web application | URL thực tế và proxy rewrite |
| `server.tomcat.threads.max` | Maximum processing threads của Tomcat theo cấu hình tương ứng | Shared/custom Executor có làm khác đi không |
| `server.tomcat.threads.min-spare` | Spare threads mục tiêu | JVM threads và memory headroom |
| `server.tomcat.max-connections` | Giới hạn kết nối theo Connector | TCP connections khác active requests |
| `server.tomcat.accept-count` | Backlog liên quan nhận connections | OS backlog không phải Servlet work queue |
| `server.tomcat.connection-timeout` | Timeout liên quan Connector/read theo protocol | Không phải JDBC query timeout |

### 4.1. Connector khác session

Connector quyết định **cách request đến ứng dụng**. Session là dữ liệu có lifecycle ở **Servlet Context/Manager**; thêm một Connector thứ hai thường **không tạo một session store độc lập** nếu cả hai connectors đi vào cùng Context/Manager. Ngược lại, hai JVM replicas với cùng port/cookie name **không tự chia sẻ session state**.

### 4.2. HTTP/2, keep-alive và worker threads

Một TCP connection có thể mang nhiều requests theo thời gian; với HTTP/2 có thể có nhiều streams cùng lúc. Tomcat NIO hỗ trợ non-blocking socket processing nhưng không tự biến servlet/JDBC đồng bộ thành non-blocking. Vì vậy `maxConnections`, `maxThreads`, số active requests và JDBC pool size là các tài nguyên/giới hạn khác nhau.

Nếu tăng `maxThreads` để “chữa” JDBC pool exhaustion, bạn có thể chỉ tạo thêm threads chờ `DataSource.getConnection()`. Phải xem CPU, request latency, Executor saturation và downstream connection pools đồng thời.

### 4.3. Đặt Context path không thay đổi port

Nếu application có MVC mapping `/api/items` và Context path `/orders`, URL trực tiếp là:

~~~http
GET /orders/api/items HTTP/1.1
Host: 127.0.0.1:8080
~~~

Nếu ingress bỏ prefix hoặc thêm prefix lần nữa, URL công khai có thể khác. Lỗi 404 trong trường hợp này không chứng minh Connector không lắng nghe.

## 5. Thêm Connector thứ hai bằng TomcatServletWebServerFactory

Một số ứng dụng cần thêm listener HTTP nội bộ hoặc thêm endpoint HTTPS ở một port khác. Spring Boot không có một property `server.ports=[8080,9090]` phổ quát cho hai Connector HTTP cùng phục vụ một servlet app. Dùng **additional Tomcat Connector** khi thực sự có yêu cầu và kiểm soát networking rõ ràng.

### 5.1. Ví dụ tạo listener thứ hai trên loopback

~~~java
package com.example.orders.config;

import org.apache.catalina.connector.Connector;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ExtraConnectorConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            extraConnector() {
        return factory -> {
            Connector connector = new Connector(
                    "org.apache.coyote.http11.Http11NioProtocol");
            connector.setPort(9091);
            connector.setScheme("http");

            boolean boundToLoopback =
                    connector.setProperty("address", "127.0.0.1");
            if (!boundToLoopback) {
                throw new IllegalStateException(
                        "Cannot configure extra connector address");
            }
            factory.addAdditionalTomcatConnectors(connector);
        };
    }
}
~~~

Ý nghĩa và giới hạn:

- `server.port=8080` vẫn điều khiển **Connector chính**; snippet thêm Connector TCP HTTP port 9091 cho embedded Tomcat.
- `127.0.0.1` phù hợp một thí nghiệm cùng network namespace; trong Kubernetes hoặc container, loopback không đồng nghĩa có thể truy cập từ một Pod/sidecar ở network namespace khác. Chọn interface theo kiến trúc thật và firewall/security policy.
- `Connector.setProperty("address", ...)` chuyển xuống protocol handler tùy version; **phải xác minh** socket thực tế bằng OS/HTTP test, không chỉ tin đoạn Java chạy mà không lỗi.
- **Mọi routes của cùng embedded web app có thể được phục vụ qua Connector bổ sung**, không chỉ endpoint `/actuator/health`. Đừng thêm listener không mã hóa trên public interface để “mở riêng health”.
- Java class phía trên không chạy độc lập: phải có Spring Boot servlet application và Tomcat dependency phù hợp.

### 5.2. Cấu hình có điều kiện

Khi thêm Connector chỉ cho một môi trường, có thể dùng `@ConditionalOnProperty` cùng configuration properties có validate, thay vì hardcode mọi nơi. Ví dụ ý tưởng:

~~~yaml
app:
  extra-connector:
    enabled: false
    port: 9091
~~~

`app.extra-connector.*` là namespace **tự định nghĩa**, không phải property mà Spring Boot tự hiểu. Muốn nó hoạt động phải có `@ConfigurationProperties` hoặc code đọc/áp các giá trị. Nếu có thể, giữ disabled theo mặc định và chỉ bật qua cấu hình được phê duyệt.

### 5.3. Vì sao không dùng additional Connector để “có port chỉ chứa Actuator”?

Một additional Connector của cùng Tomcat thường ánh xạ vào cùng Engine/Host/Context; nó **không phân tách webapp endpoint permissions theo port**. Nếu mục tiêu là một management listener tách biệt, Spring Boot Actuator có cơ chế `management.server.port` khi hỗ trợ, tạo management web context phù hợp. Bạn vẫn phải bảo vệ authentication, authorization và network policy.

~~~yaml
management:
  server:
    port: 9092
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Đây là cấu hình minh họa: để `prometheus` hoạt động phải có Actuator và registry dependency thích hợp, và **exposure không đồng nghĩa authorization**. Management port 9092 không được phép mở công khai chỉ vì được đặt tên “management”.

### 5.4. Nếu cần HTTP→HTTPS redirect

Một mô hình là primary HTTPS và một secondary HTTP listener chỉ để redirect; nhưng **thêm HTTP Connector không tự tạo redirect**. Cần cấu hình secure scheme/port, Servlet security constraint, proxy/ingress redirect hoặc thành phần xử lý phù hợp, và kiểm thử redirect đối với mọi route.

Trong nhiều hệ thống, xử lý HTTP→HTTPS ở trusted ingress dễ kiểm soát hơn là mở thêm HTTP listener trong embedded JVM. Đừng cấu hình `redirectPort` rồi giả định tất cả requests tự chuyển hướng; Tomcat chỉ dùng cơ chế này trong những trường hợp security constraint tương ứng.

## 6. TLS và HTTP/2 cho Connector

### 6.1. Một HTTPS Connector chính

Nếu Tomcat trực tiếp terminate TLS, Spring Boot có thể cấu hình keystore:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/run/secrets/server-tls.p12
    key-store-type: PKCS12
    key-store-password: LAB_ONLY_REPLACE_WITH_SECRET
  http2:
    enabled: true
~~~

Mẫu dành cho lab; keystore, certificate, private key và mật khẩu thật phải được cấp qua secret management và bảo vệ quyền truy cập. Spring Boot ở một số phiên bản có **SSL bundles** cho quản lý certificate khác; dùng API/metadata phù hợp version.

Lưu ý:

- `server.ssl.*` chủ yếu tác động Connector mà Spring Boot cấu hình; **không giả định** Connector bổ sung ở mục 5 tự nhận toàn bộ SSL settings.
- HTTP/2 qua TLS cần ALPN/TLS/JDK và client support phù hợp. Đặt `server.http2.enabled=true` không tự bảo đảm phía client thực sự thương lượng `h2`.
- Nhiều SSL connectors/virtual hosts/certificate rotation cần customization và lifecycle được kiểm chứng, không chỉ thêm `setScheme("https")`.
- `connector.setSecure(true)` hoặc `setScheme("https")` **không tự tạo TLS handshake**. HTTPS cần protocol handler và SSLHostConfig/certificates được cấu hình đúng.

### 6.2. TLS termination ở reverse proxy

~~~mermaid
flowchart LR
    C[Client HTTPS] --> P[Trusted Ingress TLS]
    P -->|HTTP or mTLS/private HTTPS| T[Tomcat Connector]
    T --> V[Valve pipeline]
    V --> APP[Servlet application]
~~~

Khi TLS terminate tại ingress, `server.ssl.enabled` có thể không cần trên backend HTTP nếu security architecture cho phép. Nhưng Tomcat phải hiểu scheme, host, port **của request public** nếu ứng dụng tạo absolute redirects, callback URLs hoặc Secure cookies.

### 6.3. Thêm HTTPS Connector bổ sung phức tạp hơn mở HTTP port

Đối với Connector bổ sung HTTPS, phải cấu hình `SSLHostConfig`, certificate/key, protocol/ALPN và cipher suites tương thích với Tomcat version, không copy thuộc tính cũ vào `Connector.setProperty` tùy ý. Nên ưu tiên SSL Bundle/framework API được hỗ trợ khi phù hợp; nếu dự án cần nhiều HTTPS listeners phức tạp, kiểm tra tài liệu Tomcat `SSLHostConfig` và yêu cầu vận hành trước khi viết customizer.

Không copy private key vào Java source hay log ra giá trị secret. Nên kiểm thử HTTPS với `openssl s_client` hoặc HTTP client được phép và đối chiếu certificate public hostname, SNI và negotiated protocol.

### 6.4. Phạm vi cấu hình khi có nhiều Connector

| Cấu hình | Có tác động mọi Connector không? | Cần làm gì? |
|---|---|---|
| Context/session cookie | Thường áp cho cùng Context được phục vụ | Test với từng listener và public URL |
| Engine/Context Valve | Trong pipeline chung theo level | Kiểm tra request đi qua các level đó |
| Listener port/bind address | Riêng từng Connector | Kiểm tra mọi socket |
| TLS/SSLHostConfig | Riêng Connector hoặc cấp TLS host config | Kiểm tra handshake từng port |
| HTTP/2/ALPN | Theo protocol handler/Connector | Test negotiation riêng |
| Timeouts/keep-alive | Có thể riêng Connector | Không giả định extra Connector kế thừa |
| Proxy/ingress exposure | Phụ thuộc routing/network | Network policy, firewall, ingress rules |

**Cần nhớ:** thêm một Connector không tạo một servlet app mới, nhưng nó có thể tạo **một đường truy cập mới** vào cùng app, có thể bypass authentication/auth proxy đặt ở đường truy cập chính nếu network không được bảo vệ.

## 7. Valve trong Tomcat là gì?

Valve là một thành phần của **Catalina pipeline**, có thể xử lý request trước/sau thành phần tiếp theo trong Engine, Host hoặc Context. Một Valve có thể đọc/thay đổi request metadata, ghi access log, chặn request hoặc làm những hành động container-level khác theo loại.

~~~mermaid
flowchart TD
    N[Connector and Coyote processing] --> E[Engine pipeline]
    E --> HV[Host pipeline]
    HV --> CV[Context pipeline]
    CV --> F[Jakarta Servlet Filters]
    F --> S[Servlet / Spring MVC DispatcherServlet]
    S --> F
    F --> CV
    CV --> HV
    HV --> E
~~~

Sơ đồ khái niệm; pipeline thực gồm các Valve đặc thù như basic Valve ở từng container và có thể có authentication/realm/caching/error valves. Một request **bị từ chối ở tầng Connector/parser hoặc TLS** có thể chưa đi vào Engine/Context; không Valve nào bắt buộc quan sát được mọi lỗi TCP/TLS.

### 7.1. Valve khác Filter thế nào?

| Thuộc tính | Tomcat Valve | Servlet Filter |
|---|---|---|
| API | Tomcat Catalina-specific | Jakarta Servlet standard |
| Được gắn ở | Engine, Host, Context pipeline | Web application / URL, dispatcher mappings |
| Thời điểm | Có thể trước Servlet filter chain | Sau khi request đã map vào webapp |
| Phạm vi | Tùy cấp Engine/Host/Context | Theo Filter registration trong app |
| Portability | Gắn chặt Tomcat | Thường portable giữa Servlet containers |
| Use cases | Access logging, trusted proxy handling, container-level policies | Request ID, authentication app-level, body validation, MDC |
| Tương thích | Kiểm tra Tomcat version/native API | Kiểm tra Servlet/Jakarta API version |

Khi tính năng hoàn toàn thuộc business/web application, ưu tiên **Filter/Spring Security filter chain** để giảm phụ thuộc vào Tomcat nội bộ. Dùng Valve cho chức năng thật sự cần cấp container, hoặc khi có requirement Tomcat-specific.

### 7.2. Engine, Host và Context Valve

- **Engine Valve:** ảnh hưởng pipeline Engine, có thể bao quát nhiều Hosts/Contexts trong cùng Engine.
- **Host Valve:** áp cho Host nhất định, hữu ích với virtual host/access policy.
- **Context Valve:** áp cho một web application, thường là scope tự nhiên của Spring Boot embedded.

Factory của Spring Boot expose các helper như `addEngineValves(...)`, `addContextValves(...)` và `addContextCustomizers(...)`. Cấu hình Host-level phức tạp có thể yêu cầu customizer/biện pháp riêng; không tự sáng tạo một property `server.tomcat.host.valve` nếu Spring Boot không khai báo.

## 8. Thêm AccessLogValve bằng API

Spring Boot có `server.tomcat.accesslog.*`; trước hết nên cân nhắc dùng property thay vì tự thêm object.

~~~yaml
server:
  tomcat:
    accesslog:
      enabled: true
      directory: logs
      prefix: access-safe.
      suffix: .log
      pattern: '%t %m %s %D'
~~~

Pattern trên **cố ý bỏ** raw URL path/query, Authorization/Cookie và người dùng: với các hệ thống có token/PII trong URL, `%r`, `%q`, `%U` hoặc `%{Authorization}i` có nguy cơ ghi bí mật. Cần đặt retention/permissions và xác nhận directory hiệu lực trong embedded runtime; relative `logs` không chắc là `$CATALINA_BASE/logs` của một bản cài bên ngoài.

### 8.1. Thêm một Context AccessLogValve trong Java

Nếu cần cấu hình dựa trên logic/attribute mà properties không đáp ứng:

~~~java
package com.example.orders.config;

import org.apache.catalina.valves.AccessLogValve;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class SafeAccessLogConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            safeAccessLogValve() {
        return factory -> {
            AccessLogValve valve = new AccessLogValve();
            valve.setDirectory("logs");
            valve.setPrefix("access-safe.");
            valve.setSuffix(".log");
            valve.setRotatable(true);
            valve.setPattern("%t %m %s %D %{safeRoute}r %{requestId}r");
            factory.addContextValves(valve);
        };
    }
}
~~~

**Chọn một trong hai cơ chế cấu hình access log:** nếu `server.tomcat.accesslog.enabled=true` đồng thời customizer thêm một `AccessLogValve` nữa, application có thể ghi **hai bản** cho mỗi request. Cần kiểm tra tất cả Valves ở Engine/Host/Context và các access logs của proxy.

`%{safeRoute}r` và `%{requestId}r` lấy **request attributes** — chỉ an toàn nếu do server-side code tạo, không chép raw path/header do client điều khiển. Nếu Filter chưa chạy vì request bị từ chối sớm, các attribute này có thể không tồn tại; không dùng raw URL làm fallback.

### 8.2. RequestId Filter minh họa

~~~java
package com.example.orders.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;

public final class RequestIdFilter implements Filter {

    @Override
    public void doFilter(ServletRequest input, ServletResponse output,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest request = (HttpServletRequest) input;
        HttpServletResponse response = (HttpServletResponse) output;

        String id = UUID.randomUUID().toString();
        request.setAttribute("requestId", id);
        response.setHeader("X-Request-ID", id);
        chain.doFilter(request, response);
    }
}
~~~

Đoạn trên **chỉ định nghĩa Filter**, chưa đăng ký nó. Trong Spring Boot nên sử dụng `FilterRegistrationBean` hoặc một cơ chế registration framework được hỗ trợ, không giả định một class implements Filter tự được tìm thấy. Với async dispatch, MDC/correlation context cần cơ chế propagation riêng; nếu thêm MDC, cleanup trong `finally`.

### 8.3. Đăng ký Filter trong Spring Boot

~~~java
import com.example.orders.web.RequestIdFilter;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;

@Configuration(proxyBeanMethods = false)
public class WebFilterConfiguration {

    @Bean
    FilterRegistrationBean<RequestIdFilter> requestIdFilterRegistration() {
        FilterRegistrationBean<RequestIdFilter> bean =
                new FilterRegistrationBean<>();
        bean.setFilter(new RequestIdFilter());
        bean.addUrlPatterns("/*");
        bean.setOrder(Ordered.HIGHEST_PRECEDENCE);
        return bean;
    }
}
~~~

Trong ứng dụng Spring MVC, **route template** chỉ được biết sau khi HandlerMapping chọn handler. Nếu muốn log `safeRoute`, lấy nó từ metadata framework khi routing đã hoàn tất hoặc định nghĩa một route code hữu hạn ở controller/interceptor, và đảm bảo thời điểm ghi attribute diễn ra trước AccessLogValve hoàn tất entry. Không chuyển `request.getRequestURI()` nguyên dạng thành `safeRoute`.

### 8.4. Access log ở Engine hay Context?

Một `Context AccessLogValve` tập trung vào requests đã vào Context. Khi cần quan sát các requests không map được vào application, có thể cân nhắc Engine/Host access log theo yêu cầu. Tuy nhiên các request bị lỗi HTTP parser hoặc TLS handshake **chưa chắc đi qua Engine**, nên cần metrics/logs của Connector/proxy riêng; gắn Valve ở cấp rộng hơn không tạo khả năng quan sát mọi TCP event.

## 9. RemoteIpValve và forwarded headers

Khi TLS terminate tại reverse proxy, Tomcat có thể thấy scheme `http`, remote address là IP proxy và local port nội bộ. `RemoteIpValve` cho phép diễn giải forwarded headers **trong phạm vi proxies được tin cậy**, giúp những thành phần phía sau nhận đúng client-facing address/scheme theo cấu hình.

### 9.1. Cách ưu tiên: Spring Boot property

~~~yaml
server:
  forward-headers-strategy: native
~~~

Ở một số Spring Boot + Tomcat configurations, `native` dùng cơ chế native của Tomcat (chẳng hạn `RemoteIpValve`). `framework` dùng lớp xử lý của Spring Framework. **Không bật cả hai một cách mù quáng**: xử lý forwarded header hai lần hoặc sai trust boundary có thể gây redirect loops, sai client IP và security problems.

### 9.2. Thêm RemoteIpValve bằng API khi cần chính sách riêng

~~~java
package com.example.orders.config;

import org.apache.catalina.valves.RemoteIpValve;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class TrustedProxyConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            trustedProxyValve() {
        return factory -> {
            RemoteIpValve valve = new RemoteIpValve();
            valve.setRemoteIpHeader("x-forwarded-for");
            valve.setProtocolHeader("x-forwarded-proto");
            // Chỉ minh họa: một ingress IP trong mạng lab.
            valve.setInternalProxies("10\\.0\\.0\\.10");
            factory.addEngineValves(valve);
        };
    }
}
~~~

Vì đoạn trên là **Java string**, biểu thức regular expression cần escape `\\` thích hợp. Giá trị thực phải lấy từ topology proxy được tin cậy, không copy một regex lab vào production. Phải đảm bảo ingress **xóa/ghi đè forwarded headers do client gửi**, và Tomcat không được trực tiếp truy cập công khai qua một listener mà attacker có thể gửi header giả.

**Chỉ chọn một chiến lược:** nếu dùng custom `RemoteIpValve` thủ công, hãy kiểm tra `server.forward-headers-strategy` để tránh một RemoteIpValve thứ hai. Cũng cần test `Forwarded` so với `X-Forwarded-*`, proxies nhiều hop, IP trust list, Secure cookies và URL redirect.

### 9.3. Vì sao không nên tin tất cả proxies?

Nếu bạn để Tomcat tin `X-Forwarded-For: 127.0.0.1` từ Internet, attacker có thể giả client IP, làm sai audit, rate limiting hoặc logic authorization dựa trên IP. Tương tự `X-Forwarded-Proto: https` giả có thể ảnh hưởng redirects/cookie/security assumptions.

Trust policy phải bắt đầu từ network access thực tế: ai được phép kết nối Connector, proxy nào thêm headers, proxy có loại bỏ headers giả từ user không và ứng dụng có đường bypass proxy không.

## 10. Custom Valve và trách nhiệm lifecycle

Các Valves được Tomcat quản lý là components trong Catalina pipeline, có lifecycle và nội bộ version-specific. Khi tự viết Valve, cần cân nhắc:

- Thread safety: **một Valve instance có thể xử lý nhiều requests đồng thời**.
- Không lưu per-request mutable data vào instance fields.
- Không giữ `Request`/`Response` hoặc `HttpSession` sau khi request hoàn tất.
- Không block tất cả requests bằng I/O chậm trong Valve.
- Nếu ghi log, không ghi request body, cookies hay credentials.
- Hỗ trợ các dispatch/error/async paths theo mục đích.
- Cleanup resources khi Context/Engine stop/restart.
- Xử lý thứ tự Valve và không bỏ `getNext().invoke(...)` một cách vô tình.

### 10.1. Ví dụ Valve chỉ đo duration an toàn

~~~java
package com.example.orders.tomcat;

import jakarta.servlet.ServletException;
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;

public final class DurationValve extends ValveBase {

    public DurationValve() {
        super(true);
    }

    @Override
    public void invoke(Request request, Response response)
            throws IOException, ServletException {
        long started = System.nanoTime();
        try {
            getNext().invoke(request, response);
        } finally {
            long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
            // Phát metrics an toàn: duration + status/route code
            // thay vì log raw query/header/body.
            recordDuration(elapsedMs, response.getStatus());
        }
    }

    private static void recordDuration(long elapsedMs, int status) {
        // Hook minh họa; tích hợp MeterRegistry trong ứng dụng thật.
    }
}
~~~

Đoạn code minh họa Tomcat API, không phải một server hoàn chỉnh. `getNext()` phải tồn tại trong pipeline được thiết lập đúng; metrics backend có thể lỗi/overhead nên production code cần tránh biến metrics thành nguồn failure cho request. Callback async có thể kết thúc sau khi `invoke` trả về, vì vậy **duration đo quanh invoke chưa chắc là full end-to-end async request time**; dùng HTTP server metrics hỗ trợ async khi cần.

### 10.2. Đăng ký Context Valve tự viết

~~~java
@Bean
WebServerFactoryCustomizer<TomcatServletWebServerFactory>
        durationValveCustomizer() {
    return factory -> factory.addContextValves(new DurationValve());
}
~~~

Snippet giả định các imports cho bean/customizer đã có. Không đăng ký cùng một Valve instance vào nhiều pipelines nếu class không thiết kế để dùng lại, và tránh duplicate timers/logging khi framework đã có HTTP metrics.

### 10.3. Không thay thế Spring Security bằng Valve tùy tiện

Valve có thể chặn request ở cấp container nhưng **không tự tích hợp** chính xác với Spring Security authentication context, CSRF, method security hay route authorization. Dùng Spring Security filter chain cho application authn/authz; Valve chỉ nên đóng vai trò bổ sung ở tầng container khi có yêu cầu cụ thể.

## 11. Vòng đời HTTP session trong embedded Tomcat

Khi ứng dụng gọi `request.getSession(true)` hoặc một framework yêu cầu tạo session, Servlet container có thể cấp một `HttpSession` và session identifier. Với cookie-based tracking, identifier thường được gửi qua `Set-Cookie` và browser gửi lại trong `Cookie`. Các request sau tra cứu session qua **Manager của đúng Context**.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Embedded Tomcat
    participant M as Session Manager / store
    participant A as Servlet application
    B->>T: GET /orders/cart (no session cookie)
    T->>A: Servlet request
    A->>M: getSession(true)
    M-->>A: new session and ID
    A-->>T: response with updated state
    T-->>B: Set-Cookie: APPSESSION=<opaque-id>; Secure; HttpOnly
    B->>T: GET /orders/cart with Cookie
    T->>M: Lookup by session ID
    M-->>T: Existing session or missing/expired
    T->>A: Request with session context
~~~

Sơ đồ minh họa cookie-based tracking: Tomcat không tự động tạo session cho **mọi** HTTP request; nếu app stateless và không gọi/tác động cơ chế session, có thể không có session. Cookie chỉ chứa **identifier**, thường không phải toàn bộ object state ở server-side `HttpSession`.

### 11.1. Session khác authentication

Session lưu trạng thái cho một client; authentication xác nhận identity và cấp quyền. Một session tồn tại không có nghĩa user đã được đăng nhập. Với Spring Security, quá trình tạo/đổi session ID, security context và session fixation protection phụ thuộc security configuration. Không đưa role/permission decisions vào session rồi bỏ qua kiểm tra server-side cần thiết.

### 11.2. Session expiration

Session có thể hết hạn do không được truy cập trong một khoảng tối đa (`maxInactiveInterval`), bị `invalidate()` bởi logout hoặc bị Manager/store xóa theo policy. **Timeout thường là inactivity timeout**, không nhất thiết là absolute lifetime hoặc token expiry. Nếu nghiệp vụ yêu cầu absolute login lifetime, hãy triển khai policy riêng ở application/security layer.

Tomcat session expiration có thể được thực thi theo một chu kỳ background process hoặc khi truy cập, tùy Manager/implementation; không kỳ vọng object bị xóa chính xác tại từng mili giây khi tới timeout.

### 11.3. Hai requests dùng cùng session đồng thời

Một user có thể gửi hai AJAX requests dùng cùng session. Servlet containers có thể xử lý chúng trên các threads khác nhau, nên **các objects lưu trong session không tự nhiên thread-safe**. Ví dụ lưu `ArrayList` rồi nhiều requests cùng sửa có thể tạo race, mất cập nhật hoặc lỗi.

Đối với session state mutable, ưu tiên state nhỏ, immutable hoặc đồng bộ hóa đúng phạm vi; nếu dùng distributed store, cần biết semantics của concurrent updates/versioning. Đừng đặt một mutable JDBC Connection trong session.

## 12. Session properties trong Spring Boot

Ví dụ `application.yml`:

~~~yaml
server:
  servlet:
    session:
      timeout: 30m
      persistent: false
      tracking-modes: cookie
      cookie:
        name: APPSESSION
        http-only: true
        secure: true
        same-site: lax
        path: /orders
~~~

Đây là cấu hình minh họa cho Spring Boot version có những keys trên. Cần kiểm tra version và **public URL thật**:

| Thuộc tính | Mục tiêu | Điều cần chú ý |
|---|---|---|
| `server.servlet.session.timeout` | Thời gian không hoạt động tối đa | Container có thể làm tròn theo phút; xác minh actual |
| `persistent` | Persistence local của Tomcat session khi runtime hỗ trợ | Không đồng nghĩa distributed shared store |
| `tracking-modes` | Cách Servlet container theo dõi session | Ưu tiên COOKIE, tránh URL rewriting chứa session ID |
| `cookie.name` | Tên cookie session | Không phải security barrier giữa hai apps dùng chung domain/path |
| `cookie.http-only` | Ngăn JavaScript thông thường đọc cookie | Không ngăn cookie được tự gửi tới server hoặc CSRF |
| `cookie.secure` | Browser chỉ gửi cookie qua kênh bảo mật phù hợp | Cần HTTPS ngoài và proxy topology đúng |
| `cookie.same-site` | Cross-site cookie behavior | Lax/Strict/None tùy login/SSO workflow |
| `cookie.path` | Cookie scope theo URL path | Không phải ranh giới bảo mật tuyệt đối giữa apps cùng origin |

Nếu không chắc `same-site` hay `tracking-modes` có được hỗ trợ ở một Spring Boot minor version, đối chiếu configuration metadata và test `Set-Cookie`. Không coi việc YAML parse thành công là bằng chứng property đã bind.

### 12.1. Timeout và đơn vị

Khai:

~~~properties
server.servlet.session.timeout=30m
~~~

thường diễn đạt 30 phút không hoạt động. Servlet Context API `setSessionTimeout(int)` dùng **phút**, còn `HttpSession.setMaxInactiveInterval(int)` dùng **giây**; không copy số `30` giữa hai APIs mà không đổi đơn vị.

Nếu đặt timeout rất nhỏ như vài giây, Tomcat/Spring Boot có thể có quy tắc làm tròn hoặc minimum/default khác nhau; kiểm chứng `getMaxInactiveInterval()` và expiration behavior trong lab.

### 12.2. Cookie path và context-path

Nếu application chạy trên `/orders`, cookie `Path=/orders` thường phù hợp để browser chỉ gửi nó cho URL thuộc prefix đó. Nếu app đổi public URL sang `/api/orders` qua ingress rewrite, phải kiểm thử:

- URL nào browser thật sự thấy và cookie Path nào được gửi?
- Backend Context path là `/orders` hay `/`?
- Có một app khác dùng cùng cookie name/path/domain không?
- Login redirect, logout và callback endpoints có còn nhận cookie không?

Đặt `Path=/` có thể khiến cookie được gửi rộng hơn cần thiết; đặt quá hẹp có thể gây mất session trên một số routes. Cookie path **không được coi là security isolation** thay cho host separation và authz.

### 12.3. SameSite chọn ra sao?

| Giá trị | Tác dụng tổng quát | Rủi ro/đánh đổi |
|---|---|---|
| `Strict` | Cookie hạn chế gửi khi điều hướng cross-site | Có thể phá một số login/SSO/return flows |
| `Lax` | Thường phù hợp nhiều webapps với top-level navigation | Không thay thế CSRF defense |
| `None` | Cho phép cross-site use cases | Browser hiện đại thường yêu cầu `Secure`, rủi ro CSRF tăng nếu thiếu kiểm soát |

Browser có rules thay đổi theo version; cần test thực tế với OAuth/OpenID Connect, iframe, cross-origin POST và mobile webviews. **SameSite không phải phương án thay thế đầy đủ cho CSRF tokens/Origin checks**, đặc biệt khi có workflow cross-site hợp lệ.

### 12.4. Secure cookie sau TLS termination

Khi public website là HTTPS nhưng ingress kết nối HTTP nội bộ tới Tomcat, việc đặt `secure: true` có thể bảo vệ cookie từ browser mà không cần embedded Connector tự terminate TLS. Tuy nhiên application vẫn cần xử lý forwarded scheme/host đúng để generate redirects/links/cookies và không tin spoofed headers.

**Không bật `server.forward-headers-strategy=native` chỉ để sửa một cookie mà bỏ qua trust policy của ingress.**

### 12.5. Cookie name và session collision

Hai applications cùng host/cookie domain có thể gây nhầm lẫn nếu dùng chung cookie name và path. Một tên như `APPSESSION` giúp phân biệt, nhưng attacker hoặc browser vẫn có thể gửi nhiều cookies cùng tên với path khác nhau. Cần kiểm soát domain/path, session ID entropy, host separation và xác thực; đổi tên cookie **không tự ngăn session hijacking**.

## 13. Thay session settings bằng ServletContextInitializer

Spring Boot hỗ trợ `ServletContextInitializer` để cấu hình Servlet context ở thời điểm khởi tạo:

~~~java
package com.example.orders.config;

import jakarta.servlet.SessionCookieConfig;
import jakarta.servlet.ServletContext;
import org.springframework.boot.web.servlet.ServletContextInitializer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ServletSessionConfiguration {

    @Bean
    ServletContextInitializer sessionInitializer() {
        return (ServletContext context) -> {
            context.setSessionTimeout(30); // minutes
            context.setSessionTrackingModes(
                    java.util.EnumSet.of(
                            jakarta.servlet.SessionTrackingMode.COOKIE));

            SessionCookieConfig cookie = context.getSessionCookieConfig();
            cookie.setName("APPSESSION");
            cookie.setHttpOnly(true);
            cookie.setSecure(true);
            cookie.setPath("/orders");
        };
    }
}
~~~

Điểm cần lưu ý:

1. Những API của `ServletContext`/`SessionCookieConfig` có **giới hạn thời điểm được gọi**: phải cấu hình trong giai đoạn application initialization trước khi context hoàn tất. Gọi từ một Controller lúc server đã chạy có thể gây `IllegalStateException` hoặc không được áp dụng.
2. Context path/cookie path phải phản ánh public routing. Không hardcode `/orders` nếu triển khai ở nhiều paths mà chưa có config.
3. Khi có cả `server.servlet.session.*` và ServletContextInitializer đổi cùng giá trị, phải kiểm chứng thứ tự và **source of truth**; ưu tiên properties đơn giản, dùng code chỉ khi cần.
4. `setSessionTimeout` tính bằng **phút** và thuộc Servlet API; `HttpSession.setMaxInactiveInterval` tính bằng **giây**.
5. Các thuộc tính bổ sung như SameSite có thể dùng Spring Boot property hoặc Tomcat CookieProcessor khi thích hợp; `SessionCookieConfig` API khả dụng phụ thuộc Servlet version.

### 13.1. Khi nào nên chọn initializer?

Ưu tiên khi cần logic dựa trên validated application config, phối hợp session tracking với registration khác, hoặc muốn triển khai một quy tắc khởi tạo portable giữa các Servlet containers. Không tạo ServletContextInitializer chỉ để thay một property mà framework đã hỗ trợ.

## 14. Tùy chỉnh Tomcat Context trực tiếp

Với một số thuộc tính đặc thù Tomcat, có thể dùng `TomcatServletWebServerFactory.addContextCustomizers(...)`.

~~~java
package com.example.orders.config;

import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ContextSessionConfiguration {

    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
            contextSessionCustomizer() {
        return factory -> factory.addContextCustomizers(context -> {
            context.setSessionTimeout(30); // Tomcat Context uses minutes
            context.setSessionCookieName("APPSESSION");
        });
    }
}
~~~

Đây là **phương án thay thế** cho các cấu hình tương ứng ở mục 12–13, không yêu cầu bật tất cả cùng lúc. `Context` ở đây là `org.apache.catalina.Context`, không phải Spring `ApplicationContext`.

### 14.1. Vấn đề thứ tự customizers

Spring Boot có thể thực hiện configuration binding, factory customizers, Servlet Context initialization và Tomcat context preparation theo thứ tự được framework quyết định. Nếu nhiều thành phần cùng đổi session timeout/cookie name, **giá trị cuối cùng phụ thuộc thứ tự áp dụng**. Một ví dụ chạy tốt trên Boot minor version này chưa đủ chứng minh luôn tương thích trên version khác.

Hướng vận hành:

- Dùng một cách cấu hình chính khi có thể.
- Nếu bắt buộc override, xác định bean ordering và verify effective value.
- Thử `Set-Cookie`, session creation/timeout và JMX/session manager state.
- Ghi rõ trong code review tham số nào là Tomcat-specific.

### 14.2. CookieProcessor và SameSite ở Tomcat

Tomcat có `org.apache.tomcat.util.http.Rfc6265CookieProcessor` để xử lý cookies và một số tùy chọn về SameSite. Một cách programmatic trên những Tomcat versions hỗ trợ:

~~~java
factory.addContextCustomizers(context -> {
    org.apache.tomcat.util.http.Rfc6265CookieProcessor processor =
            new org.apache.tomcat.util.http.Rfc6265CookieProcessor();
    processor.setSameSiteCookies("lax");
    context.setCookieProcessor(processor);
});
~~~

Snippet giả định có biến `factory` là `TomcatServletWebServerFactory`. **Không** mặc định lắp CookieProcessor chỉ để set session cookie SameSite nếu `server.servlet.session.cookie.same-site` đã đủ; CookieProcessor có thể ảnh hưởng cách Tomcat xử lý **nhiều cookies** khác, không chỉ session cookie. Kiểm tra interactions với Spring Boot cookie customization và thứ tự khai báo.

### 14.3. Thay đổi session Manager bằng API

Tomcat `Context` có `Manager` (ví dụ `StandardManager` hoặc `PersistentManager`) để quản lý lifecycle và lưu trữ sessions. Customizing Manager có thể cần khi migration legacy, nhưng đó là cấp can thiệp sâu hơn properties:

- Có thể thay thế default manager do Boot/Tomcat khởi tạo.
- Phải kiểm tra session ID generator, expiration/background processing, persistence, classloader serialization và shutdown behavior.
- Có thể xung đột với Spring Session hoặc một framework-specific session resolver.
- Nếu dùng shared session store, phải bảo vệ credentials, TTL, consistency và outage behavior.

**Không tự tạo một Manager mới sau khi Context đã chạy** chỉ để đổi timeout; cách này có thể làm mất active sessions. Ưu tiên đúng lifecycle API/Context customizer và integration tests.

## 15. Cấu hình session theo request: khi nào cần?

`HttpSession` cho phép đặt inactivity timeout **cho một phiên cụ thể**:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;

public final class SessionTimeoutService {

    public void shortenForSensitiveFlow(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.setMaxInactiveInterval(5 * 60); // seconds
        }
    }
}
~~~

Đây là lựa chọn có chủ đích: thay đổi timeout của session dùng chung cho mọi request thuộc session ấy, không chỉ một endpoint. Với Spring Session/external store, phải kiểm tra repository expiration semantics và session mutation persistence của implementation. Không dùng một session timeout ngắn thay cho expiry/revocation của OAuth token hoặc reset token.

### 15.1. Kiểm tra session mà không tạo thêm session

~~~java
HttpSession existing = request.getSession(false);
if (existing != null) {
    int seconds = existing.getMaxInactiveInterval();
    // Chỉ log mức phân loại/giá trị an toàn, không log session ID.
}
~~~

`request.getSession(false)` giúp kiểm tra session có tồn tại không mà **không ép tạo session mới**. Nếu gọi `getSession(true)` trong health check hay Servlet Filter cho mọi request, bạn có thể tạo số lượng session không cần thiết, tăng heap/Redis traffic và gửi cookies không cần thiết.

### 15.2. Timeout không phải absolute deadline

Nếu user liên tục hoạt động, inactivity timeout được reset theo semantics truy cập session. Nghiệp vụ yêu cầu user đăng nhập lại sau 12 giờ dù vẫn active cần absolute lifetime/re-authentication policy trong application/security layer; `maxInactiveInterval` riêng không thỏa điều kiện đó.

## 16. Session fixation, logout và bảo vệ identifier

Session ID là một **bearer credential** trong nhiều hệ thống: ai có ID hợp lệ có thể tận dụng phiên nếu các cơ chế khác không ngăn. Vì vậy, bảo vệ transport và browser cookie quan trọng nhưng chưa đủ.

### 16.1. Đổi session ID sau authentication

Servlet API hỗ trợ `HttpServletRequest.changeSessionId()` khi có session hiện hữu. Trong ứng dụng dùng Spring Security, nên sử dụng **session fixation protection** của framework, tránh tự viết một flow đăng nhập riêng mà bỏ qua CSRF/security context handling.

Snippet minh họa Servlet API:

~~~java
import jakarta.servlet.http.HttpServletRequest;

public final class SessionSecurity {

    public void rotateAfterAuthentication(HttpServletRequest request) {
        if (request.getSession(false) != null) {
            request.changeSessionId();
        }
    }
}
~~~

Chỉ gọi ở bước authentication thành công đã được thiết kế; đừng tự rotate ID trên mọi request. Cần kiểm tra sự kiện session-id-change trong auditing nếu nghiệp vụ yêu cầu, nhưng **không log giá trị session ID cũ/mới**.

### 16.2. Logout

~~~java
var session = request.getSession(false);
if (session != null) {
    session.invalidate();
}
~~~

Trong Spring Security, framework logout handlers còn có thể xóa security context, cookies, CSRF state và remember-me tokens. Không thay toàn bộ workflow bằng một dòng `invalidate()` nếu hệ thống có các credential khác còn hiệu lực.

### 16.3. Không đưa session ID vào URL

Servlet API có cơ chế URL rewriting như `response.encodeURL(...)` và những môi trường legacy dùng `;jsessionid=...` khi cookie unavailable. Đưa session ID vào URL gây nguy cơ lưu trong browser history, proxy/access logs, Referer, analytics và support tickets.

Ưu tiên `SessionTrackingMode.COOKIE` trong webapp thích hợp; xác minh URL không chứa session ID khi cookies bị tắt. Những ứng dụng có yêu cầu no-cookie hiếm cần đánh giá mối đe dọa riêng, không mặc định dùng URL rewriting để tăng compatibility.

### 16.4. Không coi Secure/HttpOnly/SameSite là authz

- `Secure` bảo vệ việc browser gửi cookie trên kênh HTTPS phù hợp.
- `HttpOnly` giảm khả năng JavaScript trong browser đọc cookie, nhưng không phòng mọi XSS/CSRF.
- `SameSite` hạn chế một số trường hợp cross-site sending.
- `Path`/`Domain` điều khiển scope cookie.

Không thuộc tính nào thay thế server-side authentication, authorization, session rotation, TLS và CSRF defense.

## 17. Session persistence cục bộ: có giới hạn

Trong Tomcat độc lập có những cấu hình Manager cho phép lưu phiên khi dừng/restart theo lifecycle nhất định. Spring Boot có lựa chọn session persistence **khi phiên bản và embedded container hỗ trợ**:

~~~yaml
server:
  servlet:
    session:
      persistent: false
~~~

Mặc định nên coi in-memory sessions có thể mất khi process chết/restart, trừ khi đã cấu hình persistence và **thử thực tế**.

### 17.1. Persistence sau restart không phải HA

Một session được serialize ra local disk rồi khôi phục khi cùng instance restart **không tự giải quyết**:

- Node bị xóa cùng ephemeral filesystem/container.
- Traffic chuyển sang replica khác.
- Rolling deploy đang chạy song song versions với class/schema session khác.
- Storage full/permission denied.
- Failure đột ngột không có clean shutdown.

Nếu chọn local persistence, kiểm tra file store directory, permissions, serialization, shutdown behavior, integrity và retention. Session objects có thể chứa PII/credentials; các files đó phải được bảo vệ. Không mount một shared directory cho nhiều Tomcat Managers rồi giả định đọc/ghi đồng thời sẽ an toàn.

### 17.2. Chỉ định store directory

Một số Spring Boot versions expose `server.servlet.session.store-dir` đi kèm persistent mode. Cần kiểm tra **đúng property/version** và vị trí runtime: embedded temp directory, writable volume, chỗ log/backup và permissions. Đừng sửa file `SESSIONS.ser` thủ công khi Tomcat còn chạy.

### 17.3. Serialize session có thể thất bại

Nếu objects đặt trong `HttpSession` không serializable, hoặc chứa references tới file handles, Spring beans, sockets, JDBC connections, executors, classloaders, việc serialize có thể lỗi hoặc tạo dữ liệu không thể dùng sau redeploy. Ngay cả khi implement `Serializable`, tương thích schema/`serialVersionUID` giữa các phiên bản vẫn phải được kiểm tra.

Thay vì lưu object graph lớn, ưu tiên state nhỏ/ID ổn định hoặc external store có serialization contract rõ ràng.

## 18. Nhiều replicas: sticky session, Tomcat cluster hay Spring Session?

Một ứng dụng Spring Boot chạy hai instances:

~~~mermaid
flowchart TD
    C[Browser with APPSESSION cookie] --> LB[Load balancer]
    LB --> A[Tomcat instance A]
    LB --> B[Tomcat instance B]
    A --> MA[In-memory Session Manager A]
    B --> MB[In-memory Session Manager B]
    MA -.->|Not automatically shared| MB
~~~

Nếu request đầu tạo session ở A, request tiếp theo vào B **không mặc định** tìm thấy cùng state, kể cả hai nodes dùng cùng cookie name, code, port và session timeout. Cần lựa chọn có chủ đích.

| Giải pháp | Ưu điểm | Hạn chế |
|---|---|---|
| Local session + sticky routing | Đơn giản, không thêm store | Node failure/rebalance làm mất state; khó rolling deploy |
| Local persistence | Có thể khôi phục trên đúng node/volume | Không cung cấp cross-node sharing |
| Tomcat clustering/session replication | Có tính năng native Tomcat | Phức tạp về cluster, serialization, failover, networking |
| **Spring Session với external repository** | Session lifecycle do Spring Session quản lý, dùng chung storage khi cấu hình | Thêm Redis/DB dependency, serialization, TTL, security |
| Stateless auth/session-less API | Dễ scale replicas khi phù hợp | Credential lifecycle, revocation và CSRF/authorization tradeoffs |

**Chọn một session authority** và biết rõ implementation thực tế. Không giả định bật Spring Session sẽ đồng thời dùng Tomcat StandardManager và hai nơi lưu state nhất quán; Spring Session thường thay thế lớp truy cập session ở Servlet request thông qua filter/repository của nó.

### 18.1. Spring Session với Redis: ví dụ kiến trúc

~~~mermaid
flowchart LR
    B[Browser] --> LB[Ingress]
    LB --> A[Spring Boot A]
    LB --> C[Spring Boot B]
    A --> SA[Spring Session filter/repository A]
    C --> SC[Spring Session filter/repository B]
    SA --> R[(Redis session store)]
    SC --> R
~~~

Với Spring Boot 3.x và dependency management phù hợp, một build Gradle có thể bổ sung các thư viện tương ứng:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
    implementation("org.springframework.session:spring-session-data-redis")
}
~~~

Đây là **fragment**; dự án cần có Spring Boot plugin, repositories, Java toolchain và Redis client configuration phù hợp. Tùy Spring Boot/Spring Session version, auto-configuration có thể phụ thuộc classpath và một số properties, hoặc cần khai báo repository bằng annotation/config. Không coi việc thêm dependency đã đủ nếu Redis không kết nối được.

Ví dụ cấu hình môi trường lab:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal.test
      port: 6379
server:
  servlet:
    session:
      timeout: 30m
      cookie:
        http-only: true
        secure: true
        same-site: lax
~~~

Không đặt Redis production credentials vào source. Với Redis ngoài trust boundary, cần TLS/authentication, network ACL, resource limits, availability và monitoring. Nếu Redis chậm hoặc outage, **session-dependent requests có thể bị ảnh hưởng** dù Tomcat workers còn trống.

### 18.2. Redis TTL có giống session timeout không?

Session expiry có thể liên quan tới maxInactiveInterval/TTL và cách repository refresh access times. Không suy TTL đúng từng giây nếu repository có cleanup jobs/expiry events hoặc lưu auxiliary keys. Test trong staging:

1. Tạo session.
2. Gửi request tiếp theo sau một khoảng và xác minh state giữ đúng.
3. Chờ quá inactive timeout rồi xác minh session không còn hợp lệ.
4. Restart một Tomcat node nhưng giữ Redis và test session continuity.
5. Test Redis outage, storage eviction và failover behavior.

### 18.3. Session serialization và rolling deploy

Nếu session store chứa serialized Java objects, phiên bản A có thể không đọc được objects do phiên bản B ghi khi schema/classnames thay đổi. Ưu tiên cấu trúc session data nhỏ, serializer/schema versioning được quản lý và backward compatibility qua rolling deployment.

Không lưu full domain entities, JPA lazy proxies, Spring beans, DB connections hoặc file handles trong session. Chuyển sang external session store **không tự giải quyết** object-model coupling hoặc rủi ro deserialization.

### 18.4. Khi nào stateless tốt hơn?

Đối với API machine-to-machine hoặc JWT-based services được thiết kế stateless, có thể không cần tạo HttpSession. Nhưng token validation, revocation, clock skew, audience/scope, key rotation và authorization vẫn phải được quản lý. “Stateless” không đồng nghĩa bỏ logging/auditing/security.

## 19. Tomcat Session Manager và những giới hạn khi tùy chỉnh

Trong Tomcat, `Manager` thuộc về một `Context`. Với embedded Spring Boot, một Context Manager mặc định thường xử lý sessions nếu không có framework replacement.

### 19.1. Các khía cạnh của Manager

- Tạo identifier đủ entropy và xác minh session ID.
- Lưu và tra session theo ID.
- Theo dõi access/inactivity, expiration và invalidation.
- Giữ attributes, kích thước state và memory usage.
- Persistence nếu Manager được cấu hình và hỗ trợ.
- Metrics như active session count, expired sessions, max active/processing.

Không nhầm component này với webapp **Tomcat Manager** (deploy/undeploy WAR), và cũng không nhầm với Spring Boot Actuator.

### 19.2. Thay Manager có rủi ro gì?

Đối với use case đặc biệt, Tomcat `Context.setManager(...)` có thể nhận một Manager được tạo bằng API trước khi Context hoạt động. Tuy nhiên:

1. Thời điểm thay Manager phải nằm đúng lifecycle.
2. Manager cần khởi tạo cùng Context và session ID generator.
3. Một số manager có cấu hình store/serialization/cluster riêng.
4. Thay Manager khi server đã phục vụ requests có thể **làm mất hoặc không tương thích các sessions hiện hữu**.
5. Có thể ảnh hưởng Spring Session và custom session wrappers.

Nếu chỉ cần cookie name, timeout và SameSite, **không cần thay Manager**. Nếu cần multi-replica session sharing, nên đánh giá Spring Session/external repository trước khi tự triển khai Tomcat cluster manager.

### 19.3. Active sessions không bằng active users

Một user có thể có nhiều devices, nhiều sessions; một session có thể ẩn danh; client có thể từ chối cookie hoặc bot có thể tạo nhiều sessions. Do đó, `activeSessions=5000` không có nghĩa là 5000 logged-in users. Dùng metrics với mục đích và định nghĩa rõ, và không export session IDs vào labels.

### 19.4. Kích thước session và heap

Nếu 10.000 sessions cùng giữ object graph trung bình 50 KiB, tổng payload logic xấp xỉ **488 MiB** trước overhead của object/class/Manager/GC. Đây là phép minh họa chứ không phải sizing chính xác, vì shared references và object layouts khác nhau.

Nếu app giữ danh sách đơn hàng đầy đủ, cache báo cáo hoặc các đối tượng liên kết lớn trong session, live heap sau GC có thể tăng. Với Redis, bộ nhớ được chuyển sang store chứ không miễn phí; phải theo dõi serialization size, network transfer, eviction và latency.

## 20. Session timeout và session store khi app bị chậm hoặc bị dừng

Trong sản xuất, session behavior phải được xem cùng request latency, JVM pauses, thread pool, network và database:

- **GC pause:** có thể kéo dài thời gian request xử lý; không tự reset absolute session TTL policy.
- **Tomcat worker saturation:** request với cookie hợp lệ có thể đợi quá lâu và hết hạn trước khi được xử lý.
- **Session store timeout:** nếu Redis/DB chưa trả response, app có thể 5xx; không nên âm thầm tạo session mới làm mất state.
- **Rolling deploy:** một node bị draining cần hoàn thành các requests đang dùng session hoặc client retry được thiết kế an toàn.
- **Clock/TTL discrepancies:** các node và store có thể xử lý thời gian khác nhau; cần consistent time and expiry semantics.

### 20.1. Session store timeout không phải HTTP connector timeout

Ví dụ Tomcat `server.tomcat.connection-timeout=20s` không đặt timeout của Redis read, JDBC borrow hoặc HTTP response từ session repository. Mỗi dependency cần timeout/circuit-breaker và failure policy riêng.

### 20.2. Session creation gây memory pressure

Nếu filter/health endpoint luôn gọi `getSession(true)`, service có thể tạo nhiều sessions không cần thiết. Với Tomcat local sessions, điều đó tiêu heap và tăng GC pressure; với Redis, tăng writes và TTL keys. Kiểm soát session creation ở controller/security layer; với stateless APIs, cấu hình security context/session creation phù hợp.

## 21. Hai Connector cùng một app: phiên có dùng chung không?

Giả sử:

~~~text
Connector A: http://127.0.0.1:8080/orders/
Connector B: http://127.0.0.1:9091/orders/
Same Tomcat Engine/Host/Context and same Session Manager
~~~

Cookie matching của browser **không dựa trên TCP port**. Một cookie với domain/path phù hợp có thể được browser gửi tới cả hai ports của cùng host; trong ví dụ lab cùng Context/Manager, chúng có thể cùng tham chiếu một server-side session.

**Rủi ro lớn:** nếu port B là HTTP không mã hóa và browser vẫn gửi một session cookie không có `Secure`, session identifier có thể bị lộ trên đường truyền. Với `Secure`, browser thường không gửi cookie qua HTTP nhưng hành vi đối với loopback/localhost có ngoại lệ giữa browsers. Không xem môi trường lab loopback là mô hình security của Internet.

### 21.1. Các khía cạnh phải test

- Cookie `Secure`/`Path`/`Domain` khi đăng nhập qua Connector A.
- Port B có bị Internet/sidecar/cluster network truy cập hay không?
- Có bypass ingress auth/WAF/TLS/rate limiting qua port B không?
- Nếu `X-Forwarded-Proto` xuất hiện, Connector nào được phép tin?
- Absolute redirects có chuyển sang host/port sai không?
- Request qua B có cùng Context/Manager hay một custom Host khác?

Nếu mục tiêu thật là quản trị tách biệt, ưu tiên **management application context/port có bảo vệ** hoặc platform health check, không dùng một secondary Connector làm “security partition”.

### 21.2. WebSockets và HTTP/2

Các listeners có thể khác hỗ trợ WebSocket upgrade, TLS/ALPN và HTTP/2. Một session qua WebSocket handshake phụ thuộc browser cookie/security policy và implementation; không tự đồng nhất session lifetime với WebSocket connection lifetime. Với HTTP/2, nhiều streams trên một TCP connection vẫn có thể truy cập same application session; không giới hạn sessions bằng max TCP connections.

## 22. Cấu hình Actuator và metrics cho Connector/session

Metrics giúp xác minh runtime không chỉ “đã khởi động” mà còn hoạt động đúng dưới tải.

| Nhóm | Quan sát | Ý nghĩa |
|---|---|---|
| HTTP latency | p50/p95/p99, RPS, 4xx/5xx | SLO của request qua các Connectors |
| Connector/thread pool | Current/busy threads, open connections, timeouts | Capacity/queueing |
| Access log | Rate/status, duration, request ID | Điều tra và audit, không ghi bí mật |
| Valve behavior | Count/latency, forwarded client address sau normalization | Valve có đang áp dụng không |
| Local sessions | Active/expired sessions, session timeouts | Heap và session retention |
| Spring Session repository | Store latency, failed operations, Redis connections, key TTL | HA session dependency |
| JVM | Heap/GC pauses, CPU/memory, threads | Khả năng Tomcat xử lý và giữ session |

Spring Boot Actuator/Micrometer có thể cung cấp metrics cho JVM, Tomcat và HTTP server tùy dependency/version/enablement. Một số Tomcat session/connector metrics cần MBean registry hoặc instrumentation phù hợp; **không giả định mọi metric name xuất hiện tự động**.

### 22.1. Tên metric và cardinality

Một metric ví dụ:

~~~text
http.server.requests{method="GET",route="/orders/{id}",status="200"}
~~~

Đây là format minh họa, không phải tên metric cố định của mọi Micrometer/OTel version. **Không đưa session ID, raw URL, email, Access token hoặc `JSESSIONID` vào labels**. Session ID có cardinality cao và là credential nhạy cảm.

### 22.2. Bảo vệ Actuator

Management endpoints có thể lộ thông tin vận hành, environment, bean configuration hoặc heap dumps nếu expose sai. Khi dùng `management.server.port`, cần bảo vệ cả network và Spring Security authorization. Đừng bật `/actuator/env` hay `/actuator/heapdump` công khai để kiểm tra session.

### 22.3. JMX validation

Tomcat có MBeans cho ThreadPool, GlobalRequestProcessor, Manager/Context tùy version và cách embedded runtime đăng ký JMX. Nếu dùng exporter, kiểm tra **thực tế object names và attributes**; không viết dashboards giả định naming của standalone luôn giữ nguyên. Với nhiều Connector, metrics phải tách đúng port/protocol và instance.

## 23. Một cấu hình tổng hợp cho ứng dụng Spring Boot

Đây là một **baseline tham khảo**, không phải manifest production hoàn chỉnh:

~~~yaml
server:
  address: 0.0.0.0
  port: 8080
  servlet:
    context-path: /orders
    session:
      timeout: 30m
      persistent: false
      tracking-modes: cookie
      cookie:
        name: APPSESSION
        http-only: true
        secure: true
        same-site: lax
        path: /orders
  tomcat:
    threads:
      max: 200
      min-spare: 20
    max-connections: 8192
    accept-count: 100
    accesslog:
      enabled: true
      directory: logs
      pattern: '%t %m %s %D'

# Chỉ sử dụng khi ứng dụng ở sau trusted ingress.
server.forward-headers-strategy: native

management:
  endpoints:
    web:
      exposure:
        include: health,info
~~~

**Các giới hạn của mẫu:**

- Cookie `Secure` yêu cầu kiểm thử HTTPS public scheme. Nếu môi trường lab chỉ dùng HTTP, browser có thể không gửi cookie như bạn mong đợi; đừng tắt Secure trên production để “sửa” test.
- `server.forward-headers-strategy=native` chỉ đúng khi proxy trust policy và header normalization được thiết kế/kiểm chứng.
- `server.tomcat.accesslog.enabled=true` đã tạo access logger; **không thêm AccessLogValve thứ hai** bằng code ở mục 8.
- Mẫu này **không** thêm Connector 9091, không bật TLS trên Tomcat chính và không cấu hình shared session store.
- `management.endpoints.web.exposure.include` chỉ điều khiển exposure, **không** tự định nghĩa authentication/authorization.
- Khi chuyển sang Spring Session, kiểm tra TTL/cookie settings và auto-configuration theo version; không giả định `persistent: false` là policy của Redis store.

### 23.1. Kiểm tra syntax và precedence

Trong YAML, khi thêm trực tiếp một property dạng dotted name như `server.forward-headers-strategy`, Spring Boot có thể bind theo cơ chế property names; tuy nhiên để tránh nguồn cấu hình bị phân tán, dạng cây rõ ràng và **không lặp khóa `server`** sẽ dễ review hơn. Ví dụ bản production nên gộp:

~~~yaml
server:
  forward-headers-strategy: native
  port: 8080
  servlet:
    session:
      timeout: 30m
~~~

Hai snippet là **minh họa cách biểu diễn**, không phải yêu cầu khai báo hai lần. Không copy cả hai cấu hình vào cùng một file với key bị lặp và kỳ vọng parser/merge luôn có cùng behavior.

### 23.2. Mẫu Java customizers tối giản

Khi cần thêm **một** Connector nội bộ và **một** custom Valve, tổ chức code theo từng trách nhiệm:

~~~text
config/
  ExtraConnectorConfiguration.java
  SafeAccessLogConfiguration.java
  TrustedProxyConfiguration.java
  ServletSessionConfiguration.java
~~~

Các tên file trên là ví dụ tổ chức source, **không tạo những file ấy trong bài học**. Không bật cả `SafeAccessLogConfiguration` và `server.tomcat.accesslog.enabled=true`. Không bật `TrustedProxyConfiguration` cùng một native forwarded-header auto-configuration tạo Valve thứ hai.

### 23.3. Đặt môi trường có thẩm quyền

| Cấu hình | Nơi ưu tiên sở hữu |
|---|---|
| Mặc định port/timeout/session policy | Spring Boot configuration |
| Port bổ sung không phổ biến | Typed application configuration + customizer |
| TLS ở ingress | Ingress secret/routing policy |
| TLS ở Tomcat | Spring Boot SSL config/SSL Bundle/Tomcat SSLHostConfig |
| Session Redis credentials | Secret manager + Spring Redis client |
| HTTP access logging | Tomcat accesslog config hoặc một Valve duy nhất |
| Trusted proxy list | Platform ingress policy và Tomcat/framework trust settings |
| JVM heap/GC | Deployment JVM options, không phải Connector properties |

## 24. Bài thực hành: kiểm chứng Connector và Session

Các bài tập chỉ thực hiện trên **Tomcat/Spring Boot staging hoặc lab** có quyền truy cập. Không cố tạo sessions vô hạn, mở public management/extra ports, hay gửi cookie/credential thật đến endpoint thử nghiệm.

### 24.1. Một Controller dùng để kiểm tra session (lab)

~~~java
package com.example.orders.lab;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/lab/session")
public class SessionLabController {

    @PostMapping("/start")
    public Map<String, Object> start(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("testState", "started");
        return Map.of(
                "active", true,
                "maxInactiveIntervalSeconds",
                session.getMaxInactiveInterval());
    }

    @GetMapping("/inspect")
    public Map<String, Object> inspect(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session == null) {
            return Map.of("active", false);
        }
        return Map.of(
                "active", true,
                "hasTestState",
                session.getAttribute("testState") != null,
                "maxInactiveIntervalSeconds",
                session.getMaxInactiveInterval());
    }

    @PostMapping("/end")
    public Map<String, Object> end(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        if (session != null) {
            session.invalidate();
        }
        return Map.of("ended", true);
    }
}
~~~

Đây là Controller **chỉ dùng trong lab**, tuyệt đối không expose trong production. Nó không trả session ID/cookie value; chỉ trả boolean và timeout. Nếu ứng dụng có Spring Security/CSRF protection, các POST requests cần token hoặc phương thức kiểm thử tương ứng; **không tắt CSRF ở production** chỉ để lệnh curl chạy được.

### 24.2. Khởi động ứng dụng

Trong staging giả sử server chạy ở `8080` với Context `/orders`:

~~~bash
java -jar orders.jar --server.port=8080
~~~

Lệnh chỉ minh họa. Nếu port đã được process khác sử dụng, Tomcat sẽ không thể bind; phải xem lỗi cụ thể và OS listener, không thay port tùy tiện trên production.

### 24.3. Kiểm tra primary và additional Connector

Với extra Connector loopback `9091` ở mục 5:

~~~bash
# Quan sát các listener TCP trong môi trường lab Linux
ss -ltn

# Primary Connector
curl --silent --show-error --include \
  http://127.0.0.1:8080/orders/lab/session/inspect

# Extra Connector (loopback cùng namespace)
curl --silent --show-error --include \
  http://127.0.0.1:9091/orders/lab/session/inspect
~~~

Nếu extra Connector được bind 127.0.0.1, test từ một host/container khác có thể không kết nối dù server hoạt động đúng. **Port 9091 phục vụ cùng app** theo cấu hình minh họa: bạn phải nhìn thấy đúng route, không chỉ health endpoint. Nếu thật sự muốn chỉ cho health, dùng management architecture khác.

### 24.4. Kiểm tra session creation và cookie flags

Trong môi trường HTTPS staging thích hợp, tạo cookie jar để thử:

~~~bash
# Cookie jar CHỈ chứa session giả trong lab; bảo vệ file và xóa sau thử.
curl --silent --show-error \
  --cookie-jar ./lab-session-cookies.txt \
  -X POST \
  https://staging.example.test/orders/lab/session/start

curl --silent --show-error \
  --cookie ./lab-session-cookies.txt \
  https://staging.example.test/orders/lab/session/inspect

curl --silent --show-error \
  --cookie ./lab-session-cookies.txt \
  -X POST \
  https://staging.example.test/orders/lab/session/end
~~~

**Không dùng cookie của user thật.** File `lab-session-cookies.txt` vẫn là session credential trong môi trường test nên không commit, không upload vào chat/ticket và phải xóa có kiểm soát sau bài. Với Spring Security, những requests POST có thể yêu cầu CSRF token và authenticating test client; đừng tắt bảo vệ ở production.

Khi xem HTTP `Set-Cookie` header trong browser dev tools, kiểm tra tên, Path, Secure, HttpOnly, SameSite. Không copy giá trị session ID vào nhật ký hoặc tài liệu chia sẻ.

### 24.5. Đo session timeout

Thử:

1. Tạo session và xem `maxInactiveIntervalSeconds`.
2. Không gửi request tới session trong thời gian dài hơn timeout lab đã đặt.
3. Gửi `/inspect` với cookie cũ.
4. Xác minh session không còn active hoặc repository đã expire theo policy.
5. Thử lại với vài requests trong khoảng timeout để kiểm chứng inactivity behavior.

Với session store bên ngoài, TTL/repository eviction scheduling có thể tạo độ trễ thực tế so với mốc hết hạn; cần biết chính xác semantic của implementation.

### 24.6. Kiểm tra session failover

Chạy hai Spring Boot instances A/B có cùng cookie domain/path nhưng **hai local managers**:

- Tạo session qua A.
- Gửi request với cookie ấy tới B.
- Xác nhận B không tự đọc được state của A.

Sau đó trong một lab khác bật **Spring Session shared repository** và kiểm tra lại. Không sử dụng session của khách hàng thật hoặc deploy hai phiên bản có serializer không tương thích.

### 24.7. Kiểm thử không rò rỉ session ID

Xem các nơi ghi log:

- Tomcat AccessLogValve và NGINX/ingress.
- Spring MVC/application logs.
- Distributed tracing/APM.
- Error responses.
- Metrics labels.

Không để `%{Cookie}i`, `%{JSESSIONID}c`, raw `Set-Cookie` hoặc session ID xuất hiện ở log tập trung. Có thể dùng synthetic canary hoàn toàn vô hiệu để test, không dùng credential thật.

## 25. Bài thực hành: Valve và forwarded headers

### 25.1. Kiểm thử AccessLogValve

1. Bật `server.tomcat.accesslog.enabled=true` **hoặc** thêm Valve trong Java, không làm đồng thời.
2. Gửi request có query canary giả:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:8080/orders/lab/session/inspect?token=LAB_CANARY_NOT_A_SECRET'
~~~

3. Tìm entry ở sink thật, kiểm tra chỉ có timestamp/method/status/duration, **không chứa query canary**.
4. Đổi trạng thái 200/404 của request và xem HTTP status ghi đúng.
5. Xác minh không có một Valve cũ khác ghi raw `%r` hoặc `%q`.

Không đưa token thật vào URL; HTTPS cũng không bảo đảm endpoint/proxy không ghi query.

### 25.2. Kiểm thử RemoteIpValve trong staging

Thiết lập ingress thật sự được tin cậy, gửi request HTTPS công khai rồi kiểm tra:

- Scheme trong application có phản ánh HTTPS ngoài không?
- Redirect URL có đúng hostname/port không?
- Cookie `Secure` và OAuth callback có đúng không?
- Logs ghi remote IP theo policy/trust chain hay đang ghi forged input?

Thử gửi `X-Forwarded-For` giả từ **client nằm ngoài trusted proxy**, xác minh ingress loại bỏ/ghi đè và Tomcat không cho client tự giả IP nội bộ. Với connector exposed trực tiếp, cần xem cách Valve xử lý request không qua proxy.

### 25.3. Kiểm tra Valve order và duplicate

Trong staging, quan sát:

1. Có bao nhiêu `AccessLogValve` thực tế ở Engine/Host/Context?
2. Có bao nhiêu `RemoteIpValve` hoặc framework forwarded-header filters?
3. Request ID được Filter tạo có sẵn tại thời điểm access logging không?
4. Exception/timeout và 404 có được ghi đúng level không?
5. Async request duration từ custom timing Valve có thực sự phản ánh full lifecycle không?

Nếu một request tạo hai access log entries hoặc client IP bị diễn giải hai lần, sửa số lượng và thứ tự cấu hình trước khi tăng log verbosity.

## 26. Troubleshooting Connector, Valve và session

| Triệu chứng | Giả thuyết khả dĩ | Cách xác minh trước khi sửa |
|---|---|---|
| `Address already in use` khi startup | Primary/extra Connector cùng port hoặc trùng process khác | `ss -ltn`, PID/container port mapping |
| `server.port` đổi nhưng extra port không đổi | Extra Connector bị hardcode `setPort` | Xem customizer và listener thực tế |
| Thêm Connector nhưng không truy cập được từ ngoài | Bind loopback, firewall/network policy, container mapping | Đối chiếu địa chỉ bind và namespace |
| Cổng phụ truy cập được mọi route | Connectors cùng đi vào một Context | Đây có thể là hành vi đúng; kiểm soát network/authorization |
| HTTP vào secondary listener không tự redirect | Thiếu proxy redirect/security constraint | Kiểm tra cấu hình HTTPS routing và redirect mechanism |
| `setScheme("https")` nhưng TLS handshake fail | Không có SSLHostConfig/certificate thật | Kiểm tra listener TLS, keystore, protocol handler |
| `server.ssl.*` tác động port chính nhưng không port phụ | SSL config không được áp tự động cho extra Connector | Xem SSL config từng Connector |
| HTTP/2 không được thương lượng | TLS/ALPN/JDK/Connector chưa phù hợp | Kiểm tra `curl -v --http2`/ALPN và protocol |
| HTTP 404 dù port lắng nghe | Sai Context path/proxy rewrite | Gọi trực tiếp URL `/orders/...` theo mapping |
| Access log bị ghi hai lần | Property và Java customizer đều tạo AccessLogValve | Liệt kê active Valves và output sinks |
| Query/token lộ trong log | Pattern `%r`/`%q` hoặc proxy log | Kiểm tra từng sink, bỏ raw input |
| Request ID thiếu ở access log | Filter chưa chạy, sai dispatcher/order, request bị reject sớm | Context pipeline, filter registration, error paths |
| Remote IP vẫn là ingress IP | Chưa bật native strategy hoặc trust config không match | Runtime Valve, network chain, X-Forwarded-For |
| Remote IP có thể bị client giả | Ingress không sanitize forwarded header | Test spoof trên staging, sửa trust boundary |
| Redirect loop HTTP↔HTTPS | Scheme/forwarded headers xử lý sai hoặc hai lần | Proxy và Spring Boot strategy/Valve count |
| Secure cookie không xuất hiện | Cookie config chưa bind hoặc framework tự set khác | HTTP `Set-Cookie` trên public HTTPS flow |
| Cookie không gửi đến route | Path/Domain/SameSite/Secure không khớp | Browser dev tools, public path, cross-site flow |
| Session tự mất khi đi node khác | Local sessions không share | Test routing A→B, sticky routing, store |
| Session mất sau restart | In-memory Manager/ephemeral files | Persistence/Redis config, node lifecycle |
| `java:comp/env` không thấy resource | JNDI chưa setup, không phải lỗi Session Manager | Kiểm tra naming/ContextResource riêng |
| Session expiry quá sớm | Timeout units/clock/persistence/redis TTL sai | `getMaxInactiveInterval()`, actual TTL/store behavior |
| Session không bao giờ hết hạn | App refresh mỗi lần, background requests, timeout quá dài | Access timeline, maxInactiveInterval, repository TTL |
| JSP page 404 sau đổi context | MVC route/resource/packaging khác | Kiểm tra JSP support và Context path |
| Tomcat Manager 404 | Embedded JAR không tự deploy Manager | Dùng orchestration/Actuator phù hợp |
| Spring Boot property không bind | Sai property name cho Boot version | Configuration metadata, startup logs, effective values |
| Java customizer không chạy | Bean nằm ngoài component scan, wrong server factory | App context, condition report, dependencies |
| ServletContextInitializer không set cookie | Đăng ký sai hoặc gọi sau initialization | Startup lifecycle, actual Set-Cookie |
| Valves chạy nhưng metrics không thấy | Chưa bật instrumentation/MBeans hoặc custom metric hook rỗng | Micrometer/JMX config, metric registry |
| Active session metric khác số user | Anonymous/multi-device/expired sessions | Định nghĩa metric và auth/user mapping |
| Redis session timeout tăng | Network/pool/store saturation | Redis client timeout, connection pool, health, TTL |
| OOM khi nhiều sessions | Object graph/session cache quá lớn | Heap/GC/session counts, retained objects |

### 26.1. Khi Spring Boot tạo không đúng server

Nếu dự án dùng Spring WebFlux/Netty hoặc đã exclude Tomcat starter, bean `WebServerFactoryCustomizer<TomcatServletWebServerFactory>` có thể không chạy hay không ảnh hưởng server thực tế. Kiểm tra dependency graph và startup logs để biết **embedded server thật** trước khi debug thuộc tính `server.tomcat.*`.

### 26.2. Khi Controller dùng một session nhưng custom Valve thấy khác

Một Tomcat Valve chạy trước Servlet filters có thể chưa thấy request attributes được application set hoặc không thể tương tác với framework-specific session wrappers như bạn kỳ vọng. Nếu Spring Session thay lớp HttpSession ở filter, **đọc/trực tiếp thao tác Tomcat Manager session trong Valve không chắc tương đương session được Controller nhìn thấy**. Đối với app-level session semantics, dùng Servlet Filter/interceptor ở đúng vị trí hoặc API Spring Session, không phụ thuộc vào container internal request details.

### 26.3. Khi thứ tự customizers bị khó đoán

Nhiều bean cùng tùy chỉnh Connector/Context có thể chạy ở những thứ tự khác nhau theo `@Order`/`Ordered` hoặc framework setup. Đừng trộn ba cơ chế cấu hình cùng một giá trị rồi kỳ vọng nó ổn định qua upgrade. Giải pháp bền vững: chọn **một owner** của mỗi setting và có integration test xác minh hiệu lực.

## 27. Ca tình huống: thêm health port nhưng vô tình mở toàn ứng dụng

Một đội có:

~~~text
Public ingress HTTPS -> Tomcat 8080 -> /orders/**
Internal monitoring network -> Tomcat 9091
~~~

Họ thêm Connector 9091 và nghĩ đây là “port dành riêng cho health”. Kết quả:

- `GET /orders/actuator/health` trả health.
- `GET /orders/api/orders` **cũng được Tomcat phục vụ qua 9091**.
- Ingress WAF/authentication chỉ áp ở đường 8080, không bảo vệ 9091.

**Lỗi kiến trúc:** Connector bổ sung chỉ thêm cổng vào cùng Engine/Context, không tạo access-control boundary cho paths.

### 27.1. Phân tích nguyên nhân

~~~mermaid
flowchart LR
    IN[Public Ingress with auth/WAF] --> A[Connector 8080]
    MON[Internal network] --> B[Connector 9091]
    A --> CTX[Same Spring Boot Context]
    B --> CTX
    CTX --> API[All mapped application endpoints]
~~~

Tách listeners mà không tách security context có thể tạo đường bypass. Nếu network policy của port 9091 không chặt, attacker không cần đi qua ingress authentication layer. Tùy ứng dụng, Spring Security vẫn có thể bảo vệ routes ở layer bên trong; nhưng không được dựa vào điều này nếu chỉ có ingress auth.

### 27.2. Hướng thiết kế tốt hơn

1. Nếu chỉ cần readiness/liveness: dùng framework/platform health probes và exposure tối thiểu, không tự tạo listener mới nếu không cần.
2. Nếu management port riêng: cân nhắc `management.server.port`, bảo vệ network + Spring Security cho management application context.
3. Nếu phải có additional Connector: giới hạn bind/network, kiểm tra từng URL, review WAF/auth policy và tránh assumption “chỉ có health”.
4. Test từ public, internal và bypass ingress paths theo phạm vi được phép.

### 27.3. Phép kiểm thử chứng minh lỗi

Trong lab, chạy:

~~~bash
curl -i http://127.0.0.1:8080/orders/lab/session/inspect
curl -i http://127.0.0.1:9091/orders/lab/session/inspect
~~~

Nếu cả hai đều map tới Controller lab, đó là bằng chứng **cùng Context**. Không tiếp tục chuyển port 9091 ra Internet rồi hy vọng route mapping tự giới hạn.

## 28. Ca tình huống: session biến mất khi scale từ một lên ba replicas

Một ứng dụng Spring Boot MVC trước đây chạy một Tomcat JVM. Sau khi scale thành ba replicas, user đôi khi phải đăng nhập lại, giỏ hàng “biến mất” và session cookie name vẫn không đổi.

### 28.1. Những giả thuyết

| Giả thuyết | Phép kiểm tra |
|---|---|
| Sessions đang local từng JVM | So request A→B và `activeSessions` từng node |
| Load balancer không sticky hoặc đã bỏ stickiness | Routing trace/sticky cookie policy |
| Spring Session/Redis chưa được bật | Runtime beans/repository/storage metrics |
| Redis còn nhưng TTL quá ngắn | Key TTL, session repository timings |
| Cookie Path/Domain/SameSite sai | Browser dev tools và public route |
| Cookie Secure bị thiếu sau proxy | `Set-Cookie` qua HTTPS ingress và trust settings |
| Rolling deploy serializer incompatibility | App versions/schema/session errors |
| App tạo session mới trên mỗi request | Session creation path, filter/controller code |
| Authentication session fixation/rotation sai | Spring Security event and config |

### 28.2. Không dùng “tăng timeout” làm giải pháp chung

Nếu session bị phân tán giữa nhiều local Managers, kéo `server.servlet.session.timeout` từ 30 phút lên 4 giờ **không làm B nhìn thấy session của A**. Nếu cookie không gửi do wrong Path, tăng timeout cũng vô ích.

### 28.3. Sửa theo root cause

Nếu requirement cần session survive replica failure, chọn shared repository/HA phù hợp và test TTL, consistency, serialized schema, Redis outage. Nếu chỉ cần scale đơn giản với state dễ tái tạo, sticky sessions có thể đủ khi chấp nhận mất phiên lúc node chết. Ghi tradeoff rõ trong SLO và UX.

## 29. Ca tình huống: cùng một client IP bị ghi khác nhau

Trong staging, logs ở ingress báo client network là `203.0.113.20` (địa chỉ tài liệu ví dụ), nhưng Spring Boot/Tomcat access log ghi `10.0.0.10` — IP của ingress. Một developer thêm `RemoteIpValve` trong code dù `server.forward-headers-strategy=native` đã bật.

Sau đó một số redirects sai scheme và remote address trở nên khó giải thích.

### 29.1. Cách điều tra

1. Xác định request đi qua những trusted proxies nào.
2. Xác nhận ingress có xóa/ghi đè `X-Forwarded-*`/`Forwarded` từ Internet không.
3. Xem Boot native strategy đã tạo Tomcat `RemoteIpValve` hay chưa.
4. Xem có một Valve thủ công khác hoặc `ForwardedHeaderFilter` do framework tạo không.
5. Kiểm tra trust list/regex với **IP của hop trực tiếp** tới Tomcat.
6. Gửi request thật qua ingress và request lab qua direct listener để so behavior.

### 29.2. Sửa đúng

Chọn một cơ chế trusted forwarded-header handling, bỏ bộ xử lý trùng lặp, cấu hình trust policy đúng topology. Nếu direct Connector public, khóa đường bypass trước khi tin forwarded headers. Test absolute redirects, Secure cookie và audit logging sau sửa.

Không dùng `setInternalProxies(".*")` tùy tiện để “cho mọi IP hợp lệ”: như thế có thể tin attacker-supplied forwarded headers nếu Connector reachable từ mạng không tin cậy.

## 30. Chuyển từ cấu hình Tomcat standalone sang Spring Boot

Một `server.xml` cũ có thể chứa:

~~~xml
<Service name="Catalina">
    <Connector port="8080" maxThreads="200" />
    <Engine name="Catalina" defaultHost="localhost">
        <Valve className="org.apache.catalina.valves.RemoteIpValve"
               remoteIpHeader="x-forwarded-for"
               protocolHeader="x-forwarded-proto" />
        <Host name="localhost" appBase="webapps">
            <Valve className="org.apache.catalina.valves.AccessLogValve"
                   pattern="%t %m %s %D" />
        </Host>
    </Engine>
</Service>
~~~

Và một Context descriptor cũ:

~~~xml
<Context>
    <Manager className="org.apache.catalina.session.StandardManager"
             maxActiveSessions="-1" />
</Context>
~~~

Đây là cấu hình minh họa, không phải fragment hoàn chỉnh bảo đảm mọi setting an toàn; không đặt `maxActiveSessions=-1` như khuyến nghị cho production. Với Spring Boot embedded, lập bảng quyết định:

| Khả năng cũ | Lớp sở hữu mới | Cách tiếp cận |
|---|---|---|
| Cổng HTTP chính | Embedded web server | `server.port` |
| HTTP phụ | Additional Connector | `addAdditionalTomcatConnectors` + network policy |
| Worker threads | Connector/Executor | `server.tomcat.threads.max` hoặc supported customizer |
| Reverse proxy IP/scheme | Trusted network boundary + Tomcat/Framework | `server.forward-headers-strategy` hoặc một RemoteIpValve |
| Access log | Tomcat Valve | `server.tomcat.accesslog.*` hoặc một Valve programmatic |
| Session timeout | Servlet context | `server.servlet.session.timeout` |
| Cookie name/Secure/HttpOnly/SameSite | Servlet/session config | `server.servlet.session.cookie.*` |
| Session persistence | Context Manager or Spring Session | Local persistence có giới hạn hoặc external repository |
| Dynamic WAR deployment | CI/CD/process orchestrator | Artifact/image rollout thay vì tự bật Manager |
| TLS public | Ingress hoặc embedded Connector | Một chủ sở hữu certificate rõ ràng |

### 30.1. Đừng copy XML nguyên xi sang Java

Embedded Tomcat không tự đọc `conf/server.xml` của bản cài cũ. Việc viết code tái tạo mọi Engine/Host/Realm/Valve mà không xem còn cần hay không làm tăng coupling và rủi ro nâng cấp. Bỏ các thành phần không còn cần; ưu tiên framework properties và thiết kế security/HA hợp lý.

### 30.2. Đừng trộn external WAR và embedded Java execution

Nếu cùng một Spring Boot project được build thành executable WAR **và** deploy vào Tomcat external:

- Khi `java -jar app.war`, embedded factory/customizers có thể chạy.
- Khi WAR được deploy vào external Tomcat, server/Connectors đã có trước; **không kỳ vọng `server.port` hoặc addAdditionalTomcatConnectors sửa server.xml ngoài**.
- Servlet session policy/configuration thuộc ứng dụng có thể vẫn được áp trong một số contexts, nhưng cần test thứ tự container/application configuration và tránh va chạm external `context.xml`/Manager settings.

Ghi rõ deployment mode trong documentation và integration tests; không dùng một kết quả từ executable mode để xác nhận external mode.

## 31. Quy trình xác minh cấu hình sau startup

Không đủ để đọc `application.yml` rồi báo “đã cấu hình”. Cần kiểm tra **bốn lớp**:

~~~mermaid
flowchart LR
    SRC[Properties and Java code] --> APP[Spring Boot binding/customizers]
    APP --> JVM[Effective Tomcat/JVM components]
    JVM --> NET[Listening sockets and HTTP behavior]
    NET --> OBS[Metrics, logs and session validation]
~~~

### 31.1. Bước 1 — xác định process và artifact

Tại đúng host/container được phép, xác định:

~~~bash
# Linux lab: JVM processes nếu có JDK tools
jcmd -l

# Cổng listener thực tế
ss -ltn
~~~

Không suy một Tomcat version từ bản cài `/opt/apache-tomcat` khi ứng dụng đang dùng executable JAR chứa `tomcat-embed-core` riêng. Dùng build dependency tree/SBOM và startup logs an toàn để biết version thực tế.

### 31.2. Bước 2 — kiểm tra các HTTP listeners

~~~bash
curl --silent --show-error --include \
  http://127.0.0.1:8080/orders/lab/session/inspect

curl --silent --show-error --include \
  http://127.0.0.1:9091/orders/lab/session/inspect
~~~

Chỉ test trong lab nơi đã đăng ký SessionLabController. HTTP `404` có thể là sai path/route, còn `connection refused` phản ánh listener/network khác — phải phân biệt.

### 31.3. Bước 3 — xác minh Config binding và customizers

- Kiểm tra tên property theo Boot configuration metadata đúng version.
- Xác nhận bean `WebServerFactoryCustomizer` nằm trong component scan.
- Nếu có `@ConditionalOnProperty`, xem condition thực sự matched chưa.
- Đọc startup logs và actuator config report **trong phạm vi được phép**.
- Kiểm tra port, threads, valves và session behavior bằng test thực, không in credentials/keystores.

Không expose `/actuator/env` công khai hoặc xuất tất cả configuration values để “debug”. Các endpoints ấy có thể chứa thông tin nhạy cảm.

### 31.4. Bước 4 — kiểm tra lỗi/timeout

Trong staging, gửi request 200/404/500 giả và xem:

- Access log có entry, status/duration đúng không?
- Có một hay hai entries?
- Query/header canaries có bị ghi không?
- Context/Engine Valve có xử lý các nhóm request theo thiết kế không?
- Có lỗi trước Servlet mà Valve không quan sát được không?
- Với async request, custom duration Valve có đo toàn bộ request không?

Nếu cần correlation, dùng request ID do server sinh và được kiểm soát định dạng, không log full URL hoặc session ID.

### 31.5. Bước 5 — xác minh session bằng browser thật

Cookie `Secure`/`SameSite` behavior tùy browser và cross-site context; không chỉ dựa vào curl. Kiểm tra flow login/logout/refresh, redirects, iframe/SSO nếu có, Path/Domain và behavior khi một node bị rolling restart. Test cùng một browser session từ cả public ingress lẫn các routes liên quan.

### 31.6. Bước 6 — kiểm tra performance và capacity

Một customizer chỉnh `maxThreads`/`maxConnections` có thể làm tình trạng saturation thay đổi. Đo cùng request workload:

- CPU quota/throttling và GC pause.
- Connector busy threads, connection count, queue/rejections.
- JDBC/Redis connection pool pressure.
- Session count/size/TTL.
- p95/p99 latency và error rate.

Không coi tăng thread pool là thành công chỉ vì CPU rảnh: các threads có thể chờ Redis/DB và tail latency xấu hơn.

## 32. Runbook production khi thay Connector, Valve hoặc session policy

### 32.1. Trước khi thay đổi

1. Xác định môi trường và component owner: embedded Tomcat, ingress, Spring Security, Spring Session hay Redis.
2. Chụp baseline: active listeners, JVM/Tomcat versions, session creation/expiry, p99 latency và errors.
3. Ghi rõ mục tiêu thay đổi và **điều gì không được thay đổi** (ví dụ không mở thêm application routes ra Internet).
4. Kiểm tra code/property sources để tránh duplicate Valves hoặc hai session Managers.
5. Phân tích hậu quả với existing sessions, cookies, load balancer, clients và firewall rules.
6. Chuẩn bị integration tests, canary rollout và rollback.

### 32.2. Khi thêm Connector

- Bind đúng interface/port; không phải mọi `0.0.0.0` listener đều phù hợp.
- Kiểm soát firewall/NetworkPolicy/Service/Ingress để không bypass auth/WAF.
- Nếu HTTPS, test certificate, trust chain, SNI, protocol/ALPN.
- Test primary và secondary ports ở cả traffic bình thường, lỗi 4xx/5xx và graceful shutdown.
- Quan sát CPU/threads/connections khi traffic từ hai ports đến cùng Context.

### 32.3. Khi thêm Valve

- Xác định Engine/Host/Context scope.
- Đảm bảo Valve thread-safe, không chặn request bằng I/O dài.
- Kiểm tra next Valve được gọi và lỗi được truyền đúng.
- Không viết headers/body/token ra logs.
- Kiểm tra duplicate access logs, RemoteIpValve và forwarded-header filters.
- Test request bị từ chối trước Context, async/error dispatch và HTTP/2 nếu liên quan.

### 32.4. Khi đổi session

- Kiểm tra hiện tại local hay shared store.
- Tính ảnh hưởng của cookie name/path/domain: user có thể bị logout khi đổi, và session cũ có thể để lại cookie.
- Tính ảnh hưởng của timeout với user activity, absolute auth lifetime và long-running flows.
- Với Redis, đánh giá credentials/TLS, connection pool, TTL, HA, disaster recovery và serializer.
- Test node failure/rolling deployment/session fixation protection.
- Theo dõi session store latency, heap usage, active sessions và authentication errors.

### 32.5. Trong canary

~~~mermaid
flowchart TD
    B[Baseline and tests pass] --> DEP[Deploy one canary instance]
    DEP --> READY[Readiness and listener/TLS checks]
    READY --> SMALL[Route controlled traffic]
    SMALL --> CHECK{Latency, errors, security, session OK?}
    CHECK -->|Yes| WIDEN[Expand rollout gradually]
    CHECK -->|No| ROLLBACK[Drain and restore previous version/config]
    WIDEN --> FINAL[Verify whole fleet and document]
~~~

Đừng chỉ kiểm tra canary HTTP 200 rồi cho 100% traffic. Một thay đổi cookie/forwarded-header có thể gây lỗi chỉ trong login/cross-site flows; một additional Connector có thể tạo bypass route chỉ khi mạng thật có đường đến port phụ.

### 32.6. Nếu phải rollback

Rollback code/properties không tự khôi phục sessions bị invalidate hoặc schema của Redis session data đã đổi. Khi migration session store, cần có chiến lược compatibility, session drain/expiry, hoặc chủ động chấp nhận re-login với truyền thông phù hợp.

Với secondary Connector, rollback phải đồng thời xem **Service/Ingress/NetworkPolicy/Firewall** để không để một port cũ exposed khi app đã đổi. Với TLS, credential/certificate rotation có lifecycle riêng.

### 32.7. Postmortem

Ghi lại:

~~~text
Change: Add additional Connector 9091
Expected: Internal check endpoint available
Observed: All application endpoints also exposed on 9091
Root cause: Same Tomcat Context shared by both Connectors
Mitigation: Close network access to 9091 and remove listener
Preventive control: Integration test and network security review
~~~

Đây là tình huống **giả lập**. Với incident thật, thêm timeline, source evidence, affected users, credentials/log handling và kế hoạch sửa bền vững.

## 33. Các anti-pattern cần tránh

**Anti-pattern 1 — thêm Connector rồi mặc định nó chỉ phục vụ một URL.**  
Additional Connector thuộc cùng server và có thể truy cập cùng Context/routes. Dùng network controls và management context đúng cấu trúc.

**Anti-pattern 2 — dùng `setScheme("https")` để “bật TLS”.**  
Đặt scheme không tự tạo SSLHostConfig/certificate/handshake. Phải cấu hình HTTPS thật và test.

**Anti-pattern 3 — copy `server.xml` hoặc `context.xml` của bản Tomcat ngoài cạnh JAR.**  
Spring Boot embedded không tự đọc toàn bộ file ấy; áp qua properties/API.

**Anti-pattern 4 — đăng ký cùng một AccessLogValve hai lần.**  
Khi có `server.tomcat.accesslog.enabled=true` cùng một customizer thêm Valve, có thể ghi trùng entries và tăng overhead/leakage risk.

**Anti-pattern 5 — bật `server.forward-headers-strategy=native` rồi lại thêm RemoteIpValve không kiểm tra.**  
Double processing/trust mismatch có thể làm sai scheme/IP/redirect/security.

**Anti-pattern 6 — tin mọi `X-Forwarded-For`.**  
Header từ client không phải danh tính thật; chỉ tin trusted proxy sau khi ingress strip/overwrite.

**Anti-pattern 7 — dùng Valve thay Spring Security filter chain.**  
Tomcat Valve không tự tích hợp chính xác session authentication, CSRF, MVC routes và method-level authorization.

**Anti-pattern 8 — log `Cookie` hoặc `Set-Cookie` để điều tra session.**  
Session ID là credential nhạy cảm; dùng request ID và trạng thái an toàn thay thế.

**Anti-pattern 9 — thay session timeout trong Controller sau khi user gặp lỗi.**  
Timeout trong `ServletContext` chỉ đặt trong initialization; per-session `setMaxInactiveInterval` ảnh hưởng toàn bộ session, không chỉ một endpoint.

**Anti-pattern 10 — coi `session.persistent=true` là chia sẻ phiên giữa replicas.**  
Local persistence có thể chỉ tồn tại ở một node/volume, không tự tạo HA.

**Anti-pattern 11 — lưu một Object graph lớn trong HttpSession.**  
Làm tăng live heap, GC, network serialization và Redis memory khi dùng shared store.

**Anti-pattern 12 — SessionCookieConfig.setSecure(false) vì proxy dùng HTTP backend.**  
Public HTTPS browser vẫn cần `Secure`. Hãy xác nhận trust/forwarding và cookie semantics thay vì bỏ bảo vệ.

**Anti-pattern 13 — SameSite=None nhưng không có Secure hoặc CSRF defense.**  
Nhiều browsers yêu cầu Secure cho None; nó còn cho phép cross-site sending theo policy.

**Anti-pattern 14 — đặt session ID vào URL khi browser tắt cookie.**  
URL rewriting có thể lộ qua history/Referer/access logs và analytics.

**Anti-pattern 15 — xem Tomcat Session Manager và Spring Session repository là cùng một store.**  
Hai layers có lifecycle/metrics khác nhau; đọc container Manager trực tiếp có thể không thấy state mà Spring Session filter quản lý.

**Anti-pattern 16 — tạo thêm TomcatServletWebServerFactory bean mà không biết effect.**  
Khai báo factory bean tùy chỉnh có thể thay auto-configured factory hoặc làm thiếu các default/auto-customizers nếu không được áp đúng. Ưu tiên `WebServerFactoryCustomizer` cho chỉnh sửa nhỏ.

**Anti-pattern 17 — tăng maxThreads để chữa Redis outage.**  
Số threads chờ sẽ tăng; cần store recovery, timeout/circuit breaking và bounded concurrency.

**Anti-pattern 18 — tin config file thay cho runtime test.**  
Một property sai tên vẫn có thể khiến app dùng default; xác minh listener, Servlet behavior, cookie và metrics.

## 34. Checklist production

### 34.1. Version và sở hữu cấu hình

- [ ] Xác định Spring Boot, embedded Tomcat, JDK/Jakarta Servlet versions thực sự có trong artifact.
- [ ] Biết ứng dụng dùng embedded Tomcat, không phải Netty/Jetty/Undertow hoặc external WAR deployment.
- [ ] Đối chiếu `server.tomcat.*` và `server.servlet.session.*` với configuration metadata của Boot version thật.
- [ ] Phân biệt property của Spring Boot với code tùy chỉnh Tomcat và config của ingress/load balancer.
- [ ] Không trông chờ `server.xml`/`context.xml` của một Tomcat standalone khác tự hiệu lực trong executable JAR.
- [ ] Mỗi cổng, Valve, session policy có một **source of truth** và owner rõ.
- [ ] Không có customizers đăng ký trùng hoặc thay đổi cùng setting không kiểm soát.

### 34.2. Connector và TLS

- [ ] Port chính và bổ sung được xác minh qua OS listener, HTTP request và metrics.
- [ ] Additional Connector được giới hạn bind address/network policy; không bypass ingress security.
- [ ] Có lý do vận hành rõ cho extra listener; không dùng nó để giả định chỉ mở management endpoints.
- [ ] TLS được terminate ở lớp có thẩm quyền, certificate/key không nằm trong source logs.
- [ ] Nếu dùng embedded HTTPS, SSLHostConfig/keystore/cipher/ALPN được kiểm tra bằng handshake thực.
- [ ] HTTP/2 được kiểm chứng negotiated protocol, không chỉ một `enabled` property.
- [ ] Timeouts của Connector, proxy, JDBC/Redis/HTTP client được phân biệt theo đúng tầng.
- [ ] Đo `maxThreads`/`maxConnections`/`acceptCount` với CPU/DB capacity, không tăng vô điều kiện.
- [ ] Có kế hoạch rolling restart, readiness và graceful drain cho Connector changes.

### 34.3. Valve và proxy headers

- [ ] Biết cấp Engine/Host/Context của từng Valve và thứ tự thực thi.
- [ ] Không duplicate AccessLogValve hoặc forwarded-header processing.
- [ ] `RemoteIpValve`/framework strategy dùng trusted proxy list đúng network topology.
- [ ] Ingress strip/overwrite headers do client tự gửi khi chúng không đáng tin.
- [ ] Test scheme, remote address, redirect URL và Secure cookie qua HTTPS ingress.
- [ ] Access log không chứa tokens, request query, Authorization, Cookie hoặc Set-Cookie.
- [ ] Custom Valve thread-safe và không giữ per-request state trong shared fields.
- [ ] Custom Valve không tự tạo bottleneck I/O; xử lý lỗi và `getNext()` đúng.
- [ ] Đối với app authn/authz, sử dụng Spring Security thay cho Valve tự chế.
- [ ] Hiểu giới hạn quan sát đối với lỗi trước Servlet/Context hoặc async completion.

### 34.4. Session và cookie

- [ ] `server.servlet.session.timeout` được đo actual và hiểu là inactivity timeout.
- [ ] Biết Servlet Context timeout dùng phút, `HttpSession.setMaxInactiveInterval` dùng giây.
- [ ] `Cookie` name, Domain, Path, HttpOnly, Secure và SameSite phù hợp public URLs.
- [ ] Flow login/logout/refresh/SSO được kiểm thử bằng browser, không chỉ curl.
- [ ] Session ID được rotate khi authentication theo security framework.
- [ ] Logout invalidate đúng state và credentials liên quan, không chỉ gửi cookie expired.
- [ ] URL rewriting không làm lộ session ID vào URL/access logs.
- [ ] Không đưa session ID/PII vào logs, traces, metrics labels.
- [ ] Hạn chế session object graph và tránh mutable data race/concurrent updates.
- [ ] Xác định local Tomcat Manager hay Spring Session; không nhầm hai layers.
- [ ] Có quyết định rõ về sticky routing, shared session store hoặc stateless design.
- [ ] Với Spring Session/Redis: TTL, TLS/auth, outage/failover, serialization compatibility được thử.
- [ ] Persistence local (nếu bật) có storage permissions và không bị hiểu nhầm là HA.
- [ ] Rolling deployments kiểm tra session continuity hoặc chủ động chấp nhận re-login.

### 34.5. Observability, testing và release

- [ ] Có request latency p95/p99, errors, connector/thread metrics và session/store metrics.
- [ ] Test startup khi port đã có process khác sử dụng, lỗi SSL và forwarded-header spoofing.
- [ ] Test primary/secondary connectors có cùng app routes và giới hạn exposure đúng.
- [ ] Test session create/inspect/expire/invalidate mà không ghi ID vào output.
- [ ] Test nhiều nodes, node shutdown, Redis outage và serializer upgrade.
- [ ] Test duplicate Valve/logging và absence of sensitive query/header values.
- [ ] Test Servlet filter registration/dispatcher/async behavior tương ứng.
- [ ] Có staging/canary rollout, baseline metrics, criteria dừng và rollback.
- [ ] Patch embedded Tomcat dependency theo support/CVE policy, không chỉ nâng standalone Tomcat ngoài.
- [ ] Production không expose lab session Controller, heapdump/env/manager endpoints hoặc extra listener trái phép.

## 35. Tóm tắt kiến trúc và những nguyên tắc quyết định

### 35.1. Chọn công cụ phù hợp

| Nhu cầu | Phương án ưu tiên | Chỉ chuyển sang API khi |
|---|---|---|
| Đổi HTTP port | `server.port` | Cần additional Connector hoặc special protocol |
| Chỉnh worker threads | `server.tomcat.threads.*` | Có shared/custom Executor đặc biệt |
| HTTPS listener chính | `server.ssl.*`/SSL Bundle | Cần cấu hình SSLHostConfig nhiều hosts/certs phức tạp |
| Forwarded headers | `server.forward-headers-strategy` + trusted ingress | Cần RemoteIpValve với trust policy cụ thể |
| Access logging | `server.tomcat.accesslog.*` | Cần context/engine placement hoặc custom attributes |
| Business request handling | Servlet Filter/Spring MVC/Spring Security | Thực sự cần container-level Valve behavior |
| Session timeout | `server.servlet.session.timeout` | Cần per-session `setMaxInactiveInterval` |
| Cookie Secure/HttpOnly/SameSite | `server.servlet.session.cookie.*` | Có requirement Tomcat-specific cookie processing |
| Session create/invalidate | Servlet/Spring Security lifecycle | Có integration đặc thù được review |
| Session HA | Spring Session/external store hoặc stateless design | Legacy Tomcat cluster requirement đã chứng minh |
| Management endpoints | Actuator với security | Cần Tomcat-specific management sâu |

### 35.2. Dòng chảy của một thay đổi cấu hình

~~~mermaid
flowchart TD
    REQ[Requirement: new listener / Valve / session policy] --> OWNER{Which layer owns the feature?}
    OWNER -->|Spring Boot property| P[Bind and validate property]
    OWNER -->|Tomcat internal| J[Supported Java customizer/API]
    OWNER -->|Application security| A[Filter / Spring Security]
    OWNER -->|Network/TLS platform| INF[Ingress / secrets / firewall]
    P --> V[Verify effective runtime]
    J --> V
    A --> V
    INF --> V
    V --> T[Staging: HTTP, cookies, sessions, security and load]
    T --> CAN[Canary rollout with rollback]
~~~

### 35.3. Ba kết luận cần nhớ

**Thứ nhất — Connector không phải webapp.** Thêm Connector 9091 vào embedded Tomcat có thể mở **cùng routes** qua một port mới. TLS, bind address, access policies và timeouts cần được kiểm tra từng Connector; không lấy extra listener làm ranh giới an ninh mặc định.

**Thứ hai — Valve không phải Filter.** Valve nằm trong Catalina pipeline (Engine, Host hoặc Context), còn Servlet Filter thuộc webapp/framework. Dùng `AccessLogValve`/`RemoteIpValve` khi đúng mục đích, tránh duplicate configuration và tin forwarded headers giả; giữ application authorization ở Spring Security.

**Thứ ba — session cookie không phải session store.** Cookie thường chứa session identifier; dữ liệu ở Tomcat Manager hoặc Spring Session repository. Các Connector trong một JVM có thể truy cập cùng Context/Manager, nhưng các JVM replicas không tự có chung sessions. Cookie flags, expiration, session fixation, shared storage và failover là những quyết định tách biệt cần kiểm thử.

Việc cấu hình chỉ hoàn thành khi **runtime đã chứng minh đúng hành vi** qua listener inspection, HTTP tests, cookie/TTL checks, JMX/metrics và security review. Chỉnh một property mà chưa quan sát được tác động không phải là xác nhận vận hành thành công.

## Tài liệu tham khảo

- [Apache Tomcat — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): Connector, thread/connection limits, TLS và timeouts.
- [Apache Tomcat — Valve Component](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): AccessLogValve, RemoteIpValve, Engine/Host/Context pipeline.
- [Apache Tomcat — Manager Component](https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html): StandardManager, persistence và session management.
- [Apache Tomcat — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context, session cookie, CookieProcessor và application resources.
- [Apache Tomcat — Executor Component](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): request worker threads và shared Executor.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): session APIs, tracking, listeners, session cookie config và filter lifecycle.
- [Spring Boot — Embedded Web Servers](https://docs.spring.io/spring-boot/reference/web/servlet.html#web.servlet.embedded-container): Tomcat customization, embedded servlet container configuration.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): `server.tomcat.*`, `server.servlet.session.*`, `server.ssl.*`.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): property sources, precedence và environment binding.
- [Spring Boot — Actuator](https://docs.spring.io/spring-boot/reference/actuator/index.html): management ports, health, metrics và endpoint exposure.
- [Spring Boot — Graceful Shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html): lifecycle/draining khi deploy process.
- [Spring Session — Reference](https://docs.spring.io/spring-session/reference/): HttpSession integration, Redis-backed sessions, expiration và repository behavior.
- [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session fixation, session creation, concurrent sessions, logout.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie security, session identifiers, renewal và expiration.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): không ghi session IDs, cookies, secrets vào logs.

Các mã, địa chỉ, port, timeout, regex proxy, credential placeholders và metrics trong bài là **ví dụ học tập**, không phải cấu hình đã được kiểm chứng trên hạ tầng cụ thể. Trước khi áp dụng, đối chiếu **Spring Boot/Tomcat/JDK/Servlet versions, ingress topology, TLS policy, security configuration và session store đang sử dụng**. Bài học không thực hiện học thuật Content QA/refactor sau khi viết; bước rà soát chuyên môn độc lập sẽ thực hiện theo quy trình tạo nội dung của module.
