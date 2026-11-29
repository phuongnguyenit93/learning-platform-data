# Đóng gói WAR truyền thống và executable JAR

Ứng dụng web Java có thể được đóng gói theo nhiều cách. Với Apache Tomcat cài độc lập, định dạng triển khai tiêu chuẩn là **WAR (Web Application Archive)**. Một lựa chọn khác là **executable JAR** chứa ứng dụng cùng servlet container nhúng, thường gặp ở Spring Boot. Hai artifact này có thể cùng phục vụ HTTP nhưng có mô hình khởi động, quản lý cấu hình, classloader và vận hành khác nhau.

Điểm cần xác định trước khi build là nơi chịu trách nhiệm khởi động Tomcat:

- Với WAR truyền thống, Tomcat bên ngoài đã chạy và nạp ứng dụng vào một Context.
- Với executable JAR, ứng dụng tự khởi động embedded Tomcat bên trong tiến trình Java.
- Với executable WAR của Spring Boot, cùng một artifact có thể chạy bằng `java -jar` hoặc được triển khai vào servlet container bên ngoài nếu được cấu hình tương thích.

Không phải mọi JAR có `Main-Class` đều là web server. Một JAR chỉ trở thành executable web application khi nó chứa hoặc có thể truy cập servlet container và có bootstrap code khởi động container đó. Tomcat độc lập thông thường nhận WAR; không thể chép một Spring Boot executable JAR vào `webapps` rồi mong Tomcat triển khai như WAR.

## 1. Hai mô hình triển khai

### 1.1. WAR truyền thống trên Tomcat độc lập

Tomcat được cài đặt và khởi động riêng. Ứng dụng được build thành WAR, sau đó triển khai vào Host của Tomcat. Container quản lý Connector, classloader, Context, Servlet, Filter, Listener, session và các tài nguyên được cấu hình ở cấp server.

~~~mermaid
flowchart TD
    O[Operator / deployment pipeline] --> W[orders.war]
    W --> D[Tomcat appBase /webapps]
    T[Tomcat process] --> C[Connector]
    T --> H[Host]
    H --> X[Application Context]
    D --> X
    C --> X
    X --> S[Servlet / Filter / application]
    U[Client] --> C
~~~

Trong mô hình này, WAR không tự mang theo Tomcat runtime. Máy chủ hoặc nền tảng triển khai cung cấp Tomcat và Java runtime. Nhiều WAR có thể chạy trong cùng một Tomcat instance, mỗi ứng dụng có Context và webapp classloader riêng.

### 1.2. Executable JAR với embedded Tomcat

Với executable JAR, ứng dụng đóng gói class, thư viện ứng dụng, thư viện Spring Boot và embedded servlet container vào một artifact. Lệnh `java -jar` chạy bootstrap class; ứng dụng khởi tạo embedded Tomcat và mở cổng HTTP theo cấu hình.

~~~mermaid
flowchart TD
    O[Operator / deployment pipeline] --> J[orders-app.jar]
    J --> JVM[Java process]
    JVM --> B[Application bootstrap]
    B --> E[Embedded Tomcat]
    E --> C[Connector]
    C --> S[Servlet / Filter / application]
    U[Client] --> C
~~~

Trong mô hình này, mỗi ứng dụng thường có một tiến trình Java và một embedded container. Ứng dụng tự quản lý lifecycle của container nhúng; hệ điều hành hoặc orchestrator giám sát tiến trình JAR.

### 1.3. Executable WAR

Spring Boot hỗ trợ tạo executable WAR. Artifact vẫn có đuôi `.war`, có thể chạy bằng `java -jar`, đồng thời có thể triển khai vào servlet container bên ngoài nếu ứng dụng và dependency được cấu hình đúng. Các dependency của embedded container có thể được đặt trong `WEB-INF/lib-provided` để bootstrap của Spring Boot dùng được khi chạy độc lập, trong khi servlet container bên ngoài không nạp chúng như thư viện ứng dụng thông thường.

Đây là trường hợp đặc biệt của Spring Boot. Một WAR truyền thống không tự động chạy được bằng `java -jar`; một executable WAR cũng không đảm bảo tương thích với mọi phiên bản Tomcat bên ngoài.

