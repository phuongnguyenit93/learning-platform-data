# Triển khai ứng dụng Spring Boot theo JAR và WAR trên Apache Tomcat

Spring Boot hỗ trợ hai cách chạy ứng dụng web phổ biến: executable JAR với servlet container nhúng, hoặc WAR được triển khai trên Apache Tomcat cài đặt độc lập. Cả hai đều phục vụ HTTP request, nhưng khác nhau ở nơi khởi động Tomcat, trách nhiệm quản lý runtime, cấu hình connector và vòng đời ứng dụng.

Bài thực hành này tạo một ứng dụng Spring Boot MVC nhỏ, chạy bằng JAR, sau đó chuyển sang WAR để triển khai trên Tomcat bên ngoài. Người học sẽ cấu hình Maven hoặc Gradle, kiểm tra artifact, deploy, xác minh endpoint và xử lý các lỗi thường gặp.

## 1. Hiểu hai mô hình chạy

### 1.1. Executable JAR với Tomcat nhúng

Khi project sử dụng `spring-boot-starter-web`, Spring Boot thường kéo theo Tomcat nhúng làm servlet container mặc định. Plugin Spring Boot đóng gói ứng dụng, dependency và Boot loader thành JAR có thể chạy trực tiếp:

~~~text
java -jar application.jar
        |
        v
Spring Boot launcher
        |
        v
Spring Application
        |
        +---- Spring MVC / DispatcherServlet
        |
        +---- Embedded Tomcat
                    |
                    +---- Connector
                    +---- Servlet engine
                    +---- HTTP request
~~~

Tomcat được tạo và quản lý bên trong tiến trình ứng dụng. Khi chạy `java -jar`, ứng dụng khởi động Spring context, tạo embedded server và mở cổng HTTP đã cấu hình. Khi tiến trình Java dừng, Tomcat nhúng cũng dừng theo.

Mô hình này phù hợp với ứng dụng đóng gói độc lập, triển khai container hoặc môi trường mà mỗi dịch vụ quản lý vòng đời riêng. Đội ứng dụng kiểm soát phiên bản embedded Tomcat thông qua dependency của Spring Boot.

### 1.2. WAR trên Tomcat bên ngoài

Với WAR, ứng dụng được đóng gói theo cấu trúc web application chuẩn. Một tiến trình Tomcat được cài đặt và khởi động độc lập sẽ nạp WAR:

~~~text
Tomcat service
      |
      v
External Tomcat
      |
      +---- Connector / HTTP port
      |
      +---- Host
              |
              +---- Web application context
                       |
                       +---- SpringBootServletInitializer
                       +---- Spring Application Context
                       +---- Spring MVC / DispatcherServlet
~~~

Tomcat bên ngoài chịu trách nhiệm connector, cổng HTTP/HTTPS, thread pool, classloader web application và việc deploy/undeploy WAR. Spring Boot khởi tạo Spring context bên trong servlet context do Tomcat cung cấp.

Mô hình này phù hợp khi tổ chức vận hành chuẩn hóa Tomcat dùng chung, quản lý ứng dụng qua quy trình deploy WAR hoặc tích hợp tài nguyên container như JNDI. Phiên bản Tomcat bên ngoài phải tương thích với Java, Servlet API và Spring Boot của ứng dụng.

### 1.3. So sánh JAR và WAR

| Tiêu chí | Executable JAR | WAR trên Tomcat bên ngoài |
|---|---|---|
| Servlet container | Tomcat nhúng trong ứng dụng | Tomcat cài đặt độc lập |
| Khởi động | `java -jar app.jar` | Khởi động Tomcat service |
| Cổng HTTP | Cấu hình trong Spring Boot | Cấu hình connector Tomcat |
| Đóng gói | JAR có Boot loader và dependency | WAR có `WEB-INF`, classes và libraries |
| Nâng cấp Tomcat | Qua dependency và build lại ứng dụng | Quản lý phiên bản Tomcat bên ngoài |
| Vòng đời | Ứng dụng sở hữu tiến trình server | Tomcat quản lý vòng đời web application |
| Triển khai | Copy artifact và restart service/container | Deploy WAR vào Host/context |
| Cô lập | Thường một tiến trình/container mỗi ứng dụng | Có thể nhiều ứng dụng trên một Tomcat |
| Tài nguyên | Chủ yếu qua application config/env | Có thể kết hợp Tomcat context và JNDI |

