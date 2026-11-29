# Starter web và quan hệ phụ thuộc container

Trong ứng dụng Java dùng **Spring Boot**, thêm một dependency `spring-boot-starter-web` thường đủ để bắt đầu viết REST controller, chạy `main()` và phục vụ HTTP trên một **servlet container nhúng**, mặc định thường là **Apache Tomcat** trong các cấu hình Spring Boot Servlet MVC truyền thống. Chính sự tiện lợi này cũng dễ tạo hiểu nhầm: starter web không phải “một web server”, `spring-webmvc` không phải Tomcat, và Spring Boot không trực tiếp thay thế những trách nhiệm của Servlet container như HTTP connector, servlet lifecycle, request/response transport, session hoặc TLS termination.

Để vận hành tốt, người học cần nhìn rõ **chuỗi dependency → auto-configuration → container runtime → HTTP request lifecycle**. Khi hiểu chuỗi này, bạn sẽ giải thích được vì sao ứng dụng tự mở cổng dù không có `server.xml`, vì sao loại trừ `spring-boot-starter-tomcat` có thể khiến app không có Servlet web server, cách thay Tomcat bằng Jetty/Undertow, vì sao executable JAR và external WAR có scope dependency khác nhau, và vì sao nâng sai phiên bản `tomcat-embed-core` có thể tạo lỗi `NoSuchMethodError` hoặc bất tương thích Jakarta Servlet API.

Bài học thuộc chương **Spring Boot** của mô-đun Apache Tomcat, tập trung vào **starter web và quan hệ phụ thuộc container**. Các ví dụ lấy **Spring Boot 3.x + Java 17 + Jakarta Servlet** làm mốc minh họa tương đối ổn định. API, dependency graph, property name, version được quản lý và danh sách servlet containers hỗ trợ **có thể thay đổi giữa các nhánh Spring Boot**. Vì vậy, luôn kiểm tra dependency tree, BOM và tài liệu **đúng phiên bản đang dùng** thay vì sao chép một tập JAR cố định.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích starter, dependency trực tiếp, dependency bắc cầu và dependency management/BOM.
2. Mô tả chuỗi `spring-boot-starter-web` → Spring MVC → embedded servlet container.
3. Phân biệt `spring-web`, `spring-webmvc`, `spring-boot-starter-tomcat` và `tomcat-embed-*`.
4. Hiểu cơ chế auto-configuration lựa chọn `ServletWebServerFactory` và khởi động Tomcat.
5. Viết cấu hình Maven/Gradle tối thiểu, đọc `dependency:tree` hoặc `dependencies`.
6. Exclude Tomcat đúng cách khi chuyển sang servlet container khác được Spring Boot version hỗ trợ.
7. Phân biệt executable JAR, executable WAR và WAR triển khai trên external Tomcat.
8. Nhận diện vấn đề `compile`, `runtime`, `provided`, `compileOnly` và đóng gói dependency.
9. Hiểu ranh giới Tomcat/Servlet API so với DispatcherServlet và Spring MVC.
10. Kiểm chứng version alignment, Jakarta/Javax compatibility, cấu hình runtime và lỗi deployment.

## 2. Một starter thực chất là gì?

**Spring Boot Starter** là dependency được thiết kế để gom một tập thư viện thường đi cùng nhau cho một mục đích cụ thể. Nó tạo trải nghiệm “thêm một dependency, có một nhóm chức năng”, nhưng bản thân starter thường **không chứa toàn bộ code của framework hoặc server**.

Một starter có thể kéo theo:

- Các Spring Framework modules liên quan.
- Thư viện tiện ích/serialization.
- Spring Boot auto-configuration infrastructure.
- Một hoặc nhiều runtime components được chọn làm mặc định.
- Logging support và các API liên quan theo version.

`spring-boot-starter-web` là starter cho ứng dụng **Spring MVC trên Servlet stack**, không phải starter để tạo một HTTP client đơn thuần hoặc Spring WebFlux reactive server. Tomcat trong mô hình này là **một dependency của runtime servlet container**, không phải tác dụng bắt buộc của mọi thư viện mang tiền tố `spring-web`.

## 3. Sơ đồ quan hệ dependency ở mức khái niệm

```mermaid
flowchart TB
    APP[Ứng dụng Spring Boot Servlet MVC]
    APP --> ST[Spring Boot web starter]
    ST --> CORE[Spring Boot core/auto-configuration]
    ST --> WEB[Spring Web]
    ST --> MVC[Spring Web MVC]
    ST --> JSON[JSON/Jackson support]
    ST --> TOM[Tomcat embedded starter]
    TOM --> TC[tomcat-embed-core]
    TOM --> TE[Embedded EL support]
    TOM --> WS[Embedded WebSocket support nếu có]
    MVC --> DS[DispatcherServlet]
    TC --> SV[Servlet container + HTTP Connector]
    SV --> DS
```

**Đây là sơ đồ logic, không phải bản sao chính xác POM của một release**. Tên artifact, cấu trúc nhóm starter và sự hiện diện của các module như `tomcat-embed-websocket`, `tomcat-embed-el` hoặc JSON starter có thể thay đổi. Hãy dùng `mvn dependency:tree` hoặc `./gradlew dependencies` để biết **đồ thị thực sự được resolve** ở project.

Điểm bền vững qua nhiều phiên bản: Spring Boot đưa ra **starter để định nghĩa một tập phụ thuộc**, auto-configuration dựa trên classpath/configuration, còn Tomcat cung cấp **Servlet container implementation** khi được chọn.

## 4. Phân biệt những artifact thường thấy

| Artifact/thành phần | Vai trò | Có phải HTTP server? |
|---|---|---|
| `spring-boot-starter-web` | Starter tập hợp dependency cho Servlet/MVC web app | Không tự thân |
| `spring-web` | Các abstractions và tiện ích Web của Spring | Không |
| `spring-webmvc` | Spring MVC, `DispatcherServlet`, handler mapping, MVC adapter | Không |
| `spring-boot-autoconfigure` | Hạ tầng auto-configuration, điều kiện tạo bean | Không |
| `spring-boot-starter-tomcat` | Starter mặc định kéo embedded Tomcat modules ở nhiều nhánh Boot | Không tự thân; kéo implementation |
| `tomcat-embed-core` | Apache Tomcat servlet container core, Connector/Context/Servlet runtime | Có các thành phần để chạy HTTP server |
| `tomcat-embed-websocket` | Tích hợp WebSocket của Tomcat, khi runtime sử dụng | Không độc lập |
| `tomcat-embed-el` | Implementation EL hỗ trợ runtime khi cần | Không |
| `jakarta.servlet-api` | Hợp đồng Servlet API ở Jakarta namespace | Không; chỉ API |
| `spring-boot-starter-jetty` | Starter chọn Jetty embedded ở những version hỗ trợ | Kéo container implementation khác |
| `spring-boot-starter-undertow` | Starter chọn Undertow ở những version hỗ trợ | Kéo container implementation khác |

**Servlet API không thực thi Servlet.** Một project chỉ có `jakarta.servlet-api` đủ để biên dịch các Servlet interfaces nhưng chưa có HTTP connector, lifecycle manager hoặc engine để thực sự nhận request. Tương tự, `spring-webmvc` cung cấp `DispatcherServlet` nhưng cần một Servlet environment phù hợp để phục vụ HTTP qua network.

## 5. Direct dependency và transitive dependency

Khi thêm:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
```

thông thường bạn **không** cần khai báo riêng `spring-webmvc` và `tomcat-embed-core` nếu dependency graph mặc định vẫn còn. Maven/Gradle sẽ resolve các **transitive dependencies** mà starter khai báo.

Hệ quả:

- Tomcat có thể xuất hiện trong ứng dụng dù bạn không thêm trực tiếp `tomcat-embed-core`.
- Gỡ một dependency “ở dưới cùng” có thể ảnh hưởng một tính năng tưởng không liên quan.
- Exclusion ở một nhánh không chắc loại dependency nếu nó vẫn đến từ **nhánh khác**.
- Runtime classpath có thể khác compile classpath theo `scope`/configuration.
- Dependency graph thay đổi khi nâng Spring Boot version hoặc thêm starter khác.

Luôn kiểm tra **effective runtime classpath** và packaging artifact; không chỉ nhìn vài dòng trong `pom.xml` hoặc `build.gradle`.

## 6. Spring Boot BOM và version alignment

Spring Boot cung cấp tập **dependency management** với các version đã được chọn để phối hợp nhau trong một release. Maven có thể nhận quản lý version qua `spring-boot-starter-parent` hoặc import BOM `spring-boot-dependencies`; Gradle có cơ chế platform/plugin phù hợp.

Ví dụ Maven dùng parent:

```xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>3.3.0</version>
    <relativePath/>
