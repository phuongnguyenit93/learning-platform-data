# Kiểm thử Servlet bằng mock và bằng Tomcat thực

Một `HttpServlet` có thể vượt qua hàng trăm unit tests nhưng vẫn lỗi khi chạy dưới Apache Tomcat: sai servlet mapping, filter không được gọi, `JSESSIONID` thiếu thuộc tính cookie, lỗi decode tham số UTF-8, response bị commit quá sớm, `sendError` không kích hoạt error page như tưởng tượng hoặc asynchronous request timeout khác mô phỏng. Ngược lại, chỉ chạy một bộ end-to-end tests qua HTTP thật sẽ chậm, khó phân tích nguyên nhân và không bao phủ đủ các nhánh xử lý nhỏ.

Giải pháp là phân tầng kiểm thử: **mock Servlet API để kiểm tra logic nhanh và có kiểm soát**, rồi **khởi chạy một Tomcat thật để xác minh những hành vi do Servlet container, Connector, network và lifecycle quyết định**. Hai loại test bổ sung cho nhau; không loại nào thay thế hoàn toàn loại còn lại.

Bài thuộc chương **Kiểm thử** của module học kiến trúc và vận hành Apache Tomcat cho ứng dụng Java web. Các ví dụ chính dùng **Java 17+, Jakarta Servlet 6.0, Tomcat 10.1 và JUnit Jupiter**. Phần mock sử dụng `spring-test` tương thích Spring Framework 6.x; phần chạy thật sử dụng `tomcat-embed-core` và JDK `HttpClient`. Nội dung cũng phân biệt Spring MVC `MockMvc`, Spring Boot `@SpringBootTest` và test WAR trên Tomcat độc lập.

> **Nguyên tắc:** Mock test chứng minh **code của bạn phản ứng thế nào với dữ liệu bạn cấp vào mock**. Integration test trên Tomcat chứng minh **container thực sự tạo request, chọn mapping, chạy filter, quản lý session, serialize HTTP response và thực thi lifecycle như thế nào**. Nếu behavior thuộc về Connector hoặc Tomcat runtime, hãy có ít nhất một test qua HTTP thật.

## 1. Vì sao phải kiểm thử ở nhiều tầng?

~~~mermaid
flowchart TD
    C["Đặc tả HTTP / Servlet contract"] --> U["Unit: logic và helper thuần Java"]
    C --> M["Servlet mock: HttpServletRequest/Response giả"]
    C --> R["Real Tomcat: HTTP qua TCP Connector"]
    C --> E["Environment test: proxy + WAR + DB/TLS"]
    U --> F["Fast feedback"]
    M --> F
    R --> I["Container integration evidence"]
    E --> P["Production-like evidence"]
~~~

Mỗi tầng trả lời một câu hỏi:

| Tầng | Chạy Tomcat thực? | Xác minh tốt nhất |
|---|---|---|
| Unit test thuần Java | Không | Business rules, validation, formatting |
| Servlet mock test | Không | `doGet/doPost`, status, headers, response body, lời gọi dependency |
| Filter/Servlet mocks có chain | Không | Branch của Filter, mock session/cookie flow |
| Spring MVC `MockMvc` | Không | Controller mapping, validation, MVC exception handling |
| Embedded Tomcat HTTP integration | **Có** | Servlet mapping, dispatch, cookie, session, filter order, network, container behavior |
| Tomcat độc lập với WAR | **Có** | `web.xml`, annotations/initializer, WAR structure, external `server.xml`/JNDI/TLS |
| End-to-end qua proxy | **Có** | HTTPS, forwarded headers, LB routing, security, public URL behavior |

Bắt đầu từ test rẻ nhất có thể chứng minh requirement, nhưng **nâng lên test thực** cho những giả thuyết không thể được kiểm chứng bằng mock.

## 2. Những giới hạn không thể bỏ qua của mock

Mock request không phải socket; mock response không phải TCP stream. Nhiều framework test lưu giá trị trong memory mà không mở port.

| Hiện tượng | Mock trực tiếp có thể kiểm tra? | Tomcat thực cần để kiểm chứng |
|---|---|---|
| Tham số input và nhánh validation | Có | Dùng thêm một smoke test HTTP |
| `response.setStatus`, header, content body | Có | Header serialization và protocol details |
| `Filter.doFilter` gọi tiếp hay dừng | Có, nếu tự dựng chain | Filter mapping/order theo deployment |
| Session attributes trong một object giả | Có | `Set-Cookie`, tracking, expiry và persistence |
| Context path, servlet mapping | Mock chỉ biết giá trị bạn set | Container mapping thực tế |
| URL encoding/path normalization | Có thể mock một số bước | Connector parsing và Servlet mapping thật |
| `sendError` ghi status | Có | Error-page dispatch/Valve thực |
| Async dispatch/lifecycle | Có thể mô phỏng một số callbacks | Thread/container timeout, redispatch thực |
| MIME/default servlet/JSP | Mock không khởi động container | Tomcat defaults, JSP engine, welcome files |
| TLS/cipher/HTTP/2/keep-alive | Không | Live Connector/proxy test |
| Max headers/size, slow clients | Không | Connector/network/OS test |
| WAR classloader/JNDI/redeploy | Không | Container thực hoặc WAR deployment |

**Không nói rằng “100% mock coverage = Tomcat production ready”.** Đó chỉ là coverage của logic test đã mô phỏng.

## 3. Xác định contract trước khi viết test

Giả sử ứng dụng cung cấp:

~~~text
GET /lab/hello?name=Lan

200 OK
Content-Type: text/plain;charset=UTF-8
Cache-Control: no-store

Xin chào, Lan
~~~

Khi thiếu `name` hoặc chuỗi toàn khoảng trắng:

~~~text
GET /lab/hello

400 Bad Request
Content-Type: text/plain;charset=UTF-8

Thiếu tên hợp lệ
~~~

Khi `name` dài hơn 40 ký tự Unicode code points, trả 400 với thông báo rõ. Chúng ta sẽ dùng một Servlet không phụ thuộc DB để minh họa. Trong ứng dụng thật, business logic nên được tách khỏi Servlet để unit test riêng.

### 3.1. Test cases theo contract

| ID | Input | Expected |
|---|---|---|
| H01 | `name=Lan` | 200, đúng body UTF-8 |
| H02 | Thiếu `name` | 400, thông báo validation |
| H03 | `name=   ` | 400 |
| H04 | `name=An%20Binh` | 200, đúng khoảng trắng |
| H05 | `name=Đức` mã hóa UTF-8 | 200, body UTF-8 |
| H06 | 41 code points | 400 |
| H07 | Method POST không được override | 405 theo `HttpServlet` |
| H08 | Context `/lab` mapping `/hello` | Match đúng ở Tomcat thực |
| H09 | Response header `Cache-Control` | Có trên HTTP response thực |

Tách rõ **hợp đồng nội dung**, **Servlet method semantics** và **container routing** để chọn test layer thích hợp.

## 4. Servlet minh họa có thể chạy trên Tomcat 10.1

~~~java
package com.example.lab;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

public final class GreetingServlet extends HttpServlet {

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        response.setCharacterEncoding("UTF-8");
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");

        String name = request.getParameter("name");

        if (name == null || name.isBlank()) {
            response.setStatus(HttpServletResponse.SC_BAD_REQUEST);
            response.getWriter().write("Thiếu tên hợp lệ");
            return;
        }

        if (name.codePointCount(0, name.length()) > 40) {
            response.setStatus(HttpServletResponse.SC_BAD_REQUEST);
            response.getWriter().write("Tên quá dài");
            return;
        }

        response.setStatus(HttpServletResponse.SC_OK);
        response.getWriter().write("Xin chào, " + name);
    }
}
~~~

Trong ví dụ:

- Servlet chỉ override `doGet`. `HttpServlet.service` sẽ dispatch theo HTTP method; POST mặc định không được hỗ trợ.
- `setCharacterEncoding` và `setContentType` được gọi **trước** `getWriter`.
- `name.codePointCount` giới hạn Unicode code points thay vì độ dài UTF-16 code units; điều này không tự giải quyết normalization/visual length.
- Output là `text/plain`, không phải HTML: dữ liệu input không được đưa thẳng vào HTML template.
- Không log tên/PII, token hoặc raw query string.
- Servlet không lưu state mutable trong instance fields, giúp tránh race giữa nhiều request threads.

### 4.1. Vì sao không test chỉ bằng doGet trực tiếp?

`doGet` là `protected`; một test cùng package có thể gọi nó nhưng sẽ **bỏ qua dispatch của `HttpServlet.service`**. Với Servlet contract, nên dùng `servlet.service(request,response)` để kiểm tra method routing ở mức mock, và thêm live HTTP test cho Connector/mapping.

