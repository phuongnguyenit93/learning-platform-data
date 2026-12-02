# Khai báo phụ thuộc và kiểm tra classpath của ứng dụng

## 1. Mục tiêu của bước thiết lập

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL, còn MyBatis hỗ trợ bind tham số, ánh xạ kết quả và phối hợp việc thực thi qua Mapper, SqlSession cùng các thành phần liên quan. Trước khi học sâu về `resultMap`, SQL động, TypeHandler, giao dịch, cache hay batch, cần bảo đảm chương trình thực sự nạp đúng thư viện khi chạy.

Bài học thuộc chương **Thiết lập**, tập trung vào hai việc:

1. Khai báo đúng các phụ thuộc cần thiết cho môi trường sử dụng MyBatis.
2. Kiểm chứng classpath của chương trình đang chạy, thay vì chỉ nhìn vào file khai báo hoặc trạng thái biên dịch trong IDE.

Sau bài học, bạn cần phân biệt được lỗi thiếu thư viện, lỗi xung đột phiên bản, lỗi thiếu tài nguyên cấu hình và lỗi kết nối cơ sở dữ liệu. Những lỗi này có thể xuất hiện gần nhau nhưng cần các cách xử lý khác nhau.

## 2. Các lớp phụ thuộc trong một ứng dụng MyBatis

Một ứng dụng Java thuần truy cập PostgreSQL qua MyBatis có cấu trúc khái niệm:

```mermaid
flowchart TD
    A[Mã Java và Mapper của ứng dụng] --> B[MyBatis core]
    B --> C[JDBC API trong JDK]
    C --> D[PostgreSQL JDBC driver]
    D --> E[Cơ sở dữ liệu PostgreSQL]
    A --> F[Tài nguyên cấu hình và Mapper XML]
```

Nếu tích hợp Spring Boot, có thêm lớp tích hợp và quản lý vòng đời:

```text
Ứng dụng Spring Boot
  → starter/tích hợp MyBatis-Spring phù hợp
    → MyBatis core
    → Spring JDBC và quản lý giao dịch theo cấu hình
    → DataSource và JDBC driver
```

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Vai trò | Có được thay thế bởi MyBatis không? |
| --- | --- | --- |
| JDK | Chạy bytecode Java, cung cấp JDBC API | Không |
| MyBatis core | Mapper, SqlSession, thực thi và ánh xạ | Là thư viện chính của bài học |
| JDBC driver | Giao tiếp với hệ quản trị cơ sở dữ liệu cụ thể | Không |
| Connection pool | Quản lý và tái sử dụng kết nối nếu được cấu hình | Không tự xuất hiện chỉ vì có JDBC API |
| MyBatis-Spring hoặc starter | Tích hợp Mapper, phiên và giao dịch với Spring | Chỉ cần khi dùng môi trường tích hợp tương ứng |
| Thư viện kiểm thử | Chạy các kiểm thử đã lựa chọn | Không cần chỉ để chạy ứng dụng chính |
| Backend logging | Hiển thị log theo cơ chế dự án sử dụng | Không phải JDBC driver hay công cụ ánh xạ |

JDBC API nằm trong JDK, nhưng PostgreSQL JDBC driver là thư viện riêng. Biên dịch được mã dùng `java.sql.Connection` không chứng minh chương trình đã có driver PostgreSQL khi chạy.

## 3. Tọa độ phụ thuộc và cách chọn phiên bản

Hai tọa độ dùng trong ví dụ Java thuần:

| Thư viện | Maven coordinates | Lớp nhận diện tiêu biểu |
| --- | --- | --- |
| MyBatis core | `org.mybatis:mybatis` | `org.apache.ibatis.session.SqlSession` |
| PostgreSQL JDBC driver | `org.postgresql:postgresql` | `org.postgresql.Driver` |

Nếu dùng MySQL hoặc hệ quản trị khác, phải chọn driver và JDBC URL tương ứng. Không giữ driver PostgreSQL rồi chỉ đổi URL thành cú pháp của hệ quản trị khác.

Các đoạn cấu hình dưới đây là **mẫu cần điền phiên bản**, không công bố một phiên bản mới nhất hoặc mặc định phù hợp cho mọi dự án. Trước khi chạy, thay các giá trị đánh dấu bằng phiên bản đã được dự án lựa chọn và kiểm tra tương thích.

Cần ghi nhận tối thiểu:

- JDK dùng để biên dịch và JDK dùng để chạy.
- Phiên bản MyBatis đã chốt.
- Phiên bản driver tương thích với JDK và hệ quản trị đích.
- Với Spring Boot, bộ phiên bản Spring Boot, MyBatis-Spring và starter tương thích.
- Chính sách quản lý phiên bản của dự án, như parent POM, BOM, version catalog hoặc dependency constraints.

Không dùng phiên bản động hoặc một giá trị như “mới nhất” làm cách tái lập môi trường học. Nếu dự án đã có cơ chế quản lý phiên bản tập trung, khai báo theo cơ chế đó thay vì thêm một phiên bản riêng ở mỗi module.

## 4. Khai báo trong Maven

### 4.1. Mẫu Java thuần

Đặt phần dưới vào cấu trúc POM hợp lệ của dự án. Hai giá trị `THAY_BANG_...` là ký hiệu bắt buộc thay thế, không phải tên phiên bản có thể tải về:

```xml
<properties>
    <mybatis.version>THAY_BANG_PHIEN_BAN_MYBATIS_DA_CHON</mybatis.version>
    <postgresql.version>THAY_BANG_PHIEN_BAN_DRIVER_DA_CHON</postgresql.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.mybatis</groupId>
        <artifactId>mybatis</artifactId>
        <version>${mybatis.version}</version>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <version>${postgresql.version}</version>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

MyBatis không ghi `scope` nên dùng phạm vi `compile` của Maven. Mã ứng dụng import các kiểu của MyBatis khi biên dịch và vẫn cần chúng khi chạy.

Driver dùng `runtime` là phù hợp khi mã chỉ tham chiếu JDBC API và truyền tên driver bằng chuỗi cấu hình. Nếu mã import trực tiếp kiểu riêng của driver, driver cũng phải có trên compile classpath; khi đó cần xem lại scope hoặc thiết kế phụ thuộc.

### 4.2. Những scope dễ dùng sai

| Scope Maven | Compile chính | Runtime chính | Kiểm thử | Lưu ý |
| --- | --- | --- | --- | --- |
| `compile` | Có | Có | Có | Mặc định, phù hợp với MyBatis core khi dùng trực tiếp |
| `runtime` | Không | Có | Có | Thường dùng cho driver nếu không import kiểu riêng |
| `test` | Không | Không | Có | Không đáp ứng nhu cầu của ứng dụng chính |
| `provided` | Có | Không theo cách chạy thông thường của Maven | Có | Chỉ dùng khi môi trường thực thi thực sự cung cấp thư viện |

Đặt driver ở `test` có thể khiến kiểm thử chạy được nhưng ứng dụng chính báo không tìm thấy driver. Đặt MyBatis ở `provided` trong ứng dụng tự chạy có thể khiến biên dịch thành công nhưng thiếu lớp lúc khởi động.

`dependencyManagement` chỉ quản lý thông tin như phiên bản, không tự thêm tất cả thư viện vào classpath. Vẫn cần một khai báo dependency hoặc một đường phụ thuộc bắc cầu thực sự mang thư viện đó vào dự án.

### 4.3. Kiểm tra cây phụ thuộc

Trong PowerShell, người học có thể dùng Maven Wrapper của dự án:

```powershell
.\mvnw.cmd dependency:tree
.\mvnw.cmd dependency:tree '-Dincludes=org.mybatis:mybatis,org.postgresql:postgresql'
```

Nếu dự án không có wrapper, dùng lệnh Maven đã được cài đặt tương ứng. Chạy ở module chứa ứng dụng hoặc chọn đúng module trong dự án nhiều module.

Điều cần đọc là phiên bản được chọn, scope và các đường mang thư viện vào. Nếu MyBatis xuất hiện ở nhiều nhánh, chưa thể kết luận nhiều JAR cùng tồn tại khi chạy; công cụ giải quyết dependency có thể đã chọn một phiên bản. Cần xem kết quả giải quyết và classpath thực tế.

## 5. Khai báo trong Gradle

Ví dụ dùng Kotlin DSL trong `build.gradle.kts`, giả định dự án đã áp dụng plugin Java phù hợp:

```kotlin
val mybatisVersion = providers.gradleProperty("mybatisVersion").get()
val postgresqlVersion = providers.gradleProperty("postgresqlVersion").get()

