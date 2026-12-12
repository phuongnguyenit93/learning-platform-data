# Chạy riêng một test bằng IDE, dòng lệnh hoặc CI

> **Chương:** JUnit và build  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Phạm vi:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để bộ test ổn định trong CI.

Khi một integration test thất bại, lập trình viên thường muốn chạy lại **đúng test đó** thay vì chạy cả bộ test hàng phút hoặc hàng giờ. Thao tác chọn test phải giữ nguyên điều quan trọng: **cùng test engine, cấu hình Spring, dependency thực, dữ liệu fixture và assertion**. Nếu IDE chạy một đường nhưng CI chạy đường khác, kết quả xanh trên máy cá nhân có thể không giúp xác nhận lỗi đã được khắc phục.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt chọn **test method**, **test class**, **test task** và **test suite**; giải thích mức độ cô lập mà mỗi cách đem lại.
2. Chạy một JUnit 5 test trong IDE, Maven Surefire, Maven Failsafe và Gradle; hiểu tên test và task ảnh hưởng đến **discovery** thế nào.
3. Tái hiện đúng một integration test Spring Boot + PostgreSQL Testcontainers từ local tới CI bằng build wrapper của dự án.
4. Đọc kết quả và xác nhận test thực sự được chạy, không phải bị skip, không tìm thấy hoặc chạy sai task.
5. Chẩn đoán sự khác biệt IDE/CLI/CI về JDK, working directory, active profile, port, Docker runtime, environment variables, parallelism và Spring context.
6. Thiết kế test có fixture, transaction và cleanup độc lập, để việc chạy riêng không che giấu lỗi phụ thuộc thứ tự hoặc tài nguyên dùng chung.

## 1. “Chạy riêng một test” thực sự có nghĩa gì?

Một test JUnit có thể được chọn ở nhiều mức:

| Mức chọn | Ví dụ | Thực tế thường được thực thi | Dùng khi nào |
|---|---|---|---|
| **Method** | `OrderApiIT.createsOrder()` | Method được chọn và lifecycle `@BeforeEach`, `@AfterEach`, `@BeforeAll`, extension/container tương ứng | Điều tra một failure path cụ thể |
| **Class** | `OrderApiIT` | Các test methods được discovery trong class; có thể gồm nested/parameterized tests | Xác minh toàn bộ hành vi của một boundary |
| **Filter theo tên/tag** | `*Order*IT` hoặc `@Tag("integration")` | Tập test khớp pattern/tag theo engine/build tool | Chạy nhóm integration tests nhỏ |
| **Build test task** | Gradle `test`/`integrationTest`, Maven Surefire/Failsafe | Tập test do task/plugin và includes/excludes quyết định | Kiểm chứng một tầng test |
| **Lifecycle/pipeline** | Maven `verify`, Gradle `check`, CI workflow | Có thể chạy nhiều task, test suite và bước bổ sung | Kiểm chứng trước merge/release |

Chạy một **method** không có nghĩa chỉ có một dòng Java được thực thi: JUnit extension, Spring context, `@BeforeAll`, database migration và Testcontainers startup vẫn có thể chạy. Đó là tiền điều kiện cần cho method. Ngược lại, chạy build `verify` với filter Failsafe chọn một class **không nhất thiết loại bỏ các unit tests** ở Surefire.

Một nguyên tắc thực hành:

> Chọn **phạm vi nhỏ nhất tái hiện đúng lỗi**; sau khi sửa, chạy lại **tầng kiểm thử liên quan** và các checks thích hợp trước khi merge.

### Ví dụ kịch bản

Ứng dụng đặt hàng có luồng:

```mermaid
flowchart LR
    C["TestRestTemplate"] -->|"POST /orders"| API["Orders API"]
    API --> S["OrderService"]
    S --> DB[("PostgreSQL Testcontainers")]
    S --> OUT[("Outbox table")]
    OUT -.-> PUB["Outbox publisher"]
    PUB -.-> K[("Kafka")]
```

Test `OrderApiIT.createsOrderAndOutbox()` gửi HTTP thật tới Spring Boot `RANDOM_PORT`, xác nhận response `201`, sau đó đọc hai bảng PostgreSQL bằng JDBC. Khi method lỗi, có thể chạy riêng nó để điều tra transaction hoặc migration mà không chạy các bài Kafka consumer khác.

**Giới hạn:** test này chỉ chứng minh DB/outbox trên luồng đã chọn; không tự chứng minh event được publish lên Kafka nếu broker chưa thuộc ranh giới của test.

## 2. Trước khi chọn test: xác định bộ công cụ đang dùng

Bạn cần biết tối thiểu:

- **JUnit Platform/Jupiter:** method có `@Test`, `@ParameterizedTest` hay `@TestFactory`? Test engine nào được cấu hình?
- **Công cụ build:** Maven hay Gradle? Nên dùng wrapper `mvnw`/`gradlew` được dự án cung cấp để giảm sai lệch bản build.
- **Cách phân nhóm:** Maven Surefire cho unit tests và Failsafe cho integration tests, hay Gradle `test` và một task `integrationTest` riêng?
- **Tên đầy đủ:** ví dụ `com.example.orders.OrderApiIT`, method `createsOrderAndOutbox`.
- **Cơ sở hạ tầng:** test có cần Docker/Testcontainers, HTTP stub, broker, schema migration hay credentials test không?
- **Profile/configuration:** `application-test.yml`, `@ActiveProfiles("test")`, system property hoặc environment variables nào là một phần hợp đồng test?

Tên `OrderApiIT` **không tự buộc** Maven/Gradle chạy test trong “integration mode”. Việc discovery phụ thuộc includes/excludes của test task/plugin. Một project có thể chạy `*IT` trong cùng task `test`, hoặc trong task chuyên biệt. Đừng đoán chỉ từ hậu tố file.