</parent>
```

**`3.3.0` chỉ là version minh họa để đọc cấu trúc POM, không phải đề xuất bản vá an toàn cho deployment mới.** Dùng phiên bản đang được tổ chức phê duyệt, kiểm tra các bản vá/bản hỗ trợ thích hợp.

Lợi ích của BOM:

1. Không phải khai báo version riêng cho từng Spring/Jackson/Tomcat dependency đã được quản lý.
2. Giảm khả năng Spring MVC và các module Spring Framework bị trộn major/minor không tương thích.
3. Giúp Tomcat embed modules cùng đi theo dependency baseline của release.
4. Dễ tái tạo build và kiểm tra security advisories theo baseline.

BOM **không bảo đảm tương thích** nếu bạn ép một phiên bản Tomcat/Spring/Jackson khác vào dependency graph. Khi override vì CVE, cần kiểm tra khả năng tương thích, bản vá chính thức của Spring Boot, dependency convergence và integration tests.

## 7. Ví dụ Maven: REST API với Tomcat embedded mặc định

Một `pom.xml` rút gọn cho Spring Boot 3.x/JDK 17:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.3.0</version>
        <relativePath/>
    </parent>

    <groupId>example</groupId>
    <artifactId>orders-service</artifactId>
    <version>1.0.0</version>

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
```

Các bản ví dụ khác có thể dùng `dependencyManagement` thay parent, JDK version khác, hoặc Spring Boot plugin management ở parent. Maven POM này không tự có JDBC driver, database pool application, security login, JPA hoặc Actuator, trừ khi những phụ thuộc khác được thêm.

## 8. Ví dụ Gradle: web starter và runtime classpath

Một ví dụ Groovy DSL cho một phiên bản Boot 3.x:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.0'
    id 'io.spring.dependency-management' version '1.1.5'
}

group = 'example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}
```

Đây là **cấu hình minh họa của một toolchain lịch sử**, không khẳng định plugin versions đó luôn phù hợp với Gradle mới nhất. Gradle và Spring Boot plugin có thể quản lý BOM qua các cơ chế khác nhau, chẳng hạn `platform(...)`; không nên trộn nhiều dependency management policies ngoài ý muốn.

Điều cần hiểu là configuration `implementation` và `runtimeClasspath` tác động việc đóng gói và chạy embedded server; một dependency chỉ có trong test không thể cung cấp Tomcat khi chạy ứng dụng release.

## 9. Controller đầu tiên không khởi tạo Tomcat

```java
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
    public String hello() {
        return "hello";
    }
}
```

`HelloController` **không** gọi `new Tomcat()`, không tạo Connector và không biết socket port. Khi những dependency và điều kiện auto-configuration phù hợp, Spring Boot dựng web server và đăng ký Spring MVC `DispatcherServlet`.

Nếu project chuyển sang external WAR, code controller có thể gần như giữ nguyên; thay đổi chính nằm ở packaging, bootstrap/init và trách nhiệm cung cấp container.

## 10. Boot quyết định loại ứng dụng web thế nào?

Spring Boot phân biệt những kiểu ứng dụng:

- **Servlet web application**: sử dụng Servlet API, Spring MVC và `ServletWebServerFactory`.
- **Reactive web application**: dùng Spring WebFlux và `ReactiveWebServerFactory` khi runtime/classpath được lựa chọn.
- **Non-web application**: không tạo HTTP server nếu cấu hình/điều kiện tương ứng.

Spring Boot có thể suy luận web application type dựa trên classpath và có cách cấu hình override như `spring.main.web-application-type`. Sự suy luận không chỉ dựa vào tên của một class controller.

Trong những nhánh Boot phổ biến, nếu cả `spring-boot-starter-web` và `spring-boot-starter-webflux` cùng được đưa vào, Boot thường **ưu tiên Servlet/MVC application type** trừ khi cấu hình khác. Nhưng nếu chọn reactive type hoặc chỉnh dependencies, runtime server được tạo có thể khác; hãy kiểm tra actual factory/HTTP server trên process.

## 11. Spring MVC phụ thuộc Servlet container qua hợp đồng nào?

Spring MVC triển khai request dispatch bằng `DispatcherServlet`, một Servlet nằm bên trong **Servlet container**.

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant T as Tomcat Connector
    participant F as Servlet Filters
    participant D as DispatcherServlet
    participant H as Controller / Service
    C->>T: HTTP request
    T->>F: Servlet request/response
    F->>D: filterChain.doFilter()
    D->>H: HandlerMapping / HandlerAdapter
    H-->>D: Return value / exception
    D-->>F: Write response with MVC processing
    F-->>T: Servlet response
    T-->>C: HTTP response
```

Trách nhiệm điển hình:

| Tomcat/Servlet container | Spring MVC |
|---|---|
| Bind port, parse HTTP, manage connections | Map URL đến controller method |
| Worker threads và request dispatch tới Servlet | HandlerMapping, HandlerAdapter |
| ServletContext, Servlet/Filter lifecycle | @Controller/@RestController integration |
| Servlet async capability và protocol behavior | Async controller abstractions |
| HTTP session management cơ bản | Session/auth integrations tùy framework |
| TLS Connector và low-level timeouts | Message conversion/validation/error handling |
| Container access logs và MBeans | App logs/metrics/tracing |

**Spring không thay Tomcat parse raw HTTP bytes; Tomcat cũng không tự hiểu `@GetMapping` khi không có Spring MVC.**

## 12. Những gì auto-configuration thực hiện

Trong ứng dụng Servlet Spring Boot, các auto-configurations liên quan có thể bao gồm:

- Cấu hình web application context cho Servlet stack.
- Tạo một `ServletWebServerFactory` phù hợp theo classpath.
- Áp dụng cấu hình `server.*` vào embedded server.
- Đăng ký `DispatcherServlet` và mapping tương ứng.
- Thiết lập Spring MVC message converters, handler mappings, exception resolvers, static resources tùy điều kiện.
- Đăng ký Servlet/Filter/Listener beans được framework nhận diện.
- Tích hợp lifecycle start/stop, application events và diagnostics.

Auto-configuration dựa vào các điều kiện như **có class trên classpath**, **có/không có bean cụ thể**, application type, configuration properties và version. Nếu bạn tự định nghĩa một `ServletWebServerFactory` bean, Boot có thể **back off** khỏi factory mặc định theo conditional rules. Vì vậy các lỗi “mất Tomcat dù có starter-web” có thể do user-defined factory hoặc exclusion khác.

## 13. Từ `SpringApplication.run()` tới cổng HTTP đang mở

Ở mức khái niệm:

```mermaid
flowchart TD
    A[main: SpringApplication.run] --> B[Load Environment and properties]
    B --> C[Create Servlet ApplicationContext]
    C --> D[Load bean definitions and auto-configurations]
    D --> E[Select ServletWebServerFactory]
    E --> F[Create/configure embedded Tomcat]
    F --> G[Register DispatcherServlet, Filters, Listeners]
    G --> H[Start web server and initialize application]
    H --> I[Application ready / serve HTTP]
```

Thứ tự chi tiết events, bean initialization và thời điểm socket bắt đầu nhận connection phụ thuộc Spring Boot version. Đừng dùng sơ đồ logic để suy ra một startup hook cụ thể luôn được gọi trước mọi bean khác.

Để test startup, dùng `ApplicationReadyEvent` hoặc các lifecycle hooks đúng semantics, kèm readiness/health phù hợp. Một HTTP port có thể bind thành công trước khi mọi dependency nghiệp vụ thực sự đã warm-up.

## 14. `TomcatServletWebServerFactory` là gì?

Spring Boot sử dụng một factory để dựng Tomcat embedded, thường là `TomcatServletWebServerFactory` khi Servlet Tomcat được chọn. Nó chịu trách nhiệm xây dựng những thành phần server/container cần thiết và áp config/customizers.

Các lớp/contract thường liên quan trong Boot 3.x:

- `ServletWebServerFactory`: hợp đồng tạo web server cho Servlet stack.
- `TomcatServletWebServerFactory`: implementation với Tomcat.
- `TomcatWebServer`: wrapper lifecycle của embedded Tomcat theo Boot.
- `WebServerFactoryCustomizer`: tùy biến factory.
- `TomcatConnectorCustomizer`: tùy biến Connector.
- `TomcatContextCustomizer`: tùy biến Context.

**Không nhầm factory với một Servlet hoặc một Connector.** Factory tạo/configure container; Connector lắng nghe socket; Context quản lý webapp; `DispatcherServlet` xử lý mapping của Spring MVC.

## 15. Vì sao không cần `server.xml` khi dùng executable JAR?

Khi Spring Boot dựng Tomcat embedded, các thành phần như Server, Service, Connector, Engine, Host, Context được cấu hình **bằng Java/API và properties**. Một số cài đặt mặc định được Boot/Tomcat áp trong factory, không được đọc từ `$CATALINA_BASE/conf/server.xml` theo mô hình external Tomcat.

Hệ quả:

- Sửa `server.xml` của một Tomcat cài sẵn bên ngoài thường **không thay đổi** Spring Boot JAR đang tự chạy embedded Tomcat.
- Đổi `CATALINA_HOME` hoặc thêm WAR vào external `webapps` không đồng nghĩa đổi runtime của executable JAR.
- Các property `server.port`, `server.tomcat.*` và customizers phải được áp trước khởi động theo cơ chế Boot.
- JVM flags như `-Xmx` phải được đưa vào **Java process thực sự**, không phải một script Tomcat external không hề được gọi.

