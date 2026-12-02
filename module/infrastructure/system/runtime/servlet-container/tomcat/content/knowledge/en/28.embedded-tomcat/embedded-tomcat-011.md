# Kiểm thử tích hợp với Tomcat nhúng

Một Servlet vượt qua unit test chưa chắc chạy đúng khi được triển khai: URL mapping có thể sai, Filter không được gọi theo thứ tự dự kiến, cookie HttpSession có thể bị thiếu Path, multipart upload có thể gặp giới hạn của Connector, hoặc lỗi classloader chỉ xuất hiện khi Tomcat thực sự khởi tạo Context. **Kiểm thử tích hợp với Tomcat nhúng** giải quyết khoảng trống giữa việc gọi trực tiếp một Java method và chạy ứng dụng qua một Servlet container thật.

Trong cách tiếp cận này, tiến trình kiểm thử khởi tạo Apache Tomcat bằng Java API hoặc framework tích hợp, mở HTTP Connector trên một cổng do hệ điều hành chọn, triển khai Servlet/Filter hoặc web application, gửi HTTP request thật, kiểm tra response và trạng thái phía server, rồi dừng/giải phóng Tomcat sau mỗi ca hoặc nhóm ca test. Mục tiêu là **kiểm thử hành vi đi qua Tomcat/Servlet lifecycle và HTTP boundary**, chứ không phải thay thế toàn bộ kiểm thử hệ thống production với reverse proxy, nhiều nodes, TLS termination và database thật.

Bài thuộc chương **Tomcat nhúng** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, theo định hướng học kiến trúc và vận hành Tomcat cho ứng dụng web Java: Connector, vòng đời Servlet, classloader, triển khai WAR, session/JNDI, TLS, logging, giám sát, hiệu năng và troubleshooting. Nội dung minh họa Tomcat 10.1 với Jakarta Servlet 6.0 và Java 17; Tomcat 10.1 yêu cầu tối thiểu Java 11. Khi chạy Tomcat 9 phải dùng javax.servlet.*, còn Tomcat 10.1 dùng jakarta.servlet.*. Các phiên bản dependency trong ví dụ phải được thống nhất, không trộn API javax với jakarta.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

- Chỉ ra sự khác biệt giữa unit test, mock web environment, embedded-container integration test và triển khai thật trên một Tomcat riêng.
- Dựng Tomcat 10.1 trong JUnit Jupiter bằng Tomcat API, đăng ký Servlet, chọn random HTTP port, gọi request qua Java HttpClient và teardown an toàn.
- Phân biệt addContext và addWebapp; biết khi nào cần đọc web.xml, annotation, web fragments, listeners, JSP, WebSocket hoặc WAR thật.
- Kiểm thử Servlet mapping, HTTP status/headers/body, filter chain, encoding, session cookie, redirect, async và multipart theo contract.
- Cấu hình các dependency ngoài Tomcat như JDBC, JNDI, datasource và hệ thống authentication bằng chiến lược phù hợp.
- Thiết kế test isolation, giới hạn thời gian, bảo vệ secrets, tránh port collision và resource leaks trên CI.
- Nhận diện những vấn đề embedded test **không** tự chứng minh: cấu hình proxy, production TLS, classloader khác nhau, platform/container limits và clustering.

### 1.1. Nguyên tắc trung tâm

**Đầu vào là request HTTP thật, đầu ra là hành vi có thể quan sát.** Test nên kiểm tra URI, method, status, content type, headers, cookie, body và side effects ở boundary thích hợp. Không nên chỉ kiểm tra servlet.doGet(...) đã được gọi bằng một mock request rồi đặt tên test là “Tomcat integration”.

## 2. Các lớp kiểm thử và mức độ trung thực

| Loại test | Chạy HTTP socket thật? | Chạy Tomcat thật? | Phát hiện tốt | Không phát hiện đầy đủ |
|---|---|---|---|---|
| Unit test Servlet/service | Không, thường dùng mocks | Không | Thuật toán, validation, branch logic | Connector, Context, mapping, filters thật |
| MockMvc / mock web environment | Không cần HTTP socket | Thường không | Spring MVC controller/filter logic trong mock chain | HTTP protocol và Tomcat Connector semantics |
| Embedded Tomcat với addContext | Có | Có | Servlet, mapping được tạo bằng code, HTTP request/response, lifecycle cơ bản | Toàn bộ WAR discovery, default web.xml, deployment descriptor |
| Embedded Tomcat với addWebapp | Có | Có | WAR/exploded app, web.xml, fragments, ServletContainerInitializer | Các khác biệt do packaging/service manager/proxy thật |
| Spring Boot RANDOM_PORT | Có | Có nếu ứng dụng chọn embedded Tomcat | Full application context, filter chain, HTTP behavior | Không tự chứng minh external Tomcat deploy đúng |
| Tomcat riêng trong container/VM | Có | Có, gần production hơn | server.xml, WAR, service setup, môi trường | Có thể vẫn thiếu LB, TLS, scale, traffic thực |
| End-to-end qua ingress/LB | Có | Có nếu backend là Tomcat | Proxy headers, TLS, routing, business flows | Không thay thế test unit xác định lỗi nhỏ |

Không có một tầng “tốt nhất” cho mọi bài toán. Unit tests cần nhanh và cô lập, embedded integration tests cần đủ chân thực với Servlet container, còn contract/E2E tests xác thực môi trường triển khai. Một bộ test hợp lý dùng **nhiều lớp bổ sung nhau** thay vì cố biến mọi test thành một full-stack test đắt đỏ.

### 2.1. Khi nào nên dùng Tomcat nhúng?

- Kiểm tra URL mappings, Filter order, ServletContextListener hoặc servlet initialization.
- Xác minh behavior thực của session, cookie, redirect, async, streaming và multipart.
- Kiểm tra một thư viện Servlet/Jakarta Filter độc lập, không phụ thuộc Spring Boot.
- Tái hiện lỗi liên quan Context configuration hoặc Tomcat Connector khi unit test không thấy.
- Viết integration tests dùng Java HTTP client để kiểm tra contract status/headers/body.
- Kiểm thử behavior của một WAR dưới cùng Tomcat major/minor với production, ở mức phù hợp.

Nếu mục tiêu chỉ là kiểm tra phép cộng, mapping DTO hoặc một service không dùng Servlet API, Tomcat nhúng là overhead không cần thiết.

### 2.2. Ranh giới không được đánh đồng

Embedded Tomcat có cùng container implementation, nhưng khác cấu hình có thể làm behavior khác production: XML files, CATALINA_BASE, connectors, valves, SSLHostConfig, shared libraries, JNDI, WAR classloading, reverse proxy, thread pools và OS limits. Đặc biệt, chạy Tomcat bên trong cùng JVM của test có thể bị shared static state, classpath và global system properties của test ảnh hưởng.

## 3. Hai cách dựng Context: addContext và addWebapp

Tomcat 10.1 cung cấp org.apache.catalina.startup.Tomcat để nhúng container. Tài liệu API phân biệt rõ hai kiểu triển khai:

### 3.1. addContext cho test nhỏ, đăng ký bằng code

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir(tempBase.toString());
tomcat.setPort(0);
Context context = tomcat.addContext("", webRoot.toString());
Tomcat.addServlet(context, "ping", new PingServlet());
context.addServletMappingDecoded("/ping", "ping");
~~~

addContext tạo một Context ở chế độ programmatic. **Không tự áp default web.xml theo cùng cách như addWebapp.** Test này rất phù hợp để kiểm tra một Servlet đã đăng ký rõ; không dùng kết quả đó để khẳng định các @WebServlet annotations, ServletContainerInitializer, web fragments và descriptor của WAR thật hoạt động đúng.

### 3.2. addWebapp cho web application thực

~~~java
Context context = tomcat.addWebapp(
        "/inventory", explodedWebapp.toAbsolutePath().toString());
~~~

addWebapp tương đương đưa webapp vào Host theo Tomcat embedded API, xử lý web.xml, web fragments và ServletContainerInitializer theo cấu hình. docBase phải là đường dẫn tuyệt đối hợp lệ, tồn tại và trỏ vào artifact/webapp cần triển khai. Nếu test một WAR, có thể dùng addWebapp với WAR hoặc đường exploded phù hợp Tomcat version; kiểm tra file thực sự tồn tại.

### 3.3. Bảng chọn nhanh

| Cần kiểm tra | addContext | addWebapp |
|---|---|---|
| Servlet tự đăng ký bằng code | Phù hợp | Có thể dùng, nhưng không cần |
| Đúng annotation @WebServlet / @WebFilter | Chưa đủ nếu không bật cơ chế tương ứng | Phù hợp hơn |
| WEB-INF/web.xml | Không phải mục tiêu chính | Phù hợp |
| web fragments/ServletContainerInitializer | Không tự đảm bảo toàn bộ deployment discovery | Phù hợp |
| JSP/JSTL | Cần thêm Jasper/defaults | Phù hợp với engine/dependencies tương ứng |
| Session với một Servlet nhỏ | Phù hợp | Phù hợp |
| Kiểm tra WAR artifact sẽ phát hành | Không đại diện đầy đủ | Phù hợp hơn |
| Test unit-like cực nhanh | Đơn giản | Tốn startup/classpath work hơn |

**Quy tắc:** chọn mức triển khai tối thiểu nhưng phải thật đối với thành phần đang được kiểm tra. Đừng viết test với addContext rồi tuyên bố XML filter mappings của WAR production đã được chứng minh.

## 4. Phiên bản và dependency

### 4.1. Tomcat và Servlet namespace

| Tomcat | Servlet API tiêu biểu | Namespace ứng dụng | Java tối thiểu |
|---|---|---|---|
| 9.x | Servlet 4.0 | javax.servlet.* | Java 8 (theo bản hỗ trợ) |
| 10.1.x | Jakarta Servlet 6.0 | jakarta.servlet.* | Java 11 |
| 11.x | Jakarta Servlet 6.1 | jakarta.servlet.* | Java 17 |

Không trộn tomcat-embed-core 10.1 với dependency servlet-api 4.x trong cùng test classpath. Một lỗi ClassNotFoundException/NoSuchMethodError xuất hiện khi startup có thể đến từ version mismatch, không phải từ Servlet code.

### 4.2. Maven dependencies cho ví dụ độc lập

Ví dụ phần properties và dependencies đặt bên trong POM hoàn chỉnh:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>

<dependencies>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-core</artifactId>
        <version>10.1.62</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.12.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Đoạn trên dành cho test không dùng Tomcat APIs ở mã production. Nếu mã chính chứa Servlet/Filter classes, dự án còn cần compile dependency Jakarta Servlet API theo cơ chế provided hoặc container-managed phù hợp. Trong ứng dụng nhúng Tomcat ở runtime, tomcat-embed-core không nên chỉ có scope test.

Chọn phiên bản Tomcat/JUnit theo BOM hoặc dependency management của dự án và cập nhật bản vá bảo mật; không dùng hai version Tomcat khác nhau trong cùng runtime classpath. Phiên bản minh họa không phải cam kết là mới nhất ở mọi thời điểm.

### 4.3. Module bổ sung có điều kiện

| Tính năng cần test | Phần thường cần |
|---|---|
| Servlet/Jakarta HTTP cơ bản | tomcat-embed-core |
| JSP/Jasper | tomcat-embed-jasper và JSP dependencies tương ứng |
| Jakarta WebSocket | tomcat-embed-websocket và client API/library phù hợp |
| Spring Boot Servlet web | Spring Boot starter web + embedded container được chọn |
| Database thực cho integration test | JDBC driver, DataSource, test DB/Testcontainers |
| Jackson/JSON | Serializer/deserializer của ứng dụng, không chỉ Tomcat |

Không đưa tất cả module vào test khi không cần. Cần lưu ý Tomcat embedded core không mặc nhiên có đầy đủ tài nguyên như Tomcat distribution với Manager/Host Manager, webapps mặc định và cấu hình server.xml đi kèm.

## 5. Bài thực hành chính: JUnit khởi động Tomcat và gửi HTTP thật

Đây là ví dụ độc lập để làm rõ những điểm quan trọng nhất: mỗi test có base directory riêng; Connector chọn port=0; Servlet được gắn vào root Context; request đi qua socket; timeout hữu hạn; Tomcat được stop/destroy sau test. Trong dự án thực, dependency/version, classpath và logging implementation phải phù hợp cấu trúc build.

### 5.1. Lớp kiểm thử hoàn chỉnh