Không có lựa chọn tốt nhất cho mọi hệ thống. Hãy chọn dựa trên cách tổ chức vận hành, yêu cầu cô lập, khả năng quản lý runtime và nền tảng triển khai hiện có.

## 2. Chuẩn bị project Spring Boot

Giả sử project có tên `tomcat-practice`, dùng Spring MVC và hai endpoint kiểm tra health/version. Có thể tạo project từ Spring Initializr hoặc cấu hình project hiện có. Bài thực hành dùng Maven làm ví dụ chính và cung cấp cấu hình Gradle tương đương.

Cấu trúc mã nguồn tối thiểu:

~~~text
tomcat-practice/
  pom.xml
  src/
    main/
      java/
        com/example/tomcatpractice/
          TomcatPracticeApplication.java
          HealthController.java
      resources/
        application.properties
~~~

Class khởi động:

~~~java
package com.example.tomcatpractice;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class TomcatPracticeApplication {

    public static void main(String[] args) {
        SpringApplication.run(TomcatPracticeApplication.class, args);
    }
}
~~~

Controller:

~~~java
package com.example.tomcatpractice;

import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class HealthController {

    @GetMapping("/api/health")
    public Map<String, String> health() {
        return Map.of("status", "UP", "application", "tomcat-practice");
    }

    @GetMapping("/api/version")
    public Map<String, String> version() {
        return Map.of("application", "tomcat-practice", "version", "1.0.0");
    }
}
~~~

Các endpoint trên chỉ phục vụ minh họa. Trong production, readiness nên phản ánh trạng thái dependency quan trọng theo thiết kế ứng dụng; liveness nên tránh phụ thuộc vào một dịch vụ ngoài có thể tạm thời mất kết nối.

### 2.1. Chọn phiên bản Java, Spring Boot và Tomcat tương thích

Trước khi build, xác định phiên bản Java và Spring Boot của project. Spring Boot quy định Java tối thiểu và các servlet container tương thích cho từng nhánh phát hành. Hãy đối chiếu tài liệu yêu cầu hệ thống của đúng nhánh Spring Boot đang dùng.

Với WAR triển khai trên Tomcat ngoài, đặc biệt kiểm tra namespace Servlet:

- Tomcat 9 sử dụng Java EE Servlet API với namespace `javax.servlet`.
- Tomcat 10 trở lên sử dụng Jakarta Servlet API với namespace `jakarta.servlet`.
- Các nhánh Spring Boot 2.x và 3.x khác nhau đáng kể về namespace và yêu cầu nền tảng. Ứng dụng Spring Boot 3 sử dụng Jakarta EE APIs; không thể chỉ đổi tên WAR để chạy ứng dụng đó trên container chỉ hỗ trợ `javax.servlet`.

Phiên bản embedded Tomcat do dependency management của Spring Boot lựa chọn không chứng minh rằng bất kỳ Tomcat ngoài nào cũng tương thích. Xác minh phiên bản container bên ngoài theo tài liệu tương thích của Spring Boot và Servlet API.

## 3. Đóng gói và chạy theo JAR

### 3.1. Cấu hình Maven cho executable JAR

Với JAR, project có thể dùng packaging mặc định là `jar`. Ví dụ phần cấu hình chính trong `pom.xml`:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.x.y</version>
        <relativePath/>
    </parent>

    <groupId>com.example</groupId>
    <artifactId>tomcat-practice</artifactId>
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

`3.x.y` là placeholder; thay bằng phiên bản Spring Boot được project lựa chọn và hỗ trợ. `spring-boot-starter-web` cung cấp Spring MVC và embedded servlet container mặc định. Spring Boot Maven Plugin repackages artifact thành JAR chạy được bằng `java -jar`.

### 3.2. Build và chạy

Trên Linux hoặc macOS:

~~~bash
./mvnw clean package
java -jar target/tomcat-practice-1.0.0.jar
~~~

Trên Windows:

~~~powershell
.\mvnw.cmd clean package
java -jar .\target\tomcat-practice-1.0.0.jar
~~~

