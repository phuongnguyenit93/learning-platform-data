# SpringBootServletInitializer và cấu hình phụ thuộc provided

## 1. Mục tiêu bài học và phạm vi

Một dự án Spring Boot dùng Spring MVC thường khởi chạy bằng java -jar: Spring Boot tạo embedded servlet container, khởi tạo ApplicationContext rồi phục vụ HTTP. Nhưng trong một tổ chức đã vận hành **Apache Tomcat standalone** với Connector, TLS, logging, monitoring, JNDI và cơ chế triển khai WAR tập trung, cùng ứng dụng có thể cần đóng gói thành WAR để **Tomcat đang chạy** quản lý vòng đời Servlet Context. Khi chuyển từ executable JAR sang deployable WAR, hai điểm quan trọng nhất là:

1. Cung cấp một lớp kế thừa **SpringBootServletInitializer** để môi trường Servlet bên ngoài có điểm khởi tạo Spring Boot application.
2. Đánh dấu embedded servlet container dependency là **provided** (Maven) hoặc **providedRuntime** (Gradle), để container ngoài không bị xung đột với thư viện servlet engine đóng gói trong ứng dụng.

Bài viết này thuộc chương **Spring Boot** của module học kiến trúc/vận hành Apache Tomcat, vì vậy không chỉ dừng ở hai dòng cấu hình: ta sẽ phân tích classloading, WAR layout, cách build/triển khai/kiểm thử, ranh giới giữa cấu hình Spring Boot và Tomcat, các lỗi production thường gặp và phương án rollback.

Sau bài học, bạn có thể:

- Phân biệt executable JAR, executable WAR và ordinary/deployable WAR.
- Giải thích vì sao main() không phải entrypoint mà Tomcat gọi khi deploy WAR.
- Viết SpringBootServletInitializer chuẩn cho Spring Boot 3.5 trên Tomcat 10.1.
- Hiểu tác dụng của SpringApplicationBuilder.configure và sự khác nhau với SpringApplication.run.
- Đặt đúng Maven packaging=war, spring-boot-starter-tomcat scope provided; hoặc Gradle war plugin và providedRuntime.
- Kiểm tra WEB-INF/classes, WEB-INF/lib và WEB-INF/lib-provided trong WAR và hiểu ý nghĩa về runtime classpath.
- Hiểu transitive dependencies, providedCompile/compileOnly và lỗi trùng Tomcat/Servlet API.
- Nhận diện ràng buộc Java, Spring Boot, Servlet/Jakarta và phiên bản Tomcat.
- Triển khai WAR đúng Context path, quản lý profile/config/secrets, Servlet filters và JNDI.
- Chẩn đoán lỗi 404, ClassNotFoundException, LinkageError, ServletException, deployment fail hoặc ứng dụng khởi động hai lần.
- Lập quy trình smoke test, CI validation, canary, thread/classloader leak check và production checklist.

Các ví dụ chính dùng **Spring Boot 3.5.x, Java 17/21, Tomcat 10.1 và Jakarta Servlet 6.0**. Đây là một tổ hợp kỹ thuật được tài liệu Spring Boot 3.5 hỗ trợ; bản vá chính xác phải được chọn theo BOM và security policy tại thời điểm triển khai. Ví dụ không ngầm khẳng định có thể deploy một Spring Boot 4 WAR lên Tomcat 10.1.

## 2. Kiểm tra tính tương thích trước khi viết code

Khi học Servlet container, sai phiên bản có thể gây lỗi trước khi bất kỳ controller nào chạy. Một WAR có thể compile và chạy bằng embedded container nhưng fail lúc Tomcat ngoài scan classes, load Servlet initializer hoặc khởi tạo Spring ApplicationContext.

| Thành phần | Nhánh ví dụ phù hợp Tomcat 10.1 | Điều cần nhớ |
|---|---|---|
| Spring Boot | 3.5.x | Sử dụng Spring Framework 6.2 và Jakarta APIs |
| Java | Tối thiểu 17; ví dụ 17 hoặc 21 | Máy build/CI và JVM Tomcat phải tương thích class file |
| Apache Tomcat | 10.1.x | Servlet 6.0; cung cấp Jakarta Servlet implementation |
| Servlet API | jakarta.servlet (Servlet 6.0) | Không dùng javax.servlet legacy của Tomcat 9 trong WAR Boot 3.5 |
| Spring MVC starter | spring-boot-starter-web | Mang embedded Tomcat transitively khi không override scope |
| Tomcat dependency trong WAR | spring-boot-starter-tomcat với Maven provided hoặc Gradle providedRuntime | External Tomcat cung cấp servlet engine lúc deploy |
| Spring Boot 4.x | Ngoài phạm vi triển khai ví dụ trên Tomcat 10.1 | Baseline Servlet 6.1 / Jakarta EE 11; dùng Tomcat 11 phù hợp |

**Cảnh báo về Spring Boot 4:** các tài liệu hiện hành cho thấy Spring Boot 4.x yêu cầu Servlet 6.1+ và dùng Tomcat 11.x. Tomcat 10.1 chỉ triển khai Servlet 6.0, nên chuyển đơn thuần phiên bản Boot từ 3.x lên 4.x trong pom.xml rồi giữ nguyên Tomcat 10.1 là một nâng cấp không tương thích. Nếu cần Boot 4, phải lên kế hoạch nâng container và các dependencies tương ứng. Ngược lại, khi vẫn vận hành Tomcat 10.1, khóa Boot ở một nhánh có support matrix phù hợp và vá các CVEs đúng phiên bản.

### 2.1. Không chỉ kiểm tra “Java version” ở laptop

Có ít nhất ba runtime có thể khác nhau:

~~~text
Developer workstation: Maven/Gradle dùng JDK nào?
CI build runner:         Compiler toolchain release nào?
Tomcat service:          JVM chạy service/version nào?
~~~

Nếu project compile bằng Java 21 bytecode nhưng Tomcat service chạy Java 17, deploy có thể lỗi UnsupportedClassVersionError. Không sửa bằng cách copy JDK từ máy develop; cần kiểm tra Java toolchain, JVM service thực, và dependency compatibility.

### 2.2. javax.servlet và jakarta.servlet

Spring Boot 3.x + Tomcat 10.1 dùng:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
~~~

Trong khi ứng dụng cũ viết cho Tomcat 9 có thể dùng javax.servlet.*. Hai namespace không tương đương về binary. Đánh dấu starter-tomcat provided **không tự chuyển namespace** của application code, security filters hay thư viện legacy.

Mặt khác, javax.sql.DataSource và javax.naming.InitialContext vẫn là Java SE APIs; không đổi chúng thành jakarta.sql.* hoặc jakarta.naming.*. Migration phải phân biệt API Jakarta EE với API có sẵn trong JDK.

## 3. Ba mô hình chạy Spring Boot và ranh giới container

~~~mermaid
flowchart TB
    subgraph J["Executable JAR: java -jar app.jar"]
      J1["Spring Boot loader / main()"] --> J2["Embedded Tomcat"]
      J2 --> J3["Spring ApplicationContext + Servlet MVC"]
    end
    subgraph W["Deployable WAR: Tomcat standalone"]
      T1["Tomcat Service / Host / Context"] --> T2["Servlet SPI / WebApplicationInitializer"]
      T2 --> T3["SpringBootServletInitializer.configure()"]
      T3 --> T4["Spring ApplicationContext + Servlet MVC"]
    end
~~~

### 3.1. Executable JAR

~~~sh
java -jar orders-app.jar
~~~

Main class gọi SpringApplication.run. Spring Boot auto-configuration tạo embedded servlet web server nếu dependency/classpath và application type phù hợp. Lúc này các thuộc tính như server.port và cấu hình server.tomcat.* thường áp dụng cho embedded web server được tạo bởi chính application.

### 3.2. Deployable WAR trong Tomcat bên ngoài

~~~text
Tomcat starts
  -> Deploys orders.war as a Servlet Context
  -> Discovers Spring Servlet initializer
  -> SpringBootServletInitializer builds SpringApplication
  -> Initializes ApplicationContext, DispatcherServlet, Filters
  -> Tomcat Connector accepts and dispatches requests
~~~

Tomcat **đã tồn tại** và sở hữu HTTP Connector, ports, ThreadPool, Host/Context, classloader, TLS và lifecycle. Spring Boot không được tạo thêm một embedded Tomcat trong cùng WAR để “mở thêm port” khi chạy theo cách này.

### 3.3. Executable WAR có hai chế độ khởi động

Khi dùng Spring Boot Maven/Gradle plugin để repackage WAR, artifact có thể vừa triển khai tới Tomcat ngoài, vừa chạy được:

~~~sh
java -jar orders.war
~~~

Ở chế độ java -jar, Spring Boot loader nhìn thấy các thư viện embedded container trong WEB-INF/lib-provided để tạo server. Ở chế độ deploy vào Tomcat ngoài, container dùng classpath webapp thông thường, không đưa những JAR trong WEB-INF/lib-provided vào webapp runtime classpath. **Provided không có nghĩa chúng biến mất khỏi executable WAR**; vị trí đóng gói phục vụ hai chế độ khác nhau.

Không dùng java -jar và deploy cùng một WAR trên Tomcat rồi giả định chúng đang chạy cùng port, configuration và lifecycle. Hai cách chạy là hai process/configuration khác nhau.

## 4. SpringBootServletInitializer thực sự làm gì?

SpringBootServletInitializer nằm trong package:

~~~text
org.springframework.boot.web.servlet.support.SpringBootServletInitializer
~~~

Nó tích hợp Spring Boot vào quy trình khởi tạo ứng dụng dựa trên Servlet SPI của Spring Framework (Servlet 3.0+), thông qua cơ chế WebApplicationInitializer/ServletContainerInitializer. Khi container deploy WAR, Spring framework có thể phát hiện và gọi initializer phù hợp, thay vì gọi public static void main(String[] args).

### 4.1. Một lớp Application dùng cho cả WAR và java -jar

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

Trong đoạn mã:

1. @SpringBootApplication bật configuration, auto-configuration và component scanning từ package root thích hợp.
2. extends SpringBootServletInitializer cho phép container bên ngoài bootstrap SpringApplication.
3. configure(SpringApplicationBuilder) đăng ký source class mà Spring sẽ dùng khi chạy dưới Servlet container.
4. main() là entrypoint cho executable JAR/WAR; nó **không cần được Tomcat gọi** trong external WAR deployment.
5. SpringBootServletInitializer không thay thế cho web.xml trong mọi tình huống migration legacy, nhưng với Boot MVC thông thường có thể hoạt động không cần web.xml.

### 4.2. Vì sao configure trả lại builder?

Phương thức configure được framework gọi khi khởi tạo application trong servlet container. Thường nó chỉ cần chỉ định nguồn cấu hình chính:

~~~java
@Override
protected SpringApplicationBuilder configure(
        SpringApplicationBuilder builder) {
    return builder.sources(OrdersApplication.class);
}
~~~

Không cần gọi builder.run() ngay trong configure. SpringBootServletInitializer điều phối quá trình chạy SpringApplication; tự gọi run() trong configure hoặc gọi main() thủ công từ một ServletContextListener khác có thể tạo context trùng hoặc làm lifecycle khó kiểm soát.

### 4.3. main() và configure() không có cùng call path

| Tình huống | Entrypoint | Logic khởi tạo chính |
|---|---|---|
| java -jar orders.jar | main() | SpringApplication.run |
| java -jar orders.war | main() qua Spring Boot launcher | SpringApplication.run |
| Tomcat deploy orders.war | Servlet container initializer | SpringBootServletInitializer.configure |
| Unit test thuần | JUnit/test runner | Context test nếu được tạo |

Đây là lý do đặt một logic quan trọng chỉ trong main() có thể làm external WAR thiếu cấu hình. Nếu muốn cùng customization cho cả hai cách chạy, đưa logic chung vào một helper được cả main và configure sử dụng.

