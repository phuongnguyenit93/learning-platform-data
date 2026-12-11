# Tách tiến trình JVM kiểm thử và truyền system property, JVM argument

Maven và Gradle điều phối việc biên dịch, đóng gói và chạy test từ một tiến trình build. Tuy nhiên, mã test có thể chạy trong chính tiến trình đó hoặc trong một JVM worker riêng do plugin hay task kiểm thử khởi tạo. Sự khác biệt này quyết định cấu hình nào mà test nhìn thấy, JVM argument được áp dụng ở đâu, tài nguyên được chia sẻ thế nào và lỗi có thể ảnh hưởng đến phần nào của pipeline.

Khi cần truyền cấu hình cho test, nhóm phải xác định đúng tiến trình đích. Một system property đặt cho Maven JVM không mặc nhiên có nghĩa mọi test worker đều nhận cùng giá trị. Tương tự, JVM argument dành cho Gradle daemon không phải cấu hình heap của tiến trình chạy test. Nếu đặt nhầm tầng, test có thể chạy với giá trị mặc định, dùng JDK khác dự kiến hoặc không nhận được tùy chọn như heap size, encoding hay module access.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, việc tách tiến trình và truyền tham số đúng giúp test run có thể tái lập, giới hạn ảnh hưởng giữa build và test, điều chỉnh mức song song, đồng thời ghi lại chính xác JVM đã thực thi test. Bài học này tập trung vào Maven Surefire/Failsafe, Gradle Test worker và cách xác minh JVM thực tế đang chạy test.

## 1. Phân biệt tiến trình build và tiến trình test

Một tiến trình là một chương trình đang chạy với bộ nhớ, system property, JVM option, thread và tài nguyên riêng. Khi Maven hoặc Gradle chạy test, có thể tồn tại nhiều JVM:

- **Build JVM:** chạy Maven hoặc Gradle, đọc cấu hình build, thực hiện task và điều phối plugin.
- **Test JVM/worker:** chạy test engine, test class và fixture trong môi trường JVM riêng.
- **Các tiến trình phụ thuộc:** ứng dụng test, database container, browser driver hoặc dịch vụ được khởi chạy để phục vụ test.

~~~mermaid
flowchart TD
    A["Terminal / CI job"] --> B["Maven hoặc Gradle launcher"]
    B --> C["Build JVM / Gradle daemon"]
    C --> D{"Cách chạy test"}
    D -->|"Fork / worker"| E["Test JVM 1"]
    D -->|"Parallel"| F["Test JVM 2 ... N"]
    D -->|"In-process"| G["Test trong Build JVM"]
    E --> H["Test engine và test classes"]
    F --> H
    G --> H
~~~

Với Maven Surefire, plugin có thể khởi chạy JVM fork để chạy unit test. Với Gradle, task Test mặc định sử dụng các worker JVM riêng để chạy test. Khi cấu hình tắt fork ở Maven, test chạy trong Maven JVM. Không nên suy luận tiến trình đích chỉ từ lệnh gọi mvn test hoặc gradle test; hãy kiểm tra cấu hình plugin/task và thông tin runtime bên trong test.

## 2. Vì sao cần tách JVM chạy test?

Tách test process mang lại các lợi ích vận hành:

- **Cô lập trạng thái:** system property, static field, classloader và một số thay đổi runtime của test không trực tiếp làm bẩn build JVM.
- **Giới hạn tác động của lỗi:** một test làm JVM crash hoặc gọi System.exit có thể kết thúc worker riêng mà không nhất thiết phá hỏng tiến trình điều phối build.
- **Điều chỉnh tài nguyên:** test worker có heap, stack, GC và JVM option riêng.
- **Kiểm soát song song:** nhiều worker có thể chạy đồng thời, mỗi worker có process ID và vùng nhớ riêng.
- **Chọn JDK:** tiến trình test có thể dùng toolchain phù hợp với mục tiêu kiểm thử.
- **Điều tra:** có thể ghi nhận Java version, java.home, PID và một số JVM option để xác định chính xác runtime.

Tách JVM không tự động cô lập dữ liệu bên ngoài. Các worker vẫn có thể dùng chung database, tài khoản, thư mục, cổng mạng hoặc endpoint. Vì vậy, process isolation cần kết hợp với namespace dữ liệu, account riêng, port riêng và cleanup phù hợp.

## 3. System property là gì?

System property là cặp khóa/giá trị dạng chuỗi được lưu trong môi trường runtime của một JVM. Mã Java đọc giá trị bằng System.getProperty và có thể đặt giá trị trong JVM hiện tại bằng System.setProperty.