## 2. Cấu trúc WAR truyền thống

WAR là archive ZIP có cấu trúc theo Servlet specification. Ví dụ:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── META-INF/
│   └── MANIFEST.MF
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/orders/
    │       ├── OrderServlet.class
    │       └── OrderService.class
    └── lib/
        ├── orders-domain.jar
        ├── json-library.jar
        └── logging-library.jar
~~~

Vai trò các thành phần:

| Thành phần | Ý nghĩa |
|---|---|
| Tài nguyên ở gốc WAR | Nội dung có thể được phục vụ như static resource nếu không bị quy tắc bảo vệ chặn |
| `META-INF/` | Metadata archive và Context descriptor nếu ứng dụng đóng gói `META-INF/context.xml` |
| `WEB-INF/web.xml` | Deployment descriptor của ứng dụng |
| `WEB-INF/classes/` | Class và resource của ứng dụng |
| `WEB-INF/lib/` | JAR dependency riêng của web application |
| `WEB-INF/tags/` | Tag files của JSP nếu ứng dụng sử dụng |

Nội dung bên trong `WEB-INF` không được client truy cập trực tiếp qua URL. Tomcat dùng thư mục này để nạp class, thư viện và cấu hình web.

`web.xml` có thể không cần thiết nếu ứng dụng dùng annotation hoặc cơ chế đăng ký component phù hợp. Tuy nhiên, dependency và namespace Servlet vẫn phải tương thích với Tomcat mục tiêu.

## 3. Build WAR truyền thống

### 3.1. Chọn Servlet API đúng với Tomcat

Ứng dụng phải được biên dịch theo Servlet API mà Tomcat cung cấp. Ví dụ, Tomcat 9 thuộc thế hệ `javax.servlet`, trong khi Tomcat 10 trở lên dùng namespace `jakarta.servlet`. Không đóng gói Servlet API vào WAR như thư viện runtime thông thường; khai báo dependency ở phạm vi `provided` để compiler có API nhưng container cung cấp lúc chạy.

Ví dụ dependency Maven cho ứng dụng Jakarta Servlet:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Phiên bản 6.0.0 là ví dụ cho runtime hỗ trợ Jakarta Servlet 6.0. Hãy đối chiếu bảng tương thích của đúng nhánh Tomcat và phiên bản Java trước khi chọn dependency. Ứng dụng nhắm Tomcat 9 cần dùng Servlet API `javax` tương ứng, không thể chỉ đổi tên import mà giữ nguyên dependency.

### 3.2. Cấu hình Maven

Với một ứng dụng Servlet/Jakarta Servlet thông thường, Maven có thể dùng packaging `war`:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>orders</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <finalName>orders</finalName>
        <plugins>
            <plugin>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Các phiên bản plugin và API trong ví dụ cần được điều chỉnh theo toolchain của dự án. Chạy:

~~~bash
mvn clean package
~~~

Artifact thường được tạo tại:

~~~text
target/orders.war
~~~

Nếu dự án dùng framework như Spring MVC, thêm dependency framework và plugin build tương ứng. Không đưa Tomcat embedded vào WAR truyền thống nếu mục tiêu là để Tomcat cài độc lập cung cấp servlet container, trừ khi có chủ đích đóng gói executable WAR.

### 3.3. Cấu hình Gradle

Với Gradle Groovy DSL:

~~~groovy
plugins {
    id 'java'
    id 'war'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    providedCompile 'jakarta.servlet:jakarta.servlet-api:6.0.0'
}
~~~

Build:

~~~bash
./gradlew clean war
~~~

Artifact thường nằm trong `build/libs/`. Với Gradle, cấu hình `providedCompile`/`providedRuntime` tùy dependency và plugin được dùng; kiểm tra cấu hình War plugin của phiên bản Gradle hiện tại. Servlet API cần có trên compile classpath nhưng không được đóng gói như dependency runtime của ứng dụng.

## 4. Triển khai WAR vào Tomcat

### 4.1. Xác định appBase và context path

