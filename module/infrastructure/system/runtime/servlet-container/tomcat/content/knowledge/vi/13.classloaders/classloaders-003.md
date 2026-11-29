# Phạm vi thư viện trong lib của container và WEB-INF/lib

Khi triển khai ứng dụng Java lên Apache Tomcat, vị trí đặt JAR quyết định **ai có thể nạp class, ai quản lý phiên bản và điều gì xảy ra khi redeploy**. Hai nơi dễ nhầm nhất là thư mục `lib` của Tomcat và `WEB-INF/lib` bên trong một ứng dụng WAR. Thư viện đặt ở `lib` của container thường thuộc phạm vi dùng chung; thư viện ở `WEB-INF/lib` thuộc phạm vi web application và được nạp bởi classloader riêng của ứng dụng.

Một quyết định đóng gói sai có thể khiến nhiều WAR cùng bị ràng buộc vào một phiên bản thư viện, phát sinh `NoSuchMethodError`, `ClassCastException` hoặc giữ lại classloader sau khi redeploy. Bài học này tập trung vào cách Tomcat phân định hai phạm vi, thứ tự tìm class và resource, khi nào nên chia sẻ thư viện, cách xử lý Servlet API/JDBC driver và quy trình kiểm chứng artifact trước production.

## 1. Hai vị trí đặt JAR và câu hỏi cần trả lời

Giả sử máy chạy hai ứng dụng `/orders` và `/reports`. Cả hai cần một thư viện JSON. Ta có hai lựa chọn:

- **Đặt JAR trong `WEB-INF/lib` của từng WAR:** mỗi ứng dụng có thể dùng phiên bản khác nhau và nâng cấp độc lập.
- **Đặt JAR trong Tomcat `lib`:** cả hai ứng dụng có thể nhìn thấy bản thư viện chung, nhưng việc nâng cấp phải xét tác động lên các ứng dụng đang chạy.

Bảng định hướng nhanh:

| Câu hỏi | Tomcat `lib` | `WEB-INF/lib` |
|---|---|---|
| Ai quản lý? | Người vận hành Tomcat/instance | Nhóm phát triển và pipeline của WAR |
| Phạm vi chính | Container và nhiều web application | Một web application |
| Nâng cấp | Thường cần restart instance để loader chung được tạo lại | Redeploy ứng dụng có thể nạp phiên bản mới |
| Có thể có nhiều phiên bản độc lập? | Khó nếu cùng tên class trong một loader chung | Có, giữa các webapp classloader riêng |
| Có đưa vào file WAR? | Không | Có |
| Trường hợp phù hợp | Thành phần container cần trực tiếp; shared library có chủ đích | Thư viện nghiệp vụ, JSON, HTTP client, ORM riêng |
| Rủi ro lớn | Phụ thuộc và thay đổi ảnh hưởng nhiều ứng dụng | JAR trùng API container hoặc rò rỉ loader khi redeploy |

Đây là phạm vi nạp class **trong một JVM Tomcat**. Một Tomcat instance khác hoặc một node khác sau load balancer không tự nhìn thấy JAR hay đối tượng trong bộ nhớ của instance này.

## 2. Vị trí trong cây classloader của Tomcat

Một cấu hình Tomcat thông thường sử dụng các loader theo sơ đồ:

```mermaid
flowchart TB
    BOOT["Bootstrap loader<br/>Lớp nền tảng Java"]
    SYS["System loader<br/>Tomcat bootstrap/JULI"]
    COMMON["Common loader<br/>CATALINA_BASE/lib<br/>CATALINA_HOME/lib"]
    WEB1["Webapp loader: /orders<br/>WEB-INF/classes + WEB-INF/lib"]
    WEB2["Webapp loader: /reports<br/>WEB-INF/classes + WEB-INF/lib"]
    BOOT --> SYS --> COMMON
    COMMON --> WEB1
    COMMON --> WEB2
```

Tomcat còn hỗ trợ **Server** và **Shared** classloader tùy chọn. Nếu `server.loader` hoặc `shared.loader` được cấu hình, chúng tạo các nhánh bổ sung để phân tách lớp server nội bộ và thư viện chỉ chia sẻ cho web application. Với cấu hình mặc định, những vai trò này thường do Common loader đảm nhiệm.

