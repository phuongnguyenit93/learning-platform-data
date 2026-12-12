# Phát hiện bộ test bị skip hoặc không được công cụ build tìm thấy

## 1. Build xanh có thể che giấu một bộ test chưa từng chạy

`BUILD SUCCESSFUL` của Gradle hoặc `BUILD SUCCESS` của Maven **không tự động chứng minh** rằng các integration test đã thực thi. Nếu tác vụ test không được gọi, class không thuộc source set, engine JUnit không nhận được test, cấu hình tag loại mọi case hoặc annotation vô hiệu hóa toàn bộ suite, build vẫn có thể xanh dù các assertion quan trọng chưa hoạt động.

Hãy hình dung service đặt hàng đổi một cột PostgreSQL làm `OrderRepository` không thể ghi đơn. Nhóm có một class `OrderPersistenceIT` dự kiến phát hiện lỗi qua Spring Boot và Testcontainers. Nhưng CI chỉ gọi Maven Surefire với pattern unit test, trong khi `*IT` thuộc cấu hình Failsafe chưa được kích hoạt. Kết quả: build xanh nhưng **không hề có bằng chứng tích hợp từ class ấy**.

Trong chương **JUnit và build** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, người học cần thiết kế và vận hành các bài kiểm thử xác minh tương tác thật giữa API, service, database, messaging và dependency ngoài. Bên cạnh JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, phải quản lý được **khả năng tìm thấy và thực thi test trên CI**. Một test viết đúng nhưng không được runner phát hiện có giá trị bảo vệ hồi quy bằng không.

### Mục tiêu học tập

- Phân biệt **không được discovery**, **bị lọc**, **bị skip/abort**, **không chạy vì task không được gọi** và **đã thực thi**.
- Nhận biết vai trò JUnit Platform, Jupiter/Vintage engine và điều kiện thực thi.
- Xác định vì sao Gradle không tìm thấy integration test do source set, task, tag hoặc filter.
- Phân biệt Maven Surefire/Failsafe, các quy ước tên `*Test` và `*IT`, các pha `test` và `verify`.
- Đọc kết quả JUnit XML, HTML và task console để phát hiện `0 tests` hoặc toàn bộ tests `skipped`.
- Đặt **CI guard** kiểm tra đúng report, số test không bị skip và danh tính các test bắt buộc.
- Phân biệt “chưa có kết quả kiểm thử” với test thất bại do Docker, Spring context, migration hay assertion.

## 2. Các trạng thái “không fail” có ý nghĩa khác nhau

| Trạng thái | Điều xảy ra trong thực tế | Có bằng chứng sản phẩm đúng không? |
|---|---|---|
| **Task không được gọi** | CI chạy `compileJava` hoặc `test` nhưng không gọi task/plugin tích hợp. | Không, đối với suite không chạy. |
| **Class nằm ngoài source set** | File tồn tại nhưng không được compiler đưa vào test output. | Không. |
| **Không được JUnit discovery** | Có thể đã compile nhưng engine/annotation/pattern không nhận diện test. | Không. |
| **Được discovery nhưng bị filter** | Include/exclude tag, package, class hoặc task filter loại test. | Không, đối với test bị loại. |
| **Được chọn nhưng skipped/aborted** | `@Disabled`, điều kiện môi trường hoặc assumption làm body/assertion không chạy. | Không, đối với test bị skip. |
| **Đã chạy và pass** | Setup, test body và các assertion liên quan hoàn thành. | Có, trong phạm vi assertion thực thi. |
| **Đã chạy và fail/error** | Assertion sai, setup/context/container hỏng hoặc exception. | Có tín hiệu lỗi cần điều tra; không phải “không tìm thấy”. |

Một task Gradle báo `UP-TO-DATE` hoặc `FROM-CACHE` lại là trường hợp khác: build có thể sử dụng **kết quả trước đó**, không nhất thiết đã thực thi bài test mới trong job này. Điều ấy không đồng nghĩa test mang `@Disabled`. Nếu chính sách release yêu cầu chạy IT thật trên một bộ dependency mới, cần một lần chạy mới và report gắn với lần chạy đó.

### Ba mức kiểm soát CI

1. **Task/plugin có được gọi và sinh report không?**
2. **Có ít nhất số lượng test không bị skip theo yêu cầu không?**
3. **Những test quan trọng nhất có xuất hiện và thực thi không?**

Mức 2 không thay mức 3: nếu có 50 test chạy nhưng `OrderPersistenceIT` biến mất do một tag sai, tổng số còn 50 vẫn có thể vượt ngưỡng và CI xanh.

## 3. Chuỗi JUnit discovery từ file Java tới báo cáo