Host trong Tomcat có thuộc tính `appBase`, thường là `webapps` trong CATALINA_BASE. Khi đặt `orders.war` vào appBase, Tomcat có thể triển khai ứng dụng với context path `/orders` theo quy tắc deploy.

Một số tên thường gặp:

| Tên artifact | Context path thường tương ứng |
|---|---|
| `orders.war` | `/orders` |
| `ROOT.war` | `/` |
| `admin.war` | `/admin` |

Context path còn phụ thuộc cấu hình Host và external Context descriptor. Không nên suy luận URL chỉ từ tên WAR nếu Host có cấu hình deploy đặc biệt.

### 4.2. Triển khai bằng cách copy WAR

Quy trình phổ biến:

1. Build WAR và xác minh artifact.
2. Sao lưu hoặc lưu lại phiên bản đang chạy để rollback.
3. Chuyển WAR vào appBase của đúng Host.
4. Để Host triển khai tự động nếu `autoDeploy`/`deployOnStartup` được bật, hoặc dùng quy trình quản trị đã cấu hình.
5. Theo dõi log deploy và trạng thái Context.
6. Gọi health endpoint và kiểm tra nghiệp vụ sau deploy.

Ví dụ Linux:

~~~bash
cp target/orders.war /opt/tomcat/webapps/orders.war
~~~

Đường dẫn trên chỉ minh họa. Dùng CATALINA_BASE/appBase thực tế, tài khoản triển khai có quyền phù hợp và quy trình phát hành tránh copy file khi Tomcat đang đọc một artifact chưa hoàn tất. Trong pipeline, nên copy sang tên tạm rồi rename nguyên tử trên cùng filesystem nếu phù hợp với nền tảng.

### 4.3. Unpack WAR

Khi `unpackWARs` được bật, Tomcat có thể giải nén WAR thành thư mục ứng dụng bên cạnh archive. Việc này giúp truy cập tài nguyên và class theo cấu trúc thư mục, nhưng cần tính tới dung lượng đĩa và quyền ghi.

Nếu Tomcat triển khai từ WAR, không chỉnh sửa trực tiếp thư mục đã giải nén như một cách cập nhật lâu dài. Khi redeploy, nội dung có thể bị tạo lại từ WAR. Artifact WAR nên được xem là nguồn phát hành bất biến.

### 4.4. Dùng Tomcat Manager

Tomcat Manager có thể triển khai, reload, undeploy và xem trạng thái ứng dụng qua giao diện hoặc text API nếu được cài và bật. Đây là công cụ quản trị nhạy cảm:

- Chỉ bật khi có nhu cầu vận hành.
- Giới hạn quyền user theo role cần thiết.
- Hạn chế truy cập theo mạng/IP hoặc đặt sau kênh quản trị an toàn.
- Dùng HTTPS và secret quản lý đúng cách.
- Không công khai Manager ra Internet.

Không nhúng tài khoản Manager vào script hoặc repository công khai. Với môi trường production, ưu tiên pipeline deploy có xác thực và audit thay vì cho phép truy cập quản trị rộng.

## 5. Executable JAR với Spring Boot và embedded Tomcat

### 5.1. Cấu trúc executable JAR

Một executable JAR của Spring Boot thường có cấu trúc khác JAR Java thông thường:

~~~text
orders-app.jar
├── META-INF/
│   └── MANIFEST.MF
├── org/springframework/boot/loader/
│   └── ...
└── BOOT-INF/
    ├── classes/
    │   ├── com/example/orders/OrdersApplication.class
    │   └── application.yml
    └── lib/
        ├── spring-boot-*.jar
        ├── spring-webmvc-*.jar
        ├── tomcat-embed-core-*.jar
        └── other-dependencies.jar
~~~

Các class ứng dụng nằm trong `BOOT-INF/classes`; dependency nằm trong `BOOT-INF/lib`. Boot loader đọc manifest và khởi chạy ứng dụng với classloader phù hợp. Cấu trúc chính xác của loader và manifest có thể khác giữa các thế hệ Spring Boot.

### 5.2. Khai báo ứng dụng

Ví dụ Spring Boot:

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