Cần phân biệt:

- **Bootstrap:** các lớp lõi Java, chẳng hạn `java.lang.String`.
- **System:** các lớp trên startup classpath của tiến trình Tomcat, như bootstrap và JULI.
- **Common:** thư viện Tomcat và thư viện dùng chung theo `common.loader`.
- **Webapp:** lớp của một ứng dụng trong `WEB-INF/classes` và các JAR trong `WEB-INF/lib`.

Mũi tên thể hiện quan hệ loader cha/con, không có nghĩa mọi phép tìm class đều luôn tìm cha trước. Webapp loader của Tomcat có chính sách delegation riêng được giải thích ở phần sau.

## 3. Phạm vi của CATALINA_HOME/lib và CATALINA_BASE/lib

Tomcat phân biệt hai vị trí:

- `CATALINA_HOME`: thư mục chứa bản cài đặt Tomcat, binary và thư viện phân phối.
- `CATALINA_BASE`: thư mục cấu hình, logs, webapps, work và thư viện riêng cho một instance.

Trong `conf/catalina.properties`, cấu hình Common loader thường có dạng:

```properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar"
```

Với cấu hình này, JAR trong `CATALINA_BASE/lib` hoặc `CATALINA_HOME/lib` đều được Common loader dùng. Điều đó **không** có nghĩa hai thư mục là hai namespace độc lập: khi cùng class xuất hiện trong nhiều JAR của cùng loader, thứ tự tìm kiếm có thể quyết định bản nào được nạp và tạo ra hành vi khó đoán.

Ví dụ hai instance sử dụng chung bản cài đặt:

```text
/opt/tomcat/                   CATALINA_HOME
  lib/                        Thư viện của bản cài Tomcat
/srv/tomcat-orders/            CATALINA_BASE của instance A
  conf/catalina.properties
  lib/postgresql-driver.jar
  webapps/orders.war
/srv/tomcat-reports/           CATALINA_BASE của instance B
  conf/catalina.properties
  lib/mysql-driver.jar
  webapps/reports.war
```

Mỗi instance có thể quản lý driver riêng nếu khởi chạy với `CATALINA_BASE` khác nhau. Không nên sửa hoặc thay thế những JAR cốt lõi mà Tomcat phân phối trong `CATALINA_HOME/lib` chỉ để phù hợp với một ứng dụng.

**Lưu ý:** Thêm JAR vào Common `lib` khi Tomcat đang chạy không đồng nghĩa Common loader tự động nhận JAR đó. Việc thay đổi tập thư viện của loader chung thông thường cần restart Tomcat instance.

## 4. Phạm vi WEB-INF/classes và WEB-INF/lib bên trong WAR

Một WAR có cấu trúc điển hình:

```text
orders.war
├── index.html
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/orders/OrderServlet.class
    │   └── application.properties
    └── lib/
        ├── jackson-core-2.x.jar
        ├── jackson-databind-2.x.jar
        └── orders-domain.jar
```

Trong ứng dụng `/orders`, Webapp ClassLoader có thể tìm code ứng dụng trong `WEB-INF/classes` và dependency runtime trong `WEB-INF/lib`. Các JAR này không tự động trở thành classpath của `/reports`.

Hai WAR có thể cùng chứa `com.fasterxml.jackson.databind.ObjectMapper` nhưng ở hai phiên bản khác nhau. Nếu Tomcat nạp chúng qua hai Webapp ClassLoader riêng, hai ứng dụng có thể nâng cấp độc lập. Một web application không thể tự động lấy class từ `WEB-INF/lib` của ứng dụng khác bằng loader thông thường.

Điều này hữu ích cho:

- Thư viện JSON/HTTP client/ORM mà ứng dụng tự quản lý.
- Library nghiệp vụ và module domain.
- Library cần version khác nhau giữa các WAR.
- Thư viện chỉ được dùng trong code của một web application.