```mermaid
flowchart TD
    A["Test source file"] --> B{"Source set + compile?"}
    B -- "Không" --> X["Không có test class"]
    B -- "Có" --> C{"Gradle task / Maven plugin chạy?"}
    C -- "Không" --> Y["Suite không được gọi"]
    C -- "Có" --> D{"JUnit Platform + engine phù hợp?"}
    D -- "Không" --> Z["Không discovery hoặc lỗi launcher"]
    D -- "Có" --> E{"Test được discover và filter cho phép?"}
    E -- "Không" --> F["Test bị loại khỏi tập thực thi"]
    E -- "Có" --> G{"Disabled / condition / assumption?"}
    G -- "Có" --> H["Skipped hoặc aborted"]
    G -- "Không" --> I["Run setup + test body + assertions"]
    I --> J["JUnit XML/HTML report"]
    H --> J
    J --> K["CI kiểm tra counts + required test IDs"]
```

Đừng đi thẳng vào code của `@Test` khi CI chưa hề đưa class ấy vào test classpath. Khi thấy “không có test”, nên chẩn đoán từ **command CI → source set/compile → plugin/engine → filter → điều kiện → report** theo đúng thứ tự.

## 4. JUnit 5: Platform, engine và annotation

### 4.1. Vai trò các thành phần

**JUnit Platform** đảm nhiệm discovery và launch. **JUnit Jupiter** cung cấp programming model `org.junit.jupiter.api.Test` và engine dành cho JUnit 5. **JUnit Vintage** là engine tùy chọn để chạy test JUnit 3/4 qua Platform.

Một số nguyên nhân test không chạy:

- Source dùng Jupiter `@Test` nhưng task Gradle chưa cấu hình `useJUnitPlatform()` trong stack cần cấu hình đó.
- Runtime classpath thiếu JUnit Jupiter engine hoặc launcher tương thích.
- Dự án còn test JUnit 4 với `org.junit.Test`/`@RunWith` nhưng runner chỉ cấu hình Jupiter và không có Vintage.
- Cấu hình include/exclude theo package hoặc engine đã loại class.
- Một test factory sinh ra **0 dynamic cases**, vì input provider rỗng, dù phương thức tạo dữ liệu được gọi.

Một Jupiter test tối thiểu:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class JUnitDiscoverySmokeTest {
    @Test
    void jupiterEngineFindsThisMethod() {
        assertEquals(4, 2 + 2);
    }
}
```

Class và phương thức Jupiter **không bắt buộc phải public**. Nếu ví dụ tối thiểu không được liệt kê trong report của đúng task, hãy xử lý engine và build discovery trước khi điều tra Testcontainers.

### 4.2. Kiểm tra import đúng

```java
// Jupiter:
import org.junit.jupiter.api.Test;

// JUnit 4 dùng import khác:
// import org.junit.Test;
```

Đừng lẫn “dự án có thư viện JUnit” với “mọi engine cần thiết đều được chạy”. Test JUnit 4 không tự biến thành Jupiter test chỉ vì dự án nâng cấp Gradle hoặc Spring Boot.

JUnit Jupiter còn có `@ParameterizedTest`, `@RepeatedTest`, `@Nested`, `@TestFactory` và `@TestTemplate`. Test có dynamic display name hoặc tham số hóa có thể được xuất ra XML với tên khác tên method Java; điều này quan trọng khi CI kiểm tra danh tính test.

## 5. Phân biệt skip, abort và filter

### 5.1. Vô hiệu hóa bằng `@Disabled`

```java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

class InventoryClientIT {
    @Test
    @Disabled("Đang sửa fixture contract; theo dõi issue IT-42")
    void reservesInventoryThroughHttp() {
        // Body và assertion không chạy.
    }
}
```

JUnit có thể ghi test là **skipped** chứ không phải passed. Ghi lý do disabled có ích nhưng không thay được bằng chứng thực thi; một test bắt buộc bị vô hiệu hóa phải làm CI báo thiếu coverage theo policy.

### 5.2. Điều kiện môi trường

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;

@Tag("integration")
@EnabledIfEnvironmentVariable(
    named = "RUN_INTEGRATION_TESTS", matches = "true"
)
class OrdersDatabaseIT {
    @Test
    void writesPostgres() {
        // Không chạy nếu biến môi trường không khớp.
    }
}
```

Nếu CI quên cấu hình `RUN_INTEGRATION_TESTS=true`, test có thể **được discovery nhưng bị skipped**. Tương tự, `@EnabledOnOs`, `@DisabledOnOs`, `@EnabledIfSystemProperty` và các condition tùy chỉnh đều có thể loại test theo môi trường.

Đối với integration suite bắt buộc, nên điều phối lịch chạy qua task CI rõ ràng; nếu test vẫn có condition, cần kiểm soát rằng **không có required test nào bị skip**.

### 5.3. Assumption

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