~~~java
String environment = System.getProperty("test.env", "local");
String apiBaseUrl = System.getProperty("test.api.baseUrl");

if (apiBaseUrl == null || apiBaseUrl.isBlank()) {
    throw new IllegalStateException("Missing test.api.baseUrl");
}
~~~

Một JVM có thể được khởi tạo với system property qua tùy chọn -D:

~~~bash
java -Dtest.env=staging -Dtest.region=ap-southeast-1 -jar test-runner.jar
~~~

Trong ví dụ, test.env và test.region là system property của JVM chạy test. Giá trị mặc định trong System.getProperty(key, defaultValue) chỉ nên dùng cho cấu hình an toàn như local; các endpoint hoặc tài khoản bắt buộc nên được xác thực rõ ràng trước khi test bắt đầu.

System property có phạm vi trong một JVM. Nếu Maven JVM gọi một test worker JVM, System.setProperty trong Maven không tự thay đổi system property của worker. Giá trị phải được truyền qua cấu hình plugin, command line của worker hoặc một cơ chế truyền cấu hình khác.

## 4. JVM argument và system property khác nhau thế nào?

JVM argument là các tùy chọn được cung cấp khi khởi động JVM. Một số tùy chọn điều khiển bộ nhớ, GC, assertion hoặc quyền truy cập module. Tùy chọn -Dname=value cũng là một JVM startup option, đồng thời tạo system property.

| Nhóm | Ví dụ | Tác dụng |
|---|---|---|
| Heap | -Xms256m, -Xmx1g | Thiết lập heap ban đầu và giới hạn heap |
| Stack | -Xss1m | Giới hạn stack cho thread |
| Garbage collector | -XX:+UseG1GC | Chọn hoặc điều chỉnh GC |
| Assertion | -ea | Bật Java assertions |
| Encoding | -Dfile.encoding=UTF-8 | Đặt system property về encoding mặc định |
| Ứng dụng | -Dtest.env=staging | Cung cấp cấu hình cho mã test |
| Module access | --add-opens=java.base/java.lang=ALL-UNNAMED | Mở package cho reflective access khi thực sự cần |

Có thể ghi nhớ:

- **System property:** giá trị cấu hình mà test hoặc thư viện đọc qua System.getProperty.
- **JVM argument:** thiết lập cần có trước khi JVM khởi động, chẳng hạn heap, stack, GC hoặc module access.
- **Environment variable:** giá trị mà công cụ hoặc ứng dụng được thiết kế để đọc từ môi trường.
- **Program argument:** giá trị truyền vào hàm main(String[] args) hoặc command line của test runner.

Không phải mọi cấu hình đều cần truyền qua -D. Chọn cơ chế phù hợp với cách ứng dụng đọc cấu hình và ghi lại nguồn của giá trị.

## 5. Ranh giới truyền tham số

Một giá trị có thể xuất hiện ở nhiều tầng:

1. Shell hoặc CI job có environment variable.
2. Maven/Gradle launcher nhận tham số dòng lệnh.
3. Build JVM đọc system property hoặc project property.
4. Plugin/task tạo test worker.
5. Test JVM nhận JVM argument, system property hoặc environment variable.
6. Test code đọc giá trị từ runtime.

~~~mermaid
flowchart TD
    A["CI variables / command line"] --> B["Build JVM"]
    B --> C["Maven plugin / Gradle Test task"]
    C --> D["Test worker JVM startup"]
    D --> E["System.getProperty / Runtime"]
    E --> F["Test code"]
~~~

Khi test không nhận được giá trị, cần kiểm tra từng ranh giới. Giá trị đã có trong build JVM chưa chắc đã có trong test JVM. Biến môi trường có thể được kế thừa bởi tiến trình con, nhưng system property của JVM cha thì không tự kế thừa như một bản sao độc lập.

Một quy tắc vận hành tốt là định nghĩa rõ từng tham số thuộc tầng nào và dùng một cơ chế truyền có chủ đích. Không dựa vào việc một máy cá nhân đang có biến môi trường hoặc JVM option toàn cục mà CI không có.

## 6. Maven Surefire: chạy test trong JVM fork

Maven Surefire thường được dùng để chạy unit test trong phase test. Khi forkCount lớn hơn 0, plugin khởi chạy một hoặc nhiều JVM riêng cho test. Các tham số quan trọng gồm:

- forkCount: số JVM fork tối đa có thể chạy song song.
- reuseForks: quyết định có tái sử dụng JVM fork cho nhiều test class hay không.
- argLine: JVM argument truyền cho tiến trình fork.
- systemPropertyVariables: system property truyền cho test JVM.
- workingDirectory: thư mục làm việc của tiến trình test khi cần cấu hình riêng.

Ví dụ cấu hình Surefire trong pom.xml:

~~~xml
<properties>
    <maven-surefire-plugin.version>3.5.4</maven-surefire-plugin.version>
    <test.env>local</test.env>
    <test.api.baseUrl>http://127.0.0.1:8080</test.api.baseUrl>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${maven-surefire-plugin.version}</version>
            <configuration>
                <forkCount>1</forkCount>
                <reuseForks>true</reuseForks>
                <argLine>-Xms256m -Xmx1g -Dfile.encoding=UTF-8</argLine>
                <systemPropertyVariables>
                    <test.env>${test.env}</test.env>
                    <test.api.baseUrl>${test.api.baseUrl}</test.api.baseUrl>
                </systemPropertyVariables>
            </configuration>
        </plugin>
    </plugins>
</build>
~~~

Ví dụ pin phiên bản plugin để cấu hình có thể được kiểm soát trong repository. Có thể chuyển version sang một Maven property dùng chung nếu dự án đã có quy ước quản lý plugin version.

Chạy với môi trường staging:

~~~bash
mvn -Dtest.env=staging -Dtest.api.baseUrl=https://staging.example.test test
~~~

Trong cấu hình trên, Maven property được ánh xạ vào systemPropertyVariables, để test JVM nhận được test.env và test.api.baseUrl. Một số phiên bản Surefire có cơ chế promote Maven user properties thành system property của test JVM; hành vi này phụ thuộc phiên bản và cấu hình plugin. Ánh xạ tường minh giúp người đọc thấy rõ hợp đồng truyền tham số và tránh phụ thuộc vào mặc định không được kiểm soát.

Không đưa password hoặc token thật vào dòng lệnh -D. Tham số dòng lệnh có thể xuất hiện trong process list, log CI hoặc báo cáo chẩn đoán.

## 7. Maven: truyền JVM argument bằng argLine

argLine dành cho JVM argument của tiến trình fork. Đây là nơi phù hợp để cấu hình heap, stack, assertion, GC hoặc module access cho test worker.

~~~xml
<configuration>
    <forkCount>1</forkCount>
    <reuseForks>true</reuseForks>
    <argLine>-Xms256m -Xmx1536m -Xss1m -ea -Dfile.encoding=UTF-8</argLine>
</configuration>
~~~

Trong pom.xml thực tế, giá trị argLine có thể viết trên một dòng hoặc theo cách XML mà plugin hỗ trợ. Hãy xác minh command line thực tế của fork khi cần điều tra.

Một số thư viện instrumentation như JaCoCo cũng cần chèn Java agent vào argLine. Nếu cấu hình Surefire ghi đè argLine do JaCoCo tạo ra, coverage agent có thể không được nạp. Với cơ chế late property evaluation của Maven Surefire, mẫu thường gặp là:

~~~xml
<properties>
    <argLine></argLine>
</properties>

<configuration>
    <argLine>@{argLine} -Xmx1g</argLine>
</configuration>
~~~

Chỉ dùng @{argLine} khi dự án có plugin hoặc cấu hình khác cập nhật property này. Hãy kiểm tra effective POM và log plugin để tránh bỏ mất agent argument hoặc truyền một placeholder chưa được phân giải.

argLine không phải nơi thay thế cho toàn bộ cấu hình ứng dụng. Với giá trị như test.env, tenant hoặc api.baseUrl, ưu tiên systemPropertyVariables để tách cấu hình ứng dụng khỏi JVM tuning.

## 8. Maven: forkCount, reuseForks và tác động tới trạng thái

forkCount và reuseForks ảnh hưởng trực tiếp tới vòng đời JVM test:

| Cấu hình | Hành vi | Hệ quả cần cân nhắc |
|---|---|---|
| forkCount=0 | Không tạo JVM fork; test chạy trong Maven JVM | argLine không được áp dụng như cấu hình fork; trạng thái test có thể ảnh hưởng build JVM |
| forkCount=1, reuseForks=true | Một fork được tái sử dụng cho nhiều test class | Tốc độ tốt hơn, nhưng static state và system property có thể tồn tại giữa class |
| forkCount=2, reuseForks=true | Tối đa hai fork chạy song song và được tái sử dụng | Cần cô lập dữ liệu, port và account giữa fork |
| reuseForks=false | Tạo JVM fork mới theo từng test class | Cô lập process tốt hơn nhưng tăng chi phí khởi động |

