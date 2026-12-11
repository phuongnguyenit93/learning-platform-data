# Nâng cấp JDK, framework, driver và thư viện hỗ trợ test

Hệ thống kiểm thử phụ thuộc vào nhiều lớp phần mềm: JDK và runtime, build tool, test framework, browser, driver, thư viện assertion/mock, database driver, container và dịch vụ giả lập. Khi một thành phần được nâng cấp, những thành phần khác có thể thay đổi hành vi theo. Một bản JDK mới có thể làm lộ lỗi tương thích bytecode hoặc reflection; framework mới có thể thay đổi cách discovery và lifecycle; browser driver mới có thể làm khác thời điểm render hoặc locator; thư viện hỗ trợ test có thể thay đổi API, dependency bắc cầu hoặc mặc định bảo mật.

Nâng cấp nền tảng kiểm thử là một thay đổi có quản lý đối với môi trường thực thi và bộ công cụ. Mục tiêu là giữ khả năng biên dịch, chạy test, tái lập kết quả và truy vết lỗi trong suốt quá trình chuyển đổi. Cần xác định rõ phiên bản trước/sau, ma trận tương thích, bằng chứng hồi quy, tác động đến CI/CD và cách quay lại nếu thay đổi gây rủi ro.

## 1. Phạm vi các thành phần cần quản lý

Một test pipeline thường có các lớp sau:

| Thành phần | Ví dụ | Rủi ro khi nâng cấp |
|---|---|---|
| JDK/runtime | JDK vendor, phiên bản Java, JVM flags | Thay đổi compiler, API, module access, TLS, GC hoặc runtime behavior |
| Build tool | Maven, Gradle, wrapper và plugin | Thay đổi dependency resolution, task graph, compiler/test worker hoặc cache |
| Test framework | JUnit, TestNG, Mockito integration, runner | Thay đổi discovery, lifecycle, extension, assertion hoặc parallel execution |
| Browser | Chrome, Firefox, Edge, Safari | Thay đổi DOM, CSS, rendering, security policy và timing |
| Browser driver | ChromeDriver, GeckoDriver, EdgeDriver, Selenium | Thay đổi giao thức, capabilities, session setup và compatibility |
| Thư viện test | Mockito, AssertJ, Hamcrest, WireMock, REST Assured | Thay API, strictness, matcher, serialization hoặc default behavior |
| Hạ tầng kiểm thử | Testcontainers, database driver, embedded server | Thay image, startup, network, transaction hoặc resource lifecycle |
| CI/runtime image | Container image, OS package, runner | Thay certificate, font, timezone, browser, library hệ thống hoặc resource limit |

Không xem một thành phần là độc lập chỉ vì nó có version riêng. Ví dụ, nâng JDK có thể buộc nâng Maven/Gradle plugin; nâng Selenium có thể ảnh hưởng cách quản lý driver; nâng browser có thể yêu cầu driver tương thích; nâng JUnit có thể cần thay cấu hình Surefire hoặc Gradle test engine.

## 2. Phân biệt các phiên bản Java thường bị nhầm lẫn

Trong dự án Java, “phiên bản Java” có thể chỉ nhiều thứ khác nhau:

- **JDK dùng để build:** compiler và công cụ tạo bytecode.
- **JDK dùng để chạy test:** JVM khởi chạy test worker và framework.
- **Mức API/bytecode mục tiêu:** phiên bản Java thấp nhất mà artifact được phép sử dụng.
- **JDK dùng khi chạy ứng dụng:** runtime production hoặc môi trường triển khai.
- **JDK của IDE và CI:** có thể khác nhau nếu không cấu hình toolchain rõ ràng.

Ví dụ, build bằng JDK 21 nhưng dùng `--release 17` có thể tạo artifact hướng tới Java 17, miễn là source và dependency tương thích. Tuy nhiên, test có thể vẫn chạy trên JDK 21 nếu CI cấu hình runtime như vậy. Điều này có nghĩa compile compatibility và runtime compatibility cần được kiểm tra riêng.

Ghi rõ cả JDK vendor/build, `java -version`, compiler release và runtime của test worker. Không chỉ ghi “Java 21” trong báo cáo vì các bản phân phối, patch level và JVM flags có thể khác nhau.

## 3. Lập danh mục và baseline trước khi nâng cấp

Trước khi sửa dependency, tạo baseline từ cấu hình hiện tại. Đây là cơ sở để phân biệt lỗi đã tồn tại với lỗi mới do nâng cấp.