Nếu project không có Maven Wrapper, dùng Maven đã cài đặt bằng lệnh `mvn clean package`.

Kiểm tra endpoint:

~~~bash
curl -i http://localhost:8080/api/health
curl -i http://localhost:8080/api/version
~~~

Ứng dụng web Spring Boot thường dùng cổng 8080 nếu không có cấu hình khác. Có thể thay cổng bằng tham số lúc chạy:

~~~bash
java -jar target/tomcat-practice-1.0.0.jar --server.port=9090
~~~

Hoặc dùng biến môi trường:

~~~bash
SERVER_PORT=9090 java -jar target/tomcat-practice-1.0.0.jar
~~~

Trên PowerShell:

~~~powershell
$env:SERVER_PORT = "9090"
java -jar .\target\tomcat-practice-1.0.0.jar
~~~

Khi chạy JAR, các thuộc tính `server.port`, `server.ssl.*` và `server.tomcat.*` có thể điều khiển embedded server theo phiên bản Spring Boot. Hãy đọc cấu hình của phiên bản đang dùng trước khi áp dụng.

### 3.3. Quan sát Tomcat nhúng

Khi ứng dụng khởi động, log Spring Boot cho biết embedded Tomcat đã khởi chạy và cổng đang lắng nghe. Nếu cổng bị chiếm, ứng dụng thường không thể bind và quá trình startup thất bại.

Theo dõi log khởi tạo Spring context, cổng thực tế, request thành công/lỗi, CPU, heap, GC, thread và thời gian phản hồi. JAR có thể được quản lý bằng systemd, Windows Service wrapper, Docker hoặc nền tảng điều phối container. Trong production, cấu hình restart policy, log, health check, giới hạn CPU/memory và graceful shutdown theo nền tảng.

## 4. Chuyển project sang WAR để deploy trên Tomcat ngoài

Để Spring Boot chạy trong servlet container bên ngoài, cần chuẩn bị cả cấu hình đóng gói và class khởi tạo servlet.

### 4.1. Thay đổi Maven packaging và dependency

Đổi packaging thành `war` và đánh dấu Tomcat starter là `provided`:

~~~xml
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
~~~

Các dependency còn lại của ứng dụng vẫn khai báo theo nhu cầu. Nếu dùng Spring Boot parent, plugin `spring-boot-maven-plugin` tiếp tục được dùng để repackaging WAR có thể chạy độc lập khi phù hợp.

`provided` biểu thị servlet container được cung cấp bởi môi trường triển khai. Tomcat ngoài đã có API và implementation container cần thiết. Không đóng gói thêm một bộ Tomcat thông thường vào `WEB-INF/lib` khiến ứng dụng mang theo lớp container xung đột với Tomcat đang chạy.

Spring Boot có cơ chế tạo executable WAR. Dependency ở scope `provided` có thể được đặt trong `WEB-INF/lib-provided` để Boot loader sử dụng khi chạy WAR độc lập; servlet container bên ngoài không nạp thư mục này như dependency ứng dụng thông thường.

### 4.2. Kế thừa SpringBootServletInitializer

Class main cần hỗ trợ khởi tạo từ servlet container:

~~~java
package com.example.tomcatpractice;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;

@SpringBootApplication
public class TomcatPracticeApplication extends SpringBootServletInitializer {

    @Override
    protected SpringApplicationBuilder configure(
            SpringApplicationBuilder application) {
        return application.sources(TomcatPracticeApplication.class);
    }

    public static void main(String[] args) {
        SpringApplication.run(TomcatPracticeApplication.class, args);
    }
}
~~~

`SpringBootServletInitializer` cho phép servlet container khởi tạo Spring Application Context khi deploy WAR. Phương thức `configure` khai báo nguồn cấu hình chính của ứng dụng. Phương thức `main` vẫn được giữ để WAR có thể chạy độc lập với Boot loader nếu plugin đã đóng gói executable WAR.

Nếu thiếu initializer phù hợp, WAR có thể được Tomcat nhận diện nhưng Spring context không khởi động như mong đợi. Kiểm tra log deploy và xác nhận ứng dụng thực sự được khởi tạo.

### 4.3. Build WAR bằng Maven

Chạy:

~~~bash
./mvnw clean package
~~~

