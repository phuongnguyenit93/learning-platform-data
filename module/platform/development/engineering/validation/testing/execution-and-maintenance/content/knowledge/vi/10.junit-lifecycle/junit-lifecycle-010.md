# Giữ hành vi nhất quán giữa IDE, dòng lệnh và CI

Một test JUnit có thể đạt khi chạy trong IDE nhưng thất bại khi chạy bằng dòng lệnh, hoặc ngược lại khi đưa lên CI. Có khi test không được khám phá; có khi fixture, extension hay lifecycle callback chạy khác thứ tự; cũng có khi mã nguồn giống nhau nhưng JDK, dependency, working directory, system property, timezone hoặc số worker lại khác. Những khác biệt này khiến kết quả kiểm thử khó tái lập và làm nhóm mất thời gian điều tra môi trường thay vì hành vi sản phẩm.

Muốn giữ kết quả nhất quán, nhóm cần một nguồn cấu hình dùng chung cho build tool và JUnit Platform, khóa phiên bản công cụ, chuẩn hóa cách khám phá test, xác định rõ lifecycle và điều kiện môi trường, rồi dùng cùng lệnh chạy chuẩn trong CI và khi cần tái hiện cục bộ. IDE vẫn có thể hỗ trợ chạy nhanh từng test, nhưng cần bảo đảm cấu hình chạy đó tương đương với cấu hình của dự án.

## 1. Mục tiêu và phạm vi

Bài học tập trung vào JUnit 5 (JUnit Platform, Jupiter và các engine liên quan) trong dự án Java dùng Gradle hoặc Maven. Các nguyên tắc cũng áp dụng cho dự án JVM khác có IDE runner và CI runner.

Sau bài học, người thực hiện có thể:

- Nhận diện nguyên nhân khiến cùng một test cho kết quả khác nhau giữa IDE, CLI và CI.
- Chuẩn hóa JDK, build tool, JUnit engine, plugin và dependency.
- Dùng cấu hình chung để kiểm soát discovery, tag, lifecycle và parallel execution.
- Quản lý system property, environment variable, working directory, timezone và test resource.
- Thiết lập IDE chạy theo cấu hình dự án và tái hiện lệnh CI từ terminal.
- Thu thập report và bằng chứng đủ để so sánh ba môi trường chạy.

Mục tiêu không phải buộc mọi lần chạy đều có cùng thời lượng hoặc cùng thứ tự log. Điều cần nhất quán là cùng một cấu hình dự án phải khám phá cùng tập test, áp dụng cùng semantics và tạo kết quả có thể giải thích. Nếu môi trường khác nhau có chủ đích, khác biệt đó phải được ghi nhận.

## 2. Tình huống thường gặp

Một developer chạy `OrderServiceTest` trong IDE và thấy tất cả test đạt. Khi chạy `./gradlew test`, một test không được tìm thấy. CI lại tìm thấy test nhưng thất bại do timezone UTC và database service được khởi tạo bằng container khác.

Các khác biệt có thể nằm ở nhiều lớp:

| Lớp | IDE | CLI | CI |
|---|---|---|---|
| JDK | JDK được cấu hình riêng trong IDE | JDK từ `JAVA_HOME` hoặc toolchain | JDK của runner/container |
| Build | IDE compiler/test runner | Gradle/Maven wrapper | Wrapper trong pipeline |
| JUnit | IDE có thể chạy trực tiếp qua integration | JUnit Platform và engine trong build | Cùng build nhưng dependency/cache/runtime khác |
| Discovery | Run configuration có thể chỉ định class/method | Test filters, source set và plugin | Filter từ workflow hoặc task parameters |
| Working directory | Có thể là module hoặc project root | Thường là thư mục chạy lệnh | Thư mục checkout hoặc working-directory của job |
| Environment | Biến môi trường từ IDE run config | Biến của terminal | Secrets, variables và service container |
| Lifecycle | Cấu hình JVM và runner của IDE | Cấu hình JUnit Platform | Cấu hình test task và worker |
| Parallelism | Có thể chạy nhiều run cùng lúc | Worker của build tool | Shard/job/worker được pipeline phân phối |

Khi gặp sai khác, đừng vội sửa assertion. Trước tiên hãy so sánh manifest của ba môi trường để tìm điều kiện khác nhau.

## 3. Dùng build tool làm nguồn cấu hình chuẩn