### 4.4. Chia sẻ builder customization cho cả hai chế độ

~~~java
package com.example.orders;

import org.springframework.boot.Banner;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class OrdersApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder builder) {
        return customize(builder);
    }

    public static void main(String[] args) {
        customize(new SpringApplicationBuilder()).run(args);
    }

    private static SpringApplicationBuilder customize(
            SpringApplicationBuilder builder) {
        return builder
                .sources(OrdersApplication.class)
                .bannerMode(Banner.Mode.OFF);
    }
}
~~~

Không hardcode production-only profiles, credentials, TCP ports hoặc file paths vào helper trên. Những thuộc tính phụ thuộc môi trường nên đến từ profile/config/secret injection đã được quản lý.

### 4.5. Vì sao không tự khởi tạo embedded Tomcat trong configure?

External WAR đã có Tomcat Server và ServletContext. Nếu code tự tạo Tomcat mới hoặc SpringApplication loại SERVLET theo cách ép tạo embedded server bên trong initializer, có thể gặp port conflicts, thread leaks, duplicate application contexts và lifecycle sai. Mục đích của SpringBootServletInitializer là **gắn Boot vào container chủ**, không phải lồng thêm một server.

## 5. Maven: packaging war và scope provided

Với Maven, cần hai điều độc lập:

1. Build tạo WAR thay vì default JAR.
2. Container dependency được cấp bởi Tomcat ngoài lúc deploy.

### 5.1. pom.xml ví dụ cho Spring Boot 3.5.x

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.16</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>orders</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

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
            <artifactId>spring-boot-starter-tomcat</artifactId>
            <scope>provided</scope>
        </dependency>

        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-test</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <finalName>orders</finalName>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Version 3.5.16 ở đây là ví dụ một bản vá trong nhánh 3.5; không có nghĩa bạn nên giữ nguyên version vĩnh viễn. Chọn bản vá được phê duyệt sau khi xác minh dependencies, CVEs và BOM tương ứng. Với spring-boot-starter-parent, Maven đã có dependency management/plugin configuration cho workflow phổ biến. Nếu không dùng parent, cần import Spring Boot BOM và cấu hình plugins/versions/goal repackage phù hợp.

### 5.2. Tại sao vẫn khai báo starter-web và starter-tomcat?

spring-boot-starter-web có dependency **transitive** tới spring-boot-starter-tomcat trong mô hình Spring MVC thông thường. Tuy nhiên, để thay đổi scope của servlet container từ compile/runtime mặc định sang provided, ta thêm dependency spring-boot-starter-tomcat trực tiếp với scope provided. Maven conflict mediation dùng khai báo trực tiếp để quyết định scope; phần Spring MVC và các libraries cần thiết khác vẫn được đóng gói.

Không đánh dấu **cả starter-web** thành provided: Tomcat ngoài không cung cấp Spring MVC, Spring Boot auto-configuration hoặc các application libraries. Khi đó WAR sẽ thiếu framework và có thể ném ClassNotFoundException ngay lúc khởi tạo.

### 5.3. Phân biệt Maven scopes

| Scope | Compile classpath | Test classpath | Runtime dependencies của deployable WAR | Trường hợp dùng |
|---|---|---|---|---|
| compile | Có | Có | Thường trong WEB-INF/lib | Spring MVC, app logic libraries |
| runtime | Không compile trực tiếp nhưng có runtime | Có | Trong WEB-INF/lib | JDBC client library hoặc runtime-only component |
| provided | Có | Có | Không trong WEB-INF/lib, container/runtime cung cấp | Servlet container library |
| test | Chỉ test | Có | Không | JUnit, Spring Boot Test |
| system | Phụ thuộc local path | Có với hạn chế | Không phù hợp packaging tái lập | Tránh dùng trong ứng dụng chuẩn |

Scope provided không phải synonym của optional. Optional nhằm điều khiển transitive exposure cho người tiêu thụ dependency, còn provided mô tả dependency đã có trong môi trường chạy đích.

### 5.4. Khi có dependencyManagement và BOM

Nếu project dùng Spring Boot BOM thay vì starter-parent, dependency versions có thể được quản lý bằng BOM, nhưng việc build WAR/repackage cần cấu hình riêng. Đừng nghĩ import BOM tự động đổi packaging thành WAR hoặc tự chạy spring-boot:repackage.

Kiểm tra effective POM và Maven dependency tree khi nghi scope bị override:

~~~sh
./mvnw help:effective-pom
./mvnw dependency:tree -Dincludes=org.apache.tomcat.embed
./mvnw dependency:tree -Dincludes=jakarta.servlet
~~~

Các lệnh trên cần project thực và Maven wrapper đã có. Tài liệu này chỉ minh họa thao tác kiểm tra, không yêu cầu chạy build trên project học hiện tại. Trong các toolchain khác Windows/Linux, dùng mvnw.cmd hoặc mvn tương ứng.

### 5.5. Khi nào không nên dùng provided?

Không áp dụng provided cho:

- Spring Boot autoconfigure, Spring Context hoặc Spring MVC mà Tomcat không cung cấp.
- Jackson/validation/database driver cần riêng cho WAR trừ khi được container cấp theo architecture rõ.
- Các service clients và DTO libraries mà ứng dụng gọi trực tiếp.
- Spring Security filters và authentication integration do WAR sở hữu.

Ví dụ JDBC driver cần xác định ai sở hữu DataSource: nếu Tomcat JNDI DataSource được quản lý ở server common classloader, driver thường nên nằm trong Tomcat lib với phạm vi được kiểm soát; nếu ứng dụng tự quản HikariDataSource bên trong WAR, driver thường là runtime dependency của ứng dụng. Không đặt mọi JDBC driver provided chỉ vì Tomcat là container.

## 6. Gradle: war plugin và providedRuntime

Gradle có khái niệm provided riêng của War plugin. **providedRuntime** khác **compileOnly**: Gradle War plugin đưa các dependencies providedRuntime vào runtime/test runtime classpaths nhưng loại chúng khỏi WEB-INF/lib trong WAR triển khai ngoài container.

### 6.1. build.gradle (Groovy DSL) cho Boot 3.5

~~~groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '3.5.16'
    id 'io.spring.dependency-management' version '1.1.7'
}

group = 'com.example'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    providedRuntime 'org.springframework.boot:spring-boot-starter-tomcat'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
}

tasks.named('bootWar') {
    archiveFileName = 'orders.war'
}
~~~

Phiên bản plugin io.spring.dependency-management là một ví dụ phù hợp với nhánh dự án; kiểm tra version được support theo Gradle thực. Nếu dùng Gradle BOM/platform strategy khác, không nhất thiết cần chính plugin dependency-management, nhưng phải đảm bảo Boot dependency versions được điều phối nhất quán.

### 6.2. build.gradle.kts (Kotlin DSL)

~~~kotlin
plugins {
    java
    war
    id("org.springframework.boot") version "3.5.16"
    id("io.spring.dependency-management") version "1.1.7"
}

group = "com.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    providedRuntime("org.springframework.boot:spring-boot-starter-tomcat")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.named<org.springframework.boot.gradle.tasks.bundling.BootWar>("bootWar") {
    archiveFileName.set("orders.war")
}
~~~

Trong Gradle 7/8, lệnh và task cụ thể phụ thuộc phiên bản Spring Boot plugin. Ví dụ minh họa cách đặt war plugin, providedRuntime và bootWar artifact name; project thực cần pin Gradle wrapper và Boot plugin versions tương thích.

### 6.3. providedRuntime không phải compileOnly

| Configuration | Compile classpath | Runtime/test runtime | WEB-INF/lib | Khi nào dùng |
|---|---|---|---|---|
| implementation | Có | Có | Có | Thư viện ứng dụng cần |
| runtimeOnly | Không cho compile main | Có | Có | Runtime-only deps |
| compileOnly | Có | Không có runtime/test runtime mặc định | Không | Compile-only annotations/APIs |
| providedCompile | Có | Có theo War plugin | Không | Container-provided compile dependency |
| providedRuntime | Theo War plugin, đảm bảo runtime/test availability | Có | Không | Embedded container starter |

Spring Boot khuyến nghị **providedRuntime** thay vì compileOnly cho embedded servlet container khi xây deployable WAR. Nếu dùng compileOnly, test dùng embedded web environment có thể thất bại vì thiếu Tomcat trên test runtime classpath. Nếu dùng implementation cho starter-tomcat, archive có thể chứa các Tomcat implementation JAR trong WEB-INF/lib và cạnh tranh với container thật.

### 6.4. Các dependency provided có ảnh hưởng transitive

Gradle War plugin ghi rõ các provided configurations hoạt động transitive. Một dependency được khai báo provided có thể kéo theo các thư viện phụ thuộc và khiến chúng cũng bị loại khỏi WAR, kể cả khi một phần được khai báo implementation. Vì vậy cần kiểm tra resolved runtimeClasspath và nội dung archive, không suy từ build.gradle text alone.

Ví dụ:

~~~sh
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency tomcat-embed-core --configuration runtimeClasspath
./gradlew bootWar
~~~

Không sửa dependency scopes chỉ để “test pass” mà không kiểm tra output archive và classpath khi deploy lên Tomcat ngoài.

## 7. Giải phẫu một executable WAR đúng cấu trúc

WAR không chỉ là JAR đổi đuôi. Đây là archive theo quy ước Servlet/Jakarta web application với WEB-INF, classes và libraries. Khi có Spring Boot plugin repackaging, archive còn có loader cho chế độ java -jar.

~~~text
orders.war
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/...        (Spring Boot loader, nếu repackage)
├── WEB-INF/
│   ├── classes/
│   │   ├── com/example/orders/OrdersApplication.class
│   │   ├── com/example/orders/OrdersController.class
│   │   └── application.properties
│   ├── lib/
│   │   ├── spring-webmvc-<version>.jar
│   │   ├── spring-boot-<version>.jar
│   │   └── application-libraries-...
│   └── lib-provided/
│       ├── tomcat-embed-core-<version>.jar
│       ├── tomcat-embed-el-<version>.jar
│       └── other-provided-runtime-libraries-...
└── ...
~~~

Tên JAR mang tính minh họa; thành phần thực tế phụ thuộc BOM, plugins và dependency graph.

### 7.1. WEB-INF/classes

Chứa compiled application classes và resources trong classpath của WAR. Tomcat webapp classloader có thể nhìn thấy các class này. Spring Boot scan các @Configuration/@Component/@Controller từ package root thích hợp; nếu package application class nằm dưới một nhánh hẹp không bao phủ controllers, có thể deploy thành công nhưng trả 404.

### 7.2. WEB-INF/lib

Chứa các JAR **ứng dụng cần tại runtime khi deploy ngoài container**: Spring Boot/Spring MVC/Jackson và các dependency không provided. Tomcat không tự cung cấp Spring Boot hoặc Spring MVC chỉ vì ứng dụng là WAR.

### 7.3. WEB-INF/lib-provided

Trong executable WAR do Spring Boot plugin tạo, provided dependencies được đặt dưới WEB-INF/lib-provided. Spring Boot launcher dùng chúng khi chạy archive bằng java -jar. Tomcat external deploy thông thường chỉ đưa WEB-INF/classes và WEB-INF/lib vào webapp classpath; không coi WEB-INF/lib-provided là thư viện của webapp.

**Đây là khác biệt quan trọng:** thấy tomcat-embed-core ở WEB-INF/lib-provided **không có nghĩa** WAR đang mang một embedded Tomcat vào runtime của external Tomcat. Ngược lại, thấy tomcat-embed-core trong WEB-INF/lib của WAR là dấu hiệu cần điều tra scope/build config.

### 7.4. Plain WAR so với bootWar

