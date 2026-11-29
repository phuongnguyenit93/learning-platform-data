# Executable JAR và WAR triển khai lên Tomcat ngoài

Trong ứng dụng **Spring Boot sử dụng Servlet stack**, Apache Tomcat có thể được khởi động **bên trong tiến trình ứng dụng** (embedded Tomcat) hoặc được cài và vận hành **như một servlet container bên ngoài** (external/standalone Tomcat). Hai cách này có thể dùng cùng mã Controller và Service, nhưng khác nhau ở **artifact cần build, entry point, quản lý Connector, classloader, lifecycle, security patches và cách triển khai**.

Với **executable JAR**, nhóm ứng dụng thường build một JAR chứa mã Spring Boot cùng các thư viện Tomcat nhúng rồi chạy bằng `java -jar`. Với **WAR deployable**, nhóm ứng dụng đưa một WAR vào Tomcat bên ngoài; chính Tomcat tạo servlet context, còn Spring Boot được bootstrap qua `SpringBootServletInitializer` hoặc cơ chế tương đương được framework hỗ trợ. Một **Spring Boot executable WAR** có thể được thiết kế để vừa chạy bằng `java -jar` vừa triển khai vào container ngoài, nếu đóng gói dependency và bootstrap đúng.

Bài học sẽ giúp bạn tạo và phân biệt ba loại artifact, kiểm tra cấu trúc của chúng, hiểu vai trò của `provided` dependencies và thực hành chuyển một Spring Boot app giữa embedded và external Tomcat một cách có kiểm chứng.

## 1. Phạm vi và thuật ngữ cần thống nhất

- **Executable JAR:** file JAR có entry point/launcher phù hợp và các dependencies cần thiết, chạy như một ứng dụng Java; Spring Boot Maven/Gradle plugin có cơ chế đóng gói riêng.
- **Deployable WAR:** Java web archive có cấu trúc mà servlet container như Tomcat có thể triển khai thành Context.
- **Executable WAR:** Spring Boot WAR đã được repackaged để có thể chạy trực tiếp bằng `java -jar` **và** vẫn có cấu trúc triển khai vào container ngoài, trong phạm vi version hỗ trợ.
- **Embedded Tomcat:** Tomcat libraries được đưa vào ứng dụng, bootstrap bởi app/framework.
- **External Tomcat:** server Tomcat chạy độc lập, nhận artifact webapp để deploy.
- **Servlet stack:** mô hình web sử dụng Jakarta Servlet API và DispatcherServlet của Spring MVC; khác với WebFlux thuần reactive hoặc server không dùng Servlet API.
- **Servlet Context:** đơn vị web application gắn với Context path, Servlet/Filter/Listener và một phần classloader/resource riêng.

**Không coi đuôi `.jar` và `.war` là đủ để quyết định cách khởi chạy.** Một JAR thông thường có thể không executable; một WAR truyền thống có thể chỉ deploy được chứ không tự chạy bằng `java -jar`.

## 2. Sơ đồ hai vòng đời triển khai

~~~mermaid
flowchart LR
    subgraph A[Executable JAR]
        J[Spring Boot executable JAR] --> M[Application main]
        M --> E[Embedded Tomcat]
        E --> S[DispatcherServlet / Controllers]
    end
    subgraph B[WAR trên Tomcat ngoài]
        T[External Tomcat process] --> D[Deploy WAR / Create Context]
        D --> I[SpringBootServletInitializer]
        I --> S2[DispatcherServlet / Controllers]
    end
~~~

Ở cả hai nhánh, request đến DispatcherServlet của Spring MVC, rồi tới handler/controller theo cấu hình. **Khác biệt là lớp nào tạo container và ai giữ quyền dừng/khởi động HTTP Connector.**

Một Tomcat ngoài có thể host nhiều WAR trong cùng JVM, trong khi executable JAR thường vận hành dưới mô hình một service/ứng dụng trên một JVM. Cả hai mô hình có thể được chạy trong container image hoặc VM.

## 3. Bảng so sánh tổng quan

| Tiêu chí | Spring Boot executable JAR | Spring Boot WAR trên external Tomcat |
|---|---|---|
| Startup entry point | `main()` → `SpringApplication.run()` | Tomcat deploy → Servlet initializer → Spring context |
| Container bootstrap | Spring Boot cấu hình embedded Tomcat | Catalina/Host/Context của Tomcat ngoài |
| Artifact | Boot repackaged JAR | WAR có `WEB-INF` |
| Webapp context path | Thường từ `server.servlet.context-path` | Chủ yếu do Tomcat deployment/Context định nghĩa |
| HTTP port | `server.port` hoặc customizer | `server.xml` Connector / external server config |
| Thread pool/Connector | `server.tomcat.*` hoặc embedded customizer | External Tomcat Connector/Executor |
| Servlet dependencies | Tomcat embedded nằm trong runnable artifact | Tomcat classes/API do server ngoài cung cấp |
| Nâng Tomcat version | Nâng dependency/BOM, rebuild app | Nâng Tomcat installation/image và kiểm tra các WAR |
| Restart process | Thường dừng app và embedded Tomcat cùng lúc | Restart Tomcat có thể ảnh hưởng nhiều WAR |
| Redeploy một app | Thay executable JAR/image | WAR/Context redeploy, tùy cấu hình container |
| Classloader/layout | Boot launcher, `BOOT-INF` và nested libs | Webapp classloader, `WEB-INF/classes`/`WEB-INF/lib` |
| Session/HA | Phải thiết kế cho replicas | Phải thiết kế cho nhiều Context/instances |
| Vận hành | App/platform sở hữu toàn bộ runtime | Platform và app có thể chia trách nhiệm |
| Monitoring | Boot Actuator + Tomcat/JVM metrics | External Tomcat/JMX + app metrics |
| Khả năng kết hợp | WAR executable có thể dùng 2 chế độ | Cần đúng scope và initializer |

**Cùng một business code không có nghĩa cùng một configuration source.** Khi đổi nơi chạy Tomcat, các tham số cấp Connector có thể cần chuyển sang nơi cấu hình khác.

## 4. Những thành phần không thay đổi

Dù chạy bằng `java -jar` hay WAR bên ngoài, Spring MVC trên Servlet stack vẫn có:

- `DispatcherServlet`, HandlerMapping/HandlerAdapter, Controller.
- Filters và Servlet listeners.
- Spring `ApplicationContext` và dependency injection.
- Security filter chain nếu ứng dụng sử dụng Spring Security.
- HTTP sessions/cookies theo Servlet API.
- JDBC DataSource hoặc application-managed connection pools khi cấu hình.
- Request lifecycle, exception handling, validation, serialization.
- JVM heap, GC, threads, logging và outbound connections.

Tomcat vẫn phải xử lý HTTP, quản lý Connectors/Contexts/Servlets. Các chức năng TLS, load balancing, session strategy, rate limits và observability **không biến mất** chỉ vì thay cách đóng gói.

## 5. Tương thích Spring Boot, Java và Tomcat

Đây là điều kiện **quyết định** trước khi xây WAR:

| Nhánh ứng dụng | Servlet namespace | Tomcat điển hình | Lưu ý |
|---|---|---|---|
| Spring Boot 2.x | `javax.servlet.*` | Tomcat 9.x cho Servlet 4.0 | Thuộc hệ sinh thái Java EE trước Jakarta |
| Spring Boot 3.x | `jakarta.servlet.*` | Tomcat 10.1.x theo baseline phiên bản Boot tương thích | Cần Java 17+; kiểm tra bản patch/framework |
| Spring Boot 4.x và về sau | Theo Jakarta Servlet APIs tương ứng | Phụ thuộc ma trận hỗ trợ chính thức của từng bản Boot | Không suy tự động từ số version |

