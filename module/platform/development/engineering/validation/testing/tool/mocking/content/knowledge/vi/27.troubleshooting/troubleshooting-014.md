# Test khác kết quả giữa IDE, Gradle và môi trường CI

> **Chẩn đoán lỗi — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Một unit test Java có thể xanh khi nhấn **Run** trong IDE, đỏ khi chạy `gradlew test`, hoặc chỉ thất bại trên CI. Với Mockito, nguyên nhân không nhất thiết là thư viện mock: khác biệt có thể nằm ở **JUnit engine, JDK, classpath, strict stubbing, trạng thái dùng chung, đường dẫn, timezone, random, executor hoặc tài nguyên bên ngoài**. Bài này hướng dẫn phân tích bằng bằng chứng, tái hiện đúng test, và kiểm soát phụ thuộc bằng mock/stub/fake để kiểm tra **SUT thật** ổn định ở những môi trường được hỗ trợ. Mục tiêu không chỉ là làm CI xanh một lần, mà là tìm ra nguyên nhân để test không dễ vỡ khi refactor.

## 1. “Khác kết quả” nghĩa là gì?

Trước khi sửa Mockito, phân biệt bốn trường hợp:

1. **Cùng test được thực thi nhưng trả kết quả khác.** Ví dụ một `assertEquals` fail trên CI vì ngày/số tiền khác.
2. **Test chưa thực sự chạy.** IDE chạy JUnit Jupiter method nhưng Gradle thiếu test engine, có filter hoặc chỉ chạy một test task khác.
3. **Kết quả build được tái sử dụng.** Gradle báo `UP-TO-DATE` hoặc `FROM-CACHE`, khiến màu xanh không chứng minh test vừa được chạy lại.
4. **Đường chạy khác phạm vi.** IDE chỉ chạy một method; Gradle chạy cả class; CI chạy nhiều module, test forks hoặc job song song.

Các tình huống có cách chẩn đoán hoàn toàn khác nhau. “BUILD SUCCESSFUL” không đủ nếu test task không thực thi trường hợp đang điều tra.

### Ma trận nhận diện

| Hiện tượng | Kiểm tra trước | Không vội kết luận |
| --- | --- | --- |
| IDE xanh, Gradle đỏ | JDK, test runner, test classpath, MockitoExtension, tập test được chạy. | Mockito hoạt động khác theo công cụ. |
| IDE đỏ, Gradle xanh | Task `test` có chạy không, cache, filter, JUnit engine, báo cáo số lượng test. | Gradle đã khắc phục bug. |
| Local xanh, CI đỏ | OS, timezone, file paths, dependency versions, timing. | CI quá chậm. |
| CI lúc đỏ lúc xanh trên cùng commit | Race, random, clock, network, trạng thái dùng chung. | Chỉ cần retry job. |
| Chạy riêng xanh, chạy cả suite đỏ | `static` state, shared fixture, thứ tự test, parallelism, task nền. | Test hoàn toàn đúng vì chạy riêng xanh. |
| Không tạo được mock trên CI | JDK/mock maker, Mockito/Byte Buddy, agent policy, classpath. | Logic nghiệp vụ bị sai. |

**Bằng chứng tối thiểu** cần giữ là: Git commit, test class/method, Gradle task, JVM chạy test, stack trace đầu tiên, số test executed/skipped, và kết quả khi chạy một test riêng so với cả suite.

## 2. Những tầng có thể khác giữa IDE, Gradle và CI

```mermaid
flowchart TD
    A[Cùng source code và fixture?] --> B[Gradle task / JUnit engine]
    B --> C[Test runtime classpath]
    C --> D[JDK, JVM args, mock maker]
    D --> E[Test lifecycle và parallelism]
    E --> F[OS, locale, timezone, filesystem]
    F --> G[Clock, random, async, external service]
    G --> H[Test thật sự thực thi]
```

| Thành phần | IDE | Gradle | CI |
| --- | --- | --- | --- |
| JDK | Project SDK/test launcher. | Gradle daemon JVM và Java toolchain/test worker có thể khác. | Runner/container hoặc toolchain được provision. |
| JUnit | IDE có thể chạy trực tiếp Jupiter. | `Test` task cần cấu hình engine/source set phù hợp. | Có thể gọi `check`, `integrationTest` hoặc task custom. |
| Classpath | IDE model có thể chưa reload. | `testRuntimeClasspath` được resolve cho project. | Dependency cache/repository/mirror có thể khác. |
| Phạm vi | Một method/class. | Module, task hoặc filter `--tests`. | Suite nhiều module, build matrix hoặc các jobs. |
| Parallelism | Tùy IDE. | Gradle forks + JUnit parallel + threads của SUT. | Thêm resource contention và nhiều CI jobs. |
| File/environment | Workspace máy cá nhân. | Test worker process/workdir theo cấu hình. | OS khác, workspace sạch, permission hạn chế. |

Đừng gộp các tầng này thành một lý do chung “CI khác IDE”. Hãy thay đổi **một biến tại một thời điểm**, kiểm tra xem hiện tượng có còn xuất hiện hay không.

## 3. Tái hiện bằng Gradle Wrapper

Trên Windows PowerShell, trong thư mục chứa Gradle build liên quan:

```powershell
.\gradlew.bat --version

.\gradlew.bat test --tests "com.example.checkout.CheckoutServiceTest" --no-build-cache --rerun-tasks --stacktrace --info
```

Trên macOS/Linux:

```bash
./gradlew --version

./gradlew test \
  --tests "com.example.checkout.CheckoutServiceTest" \
  --no-build-cache \
  --rerun-tasks \
  --stacktrace \
  --info
```

Với multi-project build, có thể cần target cụ thể:

```bash
./gradlew :order-service:test \
  --tests "com.example.checkout.CheckoutServiceTest" \
  --rerun-tasks --stacktrace
```

Các lệnh trên là **minh họa**, cần thay package/module theo dự án thực. Không phải chúng đã được chạy cho bài này.

| Lệnh/flag | Mục đích | Giới hạn |
| --- | --- | --- |
| `--tests` | Chọn test class/method trong task được gọi. | Không tự bổ sung JUnit engine bị thiếu. |
| `--rerun-tasks` | Buộc chạy lại task không xét trạng thái up-to-date. | Không sửa bug của SUT. |
| `--no-build-cache` | Tránh đọc/ghi Gradle build cache trong lượt điều tra. | Không xóa dependency cache và mọi cache ngoài Gradle. |
| `--stacktrace` | Bổ sung stack trace về build/task. | Không thay thế JUnit XML/HTML report. |
| `--info` | Thêm thông tin build, worker và test execution. | Không tự đồng bộ async task. |
| `--no-daemon` | Tránh tái sử dụng Gradle daemon theo chế độ lệnh. | Không tự tắt test forks hoặc JUnit parallel. |
| `--max-workers=1` | Hạn chế parallelism tầng Gradle worker/task. | Không dừng threads của SUT. |

**Chú ý:** `test` không phải tên task duy nhất. CI có thể chạy `integrationTest`, `functionalTest`, `check` hoặc test suite tùy chỉnh. Phải so **đúng task CI thực sự chạy**, không chỉ một task dễ chạy ở local.

## 4. Chứng minh test đã được phát hiện và thực thi

Một nhãn xanh chỉ có ý nghĩa khi xác nhận được test đã chạy. Kiểm tra:

- Console output và test counts.
- Báo cáo HTML thường tại `build/reports/tests/test/index.html`.
- XML JUnit thường tại `build/test-results/test/`.
- Filters `--tests`, Gradle `include`/`exclude`.
- JUnit `@Disabled`, `@Tag` và tag filter của Gradle/CI.
- Task `onlyIf`/`enabled`, source sets và test suites.
- `UP-TO-DATE`, `FROM-CACHE` hoặc không có test matching filter.

