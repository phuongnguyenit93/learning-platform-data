# Phân tách classpath, test runtime và cấu hình cần hạ tầng

Một bài integration test có thể **biên dịch thành công** nhưng không chạy được vì thiếu PostgreSQL JDBC driver, JUnit Platform launcher, container runtime hoặc địa chỉ broker phù hợp. Ngược lại, việc thêm tất cả thư viện test vào dependency của ứng dụng có thể làm gói triển khai nặng hơn, tạo xung đột phiên bản hoặc vô tình kéo công cụ kiểm thử vào production.

Để kiểm thử tích hợp thật giữa API, service, database, messaging và hệ thống bên ngoài, cần tách ba câu hỏi:

1. **Classpath chứa những thư viện nào?** Code nào cần để biên dịch main, test và integration test? Thư viện nào cần lúc chạy?
2. **Bài test được thực thi ra sao?** JUnit Jupiter được phát hiện và chạy bởi Gradle/Maven như thế nào? Unit test và integration test có task, nguồn code và vòng đời khác nhau không?
3. **Môi trường cung cấp hạ tầng nào?** Docker/container runtime, PostgreSQL, broker, HTTP stub, mạng, secret và cấu hình động đã sẵn sàng cho test chưa?

Bài thuộc chương **JUnit và build** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Nội dung tập trung vào cách cấu hình JUnit, Spring TestContext và Testcontainers, quản lý fixture, transaction, cô lập dữ liệu, đồng thời tạo bộ test ổn định và có thể chẩn đoán trong CI.

## 1. Ba lớp trách nhiệm không được đánh đồng

```mermaid
flowchart TB
    A["Build: main + test source sets"] --> B["Classpath: compile / runtime"]
    B --> C["JUnit Platform + test runner"]
    C --> D["Spring TestContext và application"]
    D --> E["JDBC client / Kafka client / HTTP client"]
    E --> F[("PostgreSQL / broker / HTTP stub")]
    G["Container runtime, network, env, credentials"] --> F
    G --> D
    H["CI pipeline"] --> A
    H --> G
```

Một thư viện client nằm trên classpath **không đồng nghĩa** server đã tồn tại. Ví dụ:

- `org.postgresql:postgresql` cung cấp JDBC driver để JVM có thể nói chuyện với PostgreSQL, nhưng không khởi động PostgreSQL.
- `org.testcontainers:postgresql` cung cấp lớp hỗ trợ điều khiển PostgreSQL container, nhưng vẫn cần container runtime và image phù hợp.
- `spring-boot-starter-test` mang theo công cụ test thường dùng, nhưng ứng dụng vẫn cần migration, datasource và các bean cần thiết.
- `junit-jupiter` cho phép viết test theo Jupiter, nhưng cần cấu hình test runner sử dụng JUnit Platform để phát hiện và thực thi chúng.
- Kafka client giúp gửi/nhận message nhưng không tạo broker nếu không có Testcontainers, Compose hoặc hạ tầng được cấp riêng.

**Quy tắc chẩn đoán đầu tiên:** nếu lỗi nói không tìm thấy class, hãy xem dependency/classpath. Nếu class đã có nhưng không kết nối được server, hãy xem hạ tầng, địa chỉ, port, readiness và cấu hình. Nếu test không được phát hiện, hãy xem JUnit Platform và cách build tool chọn test.

## 2. Hiểu các classpath trong dự án Java

Classpath là tập các thư mục chứa class và thư viện JAR mà compiler hoặc JVM có thể tìm kiếm. Một dự án Java có thể có nhiều classpath theo nhiệm vụ:

| Classpath / phạm vi | Chứa chủ yếu | Dùng ở đâu? |
|---|---|---|
| **Main compile classpath** | Các API và thư viện cần để biên dịch `src/main/java` | Compiler biên dịch code ứng dụng |
| **Main runtime classpath** | Class ứng dụng cùng thư viện cần lúc chạy | Khi khởi động ứng dụng |
| **Test compile classpath** | Class main + thư viện được cho phép khi biên dịch test | Compiler biên dịch `src/test/java` |
| **Test runtime classpath** | Class main/test + thư viện cần khi thực thi JUnit | JVM test worker của Gradle/Maven |
| **Integration-test compile classpath** | Class main + API/framework cần để biên dịch integration test | Compiler của source set/module integration |
| **Integration-test runtime classpath** | Class main/integration + driver, engine, client và thư viện test runtime | JVM chạy integration test |

Các tên cấu hình và cách suy ra classpath khác nhau giữa Gradle và Maven. Đặc biệt, **không được mặc định rằng thêm dependency vào `testImplementation` sẽ tự khiến mọi integration source set tùy chỉnh nhìn thấy nó**; source set mới có cấu hình dependency riêng, cần được nối tường minh.

### 2.1. Ví dụ: cùng một lớp nhưng có mặt ở hai thời điểm khác nhau

Giả sử code ứng dụng dùng `java.sql.DataSource` và Spring Data JPA, còn driver PostgreSQL được nạp qua JDBC Service Provider khi ứng dụng chạy:

- Khi **biên dịch main**, code có thể không tham chiếu trực tiếp `org.postgresql.Driver`, nên không nhất thiết phải đặt driver trên main compile classpath.
- Khi **chạy main hoặc test với PostgreSQL**, JDBC driver phải có trên runtime classpath tương ứng.
- Khi **biên dịch test**, các annotation `@Test`, `@SpringBootTest`, `@Testcontainers` và class `PostgreSQLContainer` phải có sẵn qua dependency test compile.
- Khi **chạy test**, cần JUnit runtime engine/launcher tương thích và hạ tầng PostgreSQL nếu test có kết nối thật.

