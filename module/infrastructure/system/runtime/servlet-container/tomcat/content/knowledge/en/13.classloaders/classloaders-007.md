# ClassNotFoundException, NoClassDefFoundError và nguyên nhân khác nhau

Trong ứng dụng web Java chạy trên Apache Tomcat, lỗi thiếu class thường xuất hiện lúc deploy WAR, khi Servlet xử lý request đầu tiên, hoặc sau khi nâng cấp dependency. Hai thông báo dễ bị nhầm lẫn nhất là `ClassNotFoundException` và `NoClassDefFoundError`. Cả hai liên quan đến việc JVM không sử dụng được một class, nhưng chúng biểu thị **những tình huống khác nhau trong cơ chế nạp, liên kết và khởi tạo class**. Cách sửa cũng phụ thuộc việc class bị thiếu khỏi runtime, classloader không nhìn thấy nó, hay quá trình khởi tạo class đã thất bại.

Bài này tập trung vào cơ chế classloader trong Tomcat, bố cục WAR/JAR, dependency runtime và quy trình tìm nguyên nhân từ stack trace. Mục tiêu là xác định **class nào cần được tìm**, **classloader nào đang tìm**, **giai đoạn nào thất bại** và **thay đổi nào đã làm runtime khác với môi trường build**.

## 1. Phân biệt nhanh hai lỗi

| Tiêu chí | `ClassNotFoundException` | `NoClassDefFoundError` |
|---|---|---|
| Kiểu Java | Checked exception; kế thừa `ReflectiveOperationException` | `Error`; kế thừa `LinkageError` |
| Tình huống điển hình | Một API được yêu cầu tìm class theo tên nhưng không tìm thấy | JVM không có định nghĩa class cần thiết khi liên kết/sử dụng, hoặc class đã khởi tạo thất bại trước đó |
| Vị trí thường gặp | `Class.forName()`, `ClassLoader.loadClass()`, cơ chế plugin/reflection | `new`, truy cập class/field/method, liên kết dependency, hoặc lần sử dụng sau lỗi `<clinit>` |
| Dạng thông báo | `java.lang.ClassNotFoundException: com.acme.feature.ReportPlugin` | `java.lang.NoClassDefFoundError: com/acme/pdf/PdfRenderer` hoặc `Could not initialize class ...` |
| Cách xử lý đầu tiên | Kiểm tra tên class, loader được gọi và nơi đặt JAR | Kiểm tra class/dependency thật sự có trong runtime và đọc `Caused by` cùng lỗi đầu tiên |
| Có thể do classloader isolation? | Có | Có |

**Không có quy tắc “exception là lúc biên dịch, error là lúc chạy”.** Cả hai có thể phát sinh lúc runtime. Một `ClassNotFoundException` cũng có thể nằm trong chuỗi nguyên nhân của `NoClassDefFoundError` hoặc lỗi deploy do container/framework bọc lại. Phải đọc toàn bộ stack trace, kể cả `Caused by`.

Một tình huống đặc biệt quan trọng: **`NoClassDefFoundError: Could not initialize class ...` không nhất thiết là thiếu file `.class`.** Class có thể đã được tìm thấy và nạp thành công, nhưng static initializer đã ném exception ở lần sử dụng trước.

## 2. JVM làm gì khi gặp một class?

Quá trình sử dụng class gồm nhiều bước khái quát:

```mermaid
flowchart LR
    A[Code yêu cầu class] --> B[Loading: tìm bytecode và tạo Class]
    B --> C[Linking: verify, prepare, resolve]
    C --> D[Initialization: chạy static initializer]
    D --> E[Sử dụng class]
    B --> F[ClassNotFoundException từ API nạp theo tên]
    C --> G[LinkageError như NoClassDefFoundError]
    D --> H[ExceptionInInitializerError hoặc lỗi gốc]
    H --> I[Lần dùng sau có thể NoClassDefFoundError]
```

- **Loading:** classloader tìm định nghĩa class bằng tên nhị phân, ví dụ `com.acme.pdf.PdfRenderer`, đọc bytecode và tạo đối tượng `Class`.
- **Linking:** JVM xác minh bytecode, cấp phát các cấu trúc tĩnh và giải quyết tham chiếu đến những class, interface, field hoặc method liên quan. Việc resolve có thể diễn ra theo nhu cầu, không bắt buộc giải quyết mọi tham chiếu ngay lúc nạp.
- **Initialization:** JVM chạy `<clinit>` sinh từ static field initializer và static block khi class cần được khởi tạo lần đầu. Lỗi trong bước này có thể khiến class bị đánh dấu khởi tạo thất bại trong classloader đó.

