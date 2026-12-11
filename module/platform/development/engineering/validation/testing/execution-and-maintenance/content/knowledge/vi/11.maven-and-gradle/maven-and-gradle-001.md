# Phân biệt biên dịch mã test, phát hiện test và thực thi test

Trong Maven và Gradle, một lệnh kiểm thử thường thực hiện nhiều công việc nối tiếp nhau. Mã test được biên dịch, các class phù hợp được tìm thấy, framework nhận diện test method, rồi test mới được thực thi. Ba giai đoạn này liên quan nhưng không đồng nghĩa. Một test có thể biên dịch thành công nhưng không được phát hiện; test được phát hiện nhưng chưa chạy; hoặc đã chạy nhưng thất bại trong setup, assertion hay teardown.

**Biên dịch (compilation)** xác nhận mã nguồn test có thể được chuyển thành bytecode với các dependency cần thiết. **Phát hiện (discovery)** xác định những test nào thuộc phạm vi chạy dựa trên class đã biên dịch, quy tắc của build tool, framework, engine và bộ lọc. **Thực thi (execution)** chạy lifecycle, test body và assertion, rồi ghi nhận kết quả. Phân biệt đúng ba giai đoạn giúp nhóm chẩn đoán lỗi CI/CD chính xác và tránh kết luận “test đã chạy” chỉ vì lệnh build kết thúc thành công.

## 1. Ba giai đoạn trong một lần chạy test

| Giai đoạn | Câu hỏi chính | Công việc điển hình | Bằng chứng cần xem |
|---|---|---|---|
| Biên dịch test | Mã test có hợp lệ và có đủ API để biên dịch không? | Biên dịch source test, xử lý test resources, giải quyết dependency compile. | Compiler output, task `compileTestJava`, Maven phase `test-compile`, thư mục class output. |
| Phát hiện test | Những test nào được chọn để chạy? | Quét class đã biên dịch, áp dụng naming convention, selector, engine và filter. | Danh sách test được phát hiện, discovery log, test count, report. |
| Thực thi test | Các test được chọn đã cho kết quả gì? | Khởi tạo fixture, chạy setup, test method, assertion, teardown và thu sự kiện. | Pass/fail/skip/abort, exception, log, report và test result. |

Luồng tổng quát:

```mermaid
flowchart TD
    A[Test source và test resources] --> B[Biên dịch mã test]
    B --> C{Compile thành công?}
    C -->|Không| X[Build dừng ở lỗi biên dịch]
    C -->|Có| D[Build tool tìm test class]
    D --> E[Framework / TestEngine discovery]
    E --> F{Có test được chọn?}
    F -->|Không| Y[Kiểm tra naming, selector, filter và engine]
    F -->|Có| G[Thực thi lifecycle và test body]
    G --> H[Thu kết quả và bằng chứng]
```

Mỗi giai đoạn có thể thất bại độc lập. Nếu compiler báo lỗi, test chưa tới discovery. Nếu discovery trả về không có test, không có assertion nào được chạy. Nếu test đã được thực thi, cần xem result và exception để xác định lỗi ở setup, test body hay teardown.

## 2. Biên dịch mã test làm gì?

Biên dịch mã test chuyển các file source như Java thành bytecode và kiểm tra cú pháp, kiểu dữ liệu, import cùng các tham chiếu cần thiết trên compile classpath. Với dự án Java dùng Maven hoặc Gradle, mã test thường nằm trong `src/test/java`, còn tài nguyên test như JSON, YAML, file mẫu nằm trong `src/test/resources`.

Trong giai đoạn này, compiler có thể phát hiện:

- Sai cú pháp Java, thiếu dấu ngoặc hoặc khai báo không hợp lệ.
- Import không tồn tại hoặc thiếu test API trên compile classpath.
- Gọi method, constructor hoặc field không tồn tại/không truy cập được.
- Không tương thích kiểu dữ liệu hoặc chữ ký method.
- Phiên bản Java source/target hoặc toolchain không phù hợp.
- Annotation processor hoặc generated source cần thiết không được cấu hình.