Nếu dự án import trực tiếp một class của driver trong code main, nhu cầu classpath biên dịch sẽ khác. Mục tiêu là khai báo theo **cách code thật sự sử dụng thư viện**.

### 2.2. Gradle `api`, `implementation`, `compileOnly` và `runtimeOnly`

Với Java/Java Library plugin của Gradle:

| Cấu hình | Đặc điểm khái quát | Ví dụ |
|---|---|---|
| `api` | Dependency xuất hiện trong public API của Java library, được expose tới consumer theo Java Library plugin | Type của thư viện lộ trong chữ ký public |
| `implementation` | Code main cần để biên dịch và chạy; không quảng bá như API dependency của thư viện | Spring Web, Spring Data |
| `compileOnly` | Chỉ cần khi biên dịch, không tự đưa vào runtime | Annotation API chỉ dùng compile-time trong tình huống phù hợp |
| `runtimeOnly` | Không cần để biên dịch main nhưng cần khi chạy | PostgreSQL JDBC driver nếu ứng dụng không import class driver trực tiếp |
| `testImplementation` | Các dependency được dùng để biên dịch và chạy test mặc định | Spring Boot Test, AssertJ, Testcontainers test classes |
| `testCompileOnly` | Chỉ cần để biên dịch test | API được cung cấp riêng trong runtime đặc biệt |
| `testRuntimeOnly` | Chỉ cần lúc chạy test | JUnit Platform launcher hoặc runtime implementation phù hợp |

Điểm dễ nhầm: `runtimeOnly` không có nghĩa chỉ chạy ở production. Driver trong `runtimeOnly` của main có thể được đưa vào **test runtime classpath** thông qua cấu trúc Java source set mặc định, vì integration test thực thi code main và cần driver đó.

## 3. Ví dụ dependency cho Spring Boot, JUnit và Testcontainers

Giả sử ứng dụng dùng Spring Boot, Spring Web, Spring Data JPA, PostgreSQL và Testcontainers Java. Trong `build.gradle.kts` của một dự án đã cấu hình Spring Boot plugin và dependency management, có thể khai báo:

```kotlin
dependencies {
    // Phụ thuộc phục vụ ứng dụng ở main.
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")

    // Driver được cần khi khởi động ứng dụng với PostgreSQL.
    runtimeOnly("org.postgresql:postgresql")

    // Framework test, assertion và JUnit integration.
    testImplementation("org.springframework.boot:spring-boot-starter-test")

    // Ví dụ tên artifact cho Testcontainers Java 1.x.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // Để Gradle có launcher tương ứng lúc chạy JUnit Platform.
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Đây là cấu hình minh họa cho dự án đã có **BOM hoặc dependency management tương thích**, không phải toàn bộ file build có thể chạy độc lập. Testcontainers có thay đổi cấu trúc artifact/package giữa các major version; ví dụ tên artifact ở đây theo dòng 1.x. Khi dự án dùng dòng khác, phải đối chiếu module và tọa độ dependency tương ứng, không ghép tùy ý artifact từ các major khác nhau.

**Vì sao không khai báo Testcontainers bằng `implementation`?** Testcontainers là công cụ khởi động dependency phục vụ kiểm thử; đa số ứng dụng không cần thư viện này trong runtime production. Đặt `testImplementation` giữ ranh giới rõ ràng giữa code/test artifact và sản phẩm triển khai.

### 3.1. Bản đồ cho một integration test cụ thể

| Thành phần | Dependency hoặc điều kiện | Phạm vi chính |
|---|---|---|
| `@Test`, assertions của JUnit/AssertJ | Spring Boot Test starter hoặc bộ JUnit/AssertJ tương đương | Test compile/runtime |
| `@SpringBootTest`, Spring TestContext | Spring Boot Test starter | Test compile/runtime |
| `@Testcontainers` / `@Container` | JUnit Jupiter integration của Testcontainers | Test compile/runtime |
| `PostgreSQLContainer` | Module PostgreSQL của Testcontainers | Test compile/runtime |
| JDBC driver | PostgreSQL JDBC | Runtime của ứng dụng/test |
| Entity, repository, controller | Class trong `src/main/java` | Main output, đồng thời có ở test classpath |
| Migration | Flyway/Liquibase và migration files nếu dự án dùng | Runtime/classpath resources phù hợp |
| PostgreSQL server | Image và container runtime | Hạ tầng bên ngoài JVM |
| JUnit runner | Gradle Test task hoặc Maven Surefire/Failsafe | Build/test execution |

Không thể sửa lỗi Docker daemon chưa chạy bằng cách thêm một JAR. Tương tự, chạy được PostgreSQL container không sửa lỗi thiếu JUnit test engine.

### 3.2. Nhận diện dependency đặt sai scope

Một số ví dụ:

```text
Compile error:
  package org.testcontainers.containers does not exist
→ Module Testcontainers không nằm trên compile classpath
  của source set đang chứa test.

Runtime error:
  No suitable driver found for jdbc:postgresql:...
→ Driver có thể thiếu trên runtime classpath
  hoặc JDBC URL/driver configuration chưa đúng.

JUnit output:
  No tests found / 0 tests executed
→ Kiểm cấu hình JUnit Platform, engine, filter, tên class,
  package, source set và testClassesDirs.

Testcontainers output:
  Could not find a valid Docker environment
→ Kiểm container runtime và quyền truy cập Docker;
  đây là điều kiện hạ tầng, không phải lỗi Java compile classpath.