`ClassLoader.loadClass(name)` theo cách gọi thông thường chỉ yêu cầu nạp class; nó **không mặc định chạy static initializer**. Ngược lại, `Class.forName(name)` dạng một tham số thường yêu cầu khởi tạo class. Overload `Class.forName(name, false, loader)` cho phép tìm class mà chưa chủ động khởi tạo nó. Sự khác biệt này rất hữu ích khi chẩn đoán lỗi chỉ xuất hiện trong static initializer.

## 3. ClassNotFoundException: không tìm được class theo tên

Ví dụ ứng dụng cho phép bật một plugin tùy chọn bằng tên class:

```java
String pluginClassName = "com.example.plugins.AuditExporter";

try {
    Class<?> pluginClass = Class.forName(pluginClassName);
    Object plugin = pluginClass.getDeclaredConstructor().newInstance();
} catch (ClassNotFoundException e) {
    // Tên class hoặc vị trí JAR không phù hợp với classloader đang dùng.
    throw new IllegalStateException("Không nạp được plugin: " + pluginClassName, e);
}
```

Nếu không có `AuditExporter.class` trong phạm vi mà classloader này có thể tìm thấy, API ném `ClassNotFoundException`.

Các nguyên nhân thường gặp:

1. Tên class trong cấu hình hoặc `web.xml` bị sai package, sai chữ hoa/thường hoặc đã đổi tên khi refactor.
2. JAR chứa class không được đóng gói trong WAR hoặc không có ở runtime classpath.
3. JAR nằm ở classloader khác không nhìn thấy được từ classloader đang thực hiện tra cứu.
4. Một thư viện plugin tự dùng classloader riêng nhưng không thêm đường dẫn plugin vào loader đó.
5. Khác biệt giữa máy phát triển và Linux production: tên file hoặc tài nguyên có phân biệt chữ hoa/thường.

Ví dụ log:

```text
java.lang.ClassNotFoundException: com.example.plugins.AuditExporter
    at org.apache.catalina.loader.WebappClassLoaderBase.loadClass(...)
    at java.lang.Class.forName(...)
    at com.example.plugins.PluginRegistry.load(...)
```

Ở đây, dòng đầu nêu class được tìm theo tên; stack trace cho biết `WebappClassLoaderBase` và logic plugin có tham gia tìm class. Cần kiểm tra WAR của **đúng ứng dụng** đang nhận request, cùng vị trí các JAR của plugin.

`ClassNotFoundException` là checked exception nên khi gọi API khai báo ném nó, mã nguồn phải xử lý hoặc khai báo `throws`. Điều này khác với `NoClassDefFoundError`, vốn là `Error` và thông thường không nên được bắt để tiếp tục chạy ứng dụng như thể không có lỗi.

## 4. NoClassDefFoundError: class cần dùng không khả dụng

Giả sử `ReportService` được biên dịch với thư viện `pdf-engine.jar`:

```java
import com.acme.pdf.PdfRenderer;

public class ReportService {
    public byte[] generate(Report report) {
        PdfRenderer renderer = new PdfRenderer();
        return renderer.render(report);
    }
}
```

Khi build, compiler thấy `PdfRenderer`. Nhưng nếu file WAR chạy trên Tomcat không chứa thư viện đó và class cũng không có trong classloader parent thích hợp, lúc JVM cần giải quyết tham chiếu có thể xuất hiện:

```text
java.lang.NoClassDefFoundError: com/acme/pdf/PdfRenderer
    at com.example.ReportService.generate(ReportService.java:...)
Caused by: java.lang.ClassNotFoundException: com.acme.pdf.PdfRenderer
    at org.apache.catalina.loader.WebappClassLoaderBase.loadClass(...)
```

Tên có dấu `/` trong `NoClassDefFoundError` là cách biểu diễn internal name của JVM, tương ứng với `com.acme.pdf.PdfRenderer`. Tên có dấu `.` trong `ClassNotFoundException` là binary name Java thường gặp.

Trong tình huống này, **class trực tiếp gọi là `ReportService` có thể tồn tại đầy đủ**. Class thiếu thật sự là `PdfRenderer` hoặc một dependency khác mà `ReportService` tham chiếu. Sửa bằng cách bảo đảm dependency runtime được đóng gói và được classloader thích hợp nhìn thấy; chỉ copy thêm `ReportService.class` không giải quyết nguyên nhân.