Với dependency `spring-boot-starter-web`, Spring Boot thường đưa embedded Tomcat vào runtime mặc định, trừ khi dự án thay thế hoặc loại bỏ starter đó. Khi `SpringApplication.run()` thực thi, ứng dụng tạo embedded web server và khởi động Connector theo cấu hình.

### 5.3. Maven tạo executable JAR

Ví dụ phần chính của pom.xml:

~~~xml
<packaging>jar</packaging>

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
~~~

Khi dùng Spring Boot parent hoặc quản lý plugin đúng cách, goal `repackage` được gắn vào package lifecycle để tạo executable archive. Chạy:

~~~bash
mvn clean package
java -jar target/orders-1.0.0.jar
~~~

Tên file thực tế phụ thuộc `artifactId`, `version` và `finalName`. Nếu dự án không dùng Spring Boot parent, cần cấu hình execution của plugin để chạy goal `repackage`; chỉ khai báo plugin mà không thực thi repackage có thể tạo JAR thường không có Boot loader.

### 5.4. Gradle tạo executable JAR

Với Spring Boot Gradle plugin, task `bootJar` tạo executable JAR:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
~~~

Build và chạy:

~~~bash
./gradlew clean bootJar
java -jar build/libs/orders-1.0.0.jar
~~~

Thay placeholder bằng phiên bản plugin tương thích với Java và dependency của dự án. Task `bootJar` khác task `jar` thông thường: nó đóng gói dependency và Boot loader theo định dạng executable.

## 6. Tạo WAR cho ứng dụng Spring Boot

Spring Boot có thể chạy trong embedded Tomcat hoặc triển khai vào Tomcat độc lập. Để tạo WAR triển khai bên ngoài, ứng dụng cần bootstrap tương thích với servlet container.

### 6.1. Kế thừa SpringBootServletInitializer

Ví dụ:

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

`main()` phục vụ chế độ chạy độc lập. `configure()` cung cấp nguồn cấu hình khi servlet container bên ngoài khởi tạo ứng dụng. Tên package và class phải khớp dự án; các phiên bản Spring Boot cũ hơn có package bootstrap khác, vì vậy cần kiểm tra tài liệu đúng version.

### 6.2. Maven packaging WAR

Ví dụ:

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

<build>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
        </plugin>
    </plugins>
</build>
~~~

Scope `provided` thể hiện servlet container bên ngoài cung cấp Tomcat khi WAR được triển khai. Spring Boot Maven plugin có thể tạo executable WAR; embedded container dependency được đặt trong `WEB-INF/lib-provided` để dùng khi chạy bằng `java -jar`.

Build:

~~~bash
mvn clean package
~~~

Artifact `.war` cần được kiểm tra cả hai chế độ nếu dự án chủ đích hỗ trợ:

~~~bash
java -jar target/orders-1.0.0.war
~~~

và triển khai vào Tomcat tương thích. Một WAR build thành công không tự bảo đảm hai chế độ đều chạy; cần test cả bootstrap embedded và bootstrap qua servlet container ngoài.

### 6.3. Gradle packaging WAR

Với Spring Boot Gradle plugin:

~~~groovy
plugins {
    id 'java'
    id 'war'
    id 'org.springframework.boot' version '<spring-boot-version>'
    id 'io.spring.dependency-management' version '<dependency-management-version>'
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    providedRuntime 'org.springframework.boot:spring-boot-starter-tomcat'
}
~~~

Build bằng:

~~~bash
./gradlew clean bootWar
~~~

`providedRuntime` đánh dấu embedded Tomcat là dependency được cung cấp bởi container khi deploy ngoài. Spring Boot plugin có thể đưa dependency này vào `WEB-INF/lib-provided` để executable WAR vẫn chạy độc lập. Xác minh task, cấu hình dependency và output của đúng phiên bản Gradle/Spring Boot.

## 7. So sánh WAR truyền thống và executable JAR