### Maven và Gradle khác nhau ở tầng chọn test

| Câu hỏi | Maven | Gradle |
|---|---|---|
| Công cụ thực thi JUnit thông dụng | Maven Surefire / Failsafe | Task kiểu `Test` |
| Unit test mặc định | Surefire tại pha `test` | `test`, thường gắn với source set `test` |
| Integration test riêng | Failsafe gắn `integration-test` và `verify` khi được cấu hình | Task `integrationTest` nếu dự án tạo/cấu hình |
| Chọn một class/method | `-Dtest=Class#method` hoặc `-Dit.test=Class#method` | `--tests "package.Class.method"` |
| Lọc theo tag | Plugin/platform configuration | JUnit Platform `includeTags`/`excludeTags` trên task |
| Báo cáo thông dụng | `target/surefire-reports` hoặc `target/failsafe-reports` | `build/test-results/<task>` và `build/reports/tests/<task>` |

Những đường dẫn báo cáo là **mặc định thường gặp**, có thể bị build script thay đổi.

## 3. Ví dụ JUnit 5 integration test để chọn chạy riêng

Giả sử ứng dụng Spring Boot có `POST /orders` nhận `requestId`, `customerId`, `sku`, `quantity` và trả JSON có `orderId`; migration tạo `orders` và `outbox_events`. Bài test sau đi từ HTTP vào ứng dụng và dùng PostgreSQL thật.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDb(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndOutbox() {
        String requestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "requestId", requestId,
            "customerId", "customer-001",
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        Integer orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND request_id = ?",
            Integer.class, orderId, requestId);
        Integer events = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = ?",
            Integer.class, orderId, "OrderCreated");

        assertThat(orders).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }
}
```

**Điều kiện áp dụng:** đây là mẫu giảng dạy, không phải test đã được chạy trên repository của người học. Cần ứng dụng thật, migrations, fixture SKU hợp lệ, dependencies Spring Boot Test/JDBC, JUnit Jupiter, AssertJ, Testcontainers và container runtime. Nếu service gọi Inventory API, hãy dựng HTTP stub phù hợp để luồng không lệch mục tiêu. Cổng HTTP và PostgreSQL đều được cấp phát động.

### Điều gì phải tiếp tục đúng khi chỉ chạy một method?

1. Testcontainers extension khởi động PostgreSQL theo lifecycle khai báo.
2. Spring TestContext tạo application context, lấy JDBC URL từ container và thực thi migrations theo cấu hình.
3. `TestRestTemplate` gửi request thật tới cổng Spring Boot đang lắng nghe.
4. Fixture/`requestId` không phụ thuộc vào một test method khác đã chạy trước.
5. Assertions kiểm tra response và row đã commit. Không chỉ assert `orderId` do một mock trả về.

**Không nên** khắc phục lỗi khi chạy riêng bằng cách bỏ `@Testcontainers` hoặc mock repository: kết quả sau đó sẽ kiểm chứng một ranh giới khác. Nếu test chỉ xanh khi class khác đã seed SKU trước, đó là dấu hiệu phụ thuộc thứ tự cần sửa bằng fixture rõ ràng.

## 4. Chạy một test trong IDE

### IntelliJ IDEA

1. Mở class `OrderApiIT` trong `src/test/java` hoặc `src/integrationTest/java` tùy cách dự án tổ chức.
2. Bấm biểu tượng **Run** tại lề cạnh method `createsOrderAndOutbox` để chạy riêng method, hoặc cạnh tên class để chạy toàn class.
3. Chọn **Run** hoặc **Debug**; Debug đặt breakpoint tại chỗ cần kiểm tra HTTP, transaction hoặc fixture.
4. Trong cửa sổ kết quả, xác nhận cây test hiển thị method thực sự được chạy; đọc stack trace, stdout/stderr và thông tin Spring/Testcontainers startup.
5. Khi muốn so sánh với CI, kiểm tra mục **Build and run using / Run tests using** hoặc thiết lập tương đương: IDE chạy qua IntelliJ test runner hay **ủy quyền cho Gradle**. Hai chế độ có thể sử dụng khác task, classpath, JVM arguments hoặc cấu hình từ build script.

Giao diện và tên menu có thể thay đổi theo phiên bản IDE. Điểm cần giữ là **phương thức JUnit được chọn, test runner và runtime configuration**.

### Eclipse và các IDE khác

Trong Eclipse với hỗ trợ JUnit 5, chọn class hoặc method rồi **Run As → JUnit Test**; xác minh danh sách test và failure trace. Trong VS Code với extension hỗ trợ Java Testing, chọn biểu tượng chạy/debug bên cạnh test hoặc trong Test Explorer. Các IDE khác cũng theo nguyên tắc tương tự.

### Vì sao IDE xanh còn CLI đỏ?

| Sai lệch | Biểu hiện | Cách đối chiếu |
|---|---|---|
| IDE dùng JDK khác build tool | Lỗi bytecode, dependency hoặc behavior khác | Kiểm tra JDK của project, IDE test runner và toolchain CI |
| IDE runner khác Gradle/Maven | Test discovery/tag/property khác | Chạy cùng build task từ terminal hoặc delegate test cho build tool |
| Working directory khác | Không đọc được fixture path tương đối | Dùng classpath resource hoặc path rõ ràng; so working directory |
| Active profile/env khác | Gọi DB thật hoặc stub URL sai | Kiểm tra `@ActiveProfiles`, env vars và properties |
| Docker chỉ chạy ở máy cá nhân | CI không khởi động được Testcontainers | Kiểm tra container runtime, daemon, permission và network |
| Test class đang dùng state cũ | IDE Run PASS, clean CLI FAIL | Xóa phụ thuộc order; quản lý fixture/context/container lifecycle |
| IDE bỏ qua task tạo resource | Missing migration/schema/event fixture | Xác minh cách build tạo test resources và classpath |

Nếu nghi ngờ sai lệch, **lấy lệnh CLI từ chính build tool** làm đường tái hiện chuẩn, rồi xem IDE có đang chạy tương đương hay không.

## 5. Maven Surefire: chọn unit test hoặc test trên pha `test`

Maven Surefire thường thực thi test ở pha `test`. Các mẫu tên mặc định thường bao gồm `Test*`, `*Test`, `*Tests` và `*TestCase`; project có thể cấu hình khác. Ví dụ có class `OrderServiceTest` và method `rejectsNegativeQuantity`.

**Linux/macOS (hoặc shell hỗ trợ wrapper Unix):**

```bash
./mvnw -Dtest=OrderServiceTest test
./mvnw "-Dtest=OrderServiceTest#rejectsNegativeQuantity" test
```

**Windows PowerShell:**

```powershell
.\mvnw.cmd "-Dtest=OrderServiceTest#rejectsNegativeQuantity" test
```

Ở các lệnh trên:

- `-Dtest=Class` yêu cầu Surefire chọn class.
- `-Dtest=Class#method` lọc tới method. Dấu `#` và wildcard/pattern nên được quote khi shell có thể xử lý chúng đặc biệt.
- `test` là Maven lifecycle phase; các pha cần thiết trước đó (như compile/test-compile) có thể được thực thi.
- Nếu project dùng Surefire cho cả `*IT`, có thể chọn tên tương ứng bằng `-Dtest=OrderApiIT`; nếu `*IT` được chuyển sang Failsafe thì xem mục tiếp theo.

