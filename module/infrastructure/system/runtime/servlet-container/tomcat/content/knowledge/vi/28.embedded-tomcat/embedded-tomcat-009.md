# Đóng gói executable JAR với container nhúng

Trong mô hình truyền thống, ứng dụng Servlet được đóng gói thành `WAR` và triển khai lên một **Apache Tomcat** cài đặt độc lập. Với **Tomcat Embedded**, ứng dụng tự khởi tạo Servlet container khi tiến trình Java chạy, rồi đóng gói code ứng dụng và các thư viện Tomcat thành một **executable JAR** có thể khởi động bằng `java -jar`. Cách này rất phổ biến với Spring Boot, nhưng cũng thực hiện được bằng các API `org.apache.catalina.startup.Tomcat` và một build tool như Maven.

Tomcat nhúng không làm Servlet API biến mất: Connector, Context, Filter, Servlet, Session và lifecycle vẫn tồn tại. Thay đổi quan trọng là **ai tạo container, ai cấu hình nó, ai chịu trách nhiệm nâng cấp và ai dừng nó**. Khi Tomcat là dependency trong một bản build ứng dụng, vá lỗi Tomcat thường nghĩa là cập nhật dependency, kiểm thử và phát hành **artifact mới**, thay vì thay server binaries ngoài ứng dụng.

Bài học trình bày kiến trúc đóng gói, điểm khác nhau giữa thin/fat/shaded/nested JAR, cách khởi tạo Tomcat nhúng bằng Java thuần, cách đóng gói Spring Boot executable JAR, triển khai bằng JVM/container, xử lý cấu hình, log, TLS và graceful shutdown, cùng kiểm thử và chẩn đoán lỗi production. Các version dưới đây là **dòng công nghệ minh họa**, không tự suy ra bản patch mới nhất; phải pin version phù hợp với chính sách bảo mật và hệ điều hành khi triển khai.

## 1. Từ WAR trên Tomcat ngoài sang executable JAR

### 1.1. WAR truyền thống

~~~text
Tomcat process (cài riêng)
├── bin/                 scripts khởi động/dừng
├── conf/                server.xml, context.xml
├── lib/                 server/shared libraries
├── webapps/
│   ├── orders.war
│   └── reporting.war
└── logs/                container và access logs
~~~

Một server có thể host nhiều WAR, chia sẻ một JVM, Connector và một số resources. Người vận hành có thể redeploy riêng WAR mà không thay toàn bộ Tomcat, nhưng các ứng dụng cùng JVM có thể ảnh hưởng tới nhau qua CPU, memory và shared resources.

### 1.2. Tomcat Embedded

~~~text
java -jar orders-service.jar
└── JVM process của orders-service
    ├── main() hoặc framework launcher
    ├── Embedded Tomcat HTTP Connector
    ├── Servlet Context và Servlet/Filter
    ├── application services
    ├── JDBC/HTTP clients
    └── logging, metrics, background workers
~~~

~~~mermaid
flowchart LR
    S[Java source + dependencies] --> B[Maven/Gradle build]
    B --> J[Executable JAR]
    J --> P[JVM process]
    P --> T[Embedded Tomcat Connector]
    T --> C[Servlet Context]
    C --> A[Servlet/REST business logic]
    A --> D[(Database / downstream)]
    LB[LB / Reverse proxy] --> T
~~~

**Một executable JAR không tự động là một container image**. Đó là archive chạy bằng Java. Muốn chạy trên Kubernetes/OCI, thường xây image mang theo Java runtime và JAR, rồi thêm probes, resource limits và process lifecycle tương ứng.

### 1.3. So sánh hai mô hình

| Khía cạnh | Tomcat độc lập + WAR | Tomcat Embedded + JAR |
|---|---|---|
| Đơn vị triển khai | WAR trong server đã chạy | Process/JAR hoặc image chứa ứng dụng |
| Startup | Khởi động Tomcat, deploy WAR | Chạy main/launcher và tạo Tomcat |
| Phiên bản Tomcat | Quản lý tập trung ở server | Được pin trong ứng dụng/dependency BOM |
| JVM | Có thể nhiều WAR chung JVM | Thường một service trên một JVM |
| Classloader | Common classloader và WebappClassLoader riêng | JVM/app/Boot launcher; embedded context vẫn có classloader semantics |
| Configuration | CATALINA_BASE, server.xml, Context | Code/framework, env, CLI, external config |
| Nâng cấp | Update Tomcat ngoài ứng dụng | Build/test/release JAR hoặc image mới |
| Hot redeploy | Có thể redeploy Context riêng | Thường rolling replace cả tiến trình |
| Quan sát | Container JULI/access logs và WAR logs | Log/metrics do app + embedded container cung cấp |
| JSP/WAR resources | Tự nhiên với webapps | Cần bổ sung engine/resources và kiểm thử |
| Tài nguyên chung | Server có thể cấp Realm/Executor/JNDI chung | Phần lớn tự quản lý theo service |

Không có kết luận rằng embedded luôn hiệu năng hơn external: cùng Tomcat version và cùng workload, kết quả phụ thuộc Connector, thread pool, SQL, GC, network, TLS và cách lập trình. Lợi ích chính là **đóng gói, khả năng lặp lại và ownership**.

## 2. JAR chạy được là loại JAR nào?

Một file `.jar` là archive ZIP có manifest `META-INF/MANIFEST.MF`. `java -jar app.jar` cần một entry point (thường `Main-Class`), nhưng có entry point **không chứng minh có đủ dependencies**.

### 2.1. Thin JAR

~~~text
orders.jar
├── META-INF/MANIFEST.MF
└── com/example/orders/...
~~~

Thin JAR chỉ mang code ứng dụng; dependencies có thể nằm trong thư mục `lib/` riêng. Muốn chạy đúng phải có launcher/classpath phù hợp hoặc `Class-Path` manifest. Dùng `java -jar` với manifest chỉ chứa `Main-Class` mà không có Tomcat dependencies cần thiết thường dẫn tới `NoClassDefFoundError`.

### 2.2. Shaded/uber/fat JAR phẳng

Một plugin như Maven Shade có thể đưa classes từ `tomcat-embed-core` và dependencies vào cùng archive:

~~~text
embedded-demo.jar
├── META-INF/MANIFEST.MF  (Main-Class: com.example.embedded.Main)
├── com/example/embedded/...
├── org/apache/catalina/...
├── jakarta/servlet/...
└── META-INF/services/...
~~~

Đây là cách trực quan để học embedded Tomcat: một JAR chứa hầu hết classes và chạy qua standard JVM launcher. Tuy nhiên, khi nhiều JAR được ghép, có thể có **trùng resource**, `META-INF/services`, signed metadata, logging configuration, JSP/EL/TLD và web-fragment descriptors. Không shade/relocate mù quáng các package Tomcat hoặc Jakarta khi chưa kiểm thử.

### 2.3. Spring Boot executable JAR dùng nested dependencies

Spring Boot thường giữ nguyên JARs phụ thuộc dưới `BOOT-INF/lib` và dùng loader riêng:

~~~text
orders-service-1.0.0.jar
├── META-INF/MANIFEST.MF
├── org/springframework/boot/loader/...
└── BOOT-INF/
    ├── classes/com/example/orders/...
    └── lib/
        ├── spring-boot-*.jar
        ├── tomcat-embed-core-*.jar
        └── ...other-dependencies.jar
~~~

Manifest thường có `Main-Class` trỏ tới Spring Boot launcher và `Start-Class` trỏ tới main class của ứng dụng. Ở Boot hiện đại, có thể thấy:

~~~text
Main-Class: org.springframework.boot.loader.launch.JarLauncher
Start-Class: com.example.orders.OrdersApplication
~~~

Tên launcher phụ thuộc dòng Boot. Những JAR nằm trong `BOOT-INF/lib` **không được JVM classpath thường tự giải nén/nhận diện**; Spring Boot launcher chịu trách nhiệm. Vì thế không dùng `java -cp orders-service.jar com.example.orders.OrdersApplication` rồi cho rằng mọi nested JAR đã tự được nạp.

### 2.4. “Executable” không có nghĩa chmod là đủ

`java -jar` chạy file nhờ Java launcher và manifest. Gán `chmod +x app.jar` chỉ đổi Unix permission; một JAR thường không tự chạy như native executable. Spring Boot có tuỳ chọn fully executable archive với launch script, nhưng không cần tuỳ chọn đó để chạy `java -jar` trong production.

## 3. Chọn bộ phiên bản Java, Tomcat và Servlet tương thích

| Hệ sinh thái | Namespace Servlet | Java baseline theo dòng chính | Ghi chú |
|---|---|---|---|
| Tomcat 9 | `javax.servlet.*` | Java 8+ | Servlet 4.x |
| Tomcat 10.1 | `jakarta.servlet.*` | Java 11+ | Jakarta Servlet 6.0 |
| Tomcat 11 | `jakarta.servlet.*` | Java 17+ | Jakarta Servlet 6.1 |
| Spring Boot 2.x | Chủ yếu `javax.servlet.*` | Theo từng release Boot 2 | Không trộn app Jakarta mới |
| Spring Boot 3.x | `jakarta.servlet.*` | Java 17+ | Thường quản lý Tomcat 10.1 qua BOM |
| Dòng Boot mới | Theo BOM/framework đã chọn | Xác minh tương thích thực tế | Không tự thay Tomcat major |

Bài dùng **Java 17 + Tomcat 10.1** làm ví dụ nhất quán. Không hiểu “Tomcat 10.1” là một patch cố định; phải chọn bản vá an toàn theo chính sách của tổ chức. Khi chuyển từ Tomcat 9 sang Jakarta, phải đánh giá cả third-party filters, JAX-RS, Spring, security, websocket, JSP/EL và namespaces, không chỉ sửa imports.

## 4. Cách A: tự khởi tạo Tomcat nhúng với Java thuần

Project tối thiểu:

~~~text
embedded-tomcat-demo/
├── pom.xml
└── src/
    ├── main/java/com/example/embedded/Main.java
    └── test/java/...
~~~

Ứng dụng có `public static void main`, tạo Tomcat, Context và Servlet. Cố ý **đăng ký Servlet bằng code** để không phụ thuộc annotation/web-fragment scanning của WAR.

### 4.1. Main.java

~~~java
package com.example.embedded;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.apache.catalina.Context;
import org.apache.catalina.LifecycleException;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class Main {
    public static void main(String[] args) throws Exception {
        int port = Integer.parseInt(
                System.getenv().getOrDefault("PORT", "8080"));

        Path baseDir = Path.of(
                System.getProperty("java.io.tmpdir"),
                "orders-embedded-" + ProcessHandle.current().pid());
        Path docBase = baseDir.resolve("webroot");
        Files.createDirectories(docBase);

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(baseDir.toString());
        tomcat.setPort(port);
        tomcat.getConnector(); // Khởi tạo Connector nếu cần.

        Context context = tomcat.addContext("", docBase.toString());
        Tomcat.addServlet(context, "health", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest req,
                                 HttpServletResponse resp)
                    throws IOException {
                resp.setStatus(HttpServletResponse.SC_OK);
                resp.setContentType("text/plain;charset=UTF-8");
                resp.getWriter().println("ok");
            }
        });
        context.addServletMappingDecoded("/healthz", "health");

        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                try {
                    tomcat.stop();
                    tomcat.destroy();
                } catch (LifecycleException e) {
                    System.err.println("Tomcat shutdown failed: " + e);
                }
            }, "embedded-tomcat-shutdown"));

        tomcat.start();
        System.out.println("Embedded Tomcat started on port " + port);
        tomcat.getServer().await();
    }

    private Main() {}
}
~~~

**Phạm vi ví dụ:**

- `tomcat.addContext("", ...)` tạo root web Context; `Tomcat.addServlet`/`addServletMappingDecoded` đăng ký `/healthz`. Không cần WAR cho servlet được khai báo trực tiếp.
- `tomcat.getConnector()` bảo đảm HTTP Connector hiện diện trước khi start. Một Connector trong production còn cần bind address, proxy/TLS policy, thread/connections/timeouts phù hợp.
- `baseDir` và `docBase` cần quyền filesystem thích hợp; ở đây dùng thư mục tạm theo PID chỉ để demo. Production phải quản lý cleanup, disk quota và tránh cho docBase trỏ tới thư mục chứa secret.
- Shutdown hook cho phép cleanup khi JVM shutdown bình thường; **không bảo đảm chạy với SIGKILL hoặc container OOMKill**. Đối với Kubernetes cần xử lý SIGTERM, request draining và deadlines rõ.
- Endpoint `/healthz` chỉ phản hồi từ Servlet; **không kiểm tra DB, queue hoặc dependency** và chưa thể thay một readiness check production.
- Muốn Filter, JNDI, WebSocket, JSP/EL, session persistence hoặc HTTP/2/TLS, cần thêm dependencies/config và test. Đây không phải “Tomcat server.xml được chuyển nguyên trạng vào Java”.

### 4.2. Tại sao port có thể mở nhưng application chưa ready?

Listener HTTP đã bind chưa chắc bean khởi tạo xong, migration đã chạy hoặc downstream đã sẵn sàng. Nên tách **liveness** (process còn hoạt động) khỏi **readiness** (có thể nhận traffic). Một `200` từ demo health servlet chỉ chứng minh đường HTTP vào endpoint đã đáp ứng, không bảo đảm nghiệp vụ sẵn sàng.

## 5. Maven Shade: đóng gói embedded Tomcat thuần

Để minh họa Maven, `tomcat-embed-core` chứa Tomcat embedded và Servlet APIs liên quan. Từ đó dùng Maven Shade tạo JAR chứa dependencies và manifest.

### 5.1. pom.xml cho demo

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedded-tomcat-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <tomcat.version>REPLACE_WITH_APPROVED_10_1_PATCH</tomcat.version>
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
                <version>3.14.0</version>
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
                            <createDependencyReducedPom>false</createDependencyReducedPom>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>com.example.embedded.Main</mainClass>
                                </transformer>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ServicesResourceTransformer" />
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Phải thay giá trị placeholder của thuộc tính `tomcat.version`** bằng một bản Tomcat 10.1 patch đã phê duyệt trước khi build. Dependency lấy phiên bản từ Maven property này; ví dụ chủ ý không pin một bản patch có thể đã cũ.