Ví dụ test dùng Jupiter:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    @Test
    void appliesDiscountToEligibleOrder() {
        int actual = PriceCalculator.totalAfterDiscount(100_000, 10);

        assertEquals(90_000, actual);
    }
}
```

Để biên dịch đoạn mã, compile classpath phải có Jupiter API và production class `PriceCalculator`. Compiler xác nhận tên annotation, import và lời gọi method hợp lệ. Nó không thực thi `appliesDiscountToEligibleOrder()`, không tính assertion và không chứng minh Jupiter Engine sẽ tìm thấy method đó khi chạy.

**Biên dịch thành công chỉ chứng minh mã nguồn có thể được biên dịch trong cấu hình hiện tại.** Nó không chứng minh test đã được phát hiện hoặc thực thi. Một dự án có thể biên dịch test thành công dù runtime thiếu engine, test bị filter loại hoặc test class không khớp quy tắc discovery.

## 3. Phát hiện test gồm những lớp nào?

Phát hiện test thường có ít nhất hai lớp phối hợp:

1. **Build tool chọn test class:** Maven Surefire/Failsafe hoặc Gradle Test tìm các class trong test output theo source set, naming convention, include/exclude pattern, task configuration và tham số chạy.
2. **Test framework/engine chọn test bên trong class:** JUnit Platform chuyển discovery request tới các engine. Jupiter Engine nhận diện test theo Jupiter API; Vintage Engine nhận diện test JUnit 3/4 nếu có mặt và được cấu hình.

Do đó, một file có annotation `@Test` chưa chắc sẽ được chạy. Class phải được biên dịch vào đúng test output, được build tool chọn, engine tương ứng phải có trên runtime classpath, và selectors/filters không được loại test đó.

Ví dụ các nguyên nhân test không được phát hiện:

- Class nằm sai source root nên không được biên dịch vào test output.
- Tên class không khớp pattern mặc định hoặc pattern đã cấu hình.
- Test method dùng annotation từ framework khác với engine hiện có.
- Thiếu Jupiter Engine hoặc Vintage Engine trên test runtime classpath.
- Gradle chưa bật `useJUnitPlatform()` dù test viết bằng Jupiter.
- Maven Surefire đang dùng provider hoặc phiên bản plugin không hỗ trợ cấu hình test mong muốn.
- Tag, engine filter, class name filter hoặc `--tests` loại test khỏi phạm vi.
- Test bị đánh dấu disabled/ignored hoặc điều kiện discovery không được đáp ứng.

Khi điều tra, cần xem cả danh sách class mà build tool chọn và danh sách test method mà engine khám phá. Chỉ kiểm tra một trong hai lớp có thể bỏ sót nguyên nhân.

## 4. Thực thi test bắt đầu từ đâu?

Sau discovery, build tool hoặc launcher chuyển các test đã chọn sang runtime tương ứng. Với JUnit Jupiter, engine thực hiện lifecycle và gọi test method theo quy tắc của Jupiter.

Một test thường đi qua các hoạt động như:

1. Khởi tạo engine/container và test class khi cần.
2. Chạy callback trước test như `@BeforeAll`, `@BeforeEach` hoặc extension callback.
3. Chạy test method.
4. Đánh giá assertion và xử lý exception.
5. Chạy callback sau test như `@AfterEach`, `@AfterAll` và extension teardown.
6. Gửi trạng thái về launcher/build tool để tạo report.

Thực thi có thể kết thúc bằng `Passed`, `Failed`, `Skipped` hoặc trạng thái tương ứng của framework. Lỗi không nhất thiết nằm trong test body: `@BeforeAll` có thể thất bại trước khi bất kỳ method nào chạy; teardown có thể thất bại sau khi assertion đã pass; extension có thể abort test theo điều kiện.

Một test được phát hiện nhưng bị skip vẫn thuộc phạm vi discovery. Một test bắt đầu chạy rồi bị abort cũng khác với trường hợp không được phát hiện. Khi đọc report, cần phân biệt các trạng thái này và dùng định nghĩa của framework/build tool đang triển khai.

## 5. Các thư mục và task Java thường gặp

Với Java plugin mặc định, Maven và Gradle có cấu trúc source/test output tương tự về mục đích, dù cách quản lý lifecycle khác nhau.

| Nội dung | Maven mặc định | Gradle Java plugin mặc định |
|---|---|---|
| Production source | `src/main/java` | `src/main/java` |
| Production resources | `src/main/resources` | `src/main/resources` |
| Test source | `src/test/java` | `src/test/java` |
| Test resources | `src/test/resources` | `src/test/resources` |
| Production class output | `target/classes` | `build/classes/java/main` |
| Test class output | `target/test-classes` | `build/classes/java/test` |
| Compile test | Maven phase `test-compile` | Task `compileTestJava` |
| Xử lý test resources | Maven resource processing trong lifecycle | Task `processTestResources` |
| Thực thi unit test | Surefire trong phase `test` | Task `test` |

Các đường dẫn trên là mặc định; source set, output directory hoặc plugin có thể thay đổi chúng. Khi test không được tìm thấy, hãy kiểm tra đúng output của dự án thay vì mặc định rằng mọi class đều nằm ở đường dẫn tiêu chuẩn.

## 6. Maven: lifecycle từ test-compile đến test

Maven tổ chức build theo các lifecycle và phase. Trong default lifecycle, một số phase quan trọng cho kiểm thử là:

| Phase | Công việc liên quan tới test |
|---|---|
| `validate` | Kiểm tra cấu trúc và thông tin dự án trước khi build. |
| `compile` | Biên dịch production source vào `target/classes`. |
| `test-compile` | Biên dịch test source vào `target/test-classes`. |
| `test` | Chạy unit test qua Maven Surefire khi plugin được cấu hình/bind. |
| `package` | Đóng gói artefact sau các phase trước. |
| `verify` | Chạy các bước xác minh bổ sung; có thể bao gồm kiểm thử tích hợp qua Failsafe. |

Khi chạy `mvn test`, Maven thực hiện các phase trước `test` theo thứ tự, gồm biên dịch production code, xử lý resources và biên dịch test code. Sau đó Surefire chạy các test class được chọn. Nếu `test-compile` lỗi, Surefire chưa được gọi.

Lệnh `mvn test-compile` dừng ở giai đoạn biên dịch test; nó hữu ích khi muốn xác minh source và dependency compile mà chưa chạy test. Lệnh này không chứng minh test discovery hay execution thành công.

### Surefire và Failsafe

- **Maven Surefire** thường chạy unit test trong phase `test`.
- **Maven Failsafe** thường chạy integration test bằng goal `integration-test`, sau đó kiểm tra kết quả bằng goal `verify`.

Failsafe tách việc thực thi integration test khỏi thời điểm đánh giá kết quả cuối để các phase như `post-integration-test` có cơ hội chạy teardown trước khi build bị đánh dấu thất bại. Vì vậy, với cấu hình Failsafe thông thường, nên chạy `mvn verify` để hoàn tất cả execution lẫn bước xác minh kết quả. Chạy riêng `mvn integration-test` có thể chưa thực hiện goal `verify`.

Ví dụ cấu hình tối giản:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>${surefire.version}</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>${failsafe.version}</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

Đoạn cấu hình minh họa cách bind Failsafe goals; cần khai báo version property và cấu hình naming/include pattern, environment, system properties cùng setup/teardown phù hợp với dự án. Surefire và Failsafe có quy tắc chọn class mặc định khác nhau; thường gặp `Test*`, `*Test`, `*Tests`, `*TestCase` cho Surefire và `IT*`, `*IT`, `*ITCase` cho Failsafe. Có thể tùy chỉnh các pattern này.

Lệnh thường dùng:

```bash
# Chỉ biên dịch test source và xử lý các phase trước đó
mvn test-compile