Đường dẫn reports có thể thay đổi với multi-module/custom test task. Đừng đoán một báo cáo duy nhất.

### JUnit Jupiter và JUnit Platform

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Test JUnit 5:

```java
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void calculatesPrice() {
        // SUT + assertions
    }
}
```

Nếu import nhầm `org.junit.Test` từ JUnit 4 hoặc thiếu engine tương ứng, IDE và Gradle có thể **không chạy cùng một tập test**. Với test legacy JUnit 4, cần xem cách tích hợp Vintage Engine hoặc task riêng đúng cấu hình; không thêm engine không cần thiết vào mọi module.

Lỗi “no matching tests” hay “0 tests” cần được xử lý như lỗi discovery/configuration, không phải test nghiệp vụ thành công.

## 5. JVM chạy Gradle có thể khác JVM chạy test

`gradlew --version` hiển thị Java runtime của Gradle, nhưng dự án có thể chọn toolchain khác:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Vì vậy khi so IDE/Gradle/CI, thu thập **JDK thực sự chạy test worker**, không chỉ `JAVA_HOME` của terminal.

### Diagnostic an toàn bên trong test worker

```java
import java.nio.charset.Charset;
import java.time.ZoneId;
import java.util.Locale;

System.err.printf(
        "java=%s; vm=%s; tz=%s; locale=%s; charset=%s%n",
        System.getProperty("java.version"),
        System.getProperty("java.vm.name"),
        ZoneId.systemDefault(),
        Locale.getDefault(),
        Charset.defaultCharset());
```

Đây là log điều tra tạm thời. Có thể thêm `user.dir`/OS/processor count khi liên quan. **Không in toàn bộ system properties hoặc environment variables**, vì chúng có thể chứa tokens, secrets và thông tin nội bộ.

### Gradle daemon properties và test worker properties

`org.gradle.jvmargs` thường cấu hình JVM của Gradle, không tự bảo đảm mọi `-D...` được truyền sang test worker. Khi thực sự cần property ở test:

```groovy
tasks.withType(Test).configureEach {
    systemProperty "user.timezone", "UTC"
}
```

Tuy nhiên, thay default timezone cho toàn test process không tối ưu nếu nhiều ca nghiệp vụ cần zone khác nhau. Hướng bền hơn là **inject `Clock` và `ZoneId`** trong SUT.

## 6. Kiểm tra test runtime dependencies, không chỉ file khai báo

Những dependency đáng xem:

| Thành phần | Lý do |
| --- | --- |
| `junit-jupiter-api` và `junit-jupiter-engine` | Khai báo và chạy test Jupiter. |
| `mockito-core` | Tạo mock, stubbing, verification. |
| `mockito-junit-jupiter` | `MockitoExtension` và vòng đời mock. |
| Byte Buddy và dependencies liên quan | Bytecode generation/instrumentation tùy mock maker. |
| Spring Test/Boot test nếu có | Context proxy, bean override, cached context và version alignment. |

Dùng Gradle xem **phiên bản thực được chọn**:

```bash
./gradlew dependencies \
  --configuration testRuntimeClasspath

./gradlew dependencyInsight \
  --dependency mockito-core \
  --configuration testRuntimeClasspath

./gradlew dependencyInsight \
  --dependency byte-buddy \
  --configuration testRuntimeClasspath
```

Nếu multi-module, dùng `:module:dependencies`/`:module:dependencyInsight` và configuration của task thực. Version catalog, BOM, constraints và transitive dependencies có thể khiến runtime khác khai báo trực tiếp. IDE có thể giữ model cũ cho tới khi bạn **reload/reimport Gradle project**.

**Không thêm hai phiên bản Mockito vào test runtime** để “sửa” conflict. Hãy xác định lý do Gradle chọn version, điều chỉnh constraints/dependency đúng cách và kiểm tra lại kết quả resolution.

## 7. Mock maker/Java agent: khi đổi JDK thì không tạo được mock

Dấu hiệu có thể gặp (wording tùy version):

```text
Could not initialize plugin: MockMaker
Could not initialize inline Byte Buddy mock maker
Cannot mock/spy class ...
Could not instrument class ...
```

Hướng điều tra:

1. JDK thực chạy **test worker** là gì?
2. Phiên bản Mockito/Byte Buddy được resolve có hỗ trợ JDK đó không?
3. Test có mock `final` class/method, static method, constructor hoặc class đặc biệt không?
4. Inline mock maker và cơ chế instrumentation/agent có bị JVM/CI container chặn không?
5. Có cấu hình `mockito-extensions/org.mockito.plugins.MockMaker` hoặc classpath khác giữa runner không?
6. Cơ chế agent nào được tài liệu **của phiên bản Mockito/JDK đang dùng** khuyến nghị?

Trên Mockito 5, inline mock maker là default trong môi trường được hỗ trợ; một số JDK mới có cảnh báo/hạn chế dynamic agent attachment. Không tự kết luận cần thêm dependency `mockito-inline` hoặc bật một JVM flag để ẩn cảnh báo ở mọi dự án. **Mock maker failure không được chữa bằng `lenient()`**, vì nó xảy ra ở tầng instrumentation, không phải strict stubbing.

Nếu SUT có thể nhận interface `PaymentPort`, mock interface đó thường ít ràng buộc vào bytecode của một concrete HTTP client hơn. Với code legacy không thể sửa, cân nhắc giải pháp mock maker đúng phạm vi và version.

## 8. Mockito lifecycle và strict stubbing

Một cấu hình JUnit Jupiter nhất quán:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutTest {
    @Mock PricingPort pricing;
    @Mock PaymentPort payment;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(pricing, payment);
    }
}
```

`MockitoExtension` tạo/quản lý mock cho test và có cơ chế strictness. Nếu test thiếu extension, field `@Mock` chưa chắc đã được khởi tạo; nếu tạo mock khác rồi inject nhầm reference, `verify(...)` trên mock không sử dụng có thể báo `WantedButNotInvoked`.

### Đừng stub hết trong `@BeforeEach`

```java
@BeforeEach
void setUp() {
    // Không phù hợp nếu một số test validation không dùng pricing.
    when(pricing.unitPrice("BOOK"))
            .thenReturn(new BigDecimal("125.00"));
}
```

Test validation dừng trước catalog nên có thể gặp `UnnecessaryStubbingException` khi MockitoExtension kiểm tra cuối test. Sửa bằng cách đặt stub ở **test cần dùng**, không phải bật lenient toàn class.

### Lỗi Mockito thường gây hiểu nhầm là khác môi trường

| Lỗi | Điều cần điều tra |
| --- | --- |
| `UnnecessaryStubbingException` | Fixture có stubbing thừa theo strictness. |
| `PotentialStubbingProblem` | Invocation có đối số không khớp với stub trong tình huống strict stubbing. |
| `WantedButNotInvoked` | SUT không gọi mock/method khớp hoặc task chưa chạy. |
| `NeverWantedButInvoked` | `never()` cấm interaction đã xảy ra. |
| `NoInteractionsWanted` | `verifyNoInteractions`/`verifyNoMoreInteractions` thấy invocation không phù hợp. |
| `NotAMockException` | `verify` trên fake, object thật, Spring proxy hoặc mock framework khác. |
| `InvalidUseOfMatchersException` | Matchers không được dùng đúng cách. |
| `WrongTypeOfReturnValue` | Stubbing trả sai kiểu, một số tình huống spy/concurrency. |

Không thay mọi verification bằng `any()` hay `lenient()` chỉ để tránh lỗi. Điều đó có thể che việc SUT gửi sai ID, số tiền hoặc request.

### Matcher và `BigDecimal`

```java
record ChargeRequest(String orderId, BigDecimal amount) { }