Tuy nhiên, dù JAR là ứng dụng riêng, code cần đóng thread, connection pool và static registry khi Context dừng để Webapp ClassLoader cũ có thể được thu hồi sau redeploy.

## 5. Thứ tự tìm class: local-first và parent-first

Với **phần lớn class thông thường**, Webapp ClassLoader của Tomcat mặc định ưu tiên tìm trong các lớp và JAR của chính ứng dụng trước khi chuyển sang loader cha. Điều này thường được gọi là *webapp-first* hoặc *local-first*.

Một cách hiểu khái quát:

```mermaid
flowchart TD
    REQ["Webapp yêu cầu nạp class"]
    PLATFORM{"Class nền tảng Java<br/>hoặc API container được bảo vệ?"}
    PARENT["Ưu tiên nạp từ loader cha"]
    LOCAL["Tìm WEB-INF/classes<br/>rồi WEB-INF/lib"]
    FOUND{"Đã tìm thấy?"}
    FALLBACK["Tiếp tục tìm ở parent<br/>theo quy tắc Tomcat"]
    DONE["Trả về class hoặc lỗi"]
    REQ --> PLATFORM
    PLATFORM -->|"Có"| PARENT --> DONE
    PLATFORM -->|"Không"| LOCAL --> FOUND
    FOUND -->|"Có"| DONE
    FOUND -->|"Không"| FALLBACK --> DONE
```

Các lớp nền tảng Java và API Jakarta EE mà Tomcat triển khai có quy tắc delegation đặc biệt. Không thể đặt bản `jakarta.servlet.Servlet` khác vào WAR để ép Tomcat thay API của container.

Có thể cấu hình loader của một Context ưu tiên cha cho việc tìm kiếm class thông thường:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

Khi `delegate="true"`, class từ loader cha có thể được chọn trước class trùng tên trong WAR. Đây là quyết định ảnh hưởng toàn bộ ứng dụng; phải kiểm thử các dependency trước khi dùng.

Ví dụ: cả `CATALINA_BASE/lib` và `WEB-INF/lib` chứa hai bản `org.example.util.Parser`. Với thứ tự mặc định, webapp có thể chọn bản của nó. Khi bật parent-first, bản từ Common có thể được chọn. Một thay đổi như vậy có thể dẫn đến `NoSuchMethodError` nếu code compile với phương thức chỉ có trong bản khác.

**Không dùng thay đổi delegation làm cách chữa lỗi classpath theo cảm tính.** Cần xác định loader định nghĩa class và JAR thực tế trước.

## 6. Ma trận khả năng nhìn thấy class

| Nơi chứa class | Tomcat nội bộ | WAR A | WAR B |
|---|---|---|---|
| Lớp Java platform | Có | Có | Có |
| Startup/System classpath | Có | Thường có qua parent | Thường có qua parent |
| Common `lib` | Có | Có theo delegation | Có theo delegation |
| Shared loader riêng (nếu cấu hình) | Không mặc định cho server-only code | Có | Có |
| `WAR A/WEB-INF/classes` | Không theo parent lookup thông thường | Có | Không |
| `WAR A/WEB-INF/lib` | Không theo parent lookup thông thường | Có | Không |
| `WAR B/WEB-INF/lib` | Không theo parent lookup thông thường | Không | Có |

Ma trận mô tả phạm vi mặc định, không phải ACL bảo mật. Trong cùng JVM, code có khả năng truy cập đối tượng qua reference hoặc API đặc biệt; classloader isolation **không phải sandbox bảo mật**. Không triển khai code không tin cậy chỉ dựa vào phân chia WAR rồi coi như đã cô lập hoàn toàn.

Nguyên tắc cơ bản của delegation là parent loader không tự nhìn thấy class chỉ nằm trong child loader. Một thành phần của Tomcat ở Common/Server loader không thể tùy tiện `Class.forName()` class riêng của một WAR bằng loader của chính nó. Những cơ chế cần plugin của ứng dụng phải dùng loader phù hợp, thường thông qua Thread Context ClassLoader hoặc tích hợp container được thiết kế rõ ràng.