Đối với external WAR, quyền cấu hình Connector trở lại **container sở hữu Tomcat**, không phải tự động thuộc `server.tomcat.*` bên trong WAR.

## 16. Chạy JAR nhúng và kiểm chứng HTTP server

Một workflow minh họa:

```bash
# Lệnh chỉ là ví dụ khi đã có Maven build và project phù hợp.
mvn package

java -jar target/orders-service-1.0.0.jar
```

Trong logs của ứng dụng Spring Boot Servlet/MVC dùng embedded Tomcat thường có thông tin Tomcat started trên port cụ thể và context path tương ứng. Không nên dùng **chỉ** một log line làm bằng chứng readiness của toàn nghiệp vụ.

Kiểm tra:

```bash
curl --fail --silent --show-error http://127.0.0.1:8080/hello
```

Để tránh hard-code port khi CI chạy song song, có thể dùng random port trong integration tests. Nếu lệnh build/launch thất bại, kiểm tra Maven/Gradle version, Java runtime, artifact packaging và dependency graph thay vì copy thêm Tomcat JAR vào thư mục tùy tiện.

## 17. Cấu trúc executable JAR không phải WAR truyền thống

Spring Boot executable JAR thường có layout theo launcher của Boot, ví dụ:

```text
orders-service.jar
├── META-INF/MANIFEST.MF
├── BOOT-INF/classes/       # classes/resources của ứng dụng
├── BOOT-INF/lib/           # nested dependency JARs
└── org/springframework/boot/loader/...   # loader (layout tùy version)
```

Ý chính:

- Spring Boot launcher và classloader tương ứng làm việc với nested dependencies.
- Tomcat embedded JARs được đóng gói cùng app khi runtime classpath yêu cầu.
- Không nhất thiết có thư mục `WEB-INF/lib` giống WAR external.
- Container chạy trong cùng process với Spring application.
- Classloader/resource lookup có thể khác cách external Tomcat phân tách Common/Webapp classloaders.

**Đừng tự suy cấu trúc boot loader cố định cho mọi release**; đường package loader và MANIFEST entries có thể thay đổi giữa các nhánh Boot. Có thể inspect JAR được build để xác nhận các artifacts thực có.

## 18. Đọc dependency tree thực tế bằng Maven

Khi cần biết Tomcat có được kéo theo:

```bash
mvn dependency:tree

# Lọc nhóm Tomcat và các artifact liên quan
mvn dependency:tree -Dincludes=org.apache.tomcat.embed
```

Nếu Maven plugin/version hỗ trợ các flags cụ thể thì kết quả sẽ cho đường phụ thuộc đến `tomcat-embed-core`/những module khác. Với một số Maven versions, có thể phải sửa include pattern hoặc dùng toàn bộ tree để nhìn ra starter nào kéo theo.

Các câu hỏi cần trả lời từ tree:

1. `spring-boot-starter-tomcat` xuất hiện qua dependency nào?
2. Những `tomcat-embed-*` có phiên bản nào?
3. Có version bị **omitted for conflict** không?
4. `jakarta.servlet-api` hoặc legacy `javax.servlet-api` có xuất hiện từ library khác không?
5. Có cả Jetty, Undertow hoặc runtime HTTP server khác trên classpath không?
6. Có dependency chỉ ở `test`/`provided` thay vì runtime không?

**Không xem cây dependency đã resolve là chứng minh HTTP server đã khởi động**; cần kiểm tra runtime logs và port/health.

## 19. Đọc dependency graph bằng Gradle

Các lệnh thường dùng:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency tomcat-embed-core \
  --configuration runtimeClasspath
```

`dependencyInsight` giúp xem vì sao một version được chọn, nhánh nào kéo dependency và những constraint liên quan. Nếu project sử dụng Windows, dùng wrapper `gradlew.bat` theo shell phù hợp.

Nếu chạy Gradle trong CI container, cần phân biệt `runtimeClasspath`, `compileClasspath` và `testRuntimeClasspath`. Một dependency xuất hiện trong test không có nghĩa nó sẽ nằm trong executable artifact.

## 20. Maven scopes và quan hệ với container

| Scope | Ý nghĩa chung | Ảnh hưởng tới embedded/external |
|---|---|---|
| `compile` | Có ở compile/runtime theo quy tắc Maven | Thường phù hợp embedded Tomcat khi cần runtime |
| `runtime` | Không dùng biên dịch trực tiếp, cần khi chạy | Hữu ích cho driver/runtime implementations |
| `provided` | Cần biên dịch nhưng môi trường chạy dự kiến cung cấp | Phù hợp cho container API/implementation do external Tomcat sở hữu |
| `test` | Chỉ cho test | Không cung cấp servlet container ở deployment artifact thông thường |

Một `spring-boot-starter-tomcat` có scope `provided` trong project **WAR** có thể đúng khi chạy trên external Tomcat. Nhưng nếu dùng packaging JAR nhúng thông thường và loại hẳn Tomcat khỏi runtime, ứng dụng Servlet MVC sẽ thiếu web server nếu không có implementation khác.

Cần phân biệt **Maven scope ở build** với cấu trúc executable WAR do Spring Boot plugin tạo, vì plugin có cách đóng gói thư viện provided cho khả năng chạy executable WAR trong một số cấu hình.

## 21. Gradle dependency configurations liên quan

Trong Gradle:

- `implementation`: các thư viện ứng dụng cần khi biên dịch/chạy.
- `runtimeOnly`: chỉ cần trong runtime.
- `compileOnly`: chỉ dùng khi biên dịch, không được tự đóng gói cho runtime.
- `testImplementation` và `testRuntimeOnly`: dành cho tests.
- `providedRuntime`: configuration liên quan WAR plugin và một số workflow external container tùy Gradle/plugin version.

Không thay `implementation 'spring-boot-starter-web'` bằng `compileOnly` chỉ để giảm JAR size nếu bạn vẫn cần Spring MVC lúc runtime. Cũng không khai báo Tomcat API ở compile mà bỏ runtime mà không có external Tomcat hoặc container khác cung cấp.

Đối với executable JAR, hãy kiểm tra generated `bootJar`; đối với WAR, kiểm tra `bootWar` và việc quản lý provided dependencies.

## 22. Chuyển embedded Tomcat sang Jetty: Maven

Một pattern thường gặp trong những Spring Boot versions có hỗ trợ Jetty Servlet stack:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
        <exclusions>
            <exclusion>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-starter-tomcat</artifactId>
            </exclusion>
        </exclusions>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jetty</artifactId>
    </dependency>
</dependencies>
```

Tư duy:

1. Giữ Spring MVC/web abstractions.
2. Exclude Tomcat starter khỏi đường phụ thuộc mặc định của web starter.
3. Thêm starter cho servlet container đã chọn.
4. Đảm bảo container mới tương thích Servlet/Jakarta version của Spring Boot.
5. Chạy dependency tree và xác minh không còn hai servlet server factories ngoài ý muốn.
6. Thử startup, sessions, TLS, HTTP/2, WebSocket và shutdown.

**Không cho rằng Jetty là lựa chọn được hỗ trợ trong mọi Boot release**. Cần kiểm tra support matrix và các module bổ sung của version đang dùng.

## 23. Chuyển sang Undertow: Gradle minh họa

Nếu **nhánh Spring Boot đang dùng có hỗ trợ Undertow**, một mẫu Gradle Groovy DSL thường là:

```groovy
dependencies {
    implementation('org.springframework.boot:spring-boot-starter-web') {
        exclude group: 'org.springframework.boot',
                module: 'spring-boot-starter-tomcat'
    }
    implementation 'org.springframework.boot:spring-boot-starter-undertow'
}
```

Đây là pattern **phụ thuộc vào availability của starter Undertow trong Boot version cụ thể**. Không khẳng định nó tồn tại hoặc được hỗ trợ ở mọi nhánh Spring Boot mới. Nếu artifact không resolve hoặc support matrix không còn Undertow, không tự ép các JAR thủ công để vượt qua compatibility constraints.

Dù thay container thành công, Spring MVC vẫn là framework xử lý Controller nếu ứng dụng ở Servlet stack. Các property riêng `server.tomcat.*` sẽ **không còn là nơi cấu hình runtime Undertow**; dùng `server.undertow.*`/customizer phù hợp khi được hỗ trợ.

## 24. Exclude Tomcat không có nghĩa loại mọi Servlet API

Khi chuyển sang Jetty/Undertow, ứng dụng vẫn cần:

- Servlet API tương thích với framework.
- Servlet container implementation đang được chọn.
- `DispatcherServlet` và Spring MVC.
- HTTP/network/SSL/WebSocket support phù hợp.
- Embedded web server factory tương ứng.
- Logging/metrics, filter registration và web application context lifecycle.

Một số JAR `jakarta.servlet-api` có thể được đưa vào qua container mới hoặc các dependency khác. **Không loại sạch mọi thứ có chữ Servlet** vì ứng dụng MVC vẫn phải chạy trên Servlet specification.