### Kết quả phải được xác minh

Sau lệnh chạy, đọc thông tin kiểu **Tests run / Failures / Errors / Skipped** và báo cáo trong `target/surefire-reports`. Một lệnh kết thúc exit code 0 nhưng báo **0 tests executed** chưa phải bằng chứng test đã PASS. Nếu filter không khớp, cách Surefire xử lý không tìm thấy test phụ thuộc version và cấu hình (có thể fail với thông báo không test nào khớp).

**Đừng dùng `-DskipTests` hoặc `-Dmaven.test.skip=true`** trong một lệnh mà mục tiêu là xác minh test: các lựa chọn đó có thể làm test không chạy. Không lấy một build “SUCCESS” do skip làm bằng chứng sửa lỗi.

## 6. Maven Failsafe: chọn integration test đúng lifecycle

Nhiều dự án tách integration tests thành `*IT` hoặc `IT*` và dùng Maven Failsafe. Các mẫu tên thường gặp của Failsafe là `IT*`, `*IT` và `*ITCase`, nhưng dự án có thể thay đổi. Failsafe thường được cấu hình chạy hai goal:

- `failsafe:integration-test` thực thi integration tests trong pha `integration-test`.
- `failsafe:verify` kiểm tra kết quả và làm build thất bại thích hợp trong pha `verify`.

**Chỉ chọn class `OrderApiIT` ở Failsafe:**

```bash
./mvnw "-Dit.test=OrderApiIT" verify
```

**Chọn method `createsOrderAndOutbox`:**

```bash
./mvnw "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

**Windows PowerShell:**

```powershell
.\mvnw.cmd "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

Các lệnh này chỉ có tác dụng như dự kiến **nếu Failsafe plugin đã được cấu hình và bind vào lifecycle** trong build. Mặc định một dự án Maven không nhất thiết có Failsafe integration-test execution. Đọc log để xem goal nào thực sự chạy.

### Phân biệt `-Dtest` với `-Dit.test`

| Tham số | Plugin mục tiêu | Tình huống |
|---|---|---|
| `-Dtest=OrderServiceTest` | Surefire | Chọn test do Surefire thực thi |
| `-Dtest=OrderApiIT` | Surefire | Có thể chạy class IT qua Surefire theo filter nếu cấu hình/classpath phù hợp; **không mặc nhiên là Failsafe** |
| `-Dit.test=OrderApiIT` | Failsafe | Chọn integration test khi plugin được cấu hình |
| `-Dit.test=OrderApiIT#createsOrderAndOutbox` | Failsafe | Chọn riêng method integration test |

**Lưu ý quan trọng:** `mvn verify` chạy toàn bộ lifecycle tới `verify`. Dù `-Dit.test` lọc Failsafe còn một method, Maven vẫn có thể chạy **unit tests của Surefire và các plugin khác** trong những pha trước. Vì vậy “chọn một integration test ở Failsafe” không luôn đồng nghĩa “chỉ một test duy nhất trong toàn lệnh build”. Nếu thực sự cần bỏ các test khác, phải dùng cấu hình/profile có chủ đích cho từng plugin; không đặt một cờ skip chung vô tình làm bỏ luôn integration test đang cần chạy.

Sau khi chạy, xem báo cáo `target/failsafe-reports` và xác minh method được liệt kê với trạng thái PASS/FAIL thực tế. Tránh chạy riêng goal `failsafe:integration-test` rồi bỏ qua bước verify khi muốn kết quả CI phản ánh đầy đủ failure.

## 7. Gradle: chạy riêng class và method bằng `--tests`

Gradle dùng task kiểu `Test` để thực thi JUnit. Dự án Java thường có task `test`; nếu tách source set integration tests thì có thể có task `integrationTest` do nhóm phát triển khai báo.

**Linux/macOS:**

```bash
# Một class thuộc task test:
./gradlew test --tests "com.example.orders.OrderServiceTest"

# Một method thuộc task test:
./gradlew test --tests "com.example.orders.OrderServiceTest.rejectsNegativeQuantity"

# Nếu dự án đã có task integrationTest:
./gradlew integrationTest --tests "com.example.orders.OrderApiIT"

# Một method integration test:
./gradlew integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

**Windows PowerShell:**

```powershell
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest.rejectsNegativeQuantity"
.\gradlew.bat integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