## 7. Cùng tên class chưa chắc là cùng một kiểu Java

JVM xác định class identity theo **tên nhị phân và defining classloader**. Do đó, hai class đều có tên `com.example.api.Report` nhưng do hai loader định nghĩa riêng có thể được xem là hai kiểu khác nhau.

Ví dụ chẩn đoán:

```java
Class<?> first = loaderA.loadClass("com.example.api.Report");
Class<?> second = loaderB.loadClass("com.example.api.Report");

System.out.println(first.getName());
System.out.println(second.getName());
System.out.println(first == second);
System.out.println(first.getClassLoader());
System.out.println(second.getClassLoader());
```

Nếu hai loader định nghĩa class độc lập, phép so sánh `first == second` cho `false`. Nhưng hai loader khác nhau cũng có thể **ủy quyền đến cùng một parent loader**; khi đó kết quả có thể là `true`. Chỉ nhìn tên loader yêu cầu class chưa đủ, phải nhìn defining loader.

Lỗi thường gặp khi truyền object qua ranh giới classloader:

```text
java.lang.ClassCastException:
  com.example.api.Report cannot be cast to com.example.api.Report
```

Các trường hợp gây lỗi:

- JAR chứa API dùng chung được nạp độc lập bởi một plugin loader và webapp loader.
- Class cùng tên xuất hiện tại Common và trong WAR, rồi object từ hai loader bị trao đổi.
- Framework tự tạo child loader cho module hoặc plugin.
- Library dùng static registry ở parent loader giữ object cụ thể của child loader.

Cách tổ chức tốt là đặt **interface hợp đồng thực sự dùng chung** vào loader mà cả bên gửi và bên nhận đều thấy cùng một identity. Các implementation cụ thể có thể ở loader riêng nếu API plugin cho phép. Không đưa class implementation riêng của WAR vào Common chỉ để né lỗi cast.

## 8. Servlet API, JSP, EL và WebSocket: phụ thuộc do container cung cấp

Tomcat cung cấp Servlet API và những API web mà phiên bản Tomcat đó triển khai. Một WAR triển khai lên **Tomcat độc lập** cần API để biên dịch, nhưng không nên mang bản sao API/container implementation vào `WEB-INF/lib`.

Các namespace quan trọng:

| Tomcat | Servlet specification | Namespace |
|---|---|---|
| Tomcat 9.0 | Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.0 | Servlet 5.0 | `jakarta.servlet.*` |
| Tomcat 10.1 | Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11.0 | Servlet 6.1 | `jakarta.servlet.*` |

Với WAR nhắm đến Tomcat 10.1, ví dụ Maven:

```xml
<packaging>war</packaging>

<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>
</dependencies>
```

Tương đương ở Gradle:

```groovy
plugins {
    id 'java'
    id 'war'
}

dependencies {
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    testImplementation 'jakarta.servlet:jakarta.servlet-api:6.0.0'
}
```

Scope `provided` của Maven và `compileOnly` của Gradle giúp có API lúc biên dịch nhưng tránh đưa nó thành thư viện runtime của WAR theo cấu hình tiêu chuẩn. Với Tomcat 9, dependency phải theo `javax.servlet` và Servlet 4.0.

Các package Java SE như `javax.sql`, `javax.crypto` hay `javax.net` không bị chuyển sang `jakarta.*` chỉ vì ứng dụng chạy Tomcat 10+. Đừng thay tất cả chuỗi `javax.` bằng `jakarta.` trong dự án.

## 9. Khi nào đặt JDBC driver trong Tomcat lib?

JDBC cho thấy rõ sự khác biệt giữa **code do Tomcat quản lý** và **code do WAR quản lý**.

### Tình huống A: DataSource do Tomcat/JNDI quản lý

Nếu bạn khai báo DataSource trên Tomcat và container chịu trách nhiệm tạo connection pool, driver thường cần nằm ở classloader mà thành phần tạo pool có thể thấy. Một cách triển khai phổ biến là đặt JDBC driver vào `CATALINA_BASE/lib`, sau đó restart Tomcat.

Ví dụ tài nguyên trong Context descriptor:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDb"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        maxTotal="30"
        maxIdle="10" />