~~~java
package com.example.inventory;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.startup.Tomcat;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class EmbeddedTomcatIT {
    @TempDir
    Path testDir;

    private Tomcat tomcat;
    private URI baseUri;

    @BeforeEach
    void startTomcat() throws Exception {
        Path base = Files.createDirectories(testDir.resolve("tomcat-base"));
        Path docBase = Files.createDirectories(testDir.resolve("webroot"));

        tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());
        tomcat.setPort(0);

        Connector connector = tomcat.getConnector();
        connector.setProperty("address", "127.0.0.1");

        Context context = tomcat.addContext("", docBase.toString());
        Tomcat.addServlet(context, "pingServlet", new HttpServlet() {
            @Override
            protected void doGet(
                    HttpServletRequest request,
                    HttpServletResponse response) throws IOException {
                response.setContentType("text/plain;charset=UTF-8");
                response.getWriter().write("pong");
            }
        });
        context.addServletMappingDecoded("/ping", "pingServlet");

        tomcat.start();
        int actualPort = connector.getLocalPort();
        assertTrue(actualPort > 0, "Connector chưa bind thành công");
        baseUri = URI.create("http://127.0.0.1:" + actualPort);
    }

    @AfterEach
    void stopTomcat() throws Exception {
        if (tomcat != null) {
            try {
                tomcat.stop();
            } finally {
                tomcat.destroy();
            }
        }
    }

    @Test
    void requestGoesThroughRealHttpConnector() throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .build();
        HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/ping"))
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        assertEquals(200, response.statusCode());
        assertEquals("pong", response.body());
        assertTrue(response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .startsWith("text/plain"));
    }
}
~~~

### 5.2. Vì sao mỗi chi tiết ở trên quan trọng?

| Dòng/ý tưởng | Mục đích |
|---|---|
| @TempDir | Cấp thư mục riêng cho test, tránh dùng chung work/logs |
| setBaseDir(...) | Không ghi state Tomcat vào thư mục dự án hoặc user.dir ngoài ý muốn |
| setPort(0) | OS chọn cổng còn trống, giảm xung đột giữa tests/CI jobs |
| getConnector() trước start() | Tạo Connector mặc định; setPort đơn lẻ không nhất thiết tạo nó |
| setProperty("address", "127.0.0.1") | Hạn chế listener vào loopback cho test nội bộ |
| addContext("", ...) | Root context programmatic, không cần WAR |
| addServlet và addServletMappingDecoded | Mapping có chủ đích, không phụ thuộc annotation scanning |
| connector.getLocalPort() sau start | Lấy cổng thực khi port=0, không dùng giá trị cấu hình 0 |
| HttpClient.send(...) | Đi qua HTTP stack thay vì gọi trực tiếp Servlet.doGet |
| request timeout | Test không treo vô hạn khi server lỗi |
| stop(), destroy() | Giải phóng Connector, thread pools và container lifecycle |

Thứ tự khởi tạo đặc biệt quan trọng: **setBaseDir nên thực hiện đầu tiên** khi tạo Tomcat, theo tài liệu API; Connector cần được tạo và tùy chỉnh trước startup. Sau khi Tomcat đã start, việc đổi những giá trị đó không đồng nghĩa Connector đang chạy sẽ được tái cấu hình đúng.

### 5.3. Phạm vi của test

Test trên chứng minh được rằng Tomcat nhận một request GET qua HTTP Connector, ánh xạ /ping tới Servlet đã đăng ký và trả 200/pong. Nó **không** chứng minh Servlet annotations được scan, authentication production hoạt động, TLS được cấu hình đúng hay WAR có thể deploy lên một standalone Tomcat. Muốn kiểm tra những phần đó, phải bổ sung setup và assertions tương ứng.

### 5.4. Nếu startup lỗi?

Một exception có thể xảy ra sau khi tạo Tomcat nhưng trước khi start thành công. Teardown vẫn phải cố dọn resources. Trong framework/test harness lớn, nên bọc startup trong try/finally ở fixture/factory hoặc dùng JUnit extension quản lý lifecycle để tránh trường hợp lỗi cleanup che mất nguyên nhân startup. Đừng để Tomcat ở lại JVM test sau khi một assertion fail.

Nếu destroy() thất bại vì resource vẫn được giữ, cần log exception gốc và các lỗi teardown riêng; không coi việc dừng process test bằng force kill là một giải pháp cho resource leak của ứng dụng.

## 6. Port, URI, Host và Context path

### 6.1. Vì sao không hardcode port 8080?

CI agents có thể chạy nhiều builds song song hoặc đã có Tomcat/local service dùng cổng 8080. Cấu hình port cố định dẫn đến “Address already in use” mà không liên quan code. setPort(0) nhờ OS cấp port lúc bind socket; sau start(), đọc connector.getLocalPort() để xây URI.

**Tránh phương án này:**

~~~text
Mở ServerSocket(0) để biết free port
Đóng ServerSocket
Yêu cầu Tomcat bind port vừa chọn
~~~

Giữa hai bước đóng và bind, process khác có thể lấy port: đây là **time-of-check/time-of-use race**. Để chính Connector bind port 0, rồi đọc port đã được cấp phát là cách an toàn hơn.

### 6.2. Root Context và non-root Context

Trong Tomcat API:

~~~java
Context root = tomcat.addContext("", rootDocBase.toString());
Context inventory = tomcat.addContext(
        "/inventory", inventoryDocBase.toString());
~~~

Servlet mapping /ping bên trong root Context tạo URL /ping. Cùng mapping bên trong Context /inventory tạo URL /inventory/ping. Không viết mapping bằng cả context path và servlet path (như /inventory/ping) nếu nó được khai báo bên trong Context /inventory, vì khi đó URL có thể trở thành /inventory/inventory/ping.

### 6.3. URL encoding và query string

Khi dựng request, dùng URI/URI builder chuẩn, tránh ghép raw user input vào URL. Kiểm thử những trường hợp:

- Query parameter có UTF-8 và percent encoding.
- Dấu slash đã encode; tùy Connector policy Tomcat có thể reject hoặc xử lý riêng.
- Path traversal, dot segments, backslashes và encoded reverse solidus.
- Ký tự Unicode trong path/body và content-type charset.

Không hardcode kỳ vọng rằng một path nguy hiểm luôn trả đúng một status trên mọi Tomcat version/config. Điều quan trọng là test **security policy do ứng dụng yêu cầu** và xác nhận request không truy cập tài nguyên ngoài webroot.

### 6.4. Host header

Trong ứng dụng nhiều virtual Hosts, Host header quyết định Host được chọn. Test root Context ở default Host không kiểm chứng Host mapping của production. Nếu yêu cầu nghiệp vụ có redirect tuyệt đối hoặc domain-specific behavior, test cả Host, forwarded headers và scheme tương ứng; không gửi header tùy ý rồi tin nó ở lớp authorization.

### 6.5. Không dùng await() trong JUnit

~~~java
tomcat.getServer().await();
~~~

await() thường được dùng trong chương trình launcher muốn chặn main thread để Tomcat tiếp tục chạy. **Không gọi trong @Test setup** nếu không có thread/timeout quản lý riêng, vì nó có thể giữ test chờ shutdown signal đến vô hạn. Sau tomcat.start(), test có thể gửi HTTP request ngay khi Connector đã hoạt động; teardown sẽ dừng server.

## 7. Assertions đúng mức cho HTTP contract

Một test có giá trị không chỉ kiểm tra status=200 mà còn nên chọn các assertions mô tả contract được cam kết:

| Tín hiệu | Assertion ví dụ | Lưu ý |
|---|---|---|
| HTTP status | 200, 201, 400, 401, 403, 404, 409, 500 | Phân biệt errors do app, container, proxy |
| Content-Type | application/json, charset UTF-8 | Không giả định thứ tự parameters trong header |
| Body | JSON object/fields, text output | Với JSON, parse theo schema thay vì so text nguyên dòng |
| Location | Redirect đến URI hợp lệ | URI tương đối vs tuyệt đối; Host/scheme |
| Set-Cookie | JSESSIONID attributes | Không assert giá trị session ID ngẫu nhiên |
| Cache-Control | no-store cho dữ liệu nhạy cảm | Có thể do Filter hoặc Servlet đặt |
| Security headers | HSTS, CSP, X-Content-Type-Options | HSTS có ý nghĩa qua HTTPS; không mặc định Tomcat tự tạo |
| Compression | Content-Encoding khi được enable | Client tự giải nén có thể che raw wire bytes |
| Character encoding | Giá trị Unicode không bị mojibake | Test source, request, Servlet response charset |
| Error payload | Mã lỗi/schema và không lộ stack trace | Không test exact wording của exception |

### 7.1. Test negative paths

Một endpoint trả 200 ở happy path vẫn có thể sai:

- Unsupported method đáng ra trả 405.
- Invalid Content-Type đáng ra trả 415 hoặc error theo contract.
- Payload thiếu field bắt buộc đáng ra trả 400/422 theo thiết kế.
- Authentication thiếu phải trả 401, không 500.
- User không đủ quyền phải trả 403, không rò dữ liệu người khác.
- Resource không tồn tại phải trả 404 theo quy tắc routing.
- Request quá lớn phải bị giới hạn ở lớp phù hợp và không ghi file không kiểm soát.

Các status có thể do ứng dụng tự quy định hoặc container tạo. Test cần xác định **ai sở hữu error contract** thay vì coi mọi 4xx/5xx đều là lỗi của Tomcat.

### 7.2. Test body dài và streaming

Không nhất thiết assert toàn bộ nội dung của response nhiều megabyte. Có thể kiểm tra status, content-type, số byte/checksum và khả năng stream đến hết. Test timeout/hủy request phải có budget cụ thể và cleanup; không tạo request lớn không giới hạn chỉ để “thử độ bền” trên CI worker.

### 7.3. Assert outcomes trước implementation details

Nếu test yêu cầu HTTP client nhận session cookie có Secure/HttpOnly, tốt hơn kiểm tra Set-Cookie và behavior qua các requests, thay vì chỉ kiểm tra một property trong Context. Nếu test yêu cầu ServletContextListener đã khởi tạo resource, hãy kiểm tra ảnh hưởng quan sát được (endpoint hoạt động, resource sẵn sàng), đồng thời có test riêng cho listener lifecycle.

## 8. Kiểm thử lifecycle của Servlet, Filter và Listener

### 8.1. Servlet init/service/destroy

Một Servlet có lifecycle: container tạo instance, gọi init, xử lý service/doGet/doPost nhiều lần và gọi destroy khi Context dừng. Test có thể dùng một đối tượng ghi event vào thread-safe collection được cấp trong fixture để xác nhận:

~~~text
START embedded Context
  -> Servlet.init() khi load/khởi tạo theo cấu hình
  -> GET /probe
  -> Servlet.service() / doGet()
STOP Context
  -> Servlet.destroy() nếu Servlet đã được init
~~~

Không assert rằng init luôn xảy ra trước khi request đầu tiên nếu không cấu hình load-on-startup phù hợp; Servlet có thể lazy initialization. Cũng không bắt đầu test destroy bằng cách gọi Servlet.destroy() trực tiếp, vì điều đó bỏ qua container lifecycle.

### 8.2. Filter chain

Ví dụ thứ tự xử lý:

~~~text
HTTP request
  -> SecurityFilter
    -> CorrelationIdFilter
      -> AuditFilter
        -> Servlet
      <- AuditFilter response path
    <- CorrelationIdFilter response path
  <- SecurityFilter response path
HTTP response
~~~

Để kiểm tra chính xác ordering và URL patterns của web.xml/@WebFilter, nên deploy bằng addWebapp thay vì chỉ mock hoặc tự gọi doFilter. Test một request bình thường, một request bị từ chối auth, một request gây exception và một request async nếu Filter được đánh dấu asyncSupported.

### 8.3. Dispatcher types

Filter có thể được áp dụng cho REQUEST, FORWARD, INCLUDE, ERROR, ASYNC tùy mapping. Một Filter chỉ cấu hình REQUEST không mặc nhiên chạy lại ở ASYNC dispatch. Test cần gửi request gây đúng dispatch type và kiểm tra số lần/các headers/callbacks theo contract. Không suy “Filter không chạy” chỉ vì request được xử lý trong một dispatch type chưa cấu hình.

### 8.4. ServletContextListener

Để test listener init/destroy thật, tạo một webapp với web.xml hoặc ServletContainerInitializer được framework sử dụng, deploy qua addWebapp, quan sát resource lifecycle. Test cleanup của DataSource, executor, scheduler và driver registration; sau Context stop, không còn threads ứng dụng giữ classloader cũ.

### 8.5. Chia rõ lifecycle state

Tomcat.start() hoàn tất không chứng minh mọi Context đều healthy: một Context có thể fail initialization trong khi Connector vẫn nhận request cho ứng dụng khác. Kiểm tra trạng thái Context riêng, startup exceptions và endpoint đúng Context; không chỉ kiểm tra một port đã mở.

## 9. Kiểm thử HttpSession và cookie xuyên nhiều HTTP requests

Một lỗi rất dễ bỏ sót khi chỉ unit test là session state không được giữ qua các lần gọi HTTP vì client không gửi lại JSESSIONID, cookie Path không khớp hoặc Context được khởi tạo lại giữa requests.

### 9.1. Servlet có state tối giản

Ví dụ Servlet dùng session để lưu bộ đếm phục vụ bài test:

~~~java
package com.example.inventory;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

public final class CounterServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        Integer old = (Integer) session.getAttribute("count");
        int next = old == null ? 1 : old + 1;
        session.setAttribute("count", next);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().print(next);
    }
}
~~~

Đăng ký trong embedded Context:

~~~java
Tomcat.addServlet(context, "counter", new CounterServlet());
context.addServletMappingDecoded("/counter", "counter");
~~~