`--tests` là **test-name filter của task kiểu `Test`**. Nó không tự bổ sung `OrderApiIT` vào classpath nếu class đang ở source set khác; lệnh chỉ hoạt động khi class đã được compile và thuộc task đang chạy.

### Cấu hình JUnit Platform tối thiểu

Với dự án Gradle dùng Kotlin DSL, test task cần được cấu hình để chạy JUnit Jupiter:

```kotlin
tasks.test {
    useJUnitPlatform()
}
```

Nếu đã có source set tên `integrationTest`, task tương ứng có thể được khai báo theo kiểu:

```kotlin
// Giả định sourceSets["integrationTest"] đã được cấu hình trước đó.
tasks.register<Test>("integrationTest") {
    group = "verification"
    description = "Run integration tests"

    testClassesDirs = sourceSets["integrationTest"].output.classesDirs
    classpath = sourceSets["integrationTest"].runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}
```

Đây là **mảnh cấu hình minh họa**, chưa phải build script hoàn chỉnh: source set, configurations/dependencies và classpath của `integrationTest` phải được tạo trước, nếu không Gradle sẽ báo thiếu source set. `shouldRunAfter` chỉ quyết định thứ tự **nếu cả hai task được chọn**; nó không buộc `test` chạy trước `integrationTest`. Khi cần Gradle `check` luôn bao gồm integration tests, dự án phải cấu hình dependency của `check` tương ứng.

### Xác minh thật sự đã chạy test

- Đọc output của task: `> Task :integrationTest` và số test/failures được ghi trong báo cáo.
- Mở `build/test-results/integrationTest` hoặc `build/reports/tests/integrationTest` theo cấu hình dự án.
- Nếu Gradle báo **No tests found for given includes**, hãy kiểm tra package, tên class/method, source set, task và engine. Đừng chỉ sửa wildcard để khiến lệnh kết thúc xanh mà không biết đã chạy gì.
- Gradle có thể báo `UP-TO-DATE` hoặc lấy kết quả từ cache khi inputs/outputs không đổi; khi **cần thực thi lại để tái hiện lỗi thời gian chạy**, có thể dùng `--rerun-tasks` trên task được chọn. Lưu ý cờ này có thể khiến các task phụ thuộc cũng chạy lại và tăng chi phí.

Ví dụ tái hiện một bài đã chạy trước:

```bash
./gradlew integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox" --rerun-tasks
```

Không dùng `--rerun-tasks` như cách chữa test flaky. Nếu test chỉ pass trên lần retry, phải phân tích fixture, race, timeout hoặc trạng thái của dependency.

## 8. Multi-module build: chọn đúng module và đúng task

Trong dự án lớn, `OrderApiIT` có thể thuộc module `orders-service`, còn command được chạy ở root repository. Việc chọn đúng **tên test nhưng sai module** có thể khiến báo cáo 0 tests hoặc báo không tìm thấy class.

### Maven multi-module

Ví dụ root project có Maven module với artifactId `orders-service`:

```bash
./mvnw -pl :orders-service "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

`-pl` chọn module; `-am` có thể kéo theo các module phụ thuộc cần build từ source, nhưng khi đó filter/plugin execution có thể áp dụng đến các module khác và phát sinh lỗi “không tìm thấy test” ở module không chứa class. Chỉ thêm `-am` khi cần, và cân nhắc cách dự án xử lý filter ở các module phụ thuộc.

```bash
# Dùng khi các module phụ thuộc cần được build cùng;
# kiểm tra cấu hình plugin và báo cáo ở từng module.
./mvnw -pl :orders-service -am "-Dit.test=OrderApiIT" verify
```

**Chú ý:** Failsafe phải được cấu hình trong module liên quan; Maven `verify` vẫn có thể chạy Surefire cùng các bước khác theo lifecycle. Đường dẫn báo cáo thường nằm dưới thư mục riêng của `orders-service`, không nhất thiết ở root.

### Gradle multi-project

Nếu module có path `:orders-service` và đã có task `integrationTest`:

```bash
./gradlew :orders-service:integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

Prefix `:orders-service:` chọn task của đúng project. Dự án dùng path hoặc module name khác cần thay tương ứng. Đừng chạy `:orders-service:test` rồi nghĩ nó tự chứa các tests ở `src/integrationTest/java` nếu dự án đã tách source set.

### Quy tắc tránh lệnh “đúng cú pháp nhưng sai kết quả”

1. Xác định class nằm ở module/source set nào.
2. Xác định task/plugin thực thi source set đó.
3. Chọn method bằng đúng cú pháp của task/plugin.
4. Đọc báo cáo thực thi để xác nhận test **được phát hiện và chạy**.
5. Nếu build pipeline yêu cầu thêm migration/stub initialization, bảo đảm task có dependencies và environment thích hợp.

## 9. Một method trong JUnit 5 chưa chắc tương ứng một lượt thực thi

Test engine quyết định cách các test cases được phát hiện và chạy. Vì thế “lọc theo tên method” cần được hiểu theo loại test.

| Loại JUnit 5 | Ví dụ | Khi chọn method |
|---|---|---|
| `@Test` thông thường | `createsOrderAndOutbox()` | Thông thường là một test invocation |
| `@ParameterizedTest` | `rejectsInvalidQuantity(int quantity)` | Có thể chạy **nhiều invocations** theo các arguments của method |
| `@RepeatedTest` | `createsOrderRepeatedly()` | Method được lặp theo số lần cấu hình |
| `@TestFactory` | `dynamicOrderTests()` | Tạo các dynamic tests ở runtime; cách lọc case cụ thể khác test method tĩnh |
| `@Nested` | `OrderApiIT.InvalidRequests.rejects...` | Tên hiển thị, tên class JVM và cú pháp lọc nested có thể khác nhau |
| `@Disabled` / assumptions | Test bị vô hiệu hóa hoặc aborted | Có thể xuất hiện trong báo cáo mà không thực thi assertion mong muốn |