dependencies {
    implementation("org.mybatis:mybatis:$mybatisVersion")
    runtimeOnly("org.postgresql:postgresql:$postgresqlVersion")
}
```

Cấp hai thuộc tính từ cơ chế cấu hình mà dự án đang dùng. Nếu dùng `gradle.properties`, mẫu nội dung là:

```properties
mybatisVersion=THAY_BANG_PHIEN_BAN_MYBATIS_DA_CHON
postgresqlVersion=THAY_BANG_PHIEN_BAN_DRIVER_DA_CHON
```

Phải thay các ký hiệu này bằng phiên bản thực trước khi giải quyết phụ thuộc. Nếu dự án có version catalog, dùng alias được quản lý trong catalog thay vì tạo một nguồn phiên bản song song.

### Phân biệt các cấu hình thường gặp

| Cấu hình Gradle | Ý nghĩa sử dụng |
| --- | --- |
| `implementation` | Phụ thuộc của mã chính, tham gia compile và runtime theo mô hình plugin Java |
| `runtimeOnly` | Chỉ cần khi chạy mã chính |
| `compileOnly` | Chỉ có khi biên dịch, runtime phải được nơi khác cung cấp |
| `testImplementation` | Phục vụ mã kiểm thử |
| `testRuntimeOnly` | Chỉ cần khi chạy kiểm thử |

Nếu đang phát triển một thư viện có API công khai trả về kiểu MyBatis, cần xem xét cách công bố dependency của thư viện đó, chẳng hạn `api` với plugin `java-library`. Đây là bài toán khác với một ứng dụng tự sử dụng MyBatis bên trong.

### Kiểm tra kết quả giải quyết

Các lệnh sau là công cụ cho người học kiểm tra trong dự án của mình:

```powershell
.\gradlew.bat dependencies --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency mybatis --configuration runtimeClasspath
.\gradlew.bat dependencyInsight --dependency postgresql --configuration runtimeClasspath
```

Trong dự án nhiều module, task có thể cần tiền tố module, ví dụ `:app:dependencies`. Nếu không có cấu hình `runtimeClasspath`, kiểm tra plugin và loại module thay vì tạo cấu hình mới chỉ để chạy nguyên lệnh.

Không suy luận phiên bản cuối cùng chỉ từ một dòng `implementation`: platform, constraints, dependency substitution và các quy tắc giải quyết có thể ảnh hưởng kết quả.

## 6. Compile classpath và runtime classpath khác nhau

Compile classpath trả lời: “Trình biên dịch nhìn thấy những kiểu nào?”. Runtime classpath trả lời: “JVM của tiến trình này có thể nạp những lớp và tài nguyên nào?”.

Hai tình huống điển hình:

### Biên dịch được nhưng chạy thiếu lớp

Mã import được `SqlSession`, nhưng ứng dụng chạy bằng một lệnh chỉ có thư mục chứa `.class`, không đưa JAR MyBatis vào runtime classpath. Kết quả có thể là `ClassNotFoundException` hoặc `NoClassDefFoundError` tùy cách lớp được nạp và sử dụng.

### Kiểm thử chạy được nhưng ứng dụng chính thiếu driver

Driver được khai báo trong phạm vi test. Classpath của test có driver, còn classpath của chương trình chính không có. Cần sửa phạm vi khai báo thay vì chép JAR vào một thư mục ngẫu nhiên của IDE.

### IDE chạy được nhưng bản đóng gói không chạy

IDE có thể tự dựng classpath từ dependency của module. Một JAR thông thường thường chỉ chứa lớp và tài nguyên của chính dự án, không tự chứa mọi dependency bắc cầu.

Cần xác định sản phẩm triển khai thuộc loại nào:

- JAR thường cùng thư mục dependency và script khởi động.
- Distribution do công cụ build tạo.
- JAR được đóng gói với cơ chế loader riêng.
- WAR hoặc sản phẩm chạy trong container có thư viện do môi trường cung cấp.

Không chọn cách chạy trước rồi giả định mọi kiểu đóng gói có cùng cấu trúc classpath.

## 7. Classpath còn chứa tài nguyên cấu hình

MyBatis cần cả lớp Java lẫn tài nguyên như cấu hình và Mapper XML. Một cấu trúc Maven/Gradle Java thông thường có thể là:

```text
src/main/java/
  example/mybatis/CustomerMapper.java
  example/mybatis/ClasspathProbe.java
