# Gradle Test task hoặc JVM Test Suite cho integration test

> **Chương:** JUnit và build  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Bối cảnh:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của **JUnit**, **Gradle Test task**, **source set** và **JVM Test Suite** trong việc chạy integration test.
2. Cấu hình một tác vụ **integrationTest** độc lập bằng Gradle Kotlin DSL, dùng JUnit Platform và classpath phù hợp.
3. Cấu hình **JVM Test Suite** để Gradle quản lý source set, dependency và test task theo mô hình khai báo.
4. Chọn cách tổ chức phù hợp với dự án Spring Boot có PostgreSQL, Kafka hoặc phụ thuộc thật qua Testcontainers.
5. Thiết kế lệnh chạy và pipeline CI có phân biệt unit test với integration test; đọc báo cáo và xử lý lỗi cấu hình thường gặp.

## 1. Vì sao nên tổ chức integration test thành nhóm riêng?

Một unit test kiểm tra hàm tính số lượng tồn kho có thể chạy trong vài mili giây với object trong bộ nhớ. Ngược lại, integration test cho luồng **HTTP API → application service → repository → PostgreSQL** cần khởi động Spring context, chạy migration, có database thật, seed fixture rồi đọc lại dữ liệu sau request. Nếu có Kafka, test còn cần broker, producer/consumer và điều kiện chờ xử lý bất đồng bộ.

Gộp tất cả vào một nhóm test mà không phân biệt phạm vi tạo ra khó khăn:

- Thay đổi nhỏ trong pure business logic cũng có thể phải chờ các container khởi động.
- CI khó xác định bài nào cần Docker/container runtime, bài nào chạy được trên runner tối giản.
- Báo cáo kiểm thử không phân biệt lỗi logic với lỗi migration, broker, môi trường hoặc fixture.
- Khó tổ chức chạy các integration tests trọng yếu ở pull request và suite sâu hơn ở pipeline triển khai/định kỳ.
- Những test chia sẻ Spring context, database hoặc Kafka dễ gây lỗi phụ thuộc thứ tự và xung đột khi chạy song song.

**Gradle** tổ chức việc biên dịch và thực thi các nhóm test. **JUnit** định nghĩa test case và assertion. **Spring TestContext** khởi tạo application context, dependency injection và hỗ trợ transaction test. **Testcontainers** chạy dependency thật như PostgreSQL/Kafka trong container. Những công cụ này bổ trợ nhau, không thay thế lẫn nhau.

~~~mermaid
flowchart TD
    G[Gradle build] --> U[test task]
    G --> I[integrationTest task]
    U --> J[JUnit Platform]
    I --> J
    J --> UT[Unit test: logic + mock]
    J --> IT[Integration test: Spring context]
    IT --> S[API + service + repository]
    S --> P[(PostgreSQL Testcontainers)]
    IT --> K[(Kafka Testcontainers nếu cần)]
    G --> C[check verification lifecycle]
    C -. Quan hệ do build cấu hình .-> U
    C -. Tùy chọn phụ thuộc .-> I
~~~

**check** là tác vụ lifecycle của Gradle. Tạo thêm một Test task hoặc custom JVM Test Suite **không tự động** khiến nó được chạy bởi **check**. Người thiết kế build phải đưa ra quyết định này và phản ánh trong CI.

## 2. Phân biệt những khái niệm quan trọng

| Khái niệm | Vai trò | Điều cần nhớ |
|---|---|---|
| **JUnit Jupiter** | Annotation như @Test, @BeforeEach, @Tag và cơ chế test qua JUnit Platform | Không tự lựa chọn database hoặc Gradle task |
| **Gradle Test task** | Chạy JVM test với test classes, runtime classpath, filters và báo cáo | Có thể có nhiều task: test, integrationTest, contractTest |
| **Source set** | Nhóm mã nguồn, resources, compile/runtime classpath | Thư mục src/integrationTest/java cần source set hoặc suite |
| **Dependency configuration** | Định nghĩa thư viện cho compile/runtime | testImplementation không tự động có ở mọi source set tùy chỉnh |
| **JVM Test Suite** | Khai báo suite, framework, dependencies, targets để Gradle thiết lập thành phần liên quan | Custom suite cần cấu hình dependency riêng |
| **Spring TestContext** | Dựng/có thể cache ApplicationContext, cấu hình môi trường và transaction test | Rollback test không dọn được side effect ở process khác |
| **Testcontainers** | Tạo PostgreSQL, Kafka hoặc dịch vụ thật trong container | Cần container runtime có thể truy cập ở local và CI |
| **check** | Tổng hợp các tác vụ xác minh của build | Cần cấu hình rõ integrationTest có thuộc check không |