Một `NoClassDefFoundError` cũng có thể xuất hiện khi JAR chứa class tồn tại nhưng class phụ thuộc của nó thiếu, khi binary không còn tương thích, hoặc sau khi class được tìm thấy mà initialization thất bại. Đừng chỉ suy luận “không tìm thấy file” từ tên error.

## 5. Trường hợp khó: class có tồn tại nhưng static initialization thất bại

Xét class sau:

```java
package com.example.config;

public final class Settings {
    static {
        if (Boolean.getBoolean("demo.failInit")) {
            throw new IllegalStateException("Cấu hình không hợp lệ");
        }
    }

    public static String mode() {
        return "ready";
    }
}
```

Nếu chạy với `-Ddemo.failInit=true`, khi class được khởi tạo lần đầu, JVM chạy static block và nhận `IllegalStateException`. Lỗi ban đầu có thể được bao bởi:

```text
java.lang.ExceptionInInitializerError
Caused by: java.lang.IllegalStateException: Cấu hình không hợp lệ
```

Sau thất bại này, JVM đánh dấu class là khởi tạo lỗi đối với defining classloader đang dùng. Lần sử dụng tiếp theo của class trong cùng classloader có thể tạo:

```text
java.lang.NoClassDefFoundError: Could not initialize class com.example.config.Settings
```

Ở đây `Settings.class` **có mặt** và đã được nạp. Việc thêm JAR lần nữa không xử lý được vấn đề. Cần truy tìm **lần lỗi đầu tiên**, thường nằm trong log khởi động hoặc request đầu tiên, để xem database, secret, cấu hình hay tài nguyên nào làm static initializer thất bại.

Trong môi trường Tomcat, lỗi khởi tạo class thường có thể liên quan tới static field tạo connection, đọc file cấu hình, đăng ký native library hoặc gọi service từ static block. Tránh I/O nặng và dependency không ổn định trong static initializer; nên khởi tạo tài nguyên theo vòng đời ứng dụng có log, timeout, cleanup và thông báo lỗi rõ ràng.

## 6. Ranh giới classloader của Tomcat

Tomcat tách classloader của container khỏi classloader của các web application. Cấu trúc được giản lược như sau:

```mermaid
flowchart TD
    J[Bootstrap / platform classes] --> S[System classloader]
    S --> C[Common classloader: Tomcat lib]
    C --> W1[WebappClassLoader: orders.war]
    C --> W2[WebappClassLoader: catalog.war]
    W1 --> L1[WEB-INF/classes và WEB-INF/lib]
    W2 --> L2[WEB-INF/classes và WEB-INF/lib]
```

Về nơi đặt class:

| Vị trí | Vai trò và khả năng nhìn thấy |
|---|---|
| `WEB-INF/classes` của một WAR | Class do ứng dụng đó định nghĩa, thuộc phạm vi web application |
| `WEB-INF/lib/*.jar` của WAR | Thư viện dành cho web application đó |
| `$CATALINA_BASE/lib` | Thư viện bổ sung cho Common classloader của instance theo cấu hình chuẩn |
| `$CATALINA_HOME/lib` | Thư viện chung của bản cài Tomcat |
| `WEB-INF/lib` của WAR khác | Không tự động khả kiến với ứng dụng hiện tại |

Tomcat web application classloader có các quy tắc delegation đặc thù. Với class ứng dụng thông thường, Tomcat mặc định ưu tiên tìm trong `WEB-INF/classes` và `WEB-INF/lib` trước khi tìm phần lớn thư viện parent; các class Java SE và một số API do container quản lý được xử lý theo quy tắc parent trước. Tùy chọn `delegate="true"` thay đổi thứ tự delegation cho webapp, nhưng không nên bật tùy tiện như một cách chữa mọi lỗi classpath.

**Thư viện trong Common loader không thể tùy tiện tham chiếu class chỉ nằm trong một webapp loader con.** Ngược lại, webapp có thể sử dụng những thư viện chung được cho phép từ parent. Hai webapp cùng chứa một JAR trong `WEB-INF/lib` có thể nạp hai định nghĩa class độc lập, dù tên và bytecode trùng nhau.

### 6.1. Ví dụ: servlet-class bị sai hoặc thiếu dependency