| Artifact/task | Đặc điểm chính | Kiểm tra |
|---|---|---|
| Maven war package không repackage | Deployable WAR theo Servlet spec | Có WEB-INF/classes/lib và compile đúng |
| Maven WAR có spring-boot:repackage | Executable WAR kèm Boot loader | Có launcher/manifest và lib-provided |
| Gradle war | Standard WAR | Có WEB-INF và libs không provided |
| Gradle bootWar | Executable WAR do Boot plugin tạo | Có Boot loader, lib-provided |

Trong một số build, cả plain WAR và bootWar có thể được sinh ra với classifier hoặc tên khác. **Không deploy nhầm** file *.war.original (nếu build tạo), file plain khác, hoặc một archive từ lần build cũ chỉ vì tên gần giống nhau. CI nên xuất ra đúng tên file và checksum/hash được kiểm tra.

### 7.5. Xem nội dung WAR thay vì đoán

Với JDK có jar tool:

~~~sh
jar tf target/orders.war | grep 'WEB-INF/'
~~~

Trên Windows PowerShell không có grep mặc định:

~~~powershell
jar tf target/orders.war | Select-String "WEB-INF/"
~~~

Nếu dùng Gradle:

~~~sh
jar tf build/libs/orders.war
~~~

Tìm những phần:

~~~text
WEB-INF/classes/com/example/orders/OrdersApplication.class
WEB-INF/lib/spring-webmvc-...
WEB-INF/lib-provided/tomcat-embed-core-...
~~~

**Red flags:**

- Không có OrdersApplication.class hoặc initializer class → đóng gói/compile sai.
- Không có Spring Boot/Spring MVC JAR trong WEB-INF/lib → đã provided nhầm hoặc build excludes.
- Có cả javax.servlet-api và jakarta.servlet-api với scope lẫn lộn, hoặc Tomcat embed JAR trong WEB-INF/lib → nguy cơ classloading conflict.
- Không có manifest/Boot launcher nhưng CI cố chạy java -jar executable WAR → sai artifact type.

### 7.6. Không suy ra tính đúng từ độ lớn file

WAR lớn hơn sau khi bật executable layout vì chứa lib-provided phục vụ java -jar; điều đó không tự đồng nghĩa có duplicate classloader ở Tomcat ngoài. Quan trọng là **vị trí** dependency trong archive và cách Tomcat load nó.

Ngược lại, WAR nhỏ bất thường có thể thiếu Spring Boot libraries vì provided sai phạm vi. Build success chỉ chứng minh archive được tạo, không chứng minh Servlet container có thể bootstrap application.

## 8. Ví dụ controller và cấu trúc project tối thiểu

Cấu trúc dự án Maven:

~~~text
orders/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/com/example/orders/
│   │   │   ├── OrdersApplication.java
│   │   │   └── OrdersController.java
│   │   └── resources/
│   │       └── application.properties
│   └── test/java/com/example/orders/
│       └── OrdersApplicationTests.java
└── target/orders.war   (sau khi package)
~~~

Controller:

~~~java
package com.example.orders;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;

@RestController
public class OrdersController {

    @GetMapping("/api/health")
    public Map<String, String> health() {
        return Map.of("status", "ok");
    }
}
~~~

Với Context path /orders, URL bên ngoài là:

~~~text
http://localhost:8080/orders/api/health
~~~

Servlet mapping nội bộ của Spring MVC vẫn là /api/health; Tomcat xử lý context path /orders ở tầng ngoài. Không đăng ký controller thành "/orders/api/health" chỉ vì WAR tên orders, nếu không muốn URL vô tình thành /orders/orders/api/health.

### 8.1. Một SpringBootServletInitializer là đủ

Trong app đơn giản, đặt SpringBootServletInitializer ngay ở OrdersApplication là hợp lý. Không tạo nhiều subclasses đều được Servlet SPI scan trong cùng WAR nếu chúng cùng bootstrap contexts không có chủ đích. Các initializer từ một legacy Spring XML app cũng có thể tạo DispatcherServlet khác nếu để nguyên và cấu hình Boot mới đồng thời.

### 8.2. Package scanning

@SpringBootApplication ở com.example.orders scan package đó và các subpackages theo convention. Nếu controller được đặt tại com.example.api ngoài cây ấy, Spring có thể không tìm thấy bean. Kiểm tra package hierarchy trước khi sửa Tomcat mapping hoặc load balancer.

### 8.3. Ứng dụng không cần web.xml trong trường hợp thường

Khi các API/Servlet initializer được container hỗ trợ, WAR Boot MVC có thể đăng ký DispatcherServlet và filters qua Spring Boot auto-configuration. Nếu chuyển từ ứng dụng Servlet cũ có web.xml, vẫn có thể cần migrate các servlet/filter/listener mappings, context parameters hoặc XML application contexts vào Java config.

Không xóa web.xml cũ trong một hệ thống legacy khi chưa inventory: một vài security filters, listeners hoặc servlet mapping có thể biến mất sau deploy.

## 9. Build và chạy thử ở hai chế độ

### 9.1. Maven package

~~~sh
./mvnw clean package
~~~

Với pom.xml nêu ở mục 5, artifact dự kiến:

~~~text
target/orders.war
~~~

Nếu Maven plugin repackage goal được cấu hình theo parent/plugin, WAR có thể vừa deploy được vừa executable. Kiểm tra manifest và nội dung thực; không kết luận từ tên *.war.

### 9.2. Chạy executable WAR khi phù hợp

~~~sh
java -jar target/orders.war
~~~

Ở chế độ này Spring Boot launcher dùng embedded servlet container. Nếu chưa chỉnh server.port và không có process khác chiếm cổng, nó thường chạy trên 8080. Khi chạy external Tomcat trên cùng cổng 8080, phải đổi cổng trong một môi trường để tránh BindException.

### 9.3. Gradle build

~~~sh
./gradlew clean bootWar
~~~

File thường ở build/libs/orders.war nếu đã cấu hình archiveFileName. Kiểm tra artifact output của task thay vì dùng wildcard lấy WAR đầu tiên trong directory có nhiều file.

### 9.4. Tests phải bao phủ cả hai chế độ nếu dự kiến dùng cả hai

Unit tests/Spring MVC slice tests không chứng minh external Tomcat deployment thành công. Một kiểm tra đầy đủ cần:

- Test Spring ApplicationContext hoạt động với classpath build.
- Test @SpringBootTest với embedded web environment nếu production cũng có chế độ java -jar.
- Test WAR thật deploy lên Tomcat 10.1 với JVM/Servlet environment đích.
- Test HTTP endpoints, security filters, serialization, JNDI, health và shutdown/redeploy.

providedRuntime cho Tomcat giúp embedded integration tests có runtime container trên test classpath. Nếu test thất bại sau khi thay bằng compileOnly, cần sửa dependency scope thay vì loại bỏ test.

## 10. Deploy WAR lên Tomcat standalone

Giả sử Tomcat đã được cài, cấu hình và quản lý riêng khỏi ứng dụng. Dùng CATALINA_BASE để xác định đúng instance đang chạy; không sao chép artifact vào một thư mục Tomcat khác cùng máy.

### 10.1. Triển khai qua webapps với autoDeploy phù hợp

Ví dụ mô hình đơn giản:

~~~text
$CATALINA_BASE/webapps/orders.war
~~~

Nếu Host cho phép deployOnStartup/autoDeploy, Tomcat có thể nhận WAR và triển khai thành Context /orders. Tuy nhiên, trong production, chính sách deploy có thể dùng Tomcat Manager, Context descriptors, symlink hoặc orchestration; không mặc định copy WAR là đủ.

Tomcat Host cấu hình appBase và Context path. Nếu muốn root context /, artifact thường tên ROOT.war; nếu Context path /orders/api, tên theo quy tắc Tomcat auto-deploy thường dùng dấu #, chẳng hạn orders#api.war.

### 10.2. Ví dụ lệnh copy minh họa

~~~sh
cp target/orders.war "$CATALINA_BASE/webapps/orders.war"
~~~

Chỉ phù hợp khi môi trường cho phép copy file vào webapps và đã có quy trình kiểm tra/rollback. Không copy cùng lúc khi deploy khác còn đang chạy hoặc trực tiếp thay file trong thư mục exploded production mà không có drain.

### 10.3. Kiểm tra startup logs và endpoint

~~~sh
curl -i http://localhost:8080/orders/api/health
~~~

Một response HTTP 200 chỉ cho biết route đã được phục vụ tại thời điểm đó; cần thêm kiểm tra Spring profiles, JNDI, DB, authorization và readiness nếu app có dependencies.

Tomcat logs có thể nêu triển khai context, Spring Boot logs có thể nêu khởi tạo ApplicationContext. Nếu startup thất bại, phải tìm **root cause đầu tiên** trong Catalina/container logs và Spring stack trace, không chỉ đọc dòng “Deployment of web application archive completed”.

### 10.4. Sử dụng Context descriptor bên ngoài

Trong production, một file:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

có thể mô tả app deployment và JNDI resources. Tên Catalina/localhost chỉ tương ứng Engine/Host mặc định; với Host khác, directory thay đổi.

External Context descriptor có thể ưu tiên so với META-INF/context.xml đóng trong WAR. Không đổi tên WAR rồi giả định JNDI resource trong orders.xml tự theo Context mới; xem nguyên tắc Host deployment của Tomcat.

### 10.5. Failover, session và classloader

Khi deploy một WAR Boot lên hai Tomcat nodes:

- Mỗi node có một Spring ApplicationContext và webapp classloader riêng.
- Spring singleton bean chỉ singleton **trong mỗi ApplicationContext**, không phải singleton toàn cluster.
- In-memory sessions và caches không tự chia sẻ giữa nodes.
- Scheduled jobs trong @Scheduled của cả hai nodes có thể cùng chạy; cần ownership/leader/election/idempotency nếu nghiệp vụ yêu cầu một lần.
- Database pools, Tomcat Executor, JNDI resources và TLS certs cần được cấu hình/giám sát ở từng instance.

SpringBootServletInitializer chỉ giải quyết việc **khởi động WAR**, không cung cấp clustering, distributed locks hoặc session replication.

## 11. Ai sở hữu port, context path và Connector?

Một trong các lỗi thường gặp là cấu hình:

~~~properties
server.port=9090
server.servlet.context-path=/orders
server.tomcat.threads.max=400
server.ssl.enabled=true
~~~

và kỳ vọng WAR deploy trên Tomcat standalone sẽ nghe cổng 9090, tạo Context /orders và bật TLS theo cấu hình Spring.

### 11.1. Quy tắc khi external Tomcat đang sở hữu web server

| Cấu hình | Executable JAR/WAR embedded | WAR triển khai trên Tomcat ngoài |
|---|---|---|
| server.port | Spring Boot cấu hình embedded listening port | Tomcat Connector port nằm ở server.xml/service config |
| server.servlet.context-path | Spring Boot đặt context path cho embedded server | Tomcat Host/Context hoặc WAR filename quyết định deployment context path |
| server.tomcat.threads.max | Tác động embedded Tomcat thread settings | Không thay ThreadPool của Tomcat standalone |
| server.ssl.* | Có thể cấu hình embedded HTTPS | TLS Connector/reverse proxy của runtime ngoài quản lý |
| server.compression.* | Embedded HTTP compression | External Connector/proxy quyết định compression |
| logging.level.* | Cấu hình application logging | Vẫn có thể tác động Spring application logs |
| spring.datasource.* | Ứng dụng tự tạo DataSource | Vẫn có thể tác động, trừ khi dùng JNDI theo config khác |
| spring.profiles.active | Spring application profiles | Có thể tác động app, nhưng scope cấp JVM nên cần cẩn trọng |

Không có nghĩa mọi thuộc tính server.* đều bị bỏ qua trong WAR; một số thuộc tính liên quan Servlet registration, headers, session/security behavior có thể vẫn có tác dụng qua Spring auto-configuration. Cần xác định property gắn với **embedded web server factory** hay gắn với **web application**.

### 11.2. Tránh nhân đôi context path