Artifact thường nằm tại:

~~~text
target/tomcat-practice-1.0.0.war
~~~

Kiểm tra nội dung WAR:

~~~bash
jar tf target/tomcat-practice-1.0.0.war
~~~

Một WAR web application thường có cấu trúc tương tự:

~~~text
WEB-INF/
  classes/
    com/example/tomcatpractice/
  lib/
    spring-*.jar
    ...
  lib-provided/
    spring-boot-loader-*.jar
    tomcat-*.jar
  web.xml (có thể không có)
~~~

Cấu trúc thực tế phụ thuộc plugin, phiên bản và dependency. Class ứng dụng cần nằm trong `WEB-INF/classes`, thư viện cần thiết nằm trong vùng dependency phù hợp và không có servlet container implementation không mong muốn bị đóng gói như thư viện ứng dụng.

### 4.4. Cấu hình Gradle tương đương

Nếu project dùng Gradle, bật plugin `war` và khai báo Tomcat là `providedRuntime`:

~~~groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '3.x.y'
    id 'io.spring.dependency-management' version '1.x.y'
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
}
~~~

Các version trong ví dụ là placeholder và cần thay bằng các phiên bản tương thích. Với Spring Boot Gradle Plugin, task `bootWar` tạo executable WAR. Task `war` tạo WAR theo cấu hình Gradle thông thường; chọn task phù hợp với mục tiêu triển khai và kiểm tra artifact thực tế.

Build bằng:

~~~bash
./gradlew clean bootWar
~~~

Artifact thường nằm trong `build/libs`. Kiểm tra bằng:

~~~bash
jar tf build/libs/tomcat-practice-1.0.0.war
~~~

Khi chuyển từ JAR sang WAR, xác nhận build không loại bỏ `SpringBootServletInitializer`, không khai báo duplicate Tomcat implementation và artifact đúng là WAR của module cần triển khai.

## 5. Cài đặt và cấu hình Tomcat bên ngoài

### 5.1. Chuẩn bị runtime

Cài JDK tương thích với phiên bản Tomcat và Spring Boot. Trong mô hình tách binary và instance:

- `CATALINA_HOME` trỏ đến thư mục binary Tomcat.
- `CATALINA_BASE` trỏ đến thư mục cấu hình và dữ liệu của instance.

Ví dụ trên Linux:

~~~bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/app-instance
~~~

Trên Windows PowerShell:

~~~powershell
$env:CATALINA_HOME = "C:\Tomcat"
$env:CATALINA_BASE = "D:\TomcatInstances\App"
~~~

Mỗi instance cần port, thư mục log, temp, work và webapps riêng.

### 5.2. Kiểm tra connector và cổng

Tomcat bên ngoài quản lý HTTP connector trong `conf/server.xml` của `CATALINA_BASE`. Ví dụ connector HTTP cơ bản:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

Đây chỉ là cấu hình tối giản. Trước khi dùng production, rà soát TLS, proxy, giới hạn request, thread pool, timeout và thuộc tính phù hợp phiên bản Tomcat. Không mở cổng quản trị hoặc cổng ứng dụng ra phạm vi mạng rộng hơn yêu cầu.

Khi deploy WAR vào Tomcat ngoài, cổng HTTP do connector Tomcat quyết định. Thuộc tính `server.port` của Spring Boot chủ yếu điều khiển embedded server; nó không thay thế cấu hình connector của container bên ngoài.

### 5.3. Logging và quyền truy cập

Tài khoản chạy Tomcat cần quyền đọc WAR và cấu hình, ghi vào log, temp, work và những thư mục ứng dụng thực sự cần ghi. Không chạy Tomcat bằng tài khoản có quyền quản trị toàn máy nếu không cần thiết.

Kiểm tra log trong `CATALINA_BASE/logs`, quyền ghi thư mục `temp`/`work`, chính sách rotate/retention, dung lượng đĩa và việc bảo vệ secrets. Không ghi mật khẩu, token hay dữ liệu cá nhân vào log.

## 6. Deploy WAR lên Tomcat

### 6.1. Chép artifact vào webapps

Với cấu hình mặc định và auto-deploy được bật, WAR đặt trong `CATALINA_BASE/webapps` có thể được Tomcat deploy tự động.