Ví dụ:

```java
@ParameterizedTest
@ValueSource(ints = {0, -1, 1000})
void rejectsInvalidQuantity(int quantity) {
    // Mỗi giá trị sinh một invocation của cùng method.
}
```

Chạy filter theo `rejectsInvalidQuantity` thường chọn **method với toàn bộ các invocation** được JUnit cung cấp; không mặc định chỉ chọn dữ liệu đầu tiên. IDE có thể hỗ trợ chạy lại một invocation qua cây test, còn CLI/build tool có thể có giới hạn khác theo phiên bản engine.

### Filter theo tag là chuyện khác filter theo tên

`@Tag("integration")` là metadata để chọn **một tập** test:

```java
@Tag("integration")
class OrderApiIT {
    @Test
    void createsOrderAndOutbox() { /* ... */ }
}
```

Ví dụ Gradle Kotlin DSL:

```kotlin
tasks.test {
    useJUnitPlatform {
        includeTags("integration")
    }
}
```

Với Maven Surefire/Failsafe, việc lọc tags có thể được cấu hình bằng các tham số nhóm của JUnit Platform (chẳng hạn `groups`) tùy plugin/version. Một tag không chọn chính xác một method nếu nhiều tests cùng tag; còn `-Dtest`/`--tests` chọn theo **tên**, nhưng vẫn chịu các bộ lọc đã cấu hình khác.

## 10. CI: chạy đúng test và ghi nhận kết quả có bằng chứng

Mục tiêu chạy một integration test trên CI thường là tái hiện một failure nhanh hoặc kiểm tra thay đổi tập trung. Cần bảo đảm điều kiện runtime gần với build chuẩn:

- Checkout **đúng commit** đang được đánh giá.
- JDK/toolchain, Maven/Gradle wrapper, dependencies và test profiles nhất quán.
- Container runtime khả dụng nếu dùng Testcontainers; không bỏ qua PostgreSQL/Kafka thực chỉ vì CI không có Docker.
- Test runner có quyền tạo container/network, tải image (hoặc dùng image cache phù hợp) và truy cập port động.
- Dữ liệu fixture/namespace riêng cho CI job, tránh va chạm với pipeline khác.
- Báo cáo JUnit và log container được thu thập khi thất bại để xác nhận nguyên nhân.

### Ví dụ GitHub Actions: chạy một Failsafe integration test

```yaml
name: Focused integration test
on:
  workflow_dispatch:

jobs:
  order-api-it:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
      - name: Run selected integration method
        run: ./mvnw -B "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

**Đây là mẫu workflow**, không khẳng định dự án có GitHub Actions, Java 21, Maven wrapper hoặc Failsafe. Phải điều chỉnh phiên bản JDK, build command và Maven plugin theo dự án. Nếu dùng self-hosted runner, xác nhận có container runtime tương thích và quyền sử dụng Docker/Testcontainers.

Lưu ý `verify` có thể chạy unit tests và các goal khác của Maven trước Failsafe. Workflow trên **lọc integration test mục tiêu**, không bảo đảm chỉ một test chạy trên toàn bộ pipeline nếu các plugin khác còn hoạt động.

### Nếu dự án dùng Gradle với task integrationTest

Thay bước chạy bằng:

```yaml
- name: Run selected Gradle integration method
  run: ./gradlew --no-daemon integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

Lệnh chỉ đúng nếu dự án có task `integrationTest` chứa class này. `--no-daemon` giúp giới hạn daemon tồn tại sau CI step; các chính sách build cache, container và memory cần theo cấu hình dự án.

### Định nghĩa kết quả CI đủ chặt

Một run chỉ có thể được xem là **đã kiểm thử** khi:

1. Đúng commit và đúng module/task/plugin đã chạy.
2. Báo cáo xác nhận test được chọn **đã thực thi**, không bị skip/disabled hoặc không match.
3. Exit code/CI status phản ánh failures và errors thật.
4. Bằng chứng assertion đi qua ranh giới tích hợp cần kiểm chứng.
5. Logs/reports được giữ đủ để phân tích khi thất bại.

**Không dùng** `continue-on-error: true`, `--continue` hoặc cơ chế bỏ qua failure để tạo trạng thái xanh nếu mục tiêu là gate chất lượng. Có thể dùng cơ chế thu thập báo cáo riêng luôn chạy, nhưng không biến test fail thành job PASS mà không có quyết định kỹ thuật rõ ràng.

## 11. Tái hiện lỗi local và CI theo một quy trình

```mermaid
flowchart TD
    A["CI báo test method fail"] --> B["Xác nhận module, task, test name, commit"]
    B --> C["Chạy cùng command trong terminal local"]
    C --> D{"Lỗi tái hiện?"}
    D -->|Có| E["Thu log + xác định fixture/dependency/transaction"]
    D -->|Không| F["So JDK, profile, Docker, timing, concurrency, env"]
    E --> G["Sửa nguyên nhân rồi chạy lại test mục tiêu"]
    F --> G
    G --> H["Chạy class/task/suite liên quan"]
    H --> I["CI chính thức xác nhận và lưu báo cáo"]
```

**Quy trình gợi ý:**