Nếu Tomcat deploy orders.war thành /orders, code Spring MVC nên khai báo:

~~~java
@GetMapping("/api/orders")
~~~

URL public là /orders/api/orders. Nếu cũng thêm /orders vào route và cố ép server.servlet.context-path, có thể tạo đường dẫn trùng hoặc 404. Với reverse proxy có path rewrite, kiểm tra thêm proxy stripping/forwarding semantics.

### 11.3. Tomcat external dùng Connector config riêng

Ví dụ cấu hình Connector minh họa:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           maxThreads="200"
           connectionTimeout="20000" />
~~~

Không copy số maxThreads=200 như lựa chọn performance mặc định cho mọi workload. Với Tomcat shared Executor, maxThreads của Connector có thể bị bỏ qua; phải xem Executor được gắn thực tế. Cấu hình TLS/HTTP2/forwarded headers cũng do Tomcat/reverse proxy chịu trách nhiệm phù hợp topology.

### 11.4. JVM system properties có thể ảnh hưởng mọi WAR

Nếu dùng:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS -Dspring.profiles.active=production"
~~~

trên Tomcat chạy nhiều webapps, system property có thể ảnh hưởng **mọi Spring application trong cùng JVM** nếu chúng không override nó qua cơ chế config riêng. Các WAR dùng một profile name khác nhau cần chiến lược tách JVM, external config per-webapp, deployment descriptors phù hợp hoặc custom property sources; không dựa vào system property toàn JVM như thể được scope theo Context.

Tương tự, đặt global SPRING_DATASOURCE_PASSWORD cho cả JVM không bảo đảm mỗi WAR dùng credential riêng. Phải xem environment exposure, quyền và chính sách secrets của mỗi ứng dụng.

## 12. JNDI DataSource khi chạy trên Tomcat ngoài

Một ứng dụng Spring Boot executable JAR thường tự tạo DataSource qua spring.datasource.url, username và password. Trong Tomcat standalone, tổ chức có thể yêu cầu **container-managed JNDI DataSource**. Hai mô hình có ranh giới ownership khác nhau.

### 12.1. Context Resource thuộc Tomcat

Ví dụ tại Context descriptor của ứng dụng:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal.example:5432/orders"
              username="svc_orders"
              password="REPLACE_WITH_DEPLOYMENT_SECRET"
              maxTotal="20"
              maxWaitMillis="5000" />
</Context>
~~~

Đoạn này chỉ minh họa; không lưu mật khẩu thật vào mã nguồn hoặc Context descriptor được quản lý công khai. DB driver phải nằm ở classloader mà Tomcat DataSource factory sử dụng, thường qua CATALINA_BASE/lib hoặc CATALINA_HOME/lib trong mô hình Tomcat-managed pool.

### 12.2. Spring Boot lookup một JNDI DataSource

~~~properties
spring.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
~~~

Khi thuộc tính này được sử dụng trong nhánh Spring Boot hỗ trợ, auto-configuration có thể lấy DataSource qua JNDI thay vì tạo pool qua spring.datasource.url. Không đồng thời cấu hình hai chiến lược mà không rõ nhánh nào có ưu tiên.

Tomcat Resource.name là jdbc/OrdersDB (tương đối), còn code/JNDI property thường dùng tên đầy đủ java:comp/env/jdbc/OrdersDB. Đây là các giá trị khác nhau vì namespace local của webapp.

### 12.3. GlobalNamingResources và ResourceLink

Nếu DataSource nằm ở GlobalNamingResources trong server.xml, WAR không tự thấy nó ở java:comp/env. Context phải công bố một local ResourceLink:

~~~xml
<Context>
    <ResourceLink name="jdbc/OrdersDB"
                  global="jdbc/GlobalOrdersDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

Khi JNDI lookup trả NameNotFoundException, ưu tiên kiểm tra Resource/ResourceLink name và Context descriptor thực thay vì đổi JDBC password. Nếu lookup thành công rồi getConnection ném SQLException, điều tra DB/network/pool thay vì JNDI name.

### 12.4. Embedded java -jar và JNDI có thể khác

Một WAR dùng spring.datasource.jndi-name hoạt động trên Tomcat ngoài **không tự động hoạt động** khi chạy java -jar. Embedded Tomcat không mặc định có Resource/ResourceLink như server.xml của production. Cần cấu hình một embedded JNDI resource khi thật sự muốn chạy cùng mô hình hoặc dùng một datasource profile riêng cho development/test.

Không dùng fallback hardcoded DB credentials trong production chỉ để che lỗi JNDI configuration.

### 12.5. API javax.sql khác javax.servlet

Trong Spring Boot 3.5/Tomcat 10.1:

~~~java
import jakarta.servlet.http.HttpServletRequest; // Jakarta EE
import javax.naming.InitialContext;              // JDK Java SE
import javax.sql.DataSource;                     // JDK Java SE
~~~

Không thay javax.naming hoặc javax.sql thành jakarta.* khi migrate từ Tomcat 9 sang Tomcat 10.1.

## 13. Servlet, Filter và Listener registration trong WAR

Một WAR có thể chứa Spring MVC DispatcherServlet, Spring Security filters và custom servlet/filter/listener logic. Với Boot, thay vì cấu hình mọi component bằng web.xml, có thể đăng ký qua beans.

### 13.1. ServletRegistrationBean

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
public class LegacyServletConfiguration {
    @Bean
    ServletRegistrationBean<HttpServlet> statusServlet() {
        HttpServlet servlet = new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setContentType("text/plain");
                response.getWriter().println("legacy-ok");
            }
        };
        return new ServletRegistrationBean<>(servlet, "/legacy/status");
    }
}
~~~

Nếu WAR ở /orders, URL public là /orders/legacy/status. Không map servlet vào /orders/legacy/status bên trong WAR trừ khi thật sự muốn prefix lặp.

### 13.2. FilterRegistrationBean

~~~java
package com.example.orders;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.io.IOException;

@Configuration
public class FiltersConfiguration {
    @Bean
    FilterRegistrationBean<Filter> sampleFilter() {
        Filter filter = new Filter() {
            @Override
            public void doFilter(ServletRequest request,
                                 ServletResponse response,
                                 FilterChain chain)
                    throws IOException, jakarta.servlet.ServletException {
                chain.doFilter(request, response);
            }
        };
        FilterRegistrationBean<Filter> bean =
                new FilterRegistrationBean<>(filter);
        bean.addUrlPatterns("/api/*");
        bean.setOrder(10);
        return bean;
    }
}
~~~

Ví dụ chỉ truyền qua chain, không phải security filter. Spring Security cần chain/configuration riêng, và production cần quan tâm dispatcher types REQUEST/ASYNC/ERROR, Filter ordering, trust of forwarded headers, duplicate registrations.

### 13.3. Không đăng ký hai lần một Filter

Nếu custom Filter vừa dùng @WebFilter vừa là Spring bean qua FilterRegistrationBean, hoặc legacy web.xml vẫn còn cùng mapping, có thể xảy ra double execution. Điều này dễ làm request latency tăng, authentication check chạy hai lần, transaction state lỗi hoặc headers bị ghi trùng.

Khi migrate WAR cũ, kiểm tra:

1. web.xml filter/servlet/listener declarations.
2. @WebFilter/@WebServlet/@WebListener với @ServletComponentScan nếu được bật.
3. @Bean FilterRegistrationBean/ServletRegistrationBean.
4. Spring Security FilterChainProxy và registration do Boot cung cấp.
5. Container-specific Valve/filter ở mức Tomcat.

### 13.4. DispatcherServlet không phải Tomcat Connector

Tomcat Connector xử lý HTTP/TLS/socket threads, sau đó Servlet Container dispatch request tới Filter chain và DispatcherServlet của Spring MVC. SpringBootServletInitializer khởi tạo Spring ApplicationContext và đăng ký các web components; nó không trở thành Connector/Valve của Tomcat.

Những lỗi trước khi request vào servlet (TLS handshake, Connector backlog, host routing) phải được điều tra ở Tomcat/proxy, không suy từ controller logs.

## 14. Static resources, JSP và classpath trong WAR

Spring Boot MVC có thể phục vụ static resources từ các vị trí classpath quen thuộc:

~~~text
src/main/resources/static/
src/main/resources/public/
src/main/resources/resources/
src/main/resources/META-INF/resources/
~~~

Khi build WAR, chúng thường nằm bên trong WEB-INF/classes hoặc classpath resource tương ứng. Nếu static resource thiếu trên Tomcat ngoài nhưng chạy được embedded, xem archive layout, context path, security filters, resource handlers và reverse proxy path rewrites.

### 14.1. JSP đặc biệt với executable JAR

Spring Boot có giới hạn khi dùng JSP cùng executable JAR do cách nested JAR archive hoạt động. Với external servlet container và deployable WAR, JSP có thể được hỗ trợ qua Tomcat Jasper phù hợp, nhưng cần JSP files đặt đúng vị trí, view resolver và dependencies/servlet API versions tương thích.

Không giả định thay đổi packaging thành WAR tự khắc phục mọi JSP 404. Nếu JSP nằm dưới WEB-INF/views, client không truy cập trực tiếp mà phải qua controller/view resolver theo thiết kế.

### 14.2. WEB-INF ngăn truy cập tài nguyên nội bộ từ client

Tomcat ngăn client HTTP tải trực tiếp files dưới WEB-INF và META-INF của webapp theo quy tắc Servlet. JAR trong WEB-INF/lib và classes trong WEB-INF/classes vẫn có thể được container webapp classloader nạp.

Đừng đưa secrets, config nội bộ hoặc server-side templates vào một thư mục static public chỉ để fix 404. Spring resources ở classpath và Tomcat webapp static resources có đường đi khác nhau, cần phân biệt.

### 14.3. Chống classloader leak khi redeploy

Một WAR Boot thường tạo nhiều bean, pools, schedules, threads và thread-local state. Khi Tomcat undeploy/redeploy:

- ApplicationContext cần đóng và gọi lifecycle/destroy callbacks.
- @Scheduled jobs và ExecutorService do app sở hữu phải dừng.
- JDBC/HTTP clients, caches và listeners cần giải phóng.
- Không giữ static reference từ thư viện common classloader tới class/object thuộc webapp classloader cũ.
- Không để custom ThreadLocal state trên Tomcat pooled threads không được cleanup.

Một startup thành công không chứng minh undeploy an toàn. Kiểm thử nhiều vòng deploy/redeploy và theo dõi Tomcat classloader/memory-leak warnings.

## 15. Spring profiles và external configuration khi WAR chạy trong shared JVM

### 15.1. Packaged application.properties không phải nguồn duy nhất

Spring Boot có thứ tự ưu tiên property sources; external environment, system properties, config files, command-line properties (khi có) và profile-specific files có thể thay đổi giá trị. Trong WAR ngoài, không giả định command-line arguments truyền vào Tomcat giống args[] của main().

Sử dụng Spring Boot Actuator/env hoặc startup diagnostics có phân quyền để xác định config provenance khi cần, nhưng không đưa secrets lên HTTP public hoặc logs.

### 15.2. Ví dụ property values phân theo môi trường

~~~properties
# src/main/resources/application.properties
spring.application.name=orders-service
logging.level.com.example.orders=INFO
management.endpoints.web.exposure.include=health,info
~~~

~~~properties
# src/main/resources/application-staging.properties
logging.level.com.example.orders=DEBUG
~~~

Với external Tomcat, bật staging profile qua cơ chế deploy/runtime phù hợp, và xác minh nó chỉ ảnh hưởng WAR đích nếu đó là yêu cầu. Không dùng debug logs dài hạn trong production vì có thể lộ headers, query strings, SQL values hoặc data nội bộ.

### 15.3. CATALINA_BASE khác đường dẫn làm việc

