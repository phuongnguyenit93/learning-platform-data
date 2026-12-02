# Servlet API và nguy cơ đóng gói trùng API container

Servlet API là hợp đồng mà web application dùng để giao tiếp với servlet container. Tomcat cung cấp implementation của hợp đồng này khi triển khai WAR. Vì vậy, WAR thông thường cần biên dịch với Servlet API tương thích nhưng không đóng gói thêm một bản Servlet API vào `WEB-INF/lib`.

Nếu đóng gói sai, ứng dụng có thể chạy với API khác phiên bản container cung cấp, gặp lỗi liên kết class, lỗi kiểu dữ liệu hoặc thất bại khi deploy. Rủi ro còn tăng khi chuyển ứng dụng giữa Tomcat 9 dùng namespace `javax.servlet` và Tomcat 10 trở lên dùng namespace `jakarta.servlet`. Cần chọn đúng API theo phiên bản đích và khai báo dependency ở phạm vi chỉ phục vụ biên dịch/kiểm thử.

## 1. Servlet API là hợp đồng giữa ứng dụng và container

Servlet API định nghĩa các kiểu mà ứng dụng web sử dụng, ví dụ:

- `Servlet`, `HttpServlet` và `Filter` để xử lý request.
- `ServletRequest`, `HttpServletRequest` và các kiểu response.
- `ServletContext`, `ServletConfig` để truy cập môi trường ứng dụng.
- `HttpSession` để quản lý session.
- Annotation như `@WebServlet`, `@WebFilter` và `@WebListener`.
- Các kiểu hỗ trợ async, multipart, listener và dispatch.

API mô tả tên class/interface, phương thức, annotation và quy tắc mà ứng dụng được phép sử dụng. Container hiện thực các hợp đồng đó: tạo request/response, quản lý Servlet lifecycle, gọi Filter Chain, quản lý session, xử lý mapping và tích hợp với Connector.

Có thể hình dung:

```mermaid
flowchart LR
    CLIENT["HTTP client"]
    CONNECTOR["Tomcat Connector"]
    CONTAINER["Tomcat Servlet container<br/>Servlet API implementation"]
    APP["WAR application<br/>Servlet / Filter / Listener"]
    API["Servlet API<br/>Compile-time contract"]
    CLIENT --> CONNECTOR --> CONTAINER --> APP
    API -. "compile against" .-> APP
    CONTAINER -. "implements and provides" .-> API
```

Ứng dụng biên dịch dựa trên API để biết cách gọi container. Khi deploy, Tomcat cung cấp các lớp API và implementation cần thiết. Với WAR chạy trên Tomcat bên ngoài, ứng dụng không cần mang theo implementation của Servlet container.

Cần phân biệt ba loại dependency:

| Loại | Ví dụ | Nơi cung cấp khi chạy WAR |
|---|---|---|
| Specification API | Servlet API, JSP API, EL API | Container tương thích |
| Container implementation | Catalina, Coyote, Jasper của Tomcat | Bản cài Tomcat |
| Thư viện riêng của ứng dụng | Jackson, thư viện nghiệp vụ, JDBC driver nếu ứng dụng tự quản lý | Thường nằm trong `WEB-INF/lib` hoặc được cung cấp có chủ đích ở shared classpath |

Không nên đóng gói toàn bộ thư viện Tomcat vào WAR để “đảm bảo đủ dependency”. Làm vậy trộn lẫn ranh giới giữa ứng dụng và container, gây xung đột classloader và khiến artifact phụ thuộc vào chi tiết triển khai của một máy chủ cụ thể.

## 2. Tomcat cung cấp API nào?

Tomcat là Servlet container. Tùy phiên bản, nó triển khai các specification web như Servlet, Pages/JSP, Expression Language, WebSocket và các thành phần liên quan. Các API tương ứng được cung cấp bởi Tomcat khi ứng dụng được triển khai.

