# Tạo Connector, Context và đăng ký Servlet bằng mã

Một ứng dụng Java web không nhất thiết phải đóng gói thành WAR rồi chép vào thư mục `webapps` của một Apache Tomcat cài sẵn. Với **Embedded Tomcat (Tomcat nhúng)**, ứng dụng có thể khởi tạo Tomcat ngay trong phương thức `main`, dựng Connector nhận HTTP, tạo Context đại diện cho ứng dụng web, đăng ký Servlet và điều khiển vòng đời server bằng Java. Cùng công nghệ Servlet, Connector/Coyote, Catalina và classloader được sử dụng; khác biệt nằm ở **ai sở hữu quá trình bootstrap, cấu hình và deploy**.

Bài này thực hành theo một đường đi xuyên suốt: **Java main → Tomcat/Service → Connector → Host/Context → Servlet Wrapper → URL mapping → HTTP response**. Phần trọng tâm là tự tạo ba thành phần **Connector**, **Context** và **Servlet** một cách rõ ràng, không nhầm cấu hình chương trình với metadata WAR hoặc annotation scanning.

Các ví dụ chính nhắm vào **Apache Tomcat 11.0.x / Jakarta Servlet 6.1 / Java 17+**. Đến ngày 28/11/2026, tài liệu phiên bản Tomcat 11.0.29 được dùng để đối chiếu API. Khi chạy lab, nên chọn bản vá mới nhất được tổ chức chấp thuận trong cùng nhánh, rà soát release notes và cố định phiên bản dependency; không mặc định rằng mọi overload, API hoặc giá trị mặc định giữ nguyên giữa Tomcat 9, 10.1 và 11.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Embedded Tomcat khác Tomcat standalone ở cách khởi tạo, deploy, packaging và ownership vòng đời.
- Xác định quan hệ `Server`, `Service`, `Connector`, `Engine`, `Host`, `Context` và `Wrapper`.
- Khai báo `tomcat-embed-core` bằng Maven đúng nhánh Java/Servlet.
- Dựng **một ví dụ có thể chạy được** gồm HTTP NIO Connector loopback, Context `/demo` và Servlet `/hello`.
- Hiểu `Tomcat.getConnector()`, `Tomcat.setPort()` và cách thêm **Connector tường minh** bằng `getService().addConnector()`.
- Sử dụng `Tomcat.addContext()`, `Tomcat.addWebapp()`, `Tomcat.addServlet()`, `Context.addServletMapping()` và `Wrapper` đúng mục đích.
- Tạo nhiều Connector hoặc Context mà không nhầm port, hostname, context path và Servlet mapping.
- Hiểu vì sao `addContext()` không tự nhận `@WebServlet`, `WEB-INF/web.xml`, JSP hoặc static default servlet.
- Quản lý `start`, `stop`, `destroy`, shutdown hook và tài nguyên của ứng dụng.
- Cấu hình tối thiểu về network binding, proxy/TLS, input limits, log và JNDI.
- Chẩn đoán lỗi `404`, `405`, `BindException`, classpath/Servlet API mismatch, startup failure và lifecycle.
- Viết smoke test, kiểm tra readiness và quyết định khi nào nên dùng cách bootstrap của framework thay vì tự dựng Tomcat.

## 1. Embedded Tomcat là gì và có thay đổi HTTP/Servlet không?

Với Tomcat standalone, người vận hành thường cài một bản phân phối Tomcat, viết `server.xml`/`context.xml` và triển khai WAR:

~~~text
Standalone:
  systemd / catalina.sh / service manager
        -> Tomcat installation + server.xml
             -> HTTP Connector
             -> Host /catalog (WAR)
                  -> Filter -> Servlet
~~~

Với Embedded Tomcat, ứng dụng Java chứa dependency Tomcat và chủ động cấu hình các thành phần qua API:

~~~text
Embedded:
  java ... com.example.EmbeddedServer
        -> new Tomcat() / setBaseDir()
             -> new Connector() / Service.addConnector()
             -> addContext("/demo", docBase)
                  -> addServlet("hello", HelloServlet)
                  -> addServletMapping("/hello", "hello")
             -> tomcat.start()
~~~

**Cùng mô hình Servlet:** Tomcat vẫn xử lý HTTP qua Coyote, phân giải Host/Context, chạy pipeline Catalina, gọi Servlet và gửi response. Embedded **không biến Servlet thành một HTTP server độc lập** và không bắt buộc dùng Spring Boot. Spring Boot là một ví dụ framework có thể sở hữu lifecycle của Embedded Tomcat; ta có thể dùng Tomcat API trực tiếp mà không có Spring.

| Khía cạnh | Standalone Tomcat | Embedded Tomcat |
|---|---|---|
| Điểm khởi động | Script/service của bản cài | Java `main` hoặc framework bootstrap |
| Container dependencies | Đi cùng bản phân phối Tomcat | Là dependency của ứng dụng |
| Tạo Connector | Chủ yếu `server.xml` | API `Connector` hoặc framework customizer |
| Tạo Context | Deploy WAR/context descriptor | `addContext()`, `addWebapp()` hoặc framework |
| Đăng ký Servlet | `web.xml`, annotation, SCI/framework | Có thể trực tiếp qua Java API |
| Vòng đời | Operator/service manager và Tomcat | Ứng dụng + supervisor/container runtime |
| Nâng Tomcat | Nâng phân phối server | Nâng dependency và build artifact |
| Quan sát/log/SSL | Tomcat config + operator setup | Ứng dụng phải tích hợp cấu hình tương đương |

Embedded dễ đóng gói và triển khai cùng ứng dụng, nhưng **không tự động đơn giản hóa** TLS, cấu hình proxy, session, bảo mật, logging hoặc resource management. Những công việc vận hành đó vẫn tồn tại, chỉ chuyển vào application runtime hoặc infrastructure code.

## 2. Bản đồ thành phần mà code sẽ tạo

~~~text
Tomcat (helper cho embedded bootstrap)
|
+-- Server
    |
    +-- Service "Tomcat"
        |
        +-- Connector 127.0.0.1:8080, HTTP/1.1 NIO
        |
        +-- Engine
            |
            +-- Host "localhost"
                |
                +-- Context "/demo"
                    |
                    +-- Wrapper name="hello"
                    |     +-- Servlet HelloServlet
                    |
                    +-- URL mapping: "/hello" -> "hello"
~~~

Đường đi của request:

~~~text
GET http://127.0.0.1:8080/demo/hello
     |                    |    |
     Connector port=8080  |    +-- Servlet mapping trong Context
                          +------- Context path /demo
~~~

**Đừng nhầm các trường:** port thuộc Connector; context path thuộc Context; servlet mapping thuộc Context và trỏ tới tên `Wrapper`. Servlet không được gắn trực tiếp vào Connector. Một Connector có thể phục vụ **nhiều Context**, và nhiều Connector trong cùng Service thường cùng gửi request tới một Engine/Host/Contexts.

### 2.1. Thuật ngữ quan trọng

| Thành phần/API | Công dụng |
|---|---|
| `org.apache.catalina.startup.Tomcat` | Helper bootstrap embedded, tạo/get Server, Service, Host, Context |
| `org.apache.catalina.connector.Connector` | Điểm nghe protocol/port/địa chỉ, qua ProtocolHandler Coyote |
| `org.apache.catalina.Service` | Gắn các Connector với một Engine |
| `org.apache.catalina.Context` | Một web application với context path, web resources, classloader và session Manager |
| `org.apache.catalina.Wrapper` | Đăng ký Servlet với một **servlet-name**, init params, load-on-startup |
| `Context.addServletMapping()` | Nối **URL pattern tương đối với Context** tới một servlet-name |
| `org.apache.catalina.Lifecycle` | Các pha initialize/start/stop/destroy của container |
| `jakarta.servlet.http.HttpServlet` | API Servlet do handler viết để nhận GET/POST/... |

## 3. Chuẩn bị phiên bản Java, Tomcat và Maven

Các nhánh đáng nhớ:

| Tomcat | Servlet API | Namespace | Java tối thiểu |
|---|---|---|---|
| Tomcat 9.0.x | Servlet 4.0 | `javax.servlet.*` | Java 8+ |
| Tomcat 10.1.x | Servlet 6.0 | `jakarta.servlet.*` | Java 11+ |
| Tomcat 11.0.x | Servlet 6.1 | `jakarta.servlet.*` | Java 17+ |

Ví dụ code trong bài dùng **Java 17** và `jakarta.servlet.*`; sẽ không biên dịch nguyên trạng trên Tomcat 9 vì khác namespace. Nếu ứng dụng đang chạy Tomcat 10.1, giữ cùng cấu trúc thiết kế nhưng kiểm tra API JavaDoc của nhánh 10.1, đặc biệt phương thức đăng ký URL mapping.

### 3.1. POM tối thiểu cho lab Tomcat 11

Giả sử đây là một **project Maven độc lập để người học tự tạo**, không phải file đã được ghi vào workspace của bài học:

~~~text
embedded-tomcat-lab/
  pom.xml
  src/main/java/com/example/embedded/EmbeddedServer.java
  target/                         (Maven tạo sau khi build)
~~~