# Biên dịch và chạy unit test qua Surefire
mvn test

# Chạy lifecycle tới verify, gồm Surefire và Failsafe nếu đã bind
mvn verify
```

Nếu `mvn test` thành công nhưng báo cáo không có test, kiểm tra Surefire đã được gọi chưa, test class có khớp pattern, provider có phù hợp và engine có trong test runtime classpath không.

## 7. Maven: compile, provider discovery và test execution

Trong Maven, `test-compile` là phase của lifecycle, còn Surefire/Failsafe là plugin thực thi test. Plugin xác định provider phù hợp dựa trên dependency, cấu hình và phiên bản. Với JUnit Platform, provider tương ứng làm việc với Platform để khám phá test qua engine.

Với JUnit Jupiter, dependency thường được khai báo ở scope `test`:

```xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>${junit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Dependency tổng hợp `junit-jupiter` cung cấp các thành phần Jupiter thường cần cho test source và runtime. Với cấu hình dependency tách rời, phải bảo đảm API có trên compile classpath và engine có trên test runtime classpath. Surefire cần phiên bản tương thích với JUnit Platform; không nên chỉ nâng dependency JUnit mà bỏ qua plugin provider.

Để kiểm tra dependency thực tế, có thể dùng:

```bash
mvn dependency:tree -Dscope=test
```

Lệnh này giúp xác minh API, engine và provider-related dependencies trong cây dependency. Nếu dependency có mặt ở compile scope nhưng không có ở runtime, test có thể biên dịch được mà không được engine phù hợp thực thi.

## 8. Gradle: task graph từ compileTestJava đến test

Gradle Java plugin tổ chức các công việc bằng task graph. Với cấu hình mặc định, các task quan trọng gồm:

| Task | Vai trò |
|---|---|
| `compileJava` | Biên dịch production source. |
| `processResources` | Sao chép/xử lý production resources. |
| `classes` | Gom các task cần để tạo production classes. |
| `compileTestJava` | Biên dịch test source. |
| `processTestResources` | Sao chép/xử lý test resources. |
| `testClasses` | Chuẩn bị output của test source set. |
| `test` | Chạy test của source set mặc định. |
| `check` | Chạy các kiểm tra verification, thường phụ thuộc task `test`. |
| `build` | Gom assemble và check theo cấu hình plugin. |

Task graph mặc định có thể biểu diễn như sau:

```mermaid
flowchart TD
    A[compileJava] --> C[classes]
    B[processResources] --> C
    C --> D[compileTestJava]
    E[processTestResources] --> F[testClasses]
    D --> F
    F --> G[test]
    G --> H[check]
    H --> I[build]
```

Task phụ thuộc thực tế có thể khác theo plugin, source set và custom task. Có thể dùng `./gradlew test --dry-run` hoặc `./gradlew tasks`/`tasks --all` để xem task graph và task khả dụng.

`./gradlew compileTestJava` chỉ biên dịch test source; nó không chạy test. `./gradlew test` phụ thuộc vào `testClasses`, sau đó khởi chạy test runtime và thực thi những test được chọn. `./gradlew check` thường bao gồm `test` cùng các verification task khác đã được gắn vào lifecycle.

## 9. Gradle: khai báo framework và chọn test runtime

Gradle phân biệt dependency dùng để biên dịch test với dependency cần khi thực thi. Với Jupiter, có thể cấu hình như sau bằng Kotlin DSL:

```kotlin
dependencies {
    testImplementation(platform("org.junit:junit-bom:$junitVersion"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

`testImplementation` đưa API và các thư viện test cần thiết vào compile classpath. `testRuntimeOnly` bổ sung thành phần chỉ cần khi chạy. `useJUnitPlatform()` cấu hình Gradle `Test` task dùng JUnit Platform; nó không tự thêm Jupiter Engine nếu dependency chưa khai báo.

Nếu dependency được tách riêng, API phải có trong compile classpath và Jupiter Engine phải có trong runtime classpath. Có thể khai báo engine riêng bằng `testRuntimeOnly("org.junit.jupiter:junit-jupiter-engine")` khi dự án không dùng dependency tổng hợp. Với test JUnit 4 chạy qua Platform, cần JUnit 4 API và Vintage Engine tương thích.

Các phiên bản Gradle có thể khác nhau về cách cung cấp hoặc yêu cầu Launcher dependency. Hãy đối chiếu phiên bản Gradle đang dùng và dependency report; giữ các artifact Platform/Jupiter/Vintage tương thích bằng BOM hoặc version catalog.

## 10. Gradle: chọn và lọc test khi thực thi

Gradle `Test` task chọn test class và method theo cấu hình của task, test framework, include/exclude pattern và command-line filter. Ví dụ:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("smoke")
        excludeTags("manual")
    }
    filter {
        includeTestsMatching("com.example.orders.*")
    }
}
```

Đoạn cấu hình này minh họa tag filter của JUnit Platform và class/method filter của Gradle. Không cần lặp lại bộ lọc nếu task hoặc CI đã truyền lựa chọn tương đương. Một test có thể bị loại ở lớp Gradle trước khi engine xử lý hoặc bị loại ở lớp Platform theo tag/engine filter.

Chạy một class cụ thể:

```bash
./gradlew test --tests "com.example.orders.PriceCalculatorTest"
```

Chạy một method theo pattern được Gradle hỗ trợ:

```bash
./gradlew test --tests "com.example.orders.PriceCalculatorTest.appliesDiscountToEligibleOrder"
```

Nếu task không khớp test nào, hành vi báo lỗi hay hoàn tất với zero tests phụ thuộc phiên bản Gradle và cấu hình `Test` task. Khi chạy trong CI, cần xác minh test count và report; không chỉ dựa vào exit code.

## 11. Test source set và integration test trong Gradle

Java plugin mặc định cung cấp source set `main` và `test`. Nếu muốn tách integration test khỏi unit test, nhóm thường tạo source set và task riêng, hoặc dùng plugin convention của dự án.

Một cấu hình khái niệm bằng Kotlin DSL:

```kotlin
val integrationTest by sourceSets.creating {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[integrationTest.implementationConfigurationName]
    .extendsFrom(configurations.testImplementation.get())
configurations[integrationTest.runtimeOnlyConfigurationName]
    .extendsFrom(configurations.testRuntimeOnly.get())

val integrationTestTask = tasks.register<Test>("integrationTest") {
    description = "Runs integration tests."
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}

tasks.check {
    dependsOn(integrationTestTask)
}
```

Đây là khung cấu hình minh họa; dự án cần kiểm tra lại tên configuration, dependency kế thừa, task lifecycle và cách chia sẻ test fixtures theo phiên bản Gradle. `shouldRunAfter` chỉ đặt thứ tự khi cả hai task cùng được chọn; nó không tự tạo dependency. `check.dependsOn(integrationTestTask)` mới đưa integration task vào verification lifecycle.

Với integration test, test runtime còn có thể cần database driver, Testcontainers, mock server hoặc dependency khác. Việc biên dịch integration test thành công không chứng minh dependency ngoài đã sẵn sàng; đó là precondition của execution và cần được quản lý riêng.

## 12. So sánh Maven và Gradle

| Khía cạnh | Maven | Gradle |
|---|---|---|
| Mô hình điều phối | Lifecycle và phase | Task graph và task dependency |
| Biên dịch test | Phase `test-compile` | Task `compileTestJava` |
| Chuẩn bị test classes | Compiler/resource goals trong lifecycle | `testClasses` phụ thuộc compile và process resources |
| Chạy unit test mặc định | Surefire trong phase `test` | Task `test` |
| Chạy integration test | Failsafe `integration-test` và `verify` goals | Thường là source set/task riêng hoặc plugin convention |
| Chọn test | Provider, naming pattern, includes/excludes, system properties | Test task, test framework, `--tests`, include/exclude và engine/tag filter |
| Cấu hình framework | Dependency scope `test`, Surefire/Failsafe provider | `testImplementation`, `testRuntimeOnly`, `useJUnitPlatform()` |
| Kết quả | Surefire/Failsafe reports và Maven build status | Gradle test reports, XML result và task outcome |

Hai build tool có cách mô hình hóa khác nhau nhưng cùng cần giải quyết ba câu hỏi: mã test có biên dịch được không, test nào được chọn và test đã cho kết quả gì. Không nên đồng nhất Maven phase với Gradle task một cách máy móc; hãy đối chiếu theo công việc mà mỗi bước thực hiện.

## 13. Đọc report để biết test đã thực sự chạy chưa

Một lệnh build thành công có thể chỉ có nghĩa các task hoàn tất. Để xác nhận test đã chạy, xem report và test count.

Với Maven, Surefire và Failsafe thường tạo báo cáo XML/text trong:

```text
target/surefire-reports/
target/failsafe-reports/
```

Với Gradle, report mặc định thường nằm trong:

```text
build/reports/tests/test/
build/test-results/test/
```

Đường dẫn có thể thay đổi theo cấu hình task/plugin. Báo cáo nên cho biết số test được phát hiện, số test thực thi, pass, fail, skipped/aborted và lỗi ở container nếu có.

Phân biệt các tình huống:

- **Không có report hoặc task chưa chạy:** có thể build dừng trước test task, task bị bỏ qua hoặc cấu hình không kích hoạt test.
- **Report có zero tests:** kiểm tra class scan, naming pattern, selector, tag/engine filter và runtime engine.
- **Có test nhưng tất cả skipped/aborted:** test được phát hiện, nhưng điều kiện hoặc annotation khiến chúng không thực thi bình thường.
- **Có test failed:** xem failure message, exception, stack trace, setup và teardown.
- **Có test pass:** xác nhận test count phù hợp với phạm vi mong đợi; một vài test pass không chứng minh toàn bộ suite đã được chọn.

Trong CI, lưu report như artifact và liên kết với build ID, commit, task/goal, JDK, dependency lock và môi trường. Khi report thiếu hoặc test count thấp bất thường, pipeline nên cảnh báo hoặc fail theo chính sách của nhóm.

## 14. Chẩn đoán theo giai đoạn

Phân loại lỗi theo nơi xảy ra giúp rút ngắn thời gian điều tra:

| Triệu chứng | Giai đoạn có khả năng | Kiểm tra đầu tiên |
|---|---|---|
| `package org.junit.jupiter.api does not exist` | Biên dịch | Jupiter API có trên test compile classpath không? |
| `cannot find symbol` trong test | Biên dịch | Production class, test helper hoặc generated source có được cấu hình đúng không? |
| `compileTestJava`/`test-compile` thất bại | Biên dịch | Compiler output, JDK/toolchain, source compatibility và dependency. |
| Test class đã compile nhưng không có test trong report | Phát hiện | Source root/output, naming convention, selector/filter và engine runtime. |
| `No tests found` hoặc zero tests | Phát hiện | Surefire/Failsafe provider, Gradle test filter, tag và engine. |
| JUnit 4 test bị bỏ qua khi chạy Platform | Phát hiện | Có JUnit 4 API và Vintage Engine không? |
| Test bắt đầu rồi lỗi ở `@BeforeEach` | Thực thi | Fixture, precondition, environment và setup exception. |
| Assertion thất bại | Thực thi | Expected/actual, dữ liệu, build và bằng chứng. |
| `@AfterEach`/teardown thất bại | Thực thi/cleanup | Tài nguyên, cleanup callback và exception gốc. |
| IDE có test nhưng CI không có | Có thể ở cả ba giai đoạn | So sánh JDK, source set, dependency runtime, plugin, task và filter. |

Một quy trình chẩn đoán thực tế:

1. Xác nhận task/phase thực sự được gọi.
2. Kiểm tra test source có nằm trong source set và đã tạo class file chưa.
3. Xem compile classpath và runtime classpath, đặc biệt là API và engine.
4. Kiểm tra build tool scan pattern, selectors, tag filter và engine filter.
5. Đọc test report để biết số test discovered, executed, skipped và failed.
6. Chỉ sau khi xác nhận test đã chạy mới điều tra assertion, fixture hoặc lỗi nghiệp vụ.

## 15. Ví dụ xuyên suốt: test biên dịch được nhưng không chạy trên CI

Giả sử developer thêm `PriceCalculatorTest` dùng Jupiter. IDE chạy được, nhưng pipeline Gradle báo task `test` thành công với zero tests.

1. **Kiểm tra biên dịch:** `compileTestJava` hoàn tất và class file tồn tại trong `build/classes/java/test`. Như vậy, source test đã được biên dịch.
2. **Kiểm tra dependency:** `junit-jupiter-api` có trên compile classpath nhưng `junit-jupiter-engine` thiếu ở runtime. IDE có thể đang bổ sung runner dependency riêng.
3. **Kiểm tra cấu hình task:** Gradle `Test` task cần dùng `useJUnitPlatform()` để chạy test Jupiter qua Platform.
4. **Sửa dependency/runtime:** khai báo dependency tổng hợp `junit-jupiter` hoặc bổ sung engine phù hợp trong runtime, đồng thời bật JUnit Platform.
5. **Chạy lại discovery:** test xuất hiện trong report và được engine chọn.
6. **Xác nhận execution:** report cho thấy method đã chạy; nếu assertion fail, lúc đó mới điều tra expected/actual.

Ví dụ này cho thấy compile pass và test task pass không đủ để khẳng định test đã được thực thi. Cần xem discovery count và execution report để xác nhận.

## 16. Ghi nhận metadata để tái lập test run

Khi điều tra khác biệt giữa local và CI, lưu metadata đủ để dựng lại cùng điều kiện:

- Build tool và phiên bản Maven/Gradle.
- JDK/toolchain và OS/architecture của runner.
- Goal/phase hoặc task graph đã chạy.
- Test source set và output directory.
- Test framework API, engine, provider và phiên bản dependency.
- Selector, include/exclude pattern, tag/engine filter và tham số command line.
- Build ID, commit SHA và cấu hình môi trường.
- Test count, execution result và đường dẫn report.

Không ghi credential, token hoặc secret vào report. Với Maven, có thể lưu dependency tree; với Gradle, lưu dependency insight hoặc runtime classpath đã được làm sạch. Khi so sánh hai run, tập trung vào khác biệt cấu hình thay vì chỉ so sánh exit code.

## 17. Những nhầm lẫn thường gặp

- **Cho rằng compile pass nghĩa là test pass:** compiler chỉ biên dịch source, không chạy assertion.
- **Cho rằng task test pass nghĩa là có test đã chạy:** task có thể hoàn tất với zero tests hoặc test bị lọc hết tùy cấu hình.
- **Nhầm discovery với execution:** test xuất hiện trong report discovery không có nghĩa test body đã chạy.
- **Chỉ khai báo API mà quên engine:** test compile được nhưng runtime không có engine để thực thi.
- **Bỏ qua naming convention:** class không khớp pattern của Surefire/Failsafe có thể không được chọn.
- **Dùng `mvn integration-test` rồi kết luận integration suite hoàn tất:** với Failsafe, cần chạy tới `verify` để kiểm tra kết quả cuối theo lifecycle thông thường.
- **Nhầm Gradle `compileTestJava` với `test`:** task đầu chỉ biên dịch; task sau mới thực thi test đã chọn.
- **Không xem report:** chỉ nhìn dòng `BUILD SUCCESS` hoặc `BUILD SUCCESSFUL` có thể bỏ qua zero tests hoặc test bị skip.
- **So sánh IDE và CI mà không so runtime:** IDE có thể dùng JDK, engine hoặc filter khác build tool.
- **Đổ lỗi cho assertion khi test chưa chạy:** lỗi discovery hoặc setup cần được xử lý trước.

## 18. Checklist vận hành Maven và Gradle

**Biên dịch**

- [ ] Test source nằm trong source set/source root đúng.
- [ ] Test resources được xử lý và xuất hiện trong output cần thiết.
- [ ] Test API, production class và helper có trên compile classpath.
- [ ] JDK/toolchain và compiler options đúng với dự án.
- [ ] Task/phase compile test hoàn tất và tạo class output.

**Phát hiện**

- [ ] Surefire/Failsafe provider hoặc Gradle Test framework được cấu hình phù hợp.
- [ ] TestEngine tương ứng có trên runtime classpath.
- [ ] Class naming pattern, source set, selector và include/exclude đúng.
- [ ] Tag filter và engine filter không loại test ngoài ý muốn.
- [ ] Test count/discovery report khớp với phạm vi dự kiến.

**Thực thi và báo cáo**

- [ ] Test runtime dùng đúng JDK, dependency và môi trường.
- [ ] Setup, test body và teardown được phân biệt khi điều tra.
- [ ] Pass/fail/skip/abort được ghi theo quy ước.
- [ ] Report XML/HTML và log được lưu làm artifact của run.
- [ ] Build ID, commit, task/goal, filter và dependency version có thể truy vết.
- [ ] Pipeline phát hiện trường hợp zero tests hoặc số lượng test thấp bất thường.

Khi tách rõ biên dịch, phát hiện và thực thi, nhóm có thể xác định chính xác test dừng ở bước nào. Maven thể hiện luồng này qua lifecycle phase và plugin Surefire/Failsafe; Gradle thể hiện qua task graph và test runtime của task `Test`. Kiểm tra compile output, engine/provider, selector/filter và report test count giúp bảo đảm CI thực sự chạy đúng phạm vi kiểm thử đã dự kiến.