src/main/resources/
  mybatis-config.xml
  mapper/CustomerMapper.xml
```

Sau xử lý tài nguyên, chúng phải xuất hiện ở đầu ra dành cho runtime và trong sản phẩm đóng gói theo cấu hình build.

Các điểm dễ nhầm:

- `src/main/resources` là vị trí nguồn trong cấu trúc phổ biến; tên tài nguyên trên classpath không bao gồm tiền tố đó.
- Với tài nguyên trên, tên thường dùng là `mapper/CustomerMapper.xml`.
- MyBatis tìm resource theo cơ chế classloader của nó, không theo thư mục mà bạn tình cờ đang đứng trong terminal.
- Tên resource và chữ hoa/chữ thường cần nhất quán. Một đường dẫn tình cờ hoạt động trên môi trường phát triển có thể lỗi trong JAR hoặc hệ điều hành khác.
- Đường dẫn resource trong JAR dùng dấu `/`, không nên ghép bằng quy tắc đường dẫn ổ đĩa Windows.

Ví dụ kiểm tra bằng classloader:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
if (loader == null) {
    loader = ClasspathProbe.class.getClassLoader();
}
java.net.URL resource = loader.getResource("mapper/CustomerMapper.xml");
System.out.println(resource == null ? "Thiếu Mapper XML" : resource);
```

Resource tồn tại chưa chứng minh nó đã được đăng ký với MyBatis. Cần kiểm tra bước đăng ký Mapper hoặc cấu hình quét trong môi trường tích hợp.

## 8. Chương trình chẩn đoán lớp và nguồn nạp

Chương trình sau chỉ dùng API của JDK để kiểm tra sự hiện diện của MyBatis và driver PostgreSQL. Do không import kiểu của MyBatis, nó hữu ích ngay cả khi classpath đang thiếu thư viện đó.

```java
package example.mybatis;

import java.net.URL;
import java.security.CodeSource;
import java.util.Enumeration;

public final class ClasspathProbe {
    private ClasspathProbe() {
    }

    public static void main(String[] args) throws Exception {
        ClassLoader loader =
                Thread.currentThread().getContextClassLoader();
        if (loader == null) {
            loader = ClasspathProbe.class.getClassLoader();
        }

        inspectClass("org.apache.ibatis.session.SqlSession", loader);
        inspectClass("org.postgresql.Driver", loader);
        inspectResources("org/apache/ibatis/session/SqlSession.class", loader);
        inspectResources("mybatis-config.xml", loader);
        inspectResources("mapper/CustomerMapper.xml", loader);
    }

    private static void inspectClass(String name, ClassLoader loader) {
        try {
            Class<?> type = Class.forName(name, false, loader);
            CodeSource source = type.getProtectionDomain().getCodeSource();
            String location = source == null
                    ? "Không có thông tin CodeSource"
                    : source.getLocation().toExternalForm();
            String version = type.getPackage().getImplementationVersion();
            System.out.println("CLASS OK: " + name);
            System.out.println("  source=" + location);
            System.out.println("  version=" + version);
        } catch (ClassNotFoundException exception) {
            System.out.println("CLASS MISSING: " + name);
        } catch (LinkageError error) {
            System.out.println("CLASS LINKAGE ERROR: " + name);
            System.out.println("  " + error.getClass().getSimpleName());
        }
    }

    private static void inspectResources(String name, ClassLoader loader)
            throws Exception {
        Enumeration<URL> resources = loader.getResources(name);
        int count = 0;
        while (resources.hasMoreElements()) {
            count++;
            System.out.println("RESOURCE " + name + ": "
                    + resources.nextElement());
        }
        System.out.println("RESOURCE COUNT " + name + " = " + count);
    }
}
```

### Cách đọc kết quả

- `CLASS OK` cho biết classloader được dùng tìm và nạp được lớp ở mức kiểm tra này.
- `source` giúp nhận diện thư mục hoặc JAR cung cấp lớp, tùy môi trường loader.
- `version=null` không tự chứng minh thư viện hỏng; manifest có thể không cung cấp thuộc tính phiên bản tương ứng.
- Nhiều URL cho cùng một resource là dấu hiệu cần điều tra nguồn trùng, không phải kết luận tự động rằng tất cả bản đều được JVM dùng đồng thời.
- Không có resource XML là bình thường nếu ứng dụng chủ ý dùng cấu hình Java/annotation tương ứng và không cần resource đó.