assertNotEquals(
        new BigDecimal("250.0"),
        new BigDecimal("250.00"));
```

`BigDecimal.equals` xét cả scale. Nếu fixture lấy tiền từ locale/file khác, matcher có thể không khớp. Khi scale là hợp đồng, giữ equality nghiêm ngặt; khi chỉ cần giá trị số học, dùng `compareTo(...) == 0` hoặc `argThat(...)` đúng mục tiêu.

Với Mockito hiện đại, `any(ChargeRequest.class)` không khớp `null`; `any()` hoặc `nullable(ChargeRequest.class)` phù hợp khi cần bao phủ cả null. Đừng nới matcher rộng khi tham số là một điều kiện nghiệp vụ quan trọng.

## 9. Khi test chạy riêng xanh nhưng cả suite đỏ

Nguồn state dùng chung thường gặp:

- `static List/Map`, singleton, global registry hoặc counter.
- Fake repository/event sink được dùng chung giữa test methods.
- `@TestInstance(PER_CLASS)` giữ field mutable qua nhiều method.
- `System.setProperty`, `Locale.setDefault`, `TimeZone.setDefault` không restore.
- Spring cached `ApplicationContext` có bean hoặc mock giữ trạng thái.
- Mock static/constructor chưa được đóng scope.
- Tệp output có tên cố định và không được cleanup.
- DB/Redis/queue/topic bên ngoài dùng chung.
- Worker async còn chạy khi test kết thúc.

Ví dụ **anti-pattern**:

```java
class StateLeakTest {
    static final List<String> EVENTS = new ArrayList<>();

    @Test
    void first() {
        EVENTS.add("A");
        assertEquals(1, EVENTS.size());
    }

    @Test
    void second() {
        EVENTS.add("B");
        assertEquals(1, EVENTS.size());
    }
}
```

`second()` có thể xanh khi chạy riêng, đỏ sau `first()`. Đây là coupling giữa test. Đừng sửa bằng `@TestMethodOrder` hoặc lệnh reset mock ngẫu nhiên. Hãy **tạo fixture mới cho từng test**; nếu bắt buộc sửa global state, lưu giá trị cũ rồi restore có kiểm soát.

Một số ứng dụng thật cần workflow nhiều bước: khi đó gộp những bước phụ thuộc state vào **một test workflow** thay vì buộc hai test độc lập chạy theo thứ tự.

## 10. Gradle parallelism, JUnit parallelism và threads của SUT là ba thứ khác nhau

Một test có thể chạy song song ở các tầng:

- Gradle `Test.maxParallelForks`: nhiều test worker JVM.
- JUnit Jupiter parallel execution: nhiều test trong cùng worker.
- Gradle tasks/module builds có thể chạy song song.
- SUT tự tạo threads/executor/scheduler.
- CI jobs có thể dùng chung external DB hoặc tài nguyên.

Để **cô lập biến khi chẩn đoán**, có thể tạm thử:

```groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()
    maxParallelForks = 1

    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        "false")
}
```

Kết hợp `--max-workers=1` nếu nghi nhiều Gradle tasks dùng chung tài nguyên. Nhưng:

- `maxParallelForks = 1` không tự tắt JUnit parallel.
- Tắt JUnit parallel không dừng threads của SUT.
- `--max-workers=1` không đồng nghĩa chỉ có một thread trong toàn CI.
- Tắt mọi concurrency **vĩnh viễn** có thể che race/shared-state bug.

Sau khi tái hiện nguyên nhân, sửa **state isolation hoặc synchronization**, rồi chỉ giữ cấu hình parallel phù hợp chính sách test.


## 11. Async: `verify` xảy ra trước khi worker hoàn thành

Một nguồn flaky phổ biến:

```java
CompletableFuture<Receipt> future =
        sut.checkoutAsync(request);

// Worker có thể chưa chạy tới publish:
verify(events).publish(any(OrderCreated.class));

Receipt receipt = future.join();
```

Trong IDE, CPU rảnh khiến callback chạy trước `verify`; trên CI bận, test báo `WantedButNotInvoked`. Nhưng không nên kết luận rằng Mockito “thỉnh thoảng quên invocation”.

**Sửa theo completion boundary**:

```java
Receipt receipt = future.get(
        2, TimeUnit.SECONDS);

assertEquals("ORD-41", receipt.orderRef());
verify(events).publish(expectedEvent);
```

Đoạn này chỉ đúng khi `future` mà SUT trả về **được hoàn tất sau khi event đã publish**. Nếu SUT còn một tác vụ fire-and-forget không nằm trong future đó, phải xác định completion boundary riêng thay vì giả định `join/get` chờ mọi việc.

### Inject `Executor` để kiểm soát chính xác

```java
final class ManualExecutor implements Executor {
    private final Deque<Runnable> jobs =
            new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        jobs.addLast(task);
    }

    int pendingCount() {
        return jobs.size();
    }

    void runNext() {
        jobs.removeFirst().run();
    }
}
```

Khi test gọi `sut.checkoutAsync(...)` mà chưa `runNext()`, task còn pending. Test có thể khẳng định **chưa có hiệu ứng**, sau đó chạy task và assert kết quả.

`ManualExecutor` ở đây chạy tuần tự trên thread test, nên **không kiểm tra data race/thread-local context thật**. Đây là một test double kiểm soát orchestration, không phải bản mô phỏng toàn bộ thread pool.

### Vì sao không tăng `Thread.sleep`?

`Thread.sleep(100)` chỉ làm thread test nghỉ 100 ms, không bảo đảm worker đã xử lý xong. Tăng thành 2000 ms làm suite chậm mà vẫn flaky trên CI quá tải.

`Mockito.verify(mock, timeout(500))` có thể hữu ích trong một số test bất đồng bộ thật, nhưng vẫn chờ **thời gian thực**, không thay cho cơ chế synchronization hoặc manual executor. Nó cũng không chứng minh không có lời gọi muộn xảy ra sau timeout.

### Cẩn thận khi cleanup

Đừng gọi `reset(events)` hoặc `clearInvocations(events)` trong khi thread khác có thể vẫn gọi mock; việc này có thể xóa lịch sử hoặc làm thông báo khó phân tích. Đợi tác vụ hoàn tất hoặc quản lý lifecycle executor trước khi kết thúc test.

## 12. Mock static, constructor và các scope bị rò

Trong code legacy, Mockito có thể được dùng để chặn method static/constructor với mock maker phù hợp. Hai API này đòi hỏi **vòng đời rõ ràng**.

### Static mock

```java
try (MockedStatic<LegacyIds> ids =
             Mockito.mockStatic(LegacyIds.class)) {

    ids.when(LegacyIds::newId)
            .thenReturn("ID-TEST");

    // Act + Assert được thực hiện trong scope này.
}
// Scope được đóng khi rời try-with-resources.
```

`LegacyIds` là lớp giả định có method static `newId()`. Đoạn code cần import `org.mockito.MockedStatic` và `org.mockito.Mockito`.

Static mock của Mockito có ngữ nghĩa phạm vi gắn với thread. Nếu quên đóng `MockedStatic`, test khác chạy trên cùng thread có thể chịu ảnh hưởng. Nếu callback dùng thread khác, **đừng giả định static mock ở test thread áp dụng tự động cho worker thread**.

### Constructor mocking

```java
try (MockedConstruction<LegacyClient> construction =
             Mockito.mockConstruction(LegacyClient.class)) {

    // Trong scope, SUT có thể new LegacyClient.
    // construction.constructed() quan sát mock đã tạo.
}
```

`LegacyClient` là class giả định. Đây là công cụ để kiểm thử mã khó refactor, không phải phương án mặc định thay cho constructor injection.

### Khi chỉ CI báo “static mocking already registered”

Hãy kiểm tra:

- Một mock static trước đó có được `close()` không?
- Test có dùng chung thread hoặc một mock static ngoài `try-with-resources` không?
- Có một `@BeforeEach` tạo mock static nhưng `@AfterEach` không được chạy như kỳ vọng không?
- Có mock maker/agent khác nhau giữa local và CI không?
- Có stubbing static theo logic test cũ ảnh hưởng test mới không?

Không chữa bằng cách bỏ qua exception hoặc dùng `reset` trên các Mockito mock không liên quan.

## 13. Timezone, locale, random và dữ liệu tự sinh

SUT có thể chứa phụ thuộc “ẩn”:

```java
Instant timestamp = Instant.now();
LocalDate today = LocalDate.now();
UUID id = UUID.randomUUID();
double percent = Math.random();
String amountText = String.format("%.2f", amount);
```

Chúng có thể tạo dữ liệu khác khi chạy ở thời điểm, timezone, locale hoặc seed khác nhau. Đặc biệt khi test so **ngày hiện tại**, những lần chạy quanh 00:00 rất dễ khác.

### Inject `Clock`

```java
Clock fixed = Clock.fixed(
        Instant.parse("2026-03-18T10:15:30Z"),
        ZoneOffset.UTC);