Code phụ thuộc vào System.getProperty("user.dir") hoặc đọc "./config" có thể dùng thư mục làm việc của Tomcat service, không phải thư mục chứa WAR. Nếu app cần external config, chọn absolute paths/mounts hoặc cơ chế Spring Config Data có định danh rõ, tránh phụ thuộc relative working directory.

### 15.4. Nhiều WAR cùng tên configuration properties

Hai WAR trong cùng JVM có thể cùng nhìn thấy system property, env var hoặc Tomcat JNDI global resource, nhưng không có nghĩa chúng nên dùng chung DB credentials. Thiết kế application-specific namespaces và secrets access; với yêu cầu bảo mật nghiêm ngặt, tách mỗi ứng dụng ra instance/JVM riêng giúp giảm blast radius.

### 15.5. Profiles không thay thế Context config

Spring profile có thể chọn DataSource/client endpoints/logging của app. Tomcat Host/Connector/Context configuration vẫn được quản lý ở Tomcat. Đừng đặt cấu hình TLS Connector, maxThreads hoặc JNDI Resource chỉ trong application-staging.properties rồi mong external Tomcat áp dụng như embedded server.

## 16. Spring Security và ranh giới HTTP khi deploy WAR

Spring Security vẫn chạy bên trong servlet/filter chain của webapp nếu được cấu hình, nhưng cần cẩn trọng đường URL thực, cookie/session policy và reverse proxy.

### 16.1. Context path thay đổi các URL

Giả sử endpoints khai báo /api/orders và /login. Nếu WAR ở /orders, URL công cộng có prefix /orders. Security matchers thông thường sử dụng đường dẫn tương ứng trong ứng dụng; không thêm prefix Context path vào matcher một cách máy móc mà không hiểu framework servletPath/path semantics.

### 16.2. Forwarded headers và proxy trust

Nếu TLS được terminate tại load balancer và request vào Tomcat qua HTTP, ứng dụng cần nhận scheme/host/port đã được proxy tin cậy truyền đúng để tạo redirect URLs, secure cookies và HSTS policies.

Các lựa chọn có thể gồm Tomcat RemoteIpValve và Spring forward-headers strategy. **Không tin tùy ý X-Forwarded-For/X-Forwarded-Proto do Internet client gửi**; chỉ cho phép trusted reverse proxy định nghĩa header, đồng thời kiểm tra cấu hình Tomcat và app tránh xử lý hai lần gây redirect loop.

### 16.3. Session IDs và CSRF

Mỗi Tomcat node có session manager riêng nếu không bật replication/external session store. Một WAR chạy tốt trên một node không tự cung cấp cluster session failover. Với cookies JSESSIONID, cần Secure/HttpOnly/SameSite/Path phù hợp và session fixation rotation sau login theo security framework.

SpringBootServletInitializer không thay thế cấu hình authentication, authorization, CSRF protection hay session replication.

### 16.4. Không public Actuator theo mặc định

Spring Boot Actuator endpoints có thể hỗ trợ health/metrics/info; một số endpoints chứa nhiều thông tin runtime nhạy cảm như env, beans, configprops, threaddump. Chỉ expose cần thiết, bảo vệ qua authentication/network policy và scrub secrets.

Một health endpoint báo UP không chứng minh mọi user journeys hoặc JNDI DB dependencies đều sẵn sàng; readiness checks nên được thiết kế theo tài nguyên thực.

## 17. Lỗi classloader khi scope provided sai

Trong Tomcat standalone, mỗi WAR thường có webapp classloader nhìn thấy WEB-INF/classes, WEB-INF/lib và các API/server libraries được container cung cấp. Một lớp Java cùng tên có thể không tương thích khi được nạp bởi classloaders khác nhau; Tomcat còn có các cơ chế delegate/loading đặc biệt cho Java/Jakarta APIs.

### 17.1. Đóng gói embedded Tomcat sai vào WEB-INF/lib

Tình huống:

~~~text
WEB-INF/lib/tomcat-embed-core-....jar
WEB-INF/lib/tomcat-embed-websocket-....jar
WEB-INF/lib/jakarta.servlet-api-....jar
~~~

trong WAR triển khai tới Tomcat standalone, mà build không hề đánh dấu starter-tomcat provided. Có nguy cơ:

- Duplicate implementation classes của Servlet/Tomcat trong webapp.
- LinkageError, ClassCastException hoặc NoSuchMethodError do API/implementation versions không khớp.
- Scanner tìm nhiều ServletContainerInitializer không tương thích.
- Filter/Servlet registration lỗi ở khởi động.
- Cảnh báo JarScanner, duplicate resources hoặc memory leak khi undeploy.

Không phải mọi JAR xuất hiện ở WEB-INF/lib đều chắc chắn gây lỗi, nhưng Tomcat embed implementation ở vị trí này là **red flag** khi external container đã cung cấp engine.

### 17.2. Provided quá rộng làm mất Spring libraries

Nếu một developer đặt:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
    <scope>provided</scope>
</dependency>
~~~

thì WAR có thể không chứa Spring MVC/Boot runtime libraries cần thiết, vì Tomcat standalone không cung cấp chúng. Lỗi có thể là NoClassDefFoundError: org/springframework/... hoặc initializer không bootstrap Spring context.

**Đúng phạm vi:** đánh dấu spring-boot-starter-tomcat provided, giữ starter-web và các ứng dụng libraries ở phạm vi cần thiết.

### 17.3. Trộn javax.servlet và jakarta.servlet

Ví dụ một thư viện cũ chứa Filter implements javax.servlet.Filter, còn Tomcat 10.1 yêu cầu jakarta.servlet.Filter. Dù hai interface có method names tương tự, JVM không xem chúng tương đương. Kết quả có thể là ClassNotFoundException, LinkageError, ClassCastException hoặc lỗi đăng ký filter.

Phương án đúng là nâng/migrate dependency lên phiên bản Jakarta-compatible hoặc giữ nguyên stack legacy trên container tương thích trong thời gian chuyển đổi. Không thêm cả hai servlet APIs vào WEB-INF/lib rồi hy vọng bridge tự động.

### 17.4. Nạp servlet API từ JAR ứng dụng là anti-pattern

Trong WAR deploy trên Tomcat 10.1, Jakarta Servlet implementation do Tomcat cấp. Thư viện của application có thể compile against API phù hợp nhưng không nên đóng gói một bản Servlet API xung đột vào WEB-INF/lib. Maven dependency scope của jakarta.servlet-api trong app riêng thường là provided; với Gradle có thể dùng providedCompile/compileOnly tùy nhu cầu test runtime, nhưng không thay thế hướng dẫn providedRuntime cho embedded Tomcat starter.

### 17.5. Tomcat common classloader và JDBC driver

Nếu JNDI DataSource pool thuộc Tomcat Resource factory, JDBC driver ở WEB-INF/lib đôi khi không nhìn thấy từ factory ở common classloader. Ngược lại, một Spring-managed HikariDataSource được tạo bên trong WAR thường nhìn thấy driver ở WEB-INF/lib.

Đừng tự copy driver vào cả server lib và WAR lib khi không có lý do rõ; duplicated versions có thể tạo memory leak và classloader mismatch. Chọn một chủ thể quản lý connection pool và đặt dependency theo chủ thể đó.

### 17.6. Classpath visibility và application isolation

Hai WAR khác nhau trong một Tomcat JVM có classloader riêng. Một Spring singleton của WAR A không tự được share với WAR B. Tuy nhiên những libraries/JDBC drivers đặt vào Tomcat common lib có thể được toàn process dùng chung. Chỉ đặt vào common lib những thành phần thật sự cần chia sẻ hoặc do container quản lý, giữ application libraries trong WAR để hỗ trợ version isolation.

### 17.7. Đọc root cause

Một lỗi trong Catalina log có thể được wrap:

~~~text
org.apache.catalina.LifecycleException: Failed to start component
  Caused by: java.lang.IllegalStateException: ...
    Caused by: java.lang.NoClassDefFoundError: ...
      Caused by: java.lang.ClassNotFoundException: ...
~~~

Cần lấy root cause đầy đủ và đường class cụ thể. Chỉ nhìn “Failed to start component” không đủ biết do missing initializer, wrong scope, JDK class version hay config source.

## 18. Khi SpringBootServletInitializer không được gọi

Một WAR có thể được Tomcat deploy về mặt archive nhưng không sinh Spring application startup logs và không đăng ký DispatcherServlet.

### 18.1. Các nguyên nhân có thể

- Không có lớp extends SpringBootServletInitializer trong WAR.
- Class initializer không được compile/đóng gói vào WEB-INF/classes.
- Không dùng @SpringBootApplication/source class phù hợp hoặc configure không đưa source nào hợp lệ.
- Legacy web.xml/metadata hoặc Servlet SCI discovery bị vô hiệu hóa theo cách ảnh hưởng tới Spring WebApplicationInitializer.
- Có deployment descriptor/Context scan filtering mà người quản trị không nhận ra.
- ClassNotFoundException hoặc lỗi startup xảy ra trước khi Spring ghi log hoàn chỉnh.
- WAR bị deploy lên container không tương thích phiên bản Jakarta/Servlet API.

### 18.2. Quy trình kiểm tra

~~~sh
jar tf target/orders.war | grep 'OrdersApplication.class'
jar tf target/orders.war | grep 'spring-web-'
~~~

Xác nhận initializer class có trong archive và Spring libraries cần thiết nằm ở WEB-INF/lib. Sau đó đọc startup logs để xem Tomcat có scan/start webapp và có exception root cause không.

### 18.3. Không tự gọi main() trong web.xml listener để sửa

Một workaround nguy hiểm là viết ServletContextListener rồi gọi OrdersApplication.main() ngay trong contextInitialized để “ép chạy”. Điều này có thể tạo một embedded Tomcat mới hoặc context độc lập, phá lý do SpringBootServletInitializer tồn tại. Đúng hướng là sửa Servlet initializer discovery/packaging/SPI và các dependency conflicts.

### 18.4. Framework startup không tương đương website sẵn sàng

Ngay cả khi SpringApplicationContext được tạo, controller có thể chưa được scan, DataSource chưa kết nối được, migrations chưa hoàn tất hoặc security chain block endpoint. Kiểm tra startup logs của Spring và endpoint theo tuyến thực, không chỉ thấy INFO Started OrdersApplication.

## 19. Hai nguồn khởi động tạo ApplicationContext trùng

Trong quá trình migrate ứng dụng Spring MVC cũ, dễ giữ:

~~~xml
<listener>
    <listener-class>
        org.springframework.web.context.ContextLoaderListener
    </listener-class>
</listener>
~~~

cùng với một class AbstractAnnotationConfigDispatcherServletInitializer hoặc WebApplicationInitializer legacy, rồi thêm SpringBootServletInitializer mới. Lúc đó ứng dụng có thể tạo nhiều root/child contexts ngoài ý muốn, bean singleton được tạo lặp, scheduler chạy hai lần, security filter mappings trùng hoặc bean name conflicts.

### 19.1. Kiểm kê web.xml và initializers trước khi migration

| Thành phần legacy | Câu hỏi cần trả lời |
|---|---|
| ContextLoaderListener | Spring root context đã được Boot initializer thay thế chưa? |
| DispatcherServlet khai báo thủ công | Boot có đang tự đăng ký DispatcherServlet thứ hai không? |
| WebApplicationInitializer subclass | Có bị Servlet SCI auto-discover song song không? |
| @ServletComponentScan | Có làm trùng Filter/ServletRegistrationBean không? |
| Security filter trong web.xml | Có trùng DelegatingFilterProxyRegistrationBean không? |
| Custom Thread Scheduler | Có start hai lần theo hai contexts không? |
| Spring XML @ImportResource | Đã import đúng XML nhưng không lặp Context cũ chưa? |

### 19.2. Nếu thật sự cần hierarchy