**Test task thủ công** và **JVM Test Suite** đều là các cách cấu hình **một nhóm integration test cho Gradle**. Trong bài này cả hai đều dùng **JUnit Platform** để chạy JUnit 5. Khác biệt chính nằm ở cách khai báo và quản lý build, không phải cách viết assertion nghiệp vụ.

## 3. Cấu trúc thư mục và phân chia trách nhiệm

~~~text
inventory-service/
├─ build.gradle.kts
└─ src/
   ├─ main/
   │  ├─ java/                  # Ứng dụng production
   │  └─ resources/             # Cấu hình, migrations
   ├─ test/
   │  ├─ java/                  # Unit tests
   │  └─ resources/
   └─ integrationTest/
      ├─ java/                  # Integration tests
      └─ resources/
         └─ application-integration-test.yml
~~~

Ví dụ:

- **StockCalculatorTest** ở **src/test/java** kiểm tra hàm thuần và nhánh logic dùng mock.
- **ReservationPersistenceIT** ở **src/integrationTest/java** gọi controller, service, repository và PostgreSQL thật.
- **ReservationEventConsumerIT** kiểm tra Kafka consumer ghi DB, có thể nằm trong cùng suite nếu sử dụng môi trường và lịch chạy tương tự.
- **OrderInventorySystemIT** chạy hai ứng dụng thật; có thể thuộc một suite khác nếu cần môi trường triển khai và điều kiện chạy riêng.

Hậu tố **IT** giúp người đọc nhận diện, nhưng **không tự động** khiến Gradle chọn task integrationTest. Task sử dụng source set/suite hoặc filter đã cấu hình. Tương tự, **src/integrationTest/resources** chứa resource riêng của integration test, chứ không tự động xuất hiện trong unit test.

Integration test cần class từ **main**, nhưng **không mặc nhiên** nhìn thấy các helper trong **src/test/java**. Nếu cần dùng chung test data builder giữa các nhóm test, cân nhắc plugin **java-test-fixtures** hoặc module fixture riêng có dependency được khai báo rõ; tránh phụ thuộc ngầm vào output của source set test.

## 4. Cách A: tạo source set và Gradle Test task thủ công

Cách này cho phép điều khiển trực tiếp source set, classpath và task. Nó thích hợp khi dự án đã có cấu hình kiểm thử riêng hoặc cần điều chỉnh một số đặc tính của Gradle Test task.

### 4.1. Ví dụ build.gradle.kts

Ví dụ dùng Java plugin và JUnit Jupiter. Các phiên bản là **giá trị minh họa**, nên được quản lý đồng nhất bằng version catalog/BOM của dự án thay vì hiểu là phiên bản mới nhất.

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
    // Nếu có Spring/Testcontainers, khai báo test dependencies
    // tương ứng ở đây hoặc cấu hình integration riêng.
}