Trong dự án có Gradle hoặc Maven, build tool nên là nguồn cấu hình chuẩn cho compile, test classpath, JUnit engine, test discovery và report. IDE nên đồng bộ dự án từ build tool hoặc delegate test run về build tool khi cần kiểm tra tính tương đương.

Các nguyên tắc:

- Commit Gradle Wrapper (`gradlew`, `gradlew.bat`, `gradle/wrapper`) hoặc Maven Wrapper (`mvnw`, `.mvn/wrapper`) vào repository.
- Khai báo JDK toolchain hoặc quy định JDK dự án rõ ràng.
- Khóa phiên bản dependency bằng BOM, dependency constraints hoặc lockfile theo chính sách dự án.
- Cấu hình JUnit Platform và engine ở build file.
- Đặt test resources và `junit-platform.properties` trong source set chuẩn.
- Không dựa vào plugin hoặc JUnit engine chỉ được cài cục bộ trong IDE.
- Đưa các tham số test quan trọng vào cấu hình version-controlled.

Wrapper giúp developer và CI dùng cùng phiên bản build tool. Nó không tự đảm bảo cùng JDK hoặc dependency nếu các phần đó chưa được khóa.

## 4. Cấu hình JDK và runtime nhất quán

JDK khác phiên bản có thể làm thay đổi compiler behavior, reflection, TLS, timezone database, garbage collection hoặc API có sẵn. Hãy ghi rõ JDK được hỗ trợ và dùng toolchain để build tool chọn đúng compiler/runtime khi có thể.