Một số ứng dụng legacy có parent ApplicationContext chứa infrastructure và child servlet context chứa web-specific beans. Việc chuyển thẳng sang một Boot context có thể làm bean visibility/lifecycle khác trước. Spring Boot hỗ trợ SpringApplicationBuilder cho context hierarchy theo các điều kiện nhất định; cần thiết kế thay vì chỉ tạo nhiều initializer để “giữ giống cũ”.

Không đặt ServletContextAware components trong một parent context không có servlet context rồi kỳ vọng chúng hoạt động như child web context.

### 19.3. Dấu hiệu context được khởi tạo hai lần

Một số biểu hiện:

- Hai lần startup logs cho cùng app trong một deploy.
- Một scheduled task chạy hai lần trên một node.
- Duplicate registered servlet name hoặc mapping.
- Multiple DataSources/pools với connection count gấp đôi.
- Spring BeanDefinitionOverrideException hoặc filter registration conflict.

Khi thấy hiện tượng, kiểm tra cả web.xml và các initializers trên classpath, không chỉ bật allow-bean-definition-overriding để che lỗi.

## 20. JAR, WAR, WebFlux và trường hợp không áp dụng được

Spring Boot tài liệu hóa traditional WAR deployment cho ứng dụng Servlet. Spring WebFlux thuần không dựa vào Servlet API bắt buộc và thường dùng embedded Reactor Netty; Spring Boot ghi rõ không hỗ trợ kiểu traditional WAR deployment cho WebFlux applications theo hướng dẫn này.

### 20.1. MVC WAR

~~~text
spring-boot-starter-web
    -> Spring MVC / DispatcherServlet
    -> Embedded Tomcat (provided khi external WAR)
    -> Tomcat 10.1 outside
~~~

### 20.2. WebFlux executable JAR

~~~text
spring-boot-starter-webflux
    -> Reactive WebFlux stack
    -> Reactor Netty embedded (thông dụng)
~~~

Không thêm SpringBootServletInitializer và đánh dấu reactor-netty provided rồi xem như đã chuyển WebFlux sang WAR trên Tomcat ngoài. Trước khi migrate, xác định ứng dụng đang là Servlet MVC, reactive WebFlux hay một dự án chứa cả hai starters. Application type và auto-configuration sẽ khác.

### 20.3. Multi-module projects

Với multi-module Maven/Gradle, không đặt packaging war cho mọi module. Module chứa OrdersApplication, controllers và web resources thường là module WAR; các module domain/service libraries dùng jar để WAR phụ thuộc.

Nếu module web chỉ khai báo provided starter-tomcat nhưng một library module lại kéo tomcat-embed-core bằng implementation, dependency mediation/transitive resolution có thể làm archive vẫn chứa dependency ngoài ý muốn. Kiểm tra **dependency graph của module WAR cuối cùng**, không chỉ module web pom.xml.

### 20.4. Một WAR có thể chứa một Tomcat JAR nhưng vẫn sai cách?

Một số dependency hợp lệ có artifact tên gần giống Tomcat APIs (như tomcat-embed-websocket trong lib-provided). Điều quyết định là classpath và versions, không đơn thuần là grep tên TOMCAT. Trong WAR Boot executable, các thư viện phục vụ embedded run có thể nằm ở lib-provided, còn external Tomcat không nạp chúng như application libs.

## 21. Troubleshooting nhanh theo triệu chứng

| Triệu chứng | Nguyên nhân ưu tiên | Kiểm tra/hướng xử lý |
|---|---|---|
| java -jar WAR chạy, deploy Tomcat ngoài không start | Thiếu SpringBootServletInitializer hoặc Servlet SCI incompatible | Xem class initializer, WAR layout, Catalina root cause |
| Deploy hoàn tất nhưng mọi route 404 | Context path sai, controller scan thiếu, DispatcherServlet chưa khởi tạo | Kiểm tra URL gồm Context path, route, startup logs |
| Tomcat trả 404 ở / nhưng /orders/api/health chạy | WAR deploy dưới /orders, không phải root | Dùng context path đúng hoặc ROOT.war |
| BindException: address already in use khi java -jar | Cổng embedded Tomcat đã có process khác | Phân biệt java -jar với WAR deploy ngoài |
| server.port=9090 nhưng WAR vẫn ở 8080 | External Connector sở hữu port | Chỉnh Tomcat server.xml/Service config đúng quy trình |
| NoClassDefFoundError: Spring class | Đã provided nhầm starter-web/Spring libs | Kiểm WEB-INF/lib và Maven/Gradle scopes |
| ClassCastException Servlet Filter/Listener | Trộn javax.servlet và jakarta.servlet, API mismatch | Chọn Jakarta-compatible library/Tomcat |
| NoSuchMethodError trong Spring | Dependency versions không đồng bộ hoặc classloader conflict | Dependency tree, BOM, webapp/common lib |
| IllegalStateException liên quan initializer | Duplicated SCI/web.xml/startup config | Audit all initializers, servlet mappings |
| ERROR: UnsupportedClassVersionError | Tomcat JVM thấp hơn bytecode build | So JVM service, toolchain target, class major |
| Tomcat embed JAR xuất hiện WEB-INF/lib | Container scope không provided | Sửa provided/providedRuntime, rebuild/review WAR |
| Integration test thiếu embedded server | Dùng compileOnly sai cho Tomcat | Chuyển providedRuntime phù hợp Gradle |
| java -jar WAR lỗi thiếu Tomcat | Plain WAR hoặc thiếu lib-provided/loader | Build executable WAR qua Boot plugin |
| WAR đọc sai Spring profile | System property/env cấp JVM, config precedence | Xác minh active profile per app |
| App chạy nhưng JNDI NameNotFound | Sai local name, ResourceLink hoặc Context descriptor | Kiểm java:comp/env và Tomcat config |
| DB getConnection lỗi sau JNDI lookup | Pool/driver/network/credential | Đọc nested SQLException, pool metrics |
| Security redirect loop sau reverse proxy | HTTPS scheme/forwarded headers sai | RemoteIpValve/proxy trust và cookie flags |
| Actuator health không truy cập được | Context path/management/security config | Kiểm URI /orders/actuator/health và RBAC |
| Session mất khi chuyển node | Sessions local, không sticky/replicate | Thiết kế sticky/external store/session replication |
| Nhiều jobs chạy đồng thời sau scale | @Scheduled trên mỗi ApplicationContext | Idempotency/leader coordination |
| Redeploy làm memory/thread count tăng | App executor/classloader leak | Lifecycle shutdown, Tomcat warnings và JFR |
| Boot 4 WAR fail trên Tomcat 10.1 | Servlet 6.1 baseline > Tomcat 10.1 Servlet 6.0 | Giữ Boot 3.x phù hợp hoặc nâng Tomcat 11 |
| WAR lớn bất thường | Duplicate deps/Boot executable layout | Phân biệt WEB-INF/lib và lib-provided |

Không sửa cả Tomcat config, dependency scope và application code cùng lúc. Bắt đầu từ root cause/classpath hoặc HTTP routing và thay đổi nhỏ có thể rollback.

## 22. Ba case study để hiểu sai phạm vi provided

### 22.1. Case A: WAR được build nhưng không còn Spring MVC classes

**Bối cảnh:** Một team chuyển JAR sang WAR và đánh dấu spring-boot-starter-web provided vì nghĩ Tomcat tự cung cấp toàn bộ “web”.

**Triệu chứng:** Archive tạo thành công, nhưng external Tomcat startup báo ClassNotFoundException/NoClassDefFoundError liên quan Spring Framework hoặc DispatcherServlet; đôi lúc chỉ thấy 404 nếu app chưa bootstrap.

**Phân tích:** Tomcat cung cấp Servlet engine, không phải Spring MVC/Spring Boot runtime. starter-web chứa nhiều dependency application-level bắt buộc. Cần kiểm tra WEB-INF/lib và effective dependency scope.

**Cách xử lý:** giữ starter-web ở compile/implementation; chỉ đặt embedded container starter-tomcat thành provided/providedRuntime. Rebuild và test WAR thật trên Tomcat 10.1.

### 22.2. Case B: WAR có Tomcat embed jars trong WEB-INF/lib

**Bối cảnh:** Project đổi packaging thành war nhưng quên điều chỉnh starter-tomcat scope.

**Triệu chứng:** WAR deploy chậm, lỗi duplicate Servlet API, LinkageError hoặc NoSuchMethodError khi lifecycle khởi động. Một số môi trường vẫn chạy nhưng có classloader isolation khác nhau nên không ổn định.

**Phân tích:** Container bên ngoài đang cung cấp Tomcat. Embedded Tomcat libraries của Spring Boot app là dependency dành cho **chế độ tự chạy**, không nên cạnh tranh trên webapp classpath.

**Cách xử lý:** đặt scope provided; dùng Spring Boot repackaging để đưa những dependency ấy sang WEB-INF/lib-provided khi cần executable WAR. Kiểm tra archive sau build chứ không chỉ pom.xml.

### 22.3. Case C: Gradle build pass nhưng SpringBootTest không có web server

**Bối cảnh:** Dùng compileOnly("org.springframework.boot:spring-boot-starter-tomcat") thay vì providedRuntime trong WAR.

**Triệu chứng:** Lúc build production WAR không chứa embedded Tomcat — đúng ý một phần; nhưng test runtime cần embedded server lại thiếu implementation hoặc auto-configuration không có ServletWebServerFactory.

**Phân tích:** Gradle compileOnly chỉ có trên compile classpath, không hiện diện như providedRuntime trong test/runtime classpaths.

**Cách xử lý:** dùng War plugin với providedRuntime("org.springframework.boot:spring-boot-starter-tomcat"), xác minh test và bootWar. Không “fix” bằng cách chuyển toàn bộ starter-tomcat về implementation rồi đưa implementation vào WEB-INF/lib.

## 23. Runbook debug WAR startup trên Tomcat ngoài

Nếu một WAR Boot không khởi động, đi theo trình tự thay vì thêm config bừa:

### Bước 1. Xác định instance và URL đích

Ghi nhận CATALINA_BASE, Tomcat version, Host/appBase, Connector ports, WAR/context descriptor và path được tạo. Xem request đã tới đúng node và đúng Context chưa.

### Bước 2. Xác nhận JVM/Servlet versions

Đọc JVM version của process Tomcat thực, không lấy Java của terminal đang dùng Maven. Đối chiếu Boot branch và Servlet baseline: Boot 3.5 tương thích Tomcat 10.1, Boot 4 cần Servlet 6.1+.

### Bước 3. Đọc deployment root cause

Tìm Catalia logs (tên file tùy platform), exception cause chain và thời điểm Context start. Không lấy dòng HTTP 404 sau startup làm toàn bộ nguyên nhân.

### Bước 4. Kiểm tra archive

~~~sh
jar tf target/orders.war | grep -E 'WEB-INF/classes|WEB-INF/lib|lib-provided'
~~~

Xác minh initializer, Spring runtime libs, embedded Tomcat location và manifest. Trên PowerShell thay grep bằng Select-String.

### Bước 5. Kiểm tra Maven/Gradle dependency graph

~~~sh
./mvnw dependency:tree -Dincludes=org.apache.tomcat.embed
./mvnw dependency:tree -Dincludes=org.springframework
~~~

hoặc:

~~~sh
./gradlew dependencyInsight --dependency tomcat-embed-core --configuration runtimeClasspath
~~~

Xem có overridden BOM, direct dependency scope và transitive exclusions không.

### Bước 6. Kiểm tra application initializer

Tìm class extends SpringBootServletInitializer, source class trong configure, main() và các legacy WebApplicationInitializer/web.xml còn tồn tại. Không tạo workaround tự gọi main() từ ServletContextListener.

### Bước 7. Kiểm tra component scanning và mappings

Nếu application startup thành công nhưng 404, kiểm tra @SpringBootApplication package, @RestController scanning, context path, DispatcherServlet mapping, security chain và reverse proxy routing.

### Bước 8. Kiểm tra config và tài nguyên phụ thuộc