class MessagingIT {
    @Test
    void consumesOrderCreated() {
        assumeTrue(Boolean.getBoolean("messaging.ready"));
        // Chưa có bằng chứng về consumer khi assumeTrue là false.
    }
}
```

Khi assumption không đạt, JUnit ghi **aborted**; nhiều XML adapter thể hiện nó là `skipped`. Một test aborted không phải là bằng chứng consumer đã hoạt động.

### 5.4. Gradle/Maven filter loại test khỏi report

Nếu task chỉ `includeTags 'integration'` nhưng class gắn `@Tag("slow")`, test có thể **không xuất hiện trong XML** thay vì xuất hiện với `<skipped/>`. Tương tự, filter theo tên class/package có thể loại toàn bộ test mà không tạo testcase skipped nào.

Vì vậy, kiểm tra “có bao nhiêu skipped” không đủ; cần so sánh với **các test bắt buộc dự kiến**.

### 5.5. Trường hợp Testcontainers thiếu Docker

Testcontainers có tùy chọn `@Testcontainers(disabledWithoutDocker = true)` để bỏ qua test khi Docker không sẵn sàng. Nó có thể hữu ích cho máy phát triển cá nhân, nhưng trong CI bắt buộc xác minh PostgreSQL/Kafka, nó tạo nguy cơ **toàn suite bị skipped mà build vẫn xanh**.

Khi Docker là tiền điều kiện bắt buộc, nên dùng runner hỗ trợ Docker, để lỗi hạ tầng hiển thị rõ và dùng CI guard chặn tình trạng không có testcase thực thi. **Thiếu Docker không phải là một lần kiểm thử tích hợp thành công.**

## 6. Gradle: source set, task, tags và test filter

### 6.1. Không tự có task `integrationTest` chỉ vì có thư mục IT

Java plugin chuẩn thường có source set `test` và task `test`. Một folder `src/integrationTest/java` **không tự** tạo integration test suite. Muốn dùng thư mục ấy phải cấu hình source set hoặc Gradle JVM test suite cùng classpath và task chạy tương ứng.

Một cách khác, với dự án nhỏ, là giữ các test trong `src/test/java` rồi phân tách unit/integration qua tag. Cấu hình Gradle **Groovy DSL** dưới đây minh họa cách đó:

```groovy
plugins {
    id 'java'
}

// Giả sử dependencies test và JUnit Platform/Jupiter
// đã được khai báo phù hợp với Spring Boot và Testcontainers.

tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    group = 'verification'
    description = 'JUnit integration tests'

    dependsOn tasks.named('testClasses')
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
    }
    shouldRunAfter tasks.named('test')
}

tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

**Điều cần xác minh:**

- `test` chỉ chọn nhóm không mang tag integration.
- `integrationTest` chọn nhóm có `@Tag("integration")` trong cùng source set `test`.
- `check` phụ thuộc task integration test.
- CI thực sự gọi `check` hoặc `integrationTest`, không loại task bằng `-x` hoặc condition.
- Nếu không có test mang tag integration, task có thể không chạy case nào: vẫn cần cổng kiểm tra report.

Ví dụ không cấu hình `src/integrationTest/java`; nếu dự án dùng source set riêng, cần một cấu hình khác tương ứng. Đừng ghép cấu hình này với folder riêng rồi cho rằng build sẽ tự tìm tất cả.

### 6.2. Test mang đúng tag

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class OrderPersistenceIT {
    @Test
    void createsOrderAndPersistsIt() {
        // Spring + HTTP + PostgreSQL Testcontainers.
    }
}
```

Tên `*IT` tự nó không khiến Gradle phân loại test vào task `integrationTest` ở mẫu trên. **Tag và cấu hình task** quyết định điều đó.

### 6.3. Lệnh chạy trên Windows

```powershell
# Chạy unit tests theo task test:
.\gradlew.bat test --info

# Chạy integration test task đã khai báo:
.\gradlew.bat integrationTest --info

# Kiểm tra discovery của một class:
.\gradlew.bat integrationTest --tests "*OrderPersistenceIT" --rerun-tasks --info