1. Từ báo cáo thất bại, ghi lại **fully qualified class name**, method, build tool/task, commit và loại exception.
2. Đọc đúng lệnh tương đương trên hệ điều hành đang dùng; ưu tiên wrapper của dự án.
3. Chạy method với cùng Spring profiles, DB/Kafka container và các environment variables cần thiết.
4. Nếu khác biệt, kiểm tra log Testcontainers image/version, Docker host, network, port động, migration, HTTP stub và quyền file.
5. Sửa bug, fixture hoặc cấu hình nhưng **không hạ phạm vi thật** chỉ để được PASS.
6. Chạy lại method rồi class/task tương ứng; cuối cùng để CI pipeline chuẩn đánh giá.

Một lần chạy riêng xanh **không xóa được nguy cơ** integration test chỉ lỗi dưới concurrent execution. Nếu CI fail mà local pass liên tục, hãy kiểm tra test isolation và chạy lại trong điều kiện song song đại diện, thay vì kết luận “CI bị lỗi” không có bằng chứng.

## 12. Chẩn đoán lỗi khi chọn và chạy một test

### Nhóm A — Không tìm thấy test

| Triệu chứng | Kiểm tra trước tiên | Cách xử lý |
|---|---|---|
| Maven Surefire báo không có test nào khớp | `-Dtest`, tên class/method, module | Xác nhận package/class; chọn đúng module/plugin |
| Failsafe không thấy `OrderApiIT` | `-Dit.test`, Failsafe có được bind vào lifecycle? | Kiểm tra configuration và report trong `failsafe-reports` |
| Gradle `No tests found for given includes` | `--tests` có trỏ đúng task/source set? | Chọn `integrationTest` nếu class không thuộc `test` |
| Method đã đổi tên | Command dùng tên cũ | Lấy tên method thật từ source/test report |
| JUnit 5 test không được discovery | JUnit Jupiter engine, `useJUnitPlatform()`, test runtime dependencies | Khôi phục engine/config đúng với build |
| Test bị `@Disabled` hoặc điều kiện bỏ qua | Báo cáo skipped/aborted và annotations | Đọc lý do skip, không báo PASS giả |
| Báo cáo cho thấy 0 tests | Filter không match, plugin không chạy hoặc test task không có class | Coi là **chưa có bằng chứng kiểm thử** |

Không sửa lỗi “0 tests” bằng cách tùy tiện tắt `failIfNoTests`/`failIfNoSpecifiedTests` để pipeline xanh. Khi thật sự cần cho module phụ thuộc không chứa test, cấu hình phải có phạm vi rõ và vẫn kiểm tra test mục tiêu đã được thực thi ở module chứa nó.

### Nhóm B — Test được tìm thấy nhưng không khởi động được dependency

| Triệu chứng | Khả năng lỗi | Điều tra phù hợp |
|---|---|---|
| `Could not find a valid Docker environment` | CI/IDE không truy cập được container runtime | Kiểm tra Docker daemon, runner, permissions, Testcontainers configuration |
| PostgreSQL `Connection refused` | Container chưa sẵn sàng, URL/port sai hoặc đã dừng | Kiểm tra `getJdbcUrl()`, container lifecycle và Spring context cache |
| `Address already in use` | Test/stub dùng port cố định | `RANDOM_PORT`, dynamic stub port, mapped port Testcontainers |
| Spring context initialization fail | Thiếu property, migration/schema lỗi, bean wiring sai | Đọc **caused by** gốc, profile, migration logs |
| HTTP request timeout | Provider/stub chưa ready hoặc dependency URL sai | Kiểm tra server readiness, endpoint, DNS/network |
| Kafka consumer không thấy event | Topic/group/offset/serializer, listener readiness | Kiểm tra bootstrap, consumer state và event ID |
| CI thiếu file fixture | Working directory/classpath khác | Dùng test resources/classpath hoặc path được cấp rõ |

### Nhóm C — Assertion thất bại hoặc test flaky

- **Chạy class PASS, method FAIL:** fixture ở `@BeforeAll` hoặc test khác? Có static mutable state, dữ liệu seed từ một test khác, Spring context bị cache?
- **Method PASS, cả suite FAIL:** test khác dọn toàn bảng, reset HTTP stub, dùng chung Kafka group, tranh cùng key hoặc chạy song song?
- **Chỉ CI FAIL:** runner chậm, image khác version, DB migration chưa ready, clock/timezone, CPU/memory hoặc quyền Docker?
- **Lúc PASS lúc FAIL:** assertion dùng `Thread.sleep`, kiểm tra chưa commit, thứ tự message không được bảo đảm hoặc có race condition?
- **Sau retry mới PASS:** cần tìm nguyên nhân concurrency/readiness; retry không tự chứng minh tính đúng của sản phẩm.

Khi chẩn đoán, giữ lại **correlation ID**, request/event ID, exception gốc, version image/schema và thông tin về dependency thực đã chạy. Không log password hoặc token.

## 13. Fixture độc lập là điều kiện để chạy riêng đáng tin

Một test có thể được IDE/CLI chọn hoàn toàn chính xác nhưng vẫn **không chạy độc lập** do phụ thuộc dữ liệu của test khác. Ví dụ:

```java
@TestMethodOrder(MethodOrderer.OrderAnnotation.class)
class FragileOrderIT {
    static UUID lastCreatedOrderId;

    @Test
    @Order(1)
    void createOrder() {
        // Tạo order và lưu ID vào static field.
    }

    @Test
    @Order(2)
    void publishOrderEvent() {
        // Sai thiết kế nếu phụ thuộc lastCreatedOrderId của test 1.
    }
}
```

Khi chạy riêng `publishOrderEvent`, `lastCreatedOrderId` có thể null. Dù cả class PASS tuần tự, hai test này không độc lập. `@TestMethodOrder` hữu ích trong những trường hợp test workflow theo thứ tự được thiết kế có chủ đích, nhưng **không nên dùng để che phụ thuộc fixture** giữa các test mà lẽ ra phải độc lập.

### Thiết kế lại Given–When–Then