forkCount=0 là chế độ in-process. Trong chế độ này, thay đổi system property, system state hoặc một số thiết lập runtime trong test có thể tác động tới Maven JVM và plugin khác trong cùng tiến trình. Đây thường không phải lựa chọn tốt nếu test có khả năng làm bẩn runtime hoặc cần JVM option riêng.

reuseForks=true tái sử dụng worker để giảm thời gian khởi động. Vì vậy, test không được giả định mỗi test class bắt đầu trong một JVM mới. Nếu test thay đổi system property, locale, default timezone hoặc static singleton, cần khôi phục trạng thái sau test.

Tăng forkCount có thể giảm thời gian chạy nhưng tăng CPU, RAM và tải lên môi trường. Nếu mỗi fork có -Xmx1g, bốn fork có thể tạo mức heap tối đa danh nghĩa khoảng 4 GB, chưa tính Maven JVM, native memory, metaspace và các tiến trình phụ thuộc. Chọn concurrency theo giới hạn runner và khả năng chịu tải của môi trường test.

## 9. Maven Surefire và Failsafe có cấu hình riêng

Surefire thường chạy unit test trong phase test. Failsafe thường chạy integration test qua các goal integration-test và verify. Nếu dự án dùng cả hai, hãy cấu hình JVM argument và system property cho đúng plugin.

Ví dụ Failsafe:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
    <configuration>
        <forkCount>1</forkCount>
        <reuseForks>true</reuseForks>
        <argLine>-Xmx2g -Dfile.encoding=UTF-8</argLine>
        <systemPropertyVariables>
            <test.env>${test.env}</test.env>
            <test.api.baseUrl>${test.api.baseUrl}</test.api.baseUrl>
        </systemPropertyVariables>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Chạy integration test theo lifecycle:

~~~bash
mvn -Dtest.env=staging -Dtest.api.baseUrl=https://staging.example.test verify
~~~

Không giả định cấu hình đã đặt trong Surefire tự động áp dụng cho Failsafe. Hãy giữ hai plugin đồng nhất ở những tham số cần thiết hoặc quản lý cấu hình chung theo cơ chế Maven mà dự án đã chuẩn hóa.

## 10. Maven property, system property và environment variable

Ba loại giá trị này thường bị nhầm lẫn:

| Loại | Cách truyền | Cách đọc |
|---|---|---|
| Maven user property | mvn -Dtest.env=staging | Maven interpolation trong POM/plugin |
| Test JVM system property | Surefire systemPropertyVariables hoặc JVM -D trong argLine | System.getProperty("test.env") |
| Environment variable | TEST_ENV=staging trong môi trường tiến trình | System.getenv("TEST_ENV") |

Một Maven property có thể được dùng để cấu hình plugin, nhưng việc test JVM có nhận nó như system property hay không cần dựa trên phiên bản và cấu hình Surefire/Failsafe. Nếu test đọc System.getProperty, hãy truyền rõ qua systemPropertyVariables hoặc argLine.

Environment variable thường được tiến trình con kế thừa từ môi trường của build process, trừ khi cấu hình tiến trình thay đổi environment. Nhưng environment variable không tự trở thành system property. Nếu test code gọi System.getProperty("test.env"), biến TEST_ENV sẽ không tự xuất hiện dưới khóa đó.

Không dùng -P của Maven hoặc -P của Gradle như thể đó là system property của test JVM. Các tùy chọn này thuộc cơ chế project/profile của build tool; cần ánh xạ sang test process nếu test code cần đọc.

## 11. Gradle Test task và worker JVM

Gradle chạy test thông qua task thuộc kiểu Test. Task này tạo các worker JVM riêng để thực thi test. Cấu hình task quyết định JVM argument, system property, environment và số worker.

Các thuộc tính thường dùng:

- jvmArgs: thêm JVM argument cho test worker.
- systemProperty: đặt một system property cho test process.
- environment: thêm hoặc ghi đè environment variable cho tiến trình test.
- maxHeapSize: đặt giới hạn heap cho test worker.
- maxParallelForks: số worker JVM tối đa chạy song song.
- forkEvery: số test class chạy trước khi worker được khởi động lại; giá trị 0 nghĩa là không đặt ngưỡng tái khởi động theo class.
- javaLauncher: chọn Java launcher cho task khi dự án cần chỉ định toolchain.

Ví dụ Gradle Kotlin DSL:

~~~kotlin
import org.gradle.api.tasks.testing.Test