Ví dụ Gradle Groovy DSL:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(Test).configureEach {
    javaLauncher = javaToolchains.launcherFor {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Ví dụ trên dùng Java 21 làm minh họa; chọn phiên bản phù hợp với dự án. Toolchain giúp Gradle chọn JDK cho compile/test, nhưng CI vẫn cần có khả năng tải hoặc cung cấp toolchain đó theo chính sách mạng và cache. Trong log, ghi cả `java -version` và phiên bản toolchain thực tế.

Với Maven, có thể dùng `maven.compiler.release` và Maven Toolchains để chỉ định JDK. Đảm bảo IDE import đúng Maven project và không âm thầm dùng một JDK khác khi chạy test.

Không chỉ kiểm tra `JAVA_HOME`. IDE có thể dùng JDK riêng cho Gradle/Maven daemon, còn test process dùng toolchain khác. Khi điều tra, ghi phiên bản JVM của cả build process và test process nếu chúng khác nhau.

## 5. Khóa JUnit Platform, Jupiter và test engine

JUnit 5 gồm các thành phần có vai trò khác nhau:

- **JUnit Platform:** nền tảng khởi chạy và khám phá test.
- **JUnit Jupiter:** programming model và engine cho annotation như `@Test`, `@BeforeEach`, `@AfterEach`.
- **JUnit Vintage:** engine tương thích để chạy một số test JUnit 3/4 cũ trên Platform.

Nếu project dùng JUnit Jupiter nhưng thiếu engine hoặc launcher phù hợp trên test runtime, IDE và build tool có thể có khả năng chạy khác nhau. Nếu Vintage chỉ tồn tại trong IDE hoặc một module, test JUnit 4 có thể được tìm thấy ở nơi này nhưng không được chạy ở nơi khác.

Hãy khai báo dependency trong build file và quản lý phiên bản đồng bộ bằng JUnit BOM. Ví dụ Gradle:

```groovy
def junitVersion = providers.gradleProperty("junitVersion").get()

dependencies {
    testImplementation platform("org.junit:junit-bom:${junitVersion}")
    testImplementation "org.junit.jupiter:junit-jupiter"
    testRuntimeOnly "org.junit.platform:junit-platform-launcher"
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Giá trị `junitVersion` nên được khai báo tập trung trong `gradle.properties` hoặc version catalog theo cách dự án đang dùng. Nếu còn test JUnit 4, chỉ thêm Vintage engine khi có nhu cầu tương thích đã xác định; không thêm một engine khác phiên bản một cách ngẫu nhiên.

Với Maven, khai báo `junit-jupiter` trong test dependencies và cấu hình Surefire phiên bản hỗ trợ JUnit Platform theo chính sách dự án. Nếu dùng JUnit BOM, để BOM quản lý các artifact JUnit có liên quan thay vì gán phiên bản rời rạc cho từng module.

## 6. Cấu hình Maven và Gradle có thể tái lập

Ví dụ Maven tối giản:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
    <junit.version>5.x.y</junit.version>
    <surefire.version>3.x.y</surefire.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.junit</groupId>
            <artifactId>junit-bom</artifactId>
            <version>${junit.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${surefire.version}</version>
        </plugin>
    </plugins>
</build>
```

Các placeholder `5.x.y` và `3.x.y` phải được thay bằng phiên bản tương thích đã chọn và khóa trong dự án; chúng không phải chuỗi phiên bản để đưa nguyên trạng vào build. Với multi-module Maven, đặt dependency management và plugin management ở parent phù hợp để các module không tự chọn phiên bản khác nhau.

Với Gradle, dùng Wrapper và dependency locking hoặc version catalog. Không dùng dynamic version như `5.+` cho test framework trong CI vì lần resolve sau có thể nhận phiên bản khác mà không có thay đổi source control.

## 7. Chuẩn hóa test discovery và naming convention

IDE có thể chạy một method mà developer chọn trực tiếp, trong khi CLI chỉ tìm các class theo pattern của build tool. Điều đó giải thích vì sao test chạy riêng trong IDE nhưng không xuất hiện trong CI.

Với JUnit Jupiter, thống nhất:

- Test nằm trong source set chuẩn, thường là `src/test/java` hoặc `src/test/kotlin`.
- Tên class và package tuân theo quy ước discovery của build plugin.
- Annotation `@Test`, `@ParameterizedTest`, `@TestFactory` được dùng đúng engine.
- Test không bị loại bởi include/exclude pattern, tag expression hoặc profile.
- Test nested/dynamic được khám phá và báo cáo theo quy tắc đã hiểu.
- Các module có test đều được đưa vào lifecycle build tương ứng.

Tên class kiểu `OrderServiceTest` thường được nhận diện theo mặc định của các build plugin phổ biến, nhưng pattern thực tế phụ thuộc cấu hình plugin. Không giả định mọi file có annotation `@Test` đều tự động được CLI khám phá.

Kiểm tra discovery từ build tool trước khi so sánh kết quả:

```bash
# Gradle: xem danh sách task và chạy test với log chi tiết khi cần
./gradlew tasks --all
./gradlew test --info

# Maven: chạy test với output chi tiết hơn
./mvnw -DtrimStackTrace=false test
```

Các lệnh trên không thay thế report discovery chuyên biệt. Nếu cần biết chính xác test nào được tìm thấy, dùng report của runner/plugin hoặc JUnit Platform Launcher API trong tooling dự án. Lưu danh sách test ID để đối chiếu với lần chạy IDE và CI.

## 8. Quản lý JUnit lifecycle nhất quán

JUnit Jupiter có các callback lifecycle quan trọng:

| Annotation | Thời điểm chạy | Lưu ý |
|---|---|---|
| `@BeforeAll` | Một lần trước các test trong class/container | Mặc định phải là static method; có thể là instance method với `PER_CLASS` |
| `@BeforeEach` | Trước mỗi test method | Dùng để tạo trạng thái riêng cho test |
| `@Test` | Thân test | Không nên phụ thuộc thứ tự chạy nếu không có hợp đồng rõ |
| `@AfterEach` | Sau mỗi test method | Cleanup phải an toàn cả khi test fail |
| `@AfterAll` | Một lần sau các test trong class/container | Dọn tài nguyên dùng chung do class tạo |
| `BeforeTestExecutionCallback` / `AfterTestExecutionCallback` | Extension callback chạy ngay trước/sau thân test | Đây là interface của extension, không phải annotation đặt trên test method |

Mặc định, Jupiter tạo một test instance cho mỗi test method (`PER_METHOD`). Nếu bật `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, instance được dùng chung cho các method trong class; field mutable có thể giữ trạng thái giữa test. Khi chuyển từ IDE sang CLI, nếu lifecycle config khác nhau, lỗi state leakage có thể xuất hiện chỉ ở một môi trường.

Ví dụ:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OrderServiceTest {
    private OrderRepository repository;
    private OrderService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryOrderRepository();
        service = new OrderService(repository);
    }

    @AfterEach
    void tearDown() {
        repository.clear();
    }

    @Test
    void createsOrder() {
        // Arrange, act, assert
    }
}
```

Đây là ví dụ minh họa. Nếu repository là database thật, cleanup cần theo transaction hoặc namespace riêng, không gọi `clear()` trên tài nguyên dùng chung.

Không dựa vào thứ tự method trong source file. `@TestMethodOrder` chỉ nên dùng khi thứ tự là một phần có chủ đích của test scenario; tốt hơn là gom các bước phụ thuộc vào một test hoặc dùng state được tạo độc lập.

## 9. Chuẩn hóa `junit-platform.properties`

Các thuộc tính của JUnit Platform/Jupiter có thể được đặt trong `junit-platform.properties` trên test runtime classpath, thường ở `src/test/resources`. Nhờ vậy, IDE, Gradle/Maven và CI dùng cùng file nếu đều chạy cùng test runtime.

Ví dụ:

```properties
# src/test/resources/junit-platform.properties
junit.jupiter.testinstance.lifecycle.default = per_method
junit.jupiter.extensions.autodetection.enabled = false
junit.jupiter.execution.parallel.enabled = false
```

Các giá trị trên minh họa cách công bố lựa chọn lifecycle, extension autodetection và parallel execution. Nếu dự án cần extension autodetection hoặc chạy song song, bật có chủ đích và ghi rõ yêu cầu. Không để IDE có một thiết lập ngầm trong khi CI dùng file properties khác.

JUnit có thể nhận cấu hình từ system property và file properties; giá trị truyền qua command line hoặc build tool có thể ghi đè cấu hình mặc định. Vì vậy, khi điều tra cần ghi lại cả file cấu hình lẫn system properties thực tế của test process.

## 10. Giữ cấu hình extension và parameter resolver đồng nhất

JUnit extension có thể quản lý lifecycle, inject parameter, tạo test instance, xử lý exception hoặc thu thập report. Nếu extension được đăng ký khác nhau giữa môi trường, test có thể có hành vi khác nhau.

Các cách đăng ký thường gặp:

- `@ExtendWith(...)` trên class hoặc method.
- `@RegisterExtension` với instance được khai báo trong test class.
- Auto-detection theo cấu hình JUnit Platform.
- Extension được framework hoặc integration của IDE cung cấp.

Ưu tiên khai báo extension trong mã nguồn hoặc cấu hình version-controlled. Nếu dùng auto-detection, xác nhận service registration và dependency giống nhau trong mọi môi trường. Không dựa vào extension chỉ có trong IDE plugin.

Với parameter resolver, bảo đảm constructor/method parameter được cung cấp bởi extension có mặt trên test runtime. Nếu IDE inject một đối tượng do integration riêng nhưng CLI không có resolver tương ứng, test có thể chạy trong IDE và lỗi parameter resolution ở CI.

## 11. Chuẩn hóa tag, filter và test selection

IDE thường cho phép chạy class/method đang mở; CLI và CI có thể chạy theo tag, package, module hoặc pattern. Các cách chọn khác nhau có thể khiến nhóm so sánh nhầm hai tập test.

Ví dụ khai báo tag:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class CheckoutTest {
    @Test
    @Tag("smoke")
    void createsBasicOrder() {
    }

    @Test
    @Tag("integration")
    void persistsOrderAndPayment() {
    }
}
```

Gradle có thể cấu hình lựa chọn tag:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform {
        includeTags("smoke")
    }
}
```

Nếu muốn chạy cả smoke và integration, cấu hình include tags theo mục tiêu pipeline. Đừng để filter của task mặc định khác với run configuration của IDE mà không ghi rõ. Với Maven Surefire, tag filter có thể được cấu hình bằng thuộc tính/plugin options phù hợp phiên bản; kiểm tra đúng tài liệu plugin đang dùng thay vì giả định cú pháp giữa các phiên bản giống nhau.

Trong báo cáo, ghi test selection expression và số test được chọn. Khi một test “không chạy”, xác định nó không được khám phá, bị filter, skip trong runtime hay job không được trigger.

## 12. Chuẩn hóa working directory và test resources

Một nguyên nhân phổ biến khiến test chỉ thất bại trên CI là đọc file bằng đường dẫn tương đối. IDE có thể đặt working directory ở module root, CLI chạy từ repository root và CI chạy trong thư mục checkout khác.

Không nên:

```java
Path config = Paths.get("src/test/resources/test-config.json");
```

Đường dẫn này phụ thuộc working directory. Với resource được đóng gói trên classpath, dùng class loader:

```java
try (InputStream input = getClass()
        .getResourceAsStream("/test-config.json")) {
    if (input == null) {
        throw new IllegalStateException("Missing test-config.json");
    }
    // Đọc resource từ input stream
}
```

Nếu test cần file tạm, dùng JUnit `@TempDir` để có thư mục riêng và được quản lý vòng đời:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.Path;

class ExportServiceTest {
    @TempDir
    Path tempDir;

    @Test
    void writesExportFile() {
        Path output = tempDir.resolve("orders.csv");
        // Gọi service và xác minh output
    }
}
```

Không ghi file test vào một thư mục cố định dùng chung giữa các test hoặc worker. Nếu file phải tồn tại sau khi test kết thúc để debug, copy nó sang artifact directory bằng cơ chế riêng của build/CI.

## 13. Quản lý environment variable và system property

IDE, terminal và CI thường cung cấp cấu hình môi trường theo cách khác nhau. Nên phân biệt:

- **Environment variable:** cấu hình ở process environment, ví dụ `APP_BASE_URL`.
- **System property:** cấu hình JVM, truyền qua `-Dname=value`.
- **JUnit configuration parameter:** cấu hình JUnit Platform/Jupiter.
- **Application configuration:** cấu hình của ứng dụng đang được test.

Định nghĩa tên, kiểu dữ liệu, giá trị mặc định và nguồn cung cấp của từng biến. Với giá trị bắt buộc như endpoint test hoặc credential, fail fast nếu thiếu thay vì âm thầm dùng production endpoint hoặc giá trị mặc định không an toàn.

Ví dụ đọc system property:

```java
String baseUrl = System.getProperty("test.baseUrl");
if (baseUrl == null || baseUrl.isBlank()) {
    throw new IllegalStateException("Missing -Dtest.baseUrl");
}
```

Gradle có thể truyền system property cho test process:

```groovy
tasks.withType(Test).configureEach {
    systemProperty "test.baseUrl", System.getProperty("test.baseUrl", "http://localhost:8080")
}
```

Nếu dùng default cho local, bảo đảm CI cung cấp endpoint đúng và test không vô tình trỏ tới production. Không in secret hoặc token vào log. IDE run configuration cần cùng tên property và giá trị theo môi trường tương ứng.

Với Maven Surefire, khai báo rõ property cần chuyển sang test JVM để tránh phụ thuộc vào hành vi truyền user property của phiên bản plugin:

```xml
<configuration>
    <systemPropertyVariables>
        <test.baseUrl>${test.baseUrl}</test.baseUrl>
    </systemPropertyVariables>
</configuration>
```

Đặt cấu hình này trong phần `maven-surefire-plugin` của dự án. Giá trị `test.baseUrl` có thể được truyền từ command line bằng `-Dtest.baseUrl=...` hoặc cung cấp qua profile test đã kiểm soát. Build process và forked test JVM là hai process khác nhau; hãy xác minh property thực sự có mặt trong test process.

## 14. Chuẩn hóa timezone, locale và clock

Timezone, locale và thời gian hiện tại có thể làm test khác nhau giữa laptop và runner CI. Ví dụ test so sánh ngày theo timezone máy cá nhân nhưng CI chạy UTC; hoặc test phụ thuộc ngôn ngữ mặc định khiến thông báo khác nhau.

Khuyến nghị:

- Dùng `Instant` hoặc timestamp có timezone cho thời điểm tuyệt đối.
- Chuyển sang `ZoneId` nghiệp vụ một cách tường minh khi kiểm tra ngày theo khu vực.
- Dùng `Locale` cụ thể khi format/parse dữ liệu.
- Inject `Clock` vào logic phụ thuộc thời gian để test có thể cố định thời điểm.
- Tránh gọi `LocalDate.now()` hoặc `Instant.now()` trực tiếp ở nhiều nơi nếu test cần thời gian xác định.
- Ghi timezone/locale thực tế của test process trong manifest.

Ví dụ inject clock:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-11T00:00:00Z"),
    ZoneOffset.UTC
);
```

Nếu nghiệp vụ phụ thuộc giờ địa phương, tạo clock với `ZoneId` nghiệp vụ và test cả thời điểm chuyển ngày hoặc daylight saving nếu khu vực có áp dụng. Không thay timezone toàn hệ thống để làm một test đạt mà không ghi nhận.

## 15. Giữ semantics song song nhất quán

Parallel execution có thể làm test thất bại nếu dùng static mutable state, database row chung, port cố định, file chung hoặc singleton có trạng thái. IDE có thể chạy từng class tuần tự trong khi CI chạy nhiều class/worker song song; đó là khác biệt thực thi cần được xử lý.

JUnit Jupiter mặc định không bật parallel execution. Nếu bật, cấu hình phải nằm trong `junit-platform.properties` hoặc build configuration dùng chung, không chỉ bật trong IDE.

Ví dụ cấu hình parallel có chủ đích:

```properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = same_thread
junit.jupiter.execution.parallel.config.strategy = fixed
junit.jupiter.execution.parallel.config.fixed.parallelism = 4
```

Đây chỉ là một cấu hình mẫu. Kiểm tra semantics của phiên bản JUnit đang dùng và cân nhắc mức concurrency của build tool/CI; nhiều lớp song song có thể nhân tải với nhiều worker của Gradle hoặc nhiều job CI. Không đồng thời tăng mọi tầng concurrency mà không tính tổng tải.

Nếu một test buộc phải truy cập tài nguyên dùng chung, có thể dùng `@ResourceLock` để khai báo tài nguyên được bảo vệ trong JUnit Jupiter. Tuy nhiên, resource lock chỉ điều phối test trong phạm vi engine/process có áp dụng cơ chế đó; nó không tự khóa database hoặc tài nguyên bên ngoài giữa các CI job độc lập. Với tài nguyên ngoài, cần namespace, lock hoặc cô lập ở tầng service.

## 16. Kiểm soát thứ tự và trạng thái test

Test phải độc lập với thứ tự trừ khi đang kiểm thử một workflow có thứ tự được mô tả rõ. Những dấu hiệu cần sửa:

- Test chỉ đạt nếu một test khác chạy trước để tạo dữ liệu.
- `@BeforeAll` hoặc static field chứa mutable state được nhiều test dùng chung.
- `@TestInstance(PER_CLASS)` giữ field thay đổi giữa method nhưng không reset.
- Teardown xóa tài nguyên do test khác tạo.
- Extension hoặc singleton cache giữ state qua nhiều class.
- Test order được cấu hình khác nhau giữa IDE và build.

Nếu cần thứ tự, dùng `@TestMethodOrder` với lý do rõ và bảo đảm CI/IDE cùng dùng cấu hình đó. Tuy nhiên, thường tốt hơn khi mỗi test tự chuẩn bị trạng thái cần thiết và xác minh một hành vi độc lập.

Không dựa vào thứ tự chạy ngẫu nhiên hoặc tên method để điều khiển state. Nếu dùng random order để phát hiện order dependency, lưu seed để tái hiện lỗi.

## 17. Timeout, retry và hành vi khi test thất bại

Timeout có thể được cấu hình ở JUnit, build tool hoặc CI. Nếu các tầng đặt giá trị khác nhau, test có thể pass ở IDE nhưng bị kill ở CI. Cần phân biệt:

- Timeout của một test method.
- Timeout của forked test process.
- Timeout của Gradle/Maven task.
- Timeout của job/step CI.

Timeout ngoài cùng thường cần đủ lớn để bao trùm setup, test, teardown và upload artifact; timeout test-level nên phản ánh SLA của thao tác được kiểm tra. Đặt khoảng đệm hợp lý nhưng không tăng timeout để che deadlock hoặc chờ vô hạn.

Retry có thể hữu ích cho một số lỗi hạ tầng tạm thời, nhưng retry test assertion fail có thể che flaky behavior. Nếu có retry, giữ kết quả từng attempt và thể hiện trong báo cáo. Không để IDE chạy một lần còn CI tự retry nhiều lần mà người đọc không biết.

Khi test thất bại, vẫn phải xuất report, log và artifact. Teardown lỗi không nên âm thầm che exception gốc; cần ghi cả lỗi test lẫn lỗi cleanup.

## 18. Chuẩn hóa lệnh chạy cục bộ và trong CI

Chọn một lệnh chuẩn làm điểm tham chiếu. Ví dụ Gradle:

```bash
# Chạy toàn bộ test theo build configuration
./gradlew clean test

# Chạy một task/module cụ thể
./gradlew :orders:test

# Chạy với system property đã chuẩn hóa
./gradlew test -Dtest.baseUrl=http://localhost:8080
```

Ví dụ Maven:

```bash
# Chạy test qua Maven Wrapper
./mvnw clean test

# Chạy một module trong multi-module project
./mvnw -pl orders -am test

# Truyền system property cho test
./mvnw test -Dtest.baseUrl=http://localhost:8080
```

Tên module và endpoint chỉ là ví dụ. Trên Windows, dùng `gradlew.bat` hoặc `mvnw.cmd`; trên Unix-like dùng script tương ứng. Lệnh chuẩn phải được ghi trong README hoặc tài liệu phát triển của repository.

Khi tái hiện lỗi CI, lấy command line, commit, JDK, environment và test selection từ log CI rồi chạy cùng điều kiện cục bộ. Không chỉ nhấn nút Run trên một method trong IDE rồi kết luận lỗi đã biến mất.

## 19. Cấu hình IDE để phản ánh build dự án

IDE thường có thể chạy test bằng runner riêng hoặc delegate cho Gradle/Maven. Với dự án dùng build tool, ưu tiên đồng bộ project từ wrapper và dùng build tool runner khi cần so sánh chính xác với CI.

Kiểm tra trong IDE:

- Project SDK và language level khớp toolchain.
- Gradle JVM hoặc Maven JDK đúng phiên bản.
- Dự án được import từ đúng build file và wrapper.
- Test runner được chọn phù hợp; khi cần, delegate build/run actions cho Gradle/Maven.
- Run configuration không có VM option, environment variable, working directory hoặc test filter riêng không được ghi nhận.
- Module classpath và test resources đồng nhất với build.
- Plugin JUnit của IDE không phải nguồn duy nhất cung cấp engine hoặc extension.

IDE runner riêng vẫn hữu ích để chạy nhanh một method hoặc debug. Khi kết quả khác với CLI, chạy lại bằng build tool từ IDE hoặc terminal để xác định sai khác đến từ runner hay test code. Lưu cấu hình Run/Debug dùng chung trong repository chỉ khi nó không chứa secret hoặc đường dẫn cá nhân.

## 20. Thiết lập CI để tái hiện cùng semantics

CI cần dùng cùng wrapper, toolchain, test configuration và dependency lock như local. Một pipeline tham khảo:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4

  - name: Set up JDK
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: '21'

  - name: Run JUnit tests
    run: ./gradlew --no-daemon clean test

  - name: Upload test reports
    if: always()
    uses: actions/upload-artifact@v4
    with:
      name: junit-test-reports
      path: '**/build/test-results/test/**'
```

Đây là ví dụ theo cú pháp GitHub Actions; phiên bản action, JDK và đường dẫn artifact cần khớp chính sách repository. Trên hệ thống CI khác, giữ nguyên nguyên tắc: checkout đúng commit, cài đúng JDK, dùng wrapper, chạy task chuẩn và upload report ngay cả khi test fail.

Nếu dùng service container như database, ghi version/image digest, health check, port mapping và readiness. Không để CI tự khởi tạo dữ liệu hoặc feature flag khác local mà không đưa vào manifest. Secret phải lấy từ secret store và không xuất ra log.

## 21. Báo cáo và manifest để so sánh IDE, CLI và CI

Khi có sai khác, lập bảng đối chiếu tối thiểu:

| Thuộc tính | IDE | CLI | CI |
|---|---|---|---|
| Commit SHA | | | |
| JDK build/test | | | |
| Gradle/Maven wrapper | | | |
| JUnit Platform/Jupiter/engine | | | |
| Test command/runner | | | |
| Working directory | | | |
| Active profiles/tags/filters | | | |
| System properties/environment | | | |
| Timezone/locale | | | |
| Parallelism/worker count | | | |
| Discovered/selected/executed | | | |
| Pass/fail/skip/aborted | | | |
| Report/artifact location | | | |

Manifest có thể lưu ở dạng JSON hoặc text và gắn với run ID. Không lưu secret hoặc giá trị nhạy cảm; chỉ ghi tên biến, nguồn cấp và trạng thái đã cấu hình nếu cần.

Kết quả cần phân biệt:

- Test không được khám phá.
- Test được khám phá nhưng bị filter/deselected.
- Test bị skip/aborted trong runtime.
- Test thất bại ở setup, thân test hoặc teardown.
- Test pass sau retry.
- Test không được chạy vì task/job bị bỏ qua hoặc hủy.

Chỉ so sánh pass rate khi mẫu số và tập test tương đương. Nếu IDE chạy một method còn CI chạy toàn suite, hai tỷ lệ không thể so sánh trực tiếp.

## 22. Quy trình điều tra khi IDE, CLI và CI khác kết quả

Điều tra theo thứ tự để nhanh chóng khoanh vùng:

1. Xác nhận cùng commit và test ID.
2. So sánh JDK của build process và test process.
3. Xác nhận build wrapper, dependency resolution và JUnit engine.
4. So sánh discovery/selection, tag, filter và source set.
5. Kiểm tra working directory, classpath và test resources.
6. So sánh system properties, environment, profiles, timezone và locale.
7. Kiểm tra lifecycle config, extension và test instance lifecycle.
8. So sánh parallelism, fork count, worker và shared resources.
9. So sánh service phụ trợ, dataset, database snapshot và feature flags.
10. Chạy lại bằng đúng lệnh CI trên cùng commit và lưu artifact.

Chỉ thay đổi một yếu tố mỗi lần. Nếu đồng thời đổi JDK, dependency, timezone và worker count, kết quả mới không cho biết yếu tố nào đã giải quyết vấn đề.

## 23. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Kiểm tra đầu tiên |
|---|---|---|
| IDE thấy test, CLI không thấy | Naming pattern, source set hoặc engine khác | Test task, test classpath, JUnit engine và discovery report |
| IDE pass, CLI fail | Runner khác, working directory, JDK hoặc JVM args | Chạy từ IDE qua Gradle/Maven; so sánh manifest |
| CLI pass, CI fail | JDK/image, environment, service readiness hoặc secret | CI log, JDK/toolchain, service health và biến môi trường |
| `@BeforeAll` hoạt động khác | Test instance lifecycle hoặc method signature/config | `@TestInstance`, Jupiter version và lifecycle properties |
| Parameter injection fail | Extension/resolver thiếu hoặc không được nạp | Extension registration và test runtime dependency |
| Test chỉ fail khi chạy suite | Shared mutable state, order dependency hoặc parallelism | Chạy riêng, random order và parallel với log resource |
| Test không tìm thấy ở một module | Multi-module build hoặc task không được gọi | Wrapper command, module inclusion và CI matrix |
| Resource file không tồn tại | Working directory khác hoặc file không ở classpath | Dùng classpath resource và kiểm tra artifact |
| Ngày/giờ khác nhau | Timezone, locale hoặc clock hệ thống | Manifest timezone/locale và inject `Clock` |
| Báo cáo CI thiếu test | Reporter, merge hoặc artifact upload lỗi | Raw JUnit XML, task output và upload condition |
| Test đạt sau retry | Flaky behavior hoặc dependency tạm thời | Giữ từng attempt và phân loại nguyên nhân |

## 24. Checklist giữ hành vi nhất quán

### Toolchain và dependency

- [ ] Dự án dùng Gradle/Maven Wrapper đã commit.
- [ ] JDK build và test được khai báo, ghi nhận rõ.
- [ ] JUnit Platform, Jupiter và engine được quản lý phiên bản tập trung.
- [ ] Dependency được khóa hoặc resolve theo cấu hình có thể tái lập.
- [ ] IDE import đúng build project và dùng toolchain phù hợp.

### Discovery và lifecycle

- [ ] Test naming, source set, tag/filter và engine giống nhau.
- [ ] `junit-platform.properties` nằm trong test runtime classpath.
- [ ] `@TestInstance` lifecycle và extension được khai báo rõ.
- [ ] Không có phụ thuộc thứ tự hoặc mutable state ngoài chủ đích.
- [ ] Parallel execution và resource lock được cấu hình có kiểm soát.

### Môi trường và thực thi

- [ ] Working directory và resource loading không phụ thuộc máy cá nhân.
- [ ] Environment variable và system property có hợp đồng rõ.
- [ ] Timezone, locale và clock được kiểm soát.
- [ ] Timeout, retry và worker count được ghi nhận.
- [ ] Database/service/data fixture tương đương theo môi trường.

### CI và bằng chứng

- [ ] CI dùng wrapper và command chuẩn của dự án.
- [ ] Report được xuất và upload kể cả khi test fail.
- [ ] Manifest ghi commit, JDK, dependency, config và test selection.
- [ ] Kết quả phân biệt discovered, selected, executed, skipped và failed.
- [ ] Có thể tái hiện lỗi CI bằng cùng command và điều kiện trên máy phát triển.

## Kết luận

Giữ hành vi JUnit nhất quán giữa IDE, dòng lệnh và CI cần một cấu hình dự án dùng chung, toolchain và dependency có phiên bản rõ ràng, discovery/filter thống nhất, lifecycle và extension được khai báo tường minh, cùng môi trường test có thể tái lập. Khi gặp sai khác, hãy so sánh manifest và test ID trước khi sửa test, sau đó kiểm tra lần lượt JDK, engine, working directory, properties, timezone, parallelism và service phụ trợ. Build wrapper, lệnh chạy chuẩn, báo cáo đầy đủ và bằng chứng gắn với commit giúp nhóm biến lỗi “chỉ xảy ra trên máy này” thành vấn đề có thể tái hiện, phân tích và xử lý.