`pom.xml` tham khảo:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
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
        <tomcat.version>11.0.29</tomcat.version>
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
                <version>3.14.1</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.6.2</version>
                <configuration>
                    <mainClass>com.example.embedded.EmbeddedServer</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Chỉ `tomcat-embed-core` là dependency bắt buộc cho Servlet demo đơn giản.** Nó cung cấp các lớp Tomcat cần thiết và Servlet API tương ứng; không thêm song song Servlet API phiên bản khác vào runtime classpath. JSP, WebSocket và các tính năng mở rộng cần dependency/cấu hình riêng (bàn ở phần sau). Trong dự án dùng BOM/framework dependency management, hãy để một nguồn duy nhất quản lý version Tomcat và kiểm tra các transitive dependencies.

> **Version note:** `11.0.29` là mốc cụ thể đã tra trong tài liệu chính thức vào 28/11/2026; khi triển khai thực tế, kiểm tra CVE và bản vá mới nhất thuộc nhánh được hỗ trợ, không để một ví dụ giáo trình quyết định chính sách upgrade lâu dài.

## 4. Code hoàn chỉnh: Connector + Context + Servlet

Tạo file `src/main/java/com/example/embedded/EmbeddedServer.java` trong **project lab riêng của học viên**:

~~~java
package com.example.embedded;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.Wrapper;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CountDownLatch;

public final class EmbeddedServer {

    public static void main(String[] args) throws Exception {
        // Chỉ tạo trong thư mục build của LAB, ngoài docBase public.
        Path baseDir = Path.of("target", "tomcat-base")
                .toAbsolutePath().normalize();
        Path docBase = Path.of("target", "demo-docbase")
                .toAbsolutePath().normalize();
        Files.createDirectories(baseDir);
        Files.createDirectories(docBase);

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(baseDir.toString());
        tomcat.setHostname("localhost");

        // 1. Connector: HTTP/1.1 NIO chỉ nghe loopback cho lab.
        Connector connector = new Connector(
                "org.apache.coyote.http11.Http11NioProtocol");
        connector.setPort(8080);
        if (!connector.setProperty("address", "127.0.0.1")) {
            throw new IllegalStateException("Cannot bind HTTP connector address");
        }
        if (!connector.setProperty("connectionTimeout", "10000")) {
            throw new IllegalStateException("Unsupported connectionTimeout");
        }
        tomcat.getService().addConnector(connector);

        // 2. Context: URL prefix /demo, có thư mục docBase tồn tại.
        Context context = tomcat.addContext("/demo", docBase.toString());

        // 3. Servlet: đăng ký tên "hello" rồi map tới URL "/hello".
        Wrapper wrapper = Tomcat.addServlet(
                context, "hello", new HelloServlet());
        wrapper.setLoadOnStartup(1);
        context.addServletMapping("/hello", "hello");

        // 4. Startup và shutdown an toàn qua tín hiệu OS/JVM exit.
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            try {
                tomcat.stop();
            } catch (Exception ex) {
                ex.printStackTrace(System.err);
            } finally {
                try {
                    tomcat.destroy();
                } catch (Exception ex) {
                    ex.printStackTrace(System.err);
                }
            }
        }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println("Listening on http://127.0.0.1:"
                + connector.getLocalPort() + "/demo/hello");

        // Tomcat embedded không yêu cầu bật shutdown socket public.
        // Giữ main sống tới lúc bị interrupt hoặc JVM được shutdown.
        new CountDownLatch(1).await();
    }

    public static final class HelloServlet extends HttpServlet {
        @Override
        protected void doGet(HttpServletRequest request,
                             HttpServletResponse response)
                throws IOException {
            response.setStatus(HttpServletResponse.SC_OK);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().write("Hello from Embedded Tomcat");
        }
    }
}
~~~

### 4.1. Chạy ví dụ

Với JDK 17+ và Maven:

~~~bash
# Chạy trong project lab chứa pom.xml và file Java trên.
mvn -q compile exec:java
~~~

Ở terminal khác:

~~~bash
curl -i http://127.0.0.1:8080/demo/hello
~~~

Kết quả kỳ vọng (minh họa, headers thực tế có thể khác):

~~~http
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

Hello from Embedded Tomcat
~~~

Thử các URL khác để phân biệt chức năng:

~~~bash
# Context có tồn tại nhưng KHÔNG map /missing.
curl -i http://127.0.0.1:8080/demo/missing

# Method POST không được HelloServlet override.
curl -i -X POST http://127.0.0.1:8080/demo/hello

# Sai Context path, không phải mapping của /demo.
curl -i http://127.0.0.1:8080/hello
~~~

Trong cấu hình lab đã nêu, các URL không map thường trả **404**, còn POST vào Servlet chỉ override `doGet` thường trả **405**. Các response có thể khác nếu sau này bạn thêm default servlet, Filter/security rules hoặc error-page mapping. Dừng tiến trình bằng Ctrl+C ở terminal lab; shutdown hook sẽ gọi `stop()` và `destroy()`.

### 4.2. Giới hạn của ví dụ chạy được

- `CountDownLatch` dùng để giữ process sống cho mục đích lab; trong ứng dụng thật, supervisor/framework và lifecycle của Java process cần được thiết kế, giám sát và test SIGTERM.
- Shutdown hook giúp graceful stop nhưng **không chạy** khi process bị `SIGKILL`/OS crash; ứng dụng vẫn cần timeouts, idempotency và storage thích hợp.
- Ví dụ chưa có HTTPS, authentication, request/body validation, health/readiness thật, metrics hoặc quản lý secret. **Không expose Connector này trực tiếp lên Internet**.
- Nếu `tomcat.start()` thất bại, cấu hình/app phải xử lý cleanup và failure propagation trong launcher của mình; một shutdown hook đơn giản chưa phải production supervisor.
- Đường dẫn `target` là convention riêng của Maven lab, không phải thư mục Tomcat mặc định bắt buộc.

## 5. Phân tích thành phần Connector trong code

Đoạn cốt lõi:

~~~java
Connector connector =
        new Connector("org.apache.coyote.http11.Http11NioProtocol");
connector.setPort(8080);
connector.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(connector);
~~~

### 5.1. Connector quyết định điều gì?

| Dòng/cấu hình | Tác dụng | Kiểm tra |
|---|---|---|
| `new Connector("...Http11NioProtocol")` | Chọn HTTP/1.1 NIO ProtocolHandler | Đúng version Tomcat/Core |
| `setPort(8080)` | Chọn port để bind | Chưa bị process khác chiếm |
| `setProperty("address", "127.0.0.1")` | Bind loopback, không lắng nghe mọi interface | Test từ host khác phải không vào được qua port đó |
| `setProperty("connectionTimeout", "10000")` | Timeout theo Connector semantics, đơn vị ms | Không nhầm với deadline của Servlet |
| `getService().addConnector(connector)` | Đưa Connector vào Service của Tomcat | Chỉ add trước `start()` |
| `connector.getLocalPort()` | Port thực sau bind | Dùng khi port cấu hình `0` trong test |

`Connector.setProperty` trả `boolean`; trả `false` có thể nghĩa thuộc tính không được ProtocolHandler nhận. Không bỏ qua nếu đó là thuộc tính **bảo mật trọng yếu** như bind address hay TLS config. Tomcat có một số setter kiểu mạnh trên Connector, còn các thuộc tính protocol-specific phải được đối chiếu JavaDoc/HTTP Connector của **đúng phiên bản**.

### 5.2. Protocol, port và IP khác nhau

- `port=8080` là TCP port, không phải Servlet mapping.
- `address=127.0.0.1` là interface mà socket nghe, không phải hostname của virtual Host.
- `setHostname("localhost")` giúp chọn Host mặc định trong Embedded Tomcat, **không bảo đảm** Connector chỉ bind loopback.
- `getLocalPort()` trả port thực mà socket đã bind; hữu ích khi test trên port `0`.
- `new Connector()` theo JavaDoc Tomcat 11 mặc định dùng HTTP/1.1 NIO; viết tên ProtocolHandler tường minh giúp minh họa rõ giao thức ở lab.

Không đặt `address="0.0.0.0"` khi bạn chỉ cần loopback. `0.0.0.0` có thể mở cổng ra mọi IPv4 interface, phụ thuộc firewall và chính sách OS. Nếu triển khai phía sau reverse proxy, cân nhắc network policy, TLS/private network và trust boundary.

## 6. Tránh nhầm setPort, getConnector và addConnector

Tomcat helper có hai kiểu cấu hình:

**Kiểu A — dùng default Connector:**

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);

// Chỉ getConnector() mới tạo default Connector nếu chưa có.
Connector connector = tomcat.getConnector();
connector.setProperty("address", "127.0.0.1");
~~~

**Kiểu B — tự tạo Connector tường minh (ví dụ chính):**

~~~java
Tomcat tomcat = new Tomcat();
Connector connector = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
connector.setPort(8080);
connector.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(connector);
~~~

**Không trộn bừa hai kiểu.** JavaDoc Tomcat 11 nói rõ: `Tomcat.setPort()` cấu hình port của **default Connector nhưng không tự tạo nó**; `getConnector()` sẽ tạo và add một default HTTP Connector nếu chưa có. Nếu đã add Connector riêng mà sau đó gọi `getConnector()`, nó thường trả Connector đầu tiên trong Service. Hãy chủ động quản lý thứ tự và danh sách Connector, đặc biệt khi thêm nhiều ports.

### 6.1. Vì sao code có start() nhưng không mở HTTP port?