Một số file thư viện trong bản phân phối Tomcat có thể chứa API hoặc implementation. Không nên sao chép chúng vào `WEB-INF/lib` của ứng dụng WAR.

Ví dụ, một ứng dụng dùng `jakarta.servlet.http.HttpServlet` cần dependency `jakarta.servlet-api` để biên dịch. Khi chạy trên Tomcat 10.1, Tomcat cung cấp Servlet API tương ứng. WAR không cần đóng gói JAR API đó.

Quy tắc này áp dụng tương tự với API khác do container cung cấp. Hãy kiểm tra specification và phiên bản Tomcat đích trước khi chọn dependency cho JSP, EL hoặc WebSocket. Nếu ứng dụng dùng một thư viện không thuộc specification được Tomcat cung cấp, thư viện đó vẫn cần được đóng gói hoặc cung cấp bằng cơ chế shared library đã được quản lý.

## 3. Namespace javax và jakarta: ranh giới tương thích quan trọng

Từ Jakarta EE 9, các API Java EE được chuyển từ namespace `javax.*` sang `jakarta.*`. Thay đổi này ảnh hưởng trực tiếp đến Servlet API.

| Nền tảng Tomcat | Servlet specification | Namespace Servlet |
|---|---:|---|
| Tomcat 9.0 | Servlet 4.0 | `javax.servlet.*` |
| Tomcat 10.0 | Servlet 5.0 | `jakarta.servlet.*` |
| Tomcat 10.1 | Servlet 6.0 | `jakarta.servlet.*` |
| Tomcat 11.0 | Servlet 6.1 | `jakarta.servlet.*` |

Bảng này giúp chọn họ API. Ngoài namespace, cần kiểm tra mức Java, specification và các thay đổi API của phiên bản Tomcat mục tiêu.

Ví dụ, class được biên dịch với:

```java
import javax.servlet.http.HttpServlet;
```

không thể được coi là cùng một kiểu với:

```java
import jakarta.servlet.http.HttpServlet;
```

Tên nhị phân của hai class khác nhau. Một class triển khai `javax.servlet.Servlet` không tự động triển khai `jakarta.servlet.Servlet`. Vì vậy, WAR biên dịch cho Tomcat 9 không thể chỉ đổi tên file WAR rồi chạy nguyên trạng trên Tomcat 10+.

### Không thay thế mọi javax thành jakarta

Chỉ những API thuộc Java EE/Jakarta EE được chuyển namespace mới cần đổi. Các package Java SE vẫn giữ namespace `javax.*` nếu thuộc JDK, ví dụ `javax.crypto`, `javax.net` và `javax.sql`.

Không thực hiện thay thế chuỗi `javax.` trên toàn repository. Cần phân loại import, dependency, descriptor XML, TLD, service provider và cấu hình framework theo API thực sự được chuyển đổi.

### Chọn dependency đúng phiên bản

Với ứng dụng chạy trên Tomcat 9, dùng Servlet API thuộc họ `javax.servlet`. Với Tomcat 10.1, dùng họ `jakarta.servlet` và API tương ứng Servlet 6.0. Không lấy phiên bản dependency mới nhất một cách tự động nếu container đích chưa hỗ trợ specification đó.

## 4. Vì sao không đóng gói Servlet API trong WAR?

WAR thông thường nên chứa code và thư viện riêng của ứng dụng. Servlet API là dependency do container cung cấp. Nếu đưa JAR API vào WAR, ứng dụng tạo thêm một bản sao của hợp đồng mà container đã cung cấp.

Các rủi ro thường gặp:

- Ứng dụng biên dịch với API mới hơn nhưng Tomcat chỉ cung cấp API cũ hơn.
- Một thư viện transitively kéo Servlet API vào `WEB-INF/lib`.
- Nhiều classloader nhìn thấy các bản class cùng tên nhưng không cùng identity.
- Một môi trường container có quy tắc delegation khác môi trường kiểm thử.
- WAR chứa các lớp container implementation như Catalina/Coyote, tạo xung đột với bản Tomcat đang chạy.
- Ứng dụng hoạt động trên máy phát triển nhưng lỗi khi deploy lên server thật.