# Kiểm tra vòng verification đã nối dependency:
.\gradlew.bat check --info
```

Nếu `integrationTest` chưa được định nghĩa, Gradle phải báo không tìm thấy task; nó không tự động phát hiện `*IT`. Thực hành trên là ví dụ tài liệu, không phải yêu cầu chạy build trong bước biên soạn bài học.

### 6.4. Ý nghĩa trạng thái task

| Tín hiệu Gradle | Cách hiểu đúng | Bước tiếp theo |
|---|---|---|
| `NO-SOURCE` | Task không có test source/classes phù hợp. | Kiểm tra source set, compile output, testClassesDirs. |
| `SKIPPED` | Task bị bỏ bởi một điều kiện/task configuration. | Kiểm tra `onlyIf`, build flag, task graph. |
| `UP-TO-DATE` | Gradle tái dùng output đã được xem là hợp lệ. | Nếu bắt buộc thực thi mới, chạy lại task và kiểm tra XML mới. |
| `FROM-CACHE` | Task lấy output từ build cache. | Xác định policy cho test tích hợp với dependency động. |
| Không có testcase trong XML | Không có test được báo cáo tại report ấy. | Xem engine, tag, filter và task. |
| Testcases có `skipped` | Có test bị bỏ qua ở mức JUnit. | Xem `@Disabled`, condition, assumption, Docker mode. |

**Chú ý:** `UP-TO-DATE`/`FROM-CACHE` không đồng nghĩa JUnit skipped. Chúng thuộc **tầng task build**, còn `@Disabled` thuộc **tầng test method**.

### 6.5. `--tests` và cờ fail khi không match

Gradle hỗ trợ `--tests` để chọn một class/method, cùng filter configuration như:

```groovy
tasks.named('integrationTest', Test) {
    filter {
        setFailOnNoMatchingTests(true)
    }
}
```

Đây là cơ chế hữu ích với **bộ lọc yêu cầu test cụ thể**; nó không thay được kiểm tra số test thực thi và danh tính required tests khi không có filter hoặc khi filter theo tag loại mọi case.

## 7. Maven Surefire và Failsafe

### 7.1. Đúng tên class nhưng sai plugin

Maven Surefire thường chạy test trong pha `test` và có các pattern mặc định như:

- `Test*.java`
- `*Test.java`
- `*Tests.java`
- `*TestCase.java`

Maven Failsafe thường phục vụ integration test và tìm các pattern:

- `IT*.java`
- `*IT.java`
- `*ITCase.java`

Đây là những quy ước mặc định thông dụng, có thể bị override bởi `includes`/`excludes` và profile. Nếu class tên `OrderPersistenceIT` và CI **chỉ chạy `mvn test`**, class có thể không được Surefire chọn, dù Jupiter annotation hoàn toàn đúng.

### 7.2. Cấu hình Failsafe mẫu

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.5.2</version>
      <executions>
        <execution>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
      <configuration>
        <!-- Chỉ bật khi module bắt buộc có integration tests. -->
        <failIfNoTests>true</failIfNoTests>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Version plugin ở đây là **một phiên bản minh họa được pin**, không khẳng định là mới nhất. Dự án cần chọn phiên bản tương thích với Java/JUnit/Spring stack thực tế. Nếu Failsafe chưa gắn execution vào lifecycle, đừng giả định Spring Boot tự bật integration tests chỉ vì module có dependency test.

### 7.3. Hai goal khác vai trò

`failsafe:integration-test` thực thi và ghi nhận kết quả; `failsafe:verify` đánh giá kết quả thất bại trong pha verify. Do đó, khi plugin được cấu hình như trên, nên dùng **`mvn verify`** để đi đủ vòng đời, thay vì chỉ gọi goal integration-test.

```powershell
# Unit tests với Surefire:
mvn test

# Vòng đời chạy Failsafe integration tests khi đã cấu hình:
mvn clean verify

# Kiểm tra một test thuộc Surefire:
mvn -Dtest=JUnitDiscoverySmokeTest test

# Kiểm tra một class thuộc Failsafe:
mvn -Dit.test=OrderPersistenceIT verify
```

### 7.4. Các cờ có thể làm test biến mất

| Cờ/cấu hình | Hệ quả cần kiểm tra |
|---|---|
| `-DskipTests` | Bỏ execution của test trong các plugin hỗ trợ. |
| `-Dmaven.test.skip=true` | Có thể bỏ cả compile và execution test. |
| `<skipTests>true</skipTests>`, `<skip>true</skip>` | Có thể tắt Surefire/Failsafe tùy scope và plugin. |
| `-Dtest=...`, `-Dit.test=...` | Chỉ chạy phần được filter, bỏ các case khác. |
| Profile riêng mới bật Failsafe | CI quên bật profile có thể không chạy IT. |
| Multi-module với plugin chỉ ở `pluginManagement` | Khai báo version/config nhưng chưa chắc plugin thực sự được kích hoạt ở module cần test. |

`failIfNoTests` hữu ích cho module **bắt buộc** có IT. Không bật bừa cho tất cả module aggregator hoặc thư viện không có integration test. Với required suite, dù có một test được tìm thấy vẫn cần cổng xác minh **non-skipped count và required case**.

## 8. Ví dụ JUnit, Spring Boot và PostgreSQL Testcontainers

Giả sử ứng dụng có `POST /api/orders`, ghi đơn vào PostgreSQL và trả status `201 Created`. Bài tích hợp sau dự kiến xác minh **HTTP server → Spring service → repository → PostgreSQL**. Đây là ví dụ về **đường test cần được discovery**; endpoint, bảng và DTO là giả định để người học điều chỉnh theo ứng dụng của họ.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Assertions;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@Tag("integration")
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;

    @Test
    void createsOrderAndPersistsIt() {
        requestId = "it-" + UUID.randomUUID();
        var request = new CreateOrderRequest(requestId, "SKU-42", 2);

        var response = http.postForEntity(
            "/api/orders", request, OrderResponse.class
        );

        Assertions.assertEquals(
            HttpStatus.CREATED, response.getStatusCode()
        );
        Assertions.assertNotNull(response.getBody());
        Assertions.assertEquals(
            requestId, response.getBody().requestId()
        );

        Long count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_id = ?",
            Long.class, requestId
        );
        Assertions.assertEquals(1L, count);
    }

    @AfterEach
    void cleanup() {
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?", requestId
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderResponse(Long id, String requestId) {}
}
```