## 5. Dependency và môi trường test

Nếu dùng Maven, thống nhất versions bằng BOM/dependency management của dự án. Các artifacts thường cần:

| Artifact | Scope điển hình | Công dụng |
|---|---|---|
| `jakarta.servlet:jakarta.servlet-api` | `provided` cho WAR external | Compile Servlet 6.0 API |
| `org.junit.jupiter:junit-jupiter` | `test` | Assertions, `@Test`, fixtures |
| `org.springframework:spring-test` | `test` | `MockHttpServletRequest/Response` và utilities |
| `org.mockito:mockito-core` | `test` | Stubs/verifications theo interface |
| `org.apache.tomcat.embed:tomcat-embed-core` | `test` khi tự dựng live Tomcat | Embedded Tomcat API và Connector |
| `spring-boot-starter-test` | `test` trong Boot project | Bộ dependencies theo Boot version |

Với **Tomcat 10.1**, application dùng `jakarta.servlet.*`, không phải `javax.servlet.*` của Tomcat 9. Spring Framework 6.x Servlet mocks dựa trên Servlet 6.0; Spring 7.x mocks dùng Servlet 6.1, nên không ghép tùy tiện với Servlet API 6.0.

Ví dụ Maven dependencies **khi dự án có BOM cung cấp version**:

~~~xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <scope>provided</scope>
    </dependency>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework</groupId>
        <artifactId>spring-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-core</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.apache.tomcat.embed</groupId>
        <artifactId>tomcat-embed-core</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Nếu **không có BOM/dependencyManagement**, phải khai báo `version` chính xác cho từng artifact. Tomcat embedded test nên cùng major/minor (và lý tưởng cùng patch) với Tomcat đang target. Không trộn `javax.servlet-api` và `jakarta.servlet-api` trong classpath của cùng Servlet test.

## 6. Mock trực tiếp bằng Spring Servlet test utilities

Spring `spring-test` cung cấp các object giả lập, không cần khởi động Tomcat.

~~~java
package com.example.lab;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServletMockTest {

    private final GreetingServlet servlet =
        new GreetingServlet();

    @Test
    void returnsGreetingForValidName() throws Exception {
        var request =
            new MockHttpServletRequest("GET", "/hello");
        request.setParameter("name", "Lan");

        var response = new MockHttpServletResponse();

        servlet.service(request, response);

        assertEquals(200, response.getStatus());
        assertEquals("no-store",
            response.getHeader("Cache-Control"));
        assertEquals("UTF-8", response.getCharacterEncoding());
        assertEquals("Xin chào, Lan",
            response.getContentAsString(StandardCharsets.UTF_8));
    }

    @Test
    void rejectsMissingName() throws Exception {
        var request =
            new MockHttpServletRequest("GET", "/hello");
        var response = new MockHttpServletResponse();

        servlet.service(request, response);

        assertEquals(400, response.getStatus());
        assertEquals("Thiếu tên hợp lệ",
            response.getContentAsString(StandardCharsets.UTF_8));
    }
}
~~~

### 6.1. Vì sao test chạy nhanh?

Không có TCP, HTTP parser, ThreadPool, ServletContext thật hoặc WAR deployment. Mock request được tạo sẵn với method/URI/parameters mà test cung cấp, rồi `HttpServlet.service` được gọi trực tiếp.

Điều này tốt cho branching/validation nhưng không thể chứng minh `/lab/hello` thực sự được Tomcat map tới Servlet.

### 6.2. Lưu ý khi Servlet cần lifecycle

Ví dụ Servlet dùng `getServletConfig()`, `getInitParameter()` hoặc `getServletContext()`. Test phải mô phỏng `init` bằng `MockServletConfig`/`MockServletContext`:

~~~java
var context = new org.springframework.mock.web.MockServletContext();
var config = new org.springframework.mock.web.MockServletConfig(
    context, "greeting");
var servlet = new GreetingServlet();
servlet.init(config);

// service(...) tại đây; cuối cùng servlet.destroy() nếu cần.
~~~

Tuy vậy, giả lập `init` không thay container deployment lifecycle thực (load-on-startup, listeners, scanning, destroy order). Những hành vi đó cần live Tomcat tests.

## 7. Tests cho boundary, Unicode và HTTP method

Các nhánh quan trọng không chỉ có happy path.

~~~java
@Test
void rejectsBlankName() throws Exception {
    var request = new MockHttpServletRequest("GET", "/hello");
    request.setParameter("name", "   ");
    var response = new MockHttpServletResponse();

    new GreetingServlet().service(request, response);

    assertEquals(400, response.getStatus());
}

@Test
void acceptsVietnameseUnicode() throws Exception {
    var request = new MockHttpServletRequest("GET", "/hello");
    request.setParameter("name", "Đức");
    var response = new MockHttpServletResponse();

    new GreetingServlet().service(request, response);

    assertEquals("Xin chào, Đức",
        response.getContentAsString(StandardCharsets.UTF_8));
}

@Test
void rejectsMoreThanFortyCodePoints() throws Exception {
    var request = new MockHttpServletRequest("GET", "/hello");
    request.setParameter("name", "a".repeat(41));
    var response = new MockHttpServletResponse();

    new GreetingServlet().service(request, response);

    assertEquals(400, response.getStatus());
    assertEquals("Tên quá dài",
        response.getContentAsString(StandardCharsets.UTF_8));
}

@Test
void rejectsPostByDefault() throws Exception {
    var request = new MockHttpServletRequest("POST", "/hello");
    var response = new MockHttpServletResponse();

    new GreetingServlet().service(request, response);

    assertEquals(405, response.getStatus());
}
~~~

Đây là phần tiếp trong cùng test class `GreetingServletMockTest` của mục 6, sử dụng imports `Test`/`assertEquals`/`StandardCharsets` như đã khai báo ở đó.

**Cảnh báo:** `GET` query percent-decoding và Unicode mapping ở lớp Connector chưa được kiểm tra trong các mock tests trên; test chỉ set parameter đã giải mã. Phải có live HTTP case với URL-encoded input.

## 8. Mockito: mock contract hay verify tương tác?

Spring mock objects mô phỏng request/response có trạng thái nên thường dễ assert body/status. Mockito phù hợp khi muốn verify interaction hoặc tách dependency như service/repository.

Ví dụ với `GreetingServlet`:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.Test;

import java.io.PrintWriter;
import java.io.StringWriter;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.*;

class GreetingServletMockitoTest {

    @Test
    void writesGreetingAndStatus() throws Exception {
        HttpServletRequest request = mock(HttpServletRequest.class);
        HttpServletResponse response = mock(HttpServletResponse.class);

        var output = new StringWriter();
        var writer = new PrintWriter(output);

        when(request.getMethod()).thenReturn("GET");
        when(request.getParameter("name")).thenReturn("Lan");
        when(response.getWriter()).thenReturn(writer);

        new GreetingServlet().service(request, response);
        writer.flush();

        verify(response).setStatus(200);
        verify(response).setHeader("Cache-Control", "no-store");
        assertEquals("Xin chào, Lan", output.toString());
    }
}
~~~

### 8.1. Khi Mockito dễ tạo test sai?

Một mock trống trả về `null`/giá trị mặc định cho phương thức chưa stub. Test có thể đi theo nhánh **không giống Servlet container**. Ví dụ nếu không stub `getMethod()`, `HttpServlet.service` không biết đây là GET.

Nên:

- Stub ít nhưng đủ cho contract cần test.
- Ưu tiên assert **kết quả người dùng nhìn thấy**, không chỉ verify những lời gọi nội bộ.
- Tránh verify số lần setter không quan trọng nếu logic vẫn đúng.
- Dùng Spring stateful mock request/response khi mục tiêu là headers/body/status.
- Dùng Mockito cho service dependency và failure injection nếu Servlet đã tách business logic.

## 9. Mock test không tự chạy Filter chain

Nếu ứng dụng có filter xác thực, charset, request ID, logging hoặc transaction context, gọi `servlet.service` trực tiếp **bỏ qua chúng**.

Một `Filter` đơn giản:

~~~java
package com.example.lab;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;