Ví dụ **Boot 3.x WAR không nên deploy lên Tomcat 9**: namespace `javax.servlet` và `jakarta.servlet` khác nhau. Không sửa bằng cách copy thêm một Servlet API JAR vào `WEB-INF/lib`.

Với Spring Boot 3.x và Tomcat 10.1, Java 17 là baseline phổ biến phù hợp; nhưng trước khi triển khai phải xác nhận **đúng version Java yêu cầu bởi cả Spring Boot, Tomcat, thư viện và hệ điều hành**. Các nhánh/framework về sau có thể thay đổi baseline.

Các dependency HTTP client, JSP, WebSocket, JPA và security cũng phải tương thích. Nên khóa versions bằng BOM/dependency management và chạy integration tests với **Tomcat ngoài giống production**, thay vì chỉ test embedded.

## 6. Tạo dự án minh họa chung cho cả hai mô hình

Giả sử dịch vụ `shop` cung cấp endpoint GET đơn giản. Cấu trúc source:

~~~text
shop-service/
  pom.xml
  src/
    main/
      java/
        com/
          example/
            shop/
              ShopApplication.java
              GreetingController.java
      resources/
        application.properties
    test/
      java/
        ...
~~~

Ví dụ sau sử dụng **Spring Boot 3.x, Java 17 và Tomcat 10.1 phù hợp**. File Maven chọn version cũ có tên cụ thể chỉ nhằm minh họa cơ chế build; không coi đó là version an toàn của năm hiện tại.

Trong ứng dụng thật, cần chọn bản Spring Boot/Apache Tomcat **còn được hỗ trợ, đã qua kiểm tra lỗ hổng và phê duyệt**. Bài không tự suy ra bản vá mới nhất.

## 7. Application main cho chế độ executable JAR

File `ShopApplication.java`:

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

Controller nhỏ:

~~~java
package com.example.shop;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GreetingController {
    @GetMapping("/hello")
    public String hello() {
        return "Hello from Spring Boot";
    }
}
~~~

Với starter web MVC, Spring Boot có thể auto-configure `DispatcherServlet` cùng embedded Tomcat khi chạy từ `main()`. Controller sẽ đáp ứng `GET /hello` ở Context root nếu không đổi path.

**Main method không phải “main method của Tomcat”**: nó khởi động Spring application, và Spring tạo embedded server theo auto-configuration tương ứng.

## 8. Maven POM cho executable JAR

Ví dụ POM hoàn chỉnh về cấu trúc cho **bài học**, với một version đã có trong lịch sử để minh họa; **cần cập nhật version được hỗ trợ và phê duyệt trước khi chạy/triển khai**:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>shop-service</artifactId>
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

`spring-boot-starter-web` trong cấu hình Spring MVC điển hình mang theo embedded Tomcat. `spring-boot-maven-plugin` có nhiệm vụ tạo executable artifact bằng cơ chế repackaging được cấu hình qua parent/plugin management.

**`3.5.0` chỉ là số phiên bản minh họa, không phải hướng dẫn dùng bản đó để triển khai production.** Hãy đối chiếu release notes, support matrix, security advisories và dependency policy hiện hành trước khi build dự án thật.

Không cần khai báo riêng Servlet API bằng compile dependency nếu starter/BOM đã quản lý tương thích. Không thêm cả Jetty và Tomcat starters nếu không chủ đích chọn một web server cụ thể.

## 9. Build và chạy executable JAR

Trong thư mục dự án mẫu:

~~~bash
mvn clean verify
java -jar target/shop-service-1.0.0.jar
~~~

Một số môi trường dùng `mvn package` để build nhanh trong lab, nhưng không nên bỏ qua tests trong release pipeline. Dùng đúng Maven/JDK phiên bản được phê duyệt.

Nếu app chạy cổng 8080 mặc định và không cấu hình Context path:

~~~bash
curl --fail-with-body --show-error \
  "http://127.0.0.1:8080/hello"
~~~

Kết quả dự kiến:

~~~text
Hello from Spring Boot
~~~

Có thể override port bằng property, ví dụ:

~~~bash
java -jar target/shop-service-1.0.0.jar \
  --server.port=9090
~~~

Những lệnh này **dành cho lab/staging có quyền thực hiện**, không phải yêu cầu build hoặc chạy bất kỳ lệnh nào trong workspace bài học hiện tại.

## 10. Cấu trúc executable Spring Boot JAR

Khi được repackaged bằng Spring Boot plugin, executable JAR thường có:

~~~text
shop-service-1.0.0.jar
  META-INF/
    MANIFEST.MF
  BOOT-INF/
    classes/
      com/example/shop/ShopApplication.class
      com/example/shop/GreetingController.class
      application.properties
    lib/
      spring-boot-*.jar
      spring-webmvc-*.jar
      tomcat-embed-core-*.jar
      ...
  org/springframework/boot/loader/...
~~~

Đây là mô hình layout đại diện; tên launcher/classes và vị trí file có thể khác giữa các nhánh Spring Boot.

- **`BOOT-INF/classes`** chứa mã/resource ứng dụng.
- **`BOOT-INF/lib`** chứa dependencies, thường gồm Tomcat embedded.
- **Boot launcher** có nhiệm vụ dựng classpath để chạy các nested JARs và gọi startup class.
- **JAR executable này không phải webapp WAR có cấu trúc `WEB-INF`** để external Tomcat tự deploy như một Context.

Dùng `jar tf` để quan sát:

~~~bash
jar tf target/shop-service-1.0.0.jar
~~~

Kiểm tra manifest có thông tin launcher và application entry point phù hợp. Đừng mặc định `Main-Class` luôn trực tiếp là `ShopApplication`: Spring Boot launcher thường làm trung gian.

## 11. Vì sao không copy executable JAR vào webapps?

Tomcat standalone triển khai webapp theo semantics của **WAR/Context**, với các lớp/resource trong `WEB-INF/classes`, `WEB-INF/lib`, ServletContext và các descriptors tương ứng.

Executable Spring Boot JAR có layout khác và không mặc định được Tomcat nhận làm deployable webapp.

~~~text
Sai kỳ vọng:
  copy shop-service.jar -> CATALINA_BASE/webapps
  rồi mong Tomcat chạy SpringApplication.main(...)

Đúng đường JAR:
  java -jar shop-service.jar

Đúng đường external Tomcat:
  build shop-service.war và deploy WAR đó
~~~

Đừng sửa bằng cách chỉ đổi tên file `.jar` thành `.war`. **Packaging quyết định classpath/resource layout, bootstrap và dependency scope**, không chỉ phần mở rộng.

## 12. Chuyển dự án sang WAR deployable

Để một Spring Boot Servlet application có thể deploy lên Tomcat ngoài, cần phối hợp:

1. Đổi Maven `packaging` từ `jar` sang `war`.
2. Dùng dependency scope phù hợp cho Tomcat starter để **external Tomcat cung cấp Servlet container**.
3. Tạo đường bootstrap cho external servlet container bằng `SpringBootServletInitializer`.
4. Build WAR với các class/dependencies/web resources đúng layout.
5. Đảm bảo namespace Servlet/Jakarta và JDK/Tomcat versions tương thích.
6. Deploy WAR tới Context path được quản lý bởi external Tomcat.
7. Chuyển các cấu hình cấp HTTP Connector từ embedded app sang external Tomcat.
8. Chạy integration tests trên external Tomcat thật hoặc môi trường tương đương.