Ngược lại, nếu bạn muốn ứng dụng **không dùng Servlet stack**, đó là quyết định kiến trúc khác: dùng reactive framework/runtime hoặc không-web application, chứ không đơn thuần xóa Tomcat starter.

## 25. Vì sao không nên giữ nhiều embedded server implementations?

Nếu runtime classpath có cả Tomcat và Jetty (hoặc Undertow), auto-configuration có thể gặp:

- Có nhiều factory/configuration candidates và một số điều kiện chọn factory khác mong đợi.
- Một phần lớp/container implementation bị load dù không được dùng.
- Mismatch Servlet API/Jakarta versions.
- Log thể hiện một server khác nhưng team tưởng đang chạy Tomcat.
- Property namespace như `server.tomcat.*` bị hiểu là có hiệu lực dù server khác đang được chọn.
- Khó xử lý CVEs do không biết thư viện server nào thực sự được đóng gói.
- Overhead, native/JAR size và compatibility risk không cần thiết.

**Không mặc định ứng dụng sẽ luôn fail ngay** nếu có hai servlet containers: hành vi phụ thuộc auto-configuration precedence và version. Cần đọc dependency tree, quan sát `ServletWebServerFactory` bean thực tế và xác minh server đã start.

## 26. WAR cho external Tomcat: mục đích

Một nhóm vận hành có thể yêu cầu deploy WAR lên Tomcat độc lập vì:

- Quản lý Connector/TLS, logging/JMX và server lifecycle tập trung.
- Nhiều WAR cùng chạy trên một Tomcat JVM.
- Yêu cầu vận hành/packaging của hạ tầng hiện hữu.
- Phân quyền đội application và đội platform.
- Sử dụng JNDI resources do container tạo.

Khi đó, application cần chuẩn bị để một **Servlet container bên ngoài** tạo Context và khởi tạo Spring. WAR không nên mang một bản Tomcat embedded runtime bắt buộc vào `WEB-INF/lib` khiến conflict với container có sẵn.

Thay đổi packaging không loại bỏ Spring MVC hay Controller; nó thay đổi **ai tạo ServletContext và phục vụ HTTP**.

## 27. Maven WAR packaging và provided Tomcat

Một cấu hình minh họa với Spring Boot 3.x:

```xml
<packaging>war</packaging>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-tomcat</artifactId>
        <scope>provided</scope>
    </dependency>
</dependencies>
```

Cấu trúc này thường được dùng để yêu cầu build cho external servlet container. Spring Boot packaging plugin có thể tạo executable WAR mà thư viện provided được đặt vào thư mục riêng (ví dụ `WEB-INF/lib-provided`) để cho phép chạy `java -jar app.war` mà không làm external container load nhầm chúng như runtime app libraries.

**Đừng suy từ scope alone rằng có hoặc không có JAR trong toàn bộ file WAR.** Hãy inspect generated artifact: `WEB-INF/lib`, `WEB-INF/lib-provided`, manifest/launcher và thử cả hai cách chạy dự kiến.

Với WAR truyền thống không sử dụng Boot executable packaging, cách bố trí thư viện phụ thuộc build plugin/profile.

## 28. `SpringBootServletInitializer` cho external WAR

Khi deploy Spring Boot app lên external Tomcat, ứng dụng thường kế thừa `SpringBootServletInitializer` để làm cầu nối giữa Servlet container bootstrap và Spring application context:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return builder.sources(OrdersApplication.class);
    }
}
```

`main()` dành cho chạy executable; `configure()` giúp external Servlet container bootstrap ứng dụng theo cơ chế tương ứng. External Tomcat chịu trách nhiệm các container-level settings như Connector port, TLS, thread pool, `server.xml` và deployment path policy.

**WAR muốn deploy được cần container tương thích đúng Java/Jakarta Servlet level**; không thể chỉ vì Java code biên dịch thành công mà deploy WAR Spring Boot 3/Jakarta lên Tomcat 9/`javax.servlet`.

## 29. Executable WAR và external WAR không đồng nhất

Một file WAR có thể được dùng trong hai bối cảnh:

1. **External deployment:** external Tomcat đọc `WEB-INF/classes`, `WEB-INF/lib` và tạo web application Context.
2. **Executable WAR:** Spring Boot launcher trong artifact tạo embedded server nếu runtime dependencies cần thiết đã được đóng gói theo convention.

Với Spring Boot repackaging, một số provided libraries có thể nằm `WEB-INF/lib-provided` để executable WAR vẫn chạy được; external container không load chúng như thư viện chuẩn của web application.

Điểm quan trọng là **kiểm tra cả build artifact lẫn deployment thực tế**. Nếu app chỉ được dùng external, không cần giả định mọi tiện ích executable WAR đang bật; nếu muốn cả hai chế độ, phải test cả hai CI paths, không chỉ `mvn package`.

## 30. So sánh cấu hình khi chuyển JAR sang WAR

| Cấu hình/chức năng | Embedded JAR | External Tomcat WAR |
|---|---|---|
| HTTP port | `server.port` hoặc customizer | Connector của external Tomcat |
| Bind address | Embedded connector configuration | `server.xml`/service management |
| TLS connector | Boot `server.ssl.*` hoặc Tomcat customizer | External TLS Connector/proxy |
| Thread pool | `server.tomcat.threads.*` theo Boot version | External Connector/Executor |
| Context path | Boot app `server.servlet.context-path`/routing | External WAR deployment/Context config quyết định theo policy |
| JNDI DataSource | Cần embedded naming setup nếu chọn JNDI | Container resource từ Context/Global naming |
| Servlet mappings | Boot/framework registration | Boot/framework registration trong external ServletContext |
| Webapp classloader | Boot launcher/classloader | External Webapp ClassLoader |
| Restart lifecycle | Restart ứng dụng/JVM | Tomcat/Context redeploy hoặc server restart |
| Management/JMX | Cần cấu hình cho app process | Theo chính sách server/container và app |

Một cấu hình `server.tomcat.threads.max` trong WAR không nên được coi là cách sửa Executor của external Tomcat. Kiểm tra ownership và effective runtime value sau deploy.

## 31. Jakarta Servlet và sự tương thích major version

Một mốc quan trọng:

- Spring Boot **2.x** sử dụng hệ sinh thái Spring Framework 5.x/Java EE `javax.servlet`, thường kết hợp Tomcat **9**.
- Spring Boot **3.x** sử dụng Spring Framework 6.x/Jakarta EE `jakarta.servlet`, với embedded Tomcat **10.1** trong nhiều release.
- Nhánh Spring Boot/Tomcat mới hơn có thể nâng Jakarta Servlet spec/Java baseline; phải kiểm tra compatibility matrix trước khi chọn external Tomcat.

Hai class names là **hai API khác nhau**, dù chức năng có vẻ giống:

```java
// Jakarta Servlet API ở Tomcat 10.x / Spring Boot 3.x:
import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServlet;

// Legacy Java EE Servlet API ở Tomcat 9 / Boot 2.x:
 // import javax.servlet.Filter;
 // import javax.servlet.http.HttpServlet;
```

Không cố giải quyết `ClassNotFoundException: javax.servlet...` hoặc `jakarta.servlet...` bằng cách thêm cả hai Servlet API JAR vào classpath và hy vọng compatibility. **Nâng cấp cần migrate source/dependencies, framework integrations và external container**.

## 32. `javax.sql.DataSource` vẫn thuộc Java SE

Mặc dù Spring Boot 3.x/Servlet dùng `jakarta.servlet.*`, các API thuộc Java SE như:

```java
import javax.sql.DataSource;
import javax.naming.InitialContext;
import java.sql.Connection;
```

**vẫn giữ namespace `javax`**. Chúng không chuyển thành `jakarta.sql.DataSource` hoặc `jakarta.naming.InitialContext`.

Điều này hữu ích khi điều tra migration: sự xuất hiện của `javax.sql` không phải bằng chứng project vẫn dùng legacy Servlet stack. Hãy phân biệt package thuộc Java SE với package thuộc Java EE/Jakarta EE.

## 33. Dependency compatibility quan trọng hơn “JAR mới nhất”

Một trường hợp phổ biến: nhóm phát hiện CVE liên quan Tomcat rồi thêm:

```xml
<!-- CẢNH BÁO: minh họa anti-pattern, không copy version tùy ý -->
<dependency>
    <groupId>org.apache.tomcat.embed</groupId>
    <artifactId>tomcat-embed-core</artifactId>
    <version>UNVERIFIED_VERSION</version>