Ví dụ trên **không phải bộ đếm giao dịch an toàn cho concurrent requests**. Nó chỉ cho thấy trạng thái session được bảo toàn giữa hai request tuần tự; một HttpSession không biến read–modify–write thành thao tác nguyên tử.

### 9.2. Java HttpClient và CookieManager

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URI;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.assertEquals;

CookieManager cookies = new CookieManager();
cookies.setCookiePolicy(CookiePolicy.ACCEPT_ALL);

HttpClient client = HttpClient.newBuilder()
        .cookieHandler(cookies)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

URI endpoint = baseUri.resolve("/counter");
HttpRequest req = HttpRequest.newBuilder(endpoint)
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

String first = client.send(req, HttpResponse.BodyHandlers.ofString()).body();
String second = client.send(req, HttpResponse.BodyHandlers.ofString()).body();

assertEquals("1", first);
assertEquals("2", second);
~~~

Đây là đoạn đặt bên trong một test method có baseUri đã lấy từ Connector, không phải một Java class độc lập. Để kiểm tra **khách hàng mới**, tạo CookieManager/HttpClient khác thay vì dùng lại cookie jar của test trước. Không assert chính giá trị ngẫu nhiên của JSESSIONID; kiểm tra cookie được đặt đúng và state được giữ khi gửi lại.

### 9.3. Kiểm thử session lifecycle

Các ca nên có:

- Request không mang cookie tạo session khi endpoint cần.
- Hai request tuần tự cùng cookie thấy state được giữ.
- Request khác với cookie jar mới nhận session độc lập.
- Gọi invalidate khi logout, request sau không dùng được state cũ.
- Session timeout với cấu hình ngắn có thể kiểm chứng trong staging.
- changeSessionId sau login đổi ID theo security flow đúng.
- Cookie Path/Secure/HttpOnly/SameSite đáp ứng contract của ứng dụng.

Không dùng Thread.sleep nhiều giây làm phương án chính để test timeout: thời gian và scheduling của session expiration không chính xác theo từng mili-giây. Có thể thiết lập timeout test nhỏ và chờ có giới hạn bằng polling, hoặc kiểm tra mã business xử lý expiry ở tầng khác, nhưng phải đảm bảo test không flaky.

### 9.4. Cookie flags và HTTP/HTTPS

Một cookie đánh dấu Secure không được browser/client gửi qua HTTP thông thường. Nếu bài test localhost HTTP bị mất session khi bật Secure cookie, đó có thể là đúng behavior, không phải lỗi Tomcat. Để chứng minh cookie security end-to-end, dùng HTTPS test setup với truststore/test certificate phù hợp và kiểm tra Set-Cookie; không tắt validation TLS cho mọi test rồi nói hệ thống đã đạt security requirements.

### 9.5. HttpSession không tương đương session replication

Một embedded Tomcat đơn lẻ chỉ chứng minh local session behavior. Muốn test DeltaManager/BackupManager, sticky routing và failover, cần ít nhất hai Tomcat instances với cluster network/cấu hình thật và client đi qua proxy/LB mô phỏng. Một test JUnit chỉ gọi /counter hai lần trên cùng server **không** chứng minh state sống sót khi node chết.

## 10. Kiểm thử encoding, form và JSON

### 10.1. UTF-8 ở request và response

Một Servlet có thể trả tiếng Việt sai encoding nếu không đặt charset trước khi getWriter:

~~~java
response.setContentType("text/plain;charset=UTF-8");
response.getWriter().write("Đơn hàng đã được tạo");
~~~

Test gửi request chứa ký tự Unicode, kiểm tra Content-Type và body được decode đúng. Với application/json, tốt hơn parse body bằng JSON library và assert fields, thay vì so sánh raw body có thể khác thứ tự key/whitespace.

### 10.2. Form POST và request parameters

Đối với application/x-www-form-urlencoded, container chịu trách nhiệm parse parameters theo Servlet/Connector rules. Kiểm tra:

| Input | Kỳ vọng |
|---|---|
| key=value hợp lệ | Servlet nhận đúng parameter |
| URL encoded Unicode | Không bị mojibake |
| Trùng key nhiều lần | getParameterValues trả giá trị theo contract |
| Không có required field | 400/422 theo API policy |
| Body vượt configured limit | Bị từ chối an toàn, không OOME |
| Unexpected charset | Xử lý đúng hoặc báo lỗi rõ |

Không hardcode behavior vượt các giới hạn của Tomcat (maxParameterCount, maxPostSize, parseBodyMethods) nếu test không cấu hình giống production. Một ứng dụng có thể chạy đúng khi addContext với default Connector nhưng fail ở server.xml production vì parameter limits thấp hơn.

### 10.3. JSON validation và security

Nếu service dùng Jackson hoặc framework mapping, kiểm tra:

- Missing/unknown fields được xử lý theo schema.
- Body quá sâu hoặc quá lớn có giới hạn.
- Không phản hồi stack trace/SQL/secret khi parse thất bại.
- Đúng content-type và status lỗi.
- Không ghi raw body/token vào logs để debug.

Tomcat chỉ là Servlet container; nó không tự hiểu JSON schema hoặc thực hiện validation nghiệp vụ. Những điều này thuộc framework/application và cần test bằng request thật để kiểm tra từ HTTP boundary đến code.

## 11. Multipart upload, streaming và giới hạn tài nguyên

Multipart behavior phụ thuộc Servlet multipart config, application code, Tomcat Connector limits, request size, nơi lưu temporary files và thậm chí reverse proxy trước ứng dụng.

### 11.1. Servlet multipart

~~~java
import jakarta.servlet.annotation.MultipartConfig;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.Part;

import java.io.IOException;

@MultipartConfig(
        fileSizeThreshold = 0,
        maxFileSize = 1024 * 1024,
        maxRequestSize = 2 * 1024 * 1024)
public final class UploadServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response)
            throws IOException, jakarta.servlet.ServletException {

        Part file = request.getPart("file");
        if (file == null) {
            response.sendError(400, "Thiếu file");
            return;
        }

        // Ví dụ chỉ đo kích thước; không lưu dữ liệu người dùng.
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().print(file.getSize());
    }
}
~~~

Với addWebapp, annotation @MultipartConfig được xử lý khi discovery/deployment phù hợp. Với addContext và đăng ký Servlet object bằng code, **không giả định annotation được scan tự động**: cần cấu hình MultipartConfigElement trên wrapper/registration hoặc dùng addWebapp thật. Vì test đang kiểm tra multipart, setup annotation/config phải là một phần của đối tượng cần kiểm tra, không viết giả định.

### 11.2. Những ca cần kiểm tra

| Ca | Điều cần khẳng định |
|---|---|
| File nhỏ hợp lệ | 2xx và metadata/bytes đúng |
| Không có file part | 400 hoặc error contract |
| File vượt maxFileSize | Request bị từ chối, không ghi file ngoài quota |
| Tổng nhiều parts vượt maxRequestSize | Từ chối an toàn |
| Filename chứa đường dẫn | Không tin filename client để chọn disk path |
| Content-Type giả mạo | Xác thực nội dung bằng rule phù hợp |
| Client hủy upload giữa chừng | Streams và temporary files được cleanup |
| Upload đồng thời | Không vượt disk/heap/thread budget |

Lớp bảo vệ có thể trả status khác nhau tùy Tomcat, framework exception handler và reverse proxy. Test nên assert policy có chủ đích (không lưu file ngoài vùng cho phép, không OOME, có response error phù hợp) hơn là ép một status mặc định không được ứng dụng định nghĩa.

### 11.3. Đừng gom toàn bộ body vào heap

Trong integration test, payload vài megabyte có thể kiểm tra streaming và temp file cleanup. Không dùng readAllBytes vô hạn để mô phỏng 10 GB upload rồi gây OOME trên CI agent. Dùng test data có kích thước được kiểm soát, checksum và hard timeout.

### 11.4. Connector, Servlet và proxy có các giới hạn khác nhau

Tomcat Connector maxPostSize liên quan form parameters tự động parse, không đơn giản là trần chung cho mọi raw HTTP body. MultipartConfig đặt maxFileSize/maxRequestSize cho multipart Servlet; Nginx client_max_body_size áp trước khi request tới Tomcat; ứng dụng còn cần business quotas. Test Tomcat nhúng không kiểm tra policy của Nginx nếu Nginx không chạy trong topology kiểm thử.

## 12. Servlet async và timeout

Servlet 6.0 hỗ trợ Servlet async processing, ví dụ request.startAsync() và AsyncContext.complete(). Test trực tiếp Servlet method có thể không tái hiện đúng behavior của Tomcat request/response lifecycle.

### 12.1. Khác nhau giữa sync và async

~~~text
Synchronous:
HTTP request -> Connector -> Filter -> Servlet -> response commit -> client

Asynchronous:
HTTP request -> Servlet.startAsync()
            -> return request thread
            -> async task/dispatch/complete
            -> response -> client
~~~

Async processing không bảo đảm công việc hoàn tất nhanh hơn và không bỏ qua giới hạn ThreadPool, executor queue, JDBC pool hoặc memory. Nó chỉ thay đổi mô hình chờ/xử lý.

### 12.2. Ca test nên có

- Request thành công, AsyncContext.complete được gọi đúng lần.
- Callback thất bại, app trả error contract, không giữ request mãi.
- AsyncContext timeout, listener/exception handling phù hợp.
- Client disconnect/cancel, task còn chạy được dọn hoặc ngừng theo policy.
- Filter mapping có DispatcherType.ASYNC và asyncSupported đúng khi cần.
- No response double-commit và không ghi body sau complete.

Chọn timeout cho HTTP client dài hơn timeout kỳ vọng do app/container kích hoạt để có thể nhận response lỗi có chủ đích. Đồng thời có test budget toàn cục và cleanup nếu service treo. Không dùng Thread.sleep với timings quá sát để kiểm tra thứ tự callback; dùng CountDownLatch, CompletableFuture và synchronization primitives khi fixture có thể kiểm soát.

### 12.3. Streaming và Server-Sent Events

SSE trả response kéo dài, không có “body kết thúc” trong vài giây như request bình thường. Test nên đọc một số event/frames có giới hạn thời gian, assert format, rồi hủy connection và kiểm tra cleanup. Nếu chỉ dùng BodyHandlers.ofString với request streaming vô hạn, test có thể treo tới khi timeout.

## 13. WebSocket và JSP trong embedded Tomcat

### 13.1. WebSocket không mặc nhiên có khi chỉ thêm core

Với Jakarta WebSocket, ứng dụng thường cần tomcat-embed-websocket và cấu hình endpoint/discovery phù hợp. Test handshake phải dùng client WebSocket thật để kiểm tra:

- Upgrade thành công, không chỉ HTTP GET 200.
- Echo/message frames theo protocol.
- Subprotocol, Origin/auth policy.
- Close code, ping/pong hoặc heartbeat khi có.
- Cleanup sessions/threads sau close.

Nếu WebSocket app nằm trong WAR và dùng @ServerEndpoint, addWebapp giúp kiểm tra quá trình endpoint registration phù hợp. Với addContext tự lắp Servlet, không thể kết luận WebSocketContainer đã khởi tạo đúng chỉ vì Tomcat start().

### 13.2. JSP và Jasper cần module/config tương ứng

Tomcat embed core không đồng nghĩa có đầy đủ JSP compiler. Để test JSP thực, ứng dụng có thể cần tomcat-embed-jasper và các JSP tag libraries đúng bản. Nên deploy một exploded webapp/WAR chứa /WEB-INF, JSP và config tương ứng, rồi request JSP qua HTTP. Không test JSP bằng cách đọc file .jsp như static text.

Nếu production chỉ phục vụ API JSON không có JSP, bỏ Jasper dependency là hợp lý, giảm startup time và surface.

### 13.3. Không trộn Servlet/JSP/WebSocket API versions

Một dependency tree trộn Jakarta Servlet 6.0 với javax.servlet.* framework cũ có thể gây NoClassDefFoundError khi Context scan; khác biệt thường bộc lộ rõ hơn trong addWebapp. Khóa dependency versions theo Tomcat 10.1 và framework tương ứng, không tự nâng một module Tomcat đơn lẻ vượt các module khác.

## 14. JDBC, JNDI và những dependency ngoài Tomcat

Tomcat nhúng chỉ tạo môi trường Servlet. Nó **không tự tạo PostgreSQL/MySQL thật, transaction manager đầy đủ hoặc các services nội bộ**. Một API trả 200 với fake repository có thể vẫn thất bại tại production vì JNDI name sai, connection pool thiếu driver hoặc migration DB không tương thích.

### 14.1. Ba mức test database

| Phương án | Tác dụng | Giới hạn |
|---|---|---|
| Repository mock/in-memory fake | Test HTTP flow và error mapping nhanh | Không test SQL, locks, transaction constraints thật |
| H2/in-memory DB | Nhanh, có SQL/transaction cơ bản | Không hoàn toàn tương thích PostgreSQL/MySQL; có thể che lỗi |
| Database thật dạng test container | Thử schema/migration/query/transaction với engine gần production | Startup chậm hơn, cần Docker/container runtime và cleanup |