Instant actual = fixed.instant();
```

Production có thể truyền `Clock.systemUTC()`; trong test dùng `Clock.fixed`. Nếu nghiệp vụ cần ngày theo múi giờ địa phương, định nghĩa zone rõ rồi dùng `LocalDate.now(clock)`. Không phụ thuộc `ZoneId.systemDefault()` của máy chạy CI.

### Inject `UuidSource` hoặc `Supplier<UUID>`

```java
interface UuidSource {
    UUID nextUuid();
}

UUID knownId = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

when(ids.nextUuid()).thenReturn(knownId);
```

Test cần kiểm tra ID giữ nhất quán qua entity và event, không kiểm tra một UUID thật ngẫu nhiên phải bằng literal.

### Inject nguồn số ngẫu nhiên

```java
when(random.nextInt(21)).thenReturn(10);
```

Với `RandomGenerator.nextInt(21)`, cận trên loại trừ nên generator thật trả `0..20`. Giá trị `10` giúp test tính phần trăm theo đúng nhánh, không lệ thuộc seed; cũng tránh false positive khi mock primitive mặc định trả `0`.

### Locale cho dữ liệu format

```java
String amountText =
        String.format(Locale.US, "%.2f", 12.5);
```

Nếu cần định dạng Việt Nam, chọn `Locale.forLanguageTag("vi-VN")` hoặc locale theo hợp đồng. Không gọi `Locale.setDefault` trong test chạy parallel nếu không có biện pháp cô lập toàn JVM.

### Không gọi `Clock.fixed` là virtual scheduler

`Clock.fixed` làm **thời gian đọc được** xác định; nó không tự kích hoạt `ScheduledExecutorService` hoặc timer. Muốn test “retry sau 5 phút” không đợi thật, inject scheduler và dùng fake virtual time.

## 14. File, path, encoding và hệ điều hành

Một path trên Windows có thể “hoạt động” vì filesystem không phân biệt case, nhưng thất bại trong CI Linux:

```java
// Tên thật là fixtures/Order.json:
Path path = Path.of("fixtures/order.json");
```

Các biến khác:

- Working directory khác giữa IDE và Gradle worker.
- Tên file khác chữ hoa/thường.
- Path separator do nối chuỗi thủ công.
- File fixture không nằm trong test resources hoặc không được checkout.
- Quyền đọc/ghi không có trong container CI.
- Newline `\r\n` khác `\n`.
- Encoding mặc định khác theo JVM/OS/config.
- Duyệt `HashMap`, directory listing không có thứ tự ổn định.

### Dùng JUnit `@TempDir` cho file tự tạo

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

@Test
void writesUtf8(@TempDir Path dir) throws Exception {
    Path receipt = dir.resolve("receipt.txt");

    Files.writeString(
            receipt, "Đã thanh toán", StandardCharsets.UTF_8);

    assertEquals("Đã thanh toán",
            Files.readString(
                    receipt, StandardCharsets.UTF_8));
}
```

Nếu file là test resource, ưu tiên đọc qua classpath `getResourceAsStream(...)` rồi kiểm tra resource có tồn tại; không hard-code `C:\Users\...` hoặc giả định IDE luôn chạy từ root project.

**Chỉ định charset ở điểm đọc/ghi** khi byte representation là hợp đồng. Đừng coi `-Dfile.encoding=UTF-8` là cách sửa đủ cho mọi lỗi file path và charset.

## 15. Ví dụ hoàn chỉnh: unit test xác định trong Java 17 + JUnit 5 + Mockito

Ta xây dựng một `OrderService` có bốn loại phụ thuộc:

1. **Nguồn UUID:** `UuidSource`, không gọi `UUID.randomUUID()` thẳng trong SUT.
2. **Đồng hồ:** `Clock` được inject.
3. **Executor:** nhận callback nhưng không chạy cho đến khi test kích hoạt.
4. **Cổng dữ liệu và side effect:** catalog, repository và publisher được mock.