`maven-shade-plugin` sẽ tạo JAR gộp code/dependencies và dùng `ManifestResourceTransformer` ghi `Main-Class`. `ServicesResourceTransformer` hỗ trợ merge `META-INF/services`, nhưng không xử lý tất cả trường hợp resource collisions/signatures/Servlet scanning. Với ứng dụng phức tạp, cần kiểm tra trùng entries và thư viện JSP/EL/web-fragments. Không relocation tùy tiện các package `org.apache.catalina` và `jakarta.servlet`.

### 5.2. Build, chạy và xác minh

Sau khi điền version, có JDK 17/Maven và dependencies hợp lệ:

~~~bash
mvn -B clean verify
java -jar target/embedded-tomcat-demo-1.0.0.jar
~~~

Ở một terminal khác:

~~~bash
curl -i http://127.0.0.1:8080/healthz
~~~

Kỳ vọng HTTP status `200` và body `ok`. Kiểm tra JAR thật:

~~~bash
jar tf target/embedded-tomcat-demo-1.0.0.jar
unzip -p target/embedded-tomcat-demo-1.0.0.jar META-INF/MANIFEST.MF
~~~

Kỳ vọng `Main-Class: com.example.embedded.Main` cùng các classes của Tomcat. `unzip` chỉ là tiện ích minh họa; dùng công cụ đọc ZIP tương ứng trên hệ điều hành thực tế.

Đối với một artifact định phát hành, chạy lệnh `java -jar` ở môi trường **không có Maven cache và không có Tomcat standalone** để chứng minh nó mang theo runtime dependencies cần thiết. Đừng kết luận `BUILD SUCCESS` đã chứng minh ứng dụng khởi động, nhận HTTP request, tắt sạch và vận hành đúng.

### 5.3. Giới hạn của shaded JAR

Shading phải được thử kỹ khi ứng dụng sử dụng:
- `META-INF/services`, Java ServiceLoader, logging SPI.
- `META-INF/web-fragment.xml`, ServletContainerInitializer, annotation scanning.
- JSP/EL/JSTL/TLD descriptors; embedded JSP có cấu hình riêng.
- WebSocket, TLS providers, JDBC drivers và security provider registrations.
- Resource lookup qua classpath hoặc WebappClassLoader.

Nếu chỉ dùng API REST với Spring Boot, **Boot repackaging thường là lựa chọn ít rủi ro hơn** so với tự ghép mọi dependency Tomcat thành một JAR phẳng.

## 6. Cách B: Spring Boot executable JAR mang theo Tomcat

Với dịch vụ REST/Servlet phổ biến, Spring Boot giúp giảm lượng code bootstrap: dependency `spring-boot-starter-web` thường kéo embedded Tomcat và Spring MVC, còn build plugin tạo executable JAR với loader hỗ trợ nested libraries.

### 6.1. Project và dependency

~~~text
orders-service/
├── pom.xml
└── src/main/
    ├── java/com/example/orders/
    │   ├── OrdersApplication.java
    │   └── HealthController.java
    └── resources/
        └── application.properties
~~~

POM ví dụ cho dòng Spring Boot 3.x tương thích Java 17/Jakarta Servlet:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>REPLACE_WITH_APPROVED_BOOT_3_PATCH</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>orders-service</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <java.version>17</java.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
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

**Placeholder bắt buộc:** thay `REPLACE_WITH_APPROVED_BOOT_3_PATCH` bằng phiên bản Spring Boot 3.x được tổ chức phê duyệt và còn được hỗ trợ. Parent/BOM của Boot chọn các dependency version tương thích, bao gồm Tomcat Embedded; **không tự đặt version Tomcat khác BOM mà chưa xác minh**. Nếu tổ chức sử dụng Spring Boot 4 hoặc dòng khác, phải thay POM và đối chiếu tài liệu đúng dòng thay vì sao chép major/version của ví dụ.

Không thêm `tomcat-embed-core` lần thứ hai chỉ vì thấy Tomcat được nêu trong bài. Starter Web thường đã kéo dependency tương ứng. Chỉ chuyển sang Undertow/Jetty hoặc thay scope dependencies sau khi đã hiểu dependency tree và yêu cầu deployment.

### 6.2. Main và HTTP controller

~~~java
package com.example.orders;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
~~~

~~~java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
public class HealthController {
    @GetMapping("/healthz")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }
}
~~~

Spring Boot scan các components theo package của `@SpringBootApplication` và khởi tạo embedded container trong quá trình startup. Endpoint `/healthz` chỉ minh họa mapping. Nó **không** phải readiness thật nếu database, queue hoặc cache bắt buộc chưa sẵn sàng.

### 6.3. application.properties

~~~properties
spring.application.name=orders-service
server.port=8080

# Cấu hình shutdown cần kiểm thử cùng LB/traffic thực tế.
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s

# Ví dụ bật probe endpoints của Spring Boot Actuator.
management.endpoint.health.probes.enabled=true
management.endpoints.web.exposure.include=health,info
~~~

Với Actuator, URL mặc định tương ứng thường gồm `/actuator/health` và các probe `/actuator/health/liveness`, `/actuator/health/readiness` khi kích hoạt cấu hình probes theo phiên bản. Các availability state của ứng dụng không thể thay hoàn toàn kiểm tra dependency: nên quyết định **dependency nào phải ảnh hưởng readiness** để tránh hiện tượng mất DB làm toàn bộ pods cùng restart hoặc bị rút khỏi LB một cách nguy hiểm.

Spring Boot có thể dùng environment variables hoặc command-line arguments để override properties. Ví dụ `SERVER_PORT=8081` (khi property binding của dòng Boot hỗ trợ) hoặc `--server.port=8081`; không cần rebuild JAR chỉ để đổi port.

### 6.4. Build và chạy Spring Boot JAR

Sau khi điền phiên bản parent:

~~~bash
mvn -B clean verify
java -jar target/orders-service-1.0.0.jar
~~~

Thử HTTP:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/actuator/health
~~~

Chạy với port khác:

~~~bash
java -jar target/orders-service-1.0.0.jar --server.port=8081
~~~

Quan sát nội dung JAR:

~~~bash
jar tf target/orders-service-1.0.0.jar
unzip -p target/orders-service-1.0.0.jar META-INF/MANIFEST.MF
~~~

Kỳ vọng thấy `BOOT-INF/classes`, `BOOT-INF/lib` và Spring Boot loader, không phải một thư mục `lib` tách rời nằm bên cạnh JAR. Maven plugin ở cấu hình phù hợp sẽ thực hiện **repackage** cho executable archive; một JAR Maven thường được tạo mà không chạy Boot plugin có thể không có loader/nested dependencies đúng.

**Đừng nói đã chạy thử chỉ vì tài liệu chứa lệnh.** Khi áp dụng trong repo thật, phải thực hiện build, dependency/manifest inspection và smoke test ở CI/staging. Trong quá trình học, có thể thêm integration tests và không dùng `-DskipTests` cho artifact phát hành.