| Tiêu chí | WAR trên Tomcat độc lập | Executable JAR với embedded Tomcat |
|---|---|---|
| Artifact | `.war` | Executable `.jar` |
| Ai khởi động Tomcat | Quản trị viên/service manager khởi động Tomcat bên ngoài | Ứng dụng khởi động embedded Tomcat |
| Đơn vị triển khai | Một Context trong Tomcat instance | Một tiến trình Java cho ứng dụng |
| Runtime container | Được cài và quản lý bên ngoài artifact | Được đóng gói cùng dependency của ứng dụng |
| Nhiều ứng dụng trên một process | Có thể deploy nhiều WAR vào một instance | Thông thường mỗi JAR chạy một process |
| Cấu hình cổng | Connector trong server.xml hoặc cơ chế container | application properties/env và cấu hình embedded server |
| Logging/lifecycle | Tích hợp với service Tomcat và CATALINA_BASE | Tích hợp với lifecycle của tiến trình ứng dụng |
| Nâng cấp container | Có thể nâng Tomcat dùng chung, cần kiểm thử tất cả ứng dụng | Nâng dependency embedded Tomcat và build lại từng ứng dụng |
| Cô lập lỗi | Lỗi process Tomcat có thể ảnh hưởng nhiều WAR trong instance | Process ứng dụng thường tách biệt |
| Phù hợp | Môi trường có Tomcat tập trung, quy trình deploy WAR | Container platform, microservice, deploy độc lập |

Không có lựa chọn tốt nhất cho mọi tổ chức. WAR phù hợp khi đơn vị vận hành quản lý Tomcat như nền tảng dùng chung hoặc cần tuân theo mô hình servlet container truyền thống. Executable JAR phù hợp khi mỗi ứng dụng cần tự đóng gói runtime và được triển khai như một service độc lập.

## 8. Cấu hình và tài nguyên khác nhau giữa hai mô hình

### 8.1. WAR trên Tomcat độc lập

Một số cấu hình có thể nằm ngoài WAR:

- Connector, TLS, port và địa chỉ bind trong cấu hình server.
- JNDI DataSource trong Context descriptor hoặc GlobalNamingResources.
- Log configuration ở cấp Tomcat hoặc hệ thống log tập trung.
- Cấu hình Host, context path, deploy và resource mapping.
- Java options và memory flags của tiến trình Tomcat.

Lợi ích là tách artifact ứng dụng khỏi cấu hình hạ tầng. Tuy nhiên, cần quản lý external descriptor và biến môi trường đồng bộ với WAR, tránh để cấu hình drift giữa các node.

### 8.2. Executable JAR

Ứng dụng thường nhận cấu hình qua:

- `application.properties` hoặc `application.yml` cho giá trị mặc định không nhạy cảm.
- Environment variables hoặc command-line arguments cho cấu hình môi trường.
- Secret manager hoặc nền tảng cấp secret cho credential.
- Logging configuration và JVM options của service.
- Cấu hình embedded Tomcat thông qua các thuộc tính Spring Boot hoặc customizer.

Ví dụ:

~~~properties
server.port=8080
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
~~~

Các thuộc tính này thuộc Spring Boot và chỉ có tác dụng khi ứng dụng dùng cấu hình tương ứng. Nếu chạy WAR trong Tomcat bên ngoài, cổng mạng thuộc Connector của Tomcat; `server.port` không thay đổi port của container bên ngoài.

### 8.3. JNDI và DataSource

WAR truyền thống thường sử dụng JNDI resource do Tomcat quản lý. Với executable JAR, ứng dụng có thể cấu hình DataSource trực tiếp qua Spring Boot và connection pool được đóng gói cùng ứng dụng. Spring Boot cũng có thể dùng JNDI nếu được cấu hình rõ, nhưng embedded container không tự có GlobalNamingResources giống một Tomcat server được quản trị độc lập.

Chọn một mô hình quản lý datasource rõ ràng. Tránh vô tình tạo hai pool cho cùng một ứng dụng, ví dụ vừa khai báo JNDI DataSource vừa để framework tự tạo pool từ JDBC URL.

## 9. Classloader và dependency

### 9.1. WAR truyền thống

Tomcat tạo webapp classloader cho từng Context. Class của ứng dụng nằm trong `WEB-INF/classes` và dependency nằm trong `WEB-INF/lib`. Servlet API và các thư viện do container cung cấp thuộc classloader của Tomcat.