### 8.1. Điều kiện để class không chỉ “nằm trên ổ đĩa”

- File ở source set mà Gradle/Maven biên dịch và quét.
- JUnit Jupiter engine/Platform có mặt trong runtime của task.
- `@Tag("integration")` khớp Gradle integration task nếu lọc bằng tag.
- `*IT` khớp Maven Failsafe nếu dùng quy ước tên ấy.
- CI gọi đúng task/pha và không loại test bằng build flags.
- Không có `@Disabled`, condition hay assumption làm case bị bỏ qua ở runner bắt buộc.
- Docker/PostgreSQL Testcontainers sẵn sàng, không vô hiệu hóa IT nếu thiếu Docker.
- JUnit report của integration task có testcase `OrderPersistenceIT.createsOrderAndPersistsIt` **không bị skip**.

Test này chỉ kiểm tra HTTP và PostgreSQL trong điều kiện mô tả; **không** tự chứng minh Kafka, inventory provider hay toàn bộ production topology. Với messaging, cần chạy broker/consumer thật và kiểm chứng message/projection riêng. Đồng thời, vì HTTP server xử lý ở luồng khác với JUnit, `@Transactional` của luồng test không rollback dữ liệu server đã commit; ví dụ dùng cleanup theo `requestId`.

## 9. Đọc JUnit XML: có report chưa chắc có execution

### 9.1. Đúng report cho đúng công cụ

| Task/plugin | Report phổ biến | Ghi chú |
|---|---|---|
| Gradle `test` | `build/test-results/test/TEST-*.xml` | Dành cho task unit test `test`. |
| Gradle `integrationTest` | `build/test-results/integrationTest/TEST-*.xml` | Report theo tên task đã cấu hình. |
| Gradle HTML | `build/reports/tests/integrationTest/index.html` | Có tóm tắt số test, skipped và errors. |
| Maven Surefire | `target/surefire-reports/TEST-*.xml` | Chỉ phần test do Surefire báo cáo. |
| Maven Failsafe | `target/failsafe-reports/TEST-*.xml` | Chỉ phần test do Failsafe báo cáo. |

Đường dẫn có thể được override; ở dự án nhiều module, report xuất hiện dưới mỗi module. Kiểm tra **report từ job hiện tại**; XML cũ còn lại từ build trước không chứng minh có execution mới.

### 9.2. Ví dụ testcases skipped

```xml
<testsuite name="com.example.orders.OrderPersistenceIT"
           tests="2" skipped="1" failures="0" errors="0">
  <testcase classname="com.example.orders.OrderPersistenceIT"
            name="createsOrderAndPersistsIt"/>
  <testcase classname="com.example.orders.OrderPersistenceIT"
            name="publishesOrderCreated">
    <skipped message="Disabled pending Kafka fixture"/>
  </testcase>
</testsuite>
```

`tests="2"` không có nghĩa hai case đã chạy. Chỉ một testcase không mang `<skipped/>`. Nếu mọi case đều skipped hoặc không có XML, pipeline không có bằng chứng về các assertions cần thiết. Một test bị filter có thể **vắng hẳn trong XML**, không xuất hiện như skipped.

## 10. Cổng CI chống false green bằng PowerShell

Đoạn PowerShell sau minh họa một bước CI trên Windows **sau khi** chạy Gradle integration task. Nó kiểm tra report của lần chạy hiện tại, đếm testcase không bị skipped và bắt buộc một method quan trọng có mặt. Đây là **mã ví dụ** để áp dụng trong pipeline, không cần tạo script hoặc chạy build khi soạn bài.

```powershell
# Chạy thực tế và dọn output cũ trước khi đọc report.
.\gradlew.bat clean integrationTest --no-build-cache

$directory = "build/test-results/integrationTest"
$files = @(Get-ChildItem -Path $directory -Filter "TEST-*.xml" -File -ErrorAction SilentlyContinue)
if ($files.Count -eq 0) {
    throw "CI GUARD: Không có JUnit XML integrationTest."
}

$cases = @()
foreach ($file in $files) {
    [xml]$document = Get-Content -LiteralPath $file.FullName -Raw
    $cases += @($document.SelectNodes("//testcase"))
}

$total = $cases.Count
$skipped = @($cases | Where-Object {
    $null -ne $_.SelectSingleNode("skipped")
}).Count
$notSkipped = $total - $skipped

Write-Host ("Integration tests: total={0}, skipped={1}, non-skipped={2}" -f $total, $skipped, $notSkipped)
if ($notSkipped -lt 1) {
    throw "CI GUARD: Không có integration test nào thực thi."
}

# Thay package/method bằng ID thực trong report của module.
$required = @($cases | Where-Object {
    $_.classname -eq "com.example.orders.OrderPersistenceIT" -and
    $_.name -eq "createsOrderAndPersistsIt"
})
if ($required.Count -ne 1) {
    throw "CI GUARD: Thiếu testcase bắt buộc OrderPersistenceIT."
}
if ($null -ne $required[0].SelectSingleNode("skipped")) {
    throw "CI GUARD: Required testcase bị skipped."
}
```