Trong `web.xml`:

```xml
<servlet>
    <servlet-name>ReportServlet</servlet-name>
    <servlet-class>com.example.web.ReportServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
</servlet>
```

Nếu `ReportServlet.class` không có trong `WEB-INF/classes` hay các JAR của WAR, Tomcat có thể không tải được Servlet khi khởi tạo Context. Nếu `ReportServlet` tồn tại nhưng class cha hoặc interface của nó không tồn tại, lỗi lại có thể là `NoClassDefFoundError` khi JVM liên kết class.

`load-on-startup` khiến vấn đề được phát hiện khi deploy thay vì đợi request đầu tiên, nhưng không tự sửa lỗi. Đọc log deploy đầy đủ để biết lỗi nằm ở class Servlet, dependency hay static initializer.

### 6.2. Ví dụ: JDBC driver và JNDI DataSource

Nếu ứng dụng tạo JDBC connection bằng driver do chính nó quản lý, driver thường được đóng gói trong `WEB-INF/lib`. Nếu Tomcat quản lý `DataSource` qua JNDI và khởi tạo pool ở tầng container, cần bảo đảm driver khả kiến với classloader dùng để tạo pool; cách triển khai phổ biến là đặt JDBC driver trong `$CATALINA_BASE/lib` hoặc `$CATALINA_HOME/lib` theo thiết kế instance.

Ví dụ cấu hình resource:

```xml
<Resource name="jdbc/OrdersDB"
          auth="Container"
          type="javax.sql.DataSource"
          driverClassName="org.postgresql.Driver"
          url="jdbc:postgresql://db.internal:5432/orders"
          username="orders_runtime" />
```

Nếu Tomcat không nhìn thấy `org.postgresql.Driver`, có thể gặp `ClassNotFoundException` hoặc một lỗi resource/pool bọc nguyên nhân này. Lưu ý `javax.sql.DataSource` là API thuộc Java SE nên vẫn mang namespace `javax.sql` trên các phiên bản Tomcat Jakarta; không đổi thành `jakarta.sql.DataSource`.

Không copy mọi dependency của ứng dụng vào thư mục Tomcat `lib`: việc đưa thư viện ứng dụng lên Common loader có thể tạo xung đột version giữa nhiều WAR và khiến nâng cấp độc lập khó hơn.

### 6.3. Thread Context ClassLoader (TCCL)

Một số framework và cơ chế SPI dùng classloader của thread hiện tại:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
Class<?> type = Class.forName("com.example.spi.PluginImpl", false, loader);
```

TCCL giúp code thư viện ở tầng chung tìm provider của web application khi được cấu hình phù hợp. Tuy nhiên, nếu một thread tự tạo, thread trong Executor dùng chung hoặc callback không giữ đúng TCCL, class có thể không được tìm thấy dù JAR nằm trong WAR. Những cơ chế như `ServiceLoader`, driver SPI, logging provider và framework plugin đặc biệt nhạy cảm với loader đang được dùng.

Không tự đổi TCCL trên thread dùng chung mà quên khôi phục giá trị trước đó; có thể gây lỗi xuyên ứng dụng hoặc giữ tham chiếu đến webapp classloader cũ sau redeploy.

## 7. Sai namespace Servlet API: javax và jakarta

Một nguyên nhân thực tế khi chuyển từ Tomcat 9 sang Tomcat 10 trở lên là namespace Servlet API thay đổi từ `javax.servlet.*` sang `jakarta.servlet.*`.

Ví dụ ứng dụng cũ khai báo:

```java
import javax.servlet.http.HttpServlet;

public class LegacyServlet extends HttpServlet {
}
```

Nếu mang nguyên WAR cũ sang Tomcat 10+ mà không migration, JVM có thể không tìm thấy class cha `javax.servlet.http.HttpServlet` trong runtime Jakarta và báo:

```text
java.lang.NoClassDefFoundError: javax/servlet/http/HttpServlet
```

Đây không chỉ là lỗi thiếu JAR thông thường. Ứng dụng và toàn bộ thư viện liên quan cần tương thích với Servlet API mà container cung cấp. Không chữa bằng cách nhét nhiều phiên bản `javax.servlet-api` và `jakarta.servlet-api` vào cùng WAR; việc này dễ tạo xung đột type/API và hành vi không tương thích.

Với Maven, Servlet API do Tomcat cung cấp thường khai báo scope `provided`. Ví dụ sau dành cho ứng dụng chạy trên **Tomcat 10.1 (Jakarta Servlet 6.0)**:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
```