</Context>
```

Mật khẩu và các bí mật kết nối cần được cấp qua cơ chế bảo mật phù hợp của môi trường, không lưu trực tiếp trong ví dụ hoặc source control. Ví dụ trên minh họa cách khai báo, chưa phải cấu hình production hoàn chỉnh.

Trong ứng dụng:

```java
Context initial = new InitialContext();
DataSource source = (DataSource) initial.lookup(
    "java:comp/env/jdbc/OrdersDb"
);

try (Connection connection = source.getConnection()) {
    // Truy vấn dữ liệu.
}
```

Các kiểu `javax.sql.DataSource` và `java.sql.Connection` thuộc Java SE. Ứng dụng không cần đóng gói JDBC API; nó chỉ cần driver ở đúng classloader của thành phần khởi tạo pool. Cần xác nhận `factory`, driver, cách khai báo Resource và provider tương ứng theo bản Tomcat thực tế.

### Tình huống B: Pool do ứng dụng quản lý

Nếu WAR tự khởi tạo HikariCP hoặc một pool tương tự, driver thường có thể đặt trong `WEB-INF/lib` cùng với pool và code nghiệp vụ. Khi redeploy, ứng dụng phải đóng pool và giải phóng tài nguyên.

Không đặt driver vào cả Common `lib` và WAR theo thói quen. Hãy xác định **ai tạo DataSource/pool** và loader nào cần thấy driver. Việc driver được `DriverManager` phát hiện qua `ServiceLoader` còn chịu ảnh hưởng của TCCL và cách thư viện đăng ký driver.

## 10. Những thư viện nên để riêng trong WEB-INF/lib

Thường nên giữ trong WAR khi thư viện do ứng dụng trực tiếp sử dụng và không cần container truy cập:

- JSON serializer/deserializer như Jackson.
- HTTP client của ứng dụng.
- ORM và persistence integration do ứng dụng quản lý.
- Validation hoặc mapping library riêng của ứng dụng.
- Domain module và các thư viện nghiệp vụ nội bộ.
- Logging façade/provider của ứng dụng, theo kiến trúc logging đã chọn.

Ví dụ `/orders` dùng Jackson bản A còn `/reports` dùng bản B. Khi hai WAR tự đóng gói và dùng webapp loader riêng, chúng có thể được triển khai độc lập, miễn không đưa các class Jackson dùng chung đó vào giao diện giao tiếp giữa hai loader.

Không phải JAR nào có tên `jakarta` hoặc `javax` cũng đều do Tomcat cung cấp. Phải biết chính xác Tomcat triển khai specification nào. Ví dụ Tomcat không phải máy chủ Jakarta EE đầy đủ, và không tự cung cấp mọi thư viện ứng dụng thường dùng.

## 11. Khi nào nên chủ động chia sẻ thư viện ở Common/Shared?

Chia sẻ có thể hợp lý khi:

- Một thành phần Tomcat phải trực tiếp nạp class, như driver của pool được quản lý bởi container.
- Nhiều ứng dụng bắt buộc dùng cùng một bản thư viện với hợp đồng tương thích rõ ràng.
- Đội vận hành muốn kiểm soát bản thư viện qua cấu hình từng Tomcat instance.
- Một extension của container cần có mặt trước khi ứng dụng được deploy.

Nhưng cần cân nhắc chi phí:

| Tiêu chí | Chia sẻ ở Common/Shared | Đóng gói theo WAR |
|---|---|---|
| Kiểm soát phiên bản | Tập trung | Theo release ứng dụng |
| Phạm vi ảnh hưởng nâng cấp | Có thể nhiều ứng dụng | Thường một ứng dụng |
| Yêu cầu restart | Thường restart instance | Thường redeploy WAR |
| Khả năng chạy nhiều version | Hạn chế khi cùng loader | Tốt nhờ webapp loader riêng |
| Giám sát dependency | Phải quản lý cả server image và WAR | Chủ yếu qua SBOM/dependency tree của WAR |
| Rủi ro rò rỉ classloader | Shared static registry có thể giữ object webapp | Thread/resource của ứng dụng có thể giữ loader cũ |

Nếu muốn **chỉ chia sẻ giữa các WAR nhưng không mở thư viện cho thành phần server nội bộ**, có thể cấu hình `shared.loader` theo tài liệu phiên bản Tomcat. Với cấu hình mặc định, Shared và Server loader thường không được tách riêng; Common đảm nhiệm vai trò chung.

Một khi JAR đã ở loader chung, việc cập nhật nó cần được kiểm thử với **tất cả ứng dụng phụ thuộc**. Hãy quản lý nó như một phần của bản phát hành Tomcat instance, có phiên bản và phương án rollback riêng.

## 12. Kiểm tra JAR trùng và dependency bắc cầu

JAR bị đưa vào WAR ngoài ý muốn thường do dependency transitively kéo theo API container hoặc thư viện mà ops đã đặt ở Common.

Với Maven:

```bash
mvn dependency:tree
mvn dependency:tree -Dincludes=jakarta.servlet:jakarta.servlet-api
mvn package
jar tf target/orders.war
```

Với Gradle và plugin `war`:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency jakarta.servlet-api --configuration runtimeClasspath
./gradlew war
jar tf build/libs/orders.war
```