### 10.1. Hiểu giới hạn của guard

- `$notSkipped` gồm cả test **failed/error** được thực thi; build runner có trách nhiệm fail khi assertions thất bại. Guard này chủ yếu chặn trường hợp **không có execution**.
- Tên XML của `@DisplayName`, `@ParameterizedTest` hoặc dynamic tests có thể khác tên method; điều chỉnh phép match theo report thực tế.
- Nếu source set/report directory khác, đổi đúng đường. Với multi-module, gom đúng các XML cần kiểm tra; không đếm unit report để hợp thức hóa integration suite trống.
- `clean` và `--no-build-cache` giúp tránh xem artifacts cũ như execution mới trong ví dụ. Nếu CI chủ động cho phép test cache, phải có chính sách kiểm tra nguồn gốc artifacts tương ứng.
- Một số test **aborted** được xuất ra dưới dạng `skipped`; xác minh adapter/report của dự án để không nhầm aborted với pass.
- Số testcase không bị skip **không chứng minh** chất lượng assertion. Guard phải đi kèm review phạm vi: HTTP, repository, PostgreSQL, messaging và các dependency ngoài thực sự được test.

### 10.2. Với Maven thì đổi những gì?

Không cần thay đổi nguyên lý: chạy `mvn clean verify` khi Failsafe đã cấu hình, đọc XML từ `target/failsafe-reports`, kiểm tra case count/skipped và required test IDs. Cấu hình `failIfNoTests` chỉ phù hợp module nào **thực sự phải có IT**; nó không thay kiểm tra “required case bị filter hoặc disabled”.

## 11. Chẩn đoán nhanh các nguyên nhân test biến mất

| Triệu chứng | Lý do có thể | Hướng kiểm tra |
|---|---|---|
| CI không có report IT | Task/plugin không được gọi hoặc report path khác | Command, task graph, Maven lifecycle, artifact path. |
| Gradle `NO-SOURCE` | Sai source set hoặc classpath output trống | Folder, compile output, `testClassesDirs`. |
| Gradle task 0 tests | Engine thiếu, filter/tag loại hết, source set sai | `useJUnitPlatform`, Jupiter runtime, tags. |
| Maven Surefire không liệt kê `OrderPersistenceIT` | Default pattern không chọn `*IT` | Failsafe + `mvn verify` hoặc cấu hình includes. |
| Failsafe có trong POM nhưng `mvn test` xanh | Chỉ chạy đến pha `test` | Cần `verify` và plugin execution. |
| XML có N tests, N skipped | `@Disabled`, conditions, assumptions hoặc Docker skip | Annotation và môi trường chạy. |
| Một class biến mất nhưng test khác vẫn chạy | Đổi package, tag, tên hoặc include pattern | Required test manifest/CI canary. |
| Chỉ IDE chạy được, CLI không chạy | Launcher/engine/profile và task khác nhau | Chạy build wrapper và xem CLI report. |
| `UP-TO-DATE`, `FROM-CACHE` | Build tái sử dụng kết quả | Xác định policy cần rerun hay chấp nhận cache. |
| Spring context fail trước khi vào test body | Setup/bean/migration/dependency lỗi | Giữ root cause, không gắn `@Disabled` để che. |
| Kafka test skip do thiếu Docker | Runner/condition không đáp ứng bắt buộc | Sửa runner và gate thực thi, không báo suite pass. |

**Trình tự điều tra hiệu quả:** xác minh **CI gọi gì** → class có compile không → JUnit/engine có thấy không → filter có loại không → condition có skip không → report ghi gì → mới xét setup và kết quả nghiệp vụ. Không tăng timeout PostgreSQL nếu bài `OrderPersistenceIT` chưa từng được discovery.

## 12. Tách “không chạy” khỏi “chạy rồi thất bại”

### 12.1. Docker/Testcontainers không khởi động

Nếu test đã được discovery và runner thử khởi tạo `PostgreSQLContainer` nhưng Docker daemon không hoạt động, build thường fail ở setup (trừ khi cấu hình skip when Docker missing). Đó là **không có kết quả nghiệp vụ** vì hạ tầng lỗi, nhưng khác với class không tồn tại trong report. Cần log Docker và container startup, không tự động đánh dấu pass.

### 12.2. Spring TestContext hoặc migration fail