```

Thông báo lỗi thực tế còn phụ thuộc phiên bản framework và nguyên nhân sâu hơn. Hãy đọc stack trace đầy đủ trước khi thay dependency, vì một lỗi khác cũng có thể tạo thông báo gần giống.

## 4. JUnit Jupiter: viết test, phát hiện test và thực thi test

JUnit 5 có các phần dễ bị nhầm:

- **JUnit Jupiter API:** các annotation và assertion dành cho test viết theo mô hình Jupiter.
- **Jupiter TestEngine:** engine thực thi các test Jupiter thông qua JUnit Platform.
- **JUnit Platform:** hạ tầng discovery/execution; Gradle hoặc Maven plugin tương thích sẽ dùng nó.
- **JUnit Platform Launcher:** API cho bên gọi khởi tạo discovery/execution; một số build-tool/runtime cần dependency launcher tường minh.

```mermaid
flowchart LR
    SRC["Class có @Test"] --> COMP["Test compilation"]
    COMP --> RUN["Gradle Test / Maven test plugin"]
    RUN --> PLAT["JUnit Platform"]
    PLAT --> ENG["Jupiter TestEngine"]
    ENG --> EXEC["Chạy test / extension"]
    EXEC --> SPRING["SpringExtension / Testcontainers"]
```

Nếu chỉ thêm JUnit API nhưng không có engine/runner đúng, code có thể biên dịch mà không có test nào chạy. Với Spring Boot Starter Test, nhiều dependency được quản lý sẵn; vẫn cần kiểm cấu hình của build tool, ví dụ `useJUnitPlatform()` với Gradle.

### 4.1. Test đơn giản để kiểm runner

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class MathSmokeTest {

    @Test
    void computesSum() {
        assertEquals(4, 2 + 2);
    }
}
```

Nếu `MathSmokeTest` không được phát hiện, chưa cần điều tra Docker hoặc PostgreSQL. Hãy xác nhận task test nhận đúng source set, class đã được biên dịch, engine có mặt, không bị filter tag/package và Gradle/Maven đang dùng JUnit Platform.

### 4.2. Classpath khác nhau không có nghĩa Java process khác nhau trong mọi thiết lập

Gradle thường chạy test trong worker JVM do Test task quản lý; Maven Surefire/Failsafe cũng có cấu hình fork. Nhưng số tiến trình và cách fork phụ thuộc build configuration. Hai task khác nhau có thể chạy ở các JVM khác nhau, hoặc một số cấu hình cho phép tái sử dụng process theo chính sách build.

Vì vậy không nên dùng biến `static` hoặc bộ đếm trong bộ nhớ JVM làm nguồn ID duy nhất giữa nhiều worker. Dữ liệu test phải được cô lập ở **tài nguyên thực sự chia sẻ**, ví dụ database, cache hoặc broker.

## 5. Tách unit test và integration test trong Gradle

Có hai chiến lược thường dùng:

1. Giữ chung `src/test/java` nhưng phân loại bằng JUnit `@Tag` và cấu hình filter cho các Test task.
2. Tạo source set riêng, ví dụ `src/integrationTest/java`, với compile/runtime classpath và Test task riêng.

**Source set riêng** phù hợp khi integration test có dependency, thời gian chạy, tài nguyên hoặc vòng đời khác đáng kể so với unit test. Dù dùng cách nào, tên `*IT` đơn thuần không tự bảo đảm một task Gradle sẽ chạy hay bỏ qua lớp đó; phải cấu hình discovery/filter tương ứng.

### 5.1. Ví dụ source set và task `integrationTest`

Phần sau dành cho `build.gradle.kts` của dự án đã áp dụng Java plugin và cấu hình dependency main/test như mục 3:

```kotlin
// Gradle Kotlin DSL; thêm vào build.gradle.kts đã có Java plugin.
val integrationTestSourceSet = sourceSets.create("integrationTest") {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")

    // Integration test cần class đã biên dịch của ứng dụng.
    compileClasspath += sourceSets["main"].output
    runtimeClasspath += output + compileClasspath
}

// Cho phép integration test dùng framework test được khai báo cho unit test.
configurations[integrationTestSourceSet.implementationConfigurationName]
    .extendsFrom(configurations["testImplementation"])

configurations[integrationTestSourceSet.runtimeOnlyConfigurationName]
    .extendsFrom(configurations["testRuntimeOnly"])

val integrationTestTask = tasks.register<Test>("integrationTest") {
    description = "Runs integration tests requiring real dependencies."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.test)
}

// Tùy chính sách nhóm: muốn task check luôn chạy integrationTest,
// hãy thêm dependency sau khi đã xác định CI runner có hạ tầng phù hợp.
// tasks.named("check") { dependsOn(integrationTestTask) }
```

Với cấu hình này, bố trí source có thể là:

```text
src/
  main/
    java/...                  # application code
    resources/...             # application configuration, migrations
  test/
    java/...                  # unit + slice tests
    resources/...
  integrationTest/
    java/...                  # Spring + PostgreSQL/broker integration
    resources/application-it.yml
```

**Giải thích những dòng quan trọng:**

- `sourceSets.create("integrationTest")` tạo một nhóm source có các classpath liên quan.
- `compileClasspath += sourceSets["main"].output` cho test mới nhìn thấy class ứng dụng đã biên dịch.
- `extendsFrom(testImplementation)` tái dùng nhóm dependency test đã khai báo; nếu không nối cấu hình, module JUnit/Testcontainers có thể thiếu ở source set mới.
- `extendsFrom(testRuntimeOnly)` giúp các runtime-only dependency dành cho test, ví dụ launcher, xuất hiện ở cấu hình runtime của integration source set.
- `testClassesDirs` và `classpath` nói cho Gradle biết chạy những class nào và bằng thư viện nào.
- `shouldRunAfter(tasks.test)` **chỉ yêu cầu thứ tự khi cả hai task cùng được chạy**; nó không làm `integrationTest` tự chạy khi gọi `test`.
- `useJUnitPlatform()` buộc task dùng JUnit Platform thay vì giả định framework mặc định.