val testEnv = providers.gradleProperty("testEnv").orElse("local")
val apiBaseUrl = providers.gradleProperty("testApiBaseUrl")
    .orElse("http://127.0.0.1:8080")

tasks.withType<Test>().configureEach {
    systemProperty("test.env", testEnv.get())
    systemProperty("test.api.baseUrl", apiBaseUrl.get())

    jvmArgs("-Xms256m", "-Xss1m", "-ea")
    maxHeapSize = "1g"

    maxParallelForks = 2
    forkEvery = 0
}
~~~

Chạy test với project property:

~~~bash
./gradlew test -PtestEnv=staging -PtestApiBaseUrl=https://staging.example.test
~~~

Trong cấu hình này, -PtestEnv là Gradle project property. Build script đọc giá trị đó rồi truyền tường minh sang test worker bằng systemProperty. Test code nhận giá trị bằng System.getProperty("test.env").

Nếu dùng Groovy DSL, cú pháp tương đương có thể được viết bằng tasks.withType(Test).configureEach { ... }. Hãy dùng một phong cách DSL nhất quán với build script hiện tại.

## 12. Gradle daemon JVM không phải Test worker JVM

Gradle có thể dùng daemon để giữ build JVM giữa các lần chạy. Các tham số trong org.gradle.jvmargs cấu hình JVM của Gradle daemon, không phải mặc định là JVM argument cho test worker.

Ví dụ trong gradle.properties:

~~~properties
org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8
~~~

Cấu hình này điều chỉnh daemon. Để điều chỉnh test worker, dùng cấu hình của task Test như jvmArgs, maxHeapSize và systemProperty.

| Nguồn cấu hình | Tiến trình đích thường gặp | Ví dụ |
|---|---|---|
| org.gradle.jvmargs | Gradle daemon | Heap cho build |
| GRADLE_OPTS | Gradle client/launcher | JVM option cho tiến trình khởi chạy Gradle |
| tasks.withType<Test>().jvmArgs(...) | Test worker JVM | Heap tuning, assertion, module option |
| Test.systemProperty(...) | Test worker JVM | test.env, test.region |
| Test.environment(...) | Test worker process | TEST_ENV, biến cấu hình được phép |

Đừng tăng org.gradle.jvmargs với kỳ vọng giải quyết OutOfMemoryError trong test worker. Hãy xác định process nào hết bộ nhớ từ log, PID và JVM diagnostics rồi điều chỉnh đúng tầng.

## 13. Chọn JDK cho tiến trình test

JDK chạy build và JDK chạy test có thể khác nhau. Maven có thể được khởi động bằng một JDK, trong khi plugin hoặc toolchain chọn JDK khác cho forked test. Gradle cũng có thể cấu hình Java toolchain hoặc Java launcher cho task Test.

Với Gradle, có thể khai báo toolchain ở cấp dự án:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
~~~

Nếu một task Test cần launcher riêng, có thể cấu hình javaLauncher theo Java toolchain provider. Cú pháp cụ thể phụ thuộc cấu trúc build script và phiên bản Gradle.

Với Maven, dự án có thể dùng Maven Toolchains và cấu hình plugin kiểm thử để chọn JDK phù hợp. Cần xác minh plugin version có hỗ trợ lựa chọn toolchain và JDK được cài trên runner.

Không chỉ ghi kết quả java -version trong terminal rồi kết luận test dùng cùng JDK. Hãy ghi java.version và java.home từ bên trong test worker.

## 14. Đọc system property trong test code

Test nên đọc property qua một lớp cấu hình tập trung, thay vì rải System.getProperty ở nhiều test. Điều này giúp xác thực bắt buộc, cung cấp default an toàn và đưa thông báo lỗi rõ ràng.

~~~java
public final class TestSettings {
    private TestSettings() {}

    public static String required(String name) {
        String value = System.getProperty(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Required test system property is missing: " + name
            );
        }
        return value;
    }

    public static String environment() {
        return System.getProperty("test.env", "local");
    }

    public static String apiBaseUrl() {
        return required("test.api.baseUrl");
    }
}
~~~

Test sử dụng:

~~~java
@Test
void testEnvironmentIsConfigured() {
    assertEquals("staging", TestSettings.environment());
    assertTrue(TestSettings.apiBaseUrl().startsWith("https://"));
}
~~~

Ví dụ này minh họa cách đọc cấu hình. Trong dự án thật, nên validate URL, allowlist hostname, TLS và chính sách môi trường ở bước preflight. Không đưa password hoặc token vào exception message.