Nếu ứng dụng không dùng Servlet stack (ví dụ WebFlux chạy trên Netty-only) thì **không tự áp dụng mẫu WAR servlet**; phải đánh giá framework/server deployment model trước.

## 13. SpringBootServletInitializer là cầu nối bootstrap

Trong WAR deployment, Tomcat ngoài quản lý Servlet lifecycle. Spring Boot cần cơ chế để đăng ký Spring ApplicationContext và Servlet/filter vào Context đó.

Ví dụ lớp khởi động vừa hỗ trợ executable path, vừa hỗ trợ external Tomcat:

~~~java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class ShopApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(ShopApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

- Khi chạy `java -jar` một artifact executable phù hợp, đường `main()` khởi động Spring Boot và embedded Tomcat.
- Khi WAR được external Tomcat triển khai, cơ chế Servlet initializer được container gọi và `configure(...)` đăng ký nguồn cấu hình.
- `@SpringBootApplication` vẫn xác định điểm bắt đầu scan/configuration.
- Không cần gọi `tomcat.start()` thủ công trong đường WAR: external Catalina sở hữu vòng đời server.
- Không viết hai cấu hình bootstrap hoàn toàn khác nhau nếu không có nhu cầu, tránh tạo nhiều Spring contexts/Servlet đăng ký trùng.

Lớp này **không sửa sai version mismatch**. Nếu WAR chứa Servlet API `jakarta` nhưng container chỉ hỗ trợ `javax`, việc có initializer vẫn không giúp deploy thành công.

## 14. Maven POM cho WAR triển khai lên Tomcat ngoài

Ví dụ chuyển cùng ứng dụng sang WAR bằng Spring Boot Maven plugin:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
           https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.0</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>shop-service</artifactId>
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
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <configuration>
                    <failOnMissingWebXml>false</failOnMissingWebXml>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
~~~

**Điểm khác biệt với JAR POM:** `<packaging>war</packaging>` và `spring-boot-starter-tomcat` scope `provided`. Thẻ `failOnMissingWebXml` giúp biểu đạt rõ không yêu cầu web.xml cho cấu hình hiện đại dùng Servlet initializer.

Trong Maven, scope của dependency `spring-boot-starter-tomcat` được khai báo trực tiếp để external container cung cấp Tomcat runtime; khi starter-web kéo starter-tomcat theo đường phụ thuộc, khai báo trực tiếp xác định dependency management phù hợp. Nếu cấu trúc dependencies thay đổi, hãy kiểm tra **effective dependency tree** và nội dung WAR cuối, không chỉ POM.

Như ví dụ JAR, version `3.5.0` chỉ dùng giảng giải, cần thay bản được phê duyệt khi xây dự án thực.

## 15. Vì sao Tomcat dependency phải là provided?

Khi deploy WAR, **external Tomcat đã có các lớp Catalina, Connector, Servlet container runtime**. Nếu WAR cố mang và khởi tạo một Tomcat khác trong Context có thể gây xung đột classloader/API hoặc lifecycle.

Scope `provided` có nghĩa rằng dependency dùng lúc compile/test, nhưng trong cơ chế deploy WAR thông thường nó không được đặt trong `WEB-INF/lib` để container ngoài dùng như một thư viện webapp.

Khi Spring Boot Maven plugin tạo **executable WAR**, các dependencies thuộc scope provided có thể được đóng gói dưới **`WEB-INF/lib-provided`**. Boot launcher dùng chúng khi chạy trực tiếp, còn external Tomcat **không đưa `WEB-INF/lib-provided` vào webapp classpath chuẩn**, vì Tomcat đã cung cấp runtime.

~~~text
External Tomcat:
  Tomcat runtime từ CATALINA_HOME/lib
  + WEB-INF/classes và WEB-INF/lib của WAR
  - Không dùng WEB-INF/lib-provided như webapp library chuẩn

java -jar executable WAR:
  Boot launcher
  + WEB-INF/classes
  + WEB-INF/lib
  + WEB-INF/lib-provided
  -> embedded Tomcat được dùng khi tự chạy
~~~

**Đây là chỗ tinh tế nhưng quan trọng nhất của executable WAR.** Nếu không nắm rõ dependency scopes, ứng dụng có thể chạy bằng `java -jar` nhưng fail khi deploy external Tomcat, hoặc ngược lại.
## 16. Cấu trúc WAR deployable và executable WAR

Một WAR được Spring Boot Maven plugin repackaged thường có cấu trúc đại diện:

~~~text
shop-service-1.0.0.war
  META-INF/
    MANIFEST.MF
  WEB-INF/
    classes/
      com/example/shop/ShopApplication.class
      com/example/shop/GreetingController.class
      application.properties
    lib/
      spring-boot-*.jar
      spring-webmvc-*.jar
      ...
    lib-provided/
      tomcat-embed-core-*.jar
      ...
  org/springframework/boot/loader/...
~~~

Phân biệt hai vai trò:

- **External Tomcat deployment:** triển khai webapp theo chuẩn WAR; dùng `WEB-INF/classes` và `WEB-INF/lib`, với Servlet container classes do Tomcat cung cấp.
- **Executable WAR qua `java -jar`:** Spring Boot launcher dùng app libraries **và** provided libraries được đóng gói ở vị trí riêng để dựng embedded runtime.
- **WAR không có Boot launcher/repackaging:** có thể deploy lên external Tomcat, nhưng chưa chắc chạy bằng `java -jar`.

Tên và chi tiết loader thay đổi theo phiên bản plugin. Mô hình này đúng cho cơ chế Spring Boot executable WAR phổ biến; **luôn kiểm tra artifact thực tế** sau build.

## 17. Kiểm tra nội dung artifact sau build

Đừng chỉ tin build success. Có thể kiểm tra file JAR/WAR trong staging:

~~~bash
mvn clean verify
jar tf target/shop-service-1.0.0.war
~~~

Cần thấy các phần cốt lõi như `WEB-INF/classes/`, `WEB-INF/lib/` và trong trường hợp executable WAR có `WEB-INF/lib-provided/` khi cấu hình provided đúng.

Một quy trình kiểm tra:

1. Xác minh packaging `war` từ POM/effective build.
2. Xác minh tên artifact và manifest chính xác.
3. Kiểm tra `ShopApplication` ở vị trí classpath tương ứng.
4. Kiểm tra Spring Framework/Spring Boot dependencies nằm trong `WEB-INF/lib`.
5. Kiểm tra Tomcat embedded runtime không nằm trong `WEB-INF/lib` như thư viện webapp thông thường khi build cho external deployment.
6. Nếu muốn chạy bằng `java -jar` WAR, kiểm tra launcher manifest và provided libraries.
7. Kiểm tra không có trùng `javax.servlet-api` và `jakarta.servlet-api` không tương thích.
8. Ghi Spring Boot, Tomcat, Java versions và checksum/SBOM của artifact.

Nếu thư viện không nằm đúng scope hoặc WAR chứa nhầm Servlet API, ứng dụng có thể fail vào lúc deployment chứ không fail khi compile.

## 18. Gradle: bootJar, bootWar và providedRuntime

Với Gradle, Spring Boot plugin phân biệt executable JAR (`bootJar`) và executable WAR (`bootWar`). Ví dụ **Groovy DSL minh họa cho Java/Spring Boot 3.x**:

~~~groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '3.5.0'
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

tasks.named('test') {
    useJUnitPlatform()
}
~~~

Các version chỉ dùng học cơ chế, **phải cập nhật theo support/security policy** trước khi thực hành thực tế. Gradle và framework plugin versions cần tương thích.

Lệnh trong dự án lab:

~~~bash
./gradlew clean test bootWar
~~~

Với dự án executable JAR, thường dùng `java` plugin cùng Spring Boot plugin và task `bootJar`, không cần WAR plugin nếu không build WAR.

**`providedRuntime` quan trọng** khi cần WAR deployable và executable: web server runtime không dùng như thư viện webapp của external container nhưng vẫn được đóng gói để executable WAR tự chạy.

Bài học không yêu cầu chạy Gradle trong workspace bài học hiện tại; những lệnh trên chỉ dành cho dự án lab riêng được phép.

## 19. Chạy một executable WAR trực tiếp

Khi WAR đã được Spring Boot plugin repackaged và bao gồm provided Tomcat libraries ở đúng chỗ:

~~~bash
java -jar target/shop-service-1.0.0.war \
  --server.port=8081
~~~

Kiểm tra với:

~~~bash
curl --fail-with-body --show-error \
  "http://127.0.0.1:8081/hello"
~~~

Ở đây **ứng dụng sở hữu embedded Tomcat process** dù artifact có đuôi WAR: dùng `main()`, Boot launcher và các thư viện được đóng gói.

Khác khi deploy cùng WAR lên external Tomcat:

- Cổng 8081 do embedded server quyết định.
- JVM được khởi động bằng `java -jar`.
- Tomcat runtime là bản embedded dependency trong artifact.
- Context path do application embedded config quyết định.
- Boot framework quản lý lifecycle embedded web server.

**Chạy kép không bảo đảm cấu hình giống nhau ở hai chế độ.** Cần thử cả `java -jar` và external WAR deployment nếu sản phẩm hỗ trợ cả hai.

## 20. Deploy WAR lên Tomcat ngoài: trình tự

Giả sử external Tomcat và JVM tương thích với Spring Boot app, Connector/firewall đã được platform team xác nhận:

1. Xác định đúng `CATALINA_HOME`, `CATALINA_BASE` và owner của instance.
2. Kiểm tra Java và Tomcat versions hỗ trợ Servlet namespace của WAR.
3. Xác nhận Connector/Host/Context deployment policy.
4. Xây WAR từ build pipeline được phê duyệt.
5. Kiểm tra checksum/dependencies và `SpringBootServletInitializer`.
6. Triển khai qua CD pipeline, Tomcat Manager có quyền tối thiểu hoặc appBase theo policy.
7. Theo dõi log deployment và Spring ApplicationContext initialization.
8. Chờ readiness; Tomcat process active chưa đủ.
9. Gọi smoke tests qua đúng hostname và Context path.
10. Đo HTTP errors, latency, memory, JDBC pool và session sau deploy.

Ví dụ tại **máy lab Tomcat có quyền thao tác**:

~~~bash
cp target/shop-service-1.0.0.war \
  "$CATALINA_BASE/webapps/shop.war"
~~~

Nếu Tomcat được cấu hình deploy tự động, `shop.war` thường tương ứng Context `/shop`. Nhưng `deployOnStartup`, `autoDeploy`, Host config, Context descriptor và permission có thể làm khác. **Không hot-copy WAR lên production không có kế hoạch**, nhất là khi bản cũ đang phục vụ request.

Không nhúng Tomcat Manager credentials vào shell history hoặc CI logs.

## 21. URL ứng dụng và Context path khi deploy WAR

Với cùng Controller:

~~~java
@GetMapping("/hello")
public String hello() {
    return "Hello from Spring Boot";
}
~~~

Hai chế độ có thể có URL:

~~~text
Executable JAR:
  server.servlet.context-path=/
  http://127.0.0.1:8080/hello

External Tomcat:
  WAR deployed as shop.war
  http://127.0.0.1:8080/shop/hello
~~~

Với external Tomcat, **Context path thường do deployment của Tomcat quyết định** (tên WAR, Context descriptor/Host config), không phải do `server.servlet.context-path` trong app điều khiển Connector/Context do external server sở hữu.

Nếu muốn root Context, có thể cần triển khai `ROOT.war` hoặc descriptor đúng policy. Không vô tình deploy cùng WAR tại hai Context path khiến hai application contexts, background schedulers và DB pools cùng chạy.

Với reverse proxy, public path còn chịu ảnh hưởng rewrite/forwarded headers. Một HTTP 404 có thể do mapping sai, không phải Controller chưa khởi tạo.

## 22. HTTP Connector thuộc ai?

Trong đường executable JAR, ví dụ:

~~~properties
server.port=8080
server.tomcat.threads.max=200
server.tomcat.threads.min-spare=20
server.tomcat.max-connections=8192
~~~

Những properties này thường ảnh hưởng **embedded Tomcat** do Spring Boot tạo, khi framework/version hỗ trợ và không bị customizer khác override.

Trong đường WAR external Tomcat, Connector được tạo **trước bởi Tomcat**. Thông số tương đương ở server ngoài:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="20"
    maxConnections="8192"
    connectionTimeout="20000" />
~~~

Số liệu chỉ minh họa. Nếu dùng shared Executor, `maxThreads` ở Connector có thể không phải giới hạn hiệu lực, cần đo Executor.

**Sai lầm phổ biến:** sửa `server.port` trong WAR rồi mong cổng Tomcat ngoài thay đổi. WAR không sở hữu listening Socket/Connector; nhóm vận hành server phải thay đổi cấu hình ngoài.

## 23. Những thuộc tính Spring Boot nào còn tác dụng?

Không phải mọi application property mất hiệu lực khi chuyển sang WAR external Tomcat:

| Nhóm | Executable JAR | WAR external |
|---|---|---|
| Spring bean/custom configuration | Áp dụng theo Spring Environment | Vẫn thường áp dụng |
| Database/HTTP client configuration | App/framework | App/framework, trừ khi dùng container resources |
| Controller routes, serialization | Spring MVC | Spring MVC |
| `server.port` | Cấu hình embedded Connector | External server quản lý cổng |
| `server.tomcat.threads.*` | Embedded Tomcat | External Connector/Executor |
| `server.ssl.*` | Embedded TLS configuration | External Tomcat/proxy TLS |
| `server.servlet.context-path` | Embedded Context path | External deployment Context path |
| `server.shutdown=graceful` | Framework quản lý embedded server | Không tự điều khiển Connector của external Tomcat |
| Cookie/session settings | Tương tác embedded Context | Cần kiểm tra precedence với container config |
| Actuator health/business logic | Ứng dụng Spring | Ứng dụng Spring, đúng Context và exposure |

Tạo một bảng **effective configuration ownership**: ai sở hữu setting, file/property nào được runtime đọc, precedence và cách xác minh. Tránh dùng profile dev/prod có setting mâu thuẫn mà không có integration tests.

## 24. Classloader ở external WAR khác Boot launcher

Spring Boot executable JAR dùng launcher để load nested dependencies dưới `BOOT-INF`. Với WAR external, webapp classloader thường dùng:

~~~text
WEB-INF/classes
WEB-INF/lib/*.jar
~~~

Tomcat container classes và Servlet API tới từ external server; `WEB-INF/lib-provided` không ở webapp classpath chuẩn.

Rủi ro:

- Trộn `javax.servlet` với `jakarta.servlet`.
- Duplicate dependency giữa `CATALINA_HOME/lib` và `WEB-INF/lib`.
- JDBC driver/logging library chỉ tồn tại trong server `lib` cũ.
- Class shadowing, `ClassCastException`, `NoSuchMethodError`.
- JSP/TLD/EL/Jakarta WebSocket module thiếu hoặc lệch version.
- Thread context classloader và background executor giữ classes của WAR cũ sau redeploy.
- Resource scanning khác giữa nested JAR và WAR layout.

**Không sửa lỗi classloading bằng cách copy tất cả JAR từ embedded app vào Tomcat `lib`.** Điều đó có thể tác động mọi WAR; trước hết kiểm tra dependency tree và classloader ownership.

## 25. JNDI DataSource trên Tomcat ngoài

External container thường quản lý JNDI Resource cấp Context/Server theo policy platform.

Ví dụ **Resource excerpt trong Context cấu hình Tomcat**:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="EXAMPLE_NOT_A_REAL_SECRET"
        maxTotal="30"
        maxWaitMillis="3000" />
</Context>
~~~

Trong Spring Boot WAR:

~~~properties
spring.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
~~~

Với executable JAR, ứng dụng có thể tạo DataSource từ `spring.datasource.url` và library pool; **không mặc nhiên có JNDI Resource trên** trừ khi embedded naming được cấu hình.

Kiểm tra:

- JDBC driver ở classloader phù hợp với Resource factory.
- Không vô tình tạo **hai pool** (container pool và application pool).
- Tổng connection budget khi nhiều Context/nhiều node cùng dùng DB.
- Secret injection có quyền tối thiểu, không commit password thật.
- Resource cleanup lúc undeploy/stop.
- Pool active/idle/borrow wait và slow SQL metrics.

`javax.sql.DataSource` vẫn là Java SE API với namespace `javax` ngay cả khi Servlet dùng `jakarta`.

## 26. Servlet/Filter/Listener và security filters

Các thành phần thuộc **web application context** cần khởi tạo đúng khi deploy WAR:

- Spring MVC `DispatcherServlet`/Controller routing.
- Spring Security filter chain nếu ứng dụng dùng.
- Request logging/tracing, encoding, CORS/CSRF policies.
- Servlet listeners và Jakarta Servlet callbacks.

Spring Boot Servlet initializer tự bootstrap nhiều thành phần theo cấu hình. Nhưng nếu app có `web.xml`, `ServletContainerInitializer`, container Valve hoặc custom registrations, phải kiểm tra duplicate registration và ordering.

Dấu hiệu lỗi:

- Hai Filter chạy trùng làm request bị xử lý hai lần.
- Security chain không áp dụng vì URL mapping thay đổi.
- Endpoint public ngoài ý muốn sau đổi Context path.
- CSRF/CORS khác nhau qua proxy.
- Filter còn import `javax.servlet` trong Boot 3.x app.

Chạy **integration security tests qua external Tomcat**, không chỉ unit tests khi chạy embedded.

## 27. Actuator, health checks và management endpoints

Spring Boot Actuator là khả năng của **Spring application** khi có dependency/config thích hợp; deployment WAR không tự mất handlers. URL được ghép với Context path và management base path.

Ví dụ app ở `/shop`, endpoint được expose theo cấu hình:

~~~text
GET http://tomcat.internal:8080/shop/actuator/health
GET http://tomcat.internal:8080/shop/actuator/health/liveness
GET http://tomcat.internal:8080/shop/actuator/health/readiness
~~~

Liveness/readiness có thể cần bật probes/health groups theo version. Không mặc định chúng luôn expose.

Lưu ý:

- Health 200 không chứng minh mọi nghiệp vụ thành công.
- Nếu app ở `/shop`, kiểm tra `/actuator/health` ở ROOT có thể 404 dù app khỏe.
- Tách liveness (restart?) khỏi readiness (nhận traffic?) để tránh restart storm do DB outage.
- Bảo vệ những management endpoints như env, heapdump, configprops, threaddump, loggers.
- Nếu app cấu hình management port riêng, **không giả định external WAR có thể mở thêm embedded server**. Kiểm tra framework hỗ trợ/giới hạn khi container là bên ngoài.
- Nếu một Tomcat host nhiều WAR, readiness phải theo từng Context, không chỉ ROOT.
- Giám sát cả Tomcat process và HTTP SLI riêng từng ứng dụng.

## 28. Session và phát hành nhiều WAR

WAR trên external Tomcat không tự có session replication hoặc continuity khi node chết. Nếu `HttpSession` lưu login/cart, nhiều instance cần:

- Sticky routing từ LB hoặc một session store phù hợp.
- Session replication manager của Tomcat khi được cấu hình.
- External session store qua framework/library.
- Giảm state phiên, lưu trạng thái đơn hàng vào DB bền vững.

Khi rolling deploy nhiều WAR versions:

- Session objects có thể khác `serialVersionUID` hoặc class layout.
- Security principal/context/session attributes thay đổi.
- Browser giữ cookie nhưng phiên không deserialize được.
- JvmRoute/affinity có thể trỏ node đã rút.
- Logout/invalidation cần semantics rõ ràng.

**WAR deploy external không tự bảo đảm user không phải login lại.** Cần crash/rollback/failover tests theo topology.

## 29. Logging và JVM diagnostic ở hai chế độ

| Nguồn | Executable JAR | External WAR |
|---|---|---|
| Spring app logs | Stdout hoặc app logging framework | Container stdout/log configuration kết hợp app framework |
| Tomcat startup logs | Embedded startup logs | Catalina/JULI/instance logs |
| Access logs | Boot/Tomcat embedded properties | External AccessLogValve |
| GC/JFR | JVM của executable JAR | JVM external Tomcat (có thể nhiều WAR) |
| Thread dump | Threads của một service JVM | Threads của Tomcat và mọi WAR |
| Heap dump | Có thể chứa app và libraries | Có thể chứa dữ liệu nhiều webapps |
| Metrics | Spring Actuator/JVM/Tomcat | Tomcat JMX + app metrics theo Context |

Đừng tìm `catalina.out` như dấu hiệu bắt buộc với executable JAR. Cũng đừng giả định WAR logs của Spring nằm ở đúng vị trí của JAR.

Khi lấy heap dump/thread dump trên external Tomcat, nhớ rằng **có thể chứa session/token/dữ liệu của nhiều ứng dụng**. Quản lý quyền, mã hóa và retention theo chính sách.

## 30. TLS và reverse proxy khi triển khai WAR

Với JAR embedded, TLS có thể được cấu hình từ Spring Boot properties hoặc terminate ở proxy/ingress.

Với WAR external, TLS Connector/SSLHostConfig thường do platform team cấu hình ở Tomcat/proxy:

~~~text
Browser -- HTTPS --> Ingress / reverse proxy
                        |
                        v
                External Tomcat :8080/8443
                        |
                   Host /shop Context
                        |
                Spring DispatcherServlet
~~~

Kiểm tra:

1. Certificate, hostname, SNI và TLS versions ở đúng termination point.
2. Proxy không chấp nhận client-supplied `X-Forwarded-*` thành dữ liệu tin cậy.
3. `RemoteIpValve`/framework proxy handling có trust list đúng.
4. Redirect sau login giữ scheme HTTPS và đúng Context path.
5. Session cookie `Secure`, `HttpOnly` và SameSite phù hợp.
6. Backend port không công khai ngoài mạng được phép.
7. Health checks gửi đúng Host header/Context.
8. Proxy→Tomcat qua mạng không tin cậy cần TLS/mTLS theo threat model.

Lỗi redirect thành HTTP sau chuyển WAR cần điều tra proxy/Connector headers và trust boundary, **không sửa bằng cách tắt Secure cookie hoặc TLS verification**.
## 31. Vòng đời startup, shutdown và quyền sở hữu process

**Executable JAR hoặc executable WAR chạy trực tiếp:**

~~~text
OS / container runtime
    |
    v
java -jar app.jar (hoặc executable app.war)
    |
    v
SpringApplication.run()
    |
    v
Embedded Tomcat startup
    |
    v
Application ready → nhận traffic
    |
    v
SIGTERM / graceful shutdown → stop web server → JVM exit
~~~

**WAR trên external Tomcat:**

~~~text
OS / service manager
    |
    v
Tomcat Catalina startup
    |
    v
Host deploy WAR → SpringBootServletInitializer
    |
    v
Spring ApplicationContext → DispatcherServlet ready
    |
    v
Request traffic
    |
    v
WAR undeploy / Tomcat stop → contextDestroyed / Spring cleanup
~~~

Khi Tomcat ngoài host nhiều WAR, một lần restart server sẽ ảnh hưởng tất cả Context. Một lần undeploy WAR thường không cần giết JVM, nhưng có rủi ro classloader/thread leaks nếu ứng dụng không cleanup đúng.

Không cho rằng `server.shutdown=graceful` trong WAR có quyền điều khiển stop/start external Tomcat Connector. Để drain, cần phối hợp **readiness, LB membership, in-flight requests, WebSocket/long polling, Tomcat service lifecycle** và shutdown grace period do platform sở hữu.

## 32. Nhiều WAR dùng chung JVM: lợi ích và blast radius

Ví dụ external Tomcat:

~~~text
One Tomcat JVM
  /shop      Spring Boot WAR A
  /catalog   Spring Boot WAR B
  /admin     Legacy WAR C
~~~

Các Context tách một phần classloader/web resources nhưng dùng chung:

- JVM heap, GC, metaspace và thread scheduling.
- OS process/container resources.
- HTTP Connector và có thể cùng Executor.
- Một số library/container resources được đặt ở `CATALINA_HOME/lib`.
- Security patch cadence của runtime.
- Thời điểm Tomcat service restart.

Ưu điểm: một platform team quản trị server, có thể giảm số JVM và đơn giản hóa một số cấu hình dùng chung.

Nhược điểm:

- Một WAR có memory leak hoặc tải nặng có thể làm JVM/LB chậm.
- Một cuộc restart phục vụ WAR A có thể ảnh hưởng WAR B/C.
- Một lỗi classloader/JNDI/resource config có thể lan sang nhiều ứng dụng.
- Heap dumps/logs chẩn đoán có thể chứa dữ liệu nhiều nhóm.

Executable JAR riêng cho mỗi service thường tạo **isolation cấp process mạnh hơn**, nhưng làm tăng tổng số JVM, nhu cầu memory, observability và số artifacts cần cập nhật.

## 33. Ai chịu trách nhiệm vá Tomcat và JDK?

| Việc cần làm | Executable JAR / executable WAR trực tiếp | WAR external Tomcat |
|---|---|---|
| Tomcat CVE | App/platform nâng `tomcat-embed-*` dependencies và rebuild image | Platform nâng Tomcat installation/image |
| Spring Boot/Spring Framework CVE | App team nâng framework dependencies | App team nâng WAR dependencies |
| Java/JDK security | Owner runtime image/launcher | Owner JVM của Tomcat server |
| HTTP Connector hardening | App config/framework customizers | External `server.xml`, platform configs |
| Session/JNDI config | App/framework hoặc tích hợp riêng | App + platform chia trách nhiệm |
| TLS certificate rotation | Embedded Connector hoặc proxy | External Connector hoặc proxy |
| Release rollback | App artifact/image | WAR artifact; có thể cả external server config |
| Shared classloader audit | App dependency graph | App dependencies và external `lib` |

Điểm quan trọng: **nâng Tomcat server bên ngoài không sửa được Spring Boot dependency nằm trong WAR**, và **nâng Spring Boot parent không tự nâng một external Tomcat đã cài**.

Với executable WAR hỗ trợ hai chế độ, **một build có thể chạy trên hai bản Tomcat khác nhau**:

- Khi chạy `java -jar`, dùng embedded Tomcat dependency được đóng gói.
- Khi deploy lên external Tomcat, dùng Tomcat runtime của server ngoài.

Vì thế không được ghi duy nhất một trường `Tomcat version` cho mọi cách chạy mà bỏ qua deployment mode. SBOM/artifact inventory và runtime inventory cần được phân biệt.

## 34. JSP, static content và multipart uploads

Khi đổi JAR → WAR hoặc ngược lại, đừng chỉ test JSON controllers:

- JSP và taglibs có thể cần Jasper, JSP compiler và đúng web resource layout.
- Một ứng dụng executable JAR có JSP có những giới hạn/support khác so với WAR, tùy Spring Boot/JSP container version; phải kiểm tra trực tiếp.
- Static files có thể nằm ở Spring Boot `classpath:/static/` hoặc resource handlers; WAR cũng có webapp document root.
- `ServletContext.getRealPath()` có thể trả `null` hoặc path không ổn định khi resources nằm trong archive.
- Multipart uploads cần cấu hình giới hạn kích thước, temp directory và cleanup.
- Không lưu file người dùng vào một WAR được deploy hoặc thư mục `work`/`temp` như kho bền vững.
- Khi external Tomcat expand WAR, đường dẫn vật lý có thể bị xóa và tạo lại lúc deploy.
- Nếu ứng dụng phụ thuộc vào `WEB-INF`, kiểm tra resource resolution bằng artifact thật.

Đặc biệt kiểm tra việc copy templates/JSP resources vào đúng nơi trong Maven WAR layout. Không thêm bất kỳ Tomcat/Jasper JAR không tương thích chỉ để “hết 404”.

## 35. Deployment pipeline: hai nhánh khác nhau

Một pipeline cho executable JAR thường:

~~~mermaid
flowchart TD
    S[Source + tests] --> B[Build executable JAR]
    B --> C[SBOM / image / signature]
    C --> D[Deploy app replicas]
    D --> E[Startup/readiness]
    E --> F[Canary + HTTP SLI]
~~~

Pipeline cho external WAR thường:

~~~mermaid
flowchart TD
    S[Source + tests] --> B[Build deployable WAR]
    B --> C[Check WAR layout and API compatibility]
    C --> D[Deploy WAR to approved Tomcat instance]
    D --> E[Context readiness / smoke tests]
    E --> F[Canary + Tomcat/application SLI]
~~~

Ở cả hai:

1. Build phải reproducible, các versions dependencies được khóa.
2. Không đưa secret vào artifact.
3. Kiểm tra SBOM/CVE theo policy.
4. Chạy unit, integration và security tests.
5. Build artifact một lần rồi promote qua môi trường khi phù hợp.
6. Phân tách config/secret theo môi trường; không rebuild tùy tiện chỉ để thay một password.
7. Canary/rolling rollout có health checks và fallback.
8. Giữ checksum/artifact version rõ cho rollback.
9. Kiểm tra session/db schema compatibility trong giai đoạn chạy song song.
10. Giám sát không chỉ process alive mà cả HTTP success rate, p95/p99 và nghiệp vụ.

Một external Tomcat platform phục vụ nhiều WAR cần kế hoạch deploy không làm nghẽn Connector/GC hoặc khởi chạy các background schedulers trùng lúc.

## 36. Chiến lược test cho cả hai cách chạy

Cần ít nhất hai mức test:

**Unit/application-level tests:** kiểm tra Controller/Service/Security mà không phụ thuộc vào đường packaging cụ thể.

**Deployed HTTP integration tests:** kiểm tra artifact thật sau khi boot/deploy, bao gồm Context path, cookies, authentication, datasource, forwarded headers, TLS, session và shutdown.

| Test | Executable JAR | WAR external |
|---|---|---|
| `GET /hello` | `/hello` nếu Context root | `/shop/hello` nếu `shop.war` |
| Boot startup | `java -jar` và app readiness | Tomcat starts Context và Spring initializer |
| HTTP port | Application config | External Connector config |
| Servlet namespace | Dependency/runtime check | External Tomcat API compatibility |
| Cookie Path | Theo embedded Context | Theo external Context deployment |
| Security filter chain | Application registration | Đúng mapping và order khi WAR deploy |
| JNDI resources | Nếu được cấu hình riêng | External Context Resource |
| TLS/forwarding | Embedded/proxy | External Connector/proxy |
| Session failover | Replica/store/affinity strategy | Cluster/store/affinity strategy |
| Shutdown | JVM/Boot graceful lifecycle | WAR undeploy/Tomcat stop policy |
| Logs/JMX | App JVM/embedded server | Tomcat JVM và từng Context |
| Rollback | Artifact/image version | WAR và external server compatibility |

Chỉ chạy `@SpringBootTest` chưa đảm bảo một WAR sẽ deploy được lên Tomcat ngoài. Cần một bài test HTTP qua external container bản tương thích trước khi phát hành.

## 37. Thực hành A: executable JAR từ cùng source

**Mục tiêu:** xác nhận Spring Boot tự khởi động embedded Tomcat và chịu trách nhiệm port.

1. Tạo project lab với POM JAR ở phần 8, Controller và Application class ở phần 7.
2. Chọn Spring Boot patch hiện được tổ chức phê duyệt và kiểm tra JDK.
3. Build, chạy tests và package.
4. Kiểm tra `jar tf ...jar` có `BOOT-INF/classes`, `BOOT-INF/lib`.
5. Chạy bằng `java -jar` trên local/staging được phép.
6. Gọi endpoint `/hello` qua HTTP và ghi status/body.
7. Override `--server.port=9090`; kiểm tra port mới được bind.
8. Xem startup logs và process ID.
9. Gửi tín hiệu dừng có trật tự, kiểm tra process thoát.
10. Ghi loại artifacts/config và owner của Connector.

Ví dụ lệnh:

~~~bash
mvn clean verify

java -jar target/shop-service-1.0.0.jar \
  --server.port=9090
~~~

Trong terminal khác:

~~~bash
curl --fail-with-body --show-error \
  "http://127.0.0.1:9090/hello"
~~~

Tuyệt đối không thực hiện load tests hoặc mở port public trên máy production để thử bài này.

## 38. Thực hành B: deploy cùng app dưới dạng WAR

**Mục tiêu:** xác nhận external Tomcat tạo Context và SpringBootServletInitializer bootstrap app.

1. Đổi Application class sang bản kế thừa `SpringBootServletInitializer` ở phần 13.
2. Dùng POM WAR ở phần 14 với Tomcat starter scope `provided`.
3. Build `mvn clean verify`.
4. Kiểm tra WAR có `WEB-INF/classes`, `WEB-INF/lib`, `WEB-INF/lib-provided` khi dùng executable repackage.
5. Xác minh external Tomcat/JDK hỗ trợ đúng Servlet API.
6. Deploy WAR thành `shop.war` vào staging Tomcat theo quy trình được phép.
7. Đọc log deployment và Spring Boot startup; không chỉ nhìn server process.
8. Gọi `GET /shop/hello` qua Connector mà platform cấu hình.
9. Thử thay `server.port` trong WAR: **không kỳ vọng nó đổi Connector của external server**.
10. Thử app readiness và security filters qua đúng Context.
11. Undeploy WAR an toàn, kiểm tra application cleanup.
12. Ghi nhận classloader/Context path/Connector owner.

Ví dụ HTTP test:

~~~bash
curl --fail-with-body --show-error \
  "http://127.0.0.1:8080/shop/hello"
~~~

Lệnh dùng HTTP loopback chỉ để học. Production public traffic phải theo chính sách HTTPS/TLS và proxy.

## 39. Thực hành C: kiểm tra executable WAR chạy kép

**Mục tiêu:** cùng artifact WAR chạy qua Boot launcher hoặc external Tomcat, không đánh đồng hai modes.

1. Giữ `SpringBootServletInitializer` và `main()` trong cùng Application class.
2. Build executable WAR bằng Spring Boot plugin với Tomcat dependency `provided`.
3. Chạy `java -jar ...war --server.port=9091` trong một môi trường staging.
4. Gọi `/hello` qua embedded Context.
5. Dừng process để giải phóng tài nguyên.
6. Deploy **chính artifact WAR đó** lên external Tomcat staging được cấp quyền.
7. Gọi `/shop/hello` theo Context path external deployment.
8. So sánh classpath, Tomcat version, process owner, port/config sources và logs.
9. Thử security filter, session cookie, TLS/proxy và JNDI DataSource trên cả hai.
10. Kết luận chức năng nào dùng chung và chức năng nào phụ thuộc cách chạy.

Đặc biệt: **tính “dual executable” chỉ được xác nhận sau khi hai bài thử đều thành công**. Bản WAR deploy được không tự chứng minh nó có Boot launcher, và WAR chạy trực tiếp không bảo đảm deploy external không xung đột Servlet API.

## 40. Troubleshooting: ứng dụng không khởi động hoặc bị 404

| Triệu chứng | Khả năng thường gặp | Hướng điều tra |
|---|---|---|
| `java -jar app.jar` không có Main-Class | Không repackage đúng plugin/manifest | `jar tf`, manifest, build plugin config |
| WAR không chạy bằng `java -jar` | WAR truyền thống, thiếu Boot launcher/provided libs | Kiểm tra `WEB-INF/lib-provided` và manifest |
| Tomcat ngoài báo deployment failure | Servlet namespace/JDK/classloader không tương thích | Startup logs, Tomcat/JDK/support matrix |
| `ClassNotFoundException: javax.servlet...` | Boot/framework và Tomcat dùng namespace khác | Migrate hoặc chọn runtime tương thích |
| `ClassNotFoundException: jakarta.servlet...` | Runtime/API cũ hoặc dependency sai scope | Effective dependency tree và container version |
| `NoSuchMethodError` | Servlet/Spring/Tomcat JAR conflicts | Classloader ownership, version alignment |
| JAR chạy được nhưng WAR 404 | Context path hoặc Servlet bootstrap sai | `SpringBootServletInitializer`, WAR name |
| Controller trả 404 ở root | WAR deployed dưới `/shop` | Gọi `/shop/hello` và kiểm tra Host |
| Cổng WAR không đổi theo `server.port` | External Connector sở hữu cổng | `server.xml`, platform config |
| JNDI `NameNotFoundException` | Resource chỉ có trong môi trường khác | Context Resource, naming setup |
| JSP 500/404 | Jasper/TLD/resources sai vị trí/version | WAR layout, JSP compiler logs |
| Spring Security filter không chạy | Filter registration/URL mapping | External HTTP security tests |
| Nhiều bộ scheduler cùng chạy | WAR được deploy hai Context hoặc listeners trùng | Context list, startup logs |
| Tomcat chạy nhưng WAR failed | Process check quá nông | Context deployment/readiness |
| Restart WAR làm mất login | Local session state/compatibility | Session strategy/affinity, rolling plan |
| Thread/metaspace tăng sau redeploy | Background threads/classloader leak | Tomcat logs, thread dump/JFR |
| Redirect http thay vì https | Proxy headers/trust/scheme sai | RemoteIpValve, trusted proxy config |
| Metrics trống trên WAR | Actuator path/exposure/mgmt port sai | Context path và endpoint security |

**Quy trình chẩn đoán:** xác định artifact type → Tomcat/JDK versions → startup/bootstrap → Context/Host mapping → HTTP endpoint → dependencies/security filters → metrics. Đừng giải quyết bằng cách đưa thêm Servlet API JAR vào mọi thư mục.

## 41. Troubleshooting: lỗi tài nguyên và bảo mật trong production

Một số vấn đề chỉ xuất hiện khi triển khai ngoài:

**Connection pool tăng đột biến:** Tomcat ngoài có nhiều Context hoặc duplicated WAR deployment, mỗi app tạo JDBC pool riêng. Xem JNDI/app-managed datasource và tính tổng connection budget.

**Classloader leak khi redeploy:** scheduler/executor, JDBC driver, ThreadLocal hoặc static callback của WAR cũ còn giữ classes; heap/metaspace tăng qua từng lần redeploy. Kiểm tra shutdown cleanup và Tomcat memory leak warnings.

**Bảo mật khác giữa môi trường:** embedded chạy trên loopback, external nằm sau reverse proxy; nếu không phân biệt trusted forwarded headers, có thể tạo redirect/cookie hoặc IP auditing sai.

**Runtime patch drift:** artifact WAR cập nhật Spring Boot dependencies nhưng external Tomcat vẫn chạy một bản lỗi bảo mật; hoặc external đã nâng Tomcat nhưng WAR còn thư viện Spring cũ. Cần hai inventory độc lập.

**Cùng process nhiều WAR:** một heap dump có thể chứa dữ liệu nhiều app; khả năng giám sát và phân quyền diagnostic phải theo shared JVM threat model.

**Ứng dụng chậm sau migrate:** so sánh thread pool/CPU limits/GC/Context initialization, Servlet filters và JDBC pools. Không khẳng định “WAR chậm hơn JAR” khi không có benchmark cùng điều kiện.

## 42. Cách chọn JAR hay WAR theo bối cảnh

| Bối cảnh | Cách thường phù hợp | Điều kiện |
|---|---|---|
| Microservice Spring Boot có image/version riêng | Executable JAR | Team quản lý embedded Tomcat version, config và patches |
| Platform đã chuẩn hóa external Tomcat và WAR deployment | Deployable WAR | JDK/Servlet namespace tương thích, app initializer đúng |
| Cần chạy cả môi trường độc lập và container ngoài | Executable WAR | Test cả hai mode, quản lý provided libs và config khác biệt |
| Legacy WAR nhiều JSP/JNDI/Realm customizations | Có thể giữ WAR external | Kiểm kê runtime assumptions và migration cost |
| Muốn release app độc lập, ít shared failure domain | Thường executable JAR/service-per-JVM | Đánh đổi thêm JVM/operational overhead |
| Muốn platform owner quản lý TLS/Connector/threads tập trung | External Tomcat hoặc managed proxy/runtime | Trách nhiệm phối hợp rõ |
| Autoscaling theo service | Executable JAR/embedded thường thuận tiện | Session strategy và DB connection budget phải phù hợp |
| Một JVM phải host nhiều Context theo policy | External Tomcat có thể thuận tiện | Cần kiểm soát shared resource interference |

Không có lựa chọn luôn tốt nhất. **Chọn dựa trên ownership, SLO, deployment pipeline, compatibility, isolation, bảo mật và cách xử lý sự cố**, thay vì chỉ dựa vào phần mở rộng artifact.

## 43. Checklist production trước khi phát hành

- [ ] Đã xác định rõ mục tiêu: executable JAR, external WAR hay executable WAR hai chế độ.
- [ ] Spring Boot, Servlet/Jakarta API, JDK và Tomcat versions tương thích.
- [ ] Đã chọn bản Spring Boot/Tomcat còn được hỗ trợ và phê duyệt, không giữ demo version.
- [ ] WAR có `SpringBootServletInitializer` và ứng dụng có bootstrap đúng.
- [ ] `spring-boot-starter-tomcat` có `provided`/`providedRuntime` nếu target external Tomcat.
- [ ] Đã kiểm tra WAR `WEB-INF/classes`, `WEB-INF/lib` và `WEB-INF/lib-provided` khi cần dual executable.
- [ ] Không nhầm Boot executable JAR `BOOT-INF` với deployable WAR `WEB-INF`.
- [ ] Không đóng gói Servlet API/Tomcat runtime trùng với external container sai scope.
- [ ] Đã xác định ai sở hữu HTTP port, Connector threads, TLS, proxy headers và Context path.
- [ ] Embedded Spring Boot properties không bị dùng sai để chỉnh external Connector.
- [ ] JNDI/DataSource, JDBC driver và connection pools được thiết kế/kiểm tra đúng.
- [ ] Không tạo hai app instances/Context cùng WAR ngoài dự kiến.
- [ ] Session cookies, authentication, CSRF và authorization được test qua external URLs.
- [ ] Có chiến lược session continuity khi rolling deploy/failover.
- [ ] Actuator liveness/readiness được cấu hình và bảo vệ đúng Context/Host.
- [ ] Logs, JVM GC/JFR, Tomcat JMX và HTTP SLI có nơi thu thập rõ ràng.
- [ ] JSP/WebSocket/static resources/multipart uploads đã được thử nếu dùng.
- [ ] Graceful shutdown/drain, request inflight và resource cleanup đã được kiểm thử.
- [ ] Tomcat/JDK security patch ownership rõ cho embedded và external mode.
- [ ] Có SBOM/dependency scan cho artifact và runtime image/server riêng.
- [ ] Build, tests, deploy và rollback được tự động hóa, không phụ thuộc manual hot copy.
- [ ] Có canary và smoke tests qua đúng URL theo artifact được promote.
- [ ] Đã thử rollback với DB schema và session compatibility trong rolling window.
- [ ] Đã ghi runbook chẩn đoán lỗi classloading, 404, port/TLS và startup failure.
- [ ] Có bằng chứng integration tests trên **đúng topology runtime** dự kiến.

**Kết luận:** Với Spring Boot trên Servlet stack, **executable JAR** ghép ứng dụng và embedded Tomcat thành một đơn vị khởi chạy bằng `java -jar`; **WAR triển khai lên Tomcat ngoài** để external Catalina quản lý Connector, Context và vòng đời server; **executable WAR** có thể hỗ trợ cả hai nếu bootstrap, repackaging và dependency `provided` được cấu hình đúng. Khác biệt không chỉ nằm ở tên file: nó quyết định **ai sở hữu Tomcat runtime, classloader, HTTP port, TLS, session và quy trình vá bảo mật**. Tạo artifact đúng, kiểm tra API compatibility, kiểm thử HTTP thật ở từng chế độ và quản lý ownership minh bạch là nền tảng để triển khai Spring Boot/Tomcat an toàn, ổn định trong production.