Một số dự án còn chia sẻ test helper ở `src/test/java`. Source set mới **không tự** nhìn thấy output của `test`; khi muốn tái sử dụng fixture, nên cân nhắc Java Test Fixtures plugin hoặc một module thư viện test dùng chung, tránh phụ thuộc vòng đời và classpath không rõ ràng.

### 5.2. Chạy task trong CI

```bash
# Vòng phản hồi nhanh, không cần database/broker:
./gradlew test

# Khi runner có container runtime hoặc hạ tầng test phù hợp:
./gradlew integrationTest

# Cả hai task, nếu pipeline cần:
./gradlew test integrationTest
```

Các lệnh trên giả định Gradle wrapper của dự án và một shell hỗ trợ `./gradlew`; trên Windows có thể dùng `gradlew.bat`. Nếu test integration cần Docker mà runner thiếu Docker, chạy `integrationTest` sẽ thất bại dù `test` vẫn xanh. Đây là điều kiện cần thiết của pipeline, không phải lý do để âm thầm bỏ test.

### 5.3. Một cách khác: dùng JUnit tags trong source set mặc định

Nếu dự án chưa cần tách thư mục, có thể khai báo:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class OrderRepositoryIT {

    @Test
    void writesToDatabase() {
        // Chạy với PostgreSQL thật.
    }
}
```

Với Gradle Test task, filter có thể được cấu hình để fast tests bỏ qua tag `integration` và một task khác chỉ chạy tag đó. **Hai task phải được cấu hình rõ** về test classpath, includes/excludes và runner; chỉ gắn annotation không tự tách pipeline. Không nên đồng thời tạo source set integration riêng và tag lọc giống nhau một cách không kiểm soát, vì có thể vô tình chạy test hai lần hoặc không chạy lần nào.

## 6. Phân tách test runtime trong Maven

Maven có cách biểu diễn khác Gradle:

| Maven dependency scope | Ý nghĩa cơ bản | Tình huống |
|---|---|---|
| `compile` | Có trong compile và runtime thông thường | Thư viện code ứng dụng cần |
| `runtime` | Có ở runtime và test, thường không ở compile | JDBC driver không dùng trực tiếp lúc biên dịch |
| `test` | Dành cho biên dịch và thực thi test, không đưa vào runtime ứng dụng | JUnit, AssertJ, Testcontainers |
| `provided` | Cần compile/test nhưng dự kiến được môi trường cung cấp khi chạy | Một số API trong app server hoặc build đặc thù |

Maven thường dùng `maven-surefire-plugin` cho giai đoạn `test` và `maven-failsafe-plugin` cho integration test ở các giai đoạn `integration-test` và `verify`.

Ví dụ cấu hình Failsafe trong `pom.xml` của dự án đã quản lý phiên bản plugin:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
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

Theo quy ước mặc định thông dụng, Surefire thường phát hiện các tên như `*Test`, còn Failsafe thường phát hiện `*IT` hoặc `*ITCase`. Hãy kiểm naming patterns và includes/excludes cụ thể của project vì plugin/configuration có thể đã tùy biến.

```bash
# Chạy unit tests qua Surefire:
mvn test

# Chạy đầy đủ lifecycle tới verify, bao gồm Failsafe nếu đã cấu hình:
mvn verify
```

**Lưu ý:** chạy riêng `mvn integration-test` có thể không thực hiện hết bước xác minh/cleanup dự kiến ở `verify`. Trong pipeline, dùng `mvn verify` hoặc một lifecycle đã thiết kế rõ. Maven không có mô hình source set tích hợp sẵn tương đương Gradle; nếu muốn có thư mục `src/integrationTest/java`, cần plugin/cấu hình build bổ sung, hoặc tách module test.

## 7. Ba loại dependency cần phân biệt trong integration test

### 7.1. Thư viện JVM trên classpath

Đây là các JAR và class:

- JUnit Jupiter/TestEngine, assertion library.
- Spring TestContext, Spring JDBC/JPA, HTTP/Kafka clients.
- JDBC driver.
- Testcontainers core và module theo service.
- Serialization library, migration library.

Chúng được quản lý qua Gradle/Maven dependency resolution và classpath.

### 7.2. Dịch vụ chạy bên ngoài JVM

Đây là các process hoặc endpoint mà test tương tác qua JDBC, HTTP, AMQP, Kafka, Redis:

- PostgreSQL, MySQL, MongoDB.
- Kafka, RabbitMQ, Redis.
- HTTP stub hoặc sandbox.
- Object storage/search engine.
- Các service nội bộ đang được tích hợp.

Chúng có thể được khởi động bằng Testcontainers, Compose, CI services, Kubernetes hoặc một môi trường dùng chung. Dùng `testImplementation` không tự tạo dịch vụ này.

### 7.3. Cấu hình và quyền truy cập hạ tầng

Một dịch vụ tồn tại nhưng ứng dụng vẫn có thể kết nối sai vì:

- Host/port hardcode cho máy cá nhân.
- Credentials không hợp lệ hoặc thiếu quyền.
- TLS/SASL và truststore không tương thích.
- Broker quảng bá listener mà client không truy cập được.
- Network policy, proxy hoặc DNS không cho phép kết nối.
- Service chưa readiness hoặc schema chưa migration.
- Test dùng sai profile dẫn tới kết nối nhầm staging/production.

Các điều kiện này thuộc **runtime environment**, không thể giải quyết bằng classpath thuần túy.

```mermaid
flowchart TD
    A["Integration test thất bại"] --> B{"Compile được không?"}
    B -- "Không" --> C["Kiểm compile classpath, import, version"]
    B -- "Có" --> D{"JUnit có phát hiện test?"}
    D -- "Không" --> E["Kiểm engine/launcher, source set, filter"]
    D -- "Có" --> F{"Application context khởi động?"}
    F -- "Không" --> G["Kiểm runtime JAR, profile, property, bean"]
    F -- "Có" --> H{"Kết nối dependency thành công?"}
    H -- "Không" --> I["Kiểm container runtime, host/port, readiness, TLS"]
    H -- "Có" --> J["Kiểm contract, transaction, fixture và assertion"]