Một tình huống dễ gặp:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.addContext("/demo", docBase);
tomcat.start();
~~~

Ở mức `Tomcat` helper, gọi riêng `setPort()` không tạo default HTTP Connector. Do đó bạn cần **`getConnector()` hoặc thêm một Connector tường minh** trước `start()`. Khi báo lỗi “server started nhưng curl connection refused”, đừng chỉ kiểm tra Servlet: kiểm tra thật sự có socket LISTEN và Connector đã được gắn vào Service hay chưa.

## 7. Tạo Context và hiểu docBase

Đoạn chính:

~~~java
Path docBase = Path.of("target/demo-docbase")
        .toAbsolutePath().normalize();
Files.createDirectories(docBase);

Context context = tomcat.addContext("/demo", docBase.toString());
~~~

Trong ngữ nghĩa của `Tomcat.addContext(String contextPath, String docBase)`:

- `contextPath="/demo"`: phần prefix URL. Để root Context dùng chuỗi rỗng `""`, không phải dấu `"/"`.
- `docBase`: đường dẫn thư mục nền của Context, dùng cho web resources theo cấu hình; nên truyền absolute path đã tồn tại.
- `Context` là một web application độc lập, có thể đăng ký nhiều Servlet/Filter/listener và có session Manager riêng.
- `addContext` dùng **programmatic mode**; không phải lệnh copy WAR vào `webapps`.
- Web resources ở docBase không tự được public chỉ vì thư mục tồn tại: còn phụ thuộc default servlet/mapping, resources và security config.

### 7.1. addContext KHÔNG tự cấu hình một WAR đầy đủ

Theo JavaDoc `Tomcat.addContext()` trên Tomcat 11:

1. Không áp dụng default `web.xml`.
2. Không có JSP servlet mặc định.
3. Không có default servlet để tự phục vụ static resources.
4. Không có WebSocket support nếu không cấu hình tường minh.
5. Không quét annotations như `@WebServlet` tự động.
6. Không chạy `ServletContainerInitializer` scanning tự động; nếu thêm SCI bằng mã, cũng không tự quét `@HandlesTypes` matches.

Đây là **đặc điểm cố ý của helper nhẹ**, không phải Tomcat Servlet engine “không hỗ trợ annotations”. Nếu muốn deploy một WAR theo lifecycle/metadata thông thường, dùng `addWebapp()` và dependency tương ứng (mục 11). Nếu muốn tạo Context hoàn toàn bằng code, **phải đăng ký các thành phần cần dùng**.

### 7.2. Cảnh báo khi reload

JavaDoc ghi chú rằng với `addContext()`, khi reload Context, cấu hình chương trình bạn đã thêm có thể **bị mất**. Do đó:

- Không giả định `context.reload()` sẽ tự chạy lại toàn bộ những dòng Java `addServlet`/`addServletMapping` ở `main`.
- Nếu cần hỗ trợ reload, cân nhắc `LifecycleListener` khôi phục cấu hình tại phase phù hợp.
- Với ứng dụng đóng gói cùng Embedded Tomcat, rolling restart **cả process** thường dễ kiểm chứng hơn “hot reload” Context đang sống.

## 8. Đăng ký Servlet: Wrapper, servlet-name và URL mapping

Chủ đề trọng tâm:

~~~java
Wrapper wrapper = Tomcat.addServlet(
        context, "hello", new EmbeddedServer.HelloServlet());
wrapper.setLoadOnStartup(1);
context.addServletMapping("/hello", "hello");
~~~

Ba khái niệm riêng biệt:

| Giá trị | Chức năng | Nếu sai |
|---|---|---|
| `new HelloServlet()` | Một instance thực thi `jakarta.servlet.Servlet` | Lỗi init/classpath/runtime |
| `"hello"` trong `addServlet` | **Tên Servlet/Wrapper** bên trong Context | Mapping trỏ sai tên |
| `"/hello"` trong `addServletMapping` | URL pattern trong Context | 404 hoặc route sai |

`Tomcat.addServlet(Context, String, Servlet)` nhận một Servlet instance đã tạo. Tomcat cũng có overload nhận **tên class**:

~~~java
Tomcat.addServlet(context, "hello",
        "com.example.embedded.EmbeddedServer$HelloServlet");
~~~

Khi dùng class-name, container/classloader cần tìm được class và tạo Servlet. Chuỗi ví dụ là binary name của nested class; trong ứng dụng thường nên dùng **top-level Servlet class** và `HelloServlet.class.getName()` thay cho hardcode chuỗi. Overload nhận instance thuận tiện để minh họa và đưa dependency cụ thể vào constructor, nhưng phải hiểu lifecycle/injection của một object do code tự tạo không giống object được container tạo.

### 8.1. Wrapper có các thuộc tính hữu ích

~~~java
Wrapper wrapper = Tomcat.addServlet(context, "hello", new HelloServlet());
wrapper.addInitParameter("format", "text");
wrapper.setLoadOnStartup(1);
wrapper.setAsyncSupported(false);
context.addServletMapping("/hello", "hello");
~~~

- `setLoadOnStartup(1)` yêu cầu Servlet được khởi tạo khi Context startup thay vì chờ request đầu tiên, hữu ích để fail fast nếu init có lỗi.
- `addInitParameter` thêm config cho `ServletConfig.getInitParameter()`, không nên dùng để chứa secret plaintext trong log/config.
- `setAsyncSupported(true/false)` cho phép/cấm async lifecycle theo contract Servlet; đừng bật chỉ để “tăng hiệu năng”.
- Nếu định nghĩa Servlet mới nhưng **quên mapping**, request tới `/demo/hello` không có đích tương ứng.

### 8.2. Dùng Context.addServletMapping, không sao chép API cũ

Trong Tomcat 11 có `Context.addServletMapping("/hello", "hello")`. Phương thức cũ `addServletMappingDecoded()` vẫn xuất hiện ở một số ví dụ Tomcat 9/10 nhưng **đã deprecated trong Tomcat 11**, dự kiến loại bỏ ở Tomcat 12. Trong mã mới nhắm Tomcat 11, ưu tiên `addServletMapping()` và kiểm thử đúng mapping semantics. Đây là **Catalina API** chứ không phải `jakarta.servlet.ServletContext` API.

## 9. Đăng ký nhiều Servlet và mapping patterns

Một Context có thể có nhiều Wrappers:

~~~java
Tomcat.addServlet(context, "health", new HealthServlet());
context.addServletMapping("/health/ready", "health");

Tomcat.addServlet(context, "catalog", new CatalogServlet());
context.addServletMapping("/products/*", "catalog");

Tomcat.addServlet(context, "orders", new OrdersServlet());
context.addServletMapping("/orders", "orders");
~~~

**Lưu ý:** `HealthServlet`, `CatalogServlet`, `OrdersServlet` ở đây là các class do học viên tự triển khai; fragment sẽ **không biên dịch riêng** nếu chưa tạo chúng. Ví dụ chính ở mục 4 đã có `HelloServlet` đầy đủ để chạy.

Theo quy tắc mapping Servlet:

- `"/hello"` là exact mapping, áp dụng cho `/demo/hello`.
- `"/products/*"` là path-prefix mapping; có thể bao trùm `/demo/products/42`.
- `"*.json"` là extension mapping (nếu được khai báo).
- `"/"` là default servlet mapping trong Context, **không phải** cách chỉ định root context path cho `addContext`.
- `""` có ý nghĩa đặc biệt cho Servlet mapping theo spec và cần đọc đúng contract nếu dùng.

Thứ tự resolution giữa exact/path/extension/default tuân theo Servlet specification; không nên dựa vào thứ tự bạn gọi `addServletMapping()` để quyết định URL nào thắng nếu patterns overlap. Đăng ký duplicate mapping có thể thay đổi mapping hiện có, dẫn đến handler bất ngờ; kiểm thử URL matrix sau mỗi lần sửa.

### 9.1. Tên Servlet không phải URL