Đây là ví dụ về **phạm vi dependency**, không phải một `pom.xml` hoàn chỉnh. Với Tomcat 10.0, Tomcat 11 hoặc nhánh khác, hãy chọn phiên bản Servlet API phù hợp với container đích và cập nhật dependency tương ứng.

## 8. Đóng gói WAR và dependency scope

Cấu trúc WAR chuẩn thường gồm:

```text
orders.war
├── index.jsp
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/web/ReportServlet.class
    └── lib/
        ├── pdf-engine-2.1.jar
        └── jackson-databind-....jar
```

Lỗi hay xảy ra khi dependency có mặt ở compile classpath nhưng bị loại khỏi runtime artifact:

- Maven dùng `provided` cho thư viện mà Tomcat **không** cung cấp, chẳng hạn parser/driver riêng của ứng dụng.
- Gradle dùng `compileOnly` thay vì `implementation` cho thư viện cần lúc runtime.
- Packaging plugin loại nhầm dependency transitively cần thiết hoặc cấu hình exclude quá rộng.
- Copy nhầm WAR cũ, WAR rỗng thư viện hoặc artifact build từ profile khác lên server.
- Dependency bị shade/relocate nhưng cấu hình reflection hoặc `META-INF/services` vẫn dùng tên class trước khi relocate.
- File JAR nằm ở thư mục tùy ý ngoài `WEB-INF/lib` mà không có cơ chế classloader nạp nó.

Kiểm tra trực tiếp WAR đã triển khai, không chỉ kiểm tra dependency tree ở máy build:

```bash
jar tf orders.war | grep '^WEB-INF/'

# Kiểm tra JAR dự kiến có nằm trong WAR không:
jar tf orders.war | grep 'WEB-INF/lib/pdf-engine'

# Nếu WAR đã được bung vào thư mục ứng dụng:
jar tf /srv/tomcat/orders/webapps/orders/WEB-INF/lib/pdf-engine-2.1.jar \
    | grep 'com/acme/pdf/PdfRenderer.class'
```

Lệnh đầu chỉ liệt kê entry trong WAR; nó không tự liệt kê class nằm *bên trong* JAR lồng dưới `WEB-INF/lib`. Muốn kiểm tra một class cụ thể trong nested JAR, cần mở/extract JAR đó hoặc xem thư mục WAR đã bung như ví dụ trên.

Kiểm tra nguồn dependency:

```bash
# Maven: phát hiện version, scope, dependency bị kéo vào hoặc bị loại
mvn dependency:tree

# Gradle: xem dependency tại runtime của module tạo WAR
./gradlew dependencies --configuration runtimeClasspath
```

Trên production, có thể không có Maven/Gradle. Dùng artifact manifest/checksum và cấu trúc WAR thực tế để đối chiếu với bản build kỳ vọng.

## 9. Các lỗi liên quan nhưng cần xử lý khác

Không phải mọi lỗi classloading đều là `ClassNotFoundException` hoặc `NoClassDefFoundError`.

| Lỗi | Gợi ý nguyên nhân | Bước kiểm tra |
|---|---|---|
| `NoSuchMethodError` | Class có tồn tại nhưng method/signature runtime khác với bản biên dịch | So sánh version của JAR chứa class và dependency tree |
| `NoSuchFieldError` | Field đã bị đổi hoặc thiếu ở runtime | Kiểm tra binary compatibility, JAR thực tế |
| `UnsupportedClassVersionError` | Bytecode được biên dịch cho Java mới hơn JVM đang chạy | Xác minh `java.version` của đúng tiến trình Tomcat và Java target của build |
| `ClassCastException` | Hai type không tương thích; đôi khi cùng FQCN do hai classloader khác nhau định nghĩa | Log defining classloader của hai đối tượng/type |
| `LinkageError: loader constraint violation` | Cùng một tên type bị resolve không nhất quán qua các loader | Kiểm tra JAR trùng và ranh giới Common/webapp |
| `ExceptionInInitializerError` | Static initializer ném exception trong lần khởi tạo | Tìm `Caused by` của lỗi đầu tiên |
| `ServiceConfigurationError` | SPI provider thiếu, không nạp được hoặc không phải subtype hợp lệ | Kiểm tra `META-INF/services`, TCCL và version SPI |
| `UnsatisfiedLinkError` | Native library thiếu, sai kiến trúc hoặc không load được | Kiểm tra `java.library.path`, library/OS architecture |
| `InaccessibleObjectException` | Reflection bị hạn chế bởi Java module system | Xác định module/package và sửa library hoặc cấu hình mở module có kiểm soát |