Khi cần chứng minh truy vấn PostgreSQL hoạt động đúng (unique index, JSONB, locking, isolation), một database container phù hợp hơn H2. Khi chỉ kiểm tra Servlet trả lỗi 503 nếu repository unavailable, fake dependency có thể đủ và nhanh hơn.

### 14.2. Tomcat embedded JNDI không bật mặc định

Theo Tomcat embedded API, JNDI naming bị tắt mặc định. Để test ứng dụng thực sự lookup java:comp/env/jdbc/Inventory, có thể cần:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir(tempBase.toString());
tomcat.enableNaming();
// Thêm Context và cấu hình NamingResources trước khi start().
~~~

Để thêm một ContextResource, code của test/container cần đặt đúng resource name, type, factory và properties liên quan pool/driver; không cung cấp password thật vào file test. Ví dụ loại resource là **javax.sql.DataSource**, vì javax.sql là Java SE API và vẫn giữ namespace đó trên Tomcat 10/11, dù Jakarta Servlet đã chuyển sang jakarta.servlet.*.

### 14.3. JNDI integration test phải kiểm tra điều gì?

- Resource name được lookup đúng: java:comp/env/jdbc/Inventory.
- Resource tồn tại khi Context startup và sẵn sàng ở application lifecycle.
- Credentials và JDBC URL được lấy từ test configuration/secret source.
- Connection thực sự mở, query nhỏ chạy được và transaction được commit/rollback đúng.
- Pool exhaustion/timeout được ứng dụng chuyển thành HTTP error contract phù hợp.
- Pool được đóng sau Context shutdown, không còn background threads giữ classloader.

Không assert chỉ một static Map chứa DataSource thì coi JNDI đã hoạt động. Nếu production dùng Tomcat JNDI resource mà test chỉ inject một DataSource bean từ Spring, test đó kiểm tra application injection nhưng **không kiểm tra naming resource ở Tomcat**.

### 14.4. External HTTP services

Một API gọi identity provider, payment gateway hay stock service nên được test với local stub HTTP server/WireMock/MockWebServer cho phần HTTP client/timeout/retry logic. Stub có port ngẫu nhiên, giới hạn requests/timeouts và dữ liệu giả. Không gọi production API thật để tạo thanh toán hoặc sửa dữ liệu trong integration test.

Nhưng mock HTTP service vẫn không chứng minh contract với dịch vụ thật. Cần thêm contract tests hoặc staging E2E với quyền và dữ liệu được phép.

### 14.5. Transactions không đi cùng HTTP test thread

Trong các framework như Spring Boot RANDOM_PORT, test code và server request được xử lý trên **những threads/transactions khác nhau**. Nếu annotate test method bằng @Transactional, transaction phía test không tự bao trùm transaction mà server dùng để xử lý HTTP request. Vì thế rollback của test method **không** tự xóa những records do server đã commit.

Giải pháp isolation: database/schema riêng, truncate/cleanup rõ trước hoặc sau test, test data có namespace duy nhất và reset migration/state phù hợp. Không dựa vào @Transactional của test để bảo đảm mọi side effect từ HTTP đã được rollback.

### 14.6. Testcontainers và Spring Boot khi cần PostgreSQL thật

Ví dụ định hướng cho Spring Boot 3.x/Testcontainers với JUnit:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class InventoryDatabaseIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("inventory_test");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void databaseBackedEndpointWorks() {
        // Gửi HTTP tới random port của ứng dụng và kiểm tra DB state.
    }
}
~~~

Đây là **khung test**, chỉ chạy khi dự án có đúng Testcontainers dependencies, JDBC driver, Spring Boot test và database migrations. Khi ghép ví dụ vào ứng dụng thật, phải thêm endpoint/assertions và import dependencies hoàn chỉnh. Không dùng sample password của container để truy cập database production.

### 14.7. Persistence và Testcontainers không tự bảo đảm cô lập

Một container DB static dùng chung nhiều test classes có thể làm test order ảnh hưởng kết quả; nếu SQL transaction hoặc cleanup lỗi, dữ liệu test sau có thể sai. Quyết định per-test database, per-class schema, Flyway/Liquibase migration và cleanup theo độ đắt của startup và độ cô lập cần thiết.

## 15. Spring Boot dùng Tomcat nhúng: test RANDOM_PORT

Nhiều ứng dụng Java không khởi tạo org.apache.catalina.startup.Tomcat trực tiếp; Spring Boot tự cấu hình embedded servlet container thông qua auto-configuration. Với Spring MVC và Tomcat được chọn làm web server, **@SpringBootTest(webEnvironment=RANDOM_PORT)** chạy web application context cùng HTTP listener thực.

### 15.1. Ví dụ Spring Boot 3.x

Giả sử ứng dụng đã có GET /api/ping trả chuỗi pong. Test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
final class InventoryHttpIT {
    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate restTemplate;

    @Test
    void pingOverRealHttp() {
        String url = "http://127.0.0.1:" + port + "/api/ping";
        ResponseEntity<String> result =
                restTemplate.getForEntity(url, String.class);

        assertEquals(200, result.getStatusCode().value());
        assertEquals("pong", result.getBody());
    }
}
~~~

Ví dụ dùng API của **Spring Boot 3.x**; Spring Boot versions mới có thể cung cấp HTTP test clients/packages khác. Đối chiếu tài liệu chính thức của phiên bản framework dự án đang dùng. Nếu Spring Boot được cấu hình sử dụng Jetty hoặc Undertow thay Tomcat, RANDOM_PORT **không** chứng minh embedded Tomcat đang chạy; kiểm tra dependency tree/web server factory thực.

### 15.2. MOCK không tương đương RANDOM_PORT

| Spring Boot mode | Ý nghĩa |
|---|---|
| MOCK (mặc định) | Load web ApplicationContext ở chế độ mock; không chạy embedded HTTP server thật |
| RANDOM_PORT | Start web server thực tại cổng được chọn ngẫu nhiên |
| DEFINED_PORT | Start server trên cổng cấu hình, rủi ro va chạm nếu dùng chung |
| NONE | Load non-web context, không test servlet HTTP |

@AutoConfigureMockMvc giúp kiểm tra Spring MVC request/response logic trong mock environment, rất hữu ích nhưng **không kiểm thử Connector Tomcat**. Nếu câu hỏi là “Servlet container có bind và xử lý HTTP request thật không?”, chọn RANDOM_PORT hoặc direct embedded Tomcat.

### 15.3. Spring test context caching

Spring Test có thể cache ApplicationContext giữa các test classes có cấu hình tương thích để tiết kiệm startup. Điều này cải thiện tốc độ nhưng có nguy cơ state leak nếu test sửa singleton beans, static properties hoặc in-memory caches. Dùng cleanup/reset fixture rõ ràng; chỉ dùng @DirtiesContext khi cần và chấp nhận chi phí tạo context mới.

Trong direct Tomcat JUnit fixture, nên ưu tiên mỗi test có server/context riêng hoặc gom các tests read-only tương thích với lifecycle; không thiết kế các tests phụ thuộc test method order.

### 15.4. Spring Boot fat JAR khác WAR chạy trên external Tomcat

Nếu production deploy Spring Boot fat JAR, RANDOM_PORT với Tomcat cùng version/config thường khá sát. Nếu production deploy WAR vào standalone Tomcat, cần thêm WAR-level deployment test để kiểm tra Servlet initializer, dependencies scope provided, context descriptors và classloader conflicts.

Không lấy một kết quả RANDOM_PORT thành công để kết luận external Tomcat sẽ tự có cùng datasource, JNDI, SSL connectors, Realm hoặc shared libraries.

## 16. Authentication, authorization và security controls

Tomcat embedded có thể tạo default/in-memory Realm cho các trường hợp đơn giản. Điều đó **không** thay thế security config production nếu ứng dụng dùng LDAP, OIDC, mTLS, SSO, container-managed auth hoặc custom Filters.

### 16.1. Những test quan trọng

- Anonymous request tới route public được chấp nhận.
- Anonymous request tới route private trả 401 hoặc redirect login đúng policy.
- Authenticated request có role đúng được truy cập.
- User có role không đủ quyền nhận 403.
- Session ID được rotate khi login/privilege change theo thiết kế.
- Logout invalidate session hoặc token theo contract.
- CSRF token cần cho các phương thức state-changing khi hệ thống dùng cookie sessions.
- Request có header độc hại hoặc malformed không bypass authentication filter.

Phân biệt **authentication** (người gọi là ai) và **authorization** (người gọi có quyền với tài nguyên này không). Một test xác thực thành công nhưng chưa kiểm tra user A không đọc order của user B sẽ bỏ sót lỗi IDOR.

### 16.2. Cookie và session security

Kiểm tra Set-Cookie attributes: Secure (khi HTTPS), HttpOnly, SameSite, Domain và Path theo policy. Không log token/JSESSIONID nguyên văn vào test artifacts và CI logs. Các giá trị phiên là credentials; cần xử lý tương đương secrets.

### 16.3. Response headers

Ứng dụng có thể đặt Content-Security-Policy, X-Content-Type-Options, Referrer-Policy và HSTS. HSTS chỉ có ý nghĩa thực tế qua HTTPS và có thể do proxy đặt; embedded HTTP test chưa kiểm tra production TLS termination. Nếu security headers do reverse proxy tạo, cần test ở tầng proxy/E2E phù hợp.

### 16.4. Header spoofing qua reverse proxy

Gửi X-Forwarded-For, X-Forwarded-Proto hoặc Forwarded trực tiếp tới Tomcat không tự chứng minh logic tin cậy proxy đúng. Khi dùng RemoteIpValve, phải cấu hình trusted/internal proxies, rồi kiểm tra cả request đi qua proxy thật và request giả mạo header từ client không tin cậy.

Một test chỉ dùng localhost HTTP có thể bỏ sót redirect scheme sai hoặc cookie Secure bị mất ở TLS termination. Các trường hợp này cần ít nhất một integration test với topology proxy + Tomcat tương ứng.

## 17. TLS, HTTP/2 và giới hạn của embedded test

### 17.1. HTTPS trên embedded Connector

Tomcat hỗ trợ SSLHostConfig/certificates và cấu hình TLS connectors. Trong test, nên dùng **test-only key pair và CA/truststore được quản lý**, không dùng private key production. Các assertions đáng làm:

- HTTPS handshake thành công với test CA được tin cậy.
- HTTP request không vô tình đi qua listener HTTPS.
- Redirect HTTP→HTTPS đúng host/port.
- Cookie Secure được browser/client gửi theo policy.
- Unsupported TLS version/cipher bị từ chối theo contract.
- Client certificate auth hoạt động nếu ứng dụng yêu cầu mTLS.

Không tắt hostname verification hoặc chấp nhận mọi certificate trên một HTTP client rồi công bố “TLS verified”. Những thiết lập tắt kiểm tra chỉ có thể dùng trong test đặc biệt nhằm cô lập phần khác, và phải được ghi rõ không xác minh trust chain.

### 17.2. HTTP/2 và ALPN

Một HTTP client có thể gửi request HTTP/1.1 mặc định trong khi production dùng HTTP/2 qua proxy hoặc Connector. Để test HTTP/2 thực:

- Cấu hình Connector/UpgradeProtocol hỗ trợ HTTP/2 theo Tomcat version.
- Thiết lập TLS/ALPN nếu dùng h2 qua TLS.
- Yêu cầu client sử dụng HTTP/2 và assert response.version().
- Test streaming, multiplexing/concurrency và header handling có giới hạn.

Nếu HttpClient fallback sang HTTP/1.1, test 200 vẫn thành công nhưng **không chứng minh HTTP/2 hoạt động**. Tương tự, request HTTP/2 tới proxy không chứng minh proxy→Tomcat hop dùng HTTP/2.

### 17.3. Connector limits phải cùng phạm vi

Những thuộc tính như maxThreads, maxConnections, acceptCount, connectionTimeout, maxHttpRequestHeaderSize, maxParameterCount, maxPartCount hoặc compression ảnh hưởng behavior theo workload và Tomcat version. Không copy production values vào test không suy xét: một số cấu hình làm test chậm hoặc vượt tài nguyên CI.

Tách:

- Contract test: request không hợp lệ bị chặn, header/body size đúng giới hạn ứng dụng.
- Capacity test: Connector chịu throughput/concurrency theo môi trường được sizing.
- Load/performance test: đo p95/p99 với cách thu số liệu ổn định, **không dùng một JUnit integration test đơn giản làm benchmark production**.

## 18. Kiểm thử WAR artifact và classloader thực

Một lỗi khó chịu là tests chạy tốt với Servlet object đăng ký trực tiếp nhưng WAR deploy thất bại vì thiếu dependency, nhầm package javax/jakarta, web.xml không hợp lệ hoặc lớp được đặt sai vị trí.

### 18.1. Deployment test phải dùng đúng artifact

Với Maven packaging=war, artifact cuối có thể nằm tại target/inventory.war sau phase package. Một integration test ở phase verify có thể dùng artifact đó và triển khai qua addWebapp hoặc một Tomcat process riêng. Nếu dùng exploded webapp, đảm bảo nó tương ứng với artifact thực sự được release, không phải một thư mục source có cấu trúc khác.

Các assertions tối thiểu:

- WAR tồn tại và có cấu trúc WEB-INF/classes, WEB-INF/lib theo dự kiến.
- Tomcat khởi tạo Context thành công và đúng path.
- web.xml, @WebServlet, web fragments, ServletContainerInitializer được xử lý như contract.
- Health endpoint trả đúng status/body sau startup.
- Static resources/JSP được phục vụ khi ứng dụng sử dụng.
- Context shutdown sạch, không giữ thread/driver/classloader.

Một test chỉ kiểm tra file WAR tồn tại không chứng minh Tomcat có thể deploy hoặc Servlet init không lỗi.

### 18.2. Classpath của test có thể che lỗi WAR

Direct embedded Tomcat chạy trong test JVM, nơi toàn bộ test classes và dependencies có thể đã nằm trên application classpath. Khi gọi Tomcat.addServlet(context, new MyServlet()), instance được tạo ngay trong test classloader; production external Tomcat sẽ load các class từ WEB-INF/classes, WEB-INF/lib hoặc Common classloader.

Điều này có thể che:

- Thiếu JAR trong WAR.
- Dependency declared test scope thay vì runtime/provided phù hợp.
- Class conflict giữa Common/lib và WAR.
- ServiceLoader/ServletContainerInitializer discovery sai.
- WEB-INF/resources hoặc default web.xml thiếu.

Muốn kiểm tra isolation, **deploy WAR bằng addWebapp vào một Tomcat độc lập hoặc containerized external Tomcat**, tránh đưa các libs của WAR vào shared classpath một cách vô tình.

### 18.3. AddContext reload caveat

Tomcat embedded API lưu ý rằng cấu hình programmatic khi addContext không nhất thiết được dựng lại sau Context reload; thay đổi mapping/Servlet registration bằng code có thể mất khi reload. Nếu test cần Context reload/undeploy/redeploy, nên dùng LifecycleListener để tái thiết lập hoặc triển khai webapp đầy đủ bằng artifact. Không coi addContext demo là mô hình đầy đủ cho hot reload production.

### 18.4. WAR và executable JAR không cùng layout

Trong Spring Boot executable JAR, lớp/ thư viện có thể nằm ở layout BOOT-INF và được framework launcher nạp. Standalone Tomcat WAR dùng WEB-INF/classes và WEB-INF/lib. Test RANDOM_PORT chạy fat JAR không tự kiểm tra đúng packaging=war; cần chọn chiến lược dựa trên hình thức phát hành thực tế.

### 18.5. Test lỗi deployment

Các trường hợp cần có một nhóm smoke/negative tests:

| Lỗi giả định | Kỳ vọng chẩn đoán |
|---|---|
| Context path trùng | Không silently thay app khác |
| Missing WEB-INF/lib JAR | Startup fail có cause rõ |
| Servlet class đổi javax→jakarta chưa đồng bộ | Nhận diện type/namespace mismatch |
| web.xml invalid | Fail startup, không trả 200 giả |
| ServletContextListener ném exception | Context không được coi healthy |
| JNDI Resource không có | App báo lỗi startup/readiness đúng policy |
| JSP compiler absent | Không tuyên bố JSP pass nếu chỉ API endpoint chạy |
| ServiceLoader/SCI conflict | Log và cause được lưu trong test report |

Không cố “chữa” một startup failure bằng cách bỏ listener/filters trong integration fixture nếu production luôn bật chúng.

## 19. Thiết kế test fixture và isolation

### 19.1. Per-test instance vs per-class instance

| Chiến lược | Ưu điểm | Nhược điểm |
|---|---|---|
| Một Tomcat cho mỗi test method | Cô lập Context/session/Connector cao, dễ chẩn đoán | Startup/teardown tốn thời gian |
| Một Tomcat mỗi test class | Startup nhanh hơn, chia sẻ fixture | Sessions/static state/DB có thể lẫn giữa tests |
| Một Tomcat cho cả test suite | Ít startup overhead | Khó reset state, dễ flaky và order dependent |
| Tomcat process/container riêng | Classpath/cgroup gần production hơn | Quản lý process/network, startup và cleanup phức tạp |

Không có quy tắc tuyệt đối. Với direct Servlet integration tests nhỏ, per-test thường dễ kiểm soát. Với Spring Boot, ApplicationContext cache giúp giảm overhead nhưng cần reset state đúng. Với WAR deployment, per-class hoặc riêng stage phù hợp có thể cân bằng thời gian.

### 19.2. Những state dễ rò giữa tests

- HttpSession và CookieManager được tái dùng không chủ đích.
- Static singleton hoặc caches của application.
- Database records và sequences từ test trước.
- System properties như catalina.base, user.timezone, trustStore.
- java.util.logging LogManager/handlers và thread context classloader.
- ExecutorService/scheduler/timers/async requests chưa kết thúc.
- Tomcat default webapp work directories/JSP compilation caches.
- TCP sockets/WebSocket sessions/client connection pools chưa đóng.
- Files trong temp directory chưa được cleanup.

Một test flaky thường xuất hiện khi chạy toàn suite hoặc parallel nhưng không thể tái hiện khi chạy một mình: đây là dấu hiệu isolation/race, không phải luôn do “CI máy yếu”.

### 19.3. Global JVM properties đặc biệt nguy hiểm

Đổi System.setProperty("catalina.base", ...), javax.net.ssl.trustStore hoặc java.util.logging.manager trong một test có thể tác động các tests khác cùng process. Một số Tomcat/JVM subsystem được khởi tạo một lần trong JVM hoặc cache global state.

Giải pháp:

- Ưu tiên API instance-level và unique @TempDir.
- Nếu phải đổi JVM-global property, ghi giá trị gốc, restore trong finally và tách test theo fork/process.
- Tránh chạy parallel những tests thao tác cùng global property.
- Dùng isolated JVM/container khi test behavior của process-level startup flags.

Không tin rằng đặt một property về null sau test luôn đảo ngược được subsystem đã khởi tạo. Đối với behavior cần JVM startup option, khởi chạy process riêng chính xác hơn.

### 19.4. Thứ tự teardown có mục đích

Một quy trình cleanup:

~~~text
Ngừng phát HTTP requests mới
  -> Chờ/hủy outstanding client requests với timeout
  -> Đóng WebSocket/SSE sessions
  -> Dừng application background workers, scheduler
  -> Tomcat.stop()
  -> Tomcat.destroy()
  -> Đóng external stubs/DB containers
  -> Dọn temp directory khi không còn file handle
~~~

Một số tài nguyên app được container đóng trong lifecycle, do đó không nên đóng cùng DataSource do Tomcat sở hữu hai lần; ownership phải rõ. Giữ cleanup exceptions không che mất lỗi test gốc, nhưng cũng không bỏ qua chúng vì leaked threads sẽ làm suite treo.

### 19.5. Timeout phải có nhiều lớp

Đặt ít nhất:

- Connect timeout cho HTTP client.
- Request/response timeout theo endpoint.
- Timeout cho async job/DB query/stub calls.
- Test method timeout/CI job timeout tổng.
- Teardown grace period và fallback theo policy.

Nếu chỉ đặt test-level timeout nhưng socket không được đóng và threads không daemon vẫn chạy, JVM test có thể treo sau khi assertion fail. Thử timeout path trên staging thay vì chỉ happy path.

### 19.6. Không dựa vào test order

Test create/update/delete một order có thể dùng cùng database nhưng không nên yêu cầu test “createOrder” chạy trước “readOrder”. Mỗi test tạo fixture riêng hoặc test đầy đủ business transaction trong cùng method. Nếu dùng @TestMethodOrder để mô tả workflow, ghi rõ đó là workflow test và quản lý state/cleanup; đừng áp làm mặc định cho toàn bộ suite.

## 20. Chạy nhiều test song song

### 20.1. Port 0 giải quyết được gì?

Mỗi Tomcat tự bind cổng tạm, giảm va chạm port. Nhưng parallel tests vẫn có thể đụng:

- Cùng filesystem base/docBase.
- Cùng DB schema hoặc static cache.
- Cùng JVM-global System properties.
- Cùng logging configuration/LogManager.
- Cùng test container data.
- Cùng external stub server port nếu hardcode.

Do đó port=0 là **điều kiện cần**, không đủ để biến mọi embedded test thành thread-safe.

### 20.2. Parallel in one JVM vs fork

| Vấn đề | Parallel threads cùng JVM | Forked JVMs |
|---|---|---|
| JVM global properties | Chia sẻ, dễ conflict | Tách theo process |
| Classpath/global singletons | Chia sẻ | Tách theo fork |
| Resource footprint | Thường ít JVM hơn | Mỗi fork có heap/native overhead |
| Port collisions | Có thể tránh bằng port=0 | Vẫn cần port=0 |
| DB/filesystem side effects | Cần isolation riêng | Vẫn cần isolation |
| Debugging failing test | Nhanh nhưng nhiều races | Output/logs nhiều process |

Không tăng số forks song song vượt CPU/RAM CI runner. Mười Tomcat JVMs khởi động đồng thời có thể gây OOMKilled trên runner dù từng test độc lập đều pass.

### 20.3. Tách tests có global mutation

Những tests cần bật LogManager đặc biệt, JVM SSL truststore, native agent hoặc System.setProperty rộng nên chạy trong fork riêng hoặc profile riêng. Nếu framework test runner không hỗ trợ, giảm parallelism cho nhóm test này. Đừng dùng Java synchronized khóa một class rồi cho rằng nó khóa mọi forked JVM.

### 20.4. Chạy lặp để tìm flaky behavior

Trước khi phát hành, một nhóm smoke tests có thể chạy nhiều lần dưới CI load vừa phải:

- Kiểm tra port usage và socket release.
- Kiểm tra test reports không còn leaked threads.
- Kiểm tra không có dependency vào thời điểm/Thứ tự chạy.
- Kiểm tra DB cleanup và test data trùng.

Flaky test không nên được “sửa” bằng cách tăng sleep từ 1s lên 30s khi nguyên nhân là race. Dùng condition-based waiting với deadline và ghi nhận observed state.

## 21. Maven Surefire, Failsafe và Gradle

### 21.1. Tách unit và integration test

Theo convention phổ biến:

- Unit tests: tên *Test hoặc *Tests, do Maven Surefire chạy ở phase test.
- Integration tests: tên *IT hoặc *ITCase, do Maven Failsafe chạy trong integration-test và verify.

Convention chỉ có tác dụng khi plugin configuration và includes/excludes thực tế phù hợp. Một class tên EmbeddedTomcatIT không tự chạy trong mọi Maven project nếu Failsafe chưa được cấu hình.

### 21.2. Maven Failsafe

Ví dụ thêm vào build/plugins của POM:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.6.1</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Chạy build lifecycle:

~~~bash
mvn verify
~~~

Failsafe được thiết kế để không làm build fail quá sớm tại integration-test phase trước khi các tác vụ post-integration-test được thực hiện; phase verify quyết định kết quả cuối. **Không chỉ gọi mvn integration-test** rồi kết luận pipeline đã cleanup và kiểm tra kết quả đúng, vì điều đó bỏ qua phase post-integration-test/verify.

Test fixture JUnit vẫn phải tự stop/destroy Tomcat nếu nó tạo embedded instance bên trong JVM test. Failsafe không thay thế lifecycle cleanup cho từng instance.

### 21.3. Surefire và JUnit Platform

Nếu dự án dùng JUnit 5/Jupiter, phải có engine/provider tương thích với version Maven Surefire/Failsafe và dependencies. Kiểm tra các ca test thực sự được phát hiện và report testsRun không bằng 0. Không coi build xanh với “No tests to run” là integration test pass.

### 21.4. Gradle

Gradle có thể dùng JUnit Platform cho task test:

~~~groovy
tasks.test {
    useJUnitPlatform()
}
~~~

Để chạy integration tests ở task riêng, cấu hình additional source set/JVM test suite và classpath, lifecycle/test reports theo build convention của dự án. Không chỉ đổi hậu tố class thành IT rồi giả định Gradle tự tạo task integrationTest. Có thể dùng JVM Test Suite Plugin với phiên bản Gradle hỗ trợ, nhưng syntax cần đối chiếu đúng Gradle version.

### 21.5. CI stages đề xuất

~~~mermaid
flowchart LR
    U[Unit tests] --> E[Embedded Tomcat HTTP tests]
    E --> W[WAR deployment tests]
    W --> D[Real DB integration tests]
    D --> P[Proxy/TLS/End-to-end staging checks]
    P --> R[Release gate]
~~~

Có thể chạy các stages độc lập song song khi isolation cho phép, không nhất thiết tuần tự toàn bộ; sơ đồ nhấn mạnh **độ trung thực tăng**. CI phải báo nhóm nào fail (Servlet, WAR, DB, proxy), lưu logs/artifacts phù hợp và tránh rerun vô hạn mà không điều tra.

## 22. Test data, cấu hình môi trường và bảo mật CI

### 22.1. Dữ liệu giả nhưng đại diện nghiệp vụ

Một bộ test nên có:

- Username và role giả, không dùng user thật.
- JSON/CSV payload nhỏ, vừa và vượt giới hạn.
- Một vài Unicode strings tiếng Việt.
- Headers/path có ký tự hoặc encoding bất thường.
- Database fixtures thể hiện unique constraint, null values, foreign keys, transaction rollback.
- Session cookie test riêng, không lưu ID vào report công khai.