**Kịch bản tạo đơn:**

```text
Given: SKU hợp lệ được seed riêng, requestId = UUID mới
When:  POST /orders qua HTTP
Then:  201 + một order và một outbox row theo requestId
```

**Kịch bản publish event:**

```text
Given: một outbox event chưa gửi, được tạo riêng cho scenario
When:  kích hoạt publisher qua điểm vào được hỗ trợ
Then:  broker nhận event có eventId đúng, outbox cập nhật đúng trạng thái
```

Kịch bản thứ hai tự chuẩn bị một event chưa gửi, không cần giả định method “createOrder” đã chạy trước. Nếu mục tiêu là kiểm tra **toàn luồng** tạo order → publish → consume, viết một integration/E2E scenario khác kích hoạt đầy đủ chuỗi thay vì nối state giữa các test độc lập.

### Dữ liệu phải cô lập theo phạm vi thực thi

| Tài nguyên | Cách cô lập | Điều không nên làm |
|---|---|---|
| DB rows | `requestId` riêng, schema/container riêng khi cần | `TRUNCATE` bảng dùng chung giữa các tests song song |
| Product/fixture | Seed sản phẩm riêng hoặc reference data bất biến | Đổi trạng thái SKU mà test khác cùng dùng |
| Kafka event | `eventId` riêng, topic/group phù hợp | Dùng chung `eventId` giữa các scenarios |
| HTTP stub | Dynamic port, reset mapping có kiểm soát | Reset global stub trong khi test khác còn sử dụng |
| File | JUnit `@TempDir`, tên file theo scenario | Hard-code `/tmp/order.json` |
| Spring context | Test profile và lifecycle consistent | Cache context trỏ tới container đã stop |

### Transaction và HTTP server thread

Với Spring TestContext, `@Transactional` trên test method thường tạo transaction trong **test thread** và rollback khi test hoàn tất. Nhưng một HTTP request qua `@SpringBootTest(RANDOM_PORT)` chạy ở server thread có transaction riêng và có thể **commit độc lập**. Vì vậy rollback của test method **không xóa order đã commit qua HTTP**.

Khi chạy riêng method lần thứ hai, dữ liệu cũ có thể còn tồn tại nếu không dùng key riêng hoặc cleanup phù hợp. Ví dụ `requestId = "test-order"` cố định dễ gây `409 Conflict` vì unique constraint ở lần chạy lại. Sử dụng UUID cho các scenarios bình thường; khi kiểm tra idempotency thì **giữ cùng ID trong các request của cùng scenario** nhưng tạo ID mới giữa các scenarios.

### Testcontainers và Spring context cache

`static @Container` có thể được JUnit Testcontainers extension stop sau class, trong khi Spring TestContext cache context giữa các classes. Nếu context được tái sử dụng với `spring.datasource.url` trỏ tới container đã dừng, bài chạy riêng có thể PASS nhưng chạy cả suite lại FAIL. Hãy đồng bộ vòng đời container với application context hoặc chủ động hủy context có lý do; tránh tạo lại toàn bộ context không cần thiết.

## 14. Đọc kết quả test đúng: PASS khác với “BUILD SUCCESS”

Đối với một integration test đã chọn, báo cáo nên có đủ:

```text
Build revision: abc123
Module/task: orders-service / Failsafe
Selected test: com.example.orders.OrderApiIT#createsOrderAndOutbox
Discovered: 1 method
Executed: 1 method
Passed: 1
Failed: 0
Errors: 0
Skipped: 0
Runtime: JDK ... / PostgreSQL image ... / Spring profile test
Evidence: HTTP 201 + orders/outbox rows theo requestId
```

Đây là **mẫu báo cáo**, không phải dữ liệu thực từ CI. Với `@ParameterizedTest`, số executed test invocations có thể lớn hơn số methods. Báo cáo thực tế cần dựa vào output của runner, không tự suy đoán.

Các trạng thái cần phân biệt:

- **PASS:** assertion đã thực thi và không có lỗi, trong ranh giới test đã cấu hình.
- **FAIL:** assertion xác nhận kỳ vọng không đạt.
- **ERROR:** lỗi hạ tầng/setup/exception; vẫn là kết quả kiểm thử không đạt, cần phân loại nguyên nhân.
- **SKIPPED/DISABLED:** test không thực thi hành vi mong muốn; không được cộng như bằng chứng PASS.
- **ABORTED:** assumption hoặc cơ chế runtime dừng test; không đồng nghĩa PASS.
- **NO TESTS:** không có test phù hợp filter hoặc task; phải sửa chọn test/discovery.

Một lệnh `verify` có thể exit code 0 sau khi chạy nhiều goals; một Gradle task có thể báo `UP-TO-DATE`. Vì vậy khi đang điều tra một lỗi cần **chạy lại thật**, đọc test report và cân nhắc chế độ rerun phù hợp thay vì chỉ xem chữ “SUCCESS”.

## 15. Bảng lệnh tham khảo nhanh

Giả sử có hai class: `OrderServiceTest` do Surefire/Gradle `test` chạy, và `com.example.orders.OrderApiIT` do Failsafe/Gradle `integrationTest` chạy. Dự án phải được cấu hình tương ứng.

| Công cụ và mục tiêu | Lệnh Unix/macOS | Lệnh Windows PowerShell |
|---|---|---|
| Maven Surefire — một class | `./mvnw -Dtest=OrderServiceTest test` | `.\mvnw.cmd "-Dtest=OrderServiceTest" test` |
| Maven Surefire — một method | `./mvnw "-Dtest=OrderServiceTest#rejectsNegativeQuantity" test` | `.\mvnw.cmd "-Dtest=OrderServiceTest#rejectsNegativeQuantity" test` |
| Maven Failsafe — một class IT | `./mvnw "-Dit.test=OrderApiIT" verify` | `.\mvnw.cmd "-Dit.test=OrderApiIT" verify` |
| Maven Failsafe — một method IT | `./mvnw "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify` | `.\mvnw.cmd "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify` |
| Gradle test — một class | `./gradlew test --tests "com.example.orders.OrderServiceTest"` | `.\gradlew.bat test --tests "com.example.orders.OrderServiceTest"` |
| Gradle integrationTest — một method | `./gradlew integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"` | `.\gradlew.bat integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"` |