val integrationTestSourceSet = sourceSets.create("integrationTest") {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")

    // Integration test được biên dịch với class production.
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

// Chia sẻ dependency khai báo cho unit tests.
// Phần này KHÔNG chia sẻ class đã biên dịch từ src/test/java.
configurations.named(
    integrationTestSourceSet.implementationConfigurationName
) {
    extendsFrom(configurations.testImplementation.get())
}
configurations.named(
    integrationTestSourceSet.runtimeOnlyConfigurationName
) {
    extendsFrom(configurations.testRuntimeOnly.get())
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}

val integrationTestTask by tasks.registering(Test::class) {
    description = "Runs integration tests with real dependencies."
    group = "verification"

    testClassesDirs = integrationTestSourceSet.output.classesDirs
    classpath = integrationTestSourceSet.runtimeClasspath
    useJUnitPlatform()

    // Chỉ ràng buộc thứ tự nếu cả hai task được chọn.
    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

### 4.2. Phân tích cấu hình

1. **sourceSets.create("integrationTest")** quy định nơi biên dịch test code và lấy resource.
2. **compileClasspath += main.output** cho phép test truy cập các class production trong cùng project.
3. **runtimeClasspath += output + compileClasspath** chứa output và những dependency cần cho runtime.
4. **extendsFrom(testImplementation/testRuntimeOnly)** cho integration test sử dụng các thư viện test đã khai báo. Nó không làm các class từ **src/test/java** xuất hiện trên classpath.
5. **testClassesDirs** và **classpath** nối đúng compiled classes/runtime classpath vào task; thiếu có thể khiến test không được phát hiện hoặc thiếu class.
6. **useJUnitPlatform()** cho Gradle thực thi JUnit Jupiter.
7. **shouldRunAfter(test)** là quy tắc thứ tự khi cả hai task được chọn, không buộc integrationTest phải chạy test.
8. **check.dependsOn(integrationTestTask)** đưa integration test vào vòng đời verification của build.

Nếu dự án có **spring-boot-starter-test**, **Testcontainers JUnit Jupiter** và **Testcontainers PostgreSQL** trong **testImplementation**, việc kế thừa ở ví dụ trên giúp integration test sử dụng chúng. Nếu muốn nhóm integration test có dependency riêng, khai báo **integrationTestImplementation** và **integrationTestRuntimeOnly** thay vì kế thừa toàn bộ.

### 4.3. Khi nào không đưa integrationTest vào check?

Nếu CI có job riêng cung cấp Docker hoặc một bộ system integration test quá nặng để chạy trên mọi PR, có thể bỏ **dependsOn(integrationTestTask)** khỏi **check** và gọi **./gradlew integrationTest** ở job khác.

Điểm quan trọng: phải **có bước CI thật sự gọi integrationTest** tại thời điểm phù hợp. Nếu bỏ dependency và chỉ chạy **check**, custom integration test sẽ bị bỏ qua mà không báo lỗi.

## 5. Cách B: Gradle JVM Test Suite

**JVM Test Suite** cung cấp cú pháp khai báo suite ở mức cao hơn. Thay vì tự nối source set, configuration và Test task, bạn đăng ký một suite; Gradle quản lý các thành phần này theo mô hình thống nhất.

Với Gradle phiên bản hỗ trợ JVM Test Suite, có thể áp dụng plugin **id("jvm-test-suite")**. Java plugin trong các phiên bản Gradle phổ biến cũng tích hợp cơ chế test suite; khai báo tường minh ở đây giúp ý định dễ đọc.

### 5.1. Ví dụ build.gradle.kts với hai suite

~~~kotlin
plugins {
    java
    id("jvm-test-suite")
}

repositories {
    mavenCentral()
}

testing {
    suites {
        val test by getting(JvmTestSuite::class) {
            useJUnitJupiter("5.11.4")
        }

        val integrationTest by registering(JvmTestSuite::class) {
            useJUnitJupiter("5.11.4")

            dependencies {
                // Cho suite truy cập source và dependencies của ứng dụng.
                implementation(project())

                // Các version là ví dụ, cần đồng bộ với dự án.
                implementation(
                    "org.springframework.boot:spring-boot-starter-test:3.4.3"
                )
                implementation(
                    "org.testcontainers:junit-jupiter:1.20.4"
                )
                implementation(
                    "org.testcontainers:postgresql:1.20.4"
                )
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(tasks.named("test"))
                    }
                }
            }
        }
    }
}

// Custom suite không mặc nhiên được nối vào check.
tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

Sau khi cấu hình, Gradle sử dụng quy ước **src/integrationTest/java** và **src/integrationTest/resources** cho suite **integrationTest**, tạo target JVM mặc định và Test task **integrationTest**. Không cần tạo source set cùng tên thủ công.

**Lưu ý về phiên bản:** Ví dụ dùng Testcontainers Java **1.x** và một bộ phiên bản minh họa, không khẳng định đó là phiên bản mới nhất. Khi dự án sử dụng major version khác, cần kiểm tra artifact, package, API và sự tương thích với Gradle/Spring Boot hiện có. Nên dùng BOM/version catalog thống nhất để tránh kéo các phiên bản JUnit/Testcontainers xung đột.

### 5.2. Custom suite không mặc nhiên kế thừa testImplementation

Khác với ví dụ source set thủ công có cấu hình **extendsFrom**, custom JVM Test Suite cần khai báo dependency mà nó dùng:

- **implementation(project())** để test truy cập mã production của project hiện tại.
- **useJUnitJupiter(...)** để chọn framework JUnit Jupiter.
- **implementation(...)** để có Spring Boot Test và các module Testcontainers.
- **targets { all { testTask.configure { ... } } }** để cấu hình Test task mà suite tạo.

Nếu chỉ khai báo **testImplementation("...spring-boot-starter-test...")** trong project rồi chuyển test sang custom suite mà quên khai báo dependency phù hợp, có thể gặp lỗi không tìm thấy **SpringBootTest**, **JdbcTemplate** hoặc **PostgreSQLContainer**.

### 5.3. Không tạo trùng suite và task

Nếu JVM Test Suite đã đăng ký **integrationTest**, đừng lại gọi **sourceSets.create("integrationTest")** hoặc **tasks.register<Test>("integrationTest")** như cách thủ công. Hai cách cấu hình này là **hai lựa chọn riêng** cho cùng một nhóm test; tạo các đối tượng trùng tên có thể gây lỗi hoặc mâu thuẫn.

## 6. So sánh để ra quyết định