Ví dụ trên Linux:

~~~bash
cp target/tomcat-practice-1.0.0.war \
  "$CATALINA_BASE/webapps/tomcat-practice.war"
~~~

Trên Windows:

~~~powershell
Copy-Item -LiteralPath .\target\tomcat-practice-1.0.0.war -Destination "$env:CATALINA_BASE\webapps\tomcat-practice.war"
~~~

Tên file WAR thường quyết định context path mặc định. Với `tomcat-practice.war`, đường dẫn thường là `/tomcat-practice`. WAR tên `ROOT.war` được deploy tại context root `/`. Context path thực tế còn phụ thuộc cấu hình Host và Context Descriptor.

Không giả định ứng dụng nằm tại `/` nếu WAR có tên khác. Đây là nguyên nhân phổ biến khiến người vận hành gọi nhầm URL và nhận 404.

### 6.2. Khởi động hoặc xác nhận Tomcat đang chạy

Có thể chạy foreground để quan sát log trong môi trường thực hành:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" run
~~~

Hoặc khởi động bằng script:

~~~bash
"$CATALINA_HOME/bin/startup.sh"
~~~

Trên Windows:

~~~powershell
& "$env:CATALINA_HOME\bin\startup.bat"
~~~

Nếu Tomcat được cài dưới dạng service, dùng service manager của hệ điều hành để start/stop và xem trạng thái. Không khởi động thêm tiến trình nếu instance đã chạy và đang giữ cùng port.

Theo dõi log để xác nhận Tomcat đã đọc WAR, tạo web application context và khởi tạo Spring Boot thành công. WAR được giải nén chưa có nghĩa ứng dụng đã sẵn sàng.

### 6.3. Kiểm tra endpoint sau deploy

Với WAR tên `tomcat-practice.war`, thử:

~~~bash
curl -i http://localhost:8080/tomcat-practice/api/health
curl -i http://localhost:8080/tomcat-practice/api/version
~~~

Nếu dùng `ROOT.war`, URL tương ứng không có tiền tố `/tomcat-practice`. Kiểm tra HTTP status, JSON, log Spring startup, database/dependency, session/cookie, TLS và metrics JVM/Tomcat.

## 7. Cấu hình ứng dụng trong hai môi trường

### 7.1. Những thuộc tính phụ thuộc embedded server

Trong chế độ JAR, các thuộc tính như `server.port`, `server.address`, `server.ssl.*` và `server.tomcat.*` điều khiển embedded Tomcat theo khả năng của phiên bản Spring Boot.

Trong chế độ WAR trên Tomcat ngoài:

- HTTP/HTTPS port và connector được cấu hình tại Tomcat.
- TLS certificate thường được quản lý bởi Tomcat hoặc reverse proxy.
- Thread pool và connection handling thuộc cấu hình container.
- Context path mặc định thường lấy từ tên WAR hoặc Context Descriptor.
- JVM options được đặt khi khởi động tiến trình Tomcat.

Vì vậy, không nên đưa toàn bộ cấu hình server của mô hình JAR sang WAR rồi kỳ vọng tất cả thuộc tính có tác dụng giống nhau.

### 7.2. Quản lý profile và secrets

Có thể dùng profile Spring để tách cấu hình theo môi trường:

~~~properties
spring.application.name=tomcat-practice
management.endpoints.web.exposure.include=health,info
~~~

File `application-prod.properties` chỉ nên chứa giá trị không nhạy cảm hoặc tham chiếu đến biến môi trường:

~~~properties
spring.datasource.url=${DB_URL}
spring.datasource.username=${DB_USERNAME}
spring.datasource.password=${DB_PASSWORD}
~~~

Thiết lập profile qua biến môi trường:

~~~bash
SPRING_PROFILES_ACTIVE=prod
~~~

Hoặc khi chạy JAR:

~~~bash
java -jar app.jar --spring.profiles.active=prod
~~~

Với Tomcat ngoài, biến môi trường cần có mặt trong môi trường của tiến trình Tomcat. Nếu Tomcat chạy như service, thiết lập biến trong terminal hiện tại có thể không được service kế thừa. Cấu hình qua service environment hoặc `setenv.sh`/`setenv.bat` theo cách triển khai đã chọn.