Thu thập tối thiểu:

- JDK vendor, version, build, JVM flags và timezone.
- Maven/Gradle version, wrapper, plugin compiler và plugin chạy test.
- JUnit/TestNG version, test engine, Mockito và thư viện assertion.
- Selenium/client version, browser version, driver version và capabilities.
- Database engine/driver, Testcontainers, WireMock và service image.
- OS/container image digest, CPU/RAM quota, font, certificate và locale.
- Dependency tree, lockfile hoặc cơ chế pin version.
- Danh sách test, số test được discovery, pass/fail/skip/error, retry và duration.
- Artifact đại diện: report, log, trace, screenshot và build manifest.

Chạy baseline nhiều lần nếu suite có flaky test. Lưu p50/p95 duration, tỷ lệ pass attempt đầu, số retry, lỗi theo browser/OS và thời gian từng stage. Một lần chạy xanh không đủ để kết luận nền tảng hiện tại ổn định.

### Bảng inventory mẫu

| Nhóm | Phiên bản hiện tại | Phiên bản dự kiến | Owner | Kiểm tra chính |
|---|---|---|---|---|
| JDK | 17.x | 21.x | Build/platform | Compile, runtime, module access |
| Gradle wrapper | 8.x | Theo ma trận hỗ trợ JDK | Build/platform | Plugin, dependency resolution, test worker |
| JUnit | 5.x | Phiên bản đích đã chọn | Test platform | Discovery, lifecycle, extension |
| Selenium | 4.x | Phiên bản đích đã chọn | UI automation | Session, capabilities, waits |
| Browser | Chrome stable đã pin | Phiên bản đích đã pin | CI/browser | Rendering, download, security |
| Mockito | 5.x | Phiên bản đích đã chọn | Test owners | Inline mock, strictness, extension |

Các version trong bảng chỉ là ví dụ về cách ghi inventory, không phải khuyến nghị version hiện hành. Phiên bản đích phải được chọn theo ma trận hỗ trợ chính thức của từng công cụ và yêu cầu của dự án.

## 4. Xây dựng ma trận tương thích

Trước khi nâng cấp, xác định tổ hợp nào được hỗ trợ. Một ma trận đơn giản có thể bao gồm:

| Trục | Giá trị cần xét |
|---|---|
| JDK | JDK thấp nhất được hỗ trợ, JDK mục tiêu, JDK mới hơn nếu cần |
| Build tool | Maven/Gradle wrapper và plugin tương ứng |
| Framework | Test framework, engine, extension và assertion library |
| Browser/driver | Browser channel/version và driver/client version |
| OS/image | Linux/Windows/macOS hoặc container image được CI dùng |
| Execution mode | Tuần tự, parallel worker, shard và headless/headful |
| Dependency | Database, queue, mock server và service container |

Không nhất thiết chạy mọi tổ hợp trong mọi pull request. Chọn ma trận nhỏ cho gate thường ngày, ma trận đầy đủ cho nightly hoặc release. Nhưng mỗi tổ hợp được công bố là được hỗ trợ phải có ít nhất một đường kiểm tra tự động phù hợp.

Xác minh tương thích theo tài liệu chính thức của nhà cung cấp, release notes và compatibility matrix. Nếu framework chỉ hỗ trợ JDK mới từ một phiên bản nhất định, không nâng JDK riêng rồi hy vọng test vẫn chạy. Tương tự, không nâng browser mà để driver cũ không rõ trạng thái tương thích.

## 5. Lập kế hoạch nâng cấp theo từng lớp

Một trình tự thực tế:

1. Chốt mục tiêu: bảo mật, hỗ trợ nền tảng, API mới, hiệu năng hoặc bỏ dependency hết hỗ trợ.
2. Kiểm tra compatibility matrix và release notes của các thành phần liên quan.
3. Tạo nhánh nâng cấp và lưu baseline trước thay đổi.
4. Nâng build tool/wrapper và plugin cần thiết để hỗ trợ JDK mục tiêu.
5. Cấu hình JDK toolchain và compiler release rõ ràng.
6. Nâng test framework/engine và sửa cấu hình discovery/lifecycle.
7. Nâng thư viện mock, assertion, HTTP, database và container theo từng nhóm nhỏ.
8. Nâng Selenium/browser/driver theo một tổ hợp tương thích.
9. Chạy test từ unit đến integration, UI và CI matrix.
10. So sánh kết quả, thời gian, flaky rate và artifact với baseline.
11. Triển khai thử trên một nhánh hoặc pipeline canary trước khi áp dụng rộng.
12. Lưu quyết định, thay đổi version, known issue và kế hoạch rollback.