Trên Tomcat, web application classloader có các quy tắc đặc biệt: những lớp nền tảng Java và các API mà Tomcat triển khai được ưu tiên nạp từ classloader cha. Vì vậy, một JAR Servlet API nằm trong `WEB-INF/lib` không nhất thiết ghi đè được API do Tomcat cung cấp. Tuy nhiên, việc đóng gói trùng vẫn là sai cấu hình: nó làm artifact không rõ dependency, có thể gây lệch compile/runtime và tạo vấn đề khi chuyển container hoặc dùng classloader tùy chỉnh.

Ví dụ tình huống:

- Ứng dụng biên dịch với Servlet API phiên bản có phương thức mới.
- Tomcat đích chỉ cung cấp API cũ hơn.
- Runtime nạp API của container theo quy tắc delegation.
- Code ứng dụng gọi phương thức không tồn tại ở runtime.
- Kết quả có thể là `NoSuchMethodError` hoặc lỗi liên kết tương tự.

Một trường hợp khác là thư viện framework được đóng gói với namespace `javax.servlet` nhưng ứng dụng chạy trên Tomcat 10.1. Container cung cấp `jakarta.servlet`; hai loại không tương thích dù tên phương thức nhìn giống nhau.

## 5. Khai báo đúng dependency trong Maven

Với WAR chạy trên Tomcat 10.1, khai báo Servlet API ở scope `provided`:

```xml
<dependencies>
    <dependency>
        <groupId>jakarta.servlet</groupId>
        <artifactId>jakarta.servlet-api</artifactId>
        <version>6.0.0</version>
        <scope>provided</scope>
    </dependency>

    <!-- Các dependency riêng của ứng dụng -->
</dependencies>
```

`provided` có ý nghĩa:

- Dependency có mặt trên compile classpath để biên dịch Servlet, Filter và Listener.
- Dependency được cung cấp khi kiểm thử theo mô hình Maven.
- Dependency không được đóng gói như thư viện runtime thông thường vào WAR.
- Container đích chịu trách nhiệm cung cấp API khi ứng dụng chạy.

Với Tomcat 9, dùng dependency thuộc namespace cũ, ví dụ:

```xml
<dependency>
    <groupId>javax.servlet</groupId>
    <artifactId>javax.servlet-api</artifactId>
    <version>4.0.1</version>
    <scope>provided</scope>
</dependency>
```

Không khai báo đồng thời cả hai dependency `javax.servlet-api` và `jakarta.servlet-api` trong cùng một WAR chỉ để hỗ trợ hai đời Tomcat. Một artifact nên nhắm đến một namespace và một nền tảng runtime xác định. Nếu cần phát hành cho hai thế hệ container, tạo hai build profile/artifact riêng hoặc chuyển đổi ứng dụng có kiểm soát.

## 6. Khai báo đúng dependency trong Gradle

Với dự án Gradle sử dụng plugin `war`, dùng `compileOnly` cho API mà Tomcat cung cấp:

```groovy
plugins {
    id 'java'
    id 'war'
}

dependencies {
    compileOnly 'jakarta.servlet:jakarta.servlet-api:6.0.0'

    testImplementation 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'

    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

`compileOnly` đưa API vào compile classpath của source chính nhưng không đưa nó vào runtime classpath dùng để đóng gói WAR. `testImplementation` chỉ phục vụ test; WAR task không đóng gói dependency của test.

Kiểm tra lại dependency configuration nếu dự án dùng convention plugin, custom WAR task hoặc tự tạo configuration. Không nên giả định mọi plugin nội bộ đều giữ đúng semantics của `compileOnly`.

Với Tomcat 9, thay dependency bằng:

```groovy
dependencies {
    compileOnly 'javax.servlet:javax.servlet-api:4.0.1'
    testImplementation 'javax.servlet:javax.servlet-api:4.0.1'
}
```

Không dùng `implementation` hoặc `runtimeOnly` cho Servlet API trong một WAR thông thường, vì các cấu hình đó có thể khiến API được đưa vào artifact.

## 7. Phân biệt API do container cung cấp và thư viện ứng dụng

Không phải mọi dependency có từ `jakarta` hoặc `javax` đều phải đặt provided. Hãy xác định container đích có triển khai specification/API đó hay không.

| Dependency | Cách xử lý điển hình với WAR trên Tomcat |
|---|---|
| Servlet API tương thích với Tomcat | `provided` hoặc `compileOnly` |
| JSP/EL API do phiên bản Tomcat cung cấp | Thường để provided/compileOnly khi ứng dụng cần compile trực tiếp |
| Tomcat Catalina/Coyote implementation | Không đóng gói vào WAR |
| Tomcat embedded core dùng để chạy standalone | Chỉ dùng trong kiến trúc embedded; không đưa tùy tiện vào WAR ngoài |
| Jackson hoặc thư viện nghiệp vụ | Thường đóng gói trong WAR |
| JDBC driver | Đóng gói trong WAR hoặc cung cấp ở shared classpath theo quyết định vận hành |
| Logging API/framework | Theo kiến trúc logging của ứng dụng và container; tránh nhiều binding/provider xung đột |
| Thư viện riêng của framework | Kiểm tra dependency tree và phạm vi classloader trước khi quyết định |

Ví dụ, một ứng dụng dùng Jackson để parse JSON thường cần Jackson ở runtime. Tomcat không tự cung cấp Jackson chỉ vì nó là web server. Ngược lại, `HttpServletRequest` là Servlet API mà Tomcat cung cấp.

Một thư viện có thể phụ thuộc transitively vào Servlet API. Khi đó cần kiểm tra dependency tree và loại trừ dependency API ở scope runtime nếu container sẽ cung cấp. Không loại trừ thư viện implementation mà ứng dụng thực sự cần.

## 8. Classloader của Tomcat và vị trí của API

Tomcat sử dụng hệ thống classloader để tách lớp nền tảng, thư viện dùng chung và từng web application. Mô hình thường được mô tả qua các lớp:

```mermaid
flowchart TB
    BOOT["Bootstrap ClassLoader<br/>Java platform classes"]
    SYSTEM["System ClassLoader<br/>Tomcat startup classes"]
    COMMON["Common ClassLoader<br/>Shared Tomcat libraries"]
    WEB1["Webapp ClassLoader A<br/>WEB-INF/classes + WEB-INF/lib"]
    WEB2["Webapp ClassLoader B<br/>WEB-INF/classes + WEB-INF/lib"]
    BOOT --> SYSTEM --> COMMON
    COMMON --> WEB1
    COMMON --> WEB2
    API["Servlet API / container APIs"]
    COMMON -. "container provides API" .-> API
    WEB1 -. "uses API" .-> API
    WEB2 -. "uses API" .-> API