Không đưa mật khẩu database vào source control, WAR hoặc command line dễ bị ghi vào process list. Dùng secret manager hoặc cơ chế cung cấp secret phù hợp nền tảng.

### 7.3. Dùng JNDI DataSource khi deploy WAR

Ứng dụng trên Tomcat ngoài có thể dùng JNDI resource do container quản lý. Ví dụ trong context descriptor:

~~~xml
<Context>
    <Resource
        name="jdbc/AppDS"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="com.example.jdbc.Driver"
        url="jdbc:vendor://db-host:5432/app"
        username="APP_DB_USER"
        password="INJECTED_SECRET"
        maxActive="30"
        maxIdle="10"
        maxWait="10000" />
</Context>
~~~

Đây là ví dụ minh họa; thay JDBC driver, URL, factory và thuộc tính pool bằng cấu hình đúng với database và phiên bản Tomcat. Không lưu mật khẩu thật trong file được commit hoặc phát hành công khai.

Trong Spring Boot, tham chiếu JNDI resource bằng:

~~~properties
spring.datasource.jndi-name=java:comp/env/jdbc/AppDS
~~~

Bảo đảm resource được tạo trước khi Spring context khởi động và tên JNDI khớp chính xác. Không cấu hình đồng thời datasource JNDI và datasource URL khác nếu không có chủ đích rõ ràng.

## 8. Vòng đời, session và nhiều ứng dụng trên cùng Tomcat

Khi deploy WAR, Tomcat tạo web application context và classloader riêng cho ứng dụng. Khi undeploy, Tomcat dừng context và giải phóng tài nguyên trong khả năng của container. Ứng dụng cần đóng tài nguyên do chính nó tạo ra.

Đối với Spring Boot WAR:

- Đóng executor và scheduler do ứng dụng tự tạo khi context dừng.
- Đóng connection pool do ứng dụng quản lý; nếu DataSource do Tomcat quản lý, không tự đóng resource container ngoài vòng đời được quy định.
- Gỡ listener, MBean hoặc driver được ứng dụng đăng ký.
- Dọn ThreadLocal trên các thread được tái sử dụng.
- Tránh thread nền giữ context classloader sau undeploy.
- Xác minh session và cache có tương thích khi triển khai rolling hay không.

Nếu nhiều ứng dụng dùng chung một Tomcat JVM, một ứng dụng tiêu thụ quá nhiều heap, CPU hoặc thread có thể ảnh hưởng các ứng dụng khác. Cân nhắc tách instance khi yêu cầu cô lập hoặc nâng cấp độc lập. Không dùng chung thư mục `work`, `temp` hay log giữa các instance.

Đối với upload hoặc file cần lưu lâu dài, dùng vị trí lưu trữ ngoài thư mục deploy vì Tomcat có thể xóa thư mục ứng dụng bung từ WAR trong quá trình redeploy.

## 9. Kiểm tra triển khai và xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| WAR deploy nhưng endpoint trả 404 | Context path sai, mapping controller sai hoặc Spring context chưa khởi tạo | Kiểm tra tên WAR, Host/Context và log Spring startup |
| `NoClassDefFoundError` hoặc `ClassNotFoundException` | Thiếu dependency trong WAR hoặc classloader không tìm được class | Kiểm tra `WEB-INF/lib`, dependency scope và log deploy |
| `NoSuchMethodError` hoặc `LinkageError` | Xung đột version thư viện hoặc API không tương thích | Kiểm tra dependency tree, thư viện trong `CATALINA_HOME/lib` và WAR |
| Lỗi `javax.servlet`/`jakarta.servlet` | Namespace Servlet không khớp giữa ứng dụng và Tomcat | Chọn phiên bản Spring Boot/Tomcat tương thích và build lại |
| WAR không khởi tạo Spring | Thiếu hoặc cấu hình sai `SpringBootServletInitializer` | Kiểm tra class main, `configure` và log Context startup |
| Cổng đã bị chiếm | Một Tomcat hoặc tiến trình khác đang lắng nghe | Kiểm tra PID, connector và port trước khi start |
| JAR chạy nhưng WAR lỗi | Khác biệt embedded/external container, dependency scope hoặc cấu hình | Kiểm tra WAR contents, provided dependencies và cấu hình ngoài |
| Không kết nối database | Sai biến môi trường, JNDI name, driver hoặc network | Kiểm tra service environment, resource binding và log datasource |
| TLS hoạt động ở JAR nhưng lỗi ở WAR | TLS được cấu hình ở lớp khác nhau | Kiểm tra connector Tomcat, reverse proxy, certificate chain và hostname |
| Redeploy làm Metaspace tăng | Thread, ThreadLocal hoặc listener giữ classloader cũ | Kiểm tra cảnh báo undeploy, dừng tài nguyên nền và gỡ đăng ký |