## 7. JAR được đóng gói khác WAR ở phần resource/JSP ra sao?

Ứng dụng Servlet truyền thống có thể phụ thuộc thư mục `WEB-INF`, `web.xml`, JSP/TLD, file nằm tương đối dưới web root hoặc cấu hình Tomcat trong `conf`. Trong executable JAR, cần đánh giá lại từng giả định:

| Thành phần | Khi dùng WAR external | Khi dùng embedded executable JAR |
|---|---|---|
| Servlet class và filters | WAR classes/`WEB-INF/lib` | Classes/nested deps hoặc đăng ký chương trình |
| `web.xml`/web fragments | Tomcat scan WAR deployment | Tùy embedded bootstrapping/scan/framework |
| JSP | Tomcat Jasper và JSP resources | Thường cần `tomcat-embed-jasper`, classpath/resource layout; có giới hạn khi Boot executable JAR |
| Static assets | Context docBase/DefaultServlet | Resources trong JAR, static resource handler hoặc docBase |
| `server.xml` | Cấu hình server Tomcat | Thường thay bằng code/framework properties |
| Tomcat JNDI Resource | `context.xml`/server config | Phải đăng ký container resource phù hợp hoặc thay bằng framework DataSource |
| Logging | JULI/container + app logging | App/framework logging và container logs trong cùng JVM |
| HTTPS certificate | Server keystore/config | App config/secret mount hoặc reverse proxy TLS |

Một ứng dụng JSP cũ chạy tốt bằng WAR không chắc chuyển sang executable JAR chỉ bằng cách đổi Maven `<packaging>jar</packaging>`. Với Spring Boot, JSP thường có những hạn chế trong executable JAR do servlet container/JSP resource discovery; nếu vẫn cần JSP, cần tra cứu cấu hình được hỗ trợ (có thể dùng executable WAR) và kiểm thử. Đối với API/HTML mới, template/static assets được framework hỗ trợ có thể dễ đóng gói JAR hơn.

### 7.1. Tránh dùng filesystem path mặc định từ WAR

Trong JAR, resource nằm **bên trong archive** không nhất thiết có `File` path vật lý. Đừng dựa vào:

~~~java
new java.io.File("src/main/resources/config.json")
~~~

để chạy trên production. Tệp source directory chỉ có mặt trong project checkout, không có trong image chỉ chứa JAR. Đọc static resource bằng classpath:

~~~java
try (var in = OrdersApplication.class.getResourceAsStream("/config.json")) {
    if (in == null) {
        throw new IllegalStateException("Missing packaged resource");
    }
    // Parse content từ InputStream, không giả định có File path.
}
~~~

Dữ liệu cần ghi thay đổi thường xuyên (uploads, exports, temp, generated documents) phải nằm **ngoài application JAR**, với vị trí lưu, quota, permissions, cleanup và durability rõ ràng. Không ghi vào `BOOT-INF/classes` hoặc cố sửa file `.jar` đang chạy.

## 8. Configuration: artifact bất biến và môi trường bên ngoài

Đóng gói JAR giúp cùng một artifact triển khai nhiều môi trường, nhưng chỉ khi cấu hình không bị hardcode vào binary.

### 8.1. Tách build-time và runtime configuration

| Nhóm | Ví dụ | Nên quản lý ở đâu |
|---|---|---|
| Build-time | Java major, Tomcat/Boot version, dependency graph | POM/Gradle lock/BOM và CI |
| Runtime non-secret | Port, log level, feature flags, connection limits | Environment/config file/CLI có kiểm soát |
| Runtime secret | DB password, OAuth client secret, keystore password | Secret manager/mounted secret với quyền tối thiểu |
| TLS identity | Server key/certificate, truststore | Managed files/secret mount, không commit vào JAR |
| Per-instance state | Temp directory, local cache, PID-specific logs | Volume/ephemeral storage rõ lifecycle |
| Shared state | Database, cache, message broker, distributed sessions | Dịch vụ ngoài JVM với HA và backup |

Spring Boot có thứ tự ưu tiên configuration sources và quy tắc binding; hãy xác nhận chính sách của phiên bản dùng trong tổ chức. Với raw Tomcat `Main.java`, code `System.getenv().getOrDefault("PORT", "8080")` chỉ đọc đúng biến đã lập trình; không tự có các property của Spring Boot.

### 8.2. Không đưa secrets vào `application.properties` được package

Ngay cả khi repository private, secrets nhúng trong JAR vẫn có thể bị giải nén từ artifact/image registry. Tránh commit plaintext credentials, private keys hoặc tokens vào `src/main/resources`. Dùng cơ chế secret injection có kiểm toán và rotation. Ở mức application log, cũng không in environment hoặc config map toàn bộ vì có thể lộ secrets.

### 8.3. Bind address và reverse proxy

Khi chạy trực tiếp trên host hoặc trong container, phải xác minh Connector lắng nghe trên interface mong muốn. Một server bind `127.0.0.1` bên trong container sẽ không tự truy cập được qua port publishing/Service bên ngoài. Ngược lại, bind mọi interface trên host public có thể vô tình lộ Tomcat backend không qua TLS/auth của proxy.

Thông thường reverse proxy/load balancer là public ingress, còn Tomcat chỉ nhận traffic từ trusted network. Cấu hình `RemoteIpValve`, forwarded headers, client IP, scheme, host và redirects phải chỉ **tin proxy đã được phê duyệt**; không tin nguyên `X-Forwarded-For`/`X-Forwarded-Proto` từ Internet client.

## 9. TLS, HTTP/2, sessions và kết nối dài

### 9.1. TLS termination

Hai mô hình phổ biến:

~~~mermaid
flowchart TD
    C[Browser] -->|HTTPS| P[Trusted proxy / LB]
    P -->|HTTP nội bộ hoặc mTLS| T[Embedded Tomcat]
    T --> A[Application endpoints]
~~~

Hoặc embedded Tomcat trực tiếp phục vụ HTTPS khi tổ chức có nhu cầu. Khi trực tiếp terminate TLS tại Tomcat, app phải quản lý certificate, key/trust material, TLS versions/ciphers, renewals và listener security. Khi proxy terminate TLS, cần quản lý trust boundary cho forwarded headers và redirect/cookie Secure flags đúng với scheme mà client nhìn thấy.

**Không mặc định proxy→Tomcat HTTP là phù hợp trong mọi môi trường.** Trong mạng không tin cậy hoặc theo policy bắt buộc mã hóa end-to-end, cần TLS/mTLS cho đoạn nội bộ và kiểm thử certificate validation.

### 9.2. HTTP/2, WebSocket và SSE

Embedded Tomcat hỗ trợ các protocol/features tùy version/Connector/dependencies. Chỉ đổi sang executable JAR không có nghĩa HTTP/2, WebSocket hoặc SSE tự vận hành chính xác qua proxy.

- WebSocket cần module/dependency tương thích và handling HTTP Upgrade/extended CONNECT theo hạ tầng.
- SSE cần kiểm soát proxy response buffering, heartbeat và timeouts.
- Long-lived connections tiêu thụ socket/state và ảnh hưởng graceful draining.
- HTTP/2 và native TLS có yêu cầu riêng về Connector/JDK/security config.
- Access logs có thể hoàn tất khi request/stream kết thúc, không nhất thiết ngay lúc handshake.