SUT **thật** sẽ validate input, tạo ID, tra giá, tính tiền, lưu đơn rồi phát event. Để bài test không phụ thuộc IDE/Gradle/CI, `ManualExecutor` chạy task trên thread test và `Clock.fixed` cung cấp timestamp.

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Objects;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DeterministicOrderServiceTest {

    static final UUID ORDER_ID = UUID.fromString(
            "123e4567-e89b-42d3-a456-426614174000");

    static final UUID SECOND_ID = UUID.fromString(
            "123e4567-e89b-42d3-a456-426614174001");

    static final Instant FIXED_TIME =
            Instant.parse("2026-03-18T10:15:30Z");

    record PlaceOrder(
            String orderRef, String sku, int quantity) { }

    record StoredOrder(
            UUID id, String orderRef,
            BigDecimal total, Instant createdAt) { }

    record OrderCreated(
            UUID id, String orderRef,
            BigDecimal total, Instant createdAt) { }

    record Receipt(
            UUID id, String orderRef,
            BigDecimal total, Instant createdAt) { }

    interface UuidSource {
        UUID nextUuid();
    }

    interface CatalogPort {
        BigDecimal unitPrice(String sku);
    }

    interface OrderRepository {
        void save(StoredOrder order);
    }

    interface EventPort {
        void publish(OrderCreated event);
    }

    static final class ManualExecutor implements Executor {
        private final Deque<Runnable> pending =
                new ArrayDeque<>();

        @Override
        public void execute(Runnable task) {
            pending.addLast(Objects.requireNonNull(task));
        }

        int pendingCount() {
            return pending.size();
        }

        void runNext() {
            pending.removeFirst().run();
        }

        void runAll() {
            while (!pending.isEmpty()) {
                runNext();
            }
        }
    }

    static final class OrderService {
        private final Executor executor;
        private final Clock clock;
        private final UuidSource ids;
        private final CatalogPort catalog;
        private final OrderRepository repository;
        private final EventPort events;

        OrderService(
                Executor executor,
                Clock clock,
                UuidSource ids,
                CatalogPort catalog,
                OrderRepository repository,
                EventPort events) {
            this.executor = executor;
            this.clock = clock;
            this.ids = ids;
            this.catalog = catalog;
            this.repository = repository;
            this.events = events;
        }

        CompletableFuture<Receipt> placeAsync(PlaceOrder request) {
            // Validation đồng bộ, trước cả việc lên lịch.
            if (request == null
                    || request.orderRef() == null
                    || request.orderRef().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "invalid order");
            }

            return CompletableFuture.supplyAsync(() -> {
                UUID id = ids.nextUuid();
                if (id == null) {
                    throw new IllegalStateException(
                            "missing generated ID");
                }

                BigDecimal unit = catalog.unitPrice(
                        request.sku());

                if (unit == null || unit.signum() < 0) {
                    throw new IllegalStateException(
                            "invalid catalog price");
                }

                BigDecimal total = unit
                        .multiply(BigDecimal.valueOf(
                                request.quantity()))
                        .setScale(2, RoundingMode.HALF_UP);

                Instant timestamp = clock.instant();

                StoredOrder saved = new StoredOrder(
                        id, request.orderRef(),
                        total, timestamp);

                repository.save(saved);

                events.publish(new OrderCreated(
                        id, request.orderRef(),
                        total, timestamp));

                return new Receipt(
                        id, request.orderRef(),
                        total, timestamp);
            }, executor);
        }
    }

    @Mock UuidSource ids;
    @Mock CatalogPort catalog;
    @Mock OrderRepository repository;
    @Mock EventPort events;

    private ManualExecutor executor;
    private OrderService sut;

    @BeforeEach
    void setUp() {
        executor = new ManualExecutor();

        sut = new OrderService(
                executor,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                ids, catalog, repository, events);
    }

    static PlaceOrder validOrder() {
        return new PlaceOrder("ORD-41", "BOOK", 2);
    }

    @Test
    void task_chua_chay_thi_khong_co_tuong_tac_ngoai() {
        when(ids.nextUuid()).thenReturn(ORDER_ID);

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        CompletableFuture<Receipt> future =
                sut.placeAsync(validOrder());

        // Chưa runNext(): chưa có interaction nghiệp vụ.
        assertEquals(1, executor.pendingCount());
        assertFalse(future.isDone());

        verifyNoInteractions(
                ids, catalog, repository, events);

        executor.runNext();

        Receipt actual = future.join();

        assertAll("deterministic receipt",
                () -> assertEquals(ORDER_ID, actual.id()),
                () -> assertEquals("ORD-41", actual.orderRef()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total()),
                () -> assertEquals(
                        FIXED_TIME, actual.createdAt())
        );

        // Entity và event mang cùng ID/amount/time.
        ArgumentCaptor<StoredOrder> storedCaptor =
                ArgumentCaptor.forClass(StoredOrder.class);

        InOrder flow = inOrder(repository, events);

        flow.verify(repository).save(
                storedCaptor.capture());

        assertEquals(
                new StoredOrder(
                        ORDER_ID, "ORD-41",
                        new BigDecimal("250.00"),
                        FIXED_TIME),
                storedCaptor.getValue());

        flow.verify(events).publish(new OrderCreated(
                ORDER_ID, "ORD-41",
                new BigDecimal("250.00"),
                FIXED_TIME));
    }

    @Test
    void input_sai_khong_enqueue_va_khong_goi_mock() {
        PlaceOrder invalid =
                new PlaceOrder("ORD-41", "BOOK", 0);

        IllegalArgumentException failure =
                assertThrowsExactly(
                        IllegalArgumentException.class,
                        () -> sut.placeAsync(invalid));

        assertEquals("invalid order", failure.getMessage());
        assertEquals(0, executor.pendingCount());

        verifyNoInteractions(
                ids, catalog, repository, events);
    }

    @Test
    void id_null_dung_truoc_khi_tra_gia() {
        when(ids.nextUuid()).thenReturn(null);

        CompletableFuture<Receipt> future =
                sut.placeAsync(validOrder());

        executor.runNext();

        CompletionException failure = assertThrows(
                CompletionException.class, future::join);

        assertEquals("missing generated ID",
                failure.getCause().getMessage());

        verifyNoInteractions(catalog, repository, events);
    }

    @Test
    void gia_null_khong_luu_va_khong_publish() {
        when(ids.nextUuid()).thenReturn(ORDER_ID);
        when(catalog.unitPrice("BOOK")).thenReturn(null);

        CompletableFuture<Receipt> future =
                sut.placeAsync(validOrder());

        executor.runNext();

        CompletionException failure = assertThrows(
                CompletionException.class, future::join);

        assertInstanceOf(IllegalStateException.class,
                failure.getCause());

        assertEquals("invalid catalog price",
                failure.getCause().getMessage());

        verifyNoInteractions(repository, events);
    }

    @Test
    void repository_loi_khong_publish_event() {
        when(ids.nextUuid()).thenReturn(ORDER_ID);

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        IllegalStateException storageFailure =
                new IllegalStateException("disk unavailable");

        doThrow(storageFailure).when(repository)
                .save(any(StoredOrder.class));

        CompletableFuture<Receipt> future =
                sut.placeAsync(validOrder());

        executor.runNext();

        CompletionException failure = assertThrows(
                CompletionException.class, future::join);

        assertSame(storageFailure, failure.getCause());

        verify(repository).save(new StoredOrder(
                ORDER_ID, "ORD-41",
                new BigDecimal("250.00"), FIXED_TIME));

        verifyNoInteractions(events);
    }

    @Test
    void hai_task_duoc_thuc_thi_theo_lich_test() {
        when(ids.nextUuid())
                .thenReturn(ORDER_ID, SECOND_ID);

        when(catalog.unitPrice("BOOK"))
                .thenReturn(new BigDecimal("125.00"));

        CompletableFuture<Receipt> first =
                sut.placeAsync(validOrder());

        CompletableFuture<Receipt> second =
                sut.placeAsync(new PlaceOrder(
                        "ORD-42", "BOOK", 1));

        assertAll("before execution",
                () -> assertEquals(2, executor.pendingCount()),
                () -> assertFalse(first.isDone()),
                () -> assertFalse(second.isDone())
        );

        executor.runNext();

        assertTrue(first.isDone());
        assertFalse(second.isDone());

        executor.runAll();

        assertAll("after execution",
                () -> assertEquals(0, executor.pendingCount()),
                () -> assertEquals(
                        ORDER_ID, first.join().id()),
                () -> assertEquals(
                        SECOND_ID, second.join().id()),
                () -> assertEquals(
                        new BigDecimal("125.00"),
                        second.join().total())
        );

        verify(repository, times(2))
                .save(any(StoredOrder.class));
        verify(events, times(2))
                .publish(any(OrderCreated.class));
    }

    @Test
    void executor_tu_choi_truoc_khi_task_chay() {
        Executor rejecting = task -> {
            throw new RejectedExecutionException("queue full");
        };

        OrderService rejectedService = new OrderService(
                rejecting,
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC),
                ids, catalog, repository, events);

        RejectedExecutionException failure =
                assertThrows(
                        RejectedExecutionException.class,
                        () -> rejectedService.placeAsync(
                                validOrder()));

        assertEquals("queue full", failure.getMessage());

        verifyNoInteractions(
                ids, catalog, repository, events);
    }
}
```

### Vì sao ví dụ ít phụ thuộc môi trường hơn?

| Nguồn bất định | Seam được inject | Điều được kiểm tra |
| --- | --- | --- |
| UUID thật ngẫu nhiên | `UuidSource` mock. | ID giữ nhất quán trong entity, event và receipt. |
| Đồng hồ của máy CI | `Clock.fixed`. | Timestamp đúng fixture. |
| Executor có thread thật | `ManualExecutor` fake. | Trước drain chưa có effect, sau drain có result. |
| Dữ liệu giá từ DB/HTTP | `CatalogPort` mock. | SUT nhân tiền thật và kiểm tra giá. |
| Repository/event broker | Hai cổng mock riêng. | Save đúng request, publish đúng event và đúng thứ tự. |
| Test order/static state | Mỗi test có mock và fake mới. | Không mang history/queue sang test khác. |
| Strict stubs | Stubbing đặt trong test cần dùng. | Test validation không có stub thừa. |

**Giới hạn quan trọng:** ManualExecutor chỉ mô phỏng orchestration theo thứ tự, không chứng minh thread safety, context propagation hoặc performance của pool thật. Mockito verify một lần `save`/`publish` không chứng minh database/broker ngoài hệ thống đã commit; các bảo đảm đó thuộc integration/contract test.


## 16. Khi nguyên nhân nằm ở tài nguyên ngoài: phân tầng kiểm thử

Không phải mọi sự khác biệt môi trường đều được giải quyết bằng Mockito. Những nguyên nhân ngoài SUT có thể gồm:

- Database hoặc HTTP test server chỉ chạy sẵn ở máy developer.
- Container runtime không được CI cấp quyền, service chưa ready.
- DNS/proxy/TLS certificate hoặc network policy khác.
- Cổng mạng đã bị process khác chiếm.
- Environment variables/credentials CI bị thiếu hoặc khác phạm vi.
- File fixture không được checkout, Git LFS chưa tải dữ liệu.
- Build artifact hoặc generated source chưa được tạo do thiếu task dependency.
- CI ít CPU/memory khiến integration test vượt timeout.
- Test kết nối nhầm tới dịch vụ thật thay vì mock hoặc test sandbox.

### Đúng tầng, đúng bằng chứng

| Tầng test | Nên kiểm tra gì? | Phụ thuộc phù hợp |
| --- | --- | --- |
| **Unit test orchestration** | Validation, tính tiền, chọn nhánh, phát lệnh đúng. | Mockito mock cổng ngoài; fake state nhỏ. |
| **Integration test** | Adapter DB/HTTP, serialization, transaction và schema. | DB/test server/container được quản lý lifecycle. |
| **Contract test** | Request/response với API/hợp đồng đối tác. | Mock server hoặc sandbox theo kế hoạch. |
| **End-to-end** | Workflow chạy qua nhiều thành phần thật. | Môi trường test có readiness, isolation, cleanup. |

Nếu chỉ integration test đỏ vì database chưa khởi động, **không xóa integration test** và giả lập luôn adapter thật chỉ để CI qua. Hãy sửa setup/health/readiness. Ngược lại, một unit test đơn thuần không nên cần token API thật để kiểm tra tính toán.

### Timeout phải có ý nghĩa

`Future.get(timeout, unit)` giúp test không treo vô hạn; nó không tự sửa race. `Thread.sleep` không chứng minh service đã sẵn sàng. Với external service, cần health/readiness check và timeout có giới hạn. Với callback nghiệp vụ, cần completion boundary hoặc fake scheduler/executor phù hợp.

CI retry một test ba lần rồi xanh không phải bằng chứng test ổn định. Nó chỉ cho thấy **flakiness vẫn tồn tại**; hãy giữ dữ liệu failure và xác định nguyên nhân.

## 17. Spring test và proxy có thể khiến Mockito verification khác nhau

Một unit test thuần:

```java
@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTest {
    @Mock GatewayPort gateway;

    @Test
    void testBusinessRule() {
        OrderService sut = new OrderService(gateway);
        // Act + Assert + Verify
    }
}
```

không khởi động Spring. Nhưng một `@SpringBootTest` hoặc context test có thể dùng bean được Spring AOP proxy hóa, bean override và context cache.

### `@Autowired` không đồng nghĩa Mockito mock

```java
boolean isMock =
        Mockito.mockingDetails(bean).isMock();
