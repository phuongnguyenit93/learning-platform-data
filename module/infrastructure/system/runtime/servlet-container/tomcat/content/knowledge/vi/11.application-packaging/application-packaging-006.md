# Phân biệt thư viện provided với thư viện cần đóng gói

Một ứng dụng Java web có thể biên dịch thành công trên máy phát triển nhưng lại lỗi ngay khi triển khai lên Apache Tomcat. Một nguyên nhân thường gặp là ứng dụng phụ thuộc vào thư viện có trong classpath lúc build nhưng không có trong WAR, hoặc đóng gói nhầm thư viện mà Tomcat đã cung cấp. Trường hợp thứ nhất thường dẫn đến `ClassNotFoundException` hoặc `NoClassDefFoundError`; trường hợp thứ hai có thể gây xung đột phiên bản, `ClassCastException`, `NoSuchMethodError` hoặc hành vi khó dự đoán do cùng một API được nạp từ nhiều classloader.

Khi đóng gói WAR, cần phân biệt hai nhóm dependency: **provided** là thư viện được môi trường triển khai cung cấp tại runtime; **packaged** là thư viện ứng dụng phải mang theo để chạy. Quyết định này ảnh hưởng trực tiếp đến cấu trúc `WEB-INF/lib`, classloader của Tomcat, tính độc lập của WAR và khả năng triển khai trên nhiều môi trường. Bài học này giải thích cách phân loại dependency, cấu hình Maven/Gradle, hiểu phạm vi thư viện mà Tomcat cung cấp và xác minh nội dung WAR trước khi phát hành.

## 1. Provided và packaged có nghĩa gì?

Một dependency được gọi là provided khi ứng dụng cần nó để biên dịch hoặc kiểm thử, nhưng một thành phần bên ngoài sẽ cung cấp thư viện đó lúc ứng dụng chạy. Thành phần cung cấp có thể là:

- Java runtime cung cấp các API thuộc nền tảng Java;
- Servlet container cung cấp Servlet, JSP, EL và các API web mà container triển khai;
- máy chủ ứng dụng hoặc nền tảng triển khai cung cấp một API/dịch vụ theo hợp đồng đã xác định;
- môi trường vận hành cài một thư viện dùng chung vào classloader của container.

Dependency packaged là thư viện cần có khi ứng dụng chạy và phải được đưa vào artifact triển khai. Với WAR thông thường, thư viện runtime của ứng dụng được đặt trong `WEB-INF/lib`; class đã biên dịch và resource của ứng dụng được đặt trong `WEB-INF/classes`.

| Nhóm | Có trong compile classpath? | Có trong runtime của ứng dụng? | Có trong WAR? | Ai chịu trách nhiệm cung cấp? |
|---|---|---|---|---|
| Provided | Thường có | Có từ container/môi trường | Không | Nền tảng triển khai |
| Packaged | Có nếu cần biên dịch | Có từ artifact | Có | Ứng dụng/build |
| Runtime-only packaged | Không cần cho compile | Có từ artifact | Có | Ứng dụng/build |
| Test-only | Chỉ phục vụ test | Không dùng khi chạy ứng dụng | Không | Test/build |

Tên scope cụ thể và classpath mà build tool tạo ra có khác biệt giữa Maven và Gradle. Không nên nhìn một tên scope rồi suy luận rằng mọi task compile, test, run và war đều xử lý giống nhau.

### Ví dụ dễ hiểu

Một Servlet dùng `HttpServlet` cần Servlet API để biên dịch. Khi chạy trên Tomcat, container đã cung cấp implementation của Servlet API, vì vậy ứng dụng thường khai báo Servlet API là provided và không đóng gói một bản sao trong WAR.

Ngược lại, nếu Servlet dùng Jackson để chuyển object thành JSON, Tomcat không tự cung cấp Jackson. Ứng dụng phải đóng gói các thư viện Jackson cần thiết vào `WEB-INF/lib`, trừ khi tổ chức đã có một hợp đồng cung cấp thư viện dùng chung ở cấp container và kiểm soát phiên bản đó.

Quy tắc cốt lõi là: chỉ đánh dấu provided khi biết rõ thành phần nào sẽ cung cấp đúng API và phiên bản tương thích tại runtime.