`Class.forName(name, false, loader)` không yêu cầu khởi tạo tĩnh lớp. Kết quả thành công vì vậy chưa chứng minh mọi dependency gián tiếp sẽ được nạp thành công khi thực thi đầy đủ. Vẫn cần bước dựng MyBatis và chạy truy vấn thử.

Một tiến trình có thể có nhiều classloader. ClasspathProbe phải chạy trong cùng môi trường có vấn đề mới cung cấp bằng chứng phù hợp; chạy nó bằng một cấu hình IDE khác có thể chỉ chứng minh classpath của cấu hình khác đó.

## 9. Kiểm tra runtime classpath và cách khởi động

### 9.1. Trường hợp chạy classpath thông thường trên Windows

Ví dụ khái niệm cho một ứng dụng Maven đã chuẩn bị dependency trong `lib`:

```powershell
java -cp 'target/classes;lib/*' example.mybatis.ClasspathProbe
```

Lệnh này chỉ có ý nghĩa khi `target/classes` chứa đầu ra đã biên dịch và `lib` thực sự chứa các JAR runtime cần thiết. Chỉ khai báo dependency trong POM không tự tạo ra thư mục `lib`.

Với Gradle Java, lớp và resource có thể nằm ở các thư mục riêng; đừng chỉ đưa `build/classes/java/main` vào classpath rồi bỏ quên `build/resources/main`.

Dấu phân cách classpath trên Windows là `;`. Trên Linux/macOS là `:`. Trong PowerShell, đặt chuỗi classpath trong dấu nháy để dấu `;` không bị hiểu như dấu tách lệnh.

### 9.2. Lưu ý với java -jar

Khi dùng `java -jar`, JVM khởi động theo cơ chế của JAR, chẳng hạn manifest và loader của sản phẩm đóng gói. Không dùng kỳ vọng rằng một tùy chọn classpath rời rạc sẽ tự được ghép vào theo cùng cách với `java -cp ... MainClass`.

Với JAR thực thi Spring Boot, dependency thường nằm trong cấu trúc được loader của Boot xử lý. Cách chỉ đường dẫn tới một class bên trong JAR thường không tương đương chạy qua loader đó.

Hãy kiểm tra bằng đúng script hoặc cách khởi động dùng khi triển khai. Tránh kết luận “đóng gói đã đúng” chỉ vì IDE chạy được.

### 9.3. Đọc thuộc tính java.class.path

Có thể xem:

```java
System.out.println(System.getProperty("java.class.path"));
```

Thông tin này hữu ích với classpath thông thường, nhưng có thể không liệt kê đầy đủ mọi dependency được custom classloader hoặc loader của executable JAR quản lý. Kết hợp nó với nguồn nạp lớp và kiểm tra resource thay vì coi đây là bằng chứng duy nhất.

## 10. Smoke test MyBatis và kết nối thực tế

Sau khi lớp và tài nguyên được kiểm tra, cần một bước nhỏ hơn ứng dụng hoàn chỉnh nhưng mạnh hơn kiểm tra sự hiện diện của JAR: dựng MyBatis và chạy một truy vấn có kết nối thật.

Ví dụ dưới đây dùng **Java thuần, PostgreSQL và cấu hình bằng Java**. Không cần `mybatis-config.xml` hay Mapper XML cho chính ví dụ này; điều đó giúp tách lỗi classpath/JDBC khỏi lỗi đường dẫn XML.

```java
package example.mybatis;

import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.datasource.unpooled.UnpooledDataSource;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;
import org.apache.ibatis.transaction.jdbc.JdbcTransactionFactory;

public final class MyBatisSmokeTest {
    public interface ProbeMapper {
        @Select("SELECT 1")
        int selectOne();
    }

    private MyBatisSmokeTest() {
    }

    public static void main(String[] args) {
        String url = requiredEnvironment("DB_URL");
        String username = requiredEnvironment("DB_USERNAME");
        String password = requiredEnvironment("DB_PASSWORD");

        UnpooledDataSource dataSource = new UnpooledDataSource(
                "org.postgresql.Driver", url, username, password);
        Environment environment = new Environment(
                "classpath-smoke", new JdbcTransactionFactory(), dataSource);
        Configuration configuration = new Configuration(environment);
        configuration.addMapper(ProbeMapper.class);
        SqlSessionFactory factory =
                new SqlSessionFactoryBuilder().build(configuration);

        try (SqlSession session = factory.openSession()) {
            int result = session.getMapper(ProbeMapper.class).selectOne();
            if (result != 1) {
                throw new IllegalStateException("Kết quả kiểm tra không đúng");
            }
            System.out.println("MYBATIS_JDBC_OK");
        }
    }

    private static String requiredEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Thiếu biến môi trường: " + name);
        }
        return value;
    }
}
```