```

Chi tiết classloader có thể khác theo cấu hình `catalina.properties` và phiên bản. Nhưng các nguyên tắc quan trọng là:

- `WEB-INF/classes` chứa class của ứng dụng.
- `WEB-INF/lib` chứa thư viện runtime của ứng dụng.
- Common classloader cung cấp các thư viện dùng chung và thành phần Tomcat theo cấu hình.
- Mỗi web application có classloader riêng, giúp tách biệt class và tài nguyên giữa các ứng dụng.
- Các API nền tảng và API mà Tomcat triển khai có quy tắc delegation đặc biệt để ứng dụng dùng đúng hợp đồng của container.

Class có cùng tên đầy đủ nhưng được định nghĩa bởi hai classloader khác nhau có thể được JVM coi là hai kiểu khác nhau. Đây là lý do một object từ classloader A không thể luôn ép kiểu sang class cùng tên được nạp bởi classloader B.

### Classloader leak khi redeploy

Nếu một thread do ứng dụng tạo ra vẫn giữ reference đến class của web application sau khi Context bị undeploy, classloader cũ có thể không được garbage collector thu hồi. Executor, ThreadLocal, JDBC driver registration, logging thread hoặc static cache có thể giữ reference ngoài ý muốn.

Khi dùng thư viện hoặc tạo thread trong ứng dụng, cần dừng executor, xóa ThreadLocal, đóng tài nguyên và hủy listener đúng lúc Context dừng. Không đặt bản sao Servlet API trong WAR để cố sửa lỗi classloader; điều đó không giải quyết reference leak.

## 9. Những JAR không nên nằm trong WEB-INF/lib

Với WAR triển khai trên Tomcat bên ngoài, cần kiểm tra và loại khỏi artifact các thư viện container mà runtime đã cung cấp.

Những loại thường không nên đóng gói:

- `servlet-api.jar` hoặc `jakarta.servlet-api-*.jar`.
- `javax.servlet-api-*.jar` khi ứng dụng đích là Tomcat 10+.
- Catalina, Coyote và các JAR nội bộ Tomcat.
- JSP/EL API trùng với specification mà Tomcat đang cung cấp.
- Các bản sao khác phiên bản của thư viện mà container quản lý và yêu cầu dùng chung.

Không phải mọi JAR có tên `tomcat` đều chắc chắn sai: dự án embedded Tomcat có mục tiêu đóng gói khác. Nhưng nếu artifact là WAR được triển khai lên Tomcat độc lập, việc đưa các implementation JAR của Tomcat vào `WEB-INF/lib` thường là dấu hiệu dependency bị cấu hình sai.

Các thư viện ứng dụng như JSON parser, validation library, HTTP client, ORM hoặc JDBC driver thường cần có trong WAR nếu không được cung cấp qua một shared classpath có quản lý. Đừng loại bỏ thư viện chỉ vì tên package của nó gần giống API container.

## 10. Kiểm tra dependency tree trước khi đóng gói

Lỗi đóng gói trùng thường đến từ dependency bắc cầu, không phải dependency khai báo trực tiếp. Vì vậy cần xem cây dependency.

### Maven

Liệt kê dependency liên quan Servlet:

```bash
mvn dependency:tree -Dincludes=javax.servlet:*,jakarta.servlet:*
```

Xem dependency nào kéo API vào:

```bash
mvn dependency:tree -Dverbose
```

Nếu một thư viện kéo API không cần thiết ở runtime, có thể loại trừ tại dependency đó:

```xml
<dependency>
    <groupId>com.example</groupId>
    <artifactId>legacy-web-library</artifactId>
    <version>2.4.0</version>
    <exclusions>
        <exclusion>
            <groupId>javax.servlet</groupId>
            <artifactId>javax.servlet-api</artifactId>
        </exclusion>
    </exclusions>
</dependency>
```

Chỉ thêm exclusion sau khi xác nhận thư viện đó không yêu cầu một API khác ở runtime. Nếu dependency là implementation cần thiết, phải chọn phiên bản tương thích hoặc thay thư viện.

### Gradle

Xem dependency runtime của WAR:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Xem dependency compile:

```bash
./gradlew dependencies --configuration compileClasspath
```

Tìm dependency kéo Servlet API:

```bash
./gradlew dependencyInsight \
  --dependency jakarta.servlet-api \
  --configuration runtimeClasspath
```

Mục tiêu là Servlet API có mặt trên compile classpath nhưng không xuất hiện trong runtime dependency set được đóng gói vào WAR. Với Gradle multi-project, kiểm tra đúng subproject tạo WAR.

## 11. Kiểm tra nội dung file WAR

WAR là một ZIP archive. Có thể liệt kê nội dung bằng JDK `jar` hoặc công cụ ZIP.

Trên Linux:

```bash
jar tf build/libs/orders.war | grep -Ei \
  'WEB-INF/lib/.*(servlet-api|catalina|coyote|jasper)'