### 9.3. Session khi thay cả JVM

Với external Tomcat hot redeploy, session có thể bị invalidate hoặc serialize tùy policy và ứng dụng. Với executable JAR, rolling replace **toàn JVM** làm in-memory sessions trên instance cũ biến mất khi process dừng, trừ khi đã có giải pháp bảo toàn/đồng bộ phù hợp.

Nếu dùng `JSESSIONID` với nhiều replicas, quyết định sticky session, external session store, session serialization và logout/session rotation. Không lưu JDBC Connection, thread hoặc non-serializable resource trong session. Với WebSocket, reconnect và resume protocol của ứng dụng phải được thiết kế khi node bị drain.

## 10. JVM process, graceful shutdown và signal handling

Trong mô hình JAR, một service thường có một tiến trình Java duy nhất. Hệ thống vận hành sẽ gửi termination signal khi deploy/scale/restart. Chất lượng shutdown quyết định request đang xử lý, session, WebSocket và background jobs có được đóng đúng hay không.

### 10.1. Quy trình dừng đề xuất

~~~mermaid
sequenceDiagram
    participant O as Orchestrator / systemd
    participant L as Load Balancer
    participant P as Java process
    participant T as Embedded Tomcat
    participant D as DB / dependencies
    O->>P: SIGTERM / requested shutdown
    P->>L: Readiness chuyển sang not-ready
    L-->>P: Ngừng gửi request mới sau propagation
    P->>T: Graceful shutdown
    T->>T: Hoàn tất in-flight trong deadline
    P->>D: Close app-owned pools/clients/tasks
    P-->>O: Process exits
~~~

Đây là **mục tiêu vận hành**, không phải một sequence Tomcat hoặc Kubernetes tự đảm bảo đúng mọi bước. Readiness propagation có độ trễ; proxy có thể tiếp tục gửi request trong giai đoạn drain. Nên thiết kế idempotent endpoints, retries có giới hạn, client reconnect và preStop/drain policy có kiểm soát.

### 10.2. Spring Boot graceful shutdown

Ví dụ thuộc tính Boot 3:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

Nó kích hoạt shutdown strategy của embedded web server theo implementation, nhưng không tự bảo đảm mọi custom Executor, message consumer, WebSocket hoặc I/O kéo dài kết thúc kịp. Phải cấu hình lifecycle/shutdown của những resources do app tạo, đồng bộ với orchestrator termination grace period và thử với request đang xử lý.

### 10.3. Raw embedded Tomcat và shutdown hook

Ở ví dụ `Main.java`, Java shutdown hook gọi `tomcat.stop()`/`tomcat.destroy()`. Đây chỉ là bước đầu:

- Ngừng nhận request mới theo readiness/LB policy trước khi dừng Connector.
- Dừng custom background jobs bằng `cancel/shutdown/awaitTermination` hữu hạn.
- Đóng HTTP/JDBC clients đúng ownership; Tomcat-managed Context resources có lifecycle riêng.
- Ghi logs/error khi shutdown thất bại, không chặn vô hạn.
- Với `SIGKILL`/OOM crash, shutdown hooks không chạy; cần durable jobs và recovery/idempotency.

Nếu một ứng dụng tạo nhiều Tomcat instances/Connectors trong cùng process, quản lý ownership và thứ tự shutdown rõ; đừng để một hook vô tình đóng shared resource của ứng dụng khác.

## 11. Đóng gói JAR vào container image

Một image thường chứa Java runtime, JAR và những resources cần thiết. Không cần cài một Tomcat standalone nữa khi ứng dụng đã có embedded server.

Ví dụ Dockerfile hai giai đoạn cho Spring Boot JAR:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /workspace
COPY pom.xml ./
COPY src ./src
RUN mvn -B -DskipTests package

FROM eclipse-temurin:17-jre
WORKDIR /app
RUN groupadd -g 10001 app && \
    useradd -u 10001 -g app -m app
COPY --from=build /workspace/target/orders-service-1.0.0.jar /app/app.jar
USER app
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

**Chỉ minh họa Dockerfile, không phải image đã được build/scan.** Khi dùng thật:

- Pin cả JDK/Maven runtime base image bằng **tested digest**, không chỉ tag có thể thay đổi.
- Test image và SBOM, scan CVEs của OS/JDK/Tomcat/Boot trước khi publish.
- Không package secret vào build context, layer hoặc build arguments.
- Chạy non-root, thiết lập filesystem permissions; nếu dùng read-only root filesystem, mount writable temp/log directories theo nhu cầu Tomcat/JVM.
- Không để Maven `-DskipTests` thành bước kiểm chứng duy nhất; chạy unit/integration/security tests trước khi phát hành.
- Thư mục `target/orders-service-1.0.0.jar` phải đúng artifact name do build tạo. CI nên kiểm tra tồn tại đúng một executable JAR mong đợi.
- Dùng exec-form `ENTRYPOINT` để Java nhận signal; tránh shell wrapper không `exec` khiến SIGTERM không tới process Java.

`EXPOSE 8080` chỉ khai báo metadata của image, **không** tự publish port ra Internet. Khả năng route traffic còn phụ thuộc container runtime/Kubernetes Service, NetworkPolicy, ingress và Connector bind address.

### 11.1. JVM memory và CPU trong container

JDK hiện đại hiểu cgroup resource limits ở mức độ phụ thuộc JDK/runtime. Vẫn cần quan sát:

- Java heap `-Xmx` hoặc `-XX:MaxRAMPercentage` theo chính sách.
- Native/direct buffers, metaspace, thread stacks và code cache ngoài heap.
- Container CPU quota/throttling, GC pauses và process RSS.
- Connection count, Tomcat busy threads, JDBC pool budget.
- Temporary storage: upload spool/JSP compile/cache có thể cần disk; tmpfs có thể tính vào memory limit.

**Đừng đặt `-Xmx` bằng toàn bộ container memory limit**. JVM còn nhiều bộ phận native, và một request upload lớn có thể dùng buffers/disk tạm ngoài heap. Tăng Tomcat `maxThreads` trong container có CPU/memory nhỏ cũng có thể làm latency và GC tệ hơn.

### 11.2. Image layering và build reproducibility

Spring Boot hỗ trợ xây layer riêng cho dependencies/application theo tooling phù hợp, giúp cache image layers hiệu quả hơn khi chỉ thay business code. Tuy nhiên, cache build **không thay thế pin versions và kiểm tra provenance**.

Artifact nên có version, commit/build ID, SBOM, checksum và kết quả smoke test. Phát hành lại một artifact với cùng version nhưng nội dung khác làm rollback/debug khó hơn. Ưu tiên immutable artifacts và revision rõ ràng.

## 12. Chạy như một service trên VM

Executable JAR không bắt buộc phải chạy trong Docker/Kubernetes. Trên VM Linux, có thể dùng systemd để quản lý tiến trình, restart policy, signal và log.

Ví dụ unit minh họa:

~~~ini
[Unit]
Description=Orders Java service with embedded Tomcat
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=orders
Group=orders
WorkingDirectory=/opt/orders
EnvironmentFile=-/etc/orders/orders.env
ExecStart=/usr/bin/java -jar /opt/orders/orders-service.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=45

[Install]
WantedBy=multi-user.target
~~~

Đây là **mẫu vận hành**, không phải chỉ dẫn tự ý cài unit vào host đang chạy production. Cần tạo user, kiểm tra quyền file và Java executable path, quản lý environment/secrets bằng cơ chế được phê duyệt. Nếu thông tin nhạy cảm được đưa vào environment file, phải bảo vệ file và tránh in environment trong diagnostics. Logs stdout/stderr có thể được systemd/journald thu thập; tránh ghi trùng quá nhiều kênh và đặt retention hợp lý.

**TimeoutStopSec** cần lớn hơn hoặc tương thích với application graceful shutdown deadline và thời gian LB draining; sau khi quá hạn, service manager có thể buộc dừng. Một tiến trình bị kill chưa hoàn tất cleanup không được coi là dừng sạch.

## 13. Logging, JMX, metrics và health trong embedded Tomcat

Trong embedded model, Tomcat không nhất thiết có sẵn `logs/catalina.out` và layout `CATALINA_BASE/conf` giống server cài riêng. Log startup/container và business code có thể đi vào các backend khác nhau tuỳ framework.

### 13.1. Log có correlation ID

Bộ log tối thiểu nên phân biệt:

- Application events và exceptions, kèm service/version/instance.
- HTTP access log có method, path đã chuẩn hóa, status, duration và request ID.
- Embedded Tomcat startup, Connector errors, TLS, deployment and lifecycle warnings.
- Structured logs cho outbound HTTP/JDBC failures và request correlation.

Với Spring Boot có các thuộc tính hỗ trợ Tomcat access log theo version, chẳng hạn:

~~~properties
server.tomcat.accesslog.enabled=true
server.tomcat.accesslog.pattern=%h %t "%r" %s %b %D
~~~

Các thuộc tính về directory/file prefix và pattern cần đối chiếu bản Boot/Tomcat cụ thể. Khi bật access log viết file trong container, phải có **writable directory**, collector và rotation/retention phù hợp. Một kiến trúc dùng ingress access logs và app structured stdout có thể không cần bật mọi loại access log trùng lặp.

### 13.2. JMX và Actuator

Dùng metrics từ Tomcat/JVM để theo dõi:

| Tầng | Metric/góc nhìn | Lỗi có thể phát hiện |
|---|---|---|
| HTTP edge | RPS, response status, p95/p99 latency | User-facing lỗi/timeout |
| Tomcat Connector/Executor | Busy threads, max threads, open connections | Worker saturation, socket pressure |
| JVM | Heap/GC pause, CPU, threads, RSS/native | Memory/GC/CPU pressure |
| App | Request timers, errors by route template | Nút thắt endpoint và regression |
| JDBC pool | Active/idle, waiters, borrow timeout | DB connection contention |
| Downstream | HTTP client timeout/retry, DB query latency | Bottleneck ngoài Tomcat |
| Deployment | Build/version, readiness, startup time | Release lỗi hoặc cấu hình drift |

Tên JMX MBeans và Prometheus series **không cố định giữa các exporters/versions**. Đừng copy rule alert dựa trên một metric name chưa xác nhận. Một endpoint `/healthz` luôn trả 200 cũng không phát hiện DB down; cần SLO/synthetic checks và readiness design theo dependencies.

**Không public JMX và các Actuator endpoints nhạy cảm.** Nếu expose metrics, heap dumps, env/config properties hoặc thread dumps thì phải bảo vệ bằng network ACL, authentication và RBAC; tránh vô tình xuất secrets qua endpoint. Với Actuator, chỉ expose những endpoints cần thiết cho mục đích đã phê duyệt.

## 14. Kiểm thử artifact như một sản phẩm độc lập

Một bản build Maven thành công mới chỉ chứng minh compile/package goals đã chạy. Một executable JAR tốt phải vượt qua kiểm tra ở **build, manifest, process, HTTP, shutdown và release**.

### 14.1. Quy trình kiểm chứng tối thiểu

~~~mermaid
flowchart TD
    S[Source + dependency lock/BOM] --> B[Compile & tests]
    B --> P[Package executable JAR]
    P --> M[Verify manifest & bundled dependencies]
    M --> R[Run in clean runtime]
    R --> H[HTTP readiness & negative smoke tests]
    H --> G[SIGTERM graceful shutdown test]
    G --> C[Image/SBOM/security scan]
    C --> A[Canary + monitored rollout]
~~~

1. Kiểm tra Java release và Tomcat/Boot dependency tree.
2. Chạy unit/integration tests; build artifact JAR chính xác.
3. Kiểm tra manifest, `Main-Class`, loader và dependencies bên trong JAR.
4. Khởi chạy ở clean runtime chỉ có Java, không dựa vào Maven classpath.
5. Gửi HTTP requests để xác nhận port, context path, response status.
6. Thử endpoints cần auth, invalid input, missing configuration và startup failure.
7. Gửi SIGTERM hoặc dùng orchestrator stop; xác nhận log dừng và in-flight behavior.
8. Kiểm tra image/security/third-party dependencies, SBOM và version metadata.
9. Canary một instance, đo SLI/errors/latency/memory sau rollout.

### 14.2. Câu hỏi phải trả lời được sau packaging

- JAR có chứa đúng `tomcat-embed-core` và các runtime dependencies không?
- `java -jar` có hoạt động khi copy riêng JAR qua host chỉ có JRE/JDK tương thích?
- App có bind đúng interface/port và không mở unintended public endpoint?
- Nếu `PORT`/`SERVER_PORT` sai hoặc port đã dùng, app báo lỗi và exit rõ?
- Logs có request ID, build version và startup/shutdown events?
- Liveness/readiness phản ánh đúng trạng thái và không tạo restart storm?
- App có đóng scheduler, JDBC/HTTP clients và cho requests hoàn tất trong deadline?
- Sessions/WebSockets sẽ ra sao khi process được thay bằng bản mới?
- Đường dẫn temp/keystore/resource hoạt động với read-only filesystem và user non-root?

### 14.3. Smoke test chạy sau khi build

~~~bash
# Kiểm tra artifact và manifest trước.
jar tf target/orders-service-1.0.0.jar
unzip -p target/orders-service-1.0.0.jar META-INF/MANIFEST.MF

# Chạy JAR ở môi trường staging riêng (terminal khác).
java -jar target/orders-service-1.0.0.jar --server.port=8081

# Kiểm tra HTTP qua cổng staging.
curl -i http://127.0.0.1:8081/healthz
curl -i http://127.0.0.1:8081/actuator/health
~~~

Đây là một chuỗi lệnh tham khảo, không phải bài test đã chạy trong workspace. Khi triển khai trong CI, cần đảm bảo process được quản lý và dọn sau test, port không xung đột, logs/artifacts được lưu lại khi fail; đừng chạy JAR nền một cách không kiểm soát.

### 14.4. Test lỗi và shutdown

Không chỉ test status 200. Hãy thử các tình huống:

| Tình huống | Điều nên quan sát |
|---|---|
| Port đã được dùng | Startup fail rõ; service manager không báo healthy |
| Thiếu runtime secret | Fail fast hoặc readiness không nhận traffic, không in secret |
| Java runtime không tương thích | `UnsupportedClassVersionError`; CI bắt version mismatch |
| Tomcat servlet namespace sai | ClassNotFound/NoClassDefFound, route startup failure |
| Proxy chưa route tới container | Edge `502/503` nhưng app có thể healthy nội bộ |
| Một instance bị SIGTERM | LB drain, in-flight requests kết thúc/hết deadline hợp lý |
| Rolling restart với sessions | Login/session continuity theo kiến trúc đã chọn |
| WebSocket/SSE đang mở | Reconnect/disconnect policy và proxy idle timeout |
| Database down | Không nhầm liveness với readiness, tránh mass restart |
| Container memory quota thấp | GC/native pressure, OOMKill và resource alerts |
| Filesystem read-only | Temp/log behavior và startup failure có thể dự đoán |
| Dependency CVE mới | Pipeline phát hiện và rebuild artifact/version được pin |

## 15. Các lỗi packaging và runtime thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
|---|---|---|
| `no main manifest attribute` khi `java -jar` | Thiếu `Main-Class` hoặc plugin repackage/shade chưa chạy | Đọc `META-INF/MANIFEST.MF`, kiểm tra build goal/plugin |
| `Could not find or load main class` | Sai entry point/package hoặc nested JAR không qua launcher | Kiểm tra manifest và layout JAR |
| `NoClassDefFoundError: org/apache/catalina/...` | Embedded Tomcat không được gộp/đưa vào runtime classpath | Kiểm tra dependency packaging, Shade hoặc Boot repackage |
| `ClassNotFoundException` cho Servlet/Jakarta | Trộn `javax` và `jakarta`, sai Tomcat/Boot major | Chọn bộ versions/namespace tương thích |
| `UnsupportedClassVersionError` | Build bằng Java mới hơn runtime | Kiểm tra JDK build `--release` và Java chạy thực tế |
| Spring Boot JAR có code nhưng thiếu `BOOT-INF/lib` | Tạo plain jar thay vì executable repackaged jar | Kiểm tra `spring-boot-maven-plugin`/build |
| JAR có dependencies nhưng ServiceLoader không thấy provider | Shade gộp thiếu `META-INF/services` | Kiểm tra Shade transformers/metadata collision |
| JSP/TLD/ServletInitializer không chạy | Resource scanning hoặc layout executable JAR khác WAR | Kiểm tra Jasper/EL/JSP packaging và supported mode |
| Port 8080 đã bị chiếm | `BindException: Address already in use` | Xác định listener, đổi port hoặc giải phóng đúng process |
| Ứng dụng chạy local nhưng không tới từ Docker/K8s | Bind loopback hoặc network/Service route sai | Xác minh bind address, container port, ingress/firewall |
| `404` sau deploy | Sai Context path, controller mapping hoặc route proxy | Kiểm tra `server.servlet.context-path`/Servlet mapping |
| HTTP redirect sai scheme sau HTTPS proxy | Trust forwarded headers sai | Cấu hình forwarded header handling cho trusted proxy |
| `502` ở edge dù liveness nội bộ trả 200 | Proxy target/port/protocol/TLS sai | Kiểm tra upstream log, readiness và socket listener |
| Startup chậm rồi bị restart | Probe quá sớm hoặc DB migration chậm | Dùng startup/readiness policy theo thời gian thực |
| Session mất sau rollout | Session nằm trong JVM cũ | Session store/routing/reauth/reconnect strategy |
| SIGTERM nhưng xử lý chưa xong | Grace period ngắn, custom workers không stop | Điều chỉnh drain deadline và lifecycle hooks |
| Tomcat log không giống standalone | Embedded container dùng app logging/runtime config | Kiểm tra Boot/logging backend và access log |
| JAR chạy ở dev nhưng fail ở clean host | Dựa vào working directory hoặc file trong source tree | Dùng classpath resources và external config/volumes |
| Không tìm thấy JDBC driver | Sai classpath, dependency bị exclude hoặc scope sai | Inspect JAR/dependency graph và DataSource config |
| Tomcat CVE dù app code không đổi | Server nhúng vẫn là thư viện trong artifact | Rebuild với patched Tomcat và kiểm tra BOM/security scan |
| Một bản build deploy khác nội dung dù cùng version | Artifact mutable, dependency resolution không pin | Pin versions/digest, checksum/provenance, immutable registry |

### 15.1. Lỗi hay bị chẩn đoán sai: “Java chạy được nhưng Tomcat không mở cổng”

`java -jar` có thể chạy và tiến trình còn sống nhưng:

- Connector chưa được tạo/khởi động.
- Port bị đặt sang một giá trị khác qua environment/CLI config.
- Bind address chỉ là loopback trong container.
- Startup blocked ở DB migration/dependency initialization.
- Tomcat đã startup nhưng Context/controller mapping không đúng.
- Reverse proxy đang trỏ sai target hoặc giao thức HTTPS/HTTP.

Vì vậy phải kiểm tra **socket listening, startup logs, readiness, internal curl và external curl** theo đúng từng hop trước khi kết luận classpath lỗi. Một vấn đề mạng không được sửa bằng cách thay `tomcat-embed-core`.

### 15.2. Lỗi hay bị chẩn đoán sai: “JAR lớn nên Tomcat chậm”

Kích thước JAR không trực tiếp đo throughput hoặc p99 latency. Nested libraries/classpath scanning, startup initialization và memory footprint có thể ảnh hưởng **startup**, trong khi HTTP latency phần lớn còn phụ thuộc request handling, database, downstream và threads. Dùng profiling, startup metrics và load test thay vì chỉ nhìn MB của artifact.

## 16. Bảo mật và cập nhật dependency trong embedded model

Khi đưa Servlet container vào JAR, ứng dụng **chịu trách nhiệm cập nhật Tomcat như một dependency**. Một image đang chạy có thể chứa Tomcat version cũ dù host không cài Tomcat ngoài.

Chính sách tối thiểu:

1. Pin Java/Boot/Tomcat dependencies và kiểm tra transitive dependencies/SBOM.
2. Theo dõi advisory cho đúng nhánh Tomcat Embedded, Boot, Servlet/Jakarta và JVM.
3. Dùng dependency BOM của framework; khi cần override Tomcat version, kiểm thử toàn diện compatibility.
4. Không dùng dynamic version ranges hoặc copy version từ snippet cũ cho production.
5. Scan build artifact lẫn base image, không chỉ scan source repository.
6. Giữ **image/JAR immutable**, có provenance và checksum, dễ rollback về bản an toàn.
7. Tránh expose Tomcat Manager/admin applications, JMX, Actuator internals hoặc debug endpoints ra Internet.
8. Chạy non-root, hạn chế filesystem và network access, quản lý secrets bên ngoài JAR.
9. Xác thực TLS client–proxy và proxy–Tomcat theo trust boundary; không vô hiệu certificate validation để “dễ chạy”.
10. Kiểm tra security headers, request size/timeouts, rate limits, logs và CVE patches sau mỗi release.