`Failed to load ApplicationContext` cho biết quá trình bootstrap bị lỗi. Có thể do bean wiring sản phẩm, datasource, Flyway/Liquibase, active profile hoặc fixture. Không nên giải quyết bằng cách disabled test để giữ pipeline xanh; cần phân loại root cause và sửa.

### 12.3. Assertion fail sau khi HTTP/DB đã thực thi

Nếu HTTP trả `201` nhưng DB row không tồn tại, test đã chạy và thu thập được bằng chứng về một đường tích hợp chưa đáp ứng hợp đồng. Khi đó điều tra transaction, JDBC URL, schema, service mapping, async side effects. Đừng nhầm thành “Gradle không tìm thấy test”.

### 12.4. Cẩn trọng với test “đã chạy” nhưng assertion yếu

Một test chỉ `verify(mockRepository).save()` có thể được discovery và pass nhưng **không kiểm tra PostgreSQL thật**. Do đó kiểm soát hai lớp độc lập: (1) test có thực thi, và (2) test thực sự đi qua boundary mà tên và mục tiêu hứa hẹn. Với `RANDOM_PORT`, transaction server khác transaction JUnit nên cần cleanup rõ ràng cho dữ liệu đã commit.

## 13. Chính sách CI theo rủi ro

Không cần mọi integration test chạy ở mọi nơi, nhưng phải định nghĩa rõ nơi nào **bắt buộc** và nơi nào **được phép không chạy**.

| Tầng | Mục tiêu | Quy tắc về test không thực thi |
|---|---|---|
| Developer local | Feedback nhanh, chọn test theo thay đổi | Có thể không chạy IT, nhưng không suy ra chúng pass. |
| Pull request CI | Bảo vệ hợp đồng thiết yếu | Required IT không được biến mất hoặc bị skip. |
| Main branch | Kiểm tra hồi quy rộng | Chạy IT suite theo policy; bắt buộc report và ngưỡng. |
| Nightly/staging | Scenario đa service và lỗi khó | Công bố kết quả riêng; skip không được ghi thành pass. |

Ví dụ báo cáo **minh họa**, không phải một kết quả đã đo trong dự án:

```text
Job: pr-1842
Commit: abcdef1
Unit task: test
  testcases: 428, skipped: 2, failures: 0
Integration task: integrationTest
  required: yes
  invoked: yes
  testcases: 36, skipped: 0, failures: 0
  required test OrderPersistenceIT.createsOrderAndPersistsIt: executed
  report: build/test-results/integrationTest/TEST-*.xml
Conclusion: required integration suite executed and passed
```

Không viết dòng kết luận cuối nếu integration task không có report, toàn case skipped hoặc class bảo vệ database đã biến mất.

## 14. Bài tập: tìm bốn nguyên nhân CI xanh giả

**Bối cảnh:** dự án Spring Boot có `OrderPersistenceIT` sử dụng PostgreSQL Testcontainers, `OrderEventIT` dùng Kafka Testcontainers, `InventoryHttpClientIT` dùng WireMock và `JUnitDiscoverySmokeTest` là smoke test nhỏ.

### Trường hợp A — Gradle chưa định nghĩa integrationTest

File nằm trong `src/integrationTest/java`, CI chỉ gọi:

```powershell
.\gradlew.bat test
```

**Câu hỏi:** Vì sao không có IT? Cần thêm gì?

**Hướng giải:** Java plugin không tự tạo source set/task integration chỉ từ folder. Phải cấu hình source set/JVM test suite, JUnit Platform, task và liên kết với job CI. Sau đó kiểm tra XML `build/test-results/integrationTest` và required test.

### Trường hợp B — Maven chỉ chạy pha test

`OrderPersistenceIT` đúng annotation nhưng `mvn test` báo xanh, Surefire chỉ liệt kê `*Test`.

**Hướng giải:** `*IT` thường thuộc Failsafe; cấu hình execution `integration-test` và `verify`, gọi `mvn verify`, đọc `target/failsafe-reports`. Khi module bắt buộc IT, bật fail-on-no-tests và guard XML.

### Trường hợp C — Toàn bộ Kafka test skipped

`OrderEventIT` có `@EnabledIfEnvironmentVariable(named="RUN_KAFKA_IT", matches="true")` nhưng CI không đặt biến. XML có 6 cases, 6 skipped.

**Hướng giải:** Test được phát hiện nhưng không thực thi assertion. Với pipeline bắt buộc Kafka IT, sửa CI/condition và dùng guard không cho mọi test skipped. Không coi 6 cases trong tổng XML là 6 case đã pass.

### Trường hợp D — Đổi tag làm mất một class thiết yếu

Task lọc `includeTags 'integration'`; `OrderPersistenceIT` bị đổi thành `@Tag("slow")`. Các test khác vẫn chạy, tổng non-skipped > 0.