### 9.1. Phân tích WAR khi ứng dụng không deploy

Kiểm tra nội dung WAR:

~~~bash
jar tf target/tomcat-practice-1.0.0.war
~~~

Xác nhận class khởi động và controller có trong `WEB-INF/classes`, dependency ứng dụng có trong `WEB-INF/lib`, Tomcat implementation không bị đóng gói nhầm trong vùng library thông thường và `SpringBootServletInitializer` nằm trong class ứng dụng.

Nếu cần kiểm tra dependency Maven:

~~~bash
./mvnw dependency:tree
~~~

Nếu dùng Gradle:

~~~bash
./gradlew dependencies
~~~

Các lệnh này hỗ trợ xác định dependency bị kéo vào và scope tương ứng. Đừng loại bỏ thư viện chỉ dựa trên tên; xác định class nào cần nó và môi trường nào cung cấp class đó.

### 9.2. Phân tích log Tomcat

Kiểm tra log trong `CATALINA_BASE/logs`, đặc biệt log Catalina và log ứng dụng. Tìm exception đầu tiên trong chuỗi lỗi, vì các lỗi tiếp theo có thể chỉ là hậu quả của lần khởi tạo thất bại ban đầu.

Khi gặp lỗi startup:

1. Xác nhận Java executable và phiên bản JDK mà service thực sự dùng.
2. Xác nhận `CATALINA_HOME`, `CATALINA_BASE` và quyền truy cập.
3. Kiểm tra port, connector và cấu hình XML.
4. Kiểm tra WAR và dependency.
5. Kiểm tra profile, biến môi trường, JNDI và kết nối database.
6. Đọc stack trace quanh lỗi đầu tiên.

Trên môi trường thực hành có thể chạy Tomcat foreground để xem log trực tiếp. Trong production, dùng log tập trung và service manager, tránh phụ thuộc vào một terminal tương tác.

## 10. Quay lui và phát hành lại

### 10.1. Rollback WAR

Giữ artifact của phiên bản ổn định và checksum. Khi phiên bản mới lỗi:

1. Đưa instance khỏi load balancer hoặc bật maintenance mode.
2. Drain request đang chạy trong giới hạn đã định.
3. Dừng hoặc undeploy ứng dụng theo quy trình Tomcat.
4. Khôi phục WAR và cấu hình ứng dụng cũ.
5. Kiểm tra quyền file và context path.
6. Deploy lại, xác nhận Spring context và readiness.
7. Chạy smoke test và theo dõi metrics trước khi đưa instance trở lại.

Không ghi đè WAR trong khi Tomcat đang dùng artifact đó nếu quy trình deploy chưa bảo đảm tính nhất quán. Với hệ thống cần giảm downtime, triển khai nhóm instance mới rồi chuyển traffic thường dễ kiểm soát hơn thay file trên một instance đang phục vụ.

### 10.2. Rollback cấu hình và schema

Nếu thay đổi nằm ở connector, TLS, JNDI hoặc JVM options, khôi phục đúng cấu hình trước đó và restart Tomcat khi thuộc tính yêu cầu restart. Đừng chỉ khôi phục WAR nếu lỗi đến từ cấu hình container.

Nếu phát hành có database migration, xác nhận schema còn tương thích với phiên bản ứng dụng cũ. Ưu tiên migration theo hướng expand-and-contract để hai phiên bản có thể cùng hoạt động trong giai đoạn chuyển tiếp. Không tự động đảo migration có thể làm mất dữ liệu mới.

### 10.3. Kiểm tra sau rollback