Đọc active profiles và property sources có phân quyền, kiểm tra JNDI Resource/ResourceLink, database connectivity, credentials, Tomcat common lib JDBC drivers và các migration startup tasks. Không dump toàn bộ environment chứa secrets.

### Bước 9. So sánh embedded và external runtime

Nếu java -jar chạy được nhưng Tomcat WAR fail, ưu tiên khác biệt:

~~~text
JVM version
Servlet/Tomcat version
Classpath: WEB-INF/lib vs lib-provided
SpringBootServletInitializer vs main()
Tomcat Context descriptor / JNDI
External Spring config / profiles
Cookie/Context path/TLS/reverse proxy
~~~

Nếu cả hai fail, có thể là ứng dụng/DB/config chung. Nếu chỉ WAR fail, đừng sửa toàn bộ service layer trước khi kiểm tra initializer/runtime boundary.

### Bước 10. Rebuild và verify trên môi trường giống production

Chạy CI build từ clean workspace, deploy đúng artifact lên Tomcat 10.1 staging, kiểm tra logs + endpoints + database + security, sau đó thực hiện redeploy/shutdown/restart test. Ghi lại artifact digest, versions và changed scopes.

### Bước 11. Rollout nhỏ và quan sát

Nếu nhiều Tomcat instances, thực hiện canary/rolling deployment với session/traffic drain phù hợp, quan sát 5xx/p99/threads/pool/GC. Nếu phiên bản WAR thay đổi serialized session attrs, kiểm thử compatibility giữa old/new WAR khi cùng tồn tại.

### Bước 12. Đóng incident bằng root cause cụ thể

Ghi vấn đề vào một nhóm: unsupported version, missing initializer, wrong dependency scope, classloader conflict, Context routing, duplicate registration, external config/JNDI, hoặc downstream failure. Có một test phòng ngừa thay vì chỉ ghi “restart Tomcat đã hết lỗi”.

## 24. Kiểm thử end-to-end trong CI/CD

Một pipeline mạnh cần chứng minh ít nhất bốn điều: build artifact đúng, classpath đúng, application bootstrap được từ external container, và các endpoints/dependencies hoạt động.

### 24.1. Matrix kiểm thử gợi ý

| Bài test | Cách kiểm tra | Lỗi phòng ngừa |
|---|---|---|
| Compile Java | Maven/Gradle clean build | Sai source/API/JDK |
| Dependency resolution | dependency tree/lockfile | Scope conflict, vulnerable dependency |
| Archive layout | jar tf và assert các vị trí | Embedded Tomcat nằm trong WEB-INF/lib |
| Initializer presence | Class nằm trong WEB-INF/classes | Thiếu SpringBootServletInitializer |
| Embedded smoke | java -jar executable WAR nếu cần | Lib-provided/launcher thiếu |
| External Tomcat smoke | Deploy WAR trên Tomcat đúng version | SPI/classloading/Servlet incompatibility |
| HTTP route | GET /orders/api/health | Context path hoặc controller scan sai |
| Auth/filter | Login/logout, 401/403/CSRF | Duplicate filters, session mapping |
| JNDI/DataSource | Lookup + connection test | JNDI config/driver scope sai |
| TLS/proxy | HTTPS request + redirect/cookie behavior | Forwarded headers/proxy trust |
| Rolling deploy | Hai WAR versions và switch nodes | Session/serialization incompatibility |
| Redeploy repeatedly | Unload/reload Context nhiều lần | Classloader/thread/pool leak |

### 24.2. Test Tomcat external có thể dùng container hóa

Trong môi trường CI, có thể dùng một image Tomcat 10.1 có nguồn rõ ràng, pin digest và đúng JDK để triển khai WAR, rồi chạy HTTP tests. Nhưng **không cần** biến application runtime production thành Docker nếu tổ chức chạy Tomcat service bằng VM; container ở CI chỉ là một cách tái tạo môi trường.

Chú ý image Tomcat chính thức có thể đặt default webapps khác với installation tại VM; đảm bảo WAR được copy vào đúng appBase, không mặc định ROOT app đã có sẵn.

### 24.3. Kiểm tra version theo artifact

WAR có thể được build với Java toolchain khác so với Tomcat JDK. Lưu build metadata (Git commit, Spring Boot BOM version, JDK target, checksum) và hiển thị service.version trong monitoring/health info có phân quyền. Đừng nạp artifact có cùng tên orders.war nhưng nội dung khác mà không có provenance.

### 24.4. Smoke test cần cả happy path và failure path

Ví dụ healthy response chưa đủ. Nên thử:

1. GET valid route → 200.
2. GET unknown route → 404 đúng contract.
3. Protected endpoint không auth → 401/redirect theo security policy.
4. Access qua proxy HTTPS → secure cookie và redirect URL đúng.
5. Database unavailable → health/readiness không báo sai và log không tiết lộ secrets.
6. Shutdown/redeploy → pool/threads cleanup, app không tạo context duplicate.

Không dùng load tests stress/DB failure trực tiếp trên production nếu chưa có cửa sổ/rollback.

## 25. Cách quyết định giữa executable JAR và deployable WAR

Cả hai đều hợp lệ, nhưng có những đặc điểm vận hành khác nhau:

| Tiêu chí | Executable Spring Boot JAR | WAR trên Tomcat standalone |
|---|---|---|
 Ownership servlet container | Mỗi application tự mang embedded Tomcat | Tomcat instance/team hạ tầng quản lý |
 Unit triển khai | Process/JAR riêng | Webapp Context trong Tomcat JVM |
 Servlet API baseline | Theo dependency BOM/embedded container | Phải khớp external Tomcat runtime |
 HTTP Connector/TLS | Cấu hình Boot/embedded hoặc proxy | Tomcat server.xml/Service/Host và proxy |
 Classloader | App loader/embedded layout | Tomcat common + per-WAR webapp loader |
 Memory blast radius | Một JVM thường một app | Nhiều WAR có thể chia sẻ JVM/GC |
 Port ownership | App process | Tomcat Service/Connector |
 Dependency starter-tomcat | Runtime dependency bình thường | Provided/providedRuntime |
 Bootstrap | main() | SpringBootServletInitializer |
 Deploy/rollback | Thay process/image | Thay WAR Context, cần quản lý state/reload |
 Session sharing | Cần giải pháp riêng khi scale | Cũng cần sticky/replication/external store |
 Logging/monitoring | Theo Boot/JVM/process | Cùng JVM và webapp-level/container instrumentation |
 Ops isolation | Dễ tách app theo process | Có thể chung JVM và common libs |

### 25.1. Khi WAR hợp lý

- Tổ chức có Tomcat standalone được quản lý, chính sách security/TLS/JNDI/logging tập trung.
- Nhiều legacy WARs cần cùng workflow triển khai và monitoring.
- Framework và Servlet versions tương thích container hiện tại.
- Team đã tính đến classloader isolation và tác động khi nhiều WAR cùng JVM.

### 25.2. Khi JAR/independent process hợp lý

- Muốn từng service sở hữu runtime/version và scale/restart độc lập.
- Không muốn share Tomcat JVM/common library/GC blast radius.
- Ứng dụng cần container features/Servlet version mới hơn external Tomcat hiện tại.
- Service chạy reactive WebFlux trên Reactor Netty và phù hợp executable deployment.

Không ép WAR chỉ vì tổ chức có Tomcat, cũng không mặc định JAR luôn tốt hơn. Chọn theo version compatibility, vận hành, isolation, security và lifecycle.

## 26. Các anti-pattern cần tránh

### 26.1. Chỉ đổi phần mở rộng .jar thành .war

Đổi tên file không tạo WEB-INF/classes, WEB-INF/lib, Servlet initializer hoặc correct manifest. Phải dùng Maven packaging war hoặc Gradle war plugin, sau đó xác minh archive.

### 26.2. Chỉ đổi packaging mà không thêm SpringBootServletInitializer

WAR chứa Spring Boot classes nhưng Tomcat bên ngoài không gọi main(). Thiếu initializer có thể không khởi tạo DispatcherServlet/ApplicationContext. Cần lớp extends SpringBootServletInitializer hoặc integration tương đương được framework hỗ trợ.

### 26.3. Đặt toàn bộ Spring dependencies là provided

Tomcat không đi kèm Spring Boot/Spring MVC. Những libraries ứng dụng cần vẫn ở WEB-INF/lib; chỉ những thành phần được container cấp thật mới mang provided scope.

### 26.4. Copy Tomcat embed JAR vào CATALINA_BASE/lib để fix ClassNotFound

Nếu WAR gặp lỗi do thiếu starter-web hoặc initializer, thêm tomcat-embed-core vào common lib có thể tạo xung đột version với Tomcat standalone. Đặt đúng dependency scope và debug root cause thay vì chép JAR ngẫu nhiên.

### 26.5. Thêm cả javax.servlet-api và jakarta.servlet-api

Không có cơ chế bridge tự động chỉ nhờ đặt hai API JAR cạnh nhau. Với Spring Boot 3.x, dùng Jakarta-compatible dependencies và Tomcat 10.1; giữ legacy javax.servlet stack trên container phù hợp hoặc thực hiện migration có kiểm soát.

### 26.6. Cho rằng provided đồng nghĩa artifact mất khỏi WAR

Với executable WAR do Boot plugin tạo, provided dependencies có thể tồn tại ở WEB-INF/lib-provided. Đây không phải WEB-INF/lib mà Tomcat standalone dùng làm webapp classpath. Phải hiểu archive layout và chạy thử cả hai modes khi cần.

### 26.7. Đặt server.port trong application.properties để sửa port của external Tomcat

External Tomcat Connector mới sở hữu port. Nếu không có quyền chỉnh Tomcat, không tìm cách ép WAR mở thêm một Connector riêng; trao đổi với team vận hành và định tuyến ở reverse proxy theo quy trình.

### 26.8. Tự gọi main() trong ServletContextListener

Nó có thể tạo một SpringApplication ngoài lifecycle dự kiến, thêm embedded server hoặc duplicate context. SpringBootServletInitializer được thiết kế để tích hợp startup qua Servlet SCI; sửa SPI/packaging thay vì workaround.

### 26.9. Build bằng Java 21 nhưng deploy vào JVM 17

Phải pin toolchain target và xác nhận runtime process. Java minor/update versions cũng cần đối chiếu với dependencies; không dựa duy nhất vào JAVA_HOME của terminal khi Tomcat chạy như systemd/Windows service.

### 26.10. Boot 4 WAR + Tomcat 10.1 vì “cùng jakarta”

Jakarta namespace giống nhau không đồng nghĩa Servlet baseline giống nhau. Boot 4.x yêu cầu Servlet 6.1+ và Spring Framework 7, Tomcat 10.1 cung cấp Servlet 6.0. Trong Boot 4, tên Tomcat runtime starter trong tài liệu hiện hành cũng thay đổi so với Boot 3.5; không copy nguyên dependency snippet Boot 4 vào bài học Boot 3.5 hoặc ngược lại.

### 26.11. Dùng Docker image hay VM classpath khác CI

Một WAR chạy trên Tomcat image staging nhưng fail VM production có thể do Tomcat minor version, JDK, common lib, external Context descriptor, JNDI hoặc configuration drift. Đừng chỉ so Git commit mà bỏ qua server runtime.

### 26.12. Expose env, bean mappings và classpath qua public diagnostic endpoints

Actuator/manager diagnostics rất hữu ích nhưng có thể lộ credentials, topology, resource names. Chỉ dùng internal management path với RBAC/TLS/ACL và retention; không xuất application.properties đã resolve đầy đủ ra public logs.

## 27. Bài thực hành có định hướng

### 27.1. Tạo deployable WAR