public final class RequiredHeaderFilter implements Filter {
    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {

        var http = (jakarta.servlet.http.HttpServletRequest) request;
        var result = (HttpServletResponse) response;

        if (!"lab".equals(http.getHeader("X-Test-Tenant"))) {
            result.sendError(403);
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

Unit test riêng Filter bằng `MockHttpServletRequest/Response` + mock `FilterChain`:

~~~java
@Test
void rejectsRequestWithoutTenantHeader() throws Exception {
    var filter = new RequiredHeaderFilter();
    var request = new MockHttpServletRequest("GET", "/hello");
    var response = new MockHttpServletResponse();
    var chain = org.mockito.Mockito.mock(
        jakarta.servlet.FilterChain.class);

    filter.doFilter(request, response, chain);

    assertEquals(403, response.getStatus());
    org.mockito.Mockito.verifyNoInteractions(chain);
}

@Test
void delegatesWhenHeaderIsValid() throws Exception {
    var filter = new RequiredHeaderFilter();
    var request = new MockHttpServletRequest("GET", "/hello");
    request.addHeader("X-Test-Tenant", "lab");
    var response = new MockHttpServletResponse();
    var chain = org.mockito.Mockito.mock(
        jakarta.servlet.FilterChain.class);

    filter.doFilter(request, response, chain);

    org.mockito.Mockito.verify(chain).doFilter(request, response);
}
~~~

Hai snippets ở cuối minh họa các method trong test class có imports như mục 6; vì mục tiêu là kiểm tra Filter riêng, việc chain được mock không chứng minh **container tự đăng ký Filter và áp dụng thứ tự đúng**.

## 10. Khởi chạy Tomcat thật trong JUnit

Tomcat cung cấp `org.apache.catalina.startup.Tomcat` để embed một server tối giản, tiện cho integration tests. Ta sẽ:

1. Tạo work directory riêng cho test.
2. Bind Connector vào loopback và **port 0** để OS chọn cổng trống.
3. Tạo Context `/lab` và đăng ký Servlet.
4. Gọi `tomcat.start()`.
5. Gửi HTTP thật qua `HttpClient` tới cổng thực tế.
6. Gọi `stop()` và `destroy()` trong `finally`.

Ví dụ JUnit Jupiter đầy đủ:

~~~java
package com.example.lab;

import org.apache.catalina.Context;
import org.apache.catalina.startup.Tomcat;
import org.apache.catalina.connector.Connector;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class GreetingServletTomcatTest {

    @TempDir
    Path workDir;

    @Test
    void servesHttpThroughRealConnector() throws Exception {
        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(workDir.toString());
        tomcat.setPort(0);               // OS cấp port chưa sử dụng.

        Connector connector = tomcat.getConnector();
        connector.setProperty("address", "127.0.0.1");

        Context context =
            tomcat.addContext("/lab", workDir.toString());

        Tomcat.addServlet(context, "greeting",
            new GreetingServlet());
        context.addServletMappingDecoded("/hello", "greeting");

        try {
            tomcat.start();

            int port = connector.getLocalPort();
            assertTrue(port > 0, "Tomcat phải có cổng đã bind");

            URI uri = URI.create(
                "http://127.0.0.1:" + port +
                "/lab/hello?name=Lan");

            HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .build();

            HttpClient client = HttpClient.newHttpClient();
            HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8));

            assertEquals(200, response.statusCode());
            assertEquals("Xin chào, Lan", response.body());
            assertEquals("no-store",
                response.headers()
                    .firstValue("Cache-Control").orElse(null));
            assertTrue(
                response.headers()
                    .firstValue("Content-Type")
                    .orElse("")
                    .contains("text/plain"));
        } finally {
            try {
                tomcat.stop();
            } finally {
                tomcat.destroy();
            }
        }
    }
}
~~~

**Điểm khác mock test:** request được biến thành bytes qua TCP, Tomcat HTTP parser xử lý, Connector quyết định mapping, `HttpServlet` được gọi bởi container lifecycle và response được tuần tự hóa thành HTTP.

### 10.1. Giới hạn của addContext

`Tomcat.addContext` là **programmatic minimal context**. Theo Tomcat API, nó không nạp default `web.xml`, không tự động xử lý JSP/default servlet, không chạy ServletContainerInitializer/annotation scanning như một WAR đầy đủ.

Vì vậy, trong ví dụ trên ta **đăng ký Servlet và mapping bằng code**. Nếu muốn kiểm tra `@WebServlet` scanning, `web.xml`, ServletContainerInitializer, JSP hoặc WAR packaging, phải dùng `addWebapp` hoặc deploy một WAR qua container.

### 10.2. Tại sao bind loopback?

Không để test suite vô tình mở HTTP port cho cả LAN. `127.0.0.1` giới hạn truy cập tới cùng host; port 0 giảm xung đột CI parallel builds. Nhưng nếu test chạy trong container/namespace khác với HTTP client thì loopback của mỗi namespace không giống nhau; điều chỉnh network topology có kiểm soát.

## 11. Những điều thực sự được xác minh bởi live HTTP test

Test ở mục 10 đã kiểm tra:

- Tomcat startup có thành công không.
- HTTP Connector thực sự lắng nghe port được OS cấp.
- HTTP request-line, query string và Servlet mapping hoạt động.
- Response status, headers và UTF-8 body đi qua network.
- Test không phụ thuộc một Tomcat daemon đã cài sẵn.
- Tomcat được dừng và hủy trong test lifecycle.

Nó **chưa** chứng minh:

- Auto-discovery của `@WebServlet` từ WAR.
- Toàn bộ Filter chain/error page của một deployment thật.
- TLS, proxy, JNDI hoặc Session persistence.
- HTTP/2, cookie flags trong HTTPS và production Connector settings.
- Hoạt động under load hoặc failover nhiều nodes.

Cần thêm test riêng cho những contract đó, không gọi một live GET là “full integration coverage”.

### 11.1. Test cả nhánh lỗi HTTP

Bổ sung khi Tomcat đang chạy:

~~~java
URI missingName = URI.create(
    "http://127.0.0.1:" + port + "/lab/hello");

HttpResponse<String> response = client.send(
    HttpRequest.newBuilder(missingName).GET().build(),
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

assertEquals(400, response.statusCode());
assertEquals("Thiếu tên hợp lệ", response.body());
~~~

Đoạn này nằm **bên trong** test fixture ở mục 10, sử dụng cùng `port` và `client`. Đừng khởi động một Tomcat mới cho mỗi assertion nếu có thể dùng chung lifecycle mà vẫn đảm bảo isolation.

## 12. Test URL encoding thật thay vì setParameter giả

Mock test cấp trực tiếp `name="Đức"` nên không xác minh HTTP query parsing. Trong test live:

~~~java
String name = "Đức";

String encoded =
    java.net.URLEncoder.encode(
        name, StandardCharsets.UTF_8);

URI uri = URI.create(
    "http://127.0.0.1:" + port +
    "/lab/hello?name=" + encoded);

var response = client.send(
    HttpRequest.newBuilder(uri).GET().build(),
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

assertEquals(200, response.statusCode());
assertEquals("Xin chào, Đức", response.body());
~~~

Đây là test query có dấu tiếng Việt được percent-encoded, đi qua Connector rồi mới thành `request.getParameter("name")`.

### 12.1. Một số cases khác

- Space được query encode (`+` trong form-style encoding hoặc `%20` theo URI).
- Percent-encoding không hợp lệ; phải xác định HTTP behavior theo Tomcat version.
- UTF-8 multibyte và emoji.
- Duplicate parameter `name=a&name=b`; cần contract nếu ứng dụng dựa vào order.
- Phân biệt query parameters và body form parameters.
- Encoding cho POST body/Content-Type.
- Headers quá lớn hoặc chứa ký tự không hợp lệ: chỉ test ở staging và theo Connector policy.

**Không giả định tất cả URI paths/encodings có kết quả giống nhau giữa Tomcat versions hoặc sau reverse proxy rewrite.**

## 13. Đăng ký Filter trong Tomcat thật

Để chứng minh `RequiredHeaderFilter` thật sự chặn request, cần đăng ký Filter với Tomcat Context **trước khi start**.

~~~java
import org.apache.tomcat.util.descriptor.web.FilterDef;
import org.apache.tomcat.util.descriptor.web.FilterMap;

// Cùng biến context đã tạo trong Tomcat fixture.
FilterDef filterDef = new FilterDef();
filterDef.setFilterName("requiredTenant");
filterDef.setFilterClass(RequiredHeaderFilter.class.getName());
filterDef.setFilter(new RequiredHeaderFilter());
context.addFilterDef(filterDef);

FilterMap filterMap = new FilterMap();
filterMap.setFilterName("requiredTenant");
filterMap.addURLPattern("/hello");
context.addFilterMap(filterMap);
~~~

Sau đó gửi HTTP thật:

~~~java
// Không có header -> Filter chặn.
HttpRequest forbidden = HttpRequest.newBuilder(
    URI.create("http://127.0.0.1:" + port +
        "/lab/hello?name=Lan"))
    .GET()
    .build();

assertEquals(403, client.send(forbidden,
    HttpResponse.BodyHandlers.discarding()).statusCode());

// Có header đúng -> Filter chuyển request tới Servlet.
HttpRequest allowed = HttpRequest.newBuilder(
    URI.create("http://127.0.0.1:" + port +
        "/lab/hello?name=Lan"))
    .header("X-Test-Tenant", "lab")
    .GET()
    .build();

assertEquals(200, client.send(allowed,
    HttpResponse.BodyHandlers.discarding()).statusCode());
~~~

Cả hai snippets là **phần mở rộng** của fixture mục 10: Filter đăng ký trước `tomcat.start()`; request thực hiện sau khi start.

### 13.1. Điểm quan trọng

Mock Filter test chứng minh điều kiện kiểm tra header. Live Filter test chứng minh filter mapping được container áp dụng cho URL thật.

Khi ứng dụng có nhiều Filters, nên kiểm tra:

- Filter order và `<filter-mapping>` theo deployment.
- URL patterns, Servlet-name mappings.
- Dispatcher types: `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, `ASYNC`.
- CharacterEncodingFilter và request body reading order.
- Security headers nếu đặt tại Filter.
- Async support của Servlet/Filter và truyền request context.

## 14. Session: object giả khác session cookie thật

Trong mock:

~~~java
var request = new MockHttpServletRequest("GET", "/cart");
var session = new org.springframework.mock.web.MockHttpSession();
request.setSession(session);

session.setAttribute("count", 3);
assertEquals(3, session.getAttribute("count"));
~~~

Điều này chỉ chứng minh mock object giữ attribute. Nó không xác minh:

- Tomcat phát `Set-Cookie: JSESSIONID=...` hay không.
- Path/Domain/Secure/HttpOnly/SameSite của cookie.
- Browser/client có gửi cookie lại hay không.
- Session timeout/invalidation/rotation.
- URL rewriting `;jsessionid`.
- Session persistence/replication khi node chết.

### 14.1. Servlet kiểm tra session continuity trong lab

~~~java
package com.example.lab;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;

public final class CounterServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {

        HttpSession session = request.getSession(true);
        Integer current =
            (Integer) session.getAttribute("count");

        int next = (current == null ? 0 : current) + 1;
        session.setAttribute("count", next);

        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().print(next);
    }
}
~~~

Đăng ký vào Context trước startup:

~~~java
Tomcat.addServlet(context, "counter",
    new CounterServlet());
context.addServletMappingDecoded("/counter", "counter");
~~~

### 14.2. Test HTTP thật với cookie jar

~~~java
import java.net.CookieManager;
import java.net.CookiePolicy;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

CookieManager cookies =
    new CookieManager(null, CookiePolicy.ACCEPT_ALL);

HttpClient sessionClient = HttpClient.newBuilder()
    .cookieHandler(cookies)
    .build();

URI counterUri = URI.create(
    "http://127.0.0.1:" + port + "/lab/counter");

HttpRequest r1 = HttpRequest.newBuilder(counterUri).GET().build();
HttpRequest r2 = HttpRequest.newBuilder(counterUri).GET().build();

var first = sessionClient.send(r1,
    HttpResponse.BodyHandlers.ofString());
var second = sessionClient.send(r2,
    HttpResponse.BodyHandlers.ofString());

assertEquals("1", first.body());
assertEquals("2", second.body());
~~~

Đây là hai request HTTP thật qua Connector, dùng cùng `CookieManager` để client gửi lại cookie. Cần test thêm invalidation và session timeout nếu ứng dụng phụ thuộc tính năng đó; các tests này không được mô phỏng bằng `Thread.sleep` tùy tiện trong production.

### 14.3. Vì sao không in JSESSIONID vào log?

Session ID là credential truy cập phiên. Khi kiểm tra live cookie, có thể assert header `Set-Cookie` tồn tại và flags phù hợp, **không ghi raw cookie** vào stdout, CI logs hoặc ticket.

## 15. sendError, setStatus và error-page dispatch

Mock response thường chỉ lưu status/error message hoặc destination của redirect/forward. Nó **không tự có** error page mappings của Tomcat.

Ví dụ:

~~~java
response.sendError(403);
~~~

Trong một mock test bạn có thể assert `response.getStatus()==403`. Nhưng khi có cấu hình `<error-page>` của WAR, Tomcat có thể dispatch đến một error handler, tạo HTML/JSON hoặc áp dụng security rules riêng.

### 15.1. Test nào cần Tomcat thật?

- Error page mapping theo status hoặc exception.
- `DispatcherType.ERROR` và Filter được áp dụng khi error dispatch.
- Container mặc định trả nội dung gì cho `sendError`.
- Đã commit response rồi mới ném exception.
- Servlet exception, unhandled errors và lifecycle callbacks.
- Redirect `sendRedirect` khi có Context/Host/path thực.
- Custom Valve xử lý error.

Không assert body của Tomcat default error page theo exact text nếu nội dung có thể thay đổi theo version/locale; hãy assert status và contract quan trọng của ứng dụng.

## 16. Forward/include: mock chưa mô phỏng container dispatch trọn vẹn

Với `RequestDispatcher.forward` hoặc `include`, các framework mocks có thể ghi lại URL được forward mà không thực hiện full container dispatch.

Nếu business requirement dựa vào:

- `jakarta.servlet.forward.request_uri` và request attributes tương ứng;
- Forward từ JSP đến Servlet;
- Filter áp dụng cho dispatcher type `FORWARD`;
- Error dispatch sau exception;
- Thứ tự Filter/Servlet trên request nested;

thì cần test với Tomcat thật và deployment tương ứng.

### 16.1. Test forward nên assert gì?

- HTTP status và body cuối cùng.
- Dispatcher attributes cần thiết.
- URI/context path mà target Servlet nhận.
- Security/filter policies không bị bypass khi forward.
- Không có redirect loop hoặc header bị ghi hai lần.
- Servlet được gọi đúng số lần cần thiết, tránh lock/circular dispatch.

Có thể mock từng handler và unit test target logic, nhưng không gọi đó là test đầy đủ Servlet dispatcher behavior.

## 17. Async Servlet và lifecycle: đừng chỉ stub isAsyncStarted

Servlet 6.0 hỗ trợ `AsyncContext`. Một endpoint có thể gọi `request.startAsync()`, schedule non-blocking work và `complete()` hoặc `dispatch()`.

Trong mock:

- Có thể set trạng thái async/giả callbacks.
- Có thể verify code gọi `startAsync`, `complete`.
- Nhưng không tái hiện chính xác container thread scheduling, timeout handling và redispatch.

Trong Tomcat thật cần test:

1. Servlet/Filter có `asyncSupported=true` nếu yêu cầu.
2. Request bắt đầu async và trả về response đúng sau khi complete.
3. Không complete hai lần hoặc commit response trước khi write.
4. Timeout kích hoạt đúng `AsyncListener.onTimeout`.
5. Client cancel/disconnect không làm task background sống vô hạn.
6. Context stop/redeploy cleanup async/executor đúng.
7. Race giữa timeout, write và complete được xử lý.

Dùng `CountDownLatch`/`CompletableFuture` và bounded timeout trong integration tests để tránh ngủ cố định hoặc treo CI vô thời hạn.

## 18. Khác biệt quan trọng: test embedded programmatic và test WAR đầy đủ

| Cách dựng Tomcat | Đặc điểm | Kiểm được |
|---|---|---|
| `Tomcat.addContext` | Programmatic tối giản | Servlet/Filter do test tự đăng ký |
| `Tomcat.addWebapp` | Nạp webapp từ thư mục/WAR | `WEB-INF/web.xml`, fragments, SCI, annotations theo setup |
| Standalone Tomcat deploy WAR | Container thật với startup/config | `server.xml`, shared libraries, JNDI/Realm/Valve/Connector |
| Boot `@SpringBootTest(MOCK)` | Spring MVC context mock | Controller/validation/filter integration ở mock layer |
| Boot `@SpringBootTest(RANDOM_PORT)` | Embedded server thật | HTTP/Tomcat behavior theo Boot runtime |
| HTTP test qua staging LB | Full deployed topology | TLS/headers/proxy/cookies/route/network |

`addContext` không chạy annotation discovery chỉ vì Servlet có `@WebServlet`. Với `addWebapp`, test phải chuẩn bị một **webapp hợp lệ** và xem chính xác default web.xml, metadata scanning, classloader và dependency packaging.

## 19. Spring MVC MockMvc không phải công cụ test HttpServlet thuần

Spring MVC `MockMvc` thực thi `DispatcherServlet` và Spring MVC pipeline với các request/response mocks. Nó phù hợp kiểm thử:

- `@RequestMapping`, `@GetMapping`, `@PostMapping`;
- binding/validation, converters và exception handlers;
- Spring MVC interceptors;
- các Servlet Filters được gắn vào mock MVC setup;
- status/body/headers của MVC endpoints.

Nó **không tự mở TCP listener hoặc khởi động Tomcat**. Cũng không có nghĩa một `HttpServlet` đăng ký bên ngoài `DispatcherServlet` sẽ tự được test khi gọi MockMvc.

### 19.1. Ví dụ `@WebMvcTest` chỉ dành cho Spring MVC

Giả sử có controller khác với `GreetingServlet`:

~~~java
package com.example.mvc;

import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public final class HelloController {

    @GetMapping(value = "/hello",
            produces = MediaType.TEXT_PLAIN_VALUE)
    public String hello(@RequestParam String name) {
        return "Xin chào, " + name;
    }
}
~~~

Test:

~~~java
package com.example.mvc;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(HelloController.class)
class HelloControllerMockMvcTest {

    @Autowired
    MockMvc mvc;

    @Test
    void respondsUsingMvcPipeline() throws Exception {
        mvc.perform(get("/hello").param("name", "Lan"))
            .andExpect(status().isOk())
            .andExpect(content().string("Xin chào, Lan"));
    }
}
~~~

Ví dụ dùng Spring Boot 3.x test packages; Boot 4.x có thể di chuyển test auto-configuration packages/modules. Đây là **MVC controller test**, không phải `GreetingServletMockTest` của mục 6.

### 19.2. MockMvc vẫn thiếu điều gì?

Không kiểm tra HTTP Connector parser, socket backlog, TLS, native error-page rendering và toàn bộ behavior Tomcat. Theo hướng dẫn Spring, forward/redirect được lưu lại trong mock response nhưng JSP không được Servlet container render thật.

## 20. Spring Boot RANDOM_PORT chạy web server thật

Trong Spring Boot có Servlet stack và embedded Tomcat dependency, `@SpringBootTest(webEnvironment = RANDOM_PORT)` khởi động **embedded web server thật**, khác `MOCK`.

Ví dụ Boot 3.5, giả sử ứng dụng có HTTP endpoint `/hello`:

~~~java
package com.example.boot;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HelloRunningServerTest {

    @LocalServerPort
    int port;

    @Test
    void servesRequestOverTcp() throws Exception {
        var client = HttpClient.newHttpClient();

        var request = HttpRequest.newBuilder(
            URI.create(
                "http://127.0.0.1:" + port + "/hello?name=Lan"))
            .GET().build();

        var result = client.send(request,
            HttpResponse.BodyHandlers.ofString());

        assertEquals(200, result.statusCode());
        assertEquals("Xin chào, Lan", result.body());
    }
}
~~~

Test này có ý nghĩa khi `/hello` thực sự là endpoint của Boot app. Nó không tự động test raw `@WebServlet` nếu app chưa đăng ký Servlet đó với embedded container.

### 20.1. Phân biệt các WebEnvironment

| WebEnvironment | Khởi chạy embedded HTTP server? | Mục đích |
|---|---|---|
| `MOCK` | Không | Spring web context + mock request handling |
| `RANDOM_PORT` | **Có** | Gửi HTTP thật trên port ngẫu nhiên |
| `DEFINED_PORT` | **Có** | Dùng cổng đã định, dễ xung đột CI |
| `NONE` | Không | Non-web context |

### 20.2. Bẫy giao dịch khi live HTTP

Với `@Transactional` trên test method của Boot, rollback transaction ở **test thread** không tự rollback giao dịch xảy ra trong **server thread** của live HTTP test. Dữ liệu thử có thể còn lại. Cần cleanup/test data isolation, database rollback riêng hoặc Testcontainers/database fixture strategy phù hợp.

## 21. Test WAR trên Tomcat độc lập khi nào?

Embedded Tomcat test không kiểm chứng mọi khác biệt của **external Tomcat runtime**. Cần kiểm thử WAR thật nếu production dùng:

- `$CATALINA_BASE/conf/server.xml` và custom Connectors;
- `context.xml`, Context/Host/Engine/Valve;
- JNDI DataSource, Realm và container-managed authentication;
- JSP/Jasper và static/default servlet;
- shared libraries/classloader order;
- WAR packaging, fragments, `web.xml`, annotations và ServletContainerInitializers;
- external session persistence/reload/redeploy;
- proxy/TLS/RemoteIpValve;
- chính sách chạy dưới user, filesystem, JVM/container limits thật.

### 21.1. Một quy trình WAR smoke test

1. Chuẩn bị **Tomcat 10.1 test instance** tách khỏi production.
2. Deploy WAR đã build vào Context dự kiến, ví dụ `/shop`.
3. Chờ readiness thực sự PASS, không chỉ process PID còn sống.
4. Gửi HTTP GET/POST hợp lệ và invalid từ client test.
5. Kiểm tra Filter/mapping, status, headers, Unicode.
6. Kiểm tra cookies, session invalidation/timeout.
7. Kiểm tra JNDI/Realm nếu ứng dụng cần.
8. Kiểm tra error-page mapping và dispatch.
9. Restart/redeploy WAR nếu lifecycle là yêu cầu.
10. Đọc sanitized logs, teardown Tomcat và xóa test data.

### 21.2. Không kiểm tra deployment bằng một request duy nhất

Trang `/` trả HTTP 200 có thể đến từ ROOT app hoặc default welcome page, không chứng minh `/shop/api/orders` đã được WAR mới phục vụ. Dùng URL có Context path và một application/version marker an toàn.

## 22. Health tests, readiness và lifecycle events

Một Servlet có thể trả đúng nội dung khi tự gọi `service` nhưng thất bại khi Tomcat start do:

- `@WebServlet`/`web.xml` mapping trùng;
- Filter hoặc listener không khởi tạo được;
- Servlet init parameters thiếu;
- Classloader không tìm thấy dependency ở WAR;
- JNDI resource không có;
- ServletContainerInitializer báo lỗi;
- App Context chưa ready khi load balancer gửi traffic.

### 22.1. Test startup phải assert gì?

- Tomcat server và Context startup không lỗi.
- Đúng Context path, servlet mapping và servlet init.
- Servlet/Filter/Listener lifecycle hoạt động.
- Required JNDI/config dependencies có hoặc fail-fast theo contract.
- Readiness chỉ PASS khi app xử lý được request.
- Lỗi startup được báo ra CI, không bị nuốt vào logs.

### 22.2. Test stop/redeploy

Một bộ kiểm thử tốt có thể kiểm tra:

- `Servlet.destroy()` và `Filter.destroy()` được gọi.
- Threads/executors do app tạo được shutdown.
- JDBC pool thuộc app được đóng.
- Context cũ không còn xử lý request.
- Không có stale session/classloader references không hợp lệ sau redeploy.
- Startup lại có thể phục vụ request với state policy đã định.

Mock lifecycle chỉ xác nhận lời gọi do test chủ động tạo; test Tomcat deploy/undeploy thật mới kiểm tra **container điều phối lifecycle**.

## 23. Kiểm thử Session Cookie và bảo mật phiên

Với live HTTP test, nên xác minh:

| Kịch bản | Expected |
|---|---|
| Request đầu tạo session | Response phát session cookie nếu dùng cookie tracking |
| Request tiếp theo cùng cookie | Session continuity |
| Cookie `Path` | Khớp Context/public URL |
| `Secure` | Có khi HTTPS policy yêu cầu |
| `HttpOnly` | Theo cookie policy |
| `SameSite` | Phù hợp ứng dụng/SSO flow |
| Login | Session ID rotation chống fixation |
| Logout | Session invalidated, không dùng lại được |
| Timeout | Session cũ bị expire theo policy |
| Cookie giả/sai | Không cấp quyền truy cập |
| URL rewriting | Không vô tình lộ `jsessionid` nếu yêu cầu cookie-only |

### 23.1. Các giới hạn của HttpClient

JDK `HttpClient` có thể kiểm tra HTTP headers/cookies nếu cấu hình `CookieHandler`, nhưng **không thực thi toàn bộ chính sách browser** như SameSite và mixed content. Muốn chứng minh một OAuth/OIDC cross-site login flow hoặc hành vi browser cookie thật, cần thêm browser automation trong môi trường phù hợp.

### 23.2. Không log cookie thật

Một test thất bại không nên in `Set-Cookie`/`Cookie` raw vào CI logs. Hãy assert flags, name và sự hiện diện; nếu cần correlation, dùng ID giả không có giá trị xác thực.

## 24. HTTP security tests cần Tomcat thật và/hoặc proxy

Một số hành vi an toàn HTTP không thể kiểm chứng bằng `MockHttpServletRequest`:

- TLS version, certificate chain/SNI/ALPN.
- HTTP/2 negotiation và protocol fallback.
- Header parsing, malformed request line, request smuggling defenses.
- Request body/header size và slow-client timeout.
- Proxy forwarded headers/Host validation.
- Client IP derivation khi có trusted proxies.
- HSTS/CORS/cookie behavior qua HTTPS.
- Method restrictions của app/Realm/container.
- Redirect URL và cache policy khi chạy dưới public Context path.

**Không gửi malformed/slow-client/high-volume traffic vào production hoặc hệ thống của bên thứ ba**. Các test parser, rate limit và resilience phải chạy trên môi trường isolated được phê duyệt với stop conditions.

### 24.1. Authentication/authorization

Test cả “đăng nhập thành công” lẫn “không có credential, token hết hạn, role không đủ, CSRF fail, session invalidated”. Một Filter mock trả 403 là tốt cho nhánh logic, nhưng real Tomcat + Spring Security/Realm test cần xác minh mapping và thứ tự các security components thật.

## 25. Concurrency: Servlet instance có thể xử lý nhiều request song song

Tomcat thường dùng một Servlet instance để phục vụ nhiều requests đồng thời từ nhiều threads. Mock unit test chạy từng request tuần tự có thể bỏ qua race.

Ví dụ anti-pattern:

~~~java
// PHẢN VÍ DỤ - không dùng mutable per-request field như thế này.
public final class BrokenServlet extends HttpServlet {
    private String currentName;

    @Override
    protected void doGet(
            HttpServletRequest req,
            HttpServletResponse resp
    ) throws IOException {
        currentName = req.getParameter("name");
        resp.getWriter().write(currentName);
    }
}
~~~

Hai requests A/B có thể interleave:

~~~text
A: currentName = "Lan"
B: currentName = "Binh"
A: write(currentName) -> "Binh" (sai user)
~~~

### 25.1. Cách sửa

Giữ per-request state trong local variables, không fields dùng chung:

~~~java
String name = req.getParameter("name");
resp.getWriter().write(name);
~~~

### 25.2. Test concurrency thế nào?

- Đẩy nhiều HTTP requests đồng thời vào real Tomcat test.
- Dùng synchronization primitives để tạo interleaving có kiểm soát ở lab.
- Assert mỗi response đúng request tương ứng.
- Có deadline để tránh deadlocks/test hangs.
- Đo p99/error rate nhưng không coi stress test một lần là bằng chứng không có race.

Đối với logic concurrency khó, thiết kế unit test tập trung vào state/locking contract thay vì hy vọng load test vô tình bắt được race.

## 26. File upload, multipart và request size

Mock `MockMultipartHttpServletRequest` hoặc multipart fixtures có thể giúp test business validation, nhưng không xác minh:

- Tomcat multipart parsing settings và `MultipartConfigElement`.
- Disk/temporary directory permissions.
- Connector/body size limits và proxy size caps.
- Cách xử lý file upload bị ngắt/chưa hoàn tất.
- `maxSwallowSize`, keep-alive và request-body read behavior.
- Race/xóa temp files sau request/Context stop.

Một live test nên gửi file test nhỏ/giới hạn đã biết qua HTTP, assert status/body, xác minh temp resources được dọn và từ chối kích thước quá giới hạn. Nếu proxy có limit thấp hơn Tomcat, test qua **cả hai tuyến** (trực tiếp và qua proxy) để biết thành phần nào trả 413.

## 27. JNDI, JDBC và resource lifecycle

Trong mock Servlet test:

~~~java
when(request.getAttribute("tenant")).thenReturn("lab");
~~~

là đủ nếu chỉ test business branch dùng tenant. Nhưng nếu ứng dụng gọi JNDI `java:comp/env/jdbc/OrdersDB`, việc mô phỏng `DataSource` bằng Mockito không chứng minh Tomcat có Context Resource/ResourceLink thực sự.

Test container cần xác minh:

- JNDI naming được bật trong môi trường test nếu cần.
- Resource scope đúng (Context vs GlobalNamingResources).
- `ResourceLink` trỏ đúng global resource.
- Pool mượn/trả connections đúng, không leak.
- App không đóng nhầm global shared pool.
- Trình tự init/destroy của Resource và Context.
- Test DB có dữ liệu giả, rollback/cleanup tách biệt.

**Embedded `Tomcat.addContext` không tự bật naming.** Theo Tomcat API, cần chủ động cấu hình nếu muốn test JNDI. Khi mục tiêu là JNDI behavior giống production, external/container integration test thường đáng tin hơn mock hoặc minimal embedded context.

## 28. Tổ chức fixtures và isolation cho test suite

Một test live Tomcat chạy pass trên máy lập trình nhưng fail ngẫu nhiên trong CI thường do **test fixture**, không hẳn Servlet code.

### 28.1. Tài nguyên cần cô lập

| Tài nguyên | Chiến lược |
|---|---|
| Port | `setPort(0)` rồi đọc port thực sau startup |
| Host binding | `127.0.0.1` nếu client cùng namespace |
| Work directory | `@TempDir` riêng từng test |
| Static web root | Directory test riêng; không dùng webapps production |
| Session/cookies | `CookieManager` hoặc cookie jar riêng |
| Datastore | DB/schema/tenant namespace test độc lập, cleanup |
| Thread pools/jobs | Có shutdown/awaitTermination trong teardown |
| JVM system properties | Restore giá trị cũ sau test |
| Spring context | Dùng caching hợp lý, reset state khi cần |
| Test account/credentials | Dùng dữ liệu giả và secret injection |
| Access/error logs | Lưu artifact đã redact, không chứa session secrets |

### 28.2. Không dùng port cố định trong unit/integration test mặc định

Nếu hai jobs cùng chạy trên CI agent mà cả hai bind port 8080, một test có thể:

- fail vì `Address already in use`;
- vô tình gọi server của job khác;
- pass sai nhờ endpoint của process cũ.

Sử dụng port 0 với live embedded Tomcat. Với external Tomcat/staging đã provision, dùng port do test environment quản lý và kiểm tra instance/version trước.

### 28.3. Bảo đảm teardown dù assertion fail

Luôn đặt cleanup trong `finally` hoặc JUnit `@AfterEach`/`@AfterAll`. Nếu Tomcat không stop/destroy:

- sockets còn mở;
- executor threads giữ JVM sống;
- temp directory không xóa;
- classloader/redeploy tests nhiễu;
- CI job có thể timeout dù assertion đã kết thúc.

Đặc biệt khi đang test lỗi lifecycle, `stop()` cũng có thể ném exception; dùng cleanup code bảo toàn failure gốc và báo cả cleanup error.

## 29. Timeout và flakiness trong test chạy HTTP thật

Một `HttpClient.send` không có deadline hợp lý có thể treo CI nếu server không hoàn tất response. Thiết lập bounded HTTP timeout:

~~~java
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .build();

HttpRequest request = HttpRequest.newBuilder(uri)
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();
~~~

Các số là **ví dụ lab**, không phải production SLO.

### 29.1. Tránh dùng Thread.sleep làm cách chờ readiness

Không nên:

~~~java
tomcat.start();
Thread.sleep(2000); // Mong server sẽ sẵn sàng sau 2 giây
~~~

Với test tự khởi động Tomcat và gọi `start()`, tốt nhất dựa vào lifecycle/readiness thực và cổng đã bind. Với external container, dùng bounded polling tới readiness URL; phải phân biệt connection refused, startup errors và service unhealthy.

### 29.2. Đặc điểm một test xác định được

- Có precondition rõ và dữ liệu test không phụ thuộc test khác.
- Không dùng thứ tự thực thi ngầm.
- Timeouts có bound.
- Error messages cho biết node/port/Context/response status đã sanitize.
- Cleanup hoạt động khi fail.
- Chạy lặp/parallel trên CI không dùng chung state/port.
- Không có dependency Internet/người dùng thật trừ khi bài test được thiết kế cụ thể.

Đừng sửa flaky test bằng tăng mọi timeout lên 10 lần mà chưa tìm nguồn flakiness: race, fixture leak, readiness, GC pause hoặc shared resources.

## 30. Test matrix: ưu tiên mock hay Tomcat thật?

| Requirement | Mock/unit | Embedded Tomcat HTTP | External WAR/proxy |
|---|---|---|---|
| Validation `name` thiếu/trống/quá dài | **Chính** | Smoke | Không bắt buộc |
| HTTP status/body/UTF-8 | **Chính** | **Bắt buộc ít nhất smoke** | Khi public path có rewrite |
| `HttpServlet.service` GET/POST branching | Có | Smoke | Không bắt buộc |
| `@WebServlet`, `web.xml` mapping | Không | Dùng full webapp | **Chính nếu deploy WAR** |
| Filter logic | **Chính** | Mapping/order | Có nếu container filter rules |
| `sendError` và error page | Status branch | Error dispatch | Có khi host có custom Valve |
| Session attributes | Logic | Cookie continuity | Persistence/cluster |
| Session `Secure`/`SameSite` | Kiểm tra config | HTTPS setup | **Public origin** |
| JSP/default servlet | Không | Khi addWebapp/Jasper phù hợp | **Chính** |
| Async timeout | Callback logic | **Chính** | Load/concurrency |
| Connector timeouts/limits | Không | Có | **Chính nếu custom server.xml** |
| JNDI/Realm | Mock dependency | Nếu setup naming | **Chính nếu external resource** |
| TLS/HTTP2/SNI | Không | Nếu embedded TLS | **Chính khi proxy/external TLS** |
| Proxy forwarded headers | Header branch | Nếu có proxy fixture | **Chính** |
| Load/concurrency | Logic/race targeted | Controlled stress | Performance staging |
| Redeploy/classloader cleanup | Không | Custom lifecycle | **Chính** |

Phân tầng giúp giữ tốc độ feedback mà không bỏ sót behavior sở hữu bởi Tomcat.

## 31. Lab 1 — Bắt đầu bằng mock

**Mục tiêu:** tạo nhanh bộ test cho `GreetingServlet`.

### Chuẩn bị

- Java 17+.
- Servlet API Jakarta 6.0.
- JUnit Jupiter, `spring-test` tương thích và Maven/Gradle project có versions được quản lý.
- Source `GreetingServlet` ở mục 4.

### Thực hiện

1. Viết `GreetingServletMockTest` với `MockHttpServletRequest/Response`.
2. Thêm cases valid, missing, blank, Unicode và >40 code points.
3. Assert status, UTF-8 body, `Content-Type` và `Cache-Control`.
4. Tạo `GreetingServletMockitoTest` để so sánh mocking style.
5. Chạy local test suite theo build tool của dự án.
6. Ghi coverage của business branches, không ghi “Tomcat integration verified”.

### Điều kiện PASS

- Happy path đúng body và status.
- Các error cases đúng status.
- Không có test phụ thuộc network, DB hoặc cổng local.
- Không có flaky sleeps.
- Test không stub quá mức dẫn tới pass giả.

### Câu hỏi tự kiểm tra

- Nếu xóa registration của Servlet trong WAR, mock test có còn pass không?
- Nếu đổi `web.xml` mapping từ `/hello` sang `/greeting`, mock test có phát hiện không?
- Nếu Tomcat không decode query UTF-8 đúng, mock setParameter test có phát hiện không?

Câu trả lời là: **có thể mock vẫn pass**, vì ba vấn đề thuộc deployment/Connector.

## 32. Lab 2 — Chạy live Tomcat trên port ngẫu nhiên

**Mục tiêu:** gửi HTTP thật vào `GreetingServlet` mà không cần Tomcat daemon cài sẵn.

### Thực hiện

1. Dùng JUnit fixture `GreetingServletTomcatTest` ở mục 10.
2. Khởi tạo `Tomcat`, `@TempDir`, `setPort(0)` và bind loopback.
3. Tạo Context `/lab` và đăng ký Servlet/mapping bằng code.
4. `tomcat.start()`; lấy `connector.getLocalPort()`.
5. Gửi HTTP GET valid và missing-name.
6. Thêm test Unicode qua `URLEncoder`.
7. Đảm bảo `stop/destroy` trong finally.
8. Chạy tests hai lần và khi CI có parallel builds.

### Kết quả kỳ vọng

| Request | Expected |
|---|---|
| `GET /lab/hello?name=Lan` | 200, `Xin chào, Lan` |
| `GET /lab/hello` | 400, `Thiếu tên hợp lệ` |
| `GET /lab/hello?name=%C4%90%E1%BB%A9c` | 200, `Xin chào, Đức` |
| `POST /lab/hello` | 405 theo contract |
| `GET /wrong/hello` | Không map tới `/lab/hello`; kỳ vọng 404 |

Phải dùng **cổng thực do Connector bind**, không thay port 0 vào URL.

### Mở rộng Filter

Thêm `RequiredHeaderFilter` trước startup như mục 13. Gửi một request thiếu header (403) và một request có header hợp lệ (200); kiểm tra Filter mapping thực sự hoạt động.

## 33. Lab 3 — Cookie, session và logout

**Mục tiêu:** phân biệt mock `HttpSession` với session cookie Tomcat quản lý.

### Thực hiện

1. Đăng ký `CounterServlet` vào `/lab/counter`.
2. Tạo `HttpClient` có một `CookieManager` riêng.
3. Gọi hai request; assert body `1` và `2`.
4. Tạo client mới **không dùng cookie jar**; request có thể nhận session mới, count bắt đầu lại từ 1.
5. Thêm Servlet logout test-only gọi `session.invalidate()`; assert cookie/session cũ không còn dùng được theo contract.
6. Kiểm tra `Set-Cookie` metadata mà không in raw token.
7. Nếu dùng HTTPS, kiểm tra `Secure` cookie qua đúng scheme.

### Cạm bẫy

- Mock `setSession` không chứng minh `Set-Cookie`.
- Java HttpClient không enforce toàn bộ SameSite như browser.
- Session ID là credential, không log.
- Chạy qua LB có thể đến node khác nếu sticky/replication không được cấu hình; lab một node chưa kiểm tra cluster.

## 34. Lab 4 — Deploy WAR đầy đủ lên standalone Tomcat

**Mục tiêu:** kiểm tra phần container-managed mà `addContext` programmatic không tự bật.

### Chuẩn bị

- Một Tomcat 10.1 riêng trong lab.
- WAR có `WEB-INF/web.xml` hoặc annotations/SCI cần test.
- Context path ví dụ `/shop`.
- Test account/data giả; quyền deploy/restart trong môi trường được phê duyệt.

### Thực hiện

1. Build WAR theo project CI; kiểm tra contents và dependency scope.
2. Deploy vào Tomcat test qua quy trình được quản lý.
3. Kiểm tra startup Context và servlet mappings.
4. Gửi request tới `/shop/hello`, không phải chỉ host root `/`.
5. Test Filter/Listener init, error page và security.
6. Nếu dùng JNDI, test lookup và DB pool interactions.
7. Test Servlet session timeout và cookie policy.
8. Restart/redeploy trong lab; kiểm tra cleanup.
9. Ghi kết quả/đường dẫn sanitized logs.
10. Teardown và xóa dữ liệu test theo retention.

### Vì sao không chỉ dùng addContext?

`addContext` không tự thực hiện annotation/SCI/default-web.xml/JSP behavior như full WAR. `addWebapp` hoặc standalone deploy mới là lựa chọn phù hợp để xác minh descriptors và container defaults.

## 35. Tích hợp trong CI/CD và phân loại suites

Một pipeline hợp lý:

~~~mermaid
flowchart TD
    P["Pull request"] --> U["Java unit tests"]
    U --> M["Servlet mocks / MockMvc"]
    M --> T["Embedded Tomcat HTTP integration"]
    T --> A["Build WAR/JAR artifact"]
    A --> W["WAR deploy test on compatible Tomcat"]
    W --> S["Security/proxy/session smoke"]
    S --> R["Release candidate"]
~~~

### 35.1. Test placement

| Nhóm | Mức chạy đề xuất | Lý do |
|---|---|---|
| Unit + mock | Mọi push/PR | Nhanh, ổn định |
| Embedded Tomcat integration | PR/CI | Kiểm tra Servlet container |
| WAR/external Tomcat | Mỗi release candidate, khi relevant | Packaging/container |
| HTTPS/proxy/session E2E | CI staging / release gates | Public topology |
| Performance/soak/redeploy leak | Scheduled/targeted | Tốn tài nguyên |
| Fault injection | Staging có approval | Có thể gây outage nếu làm sai |

### 35.2. Maven lifecycle cần quản lý đúng

Thông thường:

~~~bash
# Unit + test phase:
mvn test

# Bao gồm integration-test/verify nếu dự án đã cấu hình
# Maven Failsafe hoặc plugin tương ứng:
mvn verify
~~~

Không giả định tên class `*IT` sẽ được chạy bởi `mvn test` nếu chưa cấu hình plugin. Với Maven, Surefire thường chạy unit tests; Failsafe có thể chạy integration-test và verify nếu đã cấu hình. Gradle cũng cần test tasks/source sets riêng khi dự án yêu cầu.

### 35.3. Không skip test khi startup lỗi

Khi Tomcat không bind port hoặc Context không start, build phải fail rõ ràng. Đừng bắt exception ở `@BeforeAll` rồi trả một default body làm test pass giả.

## 36. Troubleshooting: mock pass, Tomcat thật fail

| Triệu chứng | Nghi ngờ đầu tiên | Evidence |
|---|---|---|
| Mock 200, Tomcat 404 | Servlet chưa map, Context path sai | Context/servlet mappings, WAR web.xml |
| Mock 200, Tomcat 405 | Sai HTTP method mapping | Methods và doGet/doPost |
| Mock UTF-8 đúng, HTTP body lỗi dấu | Query/body decode hoặc response charset | Raw URL encoding, Content-Type, connector |
| Mock thiếu Filter, HTTP trả 403 | Container áp dụng security Filter | Filter mapping/order |
| Mock 403, HTTP cho phép | Filter không đăng ký đúng | Real filter chain, dispatcher types |
| Mock sendError status đúng, HTTP khác body | Error-page dispatch/Valve | Tomcat error page settings |
| Mock session count đúng, HTTP reset | Cookie không được gửi, Path/Secure hoặc LB | Cookie jar/browser, scheme |
| Live Tomcat test pass, WAR deploy fail | `addContext` bỏ annotation/SCI/JNDI | Full WAR deployment logs |
| Live HTTP test timeout ngẫu nhiên | Port collision/readiness/thread leak | Bound port, process/thread dump |
| CI chỉ fail song song | Shared static state/DB/port | Per-test isolation |
| Test không thoát sau assertion | Tomcat/executor chưa stop | Thread dump, teardown |
| Proxy HTTPS redirect sai | Forwarded headers/trust boundary | Proxy config + RemoteIpValve |
| JNDI lookup fail | Embedded minimal naming chưa bật | Context naming/Resource |
| Startup báo class missing | `javax`/`jakarta` mismatch, WAR scope | JDK/Tomcat/Servlet API classpath |
| Test chỉ pass trên laptop | Locale/timezone/charset/path/default config | Explicit UTF-8, zone, fake data, version |

### 36.1. Cách điều tra có thứ tự

1. Đọc assertion failure: status/body/timeout là gì?
2. Phân biệt request tới đúng process/port/Context không.
3. Kiểm tra Tomcat startup/Context/Filter/Servlet registration.
4. Kiểm tra protocol details: method, URL encoding, cookies, headers.
5. Kiểm tra exceptions/errors được container xử lý riêng.
6. Kiểm tra thread, port, database/test state isolation.
7. Sửa root cause ở tầng đúng và thêm regression test.

Không sửa mock để “khớp lỗi container” nếu lỗi thật nằm ở deployment config hoặc Java API compatibility.

## 37. Checklist trước khi công nhận bộ kiểm thử

### Mức mock/unit

- [ ] Đã tách business rules để unit test không cần Servlet API khi phù hợp.
- [ ] Mock covers valid/invalid/boundary/Unicode inputs.
- [ ] Assert status, headers và body thay vì chỉ verify method calls.
- [ ] Không coi `MockHttpServletRequest` là một HTTP parser.
- [ ] Có tests cho Filter logic và mock chain.
- [ ] Mockito mocks đủ stubs, không pass nhờ null defaults không thực tế.
- [ ] Không dùng mock tests làm bằng chứng TLS/JNDI/WAR/classloader đúng.

### Mức Tomcat thực

- [ ] Có ít nhất một HTTP test thực qua Connector.
- [ ] Dùng port 0 hoặc môi trường được provision để tránh collision.
- [ ] Connector bind interface phù hợp và không public ngoài ý muốn.
- [ ] Có context/servlet mapping đúng và test 404/405.
- [ ] Có Unicode HTTP query/body cases.
- [ ] Có Filter chain, error dispatch, cookie/session tests nếu ứng dụng cần.
- [ ] Có cleanup `stop/destroy` và work directory isolation.
- [ ] Test có bounded timeouts, không phụ thuộc sleeps tùy tiện.
- [ ] Có test JNDI/Realm/TLS/headers nếu thuộc acceptance criteria.
- [ ] Nếu deploy WAR, đã kiểm tra WAR thật ở Tomcat tương thích.
- [ ] Không lộ token/session ID/PII trong CI logs.

### CI và vận hành

- [ ] Versions Java/Jakarta Servlet/Tomcat/Spring được pin/managed và tương thích.
- [ ] Unit/mock và integration suites được phân nhóm/runs rõ.
- [ ] Data, DB, ports, system properties và threads được reset.
- [ ] Có report/log artifact đã sanitize cho failures.
- [ ] Không nhầm `@SpringBootTest(MOCK)` với `RANDOM_PORT`.
- [ ] Biết `@Transactional` trên test thread không rollback server HTTP transaction.
- [ ] Không chạy fault-injection, malformed traffic hoặc load test ngoài phạm vi được phép.
- [ ] Có regression tests cho các lỗi thực tế từng xuất hiện.
- [ ] Release gate phản ánh user-facing behavior quan trọng, không chỉ code coverage.

## 38. Kết quả cần đạt sau bài học

Sau khi hoàn thành, người học có thể:

1. Phân biệt unit, Servlet mock, Spring MVC MockMvc, embedded Tomcat HTTP và external WAR tests.
2. Viết Servlet dùng Jakarta Servlet 6.0 với input validation, status, content type và UTF-8 hợp lệ.
3. Test `HttpServlet.service` bằng `MockHttpServletRequest/Response` và JUnit Jupiter.
4. Dùng Mockito để kiểm tra collaboration mà không over-stub.
5. Test riêng Filter logic và giải thích tại sao Filter chain thực cần container.
6. Khởi chạy Tomcat 10.1 trong JUnit bằng `Tomcat.addContext`, port 0 và `@TempDir`.
7. Gửi HTTP thật qua JDK `HttpClient` và assert status/headers/body.
8. Hiểu giới hạn `addContext`, biết khi nào dùng `addWebapp` hoặc WAR deploy.
9. Kiểm tra URL encoding, Servlet mapping, 404/405, session/cookie và error dispatch.
10. Phân biệt `MockMvc` với Spring Boot `RANDOM_PORT`.
11. Đánh giá session, Filter, async, JSP, JNDI, TLS, proxy và concurrency test cần môi trường nào.
12. Thiết kế isolation, bounded timeouts và cleanup để CI chạy ổn định.
13. Lập test matrix/CI release gates và chẩn đoán “mock pass nhưng Tomcat fail”.

**Kết luận:** Kiểm thử Servlet đáng tin cậy không phải chọn **mock hoặc Tomcat**. Dùng mock để có feedback nhanh, rõ nhánh code; dùng Tomcat thực để chứng minh mapping, HTTP parsing, session, filter, lifecycle và container behavior; cuối cùng dùng WAR/proxy integration tests để xác nhận cấu hình triển khai đúng như production. Sự kết hợp này giúp bộ test vừa nhanh vừa bắt được các lỗi chỉ xuất hiện khi ứng dụng thực sự chạy trong Servlet container.

## Tài liệu tham khảo

- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Servlet lifecycle, request/response, filters, sessions, async và dispatch.
- [Jakarta Servlet 6.0 API — HttpServlet](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/httpservlet): `service`, `doGet`, `doPost` và HTTP methods.
- [Apache Tomcat 10.1 — Embedded Tomcat API](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/startup/Tomcat.html): `addContext`, `addWebapp`, `addServlet`, `getConnector`, lifecycle.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): request parsing, timeouts, protocol limits.
- [Apache Tomcat 10.1 — Deployment](https://tomcat.apache.org/tomcat-10.1-doc/deployer-howto.html): WAR/Context deployment và lifecycle.
- [Apache Tomcat 10.1 — Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html): container hardening và test security boundaries.
- [Spring Framework 6.2 — MockHttpServletRequest API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/mock/web/MockHttpServletRequest.html): Servlet request mocks.
- [Spring Framework 6.2 — MockHttpServletResponse API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/mock/web/MockHttpServletResponse.html): response status, headers và body.
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/mockmvc.html): Spring MVC test framework không có running server.
- [Spring Framework — MockMvc vs End-to-End](https://docs.spring.io/spring-framework/reference/testing/mockmvc/vs-end-to-end-integration-tests.html): giới hạn mock request, error pages, forwarding và JSP.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `MOCK` vs `RANDOM_PORT`, `@LocalServerPort` và test transactions.
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/): JUnit Jupiter, `@TempDir`, lifecycle.
- [Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): unit test execution.
- [Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/): integration-test/verify.