## 15. Xác minh JVM thực tế đang chạy test

Khi cấu hình không có tác dụng, hãy thu thập thông tin từ bên trong test worker. Những giá trị hữu ích gồm:

- java.version: phiên bản runtime.
- java.home: thư mục JDK/JRE thực tế.
- user.dir: working directory.
- file.encoding: encoding mặc định.
- PID của process.
- Các JVM input argument đã được chọn lọc và làm sạch.
- Những system property không nhạy cảm mà test thực sự cần.

~~~java
import java.lang.management.ManagementFactory;

public final class RuntimeDiagnostics {
    public static void logSafeRuntimeInfo() {
        System.out.println("java.version=" + System.getProperty("java.version"));
        System.out.println("java.home=" + System.getProperty("java.home"));
        System.out.println("user.dir=" + System.getProperty("user.dir"));
        System.out.println("file.encoding=" + System.getProperty("file.encoding"));
        System.out.println("test.env=" + System.getProperty("test.env", "<missing>"));
        System.out.println("pid=" + ProcessHandle.current().pid());

        long inputArgumentCount =
            ManagementFactory.getRuntimeMXBean().getInputArguments().size();
        System.out.println("jvm.inputArgumentCount=" + inputArgumentCount);
    }
}
~~~

ProcessHandle có từ Java 9. Với runtime Java cũ hơn, cần cách lấy PID tương thích. Ví dụ chỉ ghi số lượng JVM argument, không in toàn bộ command line. JVM argument có thể chứa giá trị nhạy cảm nếu nhóm truyền sai cách.

Để xác minh process có được fork hay không, so sánh PID của build process và test worker bằng công cụ chẩn đoán phù hợp, đồng thời xem log Surefire hoặc Gradle worker. Không dựa duy nhất vào tên task hoặc cấu hình trong file.

## 16. Truyền cấu hình an toàn và bảo vệ secret

System property và JVM argument có thể xuất hiện trong process list, crash dump, log build hoặc thông tin chẩn đoán. Vì vậy, không truyền password, access token, private key hoặc credential thật bằng -Dsecret=... hay argLine.

Nguyên tắc:

1. Chỉ truyền qua system property các giá trị cấu hình không nhạy cảm như environment name, API base URL hoặc feature flag.
2. Lấy credential từ secret manager hoặc cơ chế secret injection được tổ chức phê duyệt.
3. Cấp quyền theo job và môi trường; ưu tiên credential ngắn hạn.
4. Không dump toàn bộ System.getProperties() vào log.
5. Không in toàn bộ JVM input arguments khi chưa lọc.
6. Che Authorization header, cookie và trường nhạy cảm trong log HTTP.
7. Không ghi secret vào test report, screenshot hoặc assertion message.
8. Thu hồi credential nếu phát hiện bị lộ trong command, log hoặc artifact.

Environment variable cũng cần được xử lý theo chính sách bảo mật. Việc dùng biến môi trường không tự động làm secret an toàn; log và tiến trình con vẫn có thể truy cập biến đó. Cần dùng secret provider và quyền truy cập thích hợp, đồng thời tránh in môi trường đầy đủ khi debug.

## 17. Cấu hình worker song song và định danh riêng

Khi Maven hoặc Gradle chạy nhiều worker, mỗi JVM có bộ nhớ và system property riêng, nhưng các worker vẫn có thể đụng nhau ở tài nguyên bên ngoài. Ví dụ, hai worker cùng dùng port 8081, cùng ghi một thư mục hoặc sửa một tài khoản có thể tạo test flaky.

Maven Surefire cung cấp placeholder surefire.forkNumber để phân biệt fork trong cấu hình hỗ trợ placeholder này. Có thể dùng nó để tạo namespace hoặc port riêng:

~~~xml
<systemPropertyVariables>
    <test.worker>${surefire.forkNumber}</test.worker>
</systemPropertyVariables>
~~~

Gradle cung cấp system property org.gradle.test.worker cho test worker. Test có thể dùng giá trị này để tạo thư mục hoặc namespace riêng:

~~~java
String workerId = System.getProperty("org.gradle.test.worker", "1");
String namespace = "qa-" + workerId;
~~~

Không dùng worker ID làm định danh duy nhất cho mọi dữ liệu nếu nhiều test trong cùng worker chạy tuần tự. Kết hợp run ID, worker ID và test ID để tạo resource name riêng.

Cũng cần giới hạn maxParallelForks hoặc forkCount theo tài nguyên thực tế. Nhiều worker không luôn làm test nhanh hơn nếu database, API hoặc runner bị quá tải.