```

Nếu `bean` là Spring proxy thông thường, `verify(bean)` có thể báo `NotAMockException`. Cần verify **Mockito mock dependency được inject**, hoặc viết context/integration test để kiểm tra hiệu ứng advice qua API công khai.

### Cấu hình bean override có thể khác theo phiên bản

Trong những Spring Test version hỗ trợ, có `@MockitoBean`/`@MockitoSpyBean`; dự án Spring Boot cũ có thể dùng `@MockBean`/`@SpyBean`. Không copy annotation thuộc phiên bản khác mà không xem dependency graph.

### Context caching có thể giữ state

Spring có thể cache `ApplicationContext` để tăng tốc. Nếu bean/fake có mutable state hoặc mock reset không đúng chính sách, chạy một class riêng khác với toàn suite. Hướng xử lý:

1. Xác định bean nào giữ state và qua bao nhiêu test.
2. Kiểm tra chính sách reset mock/spy của framework version đang dùng.
3. Cô lập dữ liệu và tránh dùng singleton mutable làm fixture tùy tiện.
4. Dùng `@DirtiesContext` khi thực sự cần làm mới context; không thêm đại trà để che coupling.

## 18. Bảng triệu chứng và đường điều tra

| Triệu chứng ở IDE/Gradle/CI | Nguyên nhân khả dĩ | Bằng chứng cần kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| IDE thấy test, Gradle không thấy | Thiếu Jupiter engine, filter, source set/task không đúng. | Test report, `useJUnitPlatform`, imports, `--tests`. | Sửa runner/test discovery. |
| Gradle xanh quá nhanh | Task `UP-TO-DATE` hoặc từ cache. | Task status, test counts. | `--rerun-tasks` khi điều tra. |
| `@Mock` null | Quên extension hoặc init không đúng. | `@ExtendWith(MockitoExtension.class)`/lifecycle. | Chuẩn hóa mock setup. |
| `UnnecessaryStubbingException` | Stub chung không được dùng. | `@BeforeEach` và nhánh validation. | Stub theo test. |
| `PotentialStubbingProblem` | Mismatch argument, matcher, data. | `mockingDetails`, request DTO, BigDecimal scale. | Sửa input/stub/contract. |
| `WantedButNotInvoked` sau async submit | Verify trước khi task xong. | Future completion, executor queue. | Await hoặc manual executor. |
| `NoInteractionsWanted` khi cả suite chạy | Setup/test trước gây invocation, shared mock. | Mock history, `static` fields, global state. | Fixture mới mỗi test. |
| `NeverWantedButInvoked` | SUT gọi method bị cấm hoặc matcher của test sai. | Stack trace “invoked here”, branch logic. | Sửa SUT hoặc verification. |
| `NotAMockException` | Bean Spring proxy hoặc fake không phải Mockito mock. | `mockingDetails(...).isMock()`. | Verify đúng mock. |
| `MockMaker`/agent init fail | Version Mockito/Byte Buddy/JDK hoặc agent policy. | Test worker JDK, dependencyInsight, mock maker config. | Sửa runtime/agent đúng phiên bản. |
| `NoSuchMethodError`/`ClassNotFoundException` | Runtime classpath conflict. | `testRuntimeClasspath`, dependency tree. | Giải quyết version alignment. |
| Giá/định dạng khác CI | Locale, parse, `BigDecimal` scale. | Locale, fixture, formatter. | Chỉ định locale và hợp đồng số. |
| Ngày/giờ khác CI | Timezone, `Instant.now`/`LocalDate.now`. | Zone, Clock, mốc chạy. | Inject Clock/ZoneId. |
| File không tìm thấy Linux | Case/path/workdir/test resources. | Resource URL, filename, directory. | Classpath resources, `@TempDir`. |
| Thỉnh thoảng timeout | Race, deadlock, service chưa ready hoặc thiếu resource. | Thread dump, completion boundary, external logs. | Đồng bộ hóa và quản lý lifecycle. |
| Spring context-only failure | Proxy, bean override/reset, cached context. | Context config, bean lifecycle. | Tách đúng test layer. |

**Luôn đọc loại exception đầu tiên và dòng invocation thực.** Một symptom gần giống chưa đủ để khẳng định nguyên nhân.

### Dùng `mockingDetails` để xem invocation

```java
System.err.println(
        mockingDetails(payment).printInvocations());