Ví dụ `NoSuchMethodError` có thể xuất hiện khi Tomcat nạp bản cũ của một thư viện từ Common loader trong khi code ứng dụng được biên dịch với bản mới. Thêm chính JAR đó vào WAR chưa chắc giải quyết nếu loader đang ưu tiên một bản khác. Cần kiểm tra **nơi class được nạp thực tế** và loại bỏ xung đột.

## 10. Quy trình chẩn đoán theo stack trace

Một quy trình có thể lặp lại giúp tránh sửa sai classpath:

1. **Ghi lại lỗi đầu tiên:** xác định thời điểm deploy, startup hay request đầu tiên; tìm exception gốc trước các lần retry. Với `Could not initialize class`, ưu tiên tìm `ExceptionInInitializerError` hoặc exception phát sinh trước đó.
2. **Xác định class thiếu hoặc class khởi tạo lỗi:** lấy binary name từ message; đọc các phần `Caused by` và những class phụ thuộc xuất hiện trong trace.
3. **Xác định loader:** WebappClassLoader, Common loader, TCCL, custom plugin loader hay bootstrap/platform. Class hiện diện ở máy nhưng sai loader vẫn không thể được nạp.
4. **Xác định artifact và môi trường:** WAR nào, Context nào, Tomcat instance nào, bản Java nào; kiểm tra build ID và checksum của WAR đang chạy.
5. **Kiểm tra đóng gói:** kiểm tra `WEB-INF/classes`, `WEB-INF/lib` và các `lib` của Tomcat; đối chiếu dependency scope với runtime artifact.
6. **Kiểm tra version/API:** nhận diện xung đột JAR, Java bytecode, `javax`/`jakarta` và các SPI provider.
7. **Thử sửa tối thiểu:** đưa dependency về classloader thích hợp hoặc sửa cấu hình/initializer; build và triển khai artifact có version rõ ràng.
8. **Xác minh:** restart/redeploy theo quy trình, xác nhận ứng dụng startup thành công, smoke test endpoint liên quan, rồi quan sát log và metric sau phát hành.

```mermaid
flowchart TD
    A[Nhận stack trace classloading] --> B{Thông báo chính?}
    B -->|ClassNotFoundException| C[Kiểm tra tên class, loader, JAR runtime]
    B -->|NoClassDefFoundError| D{Could not initialize class?}
    D -->|Có| E[Tìm lỗi static initializer đầu tiên]
    D -->|Không| F[Kiểm tra dependency thiếu và linkage]
    C --> G[Đối chiếu WAR và classloader Tomcat]
    E --> H[Sửa cấu hình/I-O/dependency của initializer]
    F --> G
    G --> I[Kiểm tra version, scope và Java/API compatibility]
    H --> J[Build + deploy có kiểm soát]
    I --> J
    J --> K[Readiness, smoke test và log xác minh]
```

### 10.1. Xem class được nạp từ đâu

Khi class vẫn nạp được nhưng nghi ngờ JAR trùng hoặc loader sai, có thể ghi diagnostic có kiểm soát:

```java
Class<?> type = Class.forName(
        "com.acme.pdf.PdfRenderer",
        false,
        Thread.currentThread().getContextClassLoader());

ClassLoader definingLoader = type.getClassLoader();
java.security.CodeSource source = type.getProtectionDomain().getCodeSource();

System.out.println("loader=" + definingLoader);
System.out.println("codeSource=" +
        (source == null ? "(not available)" : source.getLocation()));
```

`Class.getClassLoader()` có thể trả `null` cho class do bootstrap loader định nghĩa. `CodeSource` cũng có thể không có cho một số class; không dùng đoạn code trên để in toàn bộ classpath hay secret của production. Nếu lệnh `Class.forName` ở đây đã ném `ClassNotFoundException`, hãy kiểm tra TCCL được chọn thay vì giả định JAR không tồn tại ở mọi nơi.

Trên Java 9+, có thể bật class-load logging một cách giới hạn khi tái hiện lỗi:

```text
-Xlog:class+load=info
```