~~~text
Context path        : /demo
Servlet mapping     : /products/*
Servlet name        : catalog
Final public URL    : /demo/products/42
Servlet object      : CatalogServlet
~~~

Nếu application được reverse proxy rewrite từ `/shop` vào `/demo`, final public URL và backend URL còn phụ thuộc proxy routing. Đừng hardcode redirects mà không hiểu scheme/host/context path phía client.

## 10. Tạo nhiều Connector: hiểu phạm vi phục vụ và cách cách ly

Một `Service` có thể có hơn một Connector, ví dụ Connector chính và một HTTP port nội bộ chỉ dùng trong lab:

~~~java
Connector publicBackend = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
publicBackend.setPort(8080);
publicBackend.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(publicBackend);

Connector secondPort = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
secondPort.setPort(8081);
secondPort.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(secondPort);
~~~

Đây là **fragment thay thế** phần cấu hình Connector của ví dụ chính; không copy cả hai fragment lên cùng `8080`. Nếu cùng một `Service`, hai Connector thường đi vào **cùng một Engine và cùng các Context**. Kết quả là:

~~~text
http://127.0.0.1:8080/demo/hello -> HelloServlet
http://127.0.0.1:8081/demo/hello -> HelloServlet
~~~

**Cảnh báo bảo mật:** port thứ hai **không** tự trở thành “management-only” chỉ vì nó có số port khác. Nếu cần health/metrics/admin riêng, phải thiết kế thật sự: network ACL/private binding, authentication/authorization, endpoint mapping hoặc thậm chí process/service riêng. Không kỳ vọng “đăng ký Servlet chỉ cho Connector 8081” bằng cách thêm mapping vào Context chung mà không có routing policy.

### 10.1. Các điều kiện kiểm tra trước start

- Không có hai Connector trong cùng network namespace bind trùng `address:port`.
- Các Connector dùng protocol phù hợp (HTTP, HTTPS, AJP); AJP không phải HTTP và cần hardening riêng.
- Nếu có HTTPS, đã có SSLHostConfig/Certificate đúng và test certificate/ALPN/cipher policy.
- Port chỉ mở trên interface được phép; cấu hình firewall/container port mapping không vượt chính sách.
- Max connections, thread Executor và timeouts không để một Connector làm cạn tài nguyên của toàn JVM.
- Dùng `getService().findConnectors()` hoặc JMX/monitoring để xác minh các Connectors thực sự đã được đăng ký.

## 11. Tạo nhiều Context: URL isolation không phải process isolation

Bạn có thể đăng ký hai Context dưới cùng Host:

~~~java
// docBaseDemo và docBaseAdmin phải là thư mục tuyệt đối tồn tại.
Context demo = tomcat.addContext("/demo", docBaseDemo);
Tomcat.addServlet(demo, "hello", new HelloServlet());
demo.addServletMapping("/hello", "hello");

Context internal = tomcat.addContext("/internal", docBaseAdmin);
Tomcat.addServlet(internal, "ready", new HealthServlet());
internal.addServletMapping("/health/ready", "ready");
~~~

Hai Context có namespace servlet mapping, session Manager và web resource scope riêng, nhưng **cùng JVM/OS process và có thể cùng Connector/Executor, CPU và heap**. Context `/internal` không tự được bảo vệ bằng mạng chỉ vì có tên như vậy. Nếu nó nằm trong cùng Engine với Connector public, endpoint có thể được truy cập trên cổng public trừ khi có cơ chế chặn thật.

| Thiết kế | Có nghĩa gì? | Không bảo đảm |
|---|---|---|
| Context `/demo` và `/internal` | Hai ứng dụng logic / đường dẫn URL | Tách process, CPU, heap hoặc network |
| Hai Connector cùng Service | Hai điểm vào cùng container tree | Port riêng chỉ phục vụ một Context |
| Hai Host cùng Engine | Routing theo Host header/virtual host | Mọi rủi ro host-header spoofing đã được xử lý |
| Hai JVM Embedded Tomcat riêng | Process/config/network độc lập hơn | Không có shared DB/secret failure domain |

Nếu yêu cầu bảo mật phân tách mạnh, một **process/container riêng** cùng mạng và IAM policy phù hợp thường dễ đánh giá hơn tự tạo “port admin” trong cùng Service rồi dựa vào mapping.

### 11.1. Context path và Hostname

- Dùng `addContext("", ...)` cho root application của Host.
- Dùng `addContext("/api", ...)` cho ứng dụng ở `/api`.
- Không dùng `"/"` làm root contextPath trong ví dụ này.
- `tomcat.setHostname("localhost")` và `tomcat.getHost()` liên quan virtual Host mà Context được thêm vào.
- Nếu muốn nhiều virtual Hosts, phải cấu hình Host/Engine có chủ đích và kiểm tra `Host` header; không xem thay hostname là firewall.

## 12. addContext so với addWebapp: hai kiểu bootstrap khác nhau

Đây là lựa chọn quan trọng nhất khi viết Embedded Tomcat:

| Tính năng | `tomcat.addContext("/demo", docBase)` | `tomcat.addWebapp("/demo", docBase)` |
|---|---|---|
| Mục đích | Context tối giản do Java tự cấu hình | Deploy web application theo kiểu WAR/exploded webapp |
| Default `web.xml` | **Không** tự áp dụng | Mặc định được áp dụng (có thể điều chỉnh) |
| `WEB-INF/web.xml`/web fragments | Không tự quét như triển khai webapp đầy đủ | Được xử lý theo deploy pipeline |
| `@WebServlet`, `@WebFilter` | Không tự quét | Có annotation/metadata processing theo cấu hình |
| `ServletContainerInitializer` | Không tự quét | Có SCI discovery/processing bình thường |
| Default servlet/static resources | Không mặc định | Có thể được cấu hình qua default web.xml |
| JSP | Không mặc định | Cần Jasper dependency và config JSP phù hợp |
| Quyền kiểm soát code | Tường minh, ít thành phần khởi tạo ngầm | Giống deploy WAR, nhiều cơ chế tự động |
| Dùng phù hợp | Servlet nhỏ, test/integration, API tự bootstrap | Legacy WAR, framework dựa trên metadata/SCI |

### 12.1. addWebapp trong thực tế

Giả sử có **exploded web application** thật:

~~~text
target/catalog-web/
  WEB-INF/
    web.xml
    classes/
    lib/
  index.html
~~~

Khi muốn để Tomcat đọc deployment descriptors/annotations thay vì tự đăng ký mọi Servlet:

~~~java
Path webRoot = Path.of("target/catalog-web")
        .toAbsolutePath().normalize();
Context deployed = tomcat.addWebapp("/catalog", webRoot.toString());
~~~

Đường dẫn thực tế phải tồn tại và chứa đúng cấu trúc nếu ứng dụng cần `WEB-INF/classes`, `WEB-INF/lib` và `web.xml`. Nếu bạn chỉ tạo một thư mục trống như ở ví dụ `addContext` rồi gọi `addWebapp`, điều đó **không tự tạo servlet hoặc business logic**.

### 12.2. Vì sao @WebServlet không hoạt động?

Ví dụ chỉ thêm:

~~~java
@jakarta.servlet.annotation.WebServlet("/hello")
public class HelloServlet extends jakarta.servlet.http.HttpServlet {
    // ...
}
~~~

vào classpath rồi gọi `addContext()` sẽ **không đủ** để Tomcat tự phát hiện Servlet. Bạn cần:

1. Đăng ký bằng `Tomcat.addServlet(context, "hello", ...)` + `context.addServletMapping("/hello", "hello")`; **hoặc**
2. Dùng `addWebapp()` với web application deployment layout đúng để annotation scanning/ServletContainerInitializer processing có thể hoạt động.

Nếu bạn thêm Servlet bằng cả annotation lẫn code vào một Context kiểu `addWebapp()`, cần tránh servlet-name/URL mapping trùng và hiểu quy tắc metadata precedence.

## 13. Lifecycle của Tomcat, Connector và Context bằng Java

Thứ tự thông thường:

~~~text
Construct:
  new Tomcat()
  setBaseDir()
  add Connector / Context / Servlet / mapping
       |
       v
Initialize/start:
  tomcat.start() -> Container lifecycle init/start
       |
       v
Running:
  listen socket, accept requests, Filter/Servlet
       |
       v
Graceful shutdown:
  orchestrator drains / readiness off
  tomcat.stop()
       |
       v
Destroy resources:
  tomcat.destroy()
~~~

Các thành phần Catalina thực hiện nhiều lifecycle events bên trong; code ở `main` không nên tùy tiện gọi `context.start()` hoặc `connector.start()` một cách độc lập khi Server/Service đang được Tomcat helper quản lý, trừ khi thiết kế dynamic administration và đã hiểu thứ tự.

### 13.1. Startup thất bại phải làm gì?

~~~java
Tomcat tomcat = new Tomcat();
try {
    // setBaseDir, thêm Connector, Context, Servlet...
    tomcat.start();
    // Chỉ đánh dấu readiness sau khi các dependency thiết yếu khỏe.
} catch (Exception startupFailure) {
    // Ghi log bảo vệ thông tin nhạy cảm; fail fast cho supervisor.
    try {
        tomcat.stop();
    } catch (Exception ignored) {
        // Không che root cause startup.
    }
    try {
        tomcat.destroy();
    } catch (Exception ignored) {
        // Có thể cần log cleanup error riêng.
    }
    throw startupFailure;
}
~~~

Đoạn này là **fragment về error handling**, không thay hoàn toàn main runnable ở mục 4. Trong sản phẩm thật, nên trích các bước setup/start/cleanup vào class quản lý lifecycle, tạo hook ở thời điểm phù hợp, tránh gọi stop/destroy **hai lần đồng thời** qua cả catch/finally và shutdown hook. Cần bảo đảm lỗi khởi động làm process trả exit code khác 0, để supervisor không báo healthy nhầm.

### 13.2. Shutdown hook và shutdown port

Ví dụ chính dùng `Runtime.addShutdownHook` và `CountDownLatch` để minh họa JVM lifecycle. Đây là cách khác với `tomcat.getServer().await()` mà nhiều ví dụ Tomcat standalone sử dụng. `Server.await()` phụ thuộc cấu hình **shutdown port**; với embedded default có thể không có shutdown listener như một server độc lập, nên không nên mặc định `await()` luôn chặn mãi.

**Không bật một shutdown socket trên interface public** chỉ để giữ JVM sống. Trong production, systemd/Kubernetes sẽ phát `SIGTERM` và giới hạn thời gian shutdown; ứng dụng nên đánh dấu not ready/drain trước khi dừng, trả connections về pool, dừng tasks và tắt sạch resources trong termination grace period.

## 14. Đăng ký Filter, Listener và SCI bằng code

Servlet không phải thành phần web duy nhất. Với `addContext()`, nếu cần Filter, Listener hoặc init parameters, bạn phải đăng ký chúng bằng API phù hợp.

### 14.1. Filter theo Catalina Context API

Ví dụ thêm Filter chỉ minh họa registration, giả định class `RequestIdFilter` đã được học viên viết:

~~~java
import org.apache.tomcat.util.descriptor.web.FilterDef;
import org.apache.tomcat.util.descriptor.web.FilterMap;

FilterDef def = new FilterDef();
def.setFilterName("requestIdFilter");
def.setFilterClass(RequestIdFilter.class.getName());
context.addFilterDef(def);

FilterMap map = new FilterMap();
map.setFilterName("requestIdFilter");
map.addURLPattern("/*");
context.addFilterMap(map);
~~~

Mẫu chỉ để hiểu cách API tương đương metadata trong `web.xml`. Filter class phải implement `jakarta.servlet.Filter`, được classloader phù hợp tìm thấy và được cấu hình dispatcher types nếu có async/forward/include. Không mặc định Tomcat tự tạo auth middleware hay CORS filter.

### 14.2. Application listener và init parameters

~~~java
context.addParameter("app.profile", "lab");
context.addApplicationListener(
        "com.example.embedded.ApplicationLifecycleListener");
~~~

`ApplicationLifecycleListener` cần implement đúng interface như `jakarta.servlet.ServletContextListener`. Cấu hình này phải được đăng ký trước startup/đúng phase lifecycle. Không dùng `context-param` hay system properties làm kho mật khẩu không kiểm soát.

### 14.3. ServletContainerInitializer có giới hạn riêng

`context.addServletContainerInitializer(initializer, classes)` cho phép chương trình thêm SCI một cách tường minh, nhưng theo JavaDoc `addContext()`, Tomcat **không tự scanning classpath** để tìm `@HandlesTypes` matches ở mode này. Nhiều framework dựa vào SCI/annotation scanning sẽ không hoạt động chỉ bằng cách đổi `addWebapp()` thành `addContext()` rồi giữ nguyên classpath.

## 15. Những gì thiếu khi làm JSP, static resources và WebSocket

Lựa chọn `addContext()` đơn giản hóa khởi động nhưng không kèm “hệ thống webapp đầy đủ”:

| Nhu cầu | Phải bổ sung/đánh giá |
|---|---|
| Chỉ xử lý HTTP qua Servlet | `tomcat-embed-core` + Servlet/mapping tường minh |
| Trả `index.html` và static assets | Default servlet/web resource mapping hoặc response handler tự viết |
| JSP | `tomcat-embed-jasper` tương ứng version, default web.xml/JSP Servlet và dependency hợp lệ |
| WebSocket | `tomcat-embed-websocket` và WebSocket initializer/config tương ứng |
| Jakarta Expression Language | EL dependency/config phù hợp, thường liên quan JSP/templates |
| WAR với annotations/`web.xml` | Dùng `addWebapp()` và đúng deployment directory/classloader |
| Spring MVC/framework khác | Framework bootstrap/SCI/Servlet registration theo hướng dẫn phiên bản |

Không để `tomcat-embed-core` ở version 11 mà `tomcat-embed-jasper`/`tomcat-embed-websocket` ở version 10.1 do transitive conflicts. Dùng **cùng nhánh và bản vá** khi phối hợp các Tomcat artifacts. Tránh nhét toàn bộ Tomcat standalone libs lẫn vào ứng dụng embedded rồi tạo duplicate classes.

### 15.1. Có thể tự đăng ký DefaultServlet không?

Tomcat có DefaultServlet và API cấu hình default mappings, nhưng phục vụ file tĩnh cần bảo đảm **đường dẫn, protected resources, MIME, cache headers, directory listing** được kiểm tra. Vì vậy ví dụ không tự bật default servlet mà dùng `HelloServlet` trả text. Với ứng dụng web chuẩn có static/JSP/metadata, `addWebapp()` thường ít lỗi hơn so với tự dựng từng default.

## 16. JNDI và resource trong Embedded Tomcat

Trong Tomcat embedded, **JNDI naming bị vô hiệu hóa mặc định** ở `Tomcat` helper. Nếu ứng dụng cần `java:comp/env/jdbc/MyDB`, không thể chỉ copy đoạn `<Resource>` của Tomcat standalone rồi nghĩ `InitialContext.lookup()` sẽ hoạt động.

Trước startup:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.enableNaming(); // Bật naming support.

// Sau đó cấu hình resource/Context naming resources tương ứng.
~~~

`enableNaming()` **không tự tạo JDBC DataSource**. Cần thêm `Context` naming resources hoặc GlobalNamingResources với `ResourceLink` theo thiết kế và cung cấp driver/factory + secrets ở classloader phù hợp.

### 16.1. Cấu hình JNDI Resource cục bộ bằng API

Ví dụ **minh họa từng bước** (chưa gồm JDBC driver/secret manager thật):

~~~java
import org.apache.tomcat.util.descriptor.web.ContextResource;

ContextResource resource = new ContextResource();
resource.setName("jdbc/Orders");
resource.setType("javax.sql.DataSource");
resource.setAuth("Container");
resource.setProperty("driverClassName", "org.postgresql.Driver");
resource.setProperty("url",
        "jdbc:postgresql://db.internal.example:5432/orders");
resource.setProperty("username", "orders_app");
resource.setProperty("password", "REPLACE_WITH_MANAGED_SECRET");
resource.setProperty("maxTotal", "15");
context.getNamingResources().addResource(resource);
~~~

Phải gọi `tomcat.enableNaming()` ở vị trí phù hợp trước khi start và thiết lập factory/driver/classpath/pool config đúng phiên bản. Ví dụ cố ý **không chứa credential thật**, chưa phải ứng dụng có thể kết nối DB ngay. Với Tomcat 10.1/11, kiểu JDBC DataSource vẫn là `javax.sql.DataSource` (Java SE), còn Servlet API đổi sang `jakarta.servlet.*`.

### 16.2. GlobalNamingResources và ResourceLink

Nếu nhiều Context phải dùng một resource global, cần đăng ký resource ở Server global naming context, sau đó cấp `ResourceLink` trong từng Context. Global resource không tự xuất hiện trong `java:comp/env` của mọi webapp. Cũng cần cân nhắc nếu việc share một JDBC pool/credential có tạo noisy-neighbor effect hoặc rủi ro quyền truy cập.

**Đừng đưa connection pool hoặc secret vào `static` field để “chia sẻ cho mọi Servlet”** nếu cần lifecycle/rotation/metrics đúng chuẩn; sử dụng DataSource/service được quản lý và đảm bảo close connections trong request. Nếu có framework quản lý DataSource, ưu tiên để framework làm một chủ thể cấu hình thay vì tạo thêm một pool bằng Tomcat JNDI song song.

## 17. TLS, reverse proxy và hiểu đúng scheme/port

Ví dụ chính chỉ dùng HTTP trên loopback vì mục tiêu của bài là **tạo Connector/Context/Servlet bằng mã**. Production có thể dùng hai mô hình chính:

~~~text
Mô hình A — TLS termination ở reverse proxy:

Internet --HTTPS--> Reverse proxy --HTTP private/loopback--> Embedded Tomcat
              certificate          trusted forwarding        Servlet

Mô hình B — TLS trực tiếp ở Tomcat:

Internet / internal client --HTTPS--> HTTPS Connector --> Embedded Tomcat
                                   SSLHostConfig/certificate
~~~

### 17.1. Một lỗi nguy hiểm: setSecure không bật mã hóa TLS

~~~java
connector.setScheme("https");
connector.setSecure(true);
~~~

Hai setter này thay đổi **cách Tomcat mô tả scheme/secure của request**, không tự bật TLS handshake hoặc cài certificate. **Không** dùng đoạn đó để tuyên bố HTTP port 8080 đã trở thành HTTPS.

Để có HTTPS Connector thực sự, cần cấu hình `SSLEnabled`, `SSLHostConfig`/`SSLHostConfigCertificate` hoặc API TLS tương ứng được Tomcat hỗ trợ, nạp key/certificate an toàn, chọn protocols/ciphers hợp lệ và test bằng một **client HTTPS xác minh chain/hostname**. Có thể để reverse proxy làm TLS termination, nhưng phải bảo vệ đoạn proxy → backend theo trust boundary thực tế.

### 17.2. Proxy headers không đáng tin một cách mặc định

Khi proxy phục vụ HTTPS public nhưng chuyển HTTP tới Tomcat, ứng dụng có thể nhìn `scheme=http`, `serverPort=8080` và IP client bằng IP proxy. Để URL redirects/cookies/access logs chính xác:

- Edge proxy xóa/ghi đè `X-Forwarded-*` giả mạo từ client.
- Tomcat chỉ tin forwarding headers đến từ proxy addresses được cho phép, ví dụ `RemoteIpValve` đặt trong pipeline ở vị trí phù hợp.
- Kiểm tra `request.getScheme()`, `isSecure()`, `getServerName()`, `getServerPort()` và IP ở môi trường staging.
- Bảo đảm cookie `Secure`, OAuth redirects và canonical URLs khớp hostname/scheme public.
- Không dùng raw `X-Forwarded-For` làm cơ sở phân quyền/rate-limit/audit nếu chưa có trusted proxy processing.

Chỉ cấu hình `setProxyName`/`setProxyPort`/`setScheme` theo topology đã kiểm chứng; chúng không thay thế thiết lập trust hoặc mã hóa.

## 18. Hardening HTTP Connector và Servlet endpoints

Embedded Tomcat không tự thừa hưởng mọi thiết lập `server.xml` hardened của một instance standalone. Các giá trị cần xét rõ:

| Nhóm | Ví dụ tham số/cơ chế | Mục đích |
|---|---|---|
| Network exposure | `address`, `port`, firewall, reverse proxy | Chỉ nghe interface/port được phép |
| Protocol | HTTP/1.1 NIO, HTTP/2, TLS policy | Chọn giao thức và hardening tương ứng |
| Request metadata | `maxParameterCount`, `maxPostSize`, request header limits | Giảm resource exhaustion/abuse |
| Connections/threads | `maxConnections`, `maxThreads`, `acceptCount` | Điều khiển concurrency/backpressure |
| Timeouts | `connectionTimeout`, `keepAliveTimeout`, async deadlines | Tránh giữ tài nguyên quá lâu |
| Methods | `allowTrace=false`, method handling của Servlet | Tránh bật hành vi không mong muốn |
| Response | Security headers, error pages, MIME, CORS | Bảo vệ browser và thông tin lỗi |
| Authentication | Realm/security constraints hoặc application framework | Không để admin/health endpoint public |
| Secrets | Vault/secret manager, OS permissions, key rotation | Tránh commit credential vào JAR/config |

Ví dụ cấu hình giới hạn tối thiểu **mang tính minh họa**:

~~~java
Connector connector = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
connector.setPort(8080);
connector.setProperty("address", "127.0.0.1");
connector.setAllowTrace(false);
connector.setMaxParameterCount(1000);
connector.setMaxPostSize(2 * 1024 * 1024);

if (!connector.setProperty("maxThreads", "100")) {
    throw new IllegalStateException("maxThreads not recognized");
}
if (!connector.setProperty("connectionTimeout", "10000")) {
    throw new IllegalStateException("connectionTimeout not recognized");
}
~~~

Đây là **fragment thay thế** cấu hình Connector trong mục 4, không tạo Connector mới thứ hai nếu mục đích là chỉnh port đó. Các giới hạn 100 threads, 1.000 parameters hay 2 MiB post-size chỉ để minh họa; chọn theo benchmark, HTTP contract, memory budget và security requirements thực tế. Một số thuộc tính Connector/ProtocolHandler có setter riêng; không suy rằng mọi property đều hỗ trợ qua cùng API hoặc vẫn có tên như cũ ở các nhánh Tomcat.

### 18.1. Không dùng maxThreads để giải quyết mọi timeout

Khi Servlet chờ JDBC pool/DB, tăng `maxThreads` có thể làm hàng chờ JDBC phình lên, không tăng goodput. Cần đồng thời xem Executor (nếu có), `maxConnections`, DB pool `maxTotal`, deadlines và proxy retries. Một embedded HTTP service vẫn có đầy đủ giới hạn performance như standalone Tomcat.

### 18.2. Root docBase và tài nguyên nhạy cảm

Đừng trỏ `docBase` vào thư mục chứa secret, source code, file backup, HPROF hoặc cấu hình runtime. Dù `addContext` không có default servlet, việc thêm static file servlet hoặc `addWebapp` về sau có thể khiến nội dung được phục vụ theo các URL không dự kiến.

## 19. Access log, application log và quan sát Embedded Tomcat

Giống standalone, Embedded Tomcat có JULI/container logs, application logs và `AccessLogValve`; chúng **không phải một loại log**. Nếu tự dựng `Tomcat.addContext()`, đừng giả định rằng AccessLogValve, metrics hoặc JMX exporter đã tự được cấu hình production.

Ví dụ thêm AccessLogValve vào Host hiện có, **trước `start()`**:

~~~java
import org.apache.catalina.valves.AccessLogValve;

AccessLogValve access = new AccessLogValve();
access.setDirectory("logs");
access.setPrefix("embedded_access");
access.setSuffix(".log");
access.setPattern("%a %t %m %U %s %b %{ms}T");
tomcat.getHost().getPipeline().addValve(access);
~~~

Đoạn này là fragment tùy chọn; thư mục log phải writable, có retention/rotation và không nằm trong web root. Trên Tomcat 10.1/11, `%{ms}T` ghi elapsed time theo milliseconds; không tự coi `%D` của Tomcat 9 và 11 có cùng đơn vị. Nếu deployment dùng container logging platform, phải có log collector đọc đúng nơi AccessLogValve ghi (nó không tự ghi stdout chỉ vì JULI ghi console).

### 19.1. Monitoring tối thiểu

- **Process/OS:** PID, JVM uptime, RSS, CPU, GC, threads, file descriptors.
- **Connector:** số connections, request/error counts, busy threads, processing time.
- **Servlet/application:** latency p50/p95/p99, in-flight, error rate, route, correlation ID.
- **Downstream:** JDBC pool active/wait, DB query latency, outbound requests/timeouts.
- **Deploy:** Tomcat/JDK version, image digest, config version, restart count.

JMX MBeans có thể xuất hiện dưới domain `Catalina`, ví dụ `Catalina:type=ThreadPool,*` và `Catalina:type=GlobalRequestProcessor,*`, tùy Connector/Executor. Đừng tự expose JMX/Manager webapp ra Internet; sử dụng agent hoặc endpoint metrics bảo vệ phù hợp.

### 19.2. Readiness không chỉ là port đang LISTEN

`tomcat.start()` thành công có nghĩa một số lifecycle components đã bắt đầu, **không nhất thiết database/schema/cache hoặc mọi route nghiệp vụ sẵn sàng**. Readiness có thể bị giữ false trong giai đoạn warm-up, và phải tắt trước drain shutdown. Không lấy response 200 của health Servlet tĩnh làm bằng chứng production dependencies đều khỏe.

## 20. Classloader và dependency pitfalls

Embedded làm giảm khoảng cách giữa application classpath và Tomcat libraries, nhưng **không xóa web application classloader** và không làm cho mọi JAR luôn có visibility giống nhau.

Các tình huống hay gặp:

1. `tomcat-embed-core` dùng Servlet API Jakarta, trong khi một thư viện cũ import `javax.servlet.*`: `ClassNotFoundException`/`NoClassDefFoundError` hoặc class cast failure.
2. Có hai Tomcat versions trong dependency graph: `NoSuchMethodError`/`LinkageError`.
3. Đăng ký Servlet bằng class-name nhưng class không thuộc loader mong đợi: startup/first request thất bại.
4. Dùng `addWebapp` cho exploded WAR mà lại đặt classes/JAR ở sai `WEB-INF/classes`/`WEB-INF/lib`.
5. Resource factory/JDBC driver không được loader đúng scope nhìn thấy, dẫn tới JNDI lookup fail.
6. Servlet instance do code tự tạo không nhận injection mà framework/container lẽ ra cung cấp.
7. Chuyển từ test classpath sang shaded fat JAR làm SCI scanning, service descriptors, nested JAR handling hoặc resource paths thay đổi.

### 20.1. Kiểm tra dependency consistency

Trong **project lab** của người học, có thể xem Maven dependency tree:

~~~bash
mvn dependency:tree -Dincludes=org.apache.tomcat.embed,jakarta.servlet
~~~

Mục tiêu là phát hiện Tomcat jars nhiều phiên bản và Servlet API trùng. Không xóa tùy tiện JAR chỉ vì thấy một dependency xuất hiện ở nhiều nhánh cây; hãy dùng dependency management/BOM và test runtime. Với Spring Boot, phiên bản Tomcat thường do BOM của Spring Boot quản lý, và thay đổi trực tiếp có thể làm framework không tương thích.

### 20.2. Không nhầm Servlet instance với Dependency Injection container

`new HelloServlet()` trong ví dụ là object Java được ứng dụng tạo trước, sau đó giao cho Tomcat. Nó không tự được Spring/CDI inject chỉ vì subclass `HttpServlet`. Nếu handler cần `DataSource` hoặc service, có thể truyền bằng constructor cho instance và quản lý vòng đời cụ thể, hoặc dùng framework/Servlet container integration được hỗ trợ.

## 21. Kiểm thử Embedded Tomcat bằng port ngẫu nhiên

Trong test chạy song song, hardcode port 8080 dễ gây `BindException`. API `Connector.setPort(0)` yêu cầu OS chọn **một port còn trống lúc bind**; sau khi server start, lấy `getLocalPort()`:

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir(testBaseDir);

Connector connector = new Connector(
        "org.apache.coyote.http11.Http11NioProtocol");
connector.setPort(0);
connector.setProperty("address", "127.0.0.1");
tomcat.getService().addConnector(connector);

Context context = tomcat.addContext("/demo", testDocBase);
Tomcat.addServlet(context, "hello", new HelloServlet());
context.addServletMapping("/hello", "hello");

try {
    tomcat.start();
    int port = connector.getLocalPort();
    // Tạo HTTP client và gọi http://127.0.0.1:{port}/demo/hello.
    // Assert: HTTP 200, đúng body và headers.
} finally {
    try {
        tomcat.stop();
    } finally {
        tomcat.destroy();
    }
}
~~~

**Đây là fragment test**, giả định `testBaseDir` và `testDocBase` là các đường dẫn absolute đã tồn tại và `HelloServlet` có sẵn; nó chưa phải class test có thể compile độc lập. Trong test framework thật, nên luôn dọn `Tomcat` khi startup/test failure, và kiểm tra resource leak (ports, executors, threads, temporary files).

### 21.1. Java HttpClient không cần thêm thư viện HTTP

JDK 17 có `java.net.http.HttpClient` để gọi một Embedded Tomcat test:

~~~java
java.net.http.HttpClient client =
        java.net.http.HttpClient.newHttpClient();
java.net.http.HttpRequest req = java.net.http.HttpRequest.newBuilder(
        java.net.URI.create("http://127.0.0.1:" + port + "/demo/hello"))
        .GET()
        .build();
java.net.http.HttpResponse<String> resp =
        client.send(req, java.net.http.HttpResponse.BodyHandlers.ofString());

if (resp.statusCode() != 200 ||
        !resp.body().equals("Hello from Embedded Tomcat")) {
    throw new AssertionError("Embedded servlet smoke test failed");
}
~~~

Với JUnit/AssertJ, nên thêm assertions trong test suite; fragment trên minh họa khả năng kiểm thử mà không phụ thuộc external HTTP client. HTTP client dùng trong test production phải có timeouts, và các tests có thể dùng ephemeral port và isolated temp directory để tránh tranh tài nguyên.

## 22. Packaging và triển khai không giống bài lab

Trong bài lab, `mvn compile exec:java` dùng Maven classpath để chạy trực tiếp, **không tạo executable fat JAR**. Muốn phân phối sản phẩm như `java -jar app.jar` cần một cơ chế packaging khác:

- Maven Shade/Assembly hoặc công cụ build được framework hỗ trợ, với kiểm tra service resources và duplicate classes.
- Container image dùng JRE phù hợp, non-root user, writable work/log dirs hoặc writable mounts.
- Supervisor/systemd/Kubernetes điều khiển SIGTERM, health, restart và graceful termination.
- Config bên ngoài artifact cho port/address/TLS/secrets, không hardcode từ lab.
- Dependency/SBOM/security scanning và nâng Tomcat/JDK theo chính sách patch.
- Observability, access logs, JMX/metrics, readiness/liveness và log shipping đã được thiết kế.

Không copy `pom.xml` và `main` lab rồi tự kết luận artifact đã “production ready”. Ngoài ra, một JAR self-contained có thể cần xử lý tài nguyên web theo cách khác với exploded WAR trên filesystem, nhất là khi dùng JSP/SCIs/annotations.

### 22.1. Ai sở hữu shutdown và config trong framework?

Nếu dùng Spring Boot hoặc framework có embedded Tomcat:

1. Framework tạo `Tomcat` và `Connector` ở lifecycle riêng.
2. Dùng supported customizer/hooks của framework để chỉnh Connector, servlet registrations, context path.
3. Tránh `new Tomcat().start()` lần thứ hai bên trong `@SpringBootApplication` nếu không chủ đích chạy **hai HTTP servers**.
4. Kiểm tra BOM/framework support matrix trước khi nâng trực tiếp Tomcat lên nhánh mới.

Học API Catalina giúp hiểu framework đang làm gì, nhưng **không có nghĩa nên tự thay framework bootstrap** trong ứng dụng đã có cơ chế lifecycle ổn định.

## 23. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `Connection refused` dù `tomcat.start()` không lỗi | Chưa gọi `getConnector()` hoặc `addConnector()` | Kiểm tra `Service.findConnectors()`, socket LISTEN, port/local address |
| `BindException: Address already in use` | Port/địa chỉ đang bị process khác dùng, tạo hai Connector trùng | Dùng `ss`/`netstat` phù hợp; test port `0` |
| `curl localhost` được, từ máy khác không vào | Bind `127.0.0.1` hoặc firewall/network namespace | Xác định đúng network exposure policy |
| 404 cho `/demo/hello` | Quên Servlet registration/mapping, context path sai | So `addContext("/demo")` và `addServletMapping("/hello","hello")` |
| 404 khi chỉ dùng `@WebServlet` | `addContext` không annotation-scan | Dùng registration bằng mã hoặc `addWebapp` đúng layout |
| 404 khi truy cập `index.html` | Không có default servlet ở programmatic Context | Chọn `addWebapp` hoặc config static Servlet đúng |
| 405 với POST | Servlet chỉ override `doGet` | Dùng đúng HTTP method; implement `doPost` nếu API cần |
| 500 khi servlet khởi tạo | Constructor/init exception, thiếu dependency | Startup logs, `loadOnStartup`, classpath |
| `ClassNotFoundException: jakarta.servlet.*` | Servlet dependency thiếu/sai scope/version | Maven tree, Tomcat embed-core |
| `NoClassDefFoundError: javax.servlet.*` | Thư viện cũ Tomcat 9 không tương thích Jakarta | Nâng/migrate dependency sang Jakarta |
| `NoSuchMethodError` ở Tomcat internals | Trộn các versions Tomcat artifacts | Pin cùng version, kiểm tra dependency tree |
| `NameNotFoundException` với JNDI | Quên `enableNaming()` hoặc chưa đăng ký Resource | NamingResources + driver/factory + scope |
| Tomcat báo start nhưng request sai scheme | Proxy headers/scheme/secure config không nhất quán | Kiểm tra TLS termination, RemoteIpValve, request API |
| HTTPS client báo `wrong version number` | Gửi TLS tới HTTP Connector, chưa bật TLS thực | Cấu hình HTTPS Connector/SSLHostConfig đúng |
| Reload mất Servlet mapping | `addContext` programmatic config không được dựng lại | LifecycleListener hoặc restart application process |
| Lỗi `Address already in use` trong tests song song | Hardcode port/lifecycle chưa dọn | `setPort(0)`, teardown cuối test |
| JVM không thoát sau khi test | Main/latch/hook/threads vẫn sống | Dùng test startup/stop/destroy có `finally` |
| Số request cao nhưng p99 tăng | Worker/DB pool/downstream saturation | JMX, access latency, thread dumps, DB metrics |

### 23.1. Runbook điều tra có trình tự

1. Ghi Tomcat/JDK version, build artifact, PID, BaseDir và actual Connector port.
2. Xác minh socket thực sự bind đúng IP:port; đừng đoán chỉ từ `setPort()`.
3. Xác minh Host/Context path, Servlet name và mapping bằng một request curl cụ thể.
4. Kiểm tra startup logs, servlet init failures, listener/Filter chain và classpath.
5. Nếu dùng `addWebapp`, xem WAR/WEB-INF/classes/lib/metadata layout và annotation scanning.
6. Nếu chạy sau proxy, ghép access/proxy logs, xác minh scheme/remote IP trust.
7. Nếu lỗi chỉ khi restart/reload, kiểm tra lifecycle, resources, port reuse và cleanup.
8. Với performance, đo Connector busy threads, heap, downstream và error rate; không tăng limits mù.
9. Sửa trong **đúng một nguồn cấu hình có hiệu lực** (bootstrap Java hoặc framework config), không tạo hai nguồn tranh nhau.
10. Chạy smoke tests và regression tests ở đúng port/Context sau khi sửa.

## 24. Những lỗi thiết kế cần tránh

- **“setPort(8080) là đủ để mở HTTP server.”** Không: default Connector cần được tạo bằng `getConnector()` hoặc thêm Connector riêng.
- **“Servlet đăng ký trực tiếp vào Connector.”** Không: Servlet thuộc `Context`/`Wrapper`, Connector đi qua Service/Engine routing.
- **“Servlet name chính là path.”** Không: `addServlet` và `addServletMapping` là hai bước.
- **“addContext() tự tìm @WebServlet.”** Không: nó không annotation-scan/default web.xml.
- **“Có docBase nên file tĩnh luôn truy cập được.”** Không: cần default servlet hoặc cơ chế static resources phù hợp.
- **“Đổi scheme=https nghĩa là đã bật TLS.”** Không: phải cấu hình TLS handshake/certificate.
- **“Port admin thứ hai chỉ phục vụ endpoint admin.”** Không khi cùng Service/Engine/Contexts nếu không có isolation/routing thật.
- **“Một Context là một JVM tách biệt.”** Không: nhiều Context có thể cùng heap, process, Connector.
- **“Tomcat nhúng không cần vận hành.”** Không: vẫn cần patching, TLS, access logs, GC, JMX, security và rollback.
- **“Không cần cleanup trong test.”** Sai: socket, thread, workDir có thể giữ resource.
- **“JNDI có sẵn như Tomcat standalone.”** Không: `Tomcat.enableNaming()` thường cần gọi tường minh.
- **“Trộn Tomcat 9 javax.servlet và Tomcat 11 jakarta.servlet vô hại.”** Không: khác API/binary compatibility.
- **“Code addContext reload vẫn giữ mọi registration.”** Không: JavaDoc cảnh báo có thể mất cấu hình khi reload.
- **“Ví dụ Maven exec:java đã tạo sẵn fat JAR.”** Không: phải có quy trình packaging riêng.

## 25. Thực hành A — dựng Embedded Tomcat từ con số không

**Điều kiện:** JDK 17+, Maven, localhost lab, port 8080 hoặc một port hợp lệ khác. Không triển khai code lab ra Internet và không mở Manager/JMX public.

1. Tạo Maven project `embedded-tomcat-lab` và copy POM ở mục 3.
2. Tạo `EmbeddedServer.java` hoàn chỉnh theo mục 4.
3. Chạy `mvn compile exec:java`; ghi lại log phiên bản và port thực.
4. Gọi `GET /demo/hello`, xác minh status 200 và body đúng.
5. Gọi `POST /demo/hello`, quan sát 405 vì chỉ `doGet` được implement.
6. Gọi `GET /demo/missing` và `GET /hello`, phân biệt lỗi mapping với context path.
7. Đổi `setPort(8080)` thành `setPort(0)`, in `getLocalPort()` rồi gọi port thực.
8. Thử xóa tạm dòng `addServletMapping()` trong project lab và xác nhận 404, sau đó phục hồi.
9. Thử chỉ giữ `tomcat.setPort(8080)` mà bỏ `getService().addConnector()` (và không gọi `getConnector()`); quan sát không có HTTP listener như mong đợi.
10. Dừng process bằng Ctrl+C, kiểm tra port đã được giải phóng và workDir/log có bị để lại không.

### 25.1. Câu hỏi sau lab

- Vì sao port TCP mở nhưng URL vẫn có thể 404?
- Khác nhau giữa context path `/demo` và Servlet mapping `/hello` là gì?
- Vì sao `addContext()` không nhận `@WebServlet`?
- Khi nào dùng `getConnector()`, khi nào dùng `Service.addConnector()`?
- Vì sao `setHostname("localhost")` không thay thế `address=127.0.0.1`?

## 26. Thực hành B — thêm nhiều thành phần và kiểm thử lifecycle

Trên project **lab riêng**:

1. Đăng ký thêm `/health/ready` bằng một Servlet trả 200 mà không tạo `HttpSession`.
2. Thêm một Filter ghi correlation ID **không chứa secret**; đo và log chỉ metadata phù hợp.
3. Thêm Context `/catalog` với Servlet `/items`, xác minh Context mapping riêng.
4. Thêm Connector thứ hai trên port 8081 loopback; xác nhận **cả hai Context** đều có thể đi qua cả hai ports cùng Service.
5. Kiểm tra hành vi khi quên `ServletMapping` hoặc map nhầm tên `Wrapper`.
6. Thử `addWebapp` trên một exploded webapp đơn giản để quan sát khác biệt so với `addContext`.
7. Thêm AccessLogValve vào Host và đo status/latency, đối chiếu log của `curl`.
8. Đổi `addContext` thành `addWebapp` với cấu trúc webapp có `@WebServlet`, kiểm tra annotation registration khi metadata đúng.
9. Viết integration test dùng port `0`, HTTP client `HttpClient` và `finally { stop; destroy; }`.
10. Thử startup failure do port trùng; xác nhận process báo lỗi và dọn resources.
11. Bỏ một dependency Tomcat **trong project lab**, quan sát lỗi classpath, sau đó khôi phục.
12. Mô phỏng gửi SIGTERM và kiểm tra shutdown hook trong khoảng thời gian cho phép, không gửi `SIGKILL` để kỳ vọng cleanup.

### 26.1. Kết quả mong đợi

| Kiểm thử | Kết quả kỳ vọng |
|---|---|
| `/demo/hello` | 200, body có nội dung từ Servlet |
| `/demo/missing` | 404 khi không có mapping |
| `POST /demo/hello` | 405 nếu chỉ implement GET |
| `/catalog/items` | Handler riêng của Context `/catalog` |
| HTTP port 8081 cùng Service | Cũng vào các Context hiện có trừ khi chủ đích cách ly bằng topology khác |
| Bind `127.0.0.1` | Không public trực tiếp trên interface ngoài |
| Port `0` | Lấy local port thật sau `start()` |
| Không có Connector | Không có HTTP listening socket |
| Stop/destroy | Port/socket và các resources được giải phóng theo lifecycle |
| JNDI lookup không enableNaming | Không có naming context theo mong đợi |

## 27. Checklist trước khi đưa Embedded Tomcat lên production

- [ ] Chọn Tomcat/JDK/Servlet API version được hỗ trợ, không lẫn `javax.servlet`/`jakarta.servlet`.
- [ ] Chỉ có **một chủ thể bootstrap** Tomcat (application hoặc framework), không khởi tạo server thứ hai ngoài ý muốn.
- [ ] Đã xác định rõ Connector nào nghe địa chỉ/port/giao thức nào, không có connector ngoài ý muốn.
- [ ] `address`/firewall/network policy đúng; backend private không bị expose trực tiếp.
- [ ] `setPort()` đi cùng `getConnector()` hoặc Connector tường minh đã thêm vào Service.
- [ ] Context paths/Servlet names/URL mappings có smoke tests cho 200, 404, 405.
- [ ] Nếu dùng `addContext()`, đã đăng ký Servlet/Filter/listener cần thiết bằng code; không dựa annotation scanning ngầm.
- [ ] Nếu dùng `addWebapp()`, WAR/exploded webapp structure, metadata, SCI, static/JSP/WebSocket phù hợp.
- [ ] Tất cả Tomcat embed artifacts pin cùng version, dependency tree không chứa xung đột.
- [ ] Work/base/docBase/log directories dùng đường dẫn có chủ đích, ACL/ownership và không lộ secret.
- [ ] HTTPS hoạt động **thật** tại Tomcat hoặc proxy; không chỉ set `scheme/secure` giả định.
- [ ] Proxy forwarding headers chỉ được tin từ danh sách trusted proxy; redirects/cookies test qua public URL.
- [ ] Authentication, authorization, CORS, CSRF, input limits, rate limit và response headers được áp dụng theo nghiệp vụ.
- [ ] JNDI cần bật naming và resource/factory/driver/secret được quản lý đúng scope.
- [ ] Servlet/thread/JDBC pool/resources được đóng khi graceful shutdown; không dựa shutdown hook cho crash/SIGKILL.
- [ ] Readiness/liveness và graceful drain đã được kiểm thử trên systemd/Kubernetes.
- [ ] Có access/application logs, metrics, JMX bảo vệ và correlation IDs không tiết lộ token.
- [ ] Có timeout/concurrency budgets và canary/load test, không tăng mọi giới hạn vô hạn.
- [ ] Có SBOM/vulnerability scanning, quy trình nâng Tomcat/JDK và rollback.
- [ ] Không expose `/manager`, shutdown port hoặc administrative endpoint cho Internet.
- [ ] Test parallel startup/stop/port reuse và cleanup trong CI.
- [ ] Mọi khác biệt giữa lab và production được ghi thành cấu hình/version-controlled và có owner.

## 28. Những điểm cần nhớ

- **Embedded Tomcat là Tomcat chạy trong ứng dụng Java**, không phải một Servlet API mới.
- `Tomcat.getService().addConnector()` (hoặc `getConnector()`) tạo điểm HTTP vào; `setPort()` một mình chưa tạo default Connector.
- `Tomcat.addContext()` tạo ứng dụng web nhẹ, **không tự scan annotations, SCI, default web.xml, JSP hay static default Servlet**.
- `Tomcat.addServlet()` đăng ký `Wrapper` theo tên; `Context.addServletMapping()` nối URL pattern với tên đó. Cả hai bước đều cần cho Servlet có thể nhận request.
- Final URL hình thành từ **Connector address/port + Context path + Servlet mapping**, có thể chịu thêm proxy rewriting.
- `Tomcat.addWebapp()` phù hợp triển khai WAR/exploded webapp có metadata và scanning bình thường, nhưng cần đúng layout/dependencies.
- Mọi cấu hình nên hoàn thành **trước start()**; ngữ nghĩa reload của `addContext` có thể làm mất registration bằng code.
- `stop()` và `destroy()` phải được quản lý theo lifecycle; port, thread, JDBC/HTTP clients, logs và tài nguyên ứng dụng cần cleanup.
- Embedded **không tự giải quyết** TLS, auth, proxy trust, JNDI, security limits, logging, observability hoặc safe deploy.
- Code Java có thể rất gọn, nhưng production cần startup failures, shutdown, smoke tests, dependency pinning và vận hành toàn diện.

## Tài liệu tham khảo

- [Apache Tomcat 11.0.29 — Tomcat Embedded Startup API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/startup/Tomcat.html)
- [Apache Tomcat 11 — Connector API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/connector/Connector.html)
- [Apache Tomcat 11 — Context API, Servlet mappings](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Context.html)
- [Apache Tomcat 11 — Wrapper API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Wrapper.html)
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Context Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/context.html)
- [Apache Tomcat 11 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-11.0-doc/jndi-resources-howto.html)
- [Apache Tomcat 11 — Valve Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion.html)
- [Apache Tomcat — Migration Guide to 11.0](https://tomcat.apache.org/migration-11.0.html)
- [Maven Central — tomcat-embed-core](https://central.sonatype.com/artifact/org.apache.tomcat.embed/tomcat-embed-core)

Khi tự tạo **Connector, Context và Servlet registration** bằng Java, điều cốt lõi là giữ **cấu trúc Catalina và vòng đời container** rõ ràng. Một server chạy được không chỉ cần `start()`; nó cần listener được bind đúng nơi, Context/URL routing không mơ hồ, Servlet đã được map, dependencies đúng phiên bản, tài nguyên được dọn an toàn và các ranh giới bảo mật/vận hành được kiểm chứng trước khi nhận tải production.