1. Tạo project Spring Boot 3.5 với spring-boot-starter-web.
2. Tạo OrdersApplication extends SpringBootServletInitializer và @SpringBootApplication.
3. Override configure(builder) trả builder.sources(OrdersApplication.class).
4. Đặt Maven packaging war và starter-tomcat scope provided hoặc Gradle war/providedRuntime.
5. Tạo một @RestController GET /api/health.
6. Build WAR từ clean workspace.
7. Kiểm tra WEB-INF/classes, WEB-INF/lib, WEB-INF/lib-provided.
8. Deploy lên Tomcat 10.1 local/staging.
9. Gọi /orders/api/health theo context path được tạo.
10. Xem startup/undeploy logs, thực hiện redeploy một lần.

### 27.2. Thử lỗi provided sai có chủ đích trên staging

Trong một **nhánh test** riêng, bỏ scope provided khỏi starter-tomcat, rebuild, so khác biệt archive và kết quả deploy trên Tomcat ngoài. Chụp lỗi root cause nếu có, rồi khôi phục đúng scope. Không làm thử trên production.

Kỳ vọng: WAR layout với embedded libs chuyển từ lib-provided sang lib hoặc có cấu trúc không đúng mong muốn. Lỗi runtime cụ thể phụ thuộc classloader/version nên không cố định một exception class.

### 27.3. Thử compileOnly sai ở Gradle

Đổi providedRuntime thành compileOnly trong project test có embedded SpringBootTest. Xem test runtime classpath và kết quả. Sau đó khôi phục providedRuntime, chạy lại tests và bootWar. Bài học là phạm vi compile vs test runtime khác nhau.

### 27.4. Thử Context path

Deploy cùng WAR theo tên orders.war rồi kiểm tra /orders/api/health. Sau đó deploy bản test theo tên ROOT.war ở Tomcat instance staging riêng và kiểm tra /api/health. Xác nhận controller route không phải đổi khi Tomcat quyết định context path.

### 27.5. Thử JNDI theo hai runtime

Tạo JNDI Resource jdbc/OrdersDB chỉ ở Tomcat standalone staging, sử dụng spring.datasource.jndi-name. Kiểm tra external WAR lookup thành công. Chạy java -jar với cùng config mà không có embedded JNDI Resource và quan sát khác biệt. Sau đó cấu hình datasource profile cho embedded test hoặc bổ sung JNDI đúng cách trong embedded runtime.

Không dùng production DB credentials hoặc thay database connection permissions khi chưa có phê duyệt.

### 27.6. Thử rolling deployment

Chạy hai Tomcat instances với WAR cùng contract, version khác nhau trong một mô hình load balancer test. Xác minh context paths, health routes, login/session flows, serialization compatibility và cleanup khi drain một node. WAR bootstrap hoạt động không tự giải quyết session HA; bài test sẽ giúp thấy ranh giới này.

## 28. Checklist trước khi phát hành WAR Spring Boot

1. Chọn đúng Spring Boot branch hỗ trợ Servlet version của external Tomcat.
2. Nếu Tomcat 10.1, xác nhận Spring Boot 3.x phù hợp, không deploy Boot 4 yêu cầu Servlet 6.1+.
3. JVM Tomcat đang chạy có phiên bản Java đáp ứng bytecode target và dependency requirements.
4. Spring Boot MVC application có class extends SpringBootServletInitializer.
5. configure(SpringApplicationBuilder) chỉ định application source, không gọi run/main tùy tiện.
6. Có main() nếu artifact còn cần chạy executable qua java -jar.
7. Custom SpringApplicationBuilder settings được chia sẻ cho cả main và configure khi cần.
8. Maven packaging=war hoặc Gradle war plugin được bật.
9. spring-boot-starter-web giữ scope ứng dụng, không bị provided nhầm.
10. Maven spring-boot-starter-tomcat dùng scope provided.
11. Gradle spring-boot-starter-tomcat dùng providedRuntime, không thay compileOnly bừa.
12. Đã kiểm dependency tree/effective POM hoặc Gradle runtimeClasspath.
13. spring-boot-maven-plugin/repackage hoặc Gradle bootWar có version/config tương thích.
14. WEB-INF/classes có initializer, controllers và resources cần thiết.
15. WEB-INF/lib có Spring Boot/Spring MVC và application runtime libraries.
16. Embedded Tomcat dependencies nằm ở WEB-INF/lib-provided nếu dùng executable WAR, không sai ở WEB-INF/lib.
17. Không package javax.servlet-api legacy hoặc Tomcat implementation xung đột vào WAR.
18. Đã build từ clean workspace, CI pin artifact checksum/digest và branch/version.
19. WAR thật đã deploy lên Tomcat standalone phiên bản/JDK giống môi trường đích.
20. Context path/Host/port/Connector được xác định bởi Tomcat deployment config.
21. Không dựa vào server.port/server.tomcat.* để điều khiển external Tomcat.
22. Spring profiles và external configs được scope đúng khi có nhiều WAR chung JVM.
23. Secrets, JNDI và JDBC drivers được cấu hình đúng ở container/app layer.
24. Không có hai nguồn startup/duplicate DispatcherServlet/Filter/Listener không chủ đích.
25. Filters/Servlet mappings và Spring Security chain đã được kiểm tra.
26. URL qua reverse proxy/TLS, secure cookie flags và forwarded headers đúng trust boundary.
27. Static resources, JSP (nếu có) và WEB-INF access behavior đúng.
28. Actuator và Manager management endpoints chỉ mở theo quyền cần thiết.
29. Có smoke tests HTTP 200, 404, 401/403 và DB/JNDI readiness.
30. Có test external WAR startup, shutdown, redeploy và classloader/thread leak.
31. Có session failover/migration test nếu chạy nhiều nodes.
32. Scheduled jobs và caches không giả định Spring singleton xuyên nhiều JVM.
33. Rollout/canary có health/drain và rollback artifact cũ đã được thử.
34. Tomcat logs, Spring startup logs, metrics/trace IDs đủ để phân biệt lỗi container vs app.
35. Có kế hoạch nâng Spring Boot/Tomcat cùng nhau khi Servlet baseline thay đổi.

## 29. Câu hỏi tự ôn tập

**Câu 1.** Vì sao một Spring Boot application có main() nhưng vẫn cần SpringBootServletInitializer khi đóng gói deployable WAR?

**Gợi ý:** External Servlet container không gọi main() của WAR. Nó khám phá WebApplicationInitializer theo Servlet SPI để bootstrap Spring context.

**Câu 2.** Tomcat standalone có tự cung cấp Spring MVC hay không?

**Gợi ý:** Không. Tomcat cung cấp Servlet engine/Jakarta APIs, ứng dụng phải mang Spring MVC/Boot libraries trong WAR runtime classpath.

**Câu 3.** Sự khác biệt giữa WEB-INF/lib và WEB-INF/lib-provided là gì?

**Gợi ý:** WEB-INF/lib có trên webapp runtime classpath của external container; WEB-INF/lib-provided phục vụ executable WAR launcher cho những dependency container ngoài cấp khi deploy.

**Câu 4.** Tại sao Gradle nên dùng providedRuntime thay vì compileOnly cho starter-tomcat?

**Gợi ý:** providedRuntime bảo đảm dependency có mặt ở runtime/test runtime classpaths nhưng không đóng vào standard WAR lib, còn compileOnly không có ở test runtime mặc định.

**Câu 5.** Một WAR Boot 3.5 chạy tốt với java -jar nhưng Tomcat standalone báo 404. Ba nơi đầu tiên cần xem?

**Gợi ý:** WAR initializer/WEB-INF/classes, Tomcat Context path/Host routing, Spring DispatcherServlet/controller scanning và Catalina root cause.

**Câu 6.** Đổi server.port=9090 có buộc Tomcat standalone đổi port không?

**Gợi ý:** Không. Cổng external Tomcat do Connector/Service ở Tomcat và hạ tầng proxy quản lý.

**Câu 7.** Có thể deploy Spring Boot 4.x lên Tomcat 10.1 chỉ vì cả hai dùng jakarta.servlet không?

**Gợi ý:** Không; Servlet baseline khác nhau (Boot 4 yêu cầu 6.1+, Tomcat 10.1 cung cấp 6.0).

**Câu 8.** Vì sao JNDI DataSource có thể chạy trên Tomcat ngoài nhưng thất bại khi java -jar?

**Gợi ý:** Resource/ResourceLink chỉ được khai báo trong external Tomcat Context, embedded runtime chưa có cùng JNDI binding.

**Câu 9.** Bật SpringBootServletInitializer có làm sessions được replicate giữa nhiều Tomcat nodes không?

**Gợi ý:** Không. WAR bootstrap và session clustering là hai bài toán độc lập.

**Câu 10.** Cách phân biệt duplicate Servlet initialization với duplicate scheduled tasks?

**Gợi ý:** Audit web.xml, WebApplicationInitializer, DispatcherServlet/Filter registration và số ApplicationContexts thực; với nhiều nodes, một @Scheduled bean per node cũng có thể chạy mỗi nơi một lần dù không có duplicate context.

## 30. Kết luận

Để đưa một Spring Boot MVC application từ executable JAR sang deployable WAR trên Apache Tomcat, cần nhớ **hai điểm nối**: SpringBootServletInitializer kết nối application bootstrap với Servlet container bên ngoài, còn provided/providedRuntime kết nối dependency graph với trách nhiệm mà Tomcat thật sẽ cung cấp lúc runtime.

Không nên học hai cơ chế này như những câu lệnh cấu hình độc lập. Chúng kéo theo thay đổi ở classloading, archive layout, startup path, Context routing, Server Connector/TLS/JNDI ownership, logging, sessions và lifecycle khi redeploy. Một WAR có thể chạy bằng java -jar nhờ WEB-INF/lib-provided nhưng vẫn thất bại khi triển khai trên Tomcat ngoài nếu initializer hoặc Servlet baseline không phù hợp.

Đối với hệ thống trong bài học, tổ hợp minh họa là **Spring Boot 3.5 + Tomcat 10.1 + Java 17/21 + Servlet 6.0**. Khi Spring Boot nâng baseline lên Servlet 6.1 ở nhánh 4.x, cần nâng Tomcat tương ứng thay vì chỉ thay version ở pom.xml/build.gradle.

Quy trình đúng là: xác nhận support matrix → tạo initializer → build WAR với correct scopes → inspect archive → deploy trên đúng Tomcat → kiểm thử endpoints/JNDI/security → kiểm tra shutdown/redeploy → canary/rollback. Chỉ sau những bước đó mới nên đánh dấu một WAR là sẵn sàng cho production.

## 31. Tài liệu tham khảo chính thức

- Spring Boot 3.5 — Traditional Deployment: https://docs.spring.io/spring-boot/3.5/how-to/deployment/traditional-deployment.html
- Spring Boot 3.5 — System Requirements: https://docs.spring.io/spring-boot/3.5/system-requirements.html
- Spring Boot 4.0 — System Requirements: https://docs.spring.io/spring-boot/4.0/system-requirements.html
- Spring Boot — Current System Requirements: https://docs.spring.io/spring-boot/system-requirements.html
- Spring Boot 3.5 Maven Plugin — Packaging Executable Archives: https://docs.spring.io/spring-boot/3.5/maven-plugin/packaging.html
- Spring Boot — Executable WAR layout: https://docs.spring.io/spring-boot/specification/executable-jar/nested-jars.html
- Spring Boot 3.5 — Build Guide and Executable WAR: https://docs.spring.io/spring-boot/3.5/how-to/build.html
- Spring Boot — Maven Plugin Reference: https://docs.spring.io/spring-boot/3.5/maven-plugin/
- Spring Boot — Gradle Plugin Reference: https://docs.spring.io/spring-boot/3.5/gradle-plugin/
- Gradle — War Plugin, providedCompile/providedRuntime: https://docs.gradle.org/current/userguide/war_plugin.html
- Apache Maven — Introduction to Dependency Mechanism: https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html
- Apache Tomcat 10.1 — Host Configuration / Deployment: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 — JNDI Resources How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html
- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