Với Java 8, tùy chọn cũ là `-verbose:class`. Những log này có thể rất lớn; chỉ bật trong môi trường chẩn đoán phù hợp hoặc trong cửa sổ giới hạn, rồi tắt sau khi xác nhận nguồn class.

### 10.2. Kiểm tra JVM của đúng Tomcat instance

Một máy có thể cài nhiều JDK. `java -version` trong terminal không khẳng định Tomcat service dùng cùng phiên bản. Trên Linux, sau khi tìm đúng PID:

```bash
readlink -f /proc/24680/exe
jcmd 24680 VM.version
jcmd 24680 VM.command_line
```

Thay `24680` bằng PID thật. Một số lệnh `jcmd` cần quyền của user chạy Tomcat. Lệnh `jcmd <PID> help` cho biết các diagnostic command hiện có; không tự giả định mọi JVM đều hỗ trợ cùng một lệnh. Tránh dump toàn bộ system properties hoặc environment lên hệ thống log vì chúng có thể chứa credential.

## 11. Các tình huống thực tế trong Tomcat

| Triệu chứng | Khả năng cao | Cách kiểm chứng đầu tiên |
|---|---|---|
| Deploy báo `ClassNotFoundException` cho servlet class | Sai `servlet-class`, thiếu `.class` hoặc JAR trong WAR | Đối chiếu `web.xml`/annotation với `WEB-INF/classes` và JAR |
| Request đầu tiên báo `NoClassDefFoundError` cho thư viện PDF/JSON | Dependency có lúc compile nhưng bị thiếu lúc runtime | Kiểm tra nested JAR trong WAR, dependency scope |
| Sau restart báo `Could not initialize class` | Static initializer lỗi từ lần khởi tạo đầu tiên | Tìm `ExceptionInInitializerError` và `Caused by` đầu tiên |
| JNDI DataSource không tạo được vì JDBC driver | Driver không hiện diện ở loader của pool | Kiểm tra driver tại Tomcat `lib`, JNDI config và log pool |
| Nâng Tomcat 9 lên 10+ gặp thiếu `javax/servlet/...` | WAR/thư viện chưa migration sang Jakarta | Đối chiếu target Servlet API của ứng dụng với Tomcat |
| Cùng FQCN nhưng không cast được sau redeploy | Classloader cũ và mới tồn tại đồng thời | Ghi defining loader, kiểm tra thread/static cache giữ classloader cũ |
| Chỉ lỗi ở một backend trong cụm | WAR/JAR/config/JDK của node đó lệch | So sánh artifact checksum, startup log và Java version giữa các node |
| Plugin chạy trong terminal nhưng lỗi trong Tomcat | Khác runtime classpath/TCCL/classloader | Kiểm tra plugin loader, class source và cấu trúc WAR |

### 11.1. Classloader leak sau redeploy

Mỗi lần web application được redeploy, Tomcat có thể tạo webapp classloader mới. Nếu thread tự tạo, `ThreadLocal`, scheduler, JDBC driver registration, static cache ở Common loader hoặc callback còn giữ tham chiếu tới class/object của lần triển khai cũ, classloader cũ có thể không được giải phóng. Ngoài tăng Metaspace, điều này còn có thể tạo các lỗi type identity và reference đến code cũ.

Thiết kế cleanup trong `ServletContextListener.contextDestroyed()` hoặc lifecycle của framework: dừng thread/Executor, đóng pool, unregister listener/driver phù hợp và giải phóng resource. Không trộn object từ hai phiên bản webapp khi truyền qua thành phần chung. Nếu thấy thông báo Tomcat cảnh báo web application tạo thread mà chưa dừng, cần xử lý nguyên nhân của leak thay vì chỉ tăng Metaspace.

### 11.2. Vì sao restart đôi khi làm lỗi biến mất tạm thời?

Restart tạo tiến trình/JVM mới và đưa classloader trở về trạng thái ban đầu. Nó có thể làm lỗi do class initialization hoặc classloader leak tạm thời biến mất; nhưng nếu artifact và cấu hình vẫn sai, lỗi sẽ tái diễn khi class được nạp hoặc khởi tạo lần tiếp theo. Vì thế restart chỉ là bước khôi phục tạm trong một số sự cố, không thay cho phân tích root cause.

## 12. Những cách sửa cần tránh