Không phải lúc nào cũng cần nâng theo đúng thứ tự trên. Nếu framework mới yêu cầu JDK cao hơn, cần nâng JDK và build tool trước hoặc trong cùng một thay đổi có kiểm soát. Nguyên tắc là giữ phạm vi mỗi bước đủ nhỏ để xác định nguyên nhân khi có lỗi.

## 6. Nâng JDK và cấu hình toolchain

### 6.1. Dùng toolchain để tránh phụ thuộc JDK trên máy

Build tool nên chọn JDK một cách tường minh. Với Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

tasks.test {
    useJUnitPlatform()
}
```

Ví dụ này dùng JDK 21 làm toolchain nhưng compile với API/bytecode mục tiêu Java 17. Chỉ chọn cấu hình như vậy nếu đó là mục tiêu hỗ trợ thực tế. Nếu dự án yêu cầu Java 21, đặt `release` tương ứng. Kiểm tra riêng JDK mà test task sử dụng nếu có nhiều toolchain hoặc custom test task.

Với Maven, có thể đặt compiler release và quản lý plugin version rõ ràng:

```xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

`maven.compiler.release` kiểm soát mức ngôn ngữ, bytecode và API chuẩn Java được phép dùng khi compile. JDK thực thi Maven/test vẫn cần được chọn trong toolchain hoặc cấu hình CI. Đừng nhầm compiler release với runtime version.

### 6.2. Kiểm tra các thay đổi runtime

Khi nâng JDK, tập trung vào:

- API bị loại bỏ, deprecated hoặc thay đổi hành vi.
- Reflection và truy cập package/module bị giới hạn.
- TLS, certificate store, cipher suite và kết nối tới service test.
- Charset, encoding, locale và timezone mặc định.
- Garbage collection, memory footprint, startup và thread scheduling.
- JVM flags đã bị loại bỏ hoặc đổi tên.
- Annotation processor, bytecode enhancement và thư viện dùng reflection.
- Native library, agent, profiler và coverage tool.

Lỗi `InaccessibleObjectException`, `IllegalAccessError`, `UnsupportedClassVersionError` hoặc lỗi TLS có thể xuất hiện sau nâng cấp. Phân loại chúng theo module, dependency hoặc runtime trước khi thêm JVM flag mở quyền truy cập. Không dùng hàng loạt `--add-opens` như giải pháp lâu dài nếu thư viện có phiên bản tương thích mới hơn.

### 6.3. Kiểm tra build và test worker

Chạy ít nhất:

- Compile production source và test source.
- Test discovery để xác nhận số test và engine không bị thay đổi bất ngờ.
- Một test unit đại diện trên runtime mới.
- Integration test dùng database/container và TLS.
- Test có reflection, annotation processor, agent hoặc native dependency.
- Kiểm tra memory/timeout và parallel worker.

Nếu compile pass nhưng test worker chạy bằng JDK cũ hoặc mới ngoài dự kiến, kết quả không đại diện cho cấu hình mục tiêu. Ghi `java.home`, `java.version` trong test log hoặc metadata CI để xác minh runtime thật.

## 7. Nâng test framework và test engine

Test framework kiểm soát discovery, lifecycle, assertion, extension, parallel execution và cách báo cáo kết quả. Nâng framework có thể làm test không được tìm thấy dù mã nguồn vẫn compile.

Các bước kiểm tra:

- Xác định framework chính và engine đang chạy test.
- Kiểm tra tương thích giữa API, engine, extension và build plugin.
- Xác minh annotation và lifecycle hook vẫn được nhận diện.
- Kiểm tra parameterized test, dynamic test, nested test và test factory.
- Kiểm tra exception assertion, timeout assertion và assumption.
- Xác minh test tag/filter, include/exclude pattern và shard selection.
- Kiểm tra parallel execution và isolation của shared state.
- So sánh tổng số test được discovery với baseline.

### Ví dụ chuyển JUnit 4 sang JUnit Jupiter