Rollback chỉ hoàn tất khi dịch vụ đã trở lại trạng thái ổn định:

- Tomcat và ứng dụng ở đúng phiên bản.
- Health và endpoint nghiệp vụ trả kết quả mong đợi.
- Tỷ lệ lỗi và độ trễ trở về phạm vi baseline.
- Database pool, session và dependency hoạt động bình thường.
- Không còn instance phiên bản lỗi nhận traffic.
- Log và metrics của sự cố được lưu để điều tra nguyên nhân.

## 11. Bài thực hành và tiêu chí hoàn thành

Thực hiện các bài tập trong môi trường local hoặc staging.

### Bài tập A: Chạy executable JAR

1. Tạo project Spring Boot có `spring-boot-starter-web`.
2. Tạo `TomcatPracticeApplication` và `HealthController`.
3. Build JAR bằng Maven hoặc Gradle.
4. Chạy bằng `java -jar`.
5. Gọi `/api/health` và `/api/version`.
6. Đổi port sang 9090 rồi kiểm tra lại.
7. Ghi nhận log embedded Tomcat và PID tiến trình.

### Bài tập B: Chuyển sang WAR

1. Đổi Maven packaging sang `war` hoặc bật Gradle `war`.
2. Đánh dấu Tomcat starter là `provided` hoặc `providedRuntime`.
3. Kế thừa `SpringBootServletInitializer` và override `configure`.
4. Build WAR và kiểm tra cấu trúc `WEB-INF`.
5. Cài Tomcat ngoài tương thích với JDK và Servlet API.
6. Deploy WAR vào `CATALINA_BASE/webapps`.
7. Gọi endpoint theo context path của WAR và kiểm tra log.

### Bài tập C: So sánh hai mô hình

Ghi lại các điểm sau trong cả hai cách chạy:

| Nội dung | JAR | WAR |
|---|---|---|
| Tiến trình khởi động |  |  |
| Cổng HTTP lấy từ đâu |  |  |
| Phiên bản Tomcat được quản lý ở đâu |  |  |
| Cách đặt profile và secrets |  |  |
| Context path |  |  |
| Log startup nằm ở đâu |  |  |
| Cách dừng ứng dụng |  |  |

### Bài tập D: Diễn tập lỗi và khôi phục

- Đổi port để tạo lỗi bind port trong mô hình JAR.
- Gọi sai URL để nhận diện lỗi 404 khi deploy WAR.
- Thử build WAR với dependency scope sai trong branch thực hành và đọc lỗi class loading.
- Khôi phục cấu hình và artifact đúng.
- Xác minh health, log, version và trạng thái Tomcat sau khi sửa.

## 12. Checklist vận hành

Trước khi phát hành Spring Boot JAR hoặc WAR, xác nhận:

- [ ] Đã chọn mô hình JAR hoặc WAR theo kiến trúc vận hành.
- [ ] Java, Spring Boot, Servlet API và Tomcat tương thích.
- [ ] Với WAR, đã cấu hình `SpringBootServletInitializer`.
- [ ] Tomcat starter có scope `provided`/`providedRuntime` khi deploy trên container ngoài.
- [ ] Artifact được build, kiểm tra cấu trúc và lưu checksum.
- [ ] Context path, connector, TLS, profile và biến môi trường được xác định.
- [ ] JNDI/DataSource và secrets được cấu hình theo môi trường.
- [ ] Log, health check, metrics và quyền filesystem đã được kiểm tra.
- [ ] Session, scheduler, thread nền và tài nguyên được dọn đúng vòng đời.
- [ ] Artifact và cấu hình phiên bản trước sẵn sàng để rollback.
- [ ] Đã chạy smoke test và xác minh sau deploy hoặc rollback.

Khi đã nắm được hai cách đóng gói, người vận hành có thể lựa chọn mô hình phù hợp với cách quản lý runtime của hệ thống. Điểm quan trọng khi chuyển từ JAR sang WAR là phân định rõ trách nhiệm: Spring Boot cung cấp ứng dụng và Spring context; Tomcat ngoài cung cấp servlet container, connector và vòng đời deploy. Kiểm tra tương thích, dependency scope, context path và cấu hình container giúp quá trình triển khai ổn định và có thể khôi phục khi gặp lỗi.