</dependency>
```

Điều này có thể kéo một module Tomcat khác version với `tomcat-embed-websocket` hoặc Spring Boot baseline, gây lỗi `NoSuchMethodError`, `LinkageError`, lỗi Servlet registration hoặc tình trạng khó lường.

Quy trình đúng:

1. Xác định phiên bản Spring Boot đang chạy và những Tomcat artifacts được resolve.
2. Kiểm tra bản vá do nhà cung cấp/framework khuyến nghị.
3. Ưu tiên nâng **Spring Boot patch release** tương thích khi có.
4. Nếu phải override một nhóm Tomcat modules, làm theo hướng dẫn tương thích chính thức và thống nhất version.
5. Chạy dependency convergence/security scan.
6. Test startup, Servlet lifecycle, HTTP/2, WebSocket, TLS, session và graceful stop.
7. Canary/rollback production theo số liệu.

**Không dùng dependency tree chỉ ở compile** để tuyên bố CVE đã được xử lý: kiểm tra **artifact runtime thực**.

## 34. Tại sao thêm starter không tự bật mọi tính năng?

| Tính năng | `spring-boot-starter-web` có tự cung cấp đầy đủ? | Cần gì thêm? |
|---|---|---|
| REST controllers/JSON | Thường đủ với MVC và JSON support trong cấu hình mặc định | Controller, validation, error handling |
| JDBC/DataSource | Không phải phần cốt lõi bắt buộc | `spring-boot-starter-jdbc`/DataSource + driver/config |
| JPA/Hibernate | Không | `spring-boot-starter-data-jpa` và DB |
| Security/authentication | Không | Spring Security/config phù hợp |
| Actuator metrics/health | Không tự có đầy đủ | `spring-boot-starter-actuator` và metrics backend |
| Thymeleaf views | Không | Thymeleaf starter/template files |
| JSP rendering | Không mặc nhiên plug-and-play | JSP engine, packaging/layout và version compatibility |
| Distributed tracing | Không | Tracing instrumentation/exporter |
| Session replication/Redis store | Không | Session adapter/starter, cluster external state |
| Messaging | Không | Kafka/Rabbit/etc. starter và config |
| WebSocket app API | Có thể có Tomcat WebSocket runtime dependency, nhưng app behavior cần setup | Spring WebSocket module/starter/config theo use case |

Starter giúp bootstrap; **không phải một bộ production platform tự cấu hình toàn bộ**.

## 35. WebSocket dependency và upgrade handling

Trong nhiều servlet-based Boot distributions, `spring-boot-starter-tomcat` có thể kéo các Tomcat WebSocket modules. Điều này cho phép server hỗ trợ WebSocket **khi ứng dụng bật/đăng ký endpoints phù hợp**, nhưng không tự tạo business WebSocket endpoints hoặc messaging broker.

Nếu ứng dụng dùng Spring WebSocket/STOMP, thường cần module/starter/config Spring WebSocket liên quan. Cần kiểm tra:

- WebSocket endpoint registration.
- Authentication/authorization và origin policy.
- LB proxy Upgrade headers/timeouts.
- Client reconnect khi Tomcat node rolling restart.
- Backpressure, outbound queues và connection limits.
- Java/Jakarta/WebSocket API compatibility.

Gỡ `tomcat-embed-websocket` để tối giản artifact mà không kiểm tra có endpoint dùng nó hay không có thể khiến feature fail khi chạy dù HTTP REST vẫn hoạt động.

## 36. JSP, template engines và embedded JAR

Spring MVC có thể render HTML qua view resolvers, nhưng **cách render** phụ thuộc engine.

- Thymeleaf/Freemarker/Mustache có starters và cách đóng gói template riêng.
- JSP cần JSP engine và servlet container JSP integration phù hợp, thường liên quan `tomcat-embed-jasper` và đóng gói WAR/WEB-INF conventions.
- Embedded executable JAR có các giới hạn về JSP resource lookup/packaging tùy Spring Boot/Tomcat version; **không giả định JSP hoạt động như external WAR**.
- REST APIs thuần JSON không cần thêm JSP engine.

Nếu project chỉ dùng controllers trả JSON, đừng thêm JSP/Jasper JAR chỉ vì Tomcat hỗ trợ JSP. Nếu thật sự cần JSP, kiểm tra **đúng support matrix cho JSP trong packaging bạn chọn** rồi integration-test view rendering từ packaged artifact.

## 37. Static resources và `DispatcherServlet` không đồng nghĩa Servlet container static server

Spring Boot MVC thường tự cấu hình serving static assets ở những locations được hỗ trợ trong classpath. Spring MVC resource handlers có thể phục vụ `/static/**` theo conventions, nhưng bên dưới vẫn là một HTTP connection và Servlet dispatch qua Tomcat.

Nếu một app chỉ là static content lớn cần CDN cache và zero Java business logic, sử dụng Tomcat embedded không nhất thiết là lựa chọn hiệu quả nhất. Tuy nhiên trong app MVC, dùng asset pipeline/CDN là tùy thiết kế.

Các yếu tố cần chú ý:

- Cache-Control/ETag và immutable assets.
- Proxy compression/caching và resource versioning.
- Tránh trả toàn bộ static content từ Servlet khi CDN có thể phục vụ.
- Header size, request body size, path normalization và URL encoding policies.
- Security constraints và static asset exposure.

## 38. Spring Security và Servlet Filter chain

Thêm Spring Security starter vào Servlet MVC app thường tạo/tích hợp **Security Filter Chain** trong Servlet filter infrastructure. Tomcat có trách nhiệm gọi các Servlet Filters theo thứ tự registration, còn Spring Security quyết định authentication/authorization theo policy ứng dụng.

```mermaid
flowchart LR
  C[HTTP client] --> T[Tomcat]
  T --> F[Servlet Filter chain]
  F --> SEC[Spring Security filters]
  SEC --> D[DispatcherServlet]
  D --> H[Controller]
```

Starter web không tự bảo đảm mọi endpoint được xác thực hoặc CSRF/CORS được cấu hình theo yêu cầu. Đồng thời, Spring Security không thay thế connector-level TLS, mTLS hoặc firewall.

Khi migrate Servlet namespace hoặc deploy external Tomcat, các filters/libraries cần tương thích `jakarta.servlet` hoặc `javax.servlet` đúng version.

## 39. JDBC starter và container-owned DataSource khác nhau

Trong embedded Spring Boot:

- `spring-boot-starter-web` chủ yếu cung cấp web stack.
- `spring-boot-starter-jdbc` hoặc JPA starter có thể kéo các thư viện JDBC/pool liên quan.
- Framework tạo một `DataSource` khi có đủ điều kiện (driver/URL/config/bean conditions).
- Nhiều services inject cùng DataSource bean; mỗi transaction mượn một Connection.
- Pool có lifecycle gắn với ApplicationContext nếu do framework sở hữu.

Trong external Tomcat WAR:

- Container có thể tạo JNDI `Resource`/`DataSource` và app lookup/inject nó.
- Driver/JNDI factory có classloader ownership cấp container.
- Một WAR không nên tự đóng global pool do server quản lý.

**Starter web và starter JDBC có quan hệ khác nhau**. Đừng đổ lỗi “Tomcat tự mở quá nhiều database connections” nếu thực tế application khởi tạo một pool per replica do DataSource configuration.

## 40. Example DataSource config trong Boot không thuộc starter web

```yaml
spring:
  datasource:
    url: jdbc:postgresql://db.internal.example:5432/orders
    username: orders_app
    password: REPLACE_WITH_SECRET_SOURCE
    hikari:
      maximum-pool-size: 12
      connection-timeout: 3000
```

Mẫu này chỉ hoạt động khi có dependency/driver/config tương ứng. `connection-timeout` ở Hikari là **acquisition wait**, không phải HTTP `server.connection-timeout` hoặc SQL query timeout.

Khi scale out 4 Tomcat embedded processes, mỗi process có pool max 12, nhóm này có thể cần tới **48 database connections**. Đây là tổng capacity planning, không phải `maxThreads`/`maxConnections` của Tomcat.

Không commit password thật vào YAML; sử dụng secret manager phù hợp và xác minh secret rotation/reconnect semantics.

## 41. Actuator và JMX không được bật “đầy đủ” chỉ bởi web starter

Tomcat có thể công bố MBeans như:

- `Catalina:type=ThreadPool,*`.
- `Catalina:type=GlobalRequestProcessor,*`.
- `Catalina:type=Manager,*`.
- `java.lang:type=Memory` và `GarbageCollector,name=*`.

Nhưng để có các endpoint **Spring Boot Actuator** như health, metrics hoặc Prometheus scrape endpoint, cần dependency và cấu hình Actuator/Micrometer/exporter thích hợp. `spring-boot-starter-web` **không đồng nghĩa** đã có `/actuator/prometheus` hay distributed tracing.

Khi bật management endpoints:

1. Giới hạn endpoint được expose theo môi trường.
2. Bảo vệ authentication/ACL/network policy.
3. Không để config/environment/heap dump operations public.
4. Scrape theo từng JVM/pod, không qua LB chọn node ngẫu nhiên.
5. Phân biệt Tomcat metrics, JVM metrics, HTTP server request metrics và business metrics.
6. Theo dõi labels/cardinality để tránh per-user/session metric explosion.

## 42. Spring Boot `server.*` và Tomcat-specific properties

Ví dụ Boot 3.x:

```yaml
server:
  port: 8080
  servlet:
    context-path: /orders
  tomcat:
    threads:
      max: 160
      min-spare: 20
    max-connections: 2000
    accept-count: 100
    connection-timeout: 10s
```

**Cần xác minh property names với version**: property `connection-timeout` có thể đặt dưới `server.connection-timeout` hay namespace/protocol configuration khác theo từng Boot version; hãy kiểm tra metadata/supported configuration properties và effective Connector. Các properties được liệt kê là minh họa cấu trúc, không phải bảo đảm tất cả đều bind đúng cho mọi release.

Ý nghĩa về mặt Tomcat:

- `maxThreads`: worker concurrency ở pool phù hợp.
- `maxConnections`: số connection Connector quản lý, không phải số HTTP request đồng thời.
- `acceptCount`: listen backlog request tới OS, không phải queue tasks.
- `context-path`: web application URL prefix.
- Timeout phải phối hợp client/proxy/JDBC/downstream; không có một timeout quyết định end-to-end latency.

## 43. Customizer khi property không đủ

Nếu thật sự cần tùy biến container sâu, dùng đúng extension point thay vì tạo một Tomcat instance thứ hai.

```java
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TomcatConfiguration {
    @Bean
    WebServerFactoryCustomizer<TomcatServletWebServerFactory>
    tomcatCustomizer() {
        return factory -> factory.addConnectorCustomizers(
                connector -> connector.setProperty(
                        "maxKeepAliveRequests", "200"));
    }
}
```

Chú ý:

- Factory và customizer API phù hợp Spring Boot version.
- Protocol handler phải chấp nhận thuộc tính đã đặt.
- Đừng ghi đè trái ngược với `server.*` ở nhiều customizers.
- Tomcat Connector và Spring app-level Executor là **hai resource khác nhau**.
- Nếu thay container sang Jetty, Tomcat-specific customizer thường không còn phù hợp.

Sau startup, xác minh giá trị thật qua JMX, startup logs hoặc integration test; không coi method `setProperty` được gọi là bằng chứng giá trị hiệu lực.

## 44. Servlet API `provided` và lỗi runtime thường gặp

Khi code dùng:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServletRequest;
```

cần có Servlet API phù hợp ở compile time và **implementation** ở runtime. External Tomcat sẽ cung cấp implementation của Servlet API; embedded Tomcat JAR phải mang dependency tương ứng.

Một số lỗi:

| Lỗi | Khả năng |
|---|---|
| `ClassNotFoundException: jakarta.servlet.Servlet` | Thiếu/mismatch Jakarta Servlet runtime |
| `NoClassDefFoundError: javax/servlet/...` | Thư viện cũ đòi Java EE Servlet API |
| `NoSuchMethodError` trong Tomcat classes | Version/module conflict hoặc API incompatibility |
| `ClassCastException` giữa Servlet classes | Classloader/API duplication |
| WAR deploy fail nhưng JAR chạy được | External container version/scope/initializer sai |
| JAR chạy như CLI nhưng không mở port | App type non-web, thiếu server factory hoặc server auto-config bị loại |
| Hai embedded servlet containers cùng có mặt | Phụ thuộc chưa exclude sạch hoặc server factory bị chọn bất ngờ |

**Không giải quyết tất cả bằng cách thêm trực tiếp `jakarta.servlet-api` vào WAR**. Cần điều tra ai sở hữu Servlet implementation và đúng spec/version.

## 45. Spring MVC vs Spring WebFlux khi cả hai starter tồn tại

Một use case phổ biến: ứng dụng Spring MVC dùng `WebClient` để gọi downstream. Đội phát triển thêm `spring-boot-starter-webflux` để có WebClient, rồi ngạc nhiên khi startup/runtime web server thay đổi hoặc dependencies tăng.

Nên phân biệt:

- **WebClient API** có thể dùng trong ứng dụng MVC nhưng không đồng nghĩa app phải trở thành reactive server.
- Thêm starter-webflux có thể mang thêm runtime components và thay đổi classpath, nhưng MVC/Servlet vẫn thường được ưu tiên khi cả hai stack có mặt trong nhiều Boot releases.
- Nếu muốn WebFlux/reactive server thực sự, cần kiểm tra `spring.main.web-application-type`, controllers/framework APIs, server factory và thread model.
- Không trộn blocking JDBC với event-loop reactive code mà không có isolation/bounded scheduler policy.
- Truy vết actual runtime connector: Tomcat Servlet NIO không tương đương Netty Reactor event loop.

Muốn một HTTP client reactive mà không kéo full server starter, cân nhắc dependency tối thiểu theo version/framework hướng dẫn thay vì blind-adding starters.

## 46. Bảng trách nhiệm Tomcat vs Spring Boot theo vòng đời

| Giai đoạn | Spring Boot | Tomcat |
|---|---|---|
| Build | Manage starters/BOM/plugin packaging | Thư viện embed được đưa vào artifact |
| Launch | `SpringApplication.run`, Environment, bean definitions | Tomcat được dựng từ factory |
| Connector init | Chuyển `server.*` và customizers thành config | Bind address/port, protocol handler, worker pools |
| Webapp init | Register `DispatcherServlet`, filters, listeners | Tạo Context, quản lý Servlet lifecycle |
| Request | MVC handler/controller/service, validation/serialization | Parse HTTP, socket lifecycle, invoke filter/Servlet |
| Async/WS | Application framework abstractions | Servlet async/WebSocket runtime support |
| Shutdown | ApplicationContext bean cleanup, graceful settings | Stop Connector/Context/server lifecycle |
| Monitoring | Micrometer/Actuator app+server metrics | Catalina MBeans, access logs, JVM runtime |

Hai lớp này hợp tác nhưng không thay nhau. Một thay đổi JVM `-Xmx` phải được đưa vào process, không phải controller; một thay đổi Spring MVC routing không cần sửa Tomcat Connector.

## 47. `spring-boot-starter-web` và tính “production-ready”

Web starter thường đủ để xây dựng HTTP application đơn giản, **không tự cung cấp đầy đủ** những yếu tố:

- Rate limiting và admission control theo endpoint/tenant.
- Authentication, authorization, CSRF/CORS policy.
- TLS/mTLS/certificate rotation ở ingress hoặc Connector.
- Structured logging, tracing, correlation IDs.
- Actuator/Prometheus và alert SLO.
- JDBC pool size/database capacity planning.
- Graceful node drain và WebSocket reconnect policy.
- Secure headers/proxy trust chain.
- Dependency vulnerability scanning/SBOM và patch management.
- Resource quotas/health checks/rolling deployments.

Một executable JAR chạy được trên laptop chưa đủ chứng minh production readiness. Cần hiểu cả **Tomcat servlet container behavior** lẫn Spring application logic.

## 48. Thread pools, connections và memory khi dùng embedded Tomcat

Spring Boot tạo embedded Tomcat theo configuration, nhưng các giới hạn vật lý vẫn như Tomcat độc lập:

- JVM CPU/GC/heap/native memory và cgroup limits.
- Tomcat worker threads/Executor queue.
- HTTP keep-alive/WebSocket/HTTP2 connections.
- File descriptors và socket/TLS buffers.
- Servlet async lifecycle.
- JDBC pool và downstream connections nếu ứng dụng dùng database.
- Sessions, caches, request payload retention.

Một cấu hình `maxThreads=500` trên JVM 2 vCPU với JDBC pool max 10 có thể làm tăng lượng request chờ DB và native thread stack usage mà không tăng throughput. Hãy đo workload, xác định knee point và giữ headroom khi rolling deploy.

## 49. Kiểm thử với `@WebMvcTest` và `@SpringBootTest`

`@WebMvcTest` thường tập trung vào **MVC slice**: controller, web mapping, controller advice và một số web-related beans theo framework test configuration. Nó thường dùng MockMvc và **không khởi động full real HTTP server trên socket** trong cấu hình slice mặc định.

`@SpringBootTest(webEnvironment = RANDOM_PORT)` có thể khởi chạy full application context và embedded HTTP server trên port ngẫu nhiên, hữu ích để kiểm tra request đi qua Tomcat thực.

Ví dụ:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.client.RestClient;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpStartupTest {

    @LocalServerPort
    int port;

    @Test
    void helloThroughRealServer() {
        String body = RestClient.create()
                .get()
                .uri("http://127.0.0.1:" + port + "/hello")
                .retrieve()
                .body(String.class);
        assertEquals("hello", body);
    }
}
```

Ví dụ này giả định Spring Boot version có `RestClient` và test dependencies phù hợp; một số version cũ dùng `TestRestTemplate` hoặc `WebTestClient`. `@LocalServerPort` có namespace/package khác qua major versions. Khi có `server.servlet.context-path=/orders`, cần sửa URL thành `/orders/hello`.

## 50. Vì sao test MockMvc chưa đủ kiểm tra container?

MockMvc có ích để test:

- Routing và validation của controller.
- HTTP request/response mapping của Spring MVC.
- Controller advice và serialization.
- Spring Security MVC filter integration theo test config.
- Expected status/body/headers.

Nhưng MockMvc thường **không kiểm chứng đầy đủ**:

- HTTP Connector bind, port conflicts và TLS handshake.
- Keep-alive behavior, chunked encoding, header limits.
- Tomcat request parsing/URL normalization.
- HTTP/2/WebSocket low-level transport.
- File upload/temp storage theo runtime thực.
- Servlet container startup/shutdown/Executor behavior.
- WAR compatibility với external Tomcat.

Dùng cả **slice tests và actual-container integration tests**, rồi thêm staging load/failure tests khi vận hành production.

## 51. Integration test có container thật: test gì?

Một bộ kiểm thử xác nhận dependency/container contract nên có:

1. Ứng dụng start thành công từ **packaged JAR** trên JDK mục tiêu.
2. Tomcat thực mở cổng dự kiến hoặc random test port.
3. `/hello` hoặc endpoint tương đương trả response đúng.
4. Servlet Filters và MVC controller advice thực thi theo thứ tự mong muốn.
5. Request/response encoding, cookie, compression và header limits phù hợp.
6. Multipart upload kích thước giới hạn được xử lý và file tạm cleanup.
7. HTTPS/forwarded headers đúng khi chạy qua proxy (nếu ứng dụng cần).
8. WebSocket upgrade và reconnect nếu dùng.
9. Graceful shutdown với request đang chạy không làm resource leak.
10. Application JMX/Actuator metrics phản ánh đúng runtime.
11. Nếu target là WAR external, deploy thật lên external Tomcat đúng version và kiểm tra request.
12. Dependency graph/SBOM của artifact build đúng với baseline đã phê duyệt.

Đừng chỉ chạy unit tests để kết luận việc exclude/replace Tomcat không ảnh hưởng HTTP.

## 52. Các lỗi Spring Boot startup hay liên quan server dependency

| Dấu hiệu | Giả thuyết | Hướng điều tra |
|---|---|---|
| `Missing ServletWebServerFactory bean` | Exclude Tomcat nhưng không có Jetty/Undertow factory; auto-config bị loại | Runtime dependency graph, application type, custom beans |
| `Port 8080 was already in use` | Có process/Connector khác bind cùng cổng | OS listener, `server.port`, env overrides |
| Không có Tomcat startup log | App non-web/reactive/khác container hoặc logging changed | `spring.main.web-application-type`, dependencies, server factory |
| `NoClassDefFoundError: jakarta/servlet/...` | Legacy API hoặc thiếu Servlet runtime | Boot/Tomcat/library compatibility |
| Lỗi Servlet initializer khi external WAR | Wrong container version, missing initializer, WAR packaging | WAR classpath, Servlet API version |
| `NoSuchMethodError` của Tomcat embed | Version override không đồng bộ | BOM, resolved embed modules, runtime jars |
| MVC controller 404 khi app vẫn start | Wrong context path, handler scan/mapping, external WAR name | Context mapping và DispatcherServlet |
| `server.tomcat.*` không hiệu lực | Server thực là Jetty/Undertow hoặc external Tomcat | Factory/Connector metadata và JMX |
| WebSocket handshake fail sau gỡ JAR | Module/endpoint/proxy upgrade config thiếu | Dependency tree, proxy, upgrade logs |
| JSP render fail trên executable JAR | JSP engine/packaging không tương thích | JSP support matrix, WAR layout |
| OutOfMemoryError khi tăng workers | Native thread stack/heap/queue pressure | JVM, Connector, cgroup memory |
| Build chạy nhưng production thiếu driver | Runtime scope/package khác compile/test | Artifact contents, runtimeClasspath |
| Hai server khác nhau khởi động | Code tự `new Tomcat()` trong Spring Boot hoặc double factory | Bean graph, startup logs/listeners |
| CVE scanner báo server JAR không cần thiết | Exclusion chưa đầy đủ hoặc unused starter | Dependency insight/SBOM, packaging |

Điều tra theo thứ tự **dependency graph → application type → auto-config/factory → actual runtime server → Controller/Filter behavior**, thay vì chỉnh ngẫu nhiên `server.port` hoặc thêm library để “có đủ JAR”.

## 53. Bài lab 1: vẽ dependency graph của starter web

**Môi trường:** một project mẫu riêng, không sửa dự án production đang dùng.

1. Tạo project Spring Boot Servlet MVC với `spring-boot-starter-web`.
2. Ghi version Spring Boot và JDK được sử dụng.
3. Chạy `mvn dependency:tree` hoặc `./gradlew dependencies --configuration runtimeClasspath`.
4. Tìm `spring-webmvc`, `spring-boot-starter-tomcat` và `tomcat-embed-core`.
5. Ghi lại đường phụ thuộc từ starter-web tới các JAR thực tế.
6. Kiểm tra phiên bản Tomcat do BOM/platform quản lý.
7. Đóng gói JAR và inspect `BOOT-INF/lib` để xác nhận Tomcat embedded.
8. Chạy `java -jar`, gọi `/hello` và xác nhận startup logs.
9. Exclude Tomcat **trong branch lab** và thử start để quan sát lỗi nếu không có server thay thế.
10. Khôi phục dependency, chạy lại và viết giải thích vì sao Spring MVC không thể tự mở socket.

Kết quả cần có là **dependency graph đã resolve và runtime evidence**, không phải chỉ chép hình trong tài liệu.

## 54. Bài lab 2: đổi container nhưng giữ Spring MVC

1. Bắt đầu bằng app lab đã có controller `GET /hello` và test pass trên Tomcat.
2. Thêm exclusion cho `spring-boot-starter-tomcat` theo Maven/Gradle.
3. Thêm `spring-boot-starter-jetty` nếu Boot version hỗ trợ.
4. Xem dependency tree/runtimeClasspath và bảo đảm không còn embedded Tomcat ngoài ý muốn.
5. Chạy app, xác minh server là Jetty và controller vẫn trả `hello`.
6. Kiểm thử Servlet Filter, session cookie, multipart và startup/shutdown.
7. So property `server.tomcat.*` với property container thay thế; hiểu cái nào không còn tác dụng.
8. Trả Tomcat về làm default, ghi diff dependencies và hiệu ứng packaging.
9. Nếu lab/version hỗ trợ Undertow, có thể thử tương tự qua starter tương ứng.
10. Không kết luận performance Jetty/Tomcat từ một request `/hello`; benchmark dưới traffic mix thật nếu cần.

Mục tiêu: **MVC framework contract có thể giữ nguyên dù Servlet container implementation đổi**, trong phạm vi tương thích đã được Spring Boot hỗ trợ.

## 55. Bài lab 3: executable JAR so với external WAR

1. Tạo một Spring Boot Servlet app đơn giản với endpoint test.
2. Chạy executable JAR, xác nhận Tomcat embedded mở cổng theo `server.port`.
3. Đổi packaging sang WAR, thêm `SpringBootServletInitializer` và Tomcat dependency scope `provided`.
4. Build WAR rồi inspect `WEB-INF/lib`/`WEB-INF/lib-provided` nếu dùng executable repackaging.
5. Deploy lên một external Tomcat **tương thích Jakarta/Java version**.
6. Xác minh app mở URL theo Context path của external deployment.
7. Đổi Connector port trên external Tomcat và xác minh `server.port` trong WAR không phải nguồn điều khiển Connector đó.
8. Kiểm tra HttpSession, startup/shutdown lifecycle, logs và JNDI Resource nếu có.
9. Thử WAR executable bằng `java -jar` **chỉ khi artifact đã được cấu hình hỗ trợ**.
10. Ghi rõ hai con đường bootstrapping và ai sở hữu HTTP server/resource lifecycle.

Không đưa thư viện Tomcat embed trùng lặp vào `WEB-INF/lib` của external WAR khi container đã cung cấp implementation.

## 56. Bài lab 4: phát hiện version mismatch

1. Trên project test, ghi snapshot dependency tree và SBOM hiện tại.
2. Xác định tất cả `org.apache.tomcat.embed` modules và versions.
3. Giải thích dependency management/BOM đã chọn chúng thế nào.
4. Mô phỏng một override version **chỉ trên nhánh lab**, không publish artifact.
5. Chạy dependencyInsight/dependency tree, xem conflict/convergence.
6. Nếu app khởi động, vẫn chạy HTTP, WebSocket, multipart, graceful stop integration tests.
7. Khôi phục BOM-managed versions, xác nhận runtime modules thống nhất.
8. Đọc release notes/support matrix trước khi quyết định override thực tế.
9. Ghi lại tại sao `NoSuchMethodError` không chỉ là “thiếu dependency”.
10. Không dùng artifact deliberately-mismatched để deploy tới môi trường shared/production.

Mục tiêu không phải tạo lỗi production; mục tiêu là **biết xác minh quan hệ version giữa Boot, Spring Framework và Tomcat**.

## 57. Bài lab 5: cấu hình và quan sát embedded Tomcat

1. Dùng Spring Boot + Tomcat starter-web ở staging.
2. Đặt `server.port` và `server.tomcat.threads.max` cho workload nhỏ.
3. Đo startup logs, JMX ThreadPool và `GlobalRequestProcessor` ObjectNames.
4. Gửi request hợp lệ, tính request rate từ counter theo thời gian.
5. Tạo `WebServerFactoryCustomizer` thay một thuộc tính Connector được hỗ trợ.
6. Kiểm tra giá trị hiệu lực, không chỉ file YAML hoặc code setter.
7. Thử graceful shutdown khi có một request đang chạy hợp lệ.
8. So với metrics JDBC pool nếu thêm JDBC starter và DB test.
9. Thử scale ra hai instances trên hai ports, xem mỗi JVM có một Tomcat/pool riêng.
10. Dọn resource, shutdown JVM và xác minh socket/thread không tồn tại sau khi stop.

Không test flood HTTP hoặc gây OOM để “xác minh” limit; dùng tải có ngưỡng dừng và quyền thử nghiệm rõ ràng.

## 58. Quy trình vận hành khi thêm hoặc đổi web server dependency

1. **Inventory:** Boot/JDK/Spring Framework versions, packaging JAR/WAR, Servlet/Jakarta API baseline.
2. **Dependency graph:** chạy Maven/Gradle graph cho runtime, ghi starter/server implementation và modules versions.
3. **Owner:** ai sở hữu Connector, JNDI, JVM flags, Executor/ThreadPool, TLS, health/readiness.
4. **Change intent:** đổi server container hay chỉ thay đổi một Servlet/MVC feature?
5. **BOM/compatibility:** kiểm tra support matrix và các advisories/version patches.
6. **Scope:** đảm bảo compile/runtime/provided đúng với executable JAR/external WAR.
7. **Packaging verification:** inspect actual JAR/WAR và SBOM, không chỉ source dependency list.
8. **Integration tests:** HTTP routing, filters, sessions, WebSocket, multipart, TLS/proxy, graceful stop.
9. **Load test:** p95/p99, throughput, errors, CPU/GC, worker saturation, JDBC/DB capacity.
10. **Canary:** deploy một node, xác nhận server identity, config effect, request success và security policy.
11. **Gradual rollout:** giữ headroom cho JAR/WAR versions và shared DB connection counts.
12. **Rollback:** sẵn sàng quay về known-good container/dependencies nếu có regression.
13. **Document:** cập nhật kiến trúc, health/metrics, config ownership, incident runbook và service inventory.

Khi sửa một dependency server, rủi ro nằm cả ở **HTTP semantics, packaging và vận hành**, không chỉ khả năng code compile.

## 59. Checklist production

- [ ] Đã xác định `spring-boot-starter-web` cho Servlet MVC chứ không nhầm WebFlux/non-web.
- [ ] Có dependency tree/runtimeClasspath thực và hiểu nhánh kéo Tomcat.
- [ ] Biết Spring Boot BOM/platform nào quản lý Tomcat và Servlet dependencies.
- [ ] Không override embed modules theo version tùy ý hoặc trộn Tomcat/Servlet API không tương thích.
- [ ] Biết `spring-webmvc`/`DispatcherServlet` khác Tomcat `Connector`/`Context`.
- [ ] Chỉ có servlet container implementation được chủ đích chọn trên runtime classpath.
- [ ] Khi đổi Jetty/Undertow, đã xác nhận starter được Boot version hỗ trợ.
- [ ] Không để `server.tomcat.*` được coi là có hiệu lực khi runtime là server khác/external container.
- [ ] Cấu hình `server.port`, context path, filters, listeners và MVC routing được kiểm chứng.
- [ ] Packaging executable JAR có Tomcat embed JARs trong runtime artifact như dự kiến.
- [ ] External WAR có `SpringBootServletInitializer` và Tomcat scope phù hợp.
- [ ] Servlet namespace `jakarta.servlet`/`javax.servlet` đúng Boot/JDK/external Tomcat version.
- [ ] Hiểu `javax.sql.DataSource` vẫn thuộc Java SE.
- [ ] JSP engine/WebSocket/validation/security modules được thêm theo nhu cầu thật.
- [ ] JDBC/Actuator/Security/JPA không bị coi là chức năng tự có của starter-web.
- [ ] TLS, forwarded headers, secure cookies và proxy trust được cấu hình.
- [ ] Servlet Filters/MVC Security được kiểm tra bằng integration tests.
- [ ] Có graceful shutdown, readiness và resource cleanup dưới tải.
- [ ] Cấu hình CPU/heap/direct memory/ThreadPool/connection limits theo capacity đo được.
- [ ] Không dùng MockMvc thay thế toàn bộ tests chạy qua HTTP Connector thực.
- [ ] Xác minh những runtime artifacts nằm trong JAR/WAR bằng inspection/SBOM.
- [ ] Quản lý CVEs và dependency updates theo Boot-compatible release.
- [ ] Mỗi deployment có monitoring JVM/Tomcat/application và per-node labels rõ.
- [ ] Có canary, rollback, database/session compatibility trong rolling update.
- [ ] Tài liệu vận hành ghi rõ ai sở hữu Tomcat lifecycle: Boot process hay external container.

## 60. Câu hỏi tự kiểm tra

1. Spring Boot Starter khác một thư viện implementation bình thường ở điểm nào?
2. `spring-boot-starter-web` kéo Tomcat embedded qua quan hệ dependency như thế nào?
3. Vì sao `spring-webmvc` không thể một mình nhận HTTP request qua TCP?
4. `jakarta.servlet-api` có thay thế implementation Tomcat không?
5. BOM giúp giảm lỗi version nào, và vì sao override Tomcat ngoài BOM có rủi ro?
6. Maven `provided` khác `compile` thế nào trong external WAR?
7. Gradle `implementation` và `compileOnly` có ảnh hưởng gì đến runtime JAR?
8. Nếu exclude Tomcat mà không thêm servlet server khác, app MVC có thể lỗi gì?
9. Khi thêm Jetty, cần thay đổi lớp Controller/DispatcherServlet hay chỉ server dependency/config?
10. Vì sao cần kiểm tra support matrix trước khi dùng Undertow starter?
11. Nếu cả Tomcat và Jetty cùng xuất hiện, cách xác định factory thực sự đang chạy?
12. `TomcatServletWebServerFactory` khác Tomcat Connector và `DispatcherServlet` thế nào?
13. Vì sao executable Boot JAR thường không đọc external `server.xml`?
14. `SpringBootServletInitializer` có nhiệm vụ gì khi deploy WAR?
15. Vì sao WAR Boot 3/Jakarta không thể đơn giản deploy lên Tomcat 9/`javax.servlet`?
16. `javax.sql.DataSource` có cần đổi thành `jakarta.sql.DataSource` khi nâng Boot 3 không?
17. Khi dùng `@WebMvcTest`, request có đi qua network Connector thật không?
18. Những gì `@SpringBootTest(RANDOM_PORT)` kiểm chứng thêm?
19. Vì sao JSP có thể cần cách đóng gói và dependency khác với REST JSON?
20. WebSocket functionality có tự xuất hiện chỉ vì có module Tomcat WebSocket không?
21. `server.tomcat.threads.max` kiểm soát điều gì? Nó có ảnh hưởng external Tomcat không?
22. Starter-web có tự tạo JDBC DataSource, Spring Security và Actuator không?
23. Vì sao một thư viện `tomcat-embed-core` mới hơn có thể gây `NoSuchMethodError` với module khác?
24. Làm sao kiểm tra Tomcat version thật trong packaged JAR/WAR?
25. Nếu request 404 dù Tomcat start, bạn sẽ kiểm tra context path, DispatcherServlet và controller mapping thế nào?
26. Khi chuyển container, những tests HTTP/TLS/session/WS nào cần chạy lại?
27. Vì sao server dependency là vấn đề cả packaging, security và vận hành chứ không chỉ compile?

## 61. Kết luận

`spring-boot-starter-web` là một **tập dependency có mục đích** để xây dựng ứng dụng **Spring MVC trên Servlet stack**. Trong nhiều cấu hình Spring Boot Servlet truyền thống, nó kéo `spring-boot-starter-tomcat` và các `tomcat-embed-*` modules, nhờ đó Spring Boot có thể tự tạo Servlet container qua `ServletWebServerFactory` và nhận HTTP requests mà không cần external `server.xml`. Nhưng **Tomcat là implementation runtime**, còn `spring-webmvc`/`DispatcherServlet` là framework xử lý MVC; hai bên hợp tác qua Servlet API và vòng đời Container.

Muốn chủ động về quan hệ phụ thuộc, phải **đọc dependency tree/runtime classpath, dùng BOM để giữ version alignment, phân biệt compile/runtime/provided, kiểm tra packaged artifact và compatibility Servlet/Jakarta**. Khi cần đổi server, exclude Tomcat và thêm container được Boot version hỗ trợ; khi deploy WAR lên external Tomcat, chuyển quyền sở hữu Connector/lifecycle cho server bên ngoài và kiểm tra `SpringBootServletInitializer`/scope. Starter web không tự cung cấp database, security, Actuator hay production observability: những phần đó cần dependency, cấu hình và testing riêng.

Hiểu đúng **starter → transitive dependencies → auto-configuration → container runtime → Servlet/MVC request flow** giúp tránh lệch phiên bản, duplicate server, WAR/JAR packaging lỗi và các sự cố chỉ xuất hiện sau khi triển khai. Một ứng dụng Spring Boot/Tomcat đáng tin phải có dependency graph minh bạch, HTTP integration tests, security patches, runtime metrics và phương án canary/rollback phù hợp.