## 18. System property có thể bị rò giữa các test trong cùng worker

Khi worker được tái sử dụng, system property được đặt hoặc thay đổi bởi một test có thể còn tồn tại khi test khác chạy. Đây là nguồn gây lỗi phụ thuộc thứ tự.

Ví dụ không an toàn:

~~~java
@Test
void testWithTemporaryRegion() {
    System.setProperty("test.region", "region-a");
    // Test kết thúc nhưng không khôi phục giá trị cũ.
}
~~~

Cách an toàn hơn là lưu và khôi phục giá trị:

~~~java
String previous = System.getProperty("test.region");

try {
    System.setProperty("test.region", "region-a");
    // Thực hiện phần kiểm tra cần property tạm thời.
} finally {
    if (previous == null) {
        System.clearProperty("test.region");
    } else {
        System.setProperty("test.region", previous);
    }
}
~~~

Tốt hơn nữa, truyền cấu hình theo đối tượng hoặc fixture nếu logic cho phép, thay vì sửa global system property. Dùng property khởi tạo JVM cho cấu hình ổn định của cả worker; dùng object cấu hình riêng cho dữ liệu biến đổi theo test.

## 19. Thay đổi JVM argument có hiệu lực khi nào?

JVM argument được xử lý khi JVM khởi động. Thay đổi System.setProperty sau khi JVM đã chạy không thể thay đổi heap size, GC đã chọn, stack size hoặc module access của process.

Ví dụ, gọi System.setProperty("java.io.tmpdir", "...") không tương đương với khởi động JVM bằng -Djava.io.tmpdir=...; một số thư viện đã đọc giá trị lúc khởi động và giữ lại trong cache. Tương tự, không thể tăng -Xmx bằng cách thay đổi system property sau khi test đã bắt đầu.

Nếu cần đổi heap, GC, --add-opens hoặc assertion, phải sửa cấu hình JVM startup ở đúng task/plugin rồi tạo worker mới. Khi worker được tái sử dụng, cấu hình mới chỉ có hiệu lực sau khi tiến trình test mới được khởi động.

## 20. Điều tra khi tham số không đến được test JVM

Khi test đọc được property ở local nhưng không đọc được trên CI, hãy kiểm tra theo thứ tự:

1. **Nguồn:** tham số có được CI job, shell hoặc build command cấp không?
2. **Build JVM:** Maven/Gradle có đọc đúng giá trị không?
3. **Ánh xạ:** plugin/task có truyền property sang test worker không?
4. **Fork:** test có thực sự chạy trong JVM fork hay đang in-process?
5. **Tên khóa:** code có đọc đúng tên property, phân biệt chữ hoa/thường không?
6. **Ưu tiên:** giá trị mặc định hoặc cấu hình khác có ghi đè giá trị mong muốn không?
7. **Runtime:** test worker dùng đúng Java version, java.home và working directory không?
8. **Log:** giá trị có bị che, không được log hoặc bị loại bỏ bởi cấu hình sanitize không?

Với Maven, xem effective POM và log Surefire/Failsafe để xác định cấu hình plugin cuối cùng. Với Gradle, dùng log task và thông tin test worker để xác minh Test task đã nhận system property và JVM option.

Không in toàn bộ system property hoặc environment để điều tra. Hãy log một danh sách allowlist gồm tên property không nhạy cảm và trạng thái có/không có. Nếu cần xem giá trị, chỉ log giá trị đã được phê duyệt.

## 21. Những lỗi cấu hình thường gặp

**Đặt MAVEN_OPTS rồi mong test worker nhận cùng JVM argument:** MAVEN_OPTS chủ yếu cấu hình Maven JVM. Dùng argLine cho Surefire/Failsafe fork.

**Đặt org.gradle.jvmargs để tăng heap của test:** đây là cấu hình daemon. Dùng maxHeapSize hoặc jvmArgs trên task Test.

**Dùng Maven -D nhưng test không đọc được property:** Maven user property và test JVM system property là hai tầng. Ánh xạ rõ qua systemPropertyVariables hoặc cấu hình plugin phù hợp.

**Dùng Gradle -P rồi gọi System.getProperty trực tiếp:** project property không tự trở thành test system property. Đọc bằng providers.gradleProperty rồi gọi systemProperty.

**Đặt argLine khi forkCount=0:** không có fork JVM để nhận startup argument. Bật fork nếu cần JVM option riêng hoặc hiểu rõ tác động của in-process mode.