Không coi `Spring Boot starter-web` là một lớp bảo vệ tự động cho authentication/authorization, CSRF, CORS hay cấu hình TLS. Những yêu cầu đó cần được thiết kế cùng security framework và proxy thực tế.

## 17. Tình huống production: executable JAR chạy local nhưng fail trong container

Giả sử một ứng dụng Spring Boot chạy tốt bằng:

~~~bash
java -jar target/orders-service-1.0.0.jar
~~~

Nhưng sau khi đóng Docker image, Kubernetes readiness luôn fail và Ingress báo `503`. Kiểm tra cho thấy:

~~~text
Application started on port 8080
Readiness probe: connection refused
Container logs: no request received
Ingress: upstream unavailable
~~~

Một số nguyên nhân có thể:

- Code cấu hình Connector bind `127.0.0.1` trong container, không nhận kết nối từ Service/Pod IP.
- Probe trỏ `8081` trong khi app chạy `8080` do environment override.
- Pod được tạo nhưng readiness path sai (ví dụ `/health` khác `/actuator/health/readiness`).
- Startup probe/timing không đủ cho migration, khiến JVM bị restart trước khi ready.
- NetworkPolicy/Service selector trỏ sai, không phải do JAR hoặc Servlet classpath.

**Quy trình:** bắt đầu từ metrics/probe error → kiểm tra config effective, port và bind interface → `curl`/probe trong namespace cho phép → rà Service/Ingress routing → chỉnh đúng lớp gây lỗi. Đừng tăng heap, đổi Tomcat major hoặc bỏ readiness probe để che lỗi. Sau sửa, xác nhận traffic thật tới instance và user-facing SLI phục hồi.

## 18. Tình huống production: rolling restart làm mất session và WebSocket

Một dịch vụ trước đây chạy một WAR trên Tomcat ổn định; sau khi chuyển thành executable JAR, đội triển khai scale lên ba replicas và rolling update mỗi tuần.

Triệu chứng:

- Người dùng đang đăng nhập bị yêu cầu login lại khi request chuyển node.
- WebSocket kết nối mất trong rollout; browser reconnect liên tục.
- Một số request thanh toán bị retry, có nguy cơ tạo thao tác trùng.
- Application logs cho thấy JAR mới khởi động đúng, không có classpath exception.

Vấn đề không nằm ở định dạng JAR: **in-memory sessions và connections gắn với JVM cũ**, còn rolling deployment thay toàn bộ tiến trình. Hướng xử lý:

1. Quy định rõ session persistence/distributed store hoặc sticky routing và kỳ vọng khi node biến mất.
2. Kiểm thử cookie flags, session ID rotation, authorization và serialization.
3. Triển khai readiness/draining trước SIGTERM; cho phép kết nối cũ hoàn tất trong deadline hợp lý.
4. Thiết kế WebSocket reconnect/backoff, subscription resume và message idempotency nếu cần.
5. Bảo vệ giao dịch quan trọng bằng idempotency key/business state, không mặc định HTTP retry luôn an toàn.
6. Test rolling update khi có active users và kiểm tra login success, WebSocket resume, payment outcome.

Chuyển sang embedded JAR là thay đổi **đơn vị triển khai và lifecycle**; cần xem xét stateful behavior chứ không chỉ thấy `java -jar` trả HTTP 200.

## 19. Checklist trước khi phát hành executable JAR

### A. Dependency và packaging

- [ ] Đã xác nhận Java version, Tomcat major/patch, Servlet namespace và framework BOM tương thích.
- [ ] Đã chọn rõ chiến lược: raw embedded Tomcat + Shade hay Spring Boot executable JAR.
- [ ] Có `Main-Class`/Boot launcher đúng và đủ runtime dependencies.
- [ ] Đã thử `java -jar` trên clean runtime, không dựa vào Maven cache/Tomcat cài sẵn.
- [ ] Đã kiểm tra `META-INF/services`, annotation scan, JSP/EL/WebSocket nếu ứng dụng dùng.
- [ ] Đã chạy tests, dependency/security scan, SBOM/provenance và tạo immutable artifact.

### B. Configuration và security

- [ ] Port, bind address, Context path, TLS/forwarded headers được xác minh qua proxy thật.
- [ ] Runtime secrets và certs ở ngoài JAR, không in ra log hoặc image layers.
- [ ] Có limit request headers/body, connection/thread/timeouts và rate limiting phù hợp.
- [ ] Không public JMX, Manager, Actuator internals hoặc debug endpoints.
- [ ] Static resources đọc từ classpath; writable data/temp được đặt ở storage riêng với quota.
- [ ] JVM heap/native/container memory limits và CPU quotas có headroom.

### C. Lifecycle và high availability

- [ ] Liveness/startup/readiness probes có semantics rõ và được test.
- [ ] SIGTERM/draining/graceful shutdown cùng termination deadline đã thử trên staging.
- [ ] App-owned Executors, JDBC/HTTP clients, SDK consumers được close khi stop.
- [ ] Session continuity, WebSocket reconnect và retry/idempotency được đánh giá khi rolling deploy.
- [ ] Rolling/canary rollout và rollback hoạt động với image/JAR version cụ thể.
- [ ] Không giả định hot redeploy WAR còn xảy ra theo cách cũ khi thay toàn JVM.

### D. Observability và vận hành

- [ ] Có access log hoặc edge logging, application logs kèm request ID/version/instance.
- [ ] Có metrics HTTP latency/error, Tomcat busy threads, JVM/GC, JDBC và downstream.
- [ ] Có alert theo user-facing SLI/SLO, không chỉ CPU/heap/worker utilization.
- [ ] Đã kiểm tra startup failure, port conflict, missing config, DB down và rollback.
- [ ] Có runbook cho `no main manifest attribute`, `NoClassDefFoundError`, `404`, `502/503`.
- [ ] Những lần nâng patch Tomcat/Boot có đường kiểm thử và triển khai nhất quán.

## Kết luận

**Đóng gói executable JAR với Tomcat nhúng** biến ứng dụng web và servlet container thành **một đơn vị build và vận hành**. Với Java thuần, chương trình tạo Tomcat/Connector/Context và có thể dùng Maven Shade để tạo JAR chứa dependencies. Với Spring Boot, plugin repackage tạo executable JAR có `BOOT-INF/classes`, `BOOT-INF/lib` và Boot launcher hiểu nested dependencies. Hai artifact này khác nhau về classloader/layout nhưng cùng có thể cung cấp API Servlet/HTTP qua `java -jar`.

Để triển khai an toàn, không chỉ cần manifest đúng: phải bảo đảm **Java–Tomcat–Servlet versions tương thích**, cấu hình runtime và secrets tách khỏi JAR, bind/port/TLS đúng với proxy, logs/metrics hữu ích, filesystem và JVM limits phù hợp, shutdown/draining kiểm soát in-flight requests và stateful sessions. **Một JAR chỉ thực sự sẵn sàng cho production khi có thể build lặp lại, chạy ở clean environment, quan sát được, dừng an toàn và thay thế/rollback mà không làm mất tính đúng đắn của nghiệp vụ.**