```

## 8. Tích hợp Testcontainers vào Spring TestContext

Một integration test có thể chạy Spring Boot application context trong JVM, khởi động PostgreSQL bằng Testcontainers, rồi gửi request qua `MockMvc` và kiểm tra dữ liệu đã lưu.

Giả định ứng dụng có `POST /api/orders` trả `201 Created`, class `OrderRepository` và schema được migration trước test. Mã dưới đây là **khung minh họa**, cần domain code, security và dependency phù hợp của project để thực thi.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void createOrder_persistsInRealPostgresql() throws Exception {
        String customerId = "it-" + UUID.randomUUID();
        String request = """
            {
              "customerId": "%s",
              "items": [{"sku": "book-01", "quantity": 2}]
            }
            """.formatted(customerId);

        var response = mvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNotEmpty())
                .andReturn();

        String id = JsonPath.read(
                response.getResponse().getContentAsString(), "$.id");

        var saved = orders.findById(UUID.fromString(id));
        assertThat(saved).isPresent();
        assertThat(saved.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

### 8.1. Classpath nào được dùng trong ví dụ?

| Dòng code / hành vi | Điều kiện |
|---|---|
| `@Test`, JUnit extension | JUnit Jupiter API/engine/launcher trong test runtime thích hợp |
| `@SpringBootTest`, `@AutoConfigureMockMvc` | Spring Boot Test và stack Spring MVC |
| `@Container`, `PostgreSQLContainer` | Testcontainers JUnit + PostgreSQL module |
| `getJdbcUrl()` và datasource | PostgreSQL JDBC driver trong runtime |
| `OrderRepository`, `OrderEntity` | Class từ main output của source set |
| Migration trước truy vấn | Flyway/Liquibase/schema được cấu hình trong test runtime |
| Server PostgreSQL | Docker/container runtime và image PostgreSQL |
| `POST /api/orders` | Controller, service, security và JSON contract của ứng dụng |

Ví dụ không chứng minh consumer Kafka hoặc payment provider hoạt động. Khi test tập trung vào persistence, broker/payment nên được cấu hình phù hợp với phạm vi (adapter giả lập ở ranh giới hoặc nhóm test khác), tránh buộc mỗi test repository phải dựng toàn bộ hệ thống.

### 8.2. Property động quan trọng hơn file cấu hình cố định

Với Testcontainers, cổng host có thể thay đổi mỗi lần chạy. Hãy để application context đọc thông tin kết nối động:

```java
@DynamicPropertySource
static void database(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
```

Không ép `spring.datasource.url=jdbc:postgresql://localhost:5432/...` trong profile test trừ khi pipeline có thiết kế cấp database cố định được bảo vệ rõ ràng. Port hardcode có thể khiến test vô tình chạy với PostgreSQL cá nhân, tạo kết quả xanh giả hoặc làm bẩn dữ liệu ngoài ý muốn.

Ở các phiên bản Spring Boot hỗ trợ `@ServiceConnection` và có `spring-boot-testcontainers`, dự án có thể sử dụng connection details tự động cho container tương thích. Chọn một cơ chế nhất quán theo phiên bản, không khai báo chồng chéo property mà không hiểu mức ưu tiên.

## 9. Tổ chức cấu hình cần hạ tầng

### 9.1. Tách profile kiểm thử có mục đích rõ

Có thể dùng profile `it` và một file riêng như `src/integrationTest/resources/application-it.yml`:

```yaml
spring:
  jpa:
    hibernate:
      ddl-auto: validate
  flyway:
    enabled: true

logging:
  level:
    org.springframework.test.context: INFO
```

Đây là cấu hình minh họa; `ddl-auto: validate` hợp lý khi schema do migration cung cấp nhưng phải kiểm đúng với dự án. **Không đặt datasource URL cố định** trong file này khi đã có `@DynamicPropertySource` hoặc `@ServiceConnection` cấp động. Không copy bí mật production vào resource test vì chúng có thể được đóng gói hoặc lưu trong artifact build.

Kích hoạt profile trong class test:

```java
import org.springframework.test.context.ActiveProfiles;

@ActiveProfiles("it")
@SpringBootTest
class OrderServiceIT {
    // ...
}
```

Profile là công cụ chọn cấu hình; tên `it` tự thân không đảm bảo app dùng database test. Phải kiểm các property thực tế đã được inject vào datasource/Kafka client, đặc biệt nếu có biến môi trường CI đang override.

### 9.2. Phân loại cấu hình theo nguồn

| Cấu hình | Nguồn phù hợp | Vì sao? |
|---|---|---|
| Feature flag giả định của môi trường test | File profile/resource test | Dễ xem và version-control |
| Port/JDBC URL của Testcontainers | `@DynamicPropertySource` hoặc service connection | Phụ thuộc container runtime và port động |
| Kafka bootstrap servers của broker container | Property động từ module Kafka | Tránh listener/host hardcode |
| HTTP stub base URL | Property động do stub cấp | Stub chọn port ngẫu nhiên, không va chạm |
| Secret cho sandbox bên ngoài | Secret store/CI environment cho job được phép | Không lộ trong source code |
| Test tenant / correlation ID | Fixture scope của từng invocation | Tránh trùng giữa test, worker |
| Hạ tầng triển khai multi-service | Pipeline/IaC/versioned deployment config | Test topology và network thực tế |

Không nhầm **ứng dụng khởi động được** với **cấu hình đã đúng mục tiêu**. Một test có thể khởi động bằng H2 hoặc một datasource không mong muốn do autoconfiguration fallback; khi kiểm PostgreSQL, nên xác minh thật sự đã kết nối đúng engine/schema nếu đây là rủi ro trọng tâm.

### 9.3. External HTTP và messaging

Dịch vụ thanh toán có thể được thay bằng HTTP stub cho test retry, timeout và schema. Tuy vậy, client HTTP thực vẫn được dùng ở ranh giới test. Tương tự, test messaging cần producer, serializer, broker và consumer thật nếu mục tiêu là kiểm publish/consume.

- HTTP stub được cấp base URL động, test gửi request tới URL đó, xác minh body/header và số lần retry.
- Kafka container cung cấp bootstrap servers qua API module phù hợp; tránh hardcode `localhost:9092`.
- Consumer test chờ kết quả cuối bằng polling có timeout, không dùng `Thread.sleep` cố định.
- Khi không kiểm broker, test hẹp có thể thay publisher bằng adapter kiểm soát; ghi rõ những gì test **không** chứng minh.
- Hệ thống ngoài dùng sandbox chỉ nên có một nhóm test compatibility có dữ liệu/quota/secret riêng.

## 10. Hạ tầng Testcontainers cần gì để chạy trong CI?

Thêm dependency `org.testcontainers:postgresql` chỉ làm Testcontainers **có mặt trong JVM**. Để khởi động PostgreSQL container thật, CI cần:

| Điều kiện ngoài classpath | Hệ quả nếu thiếu |
|---|---|
| Container runtime có thể truy cập và quyền phù hợp | Testcontainers không tạo được container |
| Registry/image hoặc cache có sẵn | Image pull fail hoặc setup quá chậm |
| CPU, RAM, disk đủ cho database/broker | Startup timeout, OOM, dữ liệu lỗi |
| Network/port mapping hoạt động | Connection refused hoặc broker metadata không truy cập được |
| Health/readiness đúng | Test bắt đầu trước khi service sẵn sàng |
| Migration và fixture có thể chạy | App khởi động nhưng schema/data không hợp lệ |
| Quyền đọc secret test cần thiết | Lỗi xác thực hoặc bị gọi nhầm endpoint |
| Cleanup container, volume và network | Rò tài nguyên giữa các lượt CI |

Tùy runner, Docker daemon có thể ở local socket hoặc remote endpoint; cách truy cập phải tuân theo chính sách của hạ tầng CI. Không tự thêm tùy chọn privileged hoặc tắt kiểm soát bảo mật khi chưa có nhu cầu kỹ thuật và quyền thích hợp.

### 10.1. Thứ tự điển hình của một job integration test

```mermaid
flowchart LR
    A["Checkout đúng commit"] --> B["Restore dependency cache"]
    B --> C["Chuẩn bị runtime + image"]
    C --> D["Compile main + integration test"]
    D --> E["Start container / readiness"]
    E --> F["Migration + fixture"]
    F --> G["JUnit assertions"]
    G --> H["Test report + log/diagnostic"]
    H --> I["Cleanup"]
```

Dù task thất bại ở bước nào, pipeline nên thu thông tin chẩn đoán có thể lấy được và hủy tài nguyên test theo chính sách. Với nhiều CI worker, đặt giới hạn song song và cấp quota phù hợp. Một image được cache có thể giúp nhanh hơn nhưng không thay đổi yêu cầu version/cấu hình chính xác.

### 10.2. Phân tầng pipeline theo phản hồi

| Tầng | Phần cần có | Khi chạy |
|---|---|---|
| Fast unit/slice | JVM, JUnit Platform, mock/collaborator phù hợp | Mỗi commit hoặc PR |
| Database integration | Spring context + PostgreSQL driver + Testcontainers + container runtime | PR của các tuyến persistence |
| Messaging integration | Kafka/RabbitMQ client, module broker, container runtime | PR hoặc pipeline kiểm tích hợp messaging |
| External contract | HTTP client, stub/sandbox tương ứng | PR với stub; sandbox theo lịch hoặc khi contract thay đổi |
| Deployed multi-service | Các service, network/secret, stack tạm thời/staging được kiểm soát | Trước hoặc sau triển khai theo rủi ro |

Đo thời gian thực thi, p95, tỷ lệ thất bại không tái lập được và số lần phải chạy lại. Tối ưu khởi động context, số container và fixture trước khi bỏ ranh giới thật mà test cần kiểm.

## 11. Test runtime còn có dữ liệu và vòng đời transaction

Classpath đúng và container đã sẵn sàng vẫn chưa tạo ra bài integration test ổn định. Trong hệ thống có trạng thái, **fixture và transaction** quyết định kết quả có thể tái lập hay không.

Ví dụ kiểm tra tạo đơn:

```text
Given:
  customerId = unique(UUID)
  idempotencyKey = unique(UUID)
  PostgreSQL container đã migration
When:
  POST /api/orders với dữ liệu hợp lệ
Then:
  HTTP 201
  order đã commit và đọc lại được trong PostgreSQL
  chỉ có một order theo idempotencyKey
Cleanup:
  chỉ xóa dữ liệu thuộc test nếu database được chia sẻ
```

### 11.1. Cô lập theo tài nguyên thực tế

| Tài nguyên | Cách giảm nhiễu giữa test/worker |
|---|---|
| Database | ID/tenant riêng, cleanup theo ownership, schema/database riêng khi cần |
| Redis/cache | Prefix theo test run + invocation; không `FLUSHDB` trên instance dùng chung |
| Kafka/RabbitMQ | Event/correlation ID riêng, topic/queue/group theo chính sách cô lập |
| HTTP stub | Stub scope theo test, reset mapping/log sau mỗi case |
| Files/object storage | Key/prefix theo invocation, cleanup đúng phạm vi |
| Sandbox bên ngoài | Account test/quota riêng, không xóa dữ liệu của nhóm khác |

Khi chạy nhiều Test task hoặc CI worker cùng lúc, một `static AtomicLong` chỉ quản lý được giá trị trong một JVM, không bảo đảm uniqueness giữa các process. Dùng UUID hoặc namespace có token riêng cho mỗi invocation và giữ nguyên ID khi kịch bản cố ý kiểm retry/duplicate.

### 11.2. Không nhầm rollback của test với transaction thật

`@Transactional` trên test có thể tự rollback khi kết thúc, nhưng:

- Một HTTP server thật ở `RANDOM_PORT` có thể xử lý request trong thread/transaction khác.
- Kafka consumer hoặc `@Async` thường chạy transaction riêng.
- `REQUIRES_NEW` có thể commit ngoài transaction test.
- Event đã publish hoặc HTTP request đã gửi không được rollback bởi database.

Khi mục tiêu là kiểm **commit**, hãy để transaction của application hoàn tất rồi đọc dữ liệu đã commit và cleanup tường minh. Khi mục tiêu là unit/repository logic chỉ dùng cùng transaction, rollback của test có thể phù hợp hơn.

### 11.3. Vòng đời container và Spring context cache

Spring TestContext có thể cache application context giữa các lớp có cấu hình tương thích. `@Container static` do JUnit quản lý thường có vòng đời một lớp test. Nếu context cached vẫn giữ datasource trỏ tới container đã dừng, lớp sau có thể fail khi chạy toàn suite nhưng xanh khi chạy độc lập.

Giải pháp là thiết kế vòng đời container tương thích vòng đời context, hoặc làm mới context khi thật sự cần; nếu dùng container cấp suite thì phải có chiến lược reset dữ liệu và cleanup. Không coi bật reuse container là giải pháp mặc định cho CI.

## 12. Chẩn đoán lỗi theo tầng

| Triệu chứng | Tầng cần kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| `package org.junit.jupiter.api does not exist` | Compile classpath của test | Kiểm Jupiter API/test starter có ở đúng source set |
| `package org.testcontainers.containers does not exist` | Compile classpath của integration source set | Kiểm dependency/module và cấu hình `extendsFrom` |
| `NoClassDefFoundError` khi chạy test | Runtime classpath hoặc lệch phiên bản | Xem class bị thiếu và dependency tree |
| `No tests found` | Test discovery/build task | Kiểm Jupiter engine/launcher, `useJUnitPlatform`, filter và class dirs |
| `No suitable driver` | JDBC runtime/configuration | Kiểm driver, URL, datasource properties |
| `Could not find a valid Docker environment` | Container runtime của CI | Kiểm Docker/endpoint/permission, không chỉ JAR |
| Container `start` xong nhưng kết nối bị từ chối | Mapped port, host, readiness | Dùng connection details động; kiểm log/health |
| Spring context fail do datasource | Property/profile/migration/bean | Xem cause sâu nhất, schema và thứ tự cấu hình |
| Kafka lấy metadata rồi timeout | Advertised listeners/bootstrap servers | Dùng module Kafka phù hợp và endpoint được cấp |
| Test pass riêng, fail khi chạy suite | Cache/lifecycle/isolation | Kiểm Spring context, container đã dừng, fixture trùng |
| Test fail khi CI parallel | Resource tranh chấp | Cô lập schema/topic/keys hoặc giới hạn parallel |
| Test xanh nhưng production sai SQL | Môi trường không đủ trung thực | Chạy engine/version tương thích, migration thật |
| `integrationTest` không chạy khi gọi `test` | Quan hệ task | Gọi task rõ ràng hoặc thêm dependency `check` theo chính sách |

**Cách điều tra có kỷ luật:**

1. Xác nhận task nào thực sự chạy và có bao nhiêu bài test được phát hiện.
2. Tách compile error, test runtime error và lỗi kết nối hạ tầng.
3. Xem classpath/dependency graph khi có lỗi class; xem log/container/port khi có lỗi mạng.
4. Kiểm application context có dùng đúng profile, datasource/broker và image version hay không.
5. Kiểm fixture, transaction và state sau mỗi test, đặc biệt khi chạy song song.
6. Ghi nguyên nhân và cách tái hiện; không chỉ tăng timeout hoặc chạy lại cho xanh.

## 13. Bài thực hành: tách runtime để giữ fast feedback

**Bối cảnh:** service tạo đơn hàng có HTTP controller, Spring Data repository, PostgreSQL và publisher `OrderCreated`. Hiện tại tất cả test nằm trong `src/test/java`. `./gradlew test` mất nhiều thời gian vì mỗi lớp dựng PostgreSQL và broker; CI thỉnh thoảng thất bại khi không tìm thấy Docker.

Hãy thực hiện ba mục tiêu:

- **Fast test:** chỉ kiểm business rule và HTTP validation ở mức slice/unit phù hợp.
- **Database integration:** chạy Spring TestContext và PostgreSQL Testcontainers để xác minh migration, transaction và persistence.
- **Messaging integration:** chỉ các bài cần kiểm publish/consume mới dựng broker thật.

Một cấu trúc tham khảo:

```text
src/test/java/
    OrderPricingTest.java
    OrderControllerValidationTest.java

src/integrationTest/java/
    OrderRepositoryIT.java
    OrderApiPostgresIT.java
    OrderMessagingIT.java
```

| Bài test | Dependency JVM cần | Hạ tầng cần | Assertion |
|---|---|---|---|
| `OrderPricingTest` | JUnit/AssertJ | Không | Tổng tiền, rule nghiệp vụ |
| `OrderControllerValidationTest` | Spring MVC Test | Không cần PostgreSQL nếu controller test có collaborator phù hợp | JSON binding, HTTP 400/validation |
| `OrderRepositoryIT` | Spring Test, JPA/JDBC, PostgreSQL driver, Testcontainers | PostgreSQL container | Constraint/query/transaction thực |
| `OrderApiPostgresIT` | Spring Boot Test, MockMvc, driver, Testcontainers | PostgreSQL container | HTTP → service → data persisted |
| `OrderMessagingIT` | Spring Kafka hoặc Rabbit client, module broker, JUnit | Broker và database nếu cần kiểm side effect | Event được consumer xử lý đúng, duplicate/retry |

### 13.1. Các bước cần tự xác minh

1. Chạy `./gradlew test` và xác nhận không khởi động container nếu nhóm fast test không có nhu cầu.
2. Chạy `./gradlew integrationTest` trên runner có container runtime. Xác nhận PostgreSQL container được dùng thật.
3. Cố tình bỏ `runtimeOnly("org.postgresql:postgresql")` trong môi trường không có nguồn driver khác. Quan sát lỗi runtime và khôi phục dependency.
4. Cố tình bỏ JUnit Platform runner/engine phù hợp. Quan sát hiện tượng test không chạy và khôi phục cấu hình.
5. Cho CI runner thiếu quyền truy cập container runtime. Phân biệt lỗi hạ tầng này với lỗi biên dịch.
6. Chạy lại database integration test với hai invocation có dữ liệu riêng, xác minh cleanup và không phụ thuộc thứ tự.
7. Với messaging test, dùng event ID riêng và await kết quả xử lý cuối thay cho sleep cố định.

Các bước “cố tình bỏ” chỉ là **bài thực hành trên branch/test environment kiểm soát**, không thực hiện trên pipeline phát hành hoặc môi trường có dữ liệu quan trọng.

### 13.2. Câu hỏi tự đánh giá

- Vì sao `runtimeOnly("org.postgresql:postgresql")` có thể đủ trong main code không import `org.postgresql.Driver`?
- Vì sao có `testImplementation("org.testcontainers:postgresql")` vẫn chưa đủ để bài test chạy trên CI?
- `shouldRunAfter(tasks.test)` khác gì `dependsOn(tasks.test)`?
- Vì sao source set `integrationTest` có thể compile lỗi dù `test` vẫn compile thành công?
- Maven `test` và `verify` khác nhau thế nào khi đã cấu hình Surefire/Failsafe?
- Vì sao một test `@Transactional` rollback xanh không chứng minh side effect Kafka đã được rollback?
- Làm sao phát hiện một test vô tình dùng PostgreSQL cài trên máy thay vì PostgreSQL Testcontainers?

## 14. Checklist trước khi chốt cấu hình JUnit và build

- [ ] Đã tách rõ compile classpath, runtime classpath, test compile và test runtime.
- [ ] Dependency test không bị đưa vào production runtime nếu ứng dụng không cần.
- [ ] JUnit Platform, Jupiter engine/launcher và test task có cấu hình tương thích.
- [ ] Gradle source set hoặc Maven test lifecycle chạy đúng các bài cần thiết, không bỏ sót/nhân đôi.
- [ ] Source set integration thấy main output và các test dependencies cần thiết.
- [ ] JDBC driver, migration engine, serializer/client có trên runtime classpath thực tế.
- [ ] Testcontainers module và Docker/container runtime là hai điều kiện riêng biệt, đều đã chuẩn bị.
- [ ] Database/broker image version và cấu hình phù hợp mục tiêu test.
- [ ] Địa chỉ/port/credentials của container được cấp động, không hardcode từ máy cá nhân.
- [ ] Test profile và thứ tự property override rõ ràng; không dùng production secret.
- [ ] Fixture/transaction/cleanup giúp test chạy độc lập và chạy lại có kết quả ổn định.
- [ ] Spring context cache và vòng đời container được thiết kế tương thích.
- [ ] Messaging/HTTP external test dùng đúng hạ tầng thật/stub theo ranh giới cần kiểm.
- [ ] CI chỉ chạy nhóm test cần hạ tầng trên runner đáp ứng điều kiện, không âm thầm bỏ test.
- [ ] Có log, test report và số đo thời gian để phân biệt lỗi code với lỗi môi trường.

## Kết luận

**Classpath** quyết định JVM nhìn thấy class nào khi biên dịch và thực thi; **test runtime** quyết định JUnit, Spring TestContext và các client vận hành như thế nào; còn **cấu hình hạ tầng** quyết định các server và tài nguyên thật có tồn tại, sẵn sàng và được kết nối đúng hay không. Một bộ integration test đáng tin phải xử lý cả ba lớp: khai báo dependency đúng scope, định nghĩa Gradle/Maven task và JUnit Platform chính xác, sau đó cấp PostgreSQL, broker hoặc HTTP stub bằng cơ chế tái lập được như Testcontainers. Khi bổ sung fixture độc lập, transaction đúng ranh giới và kiểm soát CI, nhóm phát triển sẽ nhận phản hồi nhanh từ test hẹp mà vẫn phát hiện được lỗi tương tác thực ở các bài integration test.