Không copy database production về CI rồi đặt giả định “chỉ là test”; dữ liệu người dùng có thể xuất hiện trong logs, heap dumps hoặc cache containers.

### 22.2. Config precedence

Tomcat nhúng có thể đọc system properties, environment variables và configuration của framework. Test cần chủ động chỉ định những giá trị thiết yếu và fail nếu bắt nhầm production config. Dùng test profile và ephemeral database/ports.

Một hướng dẫn an toàn:

~~~text
environment=test
database=ephemeral-test-instance
smtp=local-stub
payments=stub-only
network=loopback/private-ci-network
tomcat-base=unique-temp-directory
server-port=0
~~~

Đây là mô hình cấu hình logic, không phải file environment bắt buộc cho Tomcat. Những secrets test nếu có phải được inject qua secret management/CI variables, không commit vào repository.

### 22.3. Bảo vệ cổng và file

Bind HTTP Connector vào 127.0.0.1 khi có thể. Nếu Docker/Testcontainers cần expose port cho client ở namespace khác, giới hạn network và firewall theo topology. Đừng dùng 0.0.0.0 một cách không cần thiết; lộ endpoint test có thể tạo unauthorized access hoặc rò fixtures.

Giới hạn quyền của temp docBase, generated JSP work files, logs và heap dumps. Sau test, xóa trong phạm vi thư mục @TempDir do fixture sở hữu; không dùng lệnh delete recursive trên CATALINA_HOME, user.dir hoặc đường dẫn được tính sai.

### 22.4. Không biến lỗi test thành lộ secrets

HttpClient logging ở mức DEBUG, WireMock recordings, SQL logging và Tomcat access logs có thể chứa Authorization, session cookies hoặc body. Chỉ lưu fields cần thiết và scrub khi đưa vào CI artifacts. Khi cần chẩn đoán request lỗi, dùng request ID giả và response summary; không log nguyên bearer token.

## 23. Test matrix theo lớp và tình huống rủi ro

Để tránh bỏ sót các lỗi chỉ xảy ra tại Servlet container boundary, có thể lập ma trận tối thiểu trước khi triển khai dự án.

| Kịch bản | Mức test đề xuất | Assertions quan trọng |
|---|---|---|
| GET /ping | addContext + HTTP client | 200, body, Content-Type |
| URL mapping có /inventory | addContext hoặc addWebapp | Đúng context path; path sai trả 404 |
| Servlet annotation auto discovery | addWebapp | @WebServlet có hiệu lực |
| Filter order | addWebapp hoặc đăng ký Filter thật | Headers/log markers và request path |
| ServletContextListener init fail | addWebapp | Context không ready; cause được ghi |
| HttpSession 2 requests | addContext + cookie manager | State được duy trì |
| Session invalidate | addContext/addWebapp | Cookie cũ không còn state |
| Multipart file > limit | addWebapp hoặc mapping có multipart config | Từ chối, cleanup temp files |
| UTF-8 form input | HTTP client thực | Nội dung decode đúng |
| Authentication/authorization | App + security filter/realm thật | 401/403 và role-bound access |
| HTTPS và Secure cookie | HTTPS Connector + test CA | Handshake/flags đúng |
| HTTP/2 | HTTP/2 enabled Connector + client | Protocol version thực là HTTP/2 |
| Async timeout | Real Servlet async | Controlled timeout/error, không treo |
| WebSocket handshake | addWebapp + module WebSocket | 101, frames/close code phù hợp |
| JSP render | addWebapp + Jasper | JSP compile/render, không lộ source |
| JNDI DataSource | enableNaming + Context resource | Lookup và query DB thực |
| SQL transaction behavior | Tomcat + test database | Commit/rollback/constraint |
| WAR version mismatch | WAR addWebapp/container test | Startup/classloader theo package |
| Parallel test runs | Multiple Tomcat instances | Không va port/temp/global state |
| Connector shutdown | Fixture lifecycle test | Không còn listener hoặc leaked thread |
| Proxy forwarded headers | Proxy + Tomcat với RemoteIpValve | Tin header chỉ từ proxy trusted |
| Production TLS termination | E2E staging | Scheme/redirect/cookie ở ingress |
| Cluster failover | Nhiều Tomcat + LB | Session continuity, RPO/RTO |

**Ma trận là danh sách rủi ro cần lựa chọn, không bắt mọi service kiểm thử mọi công nghệ.** Một API không dùng WebSocket/JSP không cần xây cả hai suites. Ưu tiên tính năng có trong production và những lỗi đã từng xuất hiện.

### 23.1. Phân tầng smoke và deep tests

Các test đầu tiên cần rất nhanh:

1. Tomcat start/stop qua port ngẫu nhiên.
2. /health hoặc /ping trả 200.
3. Servlet mapping và UTF-8.
4. Filter/authorization case chính.
5. Session cookie case cơ bản nếu service dùng session.

Nhóm chạy sau có thể tốn thời gian hơn: WAR scanning/JSP, database container migrations, HTTPS/HTTP/2, proxy routing, fault injection và canary upgrade. Cần ghi nhãn các tests theo profile và tách điều kiện chạy trong CI để vừa có phản hồi nhanh vừa không bỏ trống rủi ro production.

## 24. Troubleshooting những lỗi thường gặp khi test nhúng Tomcat

### 24.1. Address already in use

Triệu chứng:

~~~text
java.net.BindException: Address already in use
~~~

Kiểm tra test có hardcode 8080/8443 hay không, Connector đã được tạo trước setPort chưa, process trước chưa dừng, hoặc parallel tests dùng chung port. Dùng setPort(0) trước getConnector(), đọc getLocalPort() sau startup. Không tự lấy “free port” bằng cách mở/đóng ServerSocket rồi gán cho Tomcat.

### 24.2. HTTP request bị Connection refused

Có thể Connector chưa bind (vì chỉ setPort nhưng không gọi getConnector), startup exception, request gửi sai port hoặc bind địa chỉ khác. Kiểm tra:

1. tomcat.start() hoàn tất thành công?
2. Connector đã được tạo và getLocalPort() > 0?
3. URI dùng đúng host/port, không phải giá trị cấu hình 0?
4. Có proxy environment variables làm Java HTTP client đi qua proxy không?
5. Test có gọi stop() trước khi request chạy xong không?

Không chèn sleep 5 giây vào mọi test nếu root cause là Connector chưa được tạo. Timeout dùng để phòng treo, không thay thế lifecycle readiness.

### 24.3. Servlet trả 404 dù đã addServlet

Nguyên nhân thường là chưa addServletMappingDecoded, đăng ký tên servlet không khớp hoặc context path khác:

~~~java
Tomcat.addServlet(context, "pingServlet", new PingServlet());
context.addServletMappingDecoded("/ping", "pingServlet");
~~~

Nếu Context là /inventory, URL phải là /inventory/ping. Nếu dùng annotation @WebServlet nhưng test tạo addContext không scan, cần đăng ký bằng code hoặc chuyển sang addWebapp để test annotations thật.

### 24.4. Annotation @WebServlet hoặc @WebFilter bị bỏ qua

Kiểm tra bạn có đang dùng addContext (programmatic, không có web.xml/SCI defaults) thay vì addWebapp không; kiểm tra artifact dependencies và annotation scanning exclusions. Đừng sửa test bằng cách gọi Servlet trực tiếp rồi khẳng định auto registration đã pass.

### 24.5. NoClassDefFoundError / ClassCastException với Servlet

Ví dụ class dùng javax.servlet.http.HttpServlet nhưng Tomcat 10.1 chờ jakarta.servlet.http.HttpServlet. Kiểm tra dependency tree và WAR, tránh trộn Tomcat 9/10 APIs hoặc libraries đã compile theo javax. Nếu đúng namespace mà vẫn lỗi, xem classloader scope, duplicate API jars và dependency convergence.

### 24.6. Context startup lỗi nhưng Tomcat port vẫn mở

Một Context có thể fail do ServletContextListener exception, web.xml, resource/JNDI hoặc missing class nhưng Connector vẫn phục vụ Context khác. Test phải kiểm tra **Context của ứng dụng** và endpoint cụ thể, không chỉ port accept TCP.

### 24.7. 500 vì không có JNDI resource

Embedded Tomcat không bật naming mặc định. Nếu code lookup java:comp/env/jdbc/Inventory mà fixture không gọi enableNaming và không định nghĩa NamingResources, lỗi là expected của test setup. Nhưng nếu production dùng JNDI, nên bổ sung đúng fixture resource thay vì mock lookup hoàn toàn ở integration test quan trọng.

### 24.8. Test JSP trả source text hoặc 404

Thiếu Jasper/tomcat-embed-jasper, thiếu default JSP servlet mapping hoặc webapp layout không đúng. addContext tối giản không đại diện cho WAR có JSP. Kiểm tra addWebapp, dependencies, WAR resources và JSP compilation logs. Không mở JSP source file như static resource để “kiểm thử”.

### 24.9. Session mất giữa hai requests

HTTP client có lưu/gửi cookie không? Context Path có đổi không? Cookie Secure bị chặn qua HTTP không? Hai requests có đi vào cùng Tomcat instance không? Có vô tình khởi tạo lại Context giữa requests? Check Set-Cookie metadata nhưng không log raw JSESSIONID. Không tuyên bố replication error khi test chỉ có một embedded server và không có LB.

### 24.10. Async request không bao giờ hoàn tất

Kiểm tra AsyncContext.complete, callback exceptions, timeout, asyncSupported, DispatcherType.ASYNC, executor shutdown, client timeout và response commit. Một test thực chờ vô hạn không giúp tìm lỗi: cần thread dump/stack trace trên test JVM, bounded timeouts và cleanup.

### 24.11. Multipart getPart thất bại

Kiểm tra Content-Type multipart/form-data với boundary, tên part, maxFileSize/maxRequestSize, temp directory writable và multipart configuration được gắn thực với Servlet registration. @MultipartConfig đặt trên class không nhất thiết được xử lý nếu bạn tạo Servlet object qua addContext mà không scan annotation.

### 24.12. Test chỉ fail trên CI

Thường do:

- CPU/disk chậm khiến startup hoặc request quá timeout.
- Parallel tests đụng filesystem/DB/global properties.
- Docker/Testcontainers daemon không có hoặc thiếu quyền.
- CI job memory limit quá thấp khi nhiều JVMs cùng chạy.
- Locale/timezone/encoding/line endings khác laptop.
- IPv4/IPv6/hostname resolution hoặc proxy env vars khác.
- Docker port publishing/network policy khác môi trường local.

Khắc phục theo bằng chứng: lưu startup logs, effective config, target URI (không secrets), JVM/OS/container version và test duration; tăng timeout hợp lý chỉ khi điều kiện CI bình thường cần nhiều thời gian, không phải để che lỗi deadlock.

### 24.13. Test suite treo sau khi đã báo assertions xong

Tomcat, custom executors, client threads, DB driver housekeepers hoặc WebSocket sessions có thể giữ các non-daemon threads. Kiểm tra thread dump, lifecycle stop/destroy, Context.destroy callbacks, HttpClient requests và scheduled tasks. Nếu một test fixture chỉ stop Tomcat nhưng app tự tạo thread không chịu dừng, phải sửa ownership/cleanup của ứng dụng.

### 24.14. Test pass nhưng production fail

Đây không nhất thiết là mâu thuẫn. Embedded setup có thể không dùng cùng server.xml, filters, ResourceLinks, ReverseProxy, WAR packaging, TLSHostConfig, JNDI, authentication Realm, database engine hoặc memory limits. Ghi rõ **những cấu hình đã được kiểm tra** và bổ sung một deployment/E2E test tại phần còn thiếu.

## 25. Case studies về giá trị của embedded integration tests

Tất cả case study sau là ví dụ minh họa; chúng không mô tả một incident đã xảy ra.

### 25.1. Case A — Servlet unit test pass, production 404