Không đóng gói thêm một bản Servlet API hoặc Tomcat implementation vào WAR nếu container đã cung cấp API đó. Hai bản class cùng tên nhưng được nạp từ classloader khác nhau có thể gây lỗi cast, `ClassCastException`, `LinkageError` hoặc `NoSuchMethodError`.

### 9.2. Executable JAR

Executable JAR của Spring Boot dùng Boot loader để nạp class từ `BOOT-INF/classes` và `BOOT-INF/lib`. Embedded Tomcat và các dependency runtime thường nằm trong cùng artifact. Không áp dụng trực tiếp quy tắc `WEB-INF/lib` của WAR cho executable JAR.

### 9.3. Provided dependency

`provided` hoặc `providedRuntime` có nghĩa dependency được kỳ vọng có sẵn ở môi trường chạy ngoài. Nếu đánh dấu sai:

- Thiếu dependency trong WAR có thể khiến ứng dụng không chạy trên Tomcat.
- Đóng gói trùng container API có thể tạo xung đột classloader.
- Executable WAR có thể không chạy độc lập nếu embedded container không được đưa vào vùng `lib-provided` theo quy tắc của plugin.

Sau khi build, kiểm tra nội dung archive thực tế thay vì chỉ đọc POM hoặc build script.

## 10. Tương thích phiên bản Java, Tomcat và Servlet

Trước khi chọn kiểu đóng gói, kiểm tra:

1. Java runtime mà máy chủ cung cấp.
2. Phiên bản Tomcat độc lập hoặc embedded Tomcat.
3. Phiên bản Servlet/Jakarta Servlet mà ứng dụng biên dịch.
4. Namespace `javax.servlet` hay `jakarta.servlet`.
5. Phiên bản Spring Boot và framework tích hợp.
6. JDBC driver, logging provider, agent giám sát và thư viện native.

Tomcat 9 thuộc thế hệ Servlet `javax`; Tomcat 10 trở lên dùng Jakarta namespace. Spring Boot 3 trở lên dùng Jakarta EE APIs; ứng dụng Spring Boot 2 thường thuộc thế hệ `javax`. Không thể triển khai một WAR dùng `jakarta.servlet` lên Tomcat 9 chỉ bằng cách đổi cấu hình Context.

Executable JAR cũng có yêu cầu tương thích Java và embedded Tomcat. Việc JAR chạy được trên máy build không chứng minh runtime production có đúng Java hoặc quyền mở cổng. Kiểm tra Java version, architecture, filesystem, timezone, truststore và biến môi trường trên nền tảng đích.

## 11. Kiểm tra artifact trước khi phát hành

### 11.1. Kiểm tra WAR

Liệt kê archive:

~~~bash
jar tf target/orders.war
~~~

Kiểm tra tối thiểu:

- Có `WEB-INF/classes` hoặc class ứng dụng nằm trong dependency JAR phù hợp.
- Dependency ứng dụng nằm trong `WEB-INF/lib`.
- Không có Servlet API hoặc Tomcat implementation bị đóng gói nhầm.
- `WEB-INF/web.xml`, `META-INF/context.xml` và web fragments đúng vị trí nếu ứng dụng sử dụng.
- Với executable WAR, kiểm tra `WEB-INF/lib-provided` có embedded container dependency như mong đợi.

### 11.2. Kiểm tra executable JAR

Liệt kê:

~~~bash
jar tf target/orders-1.0.0.jar
~~~

Kiểm tra:

- Có `META-INF/MANIFEST.MF` và Main-Class/Start-Class theo Boot loader.
- Có class ứng dụng trong `BOOT-INF/classes`.
- Có thư viện runtime trong `BOOT-INF/lib`.
- Có embedded Tomcat nếu ứng dụng dự kiến dùng Tomcat.
- Không thiếu resource cấu hình bắt buộc hoặc certificate cần thiết.

### 11.3. Xác minh checksum và lưu metadata phát hành

Tính SHA-256 hoặc SHA-512 cho artifact phát hành:

~~~bash
sha256sum target/orders.war
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash .\target\orders.war -Algorithm SHA256
~~~

Lưu checksum, version, commit/build identifier và thời điểm build vào release record. Điều này giúp xác định chính xác artifact đã triển khai và so sánh các node trong môi trường production.

## 12. Smoke test sau khi triển khai

### 12.1. WAR trên Tomcat độc lập

Sau deploy:

1. Kiểm tra log startup/deploy của Host và Context.
2. Xác nhận Context đã khởi động thành công.
3. Kiểm tra URL theo context path, ví dụ `/orders/health`.
4. Kiểm tra JNDI resource và database nếu ứng dụng cần.
5. Kiểm tra session, static resource, filter và authentication.
6. Thực hiện redeploy/restart trong môi trường kiểm thử để xác nhận cleanup.

Ví dụ:

~~~bash
curl -i http://127.0.0.1:8080/orders/health
~~~

### 12.2. Executable JAR

Chạy artifact:

~~~bash
java -jar target/orders-1.0.0.jar
~~~

Sau khi startup:

~~~bash
curl -i http://127.0.0.1:8080/health
~~~

URL thường không có context path `/orders` trừ khi ứng dụng cấu hình `server.servlet.context-path`. Kiểm tra log startup, port, health endpoint, datasource, graceful shutdown và việc tiến trình dừng đúng khi nhận tín hiệu từ service manager/orchestrator.

### 12.3. Test cả hai chế độ với executable WAR

Nếu executable WAR được thiết kế để chạy độc lập và deploy ngoài:

- Chạy `java -jar app.war` và kiểm tra embedded container.
- Deploy cùng WAR vào đúng phiên bản Tomcat ngoài.
- Kiểm tra servlet namespace, bootstrap initializer, dependency scope, JNDI và cấu hình context.
- So sánh endpoint, session, security filter và logging ở hai chế độ.

Hai chế độ có thể dùng cấu hình môi trường khác nhau. Cần bảo đảm ứng dụng không phụ thuộc ngầm vào một JNDI resource chỉ tồn tại ở Tomcat độc lập khi chạy embedded.

## 13. Nâng cấp và rollback

### 13.1. Với WAR truyền thống

Artifact WAR có thể được version hóa và triển khai vào các Tomcat node. Khi nâng cấp Tomcat dùng chung, phải kiểm tra tất cả WAR đang chạy trên instance vì thay đổi Servlet API, Java hoặc classloader có thể ảnh hưởng nhiều ứng dụng.

Rollback thường là triển khai lại WAR phiên bản trước và khôi phục external configuration tương ứng. Nếu release có thay đổi schema database, cần có chiến lược migration tương thích ngược; quay lại WAR cũ không tự hoàn tác schema.

### 13.2. Với executable JAR

Mỗi service thường có artifact riêng chứa embedded Tomcat. Nâng cấp runtime có thể được thực hiện bằng cách build lại JAR với phiên bản dependency mới, kiểm thử rồi triển khai tiến trình mới. Điều này cho phép nâng từng service độc lập nhưng cũng có thể làm các ứng dụng trong hệ thống chạy các phiên bản embedded Tomcat khác nhau.