## 2. Tomcat cung cấp những API nào?

Tomcat là servlet container. Nó triển khai các API web cần thiết để chạy ứng dụng Servlet và các công nghệ web liên quan. Phạm vi cụ thể phụ thuộc nhánh Tomcat:

| Nhánh Tomcat | Servlet API | Namespace |
|---|---|---|
| Tomcat 9.0.x | Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.1.x | Jakarta Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11.0.x | Jakarta Servlet 6.1 | `jakarta.servlet.*` |

Tomcat cũng cung cấp các API/implementation liên quan đến JSP, Expression Language và WebSocket theo phiên bản tương ứng. Khi build ứng dụng, phải chọn API artifact khớp với phiên bản container đích.

### Tomcat không phải full Jakarta EE application server

Không phải mọi API có tên `jakarta.*` đều được Tomcat cung cấp. Tomcat không tự trở thành một máy chủ Jakarta EE đầy đủ chỉ vì ứng dụng dùng namespace Jakarta. Những công nghệ như Jakarta Persistence (JPA), Jakarta Enterprise Beans (EJB), Jakarta CDI hoặc Jakarta Messaging không được cung cấp như một full platform runtime mặc định của Tomcat.

Ví dụ:

| API/thư viện | Tomcat cung cấp mặc định? | Cách đóng gói thường gặp |
|---|---|---|
| Servlet API phù hợp với nhánh Tomcat | Có | `provided` |
| JSP API/implementation phù hợp | Có | `provided` |
| Jakarta EL phù hợp | Có | `provided` |
| Jakarta WebSocket API/implementation phù hợp | Có trong cấu hình/phân phối tương ứng | Thường `provided` khi dùng implementation của Tomcat |
| Jackson JSON | Không | Đóng gói trong WAR |
| Spring Framework | Không | Đóng gói trong WAR |
| Hibernate ORM | Không | Đóng gói trong WAR nếu ứng dụng sử dụng |
| Jakarta Persistence API | Không phải API container Tomcat cung cấp | Đóng gói API và provider phù hợp, hoặc dùng nền tảng khác có cung cấp |
| JDBC driver | Không | Đóng gói trong WAR nếu ứng dụng tự tạo DataSource; đặt trong Tomcat lib nếu Tomcat tạo JNDI DataSource cần driver đó |
| JUnit/Mockito | Không cần ở production | `test`, không đóng gói WAR |

Hãy kiểm tra danh sách tính năng và API mà đúng phiên bản Tomcat hỗ trợ. Nếu ứng dụng yêu cầu EJB, CDI hoặc một nền tảng Jakarta EE đầy đủ, cần chọn application server phù hợp hoặc bổ sung và tích hợp các implementation một cách có chủ đích.

## 3. WAR đặt thư viện ở đâu?

Một WAR là file ZIP có cấu trúc dành cho web application. Ví dụ:

~~~text
shop.war
├── index.jsp
├── assets/
│   ├── app.css
│   └── app.js
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/shop/OrderServlet.class
    │   ├── com/example/shop/OrderService.class
    │   └── application.properties
    └── lib/
        ├── jackson-databind-2.x.jar
        ├── jackson-core-2.x.jar
        ├── jackson-annotations-2.x.jar
        └── application-runtime-library.jar
~~~

Ý nghĩa:

- `WEB-INF/classes` chứa class đã biên dịch và resource nằm trên classpath của ứng dụng.
- `WEB-INF/lib` chứa các JAR mà ứng dụng cần ở runtime.
- `WEB-INF/web.xml` chứa deployment descriptor nếu ứng dụng sử dụng file này.
- Nội dung ở root WAR có thể là JSP, HTML, CSS, JavaScript và tài nguyên công khai.

Các file nằm trong `WEB-INF` không được client truy cập trực tiếp qua URL. Tuy nhiên, class và resource trong `WEB-INF/classes` hoặc JAR trong `WEB-INF/lib` vẫn có thể được ứng dụng truy cập qua classloader.

### Quy tắc phân loại khi đóng gói

Ví dụ một ứng dụng dùng:

- `jakarta.servlet-api`: container Tomcat cung cấp, không đặt trong `WEB-INF/lib`;
- `jackson-databind`: ứng dụng cần để serialize JSON, đặt trong `WEB-INF/lib`;
- `slf4j-api` và logging provider: ứng dụng cần nếu dùng logging framework riêng, đóng gói theo cấu hình logging đã chọn;
- `junit-jupiter`: chỉ dùng trong test, không đưa vào WAR;
- JDBC driver: phụ thuộc ai tạo và quản lý DataSource.

Đừng chép tất cả JAR có trên máy phát triển vào `WEB-INF/lib`. Hãy để build tool quyết định artifact dựa trên dependency graph và scope/configuration đã khai báo.

## 4. Classloader của Tomcat và phạm vi thư viện

Tomcat tạo nhiều classloader để tách lớp container và các web application. Một sơ đồ đơn giản:

~~~text
Bootstrap
   |
System
   |
Common
   |
   +-------------------+
   |                   |
WebappClassLoader A   WebappClassLoader B
   |                   |
WEB-INF/classes       WEB-INF/classes
WEB-INF/lib/*.jar     WEB-INF/lib/*.jar
~~~

Mỗi web application có classloader riêng. Class và resource trong `WEB-INF/classes` và JAR trong `WEB-INF/lib` của ứng dụng A không tự động nhìn thấy từ ứng dụng B. Cách ly này cho phép hai ứng dụng sử dụng phiên bản thư viện khác nhau mà không phải dùng chung một classpath.

Các thư viện đặt trong vùng Common của Tomcat, thường là `CATALINA_BASE/lib` hoặc `CATALINA_HOME/lib`, có thể được nhiều web application nhìn thấy. Vì thế, đặt thư viện ở Common là quyết định cấp container, ảnh hưởng đến tất cả ứng dụng trên instance.

### Thứ tự nạp class mặc định

Web application classloader của Tomcat mặc định ưu tiên repository cục bộ của ứng dụng trước parent classloader, với các ngoại lệ bắt buộc như class nền tảng Java và API mà Tomcat triển khai. Nhìn từ web application, thứ tự tổng quát là:

1. Bootstrap classes của JVM.
2. `WEB-INF/classes` của ứng dụng.
3. Các JAR trong `WEB-INF/lib`.
4. System classloader.
5. Common classloader.

Tomcat luôn ưu tiên parent cho các API Jakarta EE mà container triển khai, chẳng hạn Servlet, JSP, EL và WebSocket. Ứng dụng không thể thay thế API Servlet của container bằng cách nhét một bản JAR khác vào `WEB-INF/lib`.

Nếu cấu hình `<Loader delegate="true"/>`, webapp classloader chuyển sang mô hình parent-first thông thường cho các lớp không thuộc nhóm ngoại lệ. Chỉ thay đổi thuộc tính này khi đã hiểu tác động lên mọi dependency và đã kiểm thử.

### Vì sao không đóng gói Servlet API?

Nếu WAR chứa một bản Servlet API không khớp với Tomcat, ứng dụng có thể gặp lỗi class loading, linkage hoặc hành vi không tương thích. Tomcat cần kiểm soát các interface mà nó gọi như `Servlet`, `Filter`, `ServletRequest` và `ServletResponse`. Do đó, Servlet API là dependency provided, còn implementation do container quản lý.

Đặc biệt, không đặt `javax.servlet-api` vào WAR chạy trên Tomcat 10/11, và không đặt `jakarta.servlet-api` vào WAR chạy trên Tomcat 9. Hai namespace là hai bộ class khác nhau, không tương thích nhị phân.

## 5. Cấu hình Maven: scope provided và dependency đóng gói

Maven dùng dependency scope để xác định dependency xuất hiện trong classpath nào và có truyền sang project phụ thuộc hay không. Scope mặc định là `compile`.

| Maven scope | Compile | Runtime ứng dụng | Test | Đóng gói WAR thông thường |
|---|---:|---:|---:|---:|
| `compile` | Có | Có | Có | Có |
| `provided` | Có | Không trong runtime classpath của project | Có | Không |
| `runtime` | Không | Có | Có | Có |
| `test` | Không | Không | Có | Không |
| `system` | Có | Có | Có trong WAR thông thường | Tránh dùng; phụ thuộc đường dẫn JAR cục bộ |

`provided` không có tính transitive như `compile`. Dependency được đánh dấu provided thường không truyền tiếp sang project phụ thuộc. Maven WAR Plugin loại dependency provided khỏi WAR. Scope `system` yêu cầu chỉ định JAR bằng `systemPath` trên filesystem cục bộ; Maven không tải JAR này từ repository. Vì nó tham gia compile và execution classpath, hãy kiểm tra WAR thực tế nếu dự án cũ còn dùng scope này. Ưu tiên đưa thư viện nội bộ vào private Maven repository để build tái lập được.

Scope `import` chỉ dùng cho dependency kiểu POM trong `dependencyManagement` để nhập danh sách dependency được quản lý từ BOM; nó không phải thư viện runtime và không được đóng gói vào WAR.

### Ví dụ POM cho Tomcat 11

Ứng dụng dùng Jakarta Servlet 6.1 và Jackson:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>shop</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <dependencies>
        <!-- Tomcat 11 cung cấp Servlet API khi deploy WAR. -->
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.1.0</version>
            <scope>provided</scope>
        </dependency>

        <!-- Ứng dụng cần Jackson tại runtime nên phải đóng gói. -->
        <dependency>
            <groupId>com.fasterxml.jackson.core</groupId>
            <artifactId>jackson-databind</artifactId>
            <version>2.18.0</version>
        </dependency>

        <!-- Chỉ dùng trong test, không đưa vào WAR. -->
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>
</project>
~~~

Các version trong ví dụ chỉ minh họa cách khai báo; khi build thực tế hãy chọn bản phát hành đã được tổ chức kiểm duyệt và tương thích với Java baseline của ứng dụng.

Với Tomcat 10.1, chọn Jakarta Servlet API 6.0. Với Tomcat 9, chọn Servlet API 4.0 thuộc namespace `javax.servlet`. Không đổi riêng dependency nếu source code, framework và các thư viện khác vẫn dùng namespace còn lại.

### Dependency runtime

Một thư viện chỉ cần lúc chạy, không được import trong source code, có thể dùng scope `runtime`. Ví dụ một JDBC driver được ứng dụng tự khởi tạo có thể được khai báo runtime nếu không cần kiểu driver trong source:

~~~xml
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.4</version>
    <scope>runtime</scope>
</dependency>
~~~

Khi đóng gói WAR, Maven WAR Plugin đưa dependency runtime vào `WEB-INF/lib`. Nếu driver được Tomcat dùng để khởi tạo JNDI DataSource từ cấu hình container, driver phải được cung cấp ở classloader mà pool/DataSource của Tomcat nhìn thấy, thường là `CATALINA_BASE/lib` hoặc `CATALINA_HOME/lib`. Khi đó, không nên đóng gói một bản khác trong WAR nếu không có chủ đích rõ ràng.

### Kiểm tra dependency graph Maven

Xem dependency tree:

~~~bash
mvn dependency:tree
~~~

Lọc dependency runtime:

~~~bash
mvn dependency:tree -Dscope=runtime
~~~

Kiểm tra POM hiệu lực:

~~~bash
mvn help:effective-pom
~~~

Các lệnh này giúp tìm dependency kéo theo, phiên bản xung đột và scope thực tế sau khi kế thừa từ parent POM hoặc BOM. Sau đó vẫn cần kiểm tra nội dung WAR vì plugin hoặc cấu hình build có thể tùy chỉnh danh sách file được đóng gói.

## 6. Cấu hình Gradle War Plugin

Gradle War Plugin cung cấp các configuration riêng cho dependency được môi trường triển khai cung cấp:

- `providedCompile`: cần cho compile nhưng do môi trường triển khai cung cấp khi chạy.
- `providedRuntime`: cần cho runtime nhưng do môi trường triển khai cung cấp.
- `compileOnly`: chỉ có trong compile classpath, không có ở runtime/test runtime.
- `implementation`: dependency của ứng dụng, tham gia compile/runtime theo mô hình Java Library.
- `runtimeOnly`: chỉ cần khi chạy, ví dụ JDBC driver.
- `testImplementation` và `testRuntimeOnly`: chỉ phục vụ test.

`providedCompile`/`providedRuntime` không giống `compileOnly`. Với War Plugin, dependency `providedCompile` có mặt trong compile và runtime classpath của main/test; `providedRuntime` có mặt trong runtime classpath của main/test. Cả hai đều bị loại khỏi WAR. Các configuration provided có hiệu lực transitive: nếu một dependency provided kéo theo JAR khác, JAR bắc cầu đó cũng bị loại khỏi WAR, kể cả khi nó được khai báo riêng trong `implementation`. Đọc tài liệu đúng phiên bản Gradle và kiểm tra artifact sau khi build.

### Ví dụ build.gradle.kts

~~~kotlin
plugins {
    java
    war
}

repositories {
    mavenCentral()
}

dependencies {
    // API được Tomcat 11 cung cấp khi deploy.
    providedCompile("jakarta.servlet:jakarta.servlet-api:6.1.0")

    // Ứng dụng cần ở runtime, được đóng gói trong WEB-INF/lib.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.0")

    // Chỉ cần khi chạy; được đóng gói trong WAR nếu runtimeClasspath bao gồm.
    runtimeOnly("org.postgresql:postgresql:42.7.4")

    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
}
~~~

Ví dụ dùng `providedCompile` vì Servlet API cần cho compile và test. Nếu một thư viện chỉ cần ở runtime do container cung cấp, cân nhắc `providedRuntime`. Tránh dùng `compileOnly` thay cho provided khi test cần class đó lúc chạy.

### Kiểm tra Gradle dependency configuration

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew war
~~~

Trên Windows có thể dùng:

~~~powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat war
~~~

Kiểm tra dependency report để biết thư viện đến từ đâu và phiên bản nào được chọn. Với WAR, xem cấu hình `war` và `providedRuntime` thực tế, không chỉ dựa vào danh sách dependency trong IDE.

## 7. Quyết định JDBC driver thuộc provided hay packaged

JDBC driver là ví dụ cho thấy cùng một thư viện có thể được đặt ở hai nơi tùy kiến trúc.

### Ứng dụng tự tạo DataSource

Nếu code ứng dụng tự tải driver và tạo `DataSource` hoặc `DriverManager` connection, driver cần có trong classloader của ứng dụng. Có thể khai báo Maven scope `runtime` hoặc Gradle `runtimeOnly`; build tool sẽ đóng gói JAR vào `WEB-INF/lib`.

### Tomcat tạo JNDI DataSource

Nếu cấu hình `<Resource>` trong Tomcat và Tomcat tạo connection pool, pool chạy ở phía container. Driver cần được classloader của Tomcat nhìn thấy khi resource được khởi tạo. Cách phổ biến là đặt driver JAR trong:

~~~text
$CATALINA_BASE/lib/
~~~

hoặc thư mục lib dùng chung tương ứng của bản cài Tomcat. Khi đó, driver được môi trường cung cấp và thường không cần đóng gói lại trong `WEB-INF/lib`.

Không đặt cùng một JDBC driver ở cả Common classloader và `WEB-INF/lib` nếu không có lý do cụ thể. Hai bản có thể tạo ra hai lớp driver khác nhau, gây khó khăn khi đăng ký, deregister và dọn dẹp driver lúc undeploy.

## 8. Những dependency thường bị phân loại nhầm

| Dependency | Cách phân loại thường gặp | Lý do |
|---|---|---|
| `jakarta.servlet-api` hoặc `javax.servlet-api` | Provided | Tomcat cung cấp đúng Servlet API của nhánh |
| JSP/EL/WebSocket API phù hợp | Provided nếu container cung cấp | Không đóng gói bản API/implementation trùng với container |
| Spring Framework | Packaged | Tomcat không cung cấp Spring |
| Jackson/Gson | Packaged | Ứng dụng cần serializer ở runtime |
| Hibernate | Packaged | Tomcat không cung cấp ORM provider |
| JDBC driver cho app-managed DataSource | Runtime packaged | Driver cần có trong classloader ứng dụng |
| JDBC driver cho Tomcat-managed JNDI pool | Container-level provided | Tomcat cần driver trong classloader container |
| SLF4J API | Thường packaged cùng ứng dụng nếu ứng dụng dùng API này | Không mặc định giả định Tomcat cung cấp SLF4J |
| Logback/Log4j2 provider | Runtime packaged nếu ứng dụng chọn framework đó | Provider phải có khi logger khởi tạo |
| JUnit/Mockito | Test | Không cần trong production |
| Annotation processor | Build-time | Không phải thư viện runtime |
| Lombok | Compile-time/annotation processor | Class đã sinh ra nằm trong output; không cần Lombok runtime |

### Đừng đánh dấu provided chỉ vì một thư viện có trên máy

Thư viện nằm trong `CATALINA_HOME/lib` hoặc `CATALINA_BASE/lib` có thể được container classloader cung cấp. Nhưng thư viện chỉ xuất hiện trên classpath của IDE, máy build hoặc một Tomcat developer không tự động có mặt ở production.

Hãy ghi rõ ai sở hữu dependency, phiên bản nào được triển khai, cách cài đặt và cách cập nhật. Nếu không có quy trình cung cấp ở môi trường đích, dependency đó không nên được xem là provided.

## 9. Rủi ro khi đóng gói sai

### Thiếu thư viện runtime

Ứng dụng compile được nhưng deploy lỗi:

~~~text
java.lang.NoClassDefFoundError: com/fasterxml/jackson/databind/ObjectMapper
~~~

Nguyên nhân có thể là Jackson bị đặt scope provided hoặc bị loại khỏi WAR. Kiểm tra `WEB-INF/lib`, dependency tree và cấu hình WAR plugin.

### Đóng gói Servlet API

WAR có `servlet-api.jar` hoặc `jakarta.servlet-api-*.jar` không phù hợp có thể gây xung đột với API do Tomcat cung cấp. Hãy loại dependency đó khỏi WAR bằng scope provided và xác minh đúng namespace/phiên bản.

### Trùng phiên bản thư viện

Một ứng dụng đóng gói `jackson-databind` phiên bản mới nhưng Tomcat Common classloader có một bản cũ. Theo mặc định, webapp classloader ưu tiên thư viện cục bộ cho nhiều class, nhưng nếu `delegate="true"` hoặc một dependency được nạp từ Common, ứng dụng có thể gặp phiên bản khác mong đợi.

Lỗi thường gặp:

- `NoSuchMethodError`: class được nạp có method khác với API mà code đã biên dịch.
- `NoClassDefFoundError`: thiếu class hoặc class khởi tạo thất bại do dependency khác.
- `ClassCastException: X cannot be cast to X`: hai bản class cùng tên được nạp bởi hai classloader khác nhau.
- `LinkageError`: hai thành phần liên kết với các định nghĩa class không tương thích.

Không giải quyết bằng cách chép thêm nhiều JAR vào cả hai nơi. Xác định classloader đang nạp class, loại bỏ bản trùng và chọn một nguồn cung cấp có chủ đích.

### API namespace không khớp

Một WAR dùng `javax.servlet.*` không tương thích với Tomcat 10/11 vốn dùng `jakarta.servlet.*`. Đưa thêm cả hai Servlet API vào WAR không chuyển đổi được bytecode. Phải nâng framework, dependency và mã nguồn sang namespace tương ứng hoặc dùng nhánh Tomcat phù hợp trong thời gian migration.

## 10. Kiểm tra nội dung WAR trước khi triển khai

Sau khi build, đừng chỉ kiểm tra build có thành công hay không. Hãy kiểm tra chính artifact sẽ được deploy.

### Dùng jar để xem cấu trúc

~~~bash
jar tf target/shop.war
~~~

Kiểm tra:

- class ứng dụng có trong `WEB-INF/classes`;
- resource cấu hình cần thiết có được đóng gói;
- dependency runtime có trong `WEB-INF/lib`;
- Servlet API không xuất hiện trong `WEB-INF/lib`;
- JUnit, Mockito hoặc test fixture không xuất hiện;
- không có JAR trùng phiên bản hoặc thư viện không được phép.

Trên PowerShell, có thể dùng cùng lệnh `jar tf` nếu JDK đã có trong PATH:

~~~powershell
jar tf .\target\shop.war
~~~

### Giải nén để kiểm tra thư viện

~~~bash
mkdir war-inspect
cd war-inspect
jar xf ../target/shop.war
ls WEB-INF/lib
~~~

Đây là ví dụ trên Linux/Unix. Trên Windows, dùng `Expand-Archive` hoặc công cụ ZIP tương ứng. Việc giải nén chỉ phục vụ kiểm tra artifact; không sửa trực tiếp WAR đã phát hành.

### Tìm JAR không mong muốn

Tạo danh sách thư viện trong `WEB-INF/lib` và đối chiếu với dependency tree. Đặc biệt kiểm tra:

- Servlet/JSP/EL/WebSocket API;
- thư viện logging bị trùng hoặc bridge tạo vòng lặp;
- nhiều phiên bản cùng một artifact;
- thư viện chỉ dùng trong test;
- JAR nội bộ chứa class trùng với thư viện khác;
- dependency native hoặc thư viện cần cấu hình ngoài WAR.

Một WAR tốt có thể triển khai được trên mọi instance thuộc đúng hợp đồng runtime đã công bố, không phụ thuộc JAR vô tình có trên một máy chủ phát triển.

## 11. Quy trình phân loại dependency trong dự án

Thực hiện theo trình tự sau khi thêm một thư viện mới:

1. Xác định thư viện được dùng ở compile, runtime, test hay chỉ trong build.
2. Xác định ai cung cấp nó ở production: JDK, Tomcat, nền tảng khác hay chính WAR.
3. Xác nhận phiên bản API mà Tomcat cung cấp, không chỉ tên artifact.
4. Kiểm tra dependency transitive và những JAR mà thư viện kéo theo.
5. Chọn Maven scope hoặc Gradle configuration phù hợp.
6. Build WAR sạch từ môi trường CI.
7. Kiểm tra `WEB-INF/lib` và `WEB-INF/classes` trong artifact.
8. Deploy lên đúng phiên bản Tomcat dự kiến.
9. Chạy smoke test cho endpoint, JSP, session, JNDI/JDBC và logging nếu ứng dụng sử dụng.
10. Ghi lại các dependency do container cung cấp để nhóm vận hành cài đúng ở mọi môi trường.

### Bảng ownership dependency

Với ứng dụng quan trọng, nên duy trì bảng dependency ownership trong tài liệu build/release:

| Artifact | Version | Owner | Runtime location | Update responsibility |
|---|---|---|---|---|
| Jakarta Servlet API | Theo Tomcat target | Tomcat | Container classloader | Đội vận hành nâng Tomcat |
| Jackson | Theo ứng dụng | Application | `WEB-INF/lib` | Đội phát triển nâng dependency |
| PostgreSQL JDBC | Theo mô hình DataSource | App hoặc Tomcat | `WEB-INF/lib` hoặc `CATALINA_BASE/lib` | Chủ sở hữu DataSource |
| JUnit | Theo build | Build/test | Test classpath | Đội phát triển |

Bảng này tránh trường hợp một dependency được đánh dấu provided nhưng không ai chịu trách nhiệm cài đặt hoặc cập nhật ở production.

## 12. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `ClassNotFoundException` sau deploy | JAR runtime bị thiếu trong WAR hoặc container | Kiểm tra `WEB-INF/lib`, scope và thư mục Tomcat lib |
| `NoClassDefFoundError` dù JAR tồn tại | Thiếu dependency bắc cầu, static initialization lỗi hoặc classloader khác | Xem full stack trace, dependency tree và classloader |
| `NoSuchMethodError` | Phiên bản thư viện lúc runtime khác lúc compile | Tìm JAR trùng, xem thứ tự classloader và dependency mediation |
| `ClassCastException` giữa hai class cùng tên | Cùng class được nạp bởi classloader khác nhau | Kiểm tra `Class.getClassLoader()` và vị trí JAR |
| `javax.servlet` không tìm thấy trên Tomcat 10/11 | Ứng dụng còn dùng namespace cũ | Chuyển ứng dụng sang Jakarta hoặc dùng Tomcat 9 phù hợp |
| `jakarta.servlet` không tìm thấy trên Tomcat 9 | WAR yêu cầu namespace Jakarta | Chuyển về API phù hợp hoặc nâng Tomcat |
| Compile được nhưng WAR thiếu thư viện | Dependency bị đánh dấu provided/compileOnly hoặc cấu hình plugin loại trừ | Kiểm tra effective POM/Gradle configuration và nội dung WAR |
| Test chạy nhưng production lỗi | Test runtime có container API nhưng môi trường production không cung cấp đúng API | Kiểm tra phiên bản Tomcat và deployment target |
| JNDI DataSource không tìm thấy driver | Driver chỉ nằm trong `WEB-INF/lib`, Tomcat pool không nhìn thấy | Đặt driver trong Common classloader và restart theo quy trình |
| Redeploy gây lỗi driver/thread/resource leak | Thư viện đăng ký global resource hoặc đặt nhầm ở classloader dùng chung | Kiểm tra deregistration, shutdown hook và vị trí JAR |

### Kiểm tra classloader từ mã Java

Khi cần xác định class đến từ đâu:

~~~java
Class<?> type = com.fasterxml.jackson.databind.ObjectMapper.class;
var codeSource = type.getProtectionDomain().getCodeSource();

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + type.getClassLoader());
System.out.println("Source: " +
        (codeSource == null ? "unknown" : codeSource.getLocation()));
~~~

Chỉ dùng phép kiểm tra này trong môi trường chẩn đoán có kiểm soát. Một số class nền tảng hoặc classloader có thể không cung cấp `CodeSource`; cần xử lý trường hợp `null`.

Có thể kiểm tra classloader của Servlet API:

~~~java
System.out.println(
        jakarta.servlet.Servlet.class.getClassLoader());
~~~

Kết quả giúp nhận biết class được nạp từ container hay từ một nguồn khác. Không in đường dẫn nội bộ hoặc thông tin nhạy cảm ra response công khai.

## 13. Những nguyên tắc cần nhớ

- `provided` nghĩa là môi trường triển khai chịu trách nhiệm cung cấp thư viện ở runtime.
- `provided` không phải cách đánh dấu một thư viện tùy ý để loại khỏi WAR nếu không có nguồn cung cấp rõ ràng.
- Tomcat cung cấp Servlet/JSP/EL/WebSocket API phù hợp với nhánh, nhưng không phải full Jakarta EE application server.
- Servlet API phải khớp nhánh Tomcat và namespace `javax.servlet` hoặc `jakarta.servlet`.
- Thư viện ứng dụng như Spring, Jackson và ORM thường phải đóng gói trong `WEB-INF/lib`.
- `WEB-INF/classes` chứa class/resource của ứng dụng; `WEB-INF/lib` chứa JAR runtime.
- Mỗi web application có classloader riêng; thư viện trong `CATALINA_BASE/lib` hoặc `CATALINA_HOME/lib` có phạm vi dùng chung.
- Tomcat mặc định ưu tiên thư viện web application trong nhiều trường hợp, nhưng luôn ưu tiên API mà container triển khai.
- Maven `provided`, Gradle `providedCompile`/`providedRuntime` và `compileOnly` có semantics khác nhau.
- JDBC driver thuộc classloader ứng dụng hay container tùy ai tạo và quản lý DataSource.
- Luôn kiểm tra WAR thực tế, dependency tree và phiên bản runtime trước khi release.
- Không chữa lỗi classloading bằng cách chép cùng một JAR vào nhiều classloader.

## Tài liệu tham khảo

- [Apache Tomcat 11 - Class Loader How-To](https://tomcat.apache.org/tomcat-11.0-doc/class-loader-howto.html)
- [Apache Tomcat 11 - Loader Component](https://tomcat.apache.org/tomcat-11.0-doc/config/loader.html)
- [Apache Tomcat 11 - Application Developer's Guide: Deployment](https://tomcat.apache.org/tomcat-11.0-doc/appdev/deployment.html)
- [Apache Maven - Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven WAR Plugin - war:war goal](https://maven.apache.org/plugins/maven-war-plugin/war-mojo.html)
- [Gradle - The War Plugin](https://docs.gradle.org/current/userguide/war_plugin.html)
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html)