Một nhóm chỉ unit test doGet với mock HttpServletRequest; trong WAR, URL mapping trong web.xml lại là /items/*, còn client gọi /api/items.

**Embedded test tìm ra gì?** Khi addWebapp WAR và gửi GET /api/items, response=404. Test đủ sát mới phát hiện sai mapping; nếu dùng addContext và tự đăng ký mapping /api/items, test có thể **che** lỗi WAR. Giải pháp là sửa web.xml/config và giữ test WAR deployment cho endpoint.

### 25.2. Case B — Filter security không chạy với ASYNC dispatch

Ứng dụng có một Servlet async, Filter logging/security chỉ map REQUEST. Request vào ban đầu qua Filter nhưng async dispatch path không được xử lý theo kỳ vọng. Direct method test không cho thấy.

**Embedded test:** gửi HTTP request async và quan sát header/side effect/authorization ở mỗi dispatch. Sửa đúng dispatcher mapping và asyncSupported theo contract, không chỉ sửa Servlet business method.

### 25.3. Case C — Cookie Secure khiến localhost test mất session

App luôn gắn Secure cho JSESSIONID. Client integration dùng http://127.0.0.1 và không gửi lại cookie qua HTTP, khiến second request tạo session mới.

**Cách đọc đúng:** đây là security behavior, không nhất thiết là lỗi session manager. Kiểm thử local state ở môi trường cho phép HTTP với policy phù hợp; kiểm thử Secure cookie end-to-end qua HTTPS có test CA. Không bỏ Secure trong production chỉ để làm một test HTTP pass.

### 25.4. Case D — Một endpoint trả đúng 200 nhưng leak thread khi Context stop

Ứng dụng tạo ScheduledExecutorService trong ServletContextListener, không shutdown ở contextDestroyed. Mỗi JUnit test start/stop Tomcat, và sau 100 tests JVM còn nhiều threads.

**Embedded test:** assert lifecycle cleanup và đo background thread count trước/sau trong test riêng có giới hạn. Fix owner-managed shutdown/awaitTermination thay vì tăng test runner timeout. Đây cũng là lỗi có thể gây classloader leak khi redeploy WAR.

### 25.5. Case E — H2 xanh, PostgreSQL lỗi transaction

Repository test dùng H2, ứng dụng production PostgreSQL sử dụng JSONB và unique constraint/locking khác. Embedded HTTP test với H2 xanh nhưng database-backed endpoint lỗi trên PostgreSQL.

**Giải pháp:** giữ unit/repository tests nhanh với fake/H2 nếu hữu ích, thêm integration test với PostgreSQL Testcontainers, migrations và HTTP request thật. Một công nghệ được gắn vào JNDI đúng tên chưa chứng minh SQL engine tương thích.

### 25.6. Case F — Production WAR fail vì javax/jakarta mismatch

Ứng dụng migrate Tomcat 9→10.1, một library Filter vẫn compile với javax.servlet.Filter. Direct test đăng ký một Servlet mới dùng jakarta.servlet.* chạy đúng, nhưng addWebapp đầy đủ fail startup khi scan old Filter.

**Bài học:** cần kiểm thử đúng WAR và dependency tree, không chỉ core Servlet code. Không dùng shading/đổi package thủ công để che một dependency không tương thích mà chưa có test đầy đủ.

### 25.7. Case G — HTTP 200 trên Tomcat nhưng redirect sai ngoài proxy

Embedded test localhost HTTP cho thấy /login redirect đúng. Khi deploy sau Nginx TLS termination, app tạo URL http://internal-node:8080 vì không nhận scheme/host tin cậy.

**Phân lớp:** embedded test bình thường không bao phủ proxy. Thêm integration topology có Nginx/RemoteIpValve với forwarded headers được chuẩn hóa và E2E HTTPS test, kiểm tra Location và cookies. Không tin X-Forwarded-Proto trực tiếp từ Internet.

### 25.8. Case H — CI flaky do port 8080 và test order

Hai integration test classes cùng tạo Tomcat trên 8080 và dùng chung temporary work directory. Chạy riêng lẻ pass, chạy parallel lỗi BindException hoặc đọc session state của test trước.

**Fix:** port=0, @TempDir riêng, cookie jar riêng, DB schema/fixtures isolation, teardown chắc chắn; không chỉ retry thất bại ngẫu nhiên.

### 25.9. Case I — One test passes, request trên WAR không qua authentication filter

Developer dùng addContext rồi tự addServlet, không khai báo authentication Filter; test POST /orders trả 201. Trong WAR thật, deployment descriptor có Filter mapping /api/* hoặc Spring Security chain với role constraints.

**Giải pháp:** kiểm thử ít nhất một test addWebapp hoặc Spring Boot RANDOM_PORT với security chain thực, có anonymous và role-negative assertions; không khẳng định endpoint được bảo vệ chỉ vì business method hoạt động.

### 25.10. Case J — Test async timeout bị treo vĩnh viễn

Servlet gọi startAsync và chạy task trong pool nhưng quên complete khi catch exception. Integration HTTP client chờ mãi.

**Fix:** finite request/async timeout, AsyncListener với xử lý timeout/error, finally cleanup, test fault injection vào worker task và xác minh response/metrics. Không chỉ tăng timeout 5s→60s rồi bỏ qua nguyên nhân.

## 26. Bài thực hành có kiểm soát: từ một Servlet đến WAR test

Bài thực hành dành cho repository hoặc máy staging được cấp phép. Không thay WAR đang phục vụ production, không dùng dữ liệu người dùng thật và không mở ports test ra Internet.

### 26.1. Lab A — Servlet cơ bản chạy qua HTTP

**Chuẩn bị:** Java 17, Maven, JUnit Jupiter 5, Tomcat embed core 10.1, một thư mục test riêng và HTTP client của JDK. Có thể dùng đoạn code ở mục 5 làm điểm khởi đầu.

**Các bước:**

1. Tạo JUnit class EmbeddedTomcatIT với @TempDir.
2. Gọi setBaseDir, setPort(0), getConnector trước start().
3. Tạo root Context, đăng ký Ping Servlet và mapping /ping.
4. Bắt đầu Tomcat, lấy actualPort và xây URL localhost.
5. Gửi HTTP GET và assert status=200, body=pong, Content-Type.
6. Gửi GET /not-found và assert status không phải 200, thông thường 404 theo app config.
7. Dừng Tomcat trong @AfterEach, xác nhận suite kết thúc không giữ process.

**PASS:** request thật đi qua Connector, test tự quản lý port/workdir và chạy lại nhiều lần không va chạm. **FAIL:** test chỉ mock doGet, hardcode 8080, không teardown hoặc không kiểm tra HTTP outcome.

### 26.2. Lab B — non-root Context và URL mapping

Tạo Context /inventory với Servlet /ping và gửi:

~~~text
GET /inventory/ping  -> kỳ vọng 200
GET /ping            -> kỳ vọng 404 nếu không có root app tương ứng
~~~

Kiểm tra không nhầm Context path với Servlet mapping. Test này nên được giữ khi application context root khác giữa local/staging/prod, vì đây là nguồn lỗi phổ biến sau deploy.

### 26.3. Lab C — cookie session

Đăng ký CounterServlet ở mục 9, dùng CookieManager:

1. Client A request lần một nhận body=1.
2. Client A request lần hai nhận body=2.
3. Client B với cookie store khác request lần một nhận body=1.
4. Thực hiện logout/invalidate ở endpoint thử và xác minh state cũ không còn.

Trong toàn bộ test, không ghi raw session cookie vào logs. Nếu cần đối chiếu, dùng marker không phải credential hoặc chỉ assert sự tồn tại/attributes của Set-Cookie.

### 26.4. Lab D — Filter và listener bằng WAR

Đóng gói một WAR nhỏ có:

- web.xml hoặc @WebServlet mapping theo framework.
- Filter đặt request marker header và kiểm tra authentication.
- ServletContextListener tạo/đóng một resource giả.
- Một endpoint GET /api/ping.

Deploy bằng addWebapp, gửi request có và không có auth; kiểm tra response. Dừng Context và xác minh listener đã cleanup. Nếu dùng addContext tự đăng ký mọi thứ, **không được coi đây là bài test WAR discovery**.

### 26.5. Lab E — request body và multipart

Thực hiện hai request:

- Một JSON hoặc multipart payload nhỏ hợp lệ.
- Một payload vượt giới hạn được cấu hình trong app/MultipartConfig/Connector.

Kiểm tra status contract, thời gian phản hồi có giới hạn, temp file cleanup và không có thông tin nhạy cảm trong error body. Không tạo file dung lượng nhiều GiB chỉ để quan sát lỗi, vì điều đó dễ làm đầy disk CI.

### 26.6. Lab F — database thật có migration

Sử dụng PostgreSQL test instance/Testcontainers khi môi trường hỗ trợ:

1. Khởi tạo schema/migration theo cùng tool production.
2. Gắn DataSource bằng Spring config hoặc Tomcat JNDI nếu production dùng JNDI.
3. Gửi HTTP POST tạo resource test.
4. Kiểm tra status, response ID và DB row/constraint.
5. Thử duplicate key để xác minh 409/4xx hoặc policy lỗi tương ứng.
6. Dọn dữ liệu và đóng pool/container sau test.

Đừng dùng @Transactional ở test method làm phương tiện cleanup duy nhất cho transaction server xử lý ở HTTP thread khác.

### 26.7. Lab G — startup failure

Tạo một WAR test cố ý thiếu resource (trên staging), hoặc ServletContextListener ném exception đã được kiểm soát. Kiểm tra:

- Startup logs có root cause.
- Context không được xem như ready.
- Test fail rõ thay vì chỉ kiểm tra rằng Connector port mở.
- Teardown vẫn dừng Tomcat và dọn workdir.

Đây là ca quan trọng để phát hiện “Tomcat process còn sống nhưng application startup fail”.

### 26.8. Lab H — test leak sau nhiều lần start/stop

Chạy lại fixture nhiều lần với một app có scheduler/executor được quản lý đúng lifecycle. Đo thread count/number of open connections và nếu cần classloader retention qua profiler/JFR. Dừng test trước khi làm runner cạn RAM hoặc threads. Nếu số thread background tăng không trở về baseline tương đối, phân tích owner/callbacks thay vì tăng worker CPU timeout.

### 26.9. Lab I — deployment version compatibility

Tạo WAR v1 và v2 với thay đổi Filter/Servlet mapping hoặc session DTO (trên staging). Deploy lần lượt trên Tomcat cô lập, kiểm tra:

- Both versions start đúng Context khi chạy đơn lẻ.
- v2 không phụ thuộc vào class chỉ tồn tại trong test classpath.
- Nếu rolling deployment quan trọng, session schema/cookies vẫn tương thích theo contract.
- Không có classloader/JDBC driver threads giữ lại sau undeploy.

Nếu production chạy nhiều nodes, thêm bài test riêng cho rolling upgrade qua LB; một embedded instance không thể tự kiểm tra distributed failover.

## 27. Runbook khi test integration thất bại

### 27.1. Ba câu hỏi đầu tiên

1. **Server có khởi động không?** Kiểm tra LifecycleException, Context state, actual bound port, startup logs.
2. **Request có đi vào đúng application không?** Kiểm tra Host, Context path, Servlet mapping, filters, HTTP method và URI.
3. **Lỗi đến từ đâu?** Connector/protocol, Servlet/filter, framework, JNDI/DB, external dependency hay test harness?

Không thay nhiều cấu hình cùng lúc. Ghi hypothesis và bằng chứng, sửa đúng tầng.

### 27.2. Checklist khi request timeout

~~~mermaid
flowchart TD
    A[HTTP request timeout] --> B{Tomcat started và port bound?}
    B -->|Không| C[Startup cause / Connector / port]
    B -->|Có| D{Request tới đúng Context?}
    D -->|Không| E[Host/path/mapping/proxy]
    D -->|Có| F{Threads hoặc downstream đang chờ?}
    F -->|Có| G[Thread dump / pool / DB / stub timing]
    F -->|Không| H[Async complete / response streaming / client handling]
    G --> I[Giảm dependency, sửa timeout và cleanup]
    H --> I
~~~

Nếu request chỉ fail dưới CI load, kiểm tra CPU/memory/pids/quota của runner và đồng thời xác định có deadlock/queuing hay không. Không dùng Thread.sleep cho mọi request để “chờ Tomcat ổn định” mà không kiểm tra startup readiness.

### 27.3. Logs cần giữ

Ghi lại các thông tin đủ tái hiện:

| Trường | Ví dụ |
|---|---|
| Test class/method | EmbeddedTomcatIT.requestGoesThroughRealHttpConnector |
| Tomcat/JDK version | 10.1.x / Java 17 |
| Mode | addContext, addWebapp hoặc Spring Boot RANDOM_PORT |
| HTTP target | Loopback host + actual port + context path |
| HTTP outcome | Status, content type, error body tóm tắt |
| Context state | Started / failed |
| Exceptions | Root cause và nơi xảy ra, đã scrub secrets |
| Environment | OS, CI runner limits, test profile |
| Resource cleanup | Stop/destroy errors, leftover threads |

Không ghi session ID, auth token hoặc database credentials. Các log lỗi có thể chứa JNDI URL, SQL hoặc environment details; bảo vệ report artifacts theo quyền truy cập.

### 27.4. Thử lại và phân loại flaky test

Một test fail một lần rồi pass khi rerun có thể là timing/port/race; không tự coi là noise. Phân loại:

- **Nondeterministic app state:** shared cache, static counters, DB fixtures.
- **Lifecycle race:** request trước khi app/Context sẵn sàng, async task sau teardown.
- **Environment:** port, network namespace, Docker/CI memory.
- **Time assumptions:** timeout/sleep quá sát, clock/timezone, DST.
- **External dependency:** không mock/stub đúng hoặc môi trường staging không ổn định.

Giải pháp là thêm synchronization, resource isolation và observability đúng tầng. Dùng fixed seed cho dữ liệu random khi cần tái hiện, nhưng không dùng fixed session IDs hay security tokens trong hệ thống công khai.

### 27.5. Tiêu chí “đã sửa”

Một fix chỉ nên được coi là có giá trị khi:

1. Failure có thể tái hiện trước khi sửa (hoặc có bằng chứng tương ứng).
2. Sau sửa, test có assertion kiểm tra behavior gây lỗi.
3. Test chạy lại và trong suite/CI không còn thất bại ở điều kiện tương đương.
4. Teardown và resource usage không tạo regression.
5. Nếu nguyên nhân liên quan production config, có thêm test ở tầng triển khai thực.

## 28. Những nhầm lẫn cần tránh

**“Dùng @WebServlet trong addContext sẽ luôn tự động đăng ký Servlet.”** Không. addContext là programmatic; cần register mapping rõ hoặc dùng addWebapp để test deployment discovery.

**“setPort(0) xong Tomcat đã tự mở Connector.”** Không nhất thiết; Tomcat embedded API chỉ tạo default Connector khi getConnector được gọi.

**“Port=0 nghĩa là server đang lắng nghe cổng 0.”** Không. OS chọn port thực, đọc Connector.getLocalPort sau khi bind.

**“Đã có HTTP response 200 thì Context khởi động đầy đủ.”** Có thể request vào Context khác/default handler. Cần kiểm tra đúng app endpoint và startup errors.

**“MockMvc là HTTP integration test với Tomcat.”** Không. MockMvc thường không mở một Tomcat HTTP socket.

**“Spring Boot RANDOM_PORT luôn dùng Tomcat.”** Không nếu ứng dụng đổi sang Jetty/Undertow hoặc reactive server khác.

**“addContext ping test pass nghĩa là WAR production deploy được.”** Không. Web.xml, fragments, classloading và provided dependencies chưa được kiểm thử đầy đủ.

**“Tomcat embedded có sẵn mọi JNDI resource.”** Không. Embedded naming mặc định bị tắt và resources phải được cấu hình.

**“Java Servlet chuyển sang jakarta thì DataSource phải là jakarta.sql.DataSource.”** Không. javax.sql.DataSource vẫn là Java SE API.

**“@MultipartConfig sẽ luôn được áp khi tự đăng ký một Servlet instance.”** Không chắc với addContext không scan annotations; cần đăng ký multipart config chính xác hoặc test bằng addWebapp.

**“JSP là một file text; đọc được file nghĩa là render được.”** Không. Jasper/JSP compilation và Context mapping cần chạy thực.

**“Một HttpClient không có CookieManager vẫn tự duy trì HttpSession.”** Không nên giả định; cấu hình cookie handler hoặc truyền cookie đúng theo test policy.

**“Cookie Secure không gửi qua localhost HTTP là lỗi Tomcat.”** Không. Đây thường là behavior bảo mật mong đợi.

**“HTTP/2 server pass vì client GET trả 200.”** Client có thể fallback HTTP/1.1. Phải kiểm tra negotiated response version.

**“Test 401 chứng minh mọi role được bảo vệ.”** Không. Cần kiểm tra cả authenticated-but-forbidden và authorization theo resource.

**“Test @Transactional sẽ tự rollback dữ liệu do HTTP request tạo.”** Không khi request được server xử lý trong transaction/thread khác.

**“Port ngẫu nhiên làm mọi parallel tests độc lập.”** Không. Global properties, temp directories, DB fixtures và static state vẫn có thể chia sẻ.

**“Failsafe có nghĩa test nào lỗi thì build sẽ tự cleanup Tomcat.”** Plugin quản lý build phases, không thay thế fixture teardown của app.

**“Một ca test đơn giản với 10 requests là performance benchmark.”** Không. Benchmark cần warm-up, phân phối tải, latency histograms và môi trường tài nguyên được kiểm soát.

**“Nếu test CI flaky, chỉ cần tăng timeout.”** Timeout có thể giảm false failures nhưng không chữa shared state/races/leaks hoặc startup errors.

**“Embedded test đủ thay thế TLS/proxy/E2E.”** Không. Những thành phần ngoài JVM phải có test tương ứng.

**“Server stop() là chắc chắn không còn non-daemon thread.”** Application có thể tự tạo workers/clients mà chưa đóng, gây test JVM treo.

## 29. Checklist kiểm thử tích hợp Tomcat nhúng

### 29.1. Test scope và độ trung thực

- [ ] Xác định rõ test là unit, mock web, embedded HTTP, WAR deployment hay E2E.
- [ ] Không gọi mock Servlet method test là Tomcat integration.
- [ ] Chọn addContext cho programmatic mapping hoặc addWebapp để kiểm tra artifact/descriptor phù hợp.
- [ ] Các tính năng cần kiểm tra thật (web.xml, filters, SCI, listeners, JSP, WebSocket) có setup tương ứng.
- [ ] Nếu production dùng standalone Tomcat, có ít nhất một test deploy WAR vào container tương thích.
- [ ] Nếu ứng dụng dùng Spring Boot RANDOM_PORT, đã xác minh web server được chọn thực sự là Tomcat.
- [ ] Đã xác định những giới hạn ngoài phạm vi: Nginx/LB, TLS termination, cluster, OS/cgroup.

### 29.2. Version, build và dependencies

- [ ] Tomcat embed modules dùng phiên bản tương thích đồng nhất.
- [ ] Code dùng jakarta.servlet.* trên Tomcat 10.1; không trộn javax.servlet.* cũ.
- [ ] Java/JUnit/Maven/Gradle versions phù hợp toolchain thực tế.
- [ ] Dependencies test, provided, runtime của Servlet API và WAR được khai báo đúng.
- [ ] Nếu cần JSP có Jasper tương ứng; nếu cần WebSocket có module/client cần thiết.
- [ ] Test runners khám phá đúng *Test/*IT; số tests executed không bằng 0.
- [ ] Maven Failsafe được gắn vào integration-test và verify, CI gọi phase phù hợp.
- [ ] WAR cuối được kiểm thử theo artifact sẽ release, không chỉ dùng source/test classpath.

### 29.3. Embedded lifecycle và isolation

- [ ] setBaseDir dùng thư mục tạm được cấp riêng, có quyền phù hợp.
- [ ] Port=0 đặt trước khi tạo Connector, actualPort lấy sau khi start.
- [ ] Connector bind vào loopback/private network khi phù hợp.
- [ ] Root/non-root Context URL được xây chính xác.
- [ ] Tests có connect/request/deadline timeouts hữu hạn.
- [ ] Không gọi await() trong main test setup gây block vô hạn.
- [ ] @AfterEach/finally gọi stop/destroy ngay cả khi assertion fail.
- [ ] Dọn background tasks, client connections, WebSocket sessions và DB resources.
- [ ] Không chia sẻ CookieManager, static state, file paths hoặc schemas ngoài ý muốn.
- [ ] Tests sử dụng System properties/JVM-global config được tách khỏi parallel tests nếu cần.
- [ ] Không còn leaked threads/sockets sau repeated start/stop.

### 29.4. HTTP behavior

- [ ] Happy path assert status, Content-Type, body/schema, không chỉ HTTP 200.
- [ ] Negative tests gồm invalid method/body/path/auth và đúng error contract.
- [ ] UTF-8, form parameters, query encoding và path normalization được thử.
- [ ] Filter chain và DispatcherType REQUEST/ASYNC/ERROR được kiểm tra khi dùng.
- [ ] ServletContextListener init/destroy thực thi và cleanup.
- [ ] Session cookie giữ state qua requests, client độc lập có state độc lập.
- [ ] Logout/ID rotation và cookie security flags được test theo policy.
- [ ] Multipart file-size/request-size limits và temp-file cleanup được xác minh.
- [ ] Async completion/error/timeout không giữ request vô hạn.
- [ ] Nếu cần, WebSocket handshake/frames/close và JSP compilation được test.

### 29.5. Dependencies và security

- [ ] Database đã chọn đúng mức: fake, H2 hay engine thật, theo mục tiêu test.
- [ ] Nếu production dùng Tomcat JNDI, test phù hợp có enableNaming và NamingResources.
- [ ] Application cần database migration/constraints có integration test với DB engine phù hợp.
- [ ] Có cleanup dữ liệu do server HTTP threads commit, không dựa mù vào test @Transactional.
- [ ] External APIs được stub trong test không có quyền gọi production.
- [ ] Authentication 401 và authorization 403 được kiểm tra riêng.
- [ ] Không có raw password/token/JSESSIONID trong logs và reports.
- [ ] HTTPS/TLS tests xác minh certificate trust khi đây là mục tiêu test.
- [ ] Forwarded headers/RemoteIpValve chỉ tin nguồn proxy được cấu hình cho phép.
- [ ] Không mở test Connector, JMX hoặc DB port công khai.
- [ ] Test data và secrets được quản lý theo quyền, retention và cleanup.

### 29.6. CI, khả năng tái hiện và vận hành

- [ ] CI runner có giới hạn CPU/RAM/disk đủ cho số Tomcat instances/forks dự kiến.
- [ ] Parallel tests dùng ports/directory/DB namespaces độc lập.
- [ ] Startup/teardown logs đủ để phân biệt Context failure và Connector failure.
- [ ] Có timeout hợp lý, không chờ sleep cứng thay readiness.
- [ ] Failing cases có request ID giả, endpoint/method, server version, cause và cleanup evidence.
- [ ] Negative/security/failed startup tests không bị skip để giữ pipeline xanh.
- [ ] Các tests flaky được phân loại và sửa race/isolation thay vì retry vô hạn.
- [ ] CI reports ghi rõ số tests chạy và nhóm nào fail.
- [ ] Mỗi thay đổi Tomcat/framework/JDK hoặc WAR packaging đều có smoke regression tương ứng.
- [ ] Không dùng kết quả integration test đơn lẻ thay load test và staging E2E.

## 30. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 — Tomcat embedded API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/startup/Tomcat.html): phương thức setBaseDir, setPort, getConnector, addContext, addWebapp, addServlet, start/stop/destroy và enableNaming.
- [Apache Tomcat 10.1 — Connector API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/connector/Connector.html): getLocalPort, getPort, setProperty và HTTP Connector lifecycle.
- [Apache Tomcat 10.1 — Context API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/Context.html): web application context, servlet mapping, resources và lifecycle.
- [Apache Tomcat 10.1 — Application Developer's Guide](https://tomcat.apache.org/tomcat-10.1-doc/appdev/index.html): webapp layout, deployment và các khái niệm Servlet container.
- [Apache Tomcat 10.1 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): HTTP parsing, connection, timeout và giới hạn tài nguyên.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context lifecycle, docBase, web resources và configuration.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): WEB-INF/classes, WEB-INF/lib, Common/Webapp classloader và dependency conflicts.
- [Apache Tomcat 10.1 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): Resource configuration và Java SE javax.sql.DataSource.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): bảo mật container, quyền access và production settings.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): request/response, filters, listeners, session, multipart và async processing.
- [Jakarta Servlet 6.0 — API Javadoc](https://jakarta.ee/specifications/servlet/6.0/apidocs/): HttpServlet, HttpSession, AsyncContext và Servlet registration.
- [Java SE 17 — HttpClient API](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html): Java HTTP client, CookieHandler, timeouts và protocol versions.
- [JUnit 5 User Guide](https://docs.junit.org/5.12.2/user-guide/): JUnit Jupiter, @Test, @BeforeEach, @AfterEach, @TempDir và test lifecycle.
- [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): integration-test/verify goals và Maven build lifecycle.
- [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/index.html): vai trò Failsafe so với Surefire, reporting và cleanup phases.
- [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html): MOCK/RANDOM_PORT, web server tests và HTTP test clients; chú ý API/packages khác theo Boot version.
- [Testcontainers for Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): database testing với PostgreSQL container, JDBC connectivity và lifecycle.
- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): tách test suites và chạy integration tests trên Gradle.
- [OWASP — Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/): các ca kiểm thử authentication, session management và access control.

Các ví dụ lập trình trong bài minh họa Tomcat 10.1, Jakarta Servlet 6.0, Java 17, JUnit Jupiter 5 và Spring Boot 3.x khi nêu rõ. Cần thống nhất theo **dependency tree và artifact thực tế**; một module chạy Spring Boot 4 hoặc Tomcat 11 có thể có package/API test khác. Ví dụ chỉ là kiến thức để áp dụng và chưa được biên dịch/thực thi trong chính nội dung tài liệu; không xem các snippet như bằng chứng môi trường dự án đã chạy thử. Khi triển khai production, phải bổ sung kiểm thử config/proxy/TLS/JNDI/database và bảo mật tương đương môi trường thật.

**Kết luận:** Kiểm thử tích hợp với Tomcat nhúng giúp chạy ứng dụng qua **Servlet container và HTTP Connector thật** ngay trong JUnit hoặc framework test, phát hiện lỗi mapping, Filter, session, async, encoding, multipart và lifecycle mà mocks đơn thuần khó phản ánh. Cần chọn addContext cho một ca nhỏ hoặc addWebapp/RANDOM_PORT cho webapp đầy đủ, cấp port ngẫu nhiên và base directory cô lập, gửi request thật, assert contract và teardown chắc chắn. Tuy nhiên embedded tests không thay thế WAR deployment, database engine, reverse proxy, production TLS hay cluster failover; một chiến lược chất lượng kết hợp các lớp kiểm thử theo rủi ro sẽ vừa nhanh, vừa có bằng chứng sát production, vừa giảm sự cố khi phát hành.