| Tiêu chí | Source set + Test task thủ công | JVM Test Suite |
|---|---|---|
| **Cách khai báo** | Tự tạo source set, classpath, configuration và Test task | Đăng ký suite, dependency, framework, target |
| **Thư mục nguồn** | Có thể tự chọn hoặc theo quy ước | Theo quy ước suite, như src/integrationTest/java |
| **JUnit Platform** | Cấu hình **useJUnitPlatform()** trên Test task | Cấu hình **useJUnitJupiter()** trên suite |
| **Dependency** | Có thể tự kế thừa testImplementation | Custom suite khai báo dependency riêng |
| **Truy cập mã production** | Thêm main.output vào classpath | Thêm implementation(project()) |
| **Tùy chỉnh task** | Trực tiếp trên Test task | Qua testTask của suite target |
| **Mở rộng nhiều nhóm test** | Mỗi nhóm phải tự nối nhiều thành phần | Đăng ký thêm suite theo nhu cầu |
| **Dự án hiện hữu** | Thuận lợi khi đã có source set/task tùy chỉnh | Cần rà soát lại cách khai báo dependencies |
| **Dự án mới** | Hữu ích khi cần kiểm soát sâu hoặc yêu cầu đặc biệt | Dễ quản lý nhiều nhóm test bằng mô hình thống nhất |

**Gợi ý chọn:** Nếu dự án đang có Test task thủ công rõ ràng và ổn định, không cần chuyển đổi chỉ để đổi cú pháp. Với dự án mới hoặc có các nhóm test như **integrationTest**, **contractTest**, **smokeTest**, JVM Test Suite có thể giúp tổ chức dependency và mục đích từng nhóm nhất quán hơn.

## 7. Ví dụ thực tế: API → Spring → PostgreSQL thật

Gradle chỉ điều khiển bài test được biên dịch và chạy. Phần **bằng chứng tích hợp** phải nằm trong assertion của JUnit. Xét Inventory Service giả định có **POST /v1/reservations**, nhận **orderId**, **sku**, **quantity**:

- Có stock **available = 3**; request **quantity = 2** trả **201** với **status=RESERVED**.
- Sau khi xử lý, available còn **1**, database có đúng **một reservation** của orderId.
- Migration đã tạo **stock(sku, available)** và **reservations(order_id, ...)**.

Đây là hợp đồng minh họa; endpoint, response và schema cần điều chỉnh theo ứng dụng thật.

### 7.1. JUnit test đặt trong src/integrationTest/java