- **Copy mọi JAR vào `$CATALINA_HOME/lib`:** có thể khiến thư viện của một ứng dụng ảnh hưởng toàn bộ WAR khác và làm tăng rủi ro xung đột version.
- **Thêm `servlet-api.jar` vào WAR chỉ vì thiếu class:** Servlet API do Tomcat cung cấp; phải chọn đúng namespace/phiên bản, đặc biệt khi nâng sang Tomcat 10+.
- **Bắt `NoClassDefFoundError` rồi tiếp tục phục vụ request:** thiếu class hoặc lỗi initialization thường khiến chức năng không thể hoạt động an toàn; cần fail rõ ràng, chẩn đoán và sửa artifact/config.
- **Chỉ nhìn tên error, bỏ qua `Caused by`:** dễ nhầm dependency bị thiếu với static initializer thất bại hoặc loader không thấy class.
- **Đổi `delegate` hoặc TCCL toàn cục để thử vận may:** có thể làm thay đổi cách chọn JAR và gây lỗi ở nhiều ứng dụng khác.
- **Đổi JDK hoặc chỉ restart mà không đối chiếu artifact:** có thể che giấu lỗi trong lần thử nhưng không chứng minh nguyên nhân đã được xử lý.

## 13. Bài tập tự kiểm tra

**Tình huống A.** `Class.forName("com.example.plugins.InventoryPlugin")` ném `ClassNotFoundException`, nhưng plugin JAR có trên server. Hãy xác định API đang dùng loader nào, JAR nằm trong `WEB-INF/lib` của WAR nào và có đang dùng plugin classloader/TCCL khác không.

**Tình huống B.** `ReportService` chạy được trong IDE, nhưng WAR trên Tomcat báo `NoClassDefFoundError: com/acme/pdf/PdfRenderer`. Hãy so sánh compile/runtime dependency scope, nội dung WAR đã deploy và các thư viện từ Common loader; kiểm tra JAR chứa class phụ thuộc thực sự.

**Tình huống C.** Lúc khởi động có `ExceptionInInitializerError` do không đọc được file cấu hình; các request sau báo `Could not initialize class com.example.config.Settings`. Hãy tìm và sửa lỗi I/O ban đầu, tránh đặt đọc cấu hình dễ lỗi trong static initializer, sau đó triển khai/restart có kiểm soát.

**Tình huống D.** Chỉ Tomcat 10 gặp `NoClassDefFoundError: javax/servlet/Filter`, còn Tomcat 9 chạy được. Hãy xác nhận ứng dụng và mọi thư viện Servlet liên quan đã chuyển sang Jakarta namespace, và bảo đảm dependency Servlet API được đặt đúng phạm vi.

## 14. Checklist chẩn đoán trước khi đóng sự cố

- [ ] Đã phân biệt rõ `ClassNotFoundException`, `NoClassDefFoundError` và `ExceptionInInitializerError`.
- [ ] Đã tìm lỗi đầu tiên và đầy đủ chuỗi `Caused by`.
- [ ] Đã xác nhận class thực sự thiếu, dependency thiếu hay class initialization thất bại.
- [ ] Đã xác nhận classloader đang tìm hoặc định nghĩa class, kể cả TCCL khi dùng SPI.
- [ ] Đã kiểm tra đúng WAR, Context, Tomcat instance và checksum artifact production.
- [ ] Đã kiểm tra `WEB-INF/classes`, `WEB-INF/lib`, Common `lib` và dependency runtime scope.
- [ ] Đã loại trừ xung đột version, Java bytecode và sai `javax`/`jakarta` namespace.
- [ ] Đã kiểm tra classloader leak/thread cleanup nếu lỗi xuất hiện sau redeploy.
- [ ] Đã build/deploy lại artifact có version, smoke test và theo dõi log sau thay đổi.

## Kết luận

`ClassNotFoundException` thường báo một lời gọi nạp class theo tên không tìm được class trong phạm vi loader đang dùng. `NoClassDefFoundError` thường xuất hiện khi JVM cần một định nghĩa class nhưng không thể sử dụng nó tại runtime, hoặc khi class đã khởi tạo thất bại trước đó. Trong Tomcat, cần xét thêm ranh giới giữa Common classloader và từng webapp classloader, dependency được đóng trong WAR, sự tương thích Servlet API và TCCL. Cách chẩn đoán đáng tin cậy là bắt đầu từ **lỗi đầu tiên, tên class, defining/initiating loader, classpath của đúng runtime và nguyên nhân gốc trong stack trace**, rồi sửa ở tầng đã thất bại.