JUnit 4 và JUnit Jupiter dùng annotation và extension model khác nhau. Một test đơn giản có thể chuyển như sau:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    private PriceCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new PriceCalculator();
    }

    @Test
    void appliesDiscount() {
        assertEquals(900, calculator.discountedPrice(1000, 10));
    }
}
```

Khi chuyển suite lớn, cần xem xét `@Before`/`@After` sang `@BeforeEach`/`@AfterEach`, `@BeforeClass`/`@AfterClass` sang `@BeforeAll`/`@AfterAll`, `@RunWith` sang extension phù hợp và rule sang extension hoặc API Jupiter. Kiểm tra semantics của static lifecycle method và test instance lifecycle; không chỉ thay tên annotation hàng loạt.

Nếu cần chạy JUnit 4 và Jupiter cùng lúc trong giai đoạn chuyển đổi, cấu hình Vintage engine có thể hữu ích nếu phiên bản tương thích. Đặt kế hoạch loại bỏ engine cũ khi migration hoàn tất để tránh giữ dependency không cần thiết.

## 8. Kiểm tra Mockito và thư viện assertion

Nâng Mockito hoặc thư viện assertion có thể ảnh hưởng cách tạo mock, mock final/static, strictness, matcher, exception và overload resolution.

Kiểm tra:

- Cách khởi tạo Mockito extension hoặc session.
- Strict stubbing và unused stubbing có làm lộ setup thừa không.
- Mock final class/method hoặc static method có cần inline mock maker không.
- Matcher có trộn raw value và matcher sai quy tắc không.
- Default answer và deep stubbing có thay đổi không.
- `clear`, `reset`, `restore` có đúng mục đích và phạm vi không.
- Assertion library có thay đổi so sánh collection, exception hoặc null semantics không.

Không tắt strictness toàn cục chỉ để làm test cũ pass. Xem từng stubbing không còn dùng, matcher không chính xác hoặc mock setup không phản ánh kịch bản. Nếu test phải mock static/final ở nhiều nơi, cân nhắc thiết kế lại ranh giới hoặc inject collaborator thay vì phụ thuộc mạnh vào cơ chế mock đặc biệt.

## 9. Nâng Selenium, browser và driver

UI automation có nhiều phiên bản cần phối hợp: Selenium client, browser binary, driver và Grid/node image. Nâng riêng một thành phần có thể làm session không tạo được hoặc thay đổi cách browser tương tác.

### 9.1. Quản lý cặp browser/driver

Ghi chính xác:

- Selenium client/binding version.
- Browser product, channel và version.
- Driver version nếu quản lý thủ công.
- Grid/server version và browser node image.
- OS/architecture và headless/headful mode.
- Capabilities, arguments, download path và proxy.

Selenium Manager ở các phiên bản Selenium hiện đại có thể hỗ trợ phát hiện/tải driver phù hợp. Nếu dùng cơ chế này, cần xác minh cache, quyền mạng, proxy và khả năng truy cập binary trong CI. Nếu pin driver thủ công, bảo đảm version phù hợp với browser và lưu binary/image digest. Tránh tải “latest” không kiểm soát trong mỗi lần chạy vì cùng một commit có thể nhận driver khác nhau ở hai ngày khác nhau.

### 9.2. Thay đổi hành vi UI cần kiểm tra

- Session creation, capabilities và browser options.
- Locator strategy, shadow DOM và accessibility tree.
- Navigation, page load strategy và network idle assumptions.
- Explicit wait, stale element và element interactability.
- Download/upload, file chooser và permission.
- Headless rendering, viewport, font và screenshot.
- Certificate, proxy, authentication và cross-origin policy.
- Grid session queue, node capacity và browser cleanup.

Một browser mới có thể thay đổi tốc độ render hoặc cách xử lý animation. Test dùng sleep cố định thường lộ flaky sau upgrade. Chuyển sang chờ điều kiện rõ ràng và lưu browser log/trace để xác định khác biệt.

### 9.3. Ví dụ explicit wait với Selenium

```java
WebDriverWait wait = new WebDriverWait(driver, Duration.ofSeconds(10));

WebElement saveButton = wait.until(
    ExpectedConditions.elementToBeClickable(By.id("save-profile"))
);
saveButton.click();