Cấp các biến môi trường theo cơ chế an toàn của môi trường chạy. `DB_URL` của ví dụ cần là JDBC URL PostgreSQL hợp lệ và không nên nhúng mật khẩu. Hàm kiểm tra ở đây yêu cầu các giá trị không rỗng; nếu môi trường thử có cơ chế xác thực khác, điều chỉnh theo hợp đồng kết nối thực tế.

`UnpooledDataSource` giúp ví dụ không cần thêm một thư viện pool bên ngoài. Đây là bài kiểm tra ngắn, không phải kết luận rằng mọi ứng dụng thực tế nên dùng kết nối không có pool.

### Smoke test này chứng minh điều gì?

Kết quả `MYBATIS_JDBC_OK` cho thấy trong lần chạy đó:

- Các lớp MyBatis cần cho đường thực thi đã được nạp.
- Driver PostgreSQL đã được sử dụng để kết nối.
- Cấu hình được dựng, Mapper được đăng ký và câu SQL thử được thực thi.
- Một kết quả số được ánh xạ về Java thành công.

Nó chưa chứng minh các Mapper XML khác đã được đóng gói, quyền truy cập bảng nghiệp vụ đã đủ, giao dịch nhiều bước đúng hoặc hiệu năng đạt yêu cầu. Kiểm tra XML và chức năng nghiệp vụ là các bước tiếp theo.

## 11. Khi dùng Spring Boot

Tọa độ starter thường dùng cho tích hợp là:

```text
org.mybatis.spring.boot:mybatis-spring-boot-starter
```

Chọn phiên bản theo bộ tương thích của dự án. Không thêm starter rồi đồng thời ghim tùy ý một phiên bản MyBatis-Spring hoặc MyBatis core khác mà chưa đọc kết quả giải quyết dependency.

Các điểm cần xác minh:

1. Starter phù hợp với thế hệ Spring Boot và JDK đang dùng.
2. Driver của cơ sở dữ liệu có trong runtime classpath của ứng dụng chính.
3. DataSource được cấu hình từ môi trường phù hợp.
4. Mapper được quét hoặc đăng ký đúng.
5. Mapper XML, nếu có, được đóng gói và cấu hình vị trí đúng.
6. Ứng dụng được khởi động bằng đúng sản phẩm đóng gói, không chỉ cấu hình IDE.

Có starter không có nghĩa mọi dependency đều cần khai báo lại thủ công. Ngược lại, cũng không nên giả định starter sẽ lựa chọn driver cho mọi hệ quản trị mà ứng dụng có thể dùng.

Khi có nhiều DataSource hoặc nhiều factory, lỗi liên kết Mapper với factory thường thuộc cấu hình tích hợp. Việc nạp được lớp `SqlSessionFactory` chỉ loại bỏ một nhóm lỗi classpath, không chứng minh liên kết bean đã đúng.

## 12. Phát hiện xung đột và thư viện trùng

### Tình huống 1: phụ thuộc bắc cầu đưa vào phiên bản khác

Một thư viện tích hợp có thể kéo MyBatis theo đường bắc cầu. Dự án đồng thời khai báo MyBatis trực tiếp với phiên bản khác.

Cách xử lý:

1. Xem cây dependency hoặc dependency insight.
2. Xác định phiên bản được chọn và lý do chọn.
3. Đối chiếu với yêu cầu tương thích của thành phần tích hợp.
4. Chốt bằng cơ chế quản lý phiên bản của dự án.
5. Chỉ exclusion khi đã hiểu đường phụ thuộc và thành phần nào sẽ cung cấp phiên bản thay thế.

Không xóa toàn bộ dependency bắc cầu chỉ để cây trông ngắn hơn.

### Tình huống 2: JAR chép tay cùng tồn tại với dependency build

IDE hoặc thư mục triển khai có một JAR cũ chép tay, trong khi build đã giải quyết một phiên bản khác. Cây dependency của công cụ build không nhất thiết mô tả JAR ngoài quy trình đó.