```

Có thể xem:

```java
var details = mockingDetails(payment);

boolean isMock = details.isMock();
boolean isSpy = details.isSpy();
int invocationCount = details.getInvocations().size();
```

Không biến metadata thấp tầng thành assertion nghiệp vụ nếu `verify(payment).charge(expectedRequest)` diễn đạt hợp đồng trực tiếp hơn. Tránh in dữ liệu nhạy cảm vì `toString()` của request có thể lộ vào CI logs.

## 19. Quy trình điều tra thực tế trong chín bước

### Bước 1 — Chốt danh tính của lần chạy

Ghi lại:

```text
Commit: <git-sha>
Test: com.example.checkout.CheckoutServiceTest#createsReceipt
Gradle task: :order-service:test
IDE runner: JUnit Jupiter
CI job: <job-name>
Test worker JDK: <version/vendor>
First error: <exception-class> at <stack-location>
```

Đó là mẫu báo cáo, không phải dữ liệu đã được xác minh của dự án cụ thể.

### Bước 2 — Xác nhận executed/skipped

Nếu một bên không chạy test, sửa discovery/task/filter/cache trước. Không đối chiếu “test xanh” với “test không chạy”.

### Bước 3 — Thu hẹp phạm vi

Chạy **một method → một class → một module test task → cả suite**. Nếu chỉ cả suite mới fail, tập trung vào shared state/parallelism; nếu method riêng vẫn fail, kiểm tra runtime/data/fixture ngay.

### Bước 4 — So runtime thực tế

So:

- Gradle Wrapper/version và task.
- JDK/version/vendor của **test worker**.
- Mockito/JUnit/Byte Buddy resolved versions.
- JVM flags và mock maker/agent.
- OS, timezone, locale, charset, working directory.
- Gradle forks, JUnit parallel và CI concurrency.
- External services, tài nguyên và readiness.

Không in secrets vào log khi thu thập thông tin.

### Bước 5 — Phân loại lỗi

- **Discovery:** test không chạy.
- **Instrumentation:** mock không tạo được.
- **Stubbing/verification:** match sai hoặc lifecycle sai.
- **Business assertion:** SUT trả sai kết quả.
- **Timing:** callback đến muộn/race.
- **Environment:** file/network/service/permission.

### Bước 6 — Cố định input bất định

Sử dụng `Clock`, `UuidSource`, `RandomGenerator`, `Executor`, fake repository hoặc fixture file riêng khi chúng là nguồn bất định. Không “mock mọi thứ” nếu thứ đang test là integration behavior.

### Bước 7 — Sửa đúng điểm

- SUT sai → sửa logic thật.
- Test expectation sai → sửa matcher/assertion.
- Build/runner khác → sửa toolchain/engine/classpath.
- State dùng chung → cô lập fixture.
- Async race → điều khiển executor hoặc chờ đúng completion.
- External service thiếu → sửa setup/readiness test.

### Bước 8 — Chạy lại trong hoàn cảnh trước đây lỗi

Giữ cùng task và số forks/JDK để chứng minh lỗi đã không còn trong môi trường gây lỗi. Với flaky test, chạy lặp đủ để có tín hiệu đáng tin thay vì chấp nhận một lần xanh.

### Bước 9 — Giữ regression test có ý nghĩa

Test nên khẳng định **kết quả của SUT thật**, các hiệu ứng ngoài quan trọng, và những hành vi bị cấm. Không khóa mọi helper và số lần đọc dữ liệu nếu chúng không thuộc hợp đồng.

## 20. Những cách chữa cháy cần tránh

| Cách làm | Tại sao không ổn | Thay thế |
| --- | --- | --- |
| Tăng `Thread.sleep(100)` thành 2 giây. | Test chậm, vẫn không đảm bảo completion. | Await future hoặc manual executor. |
| Đặt `@TestMethodOrder` cho toàn suite. | Che test-order dependency. | Fixture riêng và cleanup state. |
| Bật `lenient()` toàn class. | Che unused stub và mismatch có ích. | Stub cục bộ và sửa argument. |
| Gọi `reset(mock)` trước `verifyNoInteractions`. | Xóa bằng chứng interaction sai. | Sửa SUT/fixture. |
| Thay `eq(expected)` bằng `any()`. | Request sai ID/amount vẫn pass. | Matcher đủ chặt theo hợp đồng. |
| Tắt parallel toàn CI và tuyên bố xong. | Có thể che race còn tồn tại. | Cô lập state, đồng bộ hóa. |
| Retry CI job đến khi xanh. | Flakiness vẫn còn. | Thu thập bằng chứng và sửa timing/state. |
| Hard-code file path của máy dev. | CI khác OS/user/workdir. | Classpath resources và `@TempDir`. |
| Thêm nhiều version Mockito/Byte Buddy. | Classpath conflict khó hiểu hơn. | Resolve dependency graph. |
| Bật cờ JVM agent tùy tiện. | Có thể trái policy và che version drift. | Theo tài liệu version Mockito/JDK. |
| Mock SUT để tránh fail. | Logic nghiệp vụ không còn chạy. | Mock collaborator, gọi SUT thật. |
| Bỏ test chỉ vì IDE xanh. | Mất regression coverage. | So runner và tái hiện bằng wrapper. |

## 21. Checklist để test chạy nhất quán

1. **Cùng commit** và đúng test ID giữa IDE, Gradle, CI.
2. **Đếm test executed/skipped**, tránh so với task không chạy.
3. **Dùng Gradle Wrapper**, gọi đúng task/module.
4. **JUnit Platform/engine/filter** được kiểm tra.
5. **Biết JDK của test worker**, không chỉ JDK Gradle daemon.
6. **Mockito, MockitoExtension, Byte Buddy** được resolve phù hợp.
7. **Mock maker và agent** tương thích môi trường JVM.
8. **SUT thật được inject đúng mock**, không mock method đang kiểm tra.
9. **JUnit/mock lifecycle** thống nhất.
10. **Stubbing ở test sử dụng**, tránh fixture thừa.
11. **Matcher, DTO equality, BigDecimal scale, null** đúng hợp đồng.
12. **Không chia sẻ static/fake/mock mutable state** vô tình.
13. **Restore System properties, locale, timezone** nếu có thay đổi.
14. **Clock, UUID, random** được kiểm soát khi ảnh hưởng kết quả.
15. **Async task hoàn tất** trước khi verify kết quả cuối.
16. **Gradle forks, JUnit parallel và SUT threads** được phân biệt.
17. **Không dùng sleep thay completion guarantee**.
18. **Resource file/case/path/charset/newline** portable.
19. **Unit test không cần DB/network/secret thật** khi không thuộc mục tiêu.
20. **Integration tests** quản lý service readiness/cleanup.
21. **Không reset/clear invocation để che Mockito failure**.
22. **Không khóa tương tác phụ** bằng `verifyNoMoreInteractions` tràn lan.
23. **Logging không lộ secrets/PII**.
24. **Fix được xác minh trên môi trường trước đây lỗi**, không chỉ IDE.
25. **Regression test bảo vệ outcome và side effects quan trọng**, bền vững khi refactor.

## 22. Bài tập thực hành

### Bài tập A — Gradle “xanh” nhưng không có test executed

Một class dùng `org.junit.jupiter.api.Test`, IDE chạy được nhưng Gradle không thấy test. Kiểm tra `useJUnitPlatform()`, engine, task, source set và `--tests`. Xác nhận bằng report trước khi gọi đây là thành công.

### Bài tập B — Unused stub khi test validation

Stub giá trong `@BeforeEach`, rồi test invalid input không gọi catalog. Giải thích `UnnecessaryStubbingException` và chuyển stub vào test thực sự tra giá. Không bật lenient toàn lớp.

### Bài tập C — Chạy riêng xanh, suite đỏ

Viết fake event store có `static List` và hai test cùng thêm dữ liệu. Phân tích vì sao test sau fail khi chạy theo suite; sửa bằng fake mới ở mỗi test.

### Bài tập D — Race trong `verify`

Dùng `CompletableFuture.supplyAsync(...)` với executor thật và verify event ngay sau submit. Giải thích flaky. Thay bằng manual executor hoặc chờ future khi completion boundary phù hợp.

### Bài tập E — Timezone và locale

Viết test dùng `LocalDate.now()` và `String.format("%.2f", ...)` không truyền clock/locale. Đổi môi trường giả định và ghi nhận khác biệt. Sửa bằng `Clock.fixed` và `Locale` được inject.

### Bài tập F — Mock maker không khởi tạo trên JDK mới

Chỉ CI báo lỗi inline mock maker. Lập checklist JDK của **test worker**, Mockito/Byte Buddy resolved, agent policy và class đích. Không thử `lenient()` để sửa instrumentation.

### Bài tập G — Báo cáo bug có thể tái hiện

Soạn một bản ghi gồm:

```text
Commit:
Test FQN + method:
IDE runner/JDK:
Gradle task/wrapper/test worker JDK:
CI job/image:
Mockito/JUnit/Byte Buddy resolved:
Test executed/skipped:
First exception + invocation site:
Run individually vs full suite:
Parallel configuration:
Clock/locale/path/external prereqs:
Minimal reproduction:
Fix + rerun evidence:
```

Không đưa token, credentials hoặc dữ liệu khách hàng thật vào báo cáo.

## 23. Câu hỏi tự kiểm tra

**1. IDE và Gradle cùng báo xanh có đủ chứng minh chạy cùng test không?**  
Không. Phải xem test ID, task, engine và executed count; một task có thể bị skip hoặc được đánh dấu up-to-date.

**2. `gradlew --version` có phản ánh chắc chắn JVM chạy test không?**  
Không. Java toolchain/test worker có thể khác Gradle daemon JVM.

**3. Một test chạy riêng xanh nhưng cả suite đỏ gợi ý điều gì?**  
Shared mutable state, thứ tự test, parallelism hoặc task nền còn sống.

**4. Vì sao `Thread.sleep` không chữa đúng race?**  
Khoảng chờ cố định không bảo đảm callback hoàn tất; cần await đúng completion hoặc điều khiển executor.

**5. `UnnecessaryStubbingException` thường liên quan điều gì?**  
Stub không được sử dụng dưới strict stubbing. Sửa fixture/stubbing thay vì tắt strictness toàn suite.

**6. `PotentialStubbingProblem` nên điều tra gì?**  
Invocation argument, overload, matcher và dữ liệu thực tế so với stubbing.

**7. `@Mock` bị null nên xem gì?**  
MockitoExtension, init annotations và lifecycle, không chỉ phiên bản Mockito.

**8. Mock maker thất bại trên JDK khác có phải lỗi logic checkout không?**  
Không nhất thiết. Kiểm tra Mockito/Byte Buddy/JDK/agent/mock maker trước.

**9. `BigDecimal("250.0")` có equals `BigDecimal("250.00")` không?**  
Không do khác scale; dùng kiểu so sánh theo hợp đồng.

**10. `any(ChargeRequest.class)` có khớp null không?**  
Trong Mockito hiện đại, không. `any()`/`nullable(...)` có thể bao phủ null khi cần.

**11. Vì sao `verifyNoInteractions` có thể fail dù Act không gọi mock?**  
Có thể fixture/`@BeforeEach` hoặc test khác đã tạo invocation trên shared mock.

**12. `maxParallelForks = 1` có tắt JUnit Jupiter parallel không?**  
Không tự động; đó là hai tầng khác nhau.

**13. `--max-workers=1` có dừng threads của SUT không?**  
Không. Nó giới hạn Gradle worker/task, không điều khiển executor ứng dụng.

**14. `@TestMethodOrder` có phải giải pháp chung cho state leak không?**  
Không. Unit tests nên cô lập state; chỉ dùng ordering khi đó thực sự là điều cần kiểm tra.

**15. `Clock.fixed` có làm scheduled task tự chạy không?**  
Không. Nó chỉ cấp thời điểm; scheduler cần được điều khiển riêng.

**16. Vì sao `MockedStatic` nên dùng try-with-resources?**  
Để đóng đúng scope và không rò static mocking sang test khác cùng thread.

**17. `--no-build-cache` có đủ để buộc mọi test task chạy lại không?**  
Không. Khi điều tra cần thêm `--rerun-tasks` và xác nhận report.

**18. Path test chạy Windows nhưng fail Linux có thể vì sao?**  
Case sensitivity, working directory, path separator hoặc resource không tồn tại.

**19. `verify(payment).charge(any())` có chứng minh payment request đúng tiền không?**  
Không. Dùng expected DTO hoặc captor để kiểm tra amount/order ID.

**20. Spring `@Autowired` bean có luôn là Mockito mock để verify không?**  
Không. Nó có thể là Spring proxy hoặc bean thật; kiểm tra object và dùng đúng công cụ.

**21. CI retry ba lần rồi xanh có nghĩa flaky test được sửa không?**  
Không. Test có thể vẫn phụ thuộc timing/state và sẽ fail lại.

**22. Vì sao phải đọc dependency graph thay vì chỉ `build.gradle`?**  
Vì transitive dependencies, BOM và constraints có thể chọn runtime version khác khai báo trực tiếp.

**23. Khi nào tăng timeout là phù hợp?**  
Khi completion boundary, resource và chính sách thời hạn đã rõ; không để che race, deadlock hoặc thiếu service.

**24. Vì sao không nên bật `lenient()` chỉ để Gradle xanh?**  
Nó có thể che unused stubs/mismatch, khiến test không phản ánh lỗi thật.

**25. Quy tắc chẩn đoán quan trọng nhất là gì?**  
**Cùng test, cùng runtime đã được xác minh, cùng dữ liệu có kiểm soát; đọc lỗi đầu tiên và cô lập từng biến.** Không thay bằng retry, sleep, reset hoặc bỏ assertions.

**Kết luận:** Test Java/Mockito cho kết quả khác giữa IDE, Gradle và CI thường do **runner, JDK, dependency graph, strictness, lifecycle, shared state, OS hoặc thời điểm thực thi**. Hãy bắt đầu từ việc xác nhận test đã thật sự chạy, tái hiện với Gradle Wrapper, xác định JDK của test worker, xem resolved Mockito/JUnit/Byte Buddy, rồi điều tra input/fixture/timing. Dùng `Clock`, `UuidSource`, `Executor`, mock hoặc fake đúng ranh giới để **SUT thật** chạy xác định, assert kết quả và verify hiệu ứng quan trọng. Mục tiêu là một regression test **tái lập được ở mọi môi trường được hỗ trợ và đủ bền vững khi refactor**, không chỉ một lần CI báo xanh.