WebElement status = wait.until(
    ExpectedConditions.visibilityOfElementLocated(By.id("save-status"))
);
assertEquals("Đã lưu", status.getText());
```

Ví dụ dùng explicit wait để đợi điều kiện tương tác và trạng thái cuối. Nó ổn định hơn `Thread.sleep`, nhưng timeout vẫn cần được đo và đặt theo latency thực tế. Luôn đóng driver/context trong teardown ngay cả khi assertion fail.

## 10. Nâng các thư viện hỗ trợ test

Thư viện phụ trợ thường có dependency bắc cầu và có thể thay đổi API hoặc mặc định.

| Nhóm | Ví dụ | Điểm cần kiểm tra |
|---|---|---|
| HTTP mock/server | WireMock, MockWebServer, REST Assured | Port allocation, request matching, JSON mapping, TLS |
| Database | JDBC driver, embedded DB, migration tool | SQL dialect, transaction, pool, timezone, collation |
| Container | Testcontainers, Docker client | Image compatibility, startup wait, network, cleanup |
| Serialization | Jackson, JSON-B, XML library | Naming, null, date/time, enum và unknown fields |
| Assertion | AssertJ, Hamcrest | Matcher, collection order, exception và numeric comparison |
| Coverage/agent | JaCoCo, bytecode agent | Bytecode version, instrumentation và test worker |
| Logging | SLF4J, Logback, bridge | Binding conflict, log capture và test output |

Khi nâng thư viện, kiểm tra dependency tree để tìm version bắc cầu bị thay đổi. Một bản nâng cấp trực tiếp có thể kéo theo phiên bản logging, JSON parser hoặc HTTP client khác. Nếu có xung đột, giải quyết bằng dependency management rõ ràng thay vì thêm exclude ngẫu nhiên.

## 11. Quản lý dependency và tránh version trôi

Dependency không được pin rõ có thể làm hai lần build từ cùng commit nhận graph khác nhau. Điều này khiến lỗi khó tái lập và làm CI thay đổi theo thời gian.

Thực hành nên dùng:

- Maven `dependencyManagement` hoặc BOM để quản lý version thống nhất.
- Gradle version catalog và dependency constraints.
- Gradle dependency locking cho các configuration cần tái lập.
- Wrapper được commit trong repository và version được review.
- Container image tag/digest được pin phù hợp với chính sách cập nhật.
- Dependency verification/checksum khi quy trình yêu cầu.
- Báo cáo dependency tree và SBOM khi cần truy vết chuỗi cung ứng.

Ví dụ Gradle bật dependency locking:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Sau đó tạo/cập nhật lock state bằng lệnh phù hợp với phiên bản Gradle và quy trình dự án, ví dụ chạy task cần thiết với `--write-locks`. Commit các lockfile được sinh ra. Gradle dependency locking không tự thay thế việc quản lý version catalog; hai cơ chế bổ sung nhau.

Với Maven, có thể dùng BOM, `dependencyManagement`, Maven Wrapper và Enforcer rules để kiểm soát version/convergence. Maven không có lockfile tích hợp giống Gradle dependency locking theo cùng mô hình; cần dùng quy trình quản lý version và repository policy thích hợp.

## 12. Kiểm tra dependency bắc cầu và xung đột

Trước và sau nâng cấp, xuất dependency tree. Tìm:

- Một thư viện xuất hiện ở nhiều version.
- Framework module không đồng bộ cùng release train.
- Engine/provider bị thiếu hoặc trùng.
- Logging binding xung đột.
- Bytecode agent hoặc annotation processor không hỗ trợ JDK mới.
- Dependency kéo theo CVE hoặc license không phù hợp.
- Thư viện test cũ còn được kéo vào qua plugin.

Với Gradle, `dependencies` và `dependencyInsight` giúp tìm nguồn version. Với Maven, `dependency:tree` cho biết đường dẫn dependency. Ghi lại lý do khi override hoặc exclude một dependency bắc cầu để lần nâng cấp sau không vô tình gỡ bỏ một ràng buộc quan trọng.

Không chỉ nâng dependency trực tiếp rồi bỏ qua transitive graph. Một test có thể compile với API mới nhưng runtime lại nạp một version khác từ plugin hoặc test engine, gây `NoSuchMethodError`, `ClassNotFoundException` hoặc `LinkageError`.

## 13. Quy trình kiểm chứng sau nâng cấp

Chạy từ phạm vi nhỏ đến rộng và lưu số test được discovery ở mỗi bước.

1. **Resolve dependencies:** xác minh repository, checksum, lockfile và dependency tree.
2. **Compile:** compile source và test source với JDK mục tiêu.
3. **Discovery:** xác nhận đúng số lượng test, engine, tag và test filter.
4. **Unit:** chạy unit suite, kiểm tra assertion và mock behavior.
5. **Integration:** chạy database, HTTP mock server, container và transaction tests.
6. **UI:** chạy browser/driver matrix, explicit waits, download, screenshot và Grid.
7. **Parallel:** chạy số worker thực tế, kiểm tra shared state và cleanup.
8. **Full CI:** chạy pipeline trên runner/image được hỗ trợ.
9. **Repeatability:** chạy lại một số lần để phát hiện flaky mới.
10. **Performance:** so sánh duration, memory, startup và resource usage với baseline.

Nếu một tầng fail, phân loại trước khi tiếp tục. Ví dụ, compile error khác với test discovery bằng 0; lỗi tạo browser session khác với assertion sai; timeout do service quá tải khác với timeout do wait API thay đổi.

## 14. Ma trận kiểm thử sau nâng cấp

Một ma trận có thể được chọn theo phạm vi hỗ trợ:

| Job | JDK | Framework/driver | Phạm vi | Mục tiêu |
|---|---|---|---|---|
| Unit baseline | JDK thấp nhất được hỗ trợ | Framework mục tiêu | Unit suite | Compile/runtime compatibility |
| Unit target | JDK mục tiêu | Framework mục tiêu | Unit suite đầy đủ | Regression logic và discovery |
| Integration | JDK mục tiêu | DB/container/client mục tiêu | Integration suite | Wiring, transaction, serialization |
| UI Chromium | JDK mục tiêu | Selenium + Chrome/driver đã pin | Smoke và UI regression | Session, locator, wait, rendering |
| UI Firefox/WebKit nếu hỗ trợ | JDK mục tiêu | Driver/browser tương ứng | Browser matrix | Khác biệt engine và platform |
| Parallel CI | JDK mục tiêu | Cấu hình production CI | Test suite theo shard | Race, isolation và capacity |
| Compatibility canary | JDK/browser mới hơn | Phiên bản thử nghiệm | Bộ test đại diện | Phát hiện sớm thay đổi tương lai |

Không phải mọi dự án đều dùng mọi browser hoặc JDK. Ma trận phải phản ánh các nền tảng cam kết hỗ trợ, không tự mở rộng phạm vi. Canary có thể chạy non-blocking ban đầu, nhưng lỗi phát hiện được cần được phân loại và theo dõi.

## 15. Phân loại lỗi phát sinh trong quá trình nâng cấp

| Dấu hiệu | Nhóm lỗi có thể gặp | Hướng điều tra |
|---|---|---|
| Compile báo API không tồn tại | Source/API incompatibility | Release notes, compile release và dependency version |
| `UnsupportedClassVersionError` | Bytecode/runtime không tương thích | JDK thực tế của process và class version |
| `NoSuchMethodError`/`LinkageError` | Dependency graph xung đột | Dependency tree, plugin classpath và classloader |
| Không tìm thấy test | Engine/discovery/filter thay đổi | Test engine, annotation, naming pattern và plugin |
| Lifecycle hook chạy sai | Framework migration | Annotation, extension, instance lifecycle và ordering |
| Mock không hoạt động | Mock maker/agent/strictness thay đổi | Mockito version, inline mock maker và extension setup |
| Không tạo browser session | Browser/driver/capabilities mismatch | Browser version, driver version, Grid node và logs |
| UI flaky tăng | Timing/rendering/locator thay đổi | Trace, explicit wait, browser version và runner load |
| TLS/HTTP fail | Certificate, TLS policy hoặc HTTP client | Trust store, proxy, cipher, endpoint và dependency |
| Test chậm hoặc OOM | Runtime, worker hoặc resource change | Heap, GC, CPU/RAM quota, parallelism và profiler |

Không gộp mọi lỗi sau nâng cấp thành “framework mới bị lỗi”. Xác định tầng đầu tiên có sai khác, so sánh version graph và tái hiện trong một job tối thiểu.

## 16. Nâng cấp có kiểm soát bằng canary và rollout

Với thay đổi ảnh hưởng rộng, có thể áp dụng theo giai đoạn:

- **Canary branch:** chạy một nhánh thử nghiệm trên CI mới, chưa thay pipeline mặc định.
- **Non-blocking matrix:** chạy JDK/browser/framework mới song song để thu thập lỗi.
- **Pilot module:** chọn một module hoặc nhóm test đại diện để chuyển trước.
- **Blocking gate:** khi đã đạt tiêu chí, chuyển một phần gate sang cấu hình mới.
- **Full rollout:** chuyển các job còn lại, cập nhật tài liệu và bỏ cấu hình cũ theo kế hoạch.

Canary cần có owner và thời hạn. Không duy trì hai bộ cấu hình vô thời hạn vì làm tăng chi phí bảo trì và có thể khiến kết quả giữa hai pipeline khác nhau mà không ai chịu trách nhiệm.

Nếu thay đổi có rủi ro cao, giữ khả năng chạy lại pipeline cũ bằng wrapper, image hoặc branch/tag đã lưu. Không xóa ngay image cũ hoặc lockfile trước khi xác nhận cấu hình mới ổn định.

## 17. Quản lý CI/CD và cache sau khi nâng cấp

Nâng JDK hoặc framework thường kéo theo thay đổi CI image, cache key và artifact. Kiểm tra:

- Runner image có đúng JDK vendor/version và browser binary không.
- Maven/Gradle wrapper được dùng thay vì version cài sẵn ngoài dự kiến.
- Cache key bao gồm JDK, OS, lockfile và các thành phần ảnh hưởng dependency.
- Cache cũ không chứa bytecode hoặc dependency được tạo bởi runtime khác.
- Test worker nhận đúng JVM flags và environment variables.
- Browser/driver được pin hoặc Selenium Manager hoạt động trong network policy.
- Artifact/report được tạo đúng format mà dashboard và quality gate đọc được.
- Matrix job có concurrency phù hợp, tránh quá tải database và Grid.

Khi nâng cấp, cân nhắc xóa hoặc đổi namespace cache có mục tiêu. Không xóa toàn bộ cache toàn tổ chức nếu chỉ một dự án bị ảnh hưởng. Ghi cache hit/miss và thời gian restore để kiểm tra tác động đến pipeline.

## 18. Bảo mật và cập nhật dependency

Nâng cấp có thể nhằm xử lý CVE hoặc loại bỏ thư viện hết hỗ trợ. Trong trường hợp này, cần cân bằng tính khẩn cấp với khả năng tương thích.

- Xác định dependency trực tiếp hay bắc cầu đang chứa lỗ hổng.
- Kiểm tra advisory, phiên bản đã vá và phạm vi ảnh hưởng.
- Ưu tiên bản vá nhỏ nếu phù hợp; vẫn kiểm tra release notes và regression.
- Kiểm tra checksum, nguồn repository và provenance nếu pipeline hỗ trợ.
- Cập nhật SBOM hoặc dependency inventory.
- Không hạ phiên bản có lỗ hổng để khôi phục pipeline mà không có đánh giá và quyết định rủi ro rõ ràng.
- Nếu cần workaround tạm thời, ghi owner, thời hạn và kế hoạch nâng lại.

Không phải mọi cảnh báo dependency đều có mức rủi ro như nhau. Đánh giá khả năng khai thác, phạm vi runtime, dependency path và việc thư viện có được dùng trong môi trường triển khai hay chỉ trong test. Dù là test-only dependency, nó vẫn có thể ảnh hưởng CI runner và chuỗi cung ứng phần mềm.

## 19. Kế hoạch rollback

Trước khi rollout, xác định điều kiện cần rollback. Ví dụ:

- Test discovery giảm bất thường hoặc một engine không chạy.
- Tỷ lệ failure/flaky tăng vượt ngưỡng đã thống nhất.
- Browser session không ổn định hoặc Grid không đáp ứng.
- Thời gian pipeline, memory hoặc resource usage vượt budget.
- Build không tái lập hoặc dependency graph không được kiểm soát.
- Có lỗi bảo mật hoặc incompatibility ảnh hưởng phạm vi hỗ trợ.

Rollback có thể gồm:

1. Revert dependency/plugin version hoặc lockfile về commit đã biết tốt.
2. Chuyển lại CI image/JDK/browser/driver đã lưu.
3. Khôi phục cấu hình runner, JVM flags và cache namespace.
4. Chạy smoke test trên cấu hình cũ để xác nhận pipeline hoạt động.
5. Giữ log và artifact của lần nâng cấp lỗi để điều tra, không xóa bằng chứng.
6. Mở ticket follow-up và ghi lý do rollback cùng điều kiện thử lại.

Nếu thay đổi đã làm biến đổi dữ liệu test hoặc schema, rollback dependency không tự khôi phục dữ liệu. Cần migration ngược hoặc môi trường sạch theo kế hoạch riêng. Với thay đổi chỉ ở test framework, rủi ro dữ liệu thường thấp hơn nhưng vẫn cần xác minh plugin và report format.

## 20. Ghi nhận quyết định và truy vết

Mỗi lần nâng cấp nên có một hồ sơ ngắn để người khác hiểu lý do và kết quả:

- Thành phần và version cũ/mới.
- Lý do nâng cấp và nguồn compatibility/release note đã xem.
- Thay đổi cấu hình, plugin, lockfile và CI image.
- Các test/job đã chạy, môi trường và commit.
- Số test discovery, pass/fail/skip/error và retry.
- Duration p50/p95, resource usage và flaky rate trước/sau.
- Lỗi đã gặp, workaround, known issue và giới hạn.
- Người review, owner rollout và quyết định go/no-go.
- Kết quả canary, rollout và rollback nếu có.

Liên kết hồ sơ với PR/commit, build, CI run và artifact. Nếu một test bắt đầu flaky sau khi nâng browser, cần biết chính xác browser/driver version và build chứa thay đổi. Metadata đầy đủ giúp phân biệt regression sản phẩm với thay đổi toolchain.

## 21. Ví dụ kế hoạch nâng JDK và Selenium

Giả sử nhóm cần chuyển test automation từ JDK 17 sang JDK 21, đồng thời cập nhật Selenium và browser image.

| Bước | Thay đổi | Bằng chứng cần có |
|---|---|---|
| 1 | Ghi baseline JDK 17, Selenium, browser/driver và CI image | Version manifest, test report, duration và flaky rate |
| 2 | Kiểm tra compatibility của build plugin và Selenium | Compatibility matrix, release notes, dependency tree |
| 3 | Cập nhật build wrapper/plugin và cấu hình JDK toolchain | Compile production/test source thành công |
| 4 | Chạy unit/integration trên JDK 21 | Discovery count và kết quả regression |
| 5 | Cập nhật Selenium và browser/driver theo cặp | Session creation, capabilities, smoke UI và trace |
| 6 | Chạy browser matrix và parallel CI | Kết quả theo browser, worker, shard và retry |
| 7 | So sánh performance và ổn định | p50/p95, resource metrics, flaky rate |
| 8 | Canary rồi rollout | Run ID, build ID, approval và rollback reference |

Nếu UI test fail sau bước 5 nhưng unit/integration vẫn pass, khoanh vùng browser/driver, Grid, capability và timing trước khi quy lỗi cho JDK. Nếu mọi test Java fail khi khởi động worker, kiểm tra JDK thực tế, JVM flags, agent và dependency classpath.

## 22. Checklist nâng cấp nền tảng kiểm thử

- [ ] Có inventory version của JDK, build tool, framework, browser/driver và thư viện.
- [ ] Baseline trước nâng cấp có test count, pass/fail/retry, duration và artifact.
- [ ] Đã kiểm tra compatibility matrix và release notes của nhà cung cấp.
- [ ] Phân biệt JDK build, compiler release và JDK runtime của test worker.
- [ ] Wrapper, plugin, toolchain và CI image được pin rõ ràng.
- [ ] Dependency tree, BOM/version catalog và lock state được review.
- [ ] Test discovery và test engine không giảm ngoài dự kiến.
- [ ] Lifecycle, extension, mock behavior và assertion đã được kiểm tra.
- [ ] Browser/driver/Selenium/Grid tương thích và có version metadata.
- [ ] Test unit, integration, UI, parallel và full CI đều có bằng chứng phù hợp.
- [ ] Cache key và artifact/report format được cập nhật nếu cần.
- [ ] Security advisory và dependency bắc cầu đã được đánh giá.
- [ ] Có canary, tiêu chí go/no-go và kế hoạch rollback.
- [ ] Version cũ và artifact baseline còn truy cập được trong thời gian chuyển đổi.
- [ ] PR, commit, build, CI run và quyết định rollout được liên kết để truy vết.

Nâng cấp JDK, framework, driver và thư viện hỗ trợ test là một thay đổi nền tảng cần có baseline, ma trận tương thích và bằng chứng sau chuyển đổi. Khi version được pin, từng lớp được kiểm tra theo phạm vi phù hợp, lỗi được phân loại theo tầng và rollout có phương án quay lại, nhóm có thể cập nhật công cụ kiểm thử mà vẫn giữ kết quả ổn định, tái lập và đáng tin cậy.