Dùng nguồn nạp lớp trong tiến trình lỗi để tìm vị trí thực tế. Chuẩn hóa một nguồn quản lý dependency thay vì sửa bằng cách thêm tiếp một JAR nữa.

### Tình huống 3: container cung cấp thư viện khác

Môi trường triển khai có thể có classloader cha hoặc thư viện dùng chung. Bản ứng dụng đóng gói đúng vẫn có thể nạp một lớp từ vị trí khác dự kiến theo chính sách classloader.

Cần điều tra chính sách nạp lớp của môi trường và quyền sở hữu thư viện. Không mặc định thứ tự classpath trong IDE giống môi trường triển khai.

### Tình huống 4: gộp JAR làm mất metadata

Một số cách tạo fat JAR có thể cần xử lý các resource trùng, chẳng hạn metadata dịch vụ dưới `META-INF/services`. Đối với JDBC, cơ chế tự phát hiện driver có thể bị ảnh hưởng nếu tài nguyên cần thiết bị bỏ hoặc ghi đè.

Không dùng việc thêm `Class.forName(...)` vào mọi nơi làm cách che lỗi đóng gói. Hãy xác định quy trình tạo sản phẩm có bảo toàn metadata cần thiết hay không. Cơ chế executable JAR và cơ chế gộp toàn bộ lớp vào một JAR không phải cùng một cách đóng gói.

## 13. Bảng chẩn đoán lỗi thường gặp

| Lỗi hoặc dấu hiệu | Điều có thể đang xảy ra | Bước kiểm tra đầu tiên |
| --- | --- | --- |
| `package org.apache.ibatis... does not exist` | MyBatis thiếu trên compile classpath | Dependency đúng module, scope và đồng bộ build |
| `ClassNotFoundException: org.postgresql.Driver` | Driver không có ở loader đang dùng | Runtime dependency và nguồn đóng gói |
| `NoClassDefFoundError` | Thiếu lớp liên quan hoặc lớp không khởi tạo được | Tên lớp, nguyên nhân gốc và stack trace đầy đủ |
| `NoSuchMethodError` | Lớp được nạp có API khác phiên bản mã caller kỳ vọng | Dependency tree và CodeSource thực tế |
| `UnsupportedClassVersionError` | JDK chạy không hỗ trợ bytecode của lớp | JDK runtime so với target và yêu cầu thư viện |
| `No suitable driver` | Driver không khả dụng hoặc không chấp nhận JDBC URL | Driver runtime, URL và cơ chế đăng ký/nạp |
| Không tìm thấy `mybatis-config.xml` | Resource thiếu hoặc tên đường dẫn sai | Nội dung sản phẩm đóng gói và tên resource |
| `Invalid bound statement` | Statement chưa đăng ký hoặc id/namespace không khớp | Mapper XML, namespace, id và cơ chế quét |
| Lỗi xác thực hoặc connection refused | Đã tới tầng kết nối nhưng môi trường không đáp ứng | URL, mạng, tài khoản và dịch vụ cơ sở dữ liệu |
| IDE chạy nhưng JAR lỗi | Hai môi trường có runtime classpath khác nhau | Lệnh khởi động và nội dung sản phẩm triển khai |

`NoClassDefFoundError` không luôn đồng nghĩa “thiếu đúng JAR của lớp được ghi tên”. Nếu lần khởi tạo trước đó thất bại, nguyên nhân gốc có thể xuất hiện sớm hơn trong log. Cần giữ và đọc chuỗi `Caused by`, tránh chỉ sửa theo dòng cuối cùng.

Lỗi không tìm thấy statement cũng không luôn là thiếu MyBatis core. Nếu ứng dụng đã tạo được phiên và lấy Mapper, cần kiểm tra đăng ký statement trước khi đổi phiên bản thư viện.

## 14. Quy trình xác minh gọn và có bằng chứng

Thực hiện theo thứ tự sau để tránh sửa nhiều biến cùng lúc:

1. **Xác định đúng tiến trình và module.** Ghi nhận JDK runtime, cách khởi động và sản phẩm được chạy.
2. **Đọc khai báo dependency.** Kiểm tra tọa độ, scope và nguồn quản lý phiên bản.
3. **Xem kết quả giải quyết.** Dùng cây dependency hoặc dependency insight ở đúng cấu hình runtime.
4. **Kiểm tra lớp thực tế.** Nạp lớp bằng tên và xem nguồn cung cấp trong môi trường có vấn đề.
5. **Kiểm tra resource.** Tìm cấu hình và Mapper XML theo đúng tên classpath nếu ứng dụng sử dụng chúng.
6. **Dựng MyBatis và chạy truy vấn thử.** Tách lỗi nạp thư viện khỏi lỗi kết nối và lỗi ánh xạ.
7. **Chạy qua sản phẩm đóng gói.** Dùng đúng cách khởi động dự kiến khi triển khai.
8. **Thử một Mapper nghiệp vụ tối thiểu.** Kiểm tra dữ liệu thực, namespace, tham số và kết quả cụ thể.

Chỉ làm sạch đầu ra build hoặc cache khi có lý do nghi ngờ dữ liệu cũ, hỏng hay không đồng bộ. Xóa toàn bộ cache không làm một dependency ở scope `test` tự xuất hiện trong runtime chính và không sửa được một URL sai.

## 15. Bài thực hành

### Bài 1: chứng minh vai trò của driver runtime

Trong một dự án thử, khai báo MyBatis core và driver theo đúng phạm vi. Chạy ClasspathProbe và smoke test. Sau đó tạm loại driver khỏi runtime của dự án thử, quan sát khác biệt rồi khôi phục khai báo.

Cần phân biệt rõ hai bằng chứng: MyBatis có thể vẫn nạp được, còn việc kết nối cần driver sẽ thất bại.

### Bài 2: chứng minh vai trò của resource

Tạo một Mapper XML ở `src/main/resources/mapper`. Kiểm tra resource bằng tên classpath. Trong dự án thử, đổi sai tên resource hoặc bỏ nó khỏi sản phẩm đóng gói, rồi quan sát lỗi.

Kết quả cần giải thích được là dependency đúng không bảo đảm resource của ứng dụng đã được đóng gói đúng.

### Bài 3: so sánh IDE và sản phẩm triển khai

Chạy ClasspathProbe bằng cấu hình IDE và bằng cách khởi động sản phẩm đóng gói. So sánh nguồn nạp MyBatis, driver và các resource.

Nếu khác nhau, tìm nguyên nhân từ cấu hình chạy hoặc đóng gói. Không chép thư viện vào máy triển khai mà bỏ qua khai báo build.

### Bài 4: đọc một xung đột có chủ đích

Ở dự án thử riêng, tạo hai đường phụ thuộc yêu cầu phiên bản khác nhau của cùng thư viện. Dùng công cụ dependency để xác định phiên bản cuối cùng được chọn. Không cần cố chạy một tập thư viện không tương thích trên môi trường thật.

Bằng chứng hoàn thành là giải thích được vì sao công cụ chọn phiên bản đó và đâu là nơi dự án nên quản lý nó.

## 16. Câu hỏi tự kiểm tra

1. Vì sao import được `java.sql.Connection` chưa chứng minh có JDBC driver?
2. Khi nào driver khai báo `runtime` là đủ, khi nào compile classpath cũng cần driver?
3. Vì sao dependency trong `dependencyManagement` có thể chưa xuất hiện ở runtime?
4. Kiểm thử có driver nhưng ứng dụng chính thiếu driver thường liên quan phạm vi nào?
5. Vì sao một JAR thường không tự mang toàn bộ dependency của dự án?
6. `version=null` trong manifest và `CLASS MISSING` có ý nghĩa khác nhau thế nào?
7. Một resource tồn tại trên classpath có đồng nghĩa MyBatis đã đăng ký statement không?
8. Vì sao cần chạy công cụ chẩn đoán trong chính môi trường đang lỗi?
9. Vì sao `NoSuchMethodError` gợi ý điều tra phiên bản thực tế được nạp?
10. Smoke test `SELECT 1` đã chứng minh được gì và còn cần kiểm tra gì trước khi dùng Mapper nghiệp vụ?

Mục tiêu của bước thiết lập là có một đường chạy tái lập được: phụ thuộc được quản lý rõ, lớp được nạp từ nguồn dự kiến, resource có mặt đúng nơi và một truy vấn MyBatis thực thi thành công. Từ nền tảng đó, các bài về cấu hình, Mapper, ánh xạ, giao dịch và tích hợp Spring Boot có thể được thực hành mà không bị lỗi classpath che khuất.