~~~java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private final String suffix = UUID.randomUUID().toString();
    private final String sku = "SKU-IT-" + suffix;
    private final String orderId = "ORD-IT-" + suffix;

    @BeforeEach
    void givenStock() {
        jdbc.update(
            "insert into stock(sku, available) values (?, ?)",
            sku, 3
        );
    }

    @AfterEach
    void cleanData() {
        jdbc.update(
            "delete from reservations where order_id = ?",
            orderId
        );
        jdbc.update("delete from stock where sku = ?", sku);
    }

    @Test
    void reservationPersistsAndReducesStock() throws Exception {
        mvc.perform(post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {"orderId":"%s","sku":"%s","quantity":2}
                        """.formatted(orderId, sku)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("RESERVED"))
            .andExpect(jsonPath("$.reservationId").isNotEmpty());

        Integer available = jdbc.queryForObject(
            "select available from stock where sku = ?",
            Integer.class, sku
        );
        Integer count = jdbc.queryForObject(
            "select count(*) from reservations where order_id = ?",
            Integer.class, orderId
        );

        assertEquals(1, available);
        assertEquals(1, count);
    }
}
~~~

Ví dụ sử dụng **SpringBootTest**, **MockMvc**, **JdbcTemplate** và **PostgreSQL Testcontainers**. Nó yêu cầu Inventory Service, migration và các dependency tương ứng **đã tồn tại trong dự án**; đây không phải project có thể chạy độc lập nếu thiếu mã ứng dụng.

**Vì sao đây là integration test?** Request đi qua Spring MVC, application service, repository và PostgreSQL thật; assertion kiểm tra trạng thái DB sau API. **MockMvc** xử lý ở tầng servlet trong test process, không mở server mạng. Nếu muốn kiểm tra TCP/TLS/proxy, phải chạy HTTP server thực trong phạm vi test.

**Cô lập dữ liệu:** Test tạo SKU/orderId riêng, seed fixture xác định và xóa theo thứ tự phù hợp khóa ngoại. Nếu ứng dụng còn outbox, audit hoặc consumer bất đồng bộ, cleanup phải bao quát các tác động liên quan. Unique ID không tự làm mọi dependency độc lập.

**Transaction:** Không mặc định thêm **@Transactional** rồi kỳ vọng rollback của test dọn mọi thứ. Khi request chạy qua server/transaction khác hoặc Kafka consumer xử lý ở process khác, rollback do Spring TestContext quản lý không đảo ngược side effect đó. Đối với test cần chứng minh commit hoặc tính bền vững, phải quan sát state thực sau khi hành động hoàn tất.

### 7.2. Mở rộng sang Kafka

Nếu bài test kiểm tra **Inventory Consumer** nhận sự kiện từ Kafka, cần broker thật và cấu hình **spring.kafka.bootstrap-servers** bằng bootstrap servers do Testcontainers cấp. Trong test phải chờ listener sẵn sàng, publish event với eventId riêng và đợi trạng thái đích hội tụ bằng polling có timeout hữu hạn (ví dụ Awaitility).

Chỉ xác nhận producer đã gọi hàm publish hoặc Kafka đã chứa một message **không chứng minh consumer đã xử lý**. Với test replay, cần bằng chứng các bản tin liên quan đã được nhận/xử lý hoặc bỏ qua trước khi assert không có side effect trùng.

## 8. Chạy task, lọc test và đọc đúng kết quả

Với một trong hai cách cấu hình đã trình bày, ta có task **integrationTest** và trong ví dụ đã nối task/suite đó vào **check**.

~~~bash
# Chạy unit tests trong nguồn test mặc định.
./gradlew test

# Chỉ chạy nhóm integration tests.
./gradlew integrationTest

# Lọc một lớp cụ thể thuộc nhóm integrationTest.
./gradlew integrationTest --tests '*ReservationPersistenceIT'

# Chạy các verification task đã nối vào check.
./gradlew check

# Khi cần điều tra vấn đề cấu hình/test failure.
./gradlew integrationTest --info --stacktrace
~~~

Trên Windows, dùng **gradlew.bat** theo cách gọi shell phù hợp; nên dùng **Gradle Wrapper** đi kèm dự án để các máy cùng dùng phiên bản Gradle đã chọn.

| Lệnh | Thực thi gì? | Không được tự suy ra |
|---|---|---|
| **test** | Tập class của source set/suite test mặc định | Không tự chạy integrationTest riêng |
| **integrationTest** | Tập class được cấu hình cho task/suite integrationTest | Không chứng minh DB/broker sẵn sàng nếu bài test không thiết lập đúng |
| **integrationTest --tests ...** | Lọc lớp hoặc method trong task integrationTest | Không tìm class ở một source set không thuộc task |
| **check** | Các tác vụ verification đã được nối vào lifecycle | Không bao gồm integrationTest nếu thiếu cấu hình |
| **build** | Build lifecycle, thường có check với Java plugin | Không tự bảo đảm custom suite đã được nối vào check |

Nếu thấy **NO-SOURCE**, cần kiểm tra thư mục, source set/suite và test classes kỳ vọng. **UP-TO-DATE** có thể là kết quả hợp lệ của cơ chế incremental build; khi điều tra hãy kiểm tra inputs, outputs và bộ lọc test thay vì kết luận vội rằng không có test.

Một verification gate chỉ đáng tin nếu test thật sự được phát hiện, assertion thất bại làm task trả non-zero exit code và CI giữ được bằng chứng để điều tra.

## 9. Lựa chọn thứ ba khi chuyển tiếp: JUnit @Tag trên cùng source set

Nếu một dự án nhỏ đang để cả unit và integration test trong **src/test/java**, có thể dùng **@Tag("integration")** rồi chạy bằng hai Test task khác nhau. Đây là cách **thay thế tạm thời** cho source set hoặc JVM Test Suite riêng.

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class ReservationPersistenceIT {
    @Test
    void persistsThroughRepository() {
        // Đặt integration assertions ở đây.
    }
}
~~~

Kotlin DSL:

~~~kotlin
tasks.named<Test>("test") {
    useJUnitPlatform {
        excludeTags("integration")
    }
}

val integrationTest by tasks.registering(Test::class) {
    description = "Runs tests tagged integration."
    group = "verification"
    testClassesDirs = sourceSets.test.get().output.classesDirs
    classpath = sourceSets.test.get().runtimeClasspath

    useJUnitPlatform {
        includeTags("integration")
    }
    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTest)
}
~~~

Ở cách tag-only, cả hai task biên dịch **cùng source set test** và dùng chung dependencies, nhưng lọc các test bằng tag:

- **test** loại bỏ các test có tag integration.
- **integrationTest** chỉ nhận các test có tag integration.
- Một test quên tag có thể chạy vào nhóm sai; cùng source set làm ranh giới dependency và resource kém rõ.
- Nếu task tag-only được tạo bên cạnh một task **integrationTest** do JVM Test Suite sinh ra, sẽ gây xung đột tên; chọn một cơ chế điều phối.

Vì vậy, tag-only hợp với giai đoạn chuyển đổi. Khi bộ test phức tạp hơn hoặc cần container runtime khác nhau, source set hoặc JVM Test Suite riêng thường giúp ranh giới rõ hơn.

## 10. Phân biệt shouldRunAfter, mustRunAfter và dependsOn

Ba khái niệm thường gây nhầm khi thiết kế pipeline:

| Cấu hình Gradle | Ý nghĩa |
|---|---|
| **shouldRunAfter(test)** | Nếu hai task cùng xuất hiện trong task graph, Gradle ưu tiên thứ tự test trước integrationTest; đây là quy tắc thứ tự mềm |
| **mustRunAfter(test)** | Yêu cầu thứ tự mạnh hơn nếu hai task đều được chọn; vẫn không thêm task phụ thuộc |
| **dependsOn(test)** | Khi gọi task hiện tại, Gradle thêm test vào những task cần chạy trước |

Với nhiều pipeline, **shouldRunAfter** cộng với việc gọi **check** hoặc chọn cả hai task là đủ. Không nên ép **integrationTest.dependsOn(test)** nếu có một job CI muốn chạy integration test độc lập với unit test để điều tra hoặc tái chạy.

Thứ tự chạy Gradle cũng **không phải thứ tự nghiệp vụ**: integration test không được giả định một unit test trước đó đã tạo fixture hoặc ghi database. Mỗi integration test phải dựng được trạng thái bắt đầu độc lập.

Khi assertion thất bại, Gradle Test task thông thường làm task fail và trả exit code khiến CI báo lỗi. **ignoreFailures = true** có thể che vi phạm của một verification gate; không nên bật nó trên bộ test bảo vệ chất lượng mà không có một cơ chế báo lỗi bắt buộc khác.

## 11. Báo cáo JUnit và cách chẩn đoán lỗi

Thông thường mỗi Test task có report riêng theo tên:

~~~text
build/
├─ reports/
│  └─ tests/
│     ├─ test/index.html
│     └─ integrationTest/index.html
└─ test-results/
   ├─ test/                 # Kết quả máy đọc được
   └─ integrationTest/      # Kết quả máy đọc được
~~~

Khi task fail trong CI, nên thu thập **JUnit XML**, HTML report khi phù hợp, ứng dụng/container log và correlation ID hoặc test ID. Có thể cấu hình thông tin lỗi của task:

~~~kotlin
tasks.named<Test>("integrationTest") {
    testLogging {
        events("failed", "skipped")
        showExceptions = true
        showCauses = true
        showStackTraces = true
    }
}
~~~

Giữ dữ liệu demo/fixture tách khỏi secret production; log kết nối/test phải tránh tiết lộ token, password hoặc dữ liệu nhạy cảm.

### Các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cần kiểm tra |
|---|---|---|
| **Task integrationTest not found** | Chưa đăng ký task/suite hoặc đang gọi nhầm module | Gradle tasks, plugin, đúng build script |
| **NO-SOURCE** | Thư mục nguồn sai hoặc chưa có class test ở source set/suite | Path src/integrationTest/java, file test, compiled classes |
| **JUnit test không phát hiện** | Thiếu JUnit Platform/engine, annotation hoặc filter sai | useJUnitPlatform/useJUnitJupiter, runtime dependencies, @Tag |
| **Không tìm thấy SpringBootTest** | Custom source set/suite thiếu Spring dependency | integrationTestImplementation hoặc suite dependencies |
| **Không tìm thấy class production** | Manual source set thiếu main.output hoặc suite thiếu implementation(project()) | compile/runtime classpath |
| **Docker daemon unavailable** | Runner không có container runtime hoặc không đủ quyền | Docker/runtime, quyền của job, resource runner |
| **PostgreSQL connection refused** | Hardcode host/port, container chưa ready hoặc context giữ URL cũ | DynamicPropertySource, container lifecycle, readiness |
| **Table does not exist** | Migration chưa chạy, schema nhầm, datasource sai | Flyway/Liquibase log, JDBC URL, Spring profile |
| **Test riêng xanh nhưng cả suite đỏ** | Dữ liệu fixture dùng chung, cleanup lỗi hoặc container/context cache sai | Test ID, trạng thái DB, thứ tự test, scope container |
| **Kafka timeout** | Consumer chưa subscribe, sai topic/group/serializer hoặc xử lý lỗi | Listener logs, topic, offset, eventId, retry |
| **check báo xanh nhưng không chạy integration** | Custom task chưa nối vào check hoặc CI chỉ gọi task khác | Task graph thực tế và pipeline |

**Vấn đề đặc biệt với Spring TestContext cache:** Nếu ApplicationContext được tái sử dụng giữa nhiều test class nhưng mỗi class quản lý **static @Container** riêng và container trước đã dừng, datasource cache có thể tiếp tục trỏ đến container không còn hoạt động. Cần tổ chức lifecycle container phù hợp với phạm vi context, hoặc làm mới context khi connection details thay đổi. **@DirtiesContext** có thể hữu ích trong một số trường hợp nhưng lạm dụng sẽ khiến suite chậm.

## 12. Thiết kế pipeline CI theo chi phí và rủi ro

Một quy trình có thể phân tầng:

~~~mermaid
flowchart TD
    A[Pull request] --> B[Compile + unit test]
    B --> C{Unit test đạt?}
    C -->|Không| D[Fail sớm]
    C -->|Có| E[Integration test với DB/broker thật]
    E --> F{Integration test đạt?}
    F -->|Không| G[Lưu report + logs]
    F -->|Có| H[Build artifact]
    H --> I[Deploy vào môi trường tích hợp]
    I --> J[System integration smoke]
    J --> K{Luồng thật đạt?}
    K -->|Không| G
    K -->|Có| L[Cho phép bước tiếp theo]
~~~

Pipeline này là ví dụ về **thứ tự vận hành**, không phải Gradle tự động deploy sau check. Tổ chức cần cấu hình từng job và môi trường tương ứng.

| Giai đoạn | Lệnh tham khảo | Môi trường | Bằng chứng |
|---|---|---|---|
| Feedback nhanh | **./gradlew test** | JDK, không cần Docker nếu unit tests thuần | Logic và nhánh nhỏ đạt |
| Component integration | **./gradlew integrationTest** | JDK, container runtime, PostgreSQL/Kafka cần thiết | Migration, persistence, transaction, messaging |
| Verification tổng hợp | **./gradlew check** | Theo tất cả task được nối vào check | Gate build trên những kiểm tra đã chọn |
| System smoke sau deploy | Suite/task hoặc công cụ riêng | Nhiều service thật và mạng môi trường tích hợp | Tương tác API, cấu hình mạng/auth, trạng thái liên hệ thống |

Một bộ integration test dùng Testcontainers để chạy **PostgreSQL thật** nhưng chỉ khởi ứng dụng Order vẫn là kiểm thử tương tác các thành phần của **Order**. Nó chưa chứng minh Inventory System thật nhận thông điệp và xử lý đúng. Cần đưa cả hai hệ thống vào phạm vi kiểm thử nếu muốn kết luận liên hệ thống.

### 12.1. Điều kiện hạ tầng cho Testcontainers

- CI runner có container runtime, quyền cần thiết và đủ CPU/RAM/disk.
- Image được chọn bằng version phù hợp; tránh tag **latest** nếu cần khả năng tái lập.
- JDBC URL hoặc Kafka bootstrap servers lấy động từ container; không hardcode port máy developer.
- Phải có readiness của database/broker và trạng thái subscription của consumer nếu liên quan đến thời điểm phát event.
- Migration/fixture chạy xác định; không dựa vào dữ liệu của lần chạy trước.
- Polling bất đồng bộ có deadline và logs phục vụ chẩn đoán khi timeout.

### 12.2. Không khởi động mọi dependency cho mọi test

Nếu **ReservationPersistenceIT** chỉ kiểm tra JPA và transaction, nó có thể cần PostgreSQL thật nhưng không cần Kafka. Nếu **ReservationEventConsumerIT** kiểm tra consumer Kafka ghi DB, khi đó cần broker và database. Có thể chia **databaseIntegrationTest**, **messagingIntegrationTest** hoặc **systemSmokeTest** thành các nhóm riêng nếu dependency và lịch chạy thực sự khác.

Chia nhóm là quyết định kiến trúc có chi phí. Không tạo hàng loạt suite chỉ khác tên nhưng cùng nguồn, dependency và lịch chạy vì làm build khó bảo trì hơn.

### 12.3. Parallel execution và dữ liệu dùng chung

Gradle có thể chạy task/test worker song song khi cấu hình phù hợp. Điều này không tự cô lập database, Kafka topic, consumer group hoặc cache. Hai test khác nhau cùng sửa một SKU vẫn có thể đụng độ dù orderId riêng.

Trong **một** scenario kiểm tra hai đơn tranh đơn vị hàng cuối, cả hai request cần chia sẻ SKU có chủ đích. Giữa **hai** scenario độc lập, phải cấp SKU, namespace, topic hoặc tài nguyên riêng. Nếu dùng rollback test với request chạy ở server/process khác, side effect có thể vẫn tồn tại và làm test tiếp theo sai.

## 13. Bài tập thực hành

### Bài tập A: chọn mô hình build

Một project Spring Boot có **180 unit tests**, **40 PostgreSQL integration tests** và **10 Kafka consumer tests**. Pull request cần feedback nhanh; CI có Docker nhưng một số máy developer không có container runtime.

Hãy đề xuất cấu trúc source sets hoặc JVM Test Suites, dependencies cho từng nhóm, task nào thuộc **check** và lệnh của từng CI job. Bảo đảm người dùng vẫn chạy được unit test trên máy không có Docker, trong khi pipeline quan trọng không bỏ qua integration test.

**Gợi ý:** Dùng **test** cho unit tests và **integrationTest** cho các bài có phụ thuộc thật; nếu không gắn integrationTest vào check, phải có job bắt buộc gọi nó. Có thể chia riêng Kafka suite khi khác biệt về thời gian chạy và tài nguyên đủ lớn.

### Bài tập B: tìm phần còn thiếu của Test task

Xét đoạn cấu hình:

~~~kotlin
val integrationTestSourceSet = sourceSets.create("integrationTest")

tasks.register<Test>("integrationTest") {
    useJUnitPlatform()
}
~~~

Hãy chỉ ra các phần cần bổ sung: **main output trong compile/runtime classpath**, **dependencies của integrationTest**, **testClassesDirs**, **runtime classpath của task**, điều kiện nối vào **check** và cách xác minh test đã được chạy.

**Gợi ý:** Tạo task chỉ có tên integrationTest không làm Gradle tự đoán đúng các class và thư viện cần tải.

### Bài tập C: test flaky trong CI

**ReservationPersistenceIT** chạy riêng thành công nhưng khi chạy toàn suite xảy ra **duplicate key**, **table does not exist** hoặc **connection refused** ngẫu nhiên. Có một test **@Transactional** vẫn để lại Kafka message sau khi rollback.

Hãy phân tích riêng:

1. Dữ liệu fixture dùng chung và cleanup thiếu.
2. Sai datasource/schema hoặc migration chưa hoàn tất.
3. Spring context cache giữ JDBC URL của container đã dừng.
4. Transaction test không bao trùm consumer hoặc HTTP server khác.

Đề xuất cách kiểm chứng bằng report, log container, test ID, JDBC URL và trạng thái DB trước/sau mỗi bài.

## 14. Checklist trước khi đưa integrationTest vào build và CI

- [ ] Chọn một mô hình chính: **Test task + source set** hoặc **JVM Test Suite** cho integrationTest.
- [ ] Source set/suite truy cập được mã production và resources cần thiết.
- [ ] JUnit Platform/Jupiter, Spring TestContext, Testcontainers và runtime dependencies được đặt đúng classpath.
- [ ] Test task có đúng **testClassesDirs/classpath** hoặc do JVM Test Suite tạo target phù hợp.
- [ ] Custom suite không bị cấu hình trùng task/source set tên integrationTest.
- [ ] **check** có chạy integrationTest hay CI có job riêng gọi task đó đã được quyết định rõ.
- [ ] Test thực sự được phát hiện; khi assertion fail, verification gate phải fail.
- [ ] CI có container runtime phù hợp nếu test dùng PostgreSQL/Kafka thật.
- [ ] Host, port, JDBC URL và bootstrap servers lấy động từ Testcontainers.
- [ ] Spring context, container lifecycle và fixture setup/cleanup đủ ổn định.
- [ ] Negative test kiểm tra không có side effect ngoài ý muốn; positive test quan sát state thật.
- [ ] Test messaging bất đồng bộ có readiness, polling, deadline và bằng chứng xử lý event.
- [ ] Unit tests có thể chạy độc lập và không cần fixture/database của integration test.
- [ ] Log và báo cáo **test/integrationTest** được thu riêng khi CI thất bại.
- [ ] Chạy song song không gây va chạm dữ liệu giữa những scenario độc lập.
- [ ] Phạm vi test được gọi tên đúng: DB/broker thật không tự đồng nghĩa với nhiều hệ thống thật.

**Ghi nhớ:** **Gradle Test task** hoặc **JVM Test Suite** quyết định test **được biên dịch, nhận dependency, chạy và báo cáo thế nào**. **JUnit** định nghĩa phép kiểm chứng, **Spring TestContext** dựng ứng dụng, còn **Testcontainers** tạo dependency thật. Cấu hình tốt giúp developer chủ động chạy đúng bộ test và giúp CI có bằng chứng tích hợp rõ ràng trước bước triển khai.