Rollback thường là chạy lại JAR phiên bản trước cùng cấu hình tương thích. Cần lưu ý JVM flags, secret version, schema database và thay đổi API giữa các service.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Chép executable JAR vào `webapps` nhưng Tomcat không deploy | Tomcat độc lập mong đợi WAR hoặc thư mục web application | Build WAR hoặc chạy JAR như tiến trình độc lập |
| WAR thiếu class khi chạy trên Tomcat | Dependency bị đánh dấu provided sai hoặc không được đóng gói | Kiểm tra `WEB-INF/lib` và dependency scope |
| `ClassNotFoundException: jakarta.servlet...` | WAR dùng Jakarta API nhưng container không tương thích hoặc dependency scope sai | Kiểm tra phiên bản Tomcat/Servlet và namespace |
| `NoSuchMethodError` sau deploy | Xung đột version framework/API hoặc dependency trùng | Kiểm tra dependency tree và JAR trong archive |
| Executable JAR không tìm thấy main class | Chưa chạy repackage/bootJar hoặc manifest sai | Kiểm tra plugin và manifest |
| JAR khởi động nhưng không mở được port | Port đã dùng, bind sai địa chỉ hoặc thiếu quyền | Kiểm tra log, socket và cấu hình server.port |
| Spring Boot WAR không chạy trên Tomcat ngoài | Thiếu initializer hoặc embedded dependency đóng gói sai | Kiểm tra SpringBootServletInitializer và WEB-INF/lib-provided |
| JNDI lookup thất bại khi chạy executable JAR | Embedded container không có resource JNDI như Tomcat ngoài | Cấu hình DataSource hoặc naming resource rõ ràng cho chế độ đó |
| Ứng dụng hoạt động local nhưng lỗi production | Java, environment, filesystem, secret hoặc network khác nhau | So sánh runtime/config và kiểm tra health/dependency |
| Nhiều ứng dụng bị ảnh hưởng khi nâng Tomcat | Các WAR dùng chung container/API | Kiểm thử tương thích toàn bộ ứng dụng trước khi nâng |

## 15. Chọn mô hình đóng gói

| Tình huống | Lựa chọn thường phù hợp |
|---|---|
| Tổ chức có Tomcat farm được quản trị tập trung | WAR truyền thống |
| Ứng dụng cần dùng JNDI resource và cấu hình do đội vận hành quản lý | WAR trên Tomcat độc lập |
| Mỗi service triển khai và scale độc lập trong container platform | Executable JAR với embedded Tomcat |
| Muốn một artifact Spring Boot có thể chạy độc lập và deploy vào servlet container | Executable WAR, sau khi kiểm thử cả hai chế độ |
| Ứng dụng Java web không dùng Spring Boot, triển khai vào Tomcat | WAR truyền thống |
| Cần nâng embedded Tomcat độc lập theo từng service | Executable JAR |

Quyết định cần dựa trên quyền sở hữu runtime, mô hình triển khai, yêu cầu vận hành, compatibility và quy trình bảo mật. Đừng chọn executable JAR chỉ vì ít bước copy file hơn; hãy tính cả quản lý Java process, logging, health check, graceful shutdown, patch embedded Tomcat và giám sát từng service.

## 16. Checklist phát hành

- Chọn rõ artifact là WAR truyền thống, executable JAR hay executable WAR.
- Xác định Tomcat được quản lý bên ngoài hay được nhúng trong ứng dụng.
- Kiểm tra Java, Tomcat, Servlet API và namespace `javax`/`jakarta`.
- Đánh dấu Servlet API và container dependency đúng scope.
- Kiểm tra cấu trúc archive và dependency thực tế sau build.
- Không đóng gói credential hoặc secret vào WAR/JAR.
- Tách cấu hình môi trường khỏi artifact khi cần.
- Kiểm thử trên đúng phiên bản Tomcat/Java production.
- Kiểm tra startup log, health endpoint, database và session.
- Có checksum, version và release record.
- Có kế hoạch rollback tương thích với migration database.
- Với executable WAR, kiểm thử cả `java -jar` và triển khai Tomcat ngoài.

## 17. Ghi nhớ

**WAR truyền thống** là web application được Tomcat độc lập triển khai vào một Context. Container bên ngoài cung cấp Servlet API, classloader, Connector và lifecycle. **Executable JAR** đóng gói ứng dụng cùng embedded Tomcat và chạy như một tiến trình Java độc lập. **Executable WAR** của Spring Boot có thể hỗ trợ cả hai chế độ nếu initializer và dependency scope được cấu hình đúng.

Khi build, hãy kiểm tra artifact thực tế: WAR cần cấu trúc `WEB-INF`, executable JAR cần Boot loader cùng `BOOT-INF`, còn executable WAR có thể có `WEB-INF/lib-provided`. Khi deploy, xác nhận đúng mô hình khởi động, Java/Servlet compatibility, cấu hình môi trường và health check. Việc chọn đúng artifact ngay từ đầu giúp Tomcat được quản lý rõ ràng, nâng cấp có kiểm soát và rollback đáng tin cậy.