**Hãy kiểm tra đường dẫn wrapper có thật trong dự án.** Nếu không có wrapper, có thể dùng `mvn`/`gradle` được cài sẵn với phiên bản phù hợp, nhưng việc dùng wrapper giúp giảm khác biệt version giữa local và CI. Trong Java multi-module, nhớ chọn module bằng Maven `-pl` hoặc task path Gradle.

## 16. Bài thực hành: tái hiện một lỗi từ CI bằng ba cách

**Bối cảnh:** CI báo `OrderApiIT.createsOrderAndOutbox` thất bại không ổn định với lỗi connection tới PostgreSQL. Test khác `OrderServiceTest.rejectsNegativeQuantity` luôn PASS. Hệ thống dùng Spring Boot, PostgreSQL Testcontainers, Inventory HTTP stub; đội có hai biến thể build: dự án A dùng Maven Failsafe, dự án B dùng Gradle task `integrationTest`.

### Nhiệm vụ

1. Viết thao tác **chạy đúng method IT trong IDE** (IntelliJ hoặc IDE Java khác), kiểm tra run configuration, JDK và Spring profile.
2. Viết lệnh **Maven Failsafe** cho class và method `OrderApiIT`, đồng thời giải thích vì sao `verify` có thể vẫn chạy Surefire unit tests.
3. Viết lệnh **Gradle** chọn method ở task `integrationTest` và giải thích điều gì xảy ra nếu class chỉ nằm trong source set `integrationTest` nhưng người học chạy task `test`.
4. Tạo một bước **CI** chạy riêng method đã chọn và mô tả cách xác nhận **method thật sự executed**. Không được coi output `0 tests` hoặc `SKIPPED` là PASS.
5. Đề xuất các thông tin phải thu thập khi lỗi `Connection refused`: `getJdbcUrl()`, lifecycle container, Spring context cache, image version, startup/readiness và log migration.
6. Thiết kế lại fixture để method chạy **độc lập, lặp lại và song song**: request ID riêng, SKU fixture có trạng thái rõ, dữ liệu DB cleanup đúng scope, HTTP stub dynamic port.
7. Sau khi sửa, mô tả trình tự kiểm chứng: method → class/task liên quan → pipeline CI chuẩn.

### Gợi ý đáp án

**Maven Failsafe:**

```bash
./mvnw "-Dit.test=OrderApiIT#createsOrderAndOutbox" verify
```

**Gradle nếu đã khai báo integrationTest:**

```bash
./gradlew integrationTest --tests "com.example.orders.OrderApiIT.createsOrderAndOutbox"
```

**Điều kiện nghiệm thu:**

| Hạng mục | Bằng chứng cần có |
|---|---|
| Chọn test | Báo cáo đúng class, method và task/plugin |
| Chạy thật | Executed lớn hơn 0, không `SKIPPED`/`DISABLED` |
| Ranh giới tích hợp | HTTP Spring + PostgreSQL thật qua Testcontainers |
| Fixture độc lập | Method không cần class khác chạy trước; ID mới mỗi scenario |
| Độ tin cậy CI | Container sẵn sàng, URL động, không hard-code port hoặc thời gian sleep |
| Hậu kiểm | Method PASS rồi suite liên quan PASS, không đổi thành mock-only test |

## 17. Checklist trước khi kết luận một test chạy riêng thành công

- [ ] Đã xác định đúng module/source set và class/method JUnit 5 cần chạy.
- [ ] Đã chọn đúng plugin/task: Maven Surefire, Maven Failsafe hay Gradle `test`/`integrationTest`.
- [ ] IDE đang dùng JDK, test engine, profile, classpath và test runner phù hợp với CLI/CI.
- [ ] Lệnh dùng wrapper và cú pháp filter đúng; path/tên method chính xác.
- [ ] Log/báo cáo chứng minh **test đã được thực thi**, không phải 0 tests, disabled, skipped hoặc aborted.
- [ ] Spring context khởi tạo đúng; HTTP server dùng `RANDOM_PORT` khi cần.
- [ ] Testcontainers có container runtime, database/messaging image phù hợp và endpoint được truyền động.
- [ ] Fixture không phụ thuộc test khác chạy trước, có ID riêng và cleanup đúng phạm vi.
- [ ] Assertions quan sát HTTP/DB/message thật theo mục tiêu, không chỉ mock calls.
- [ ] Đã hiểu transaction của test thread khác transaction của HTTP server thread.
- [ ] Test bất đồng bộ dùng polling/timeout có giới hạn, không dùng sleep cố định để che timing.
- [ ] Không tắt test, bỏ qua errors hoặc dùng retry vô hạn để tạo kết quả xanh.
- [ ] Sau khi sửa, đã kiểm chứng lại class/task/suite liên quan và pipeline chuẩn.

**Kết luận:** Chạy riêng một test là thao tác **chọn đúng bằng chứng** chứ không chỉ lọc một tên method. IDE giúp điều tra nhanh, Maven/Gradle cung cấp lệnh tái hiện có thể lặp lại, CI kiểm chứng dưới môi trường chung của đội. Muốn kết quả có giá trị, phải giữ nguyên ranh giới tích hợp, fixture, dependency thật và xác nhận test **đã chạy và kiểm tra đúng điều cần chứng minh**.