**Hướng giải:** Đếm số test không đủ; cần kiểm tra **danh tính `OrderPersistenceIT`** trong report. Khôi phục tag theo policy hoặc thay đổi cấu hình một cách có chủ đích. Khi class vắng mặt, fail CI dù task có các case khác pass.

### Tiêu chí hoàn thành thực hành

- Xác định chính xác bước test bị mất: source set, task, plugin, filter hay condition.
- Biết tìm XML/HTML report của đúng task/plugin.
- Đặt được ngưỡng `non-skipped` và kiểm tra required cases.
- Phân biệt startup failure của Docker/Spring với skip.
- Không biến test bắt buộc thành optional chỉ để build xanh.

## 15. Checklist review cấu hình JUnit và build

- [ ] Tất cả test classes nằm trong source set và compile output đúng?
- [ ] Gradle/Maven plugin hoặc task IT thực sự được gọi bởi pipeline?
- [ ] JUnit Platform/engine Jupiter (hoặc Vintage nếu cần) hoạt động với framework test?
- [ ] Tên `*Test`/`*IT` và include/exclude patterns phản ánh quy ước?
- [ ] Gradle `useJUnitPlatform()`, `includeTags`/`excludeTags` và `--tests` không lọc nhầm?
- [ ] Maven Surefire/Failsafe có execution/lifecycle đúng; CI gọi `verify` khi cần?
- [ ] Không có `skipTests`, `maven.test.skip` hoặc Gradle task exclusion trái policy?
- [ ] `@Disabled`, conditional annotations và assumptions không che required tests?
- [ ] Thiếu Docker khiến CI fail rõ thay vì âm thầm skip Testcontainers?
- [ ] Report XML/HTML thuộc đúng task, module và lần CI hiện tại?
- [ ] Có kiểm tra testcases, skipped, non-skipped theo ngưỡng?
- [ ] Có kiểm tra danh tính các class/method IT bảo vệ API–DB/messaging?
- [ ] `UP-TO-DATE`/`FROM-CACHE` được hiểu đúng theo chính sách execution?
- [ ] `NO-SOURCE` hoặc 0 execution không được gọi là “integration tests pass”?
- [ ] Lỗi Spring context/migration được giữ root cause, không xử lý bằng disabled?
- [ ] Những test đã chạy có assertion kiểm tra dependency thật tương ứng với mục tiêu?
- [ ] Artifact CI không ghi token/secret hoặc dữ liệu nhạy cảm?

## 16. Câu hỏi tự kiểm tra

**1. `BUILD SUCCESSFUL` chứng minh test tích hợp đã chạy chưa?** Chưa. Cần xem task/plugin, đúng XML report, số test không bị skipped và required test IDs.

**2. Gradle có tự tạo task `integrationTest` khi thấy `src/integrationTest/java` không?** Không với Java plugin thông thường. Cần cấu hình source set/JVM test suite và task.

**3. Vì sao Maven Surefire mặc định thường bỏ qua `OrderPersistenceIT`?** Vì pattern mặc định hướng tới tên unit test; `*IT` thường được Failsafe xử lý khi cấu hình và gọi `verify`.

**4. `tests="4", skipped="4"` có phải bốn test pass không?** Không. Có bốn case được báo cáo nhưng tất cả không thực hiện assertion cần thiết.

**5. `@Tag("integration")` có đảm bảo chạy không?** Không. Build task phải chọn tag đó, class phải compile được, engine nhận diện và job gọi đúng task.

**6. `failOnNoMatchingTests` đã đủ thay CI guard chưa?** Chưa; nó liên quan tới trường hợp filter không match và không chứng minh những class quan trọng không bị bỏ sót hoặc skip.

**7. `FROM-CACHE` có giống `@Disabled` không?** Không. Một bên là Gradle tái sử dụng kết quả task; một bên là JUnit không thực thi test.

**8. Khi không có Docker và Testcontainers được cấu hình skip, suite có được tính là đã kiểm tra PostgreSQL không?** Không. Đó là thiếu kết quả tích hợp, CI bắt buộc phải phát hiện.

**9. Vì sao ngưỡng non-skipped > 0 vẫn có thể xanh giả?** Vì test quan trọng biến mất nhưng test ít quan trọng khác vẫn chạy; phải kiểm tra danh tính required classes.

**10. Nếu `ApplicationContext` fail, test có phải không được discovery không?** Không nhất thiết. Test có thể đã được chọn nhưng fail ở setup; đọc exception/report để phân biệt.

**Kết luận:** Một integration test chỉ bảo vệ hệ thống khi được **biên dịch, discovery, chọn đúng, không bị skip và thực thi**. Hãy quản lý rõ JUnit Platform/engine, Gradle/Maven task, pattern tên và filter; kiểm tra JUnit XML để chặn “build xanh nhưng bộ test trống”. Khi đó các assertion với Spring API, PostgreSQL, Kafka và dependency ngoài mới thực sự đóng góp bằng chứng tin cậy cho CI.