```

Trên Windows PowerShell:

```powershell
jar tf .\build\libs\orders.war |
    Select-String -Pattern 'WEB-INF/lib/.*(servlet-api|catalina|coyote|jasper)'
```

Nếu lệnh trả về JAR Servlet API hoặc implementation Tomcat trong `WEB-INF/lib`, hãy xác định dependency nào đưa chúng vào và sửa build configuration. Một WAR hợp lệ thường chứa:

```text
orders.war
├── META-INF/
│   └── MANIFEST.MF
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/...
│   └── lib/
│       ├── jackson-databind-....jar
│       └── application-library-....jar
└── index.html
```

Ví dụ trên không có Servlet API trong `WEB-INF/lib`. Tên và số lượng thư viện thực tế tùy ứng dụng.

Có thể tạo bước kiểm tra trong CI để fail build khi WAR chứa tên artifact không được phép. Tuy nhiên, nên kiểm tra nội dung và tọa độ dependency thay vì chỉ dựa trên tên file, vì một JAR có thể đổi tên mà vẫn chứa class API trùng.

## 12. Các lỗi thường gặp khi API bị trùng hoặc sai namespace

| Lỗi / triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `ClassNotFoundException: javax.servlet...` trên Tomcat 10+ | Ứng dụng hoặc thư viện vẫn tham chiếu namespace cũ | Chuyển ứng dụng và dependency sang Jakarta namespace hoặc dùng công cụ migration có kiểm soát |
| `ClassNotFoundException: jakarta.servlet...` trên Tomcat 9 | Artifact được biên dịch cho Tomcat 10+ | Build lại cho Servlet 4.0/`javax.servlet` |
| `NoSuchMethodError` | Compile API mới hơn API runtime hoặc thư viện không tương thích | So sánh compile classpath với API Tomcat cung cấp |
| `NoClassDefFoundError` | Thiếu class ở runtime, dependency bị loại nhầm hoặc namespace không khớp | Kiểm tra WAR, dependency tree và stack trace đầy đủ |
| `ClassCastException` giữa hai class cùng tên | Class được nạp bởi classloader khác nhau hoặc hai API namespace khác nhau | Xem classloader nguồn, loại JAR trùng và thống nhất API |
| `LinkageError` / `AbstractMethodError` | Bất tương thích binary giữa interface/API và implementation | Đồng bộ phiên bản framework, API và container |
| `Servlet class ... is not a Servlet` | Class không triển khai đúng Servlet API mà container nhận diện | Kiểm tra import namespace và dependency |
| Deploy thất bại khi khởi tạo Filter/Listener | Class được compile với API không phù hợp hoặc thiếu dependency | Kiểm tra class signature, annotation và startup log |

Không chỉ nhìn dòng exception đầu tiên. Đọc toàn bộ `Caused by`, xác định JAR chứa class và classloader đã nạp class đó. Log startup của Tomcat thường cho biết Context nào và component nào thất bại.

## 13. Chuyển ứng dụng từ Tomcat 9 sang Tomcat 10+

Nâng cấp từ Tomcat 9 lên Tomcat 10+ là một thay đổi namespace. Kế hoạch migration nên bao gồm:

1. Liệt kê import `javax.servlet` và API Java EE khác trong source.
2. Xác định framework và thư viện bên thứ ba có bản hỗ trợ Jakarta namespace.
3. Chuyển dependency Servlet API sang `jakarta.servlet-api` phù hợp với phiên bản Tomcat đích.
4. Chuyển `web.xml`, tag library descriptor và cấu hình liên quan sang schema/namespace phù hợp.
5. Kiểm tra `ServiceLoader` metadata, annotation, reflection string và tên class lưu trong cấu hình.
6. Build WAR sạch, kiểm tra dependency tree và nội dung `WEB-INF/lib`.
7. Deploy lên Tomcat mục tiêu trong môi trường staging và kiểm tra toàn bộ endpoint, Filter, Listener, JSP, session và upload.
8. Kiểm tra log startup, runtime linkage error, classloader và hành vi thư viện tích hợp.
9. Chỉ phát hành sau khi có phương án rollback về artifact và container tương thích trước đó.

Apache Tomcat Migration Tool for Jakarta EE có thể hỗ trợ chuyển đổi một số artifact từ Java EE namespace sang Jakarta EE namespace. Công cụ không thay thế việc nâng cấp framework và dependency không tương thích, cũng không bảo đảm mọi cấu hình reflection hoặc tích hợp riêng đều được chuyển đổi đúng. Hãy dùng nó trong pipeline migration có kiểm tra diff và test.

Không dùng một WAR đã chuyển đổi namespace để chạy ngược lại Tomcat 9. Hai artifact có thể cần được build và phát hành riêng.

## 14. WAR bên ngoài và ứng dụng Embedded Tomcat là hai mô hình khác nhau

Quy tắc `provided` áp dụng cho WAR được triển khai lên một Tomcat container đã cài đặt. Trong mô hình embedded, ứng dụng tự khởi tạo Tomcat trong tiến trình Java và cần các dependency runtime của embedded container.

Ví dụ khái niệm:

```java
Tomcat tomcat = new Tomcat();
tomcat.setPort(8080);
tomcat.addWebapp("", "/opt/apps/orders");
tomcat.start();
tomcat.getServer().await();
```

Đây là cách dùng Tomcat embedded ở cấp API, không phải cấu hình WAR thông thường. Với embedded, dependency Tomcat core/implementation có thể cần trên runtime classpath của ứng dụng launcher. Không nên sao chép nguyên quy tắc đóng gói WAR sang mô hình embedded, cũng không nên đưa toàn bộ embedded Tomcat JAR vào một WAR để triển khai lên Tomcat độc lập.

Trước khi chọn scope, hãy trả lời: artifact cuối cùng là WAR chạy trên container bên ngoài, hay executable JAR/ứng dụng tự khởi tạo Tomcat? Hai mô hình có trách nhiệm cung cấp API và implementation khác nhau.

## 15. Checklist dependency trước khi phát hành WAR

- [ ] Xác định Tomcat target và Servlet specification mà phiên bản đó triển khai.
- [ ] Chọn đúng namespace `javax.servlet` hoặc `jakarta.servlet`.
- [ ] Khai báo Servlet API là `provided` trong Maven hoặc `compileOnly` trong Gradle.
- [ ] Kiểm tra dependency bắc cầu để không kéo API vào runtime WAR.
- [ ] Không đóng gói Catalina/Coyote và implementation JAR của Tomcat trong WAR bên ngoài.
- [ ] Kiểm tra JSP, EL, WebSocket API nếu ứng dụng sử dụng.
- [ ] Đóng gói các thư viện ứng dụng thực sự cần tại runtime.
- [ ] Kiểm tra `WEB-INF/lib` sau khi build.
- [ ] Đảm bảo framework và thư viện hỗ trợ namespace của container đích.
- [ ] Kiểm tra descriptor XML, annotation, reflection và ServiceLoader metadata.
- [ ] Deploy thử trên đúng phiên bản Tomcat production target.
- [ ] Theo dõi ClassNotFoundException, NoSuchMethodError, ClassCastException và LinkageError.
- [ ] Lưu artifact theo phiên bản container mục tiêu và có phương án rollback.

Servlet API là hợp đồng do Tomcat cung cấp cho WAR. Ứng dụng cần API trên compile classpath để biên dịch, nhưng WAR triển khai trên container bên ngoài không nên mang một bản sao API hoặc implementation của container. Chọn đúng namespace, đúng specification và đúng dependency scope giúp artifact có ranh giới rõ ràng, giảm lỗi classloader và làm cho việc nâng cấp Tomcat có thể kiểm soát.