Kiểm tra JAR API container trong WAR trên Linux:

```bash
jar tf target/orders.war | grep -Ei \
  'WEB-INF/lib/.*(servlet-api|jakarta.servlet|catalina|coyote)'
```

Trên Windows PowerShell:

```powershell
jar tf .\target\orders.war |
  Select-String 'WEB-INF/lib/.*(servlet-api|jakarta.servlet|catalina|coyote)'
```

Các lệnh này là bộ lọc tên file để phát hiện sớm. Chúng không tìm được class trùng khi JAR bị đổi tên hoặc *shaded*. Nếu nghi ngờ, cần kiểm tra nội dung bytecode/JAR và nguồn dependency.

Nếu phát hiện `jakarta.servlet-api.jar` trong WAR triển khai trên Tomcat 10.1, sửa Maven scope/Gradle configuration hoặc exclusion phù hợp và build lại. Nếu phát hiện class library ở cả Common và WAR, cần quyết định một nơi sở hữu phiên bản, sau đó kiểm chứng runtime loader thực tế.

## 13. Xác định class được nạp từ đâu

Khi ứng dụng nạp sai bản thư viện, hãy in defining loader và nguồn bytecode:

```java
Class<?> type = com.example.orders.OrderService.class;

ClassLoader loader = type.getClassLoader();
CodeSource source = type.getProtectionDomain().getCodeSource();

System.out.println("Class: " + type.getName());
System.out.println("Loader: " + loader);
System.out.println(
    "Source: " + (source == null ? "<unknown>" : source.getLocation())
);
```

Lưu ý `getClassLoader()` có thể trả `null` cho class nền tảng được nạp bởi Bootstrap loader. `CodeSource` cũng có thể `null`, nên cần kiểm tra trước khi truy cập.

Ở runtime, hãy đối chiếu URL/JAR thực tế với:

- `CATALINA_BASE/lib` và `CATALINA_HOME/lib`.
- `WEB-INF/classes` và `WEB-INF/lib` của đúng Context.
- Các `shared.loader`/`server.loader` nếu được khai báo.
- Nội dung WAR mà pipeline thực sự đã triển khai.
- Version trên compile classpath và runtime classpath.

Với JVM hỗ trợ `jcmd`, có thể điều tra loader:

```bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
```

Các diagnostic command phụ thuộc phiên bản JDK. Xác minh bằng `jcmd <pid> help` trước khi chạy. Bật log class loading chỉ trong giai đoạn điều tra vì output có thể rất lớn.

## 14. Resource và ServiceLoader đi theo phạm vi nào?

JAR không chỉ chứa `.class` mà còn có cấu hình, resource bundle và service provider descriptor dưới `META-INF/services`. Thứ tự tìm resource cũng chịu ảnh hưởng classloader.

Ví dụ tìm mọi file cùng tên:

```java
ClassLoader loader =
    Thread.currentThread().getContextClassLoader();

Enumeration<URL> urls = loader.getResources("application.properties");
while (urls.hasMoreElements()) {
    System.out.println(urls.nextElement());
}
```

Nếu cả Common và WAR có `application.properties`, code gọi `getResource()` có thể lấy một trong các bản tùy loader và thứ tự delegation. Khi cần debug, `getResources()` giúp xác định tất cả candidate URL.

`ServiceLoader` có thể dùng **Thread Context ClassLoader (TCCL)** để phát hiện implementation. Các thư viện ở loader cha đôi khi cần TCCL trỏ đến Webapp ClassLoader để thấy provider của ứng dụng.

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(appLoader);
    // Thao tác cần tìm provider hoặc resource của ứng dụng.
} finally {
    thread.setContextClassLoader(previous);
}
```

Không thay đổi TCCL rồi bỏ quên khôi phục. Thread pool sống lâu có thể giữ reference đến Webapp ClassLoader cũ và ngăn ứng dụng được garbage collector thu hồi sau undeploy.

## 15. Redeploy, reload và memory leak

Khi WAR được redeploy, Tomcat tạo Webapp ClassLoader mới cho phiên bản ứng dụng mới. Loader cũ chỉ được GC thu hồi khi không còn reference sống.

Các nguồn giữ classloader cũ:

- Executor/thread/scheduler do ứng dụng tạo mà chưa dừng.
- `ThreadLocal` của webapp gắn với thread pool sống lâu.
- TCCL trỏ đến loader của Context cũ.
- JDBC driver hoặc pool đăng ký toàn cục mà không được đóng.
- Static registry/cache trong library ở Common giữ object hoặc callback của ứng dụng.
- Logging framework tạo thread nền hoặc callback chưa được hủy.

Nếu một static map nằm trong library của Common chứa object của WAR, map đó có thể sống lâu hơn WAR và giữ toàn bộ classloader cũ. Đó là một lý do cần tránh lưu object đặc thù ứng dụng trong global registry không có cleanup.

Quy trình dọn tài nguyên trong `ServletContextListener.contextDestroyed()` hoặc lifecycle của framework nên gồm dừng nhận việc, đóng executor/pool/client, bỏ đăng ký listener/driver do ứng dụng sở hữu, xóa ThreadLocal và giải phóng reference thích hợp. Không giả định Tomcat tự dọn mọi resource hoặc reload sẽ xóa class ở Common.

## 16. Troubleshooting theo triệu chứng

| Triệu chứng | Khả năng cần kiểm tra | Hành động |
|---|---|---|
| `ClassNotFoundException` khi container tạo DataSource | Driver chỉ nằm trong WAR nhưng pool ở loader container | Đặt driver ở loader mà factory nhìn thấy; kiểm tra cấu hình Resource |
| `NoClassDefFoundError` khi gọi library | Dependency runtime thiếu hoặc khởi tạo class trước đó đã thất bại | Kiểm tra WAR, `Caused by` và dependency tree |
| `NoSuchMethodError` | Compile với một phiên bản nhưng runtime nạp phiên bản khác | In CodeSource và defining loader |
| `ClassCastException` với cùng tên class | Hai defining loader giữ hai bản class không tương thích | So sánh object Class và loader hai phía |
| `ServiceConfigurationError` | Provider không thấy qua TCCL hoặc descriptor lỗi | Kiểm tra `META-INF/services`, loader và API interface |
| Library thay trong Common nhưng app vẫn dùng bản cũ | Common loader chưa được tạo lại | Restart Tomcat đúng instance, xác minh lại JAR |
| Một WAR chạy nhưng WAR khác lỗi sau cập nhật Common | Shared library làm thay đổi phiên bản ứng dụng phụ thuộc | Khôi phục bản chung hoặc chuyển dependency vào WAR |
| Heap tăng sau mỗi lần redeploy | Webapp ClassLoader cũ còn bị giữ | Thread dump, heap dump, TCCL, global registry và cleanup |
| WAR chứa `javax.servlet` nhưng chạy Tomcat 10+ | Namespace không tương thích | Migrate sang Jakarta và dùng dependency đúng scope |

Đọc stack trace **từ nguyên nhân gốc**, đặc biệt các dòng `Caused by`. Một lỗi liên quan classloader có thể chỉ xuất hiện sau khi Servlet/Listener khởi tạo, dù thông báo bên ngoài là lỗi startup chung.

## 17. Bài thực hành: hai WAR dùng hai phiên bản thư viện

Bài thực hành có thể thực hiện trên một Tomcat kiểm thử:

1. Chuẩn bị hai WAR `orders.war` và `reports.war`; mỗi WAR dùng một phiên bản khác nhau của cùng thư viện tiện ích.
2. Đặt JAR vào `WEB-INF/lib` của từng WAR và triển khai đồng thời.
3. Tạo một endpoint thử nghiệm ở mỗi WAR in tên class, defining loader và CodeSource của thư viện.
4. Xác minh hai endpoint nạp thư viện từ hai WAR riêng, rồi lần lượt redeploy từng WAR.
5. Đặt bản thư viện thứ ba vào một thư mục Common **trên Tomcat kiểm thử**, restart instance và kiểm tra lại kết quả với thứ tự delegation mặc định.
6. Trong môi trường thử nghiệm, thay đổi `delegate` của một Context rồi quan sát phiên bản thư viện được chọn.
7. Dọn cấu hình thử nghiệm, trả lại bộ JAR ban đầu và ghi kết quả trước/sau.

Kết quả kỳ vọng là người học xác định được **nơi lớp được định nghĩa** và **ảnh hưởng của delegation** từ chính output runtime; không suy luận chỉ dựa trên tên JAR ở filesystem. Không nên thay thư viện Common hay delegation trên production để làm thí nghiệm.

## 18. Checklist khi đóng gói và triển khai production

- [ ] Xác định rõ artifact là WAR chạy trên Tomcat độc lập hay ứng dụng nhúng Tomcat; dependency scope của hai mô hình khác nhau.
- [ ] Kiểm tra `CATALINA_HOME`, `CATALINA_BASE` và `common.loader` của đúng instance.
- [ ] Xác nhận library nào do container cần nạp trực tiếp, library nào chỉ thuộc ứng dụng.
- [ ] Đặt thư viện nghiệp vụ trong `WEB-INF/lib` trừ khi có lý do chia sẻ rõ ràng.
- [ ] Không đóng gói bản Servlet/JSP/EL/WebSocket API đã được Tomcat cung cấp.
- [ ] Dùng `provided` hoặc `compileOnly` cho Servlet API đúng phiên bản.
- [ ] Chọn đúng namespace Servlet `javax`/`jakarta` theo Tomcat target.
- [ ] Với JNDI DataSource của container, kiểm tra classloader nhìn thấy JDBC driver.
- [ ] Không để library trùng ở Common và WAR nếu chưa đánh giá rủi ro version/class identity.
- [ ] Kiểm tra dependency tree, nội dung WAR và các JAR trong server `lib`.
- [ ] In classloader/CodeSource khi có lỗi liên kết hoặc sai version.
- [ ] Kiểm tra TCCL và ServiceLoader khi plugin/provider không được phát hiện.
- [ ] Thử restart/redeploy, đóng executor và tài nguyên để tránh classloader leak.
- [ ] Ghi rõ những ứng dụng phụ thuộc shared JAR trước khi nâng cấp Tomcat instance.
- [ ] Có phương án rollback cho cả WAR và shared library cùng cấu hình loader.

Vị trí của JAR xác định phạm vi ảnh hưởng của dependency. **`WEB-INF/lib` ưu tiên tính độc lập của từng web application**, còn **Tomcat `lib` đặt thư viện trong phạm vi container và các ứng dụng dùng chung**. Chọn nơi đặt dựa trên thành phần thực sự cần nạp class, kết hợp đúng dependency scope, kiểm tra classloader runtime và quản lý vòng đời tài nguyên là cách giảm xung đột phiên bản, lỗi triển khai và rò rỉ bộ nhớ trong Tomcat.