**Chỉ cấu hình Surefire mà quên Failsafe:** unit test nhận property nhưng integration test không nhận. Cấu hình đúng plugin cho từng loại test.

**Ghi đè argLine do JaCoCo tạo:** coverage agent không được nạp. Kết hợp argument theo cơ chế late evaluation và xác minh log plugin.

**Dùng reuseForks=true nhưng để lại system property:** test class sau nhận trạng thái từ test class trước. Khôi phục global state hoặc tăng mức cô lập khi cần.

**Tăng số fork quá cao:** runner hết RAM hoặc môi trường quá tải. Tính tổng heap, native memory và tải dịch vụ trước khi tăng concurrency.

**In toàn bộ JVM argument để debug:** có thể làm lộ secret đã truyền sai qua command line. Chỉ log thông tin runtime đã được lọc.

**Giả định build JDK và test JDK giống nhau:** test có thể chạy trên toolchain khác. Ghi java.version và java.home từ worker.

**Dùng system property cho dữ liệu thay đổi theo từng test:** global state có thể rò giữa test. Dùng fixture hoặc object cấu hình có phạm vi hẹp.

## 22. Checklist cấu hình và xác minh

**Trước khi chạy**

- [ ] Xác định build JVM và test JVM có tách biệt hay không.
- [ ] Chọn đúng plugin Surefire/Failsafe hoặc task Gradle Test.
- [ ] Chọn JDK/toolchain mà test cần sử dụng.
- [ ] Đặt system property bằng cơ chế truyền rõ ràng.
- [ ] Đặt JVM argument tại cấu hình của test process.
- [ ] Kiểm tra forkCount, reuseForks, maxParallelForks và forkEvery.
- [ ] Kiểm tra argLine có bị plugin instrumentation ghi đè không.
- [ ] Không truyền secret qua -D hoặc JVM argument.

**Trong khi chạy**

- [ ] Ghi Java version, java.home, PID và các property không nhạy cảm.
- [ ] Xác minh test worker nhận đúng giá trị cấu hình.
- [ ] Theo dõi RAM, CPU và số worker đang hoạt động.
- [ ] Dùng namespace riêng cho worker và dữ liệu có thể thay đổi.
- [ ] Khôi phục system property hoặc global state sau test.
- [ ] Không log toàn bộ system properties, environment hoặc JVM arguments.

**Sau khi chạy**

- [ ] Lưu build command, plugin/task configuration và test report.
- [ ] Ghi nhận JDK, JVM option liên quan và số worker thực tế.
- [ ] Kiểm tra lỗi thiếu property hoặc giá trị fallback ngoài dự kiến.
- [ ] Xác nhận không còn process test hoặc tài nguyên tạm ngoài ý muốn.
- [ ] So sánh cấu hình giữa local và CI khi kết quả khác nhau.
- [ ] Cập nhật tài liệu cấu hình nếu hợp đồng truyền tham số thay đổi.

## 23. Nguyên tắc vận hành

Tách tiến trình JVM kiểm thử và truyền system property, JVM argument cần tuân thủ các nguyên tắc sau:

1. **Biết đúng process đích:** phân biệt Maven/Gradle build JVM với test worker JVM.
2. **Truyền đúng loại tham số:** system property cho cấu hình ứng dụng; JVM argument cho thiết lập khởi động runtime; environment variable cho ứng dụng đọc từ môi trường.
3. **Cấu hình đúng plugin/task:** Surefire, Failsafe và Gradle Test có cơ chế riêng.
4. **Hiểu vòng đời fork:** forkCount, reuseForks, maxParallelForks và forkEvery ảnh hưởng số process và trạng thái chia sẻ.
5. **Xác minh runtime thực tế:** ghi Java version, java.home, PID và property cần thiết từ test worker.
6. **Cô lập dữ liệu song song:** mỗi worker có namespace và tài nguyên phù hợp.
7. **Không để global state rò:** khôi phục system property và trạng thái mutable sau test.
8. **Bảo vệ secret:** không đưa credential vào JVM argument, system property, log hoặc artifact.
9. **Chọn tài nguyên có căn cứ:** tính heap và concurrency theo giới hạn runner và môi trường.
10. **Giữ cấu hình có thể truy vết:** liên kết build, plugin/task, JDK, tham số và test run.

Khi hiểu ranh giới tiến trình và truyền tham số đúng tầng, nhóm có thể điều khiển JVM chạy test một cách nhất quán. Test nhận đúng cấu hình, tài nguyên được phân bổ phù hợp, worker song song ít xung đột và thông tin runtime đủ để điều tra sai lệch giữa local với CI.
