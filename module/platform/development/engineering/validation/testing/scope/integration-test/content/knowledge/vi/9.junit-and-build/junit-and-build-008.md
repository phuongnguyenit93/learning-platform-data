# Truyền endpoint, system property và JVM argument

## 1. Bài toán: cấu hình nào thực sự đến được integration test?

Kiểm thử tích hợp khác unit test ở chỗ nó phải kết nối tới các thành phần thật hoặc tương đương thật: HTTP API, PostgreSQL, Kafka, HTTP stub và đôi khi cả một dịch vụ đã triển khai trong môi trường staging. Địa chỉ và cổng của các thành phần này có thể thay đổi giữa máy lập trình viên, CI runner, container và pipeline.

Một lỗi rất thường gặp là người chạy truyền `-Dit.base-url=http://localhost:9000` vào lệnh Gradle, nhưng trong JUnit, `System.getProperty("it.base-url")` vẫn trả về `null`. Nguyên nhân: **tiến trình Gradle và JVM thực thi test không nhất thiết là cùng một tiến trình**. Một lỗi khác là tự điền `localhost:5432` vào test khi PostgreSQL Testcontainers sử dụng một cổng được ánh xạ động.

Bài học thuộc chương **JUnit và build** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu của mô-đun là thiết kế integration test xác minh tương tác thực giữa API, service, database, messaging và các phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, để chạy ổn định trong CI.

Sau bài này, người học có thể:

1. Phân biệt **endpoint**, **environment variable**, **Java system property**, **JVM argument**, **application argument** và **Gradle/Maven build property**.
2. Truyền cấu hình đúng đến **JVM của JUnit test**, chứ không chỉ đến tiến trình build.
3. Cấu hình endpoint động của PostgreSQL/Kafka/HTTP stub qua Spring TestContext và Testcontainers.
4. Phân biệt khi nào cần truyền URL của **ứng dụng đang được test**, khi nào cần truyền URL của **dependency mà ứng dụng gọi ra**.
5. Kiểm tra lỗi cấu hình và viết pipeline không phụ thuộc port cố định, không làm lộ secret hoặc vô tình gọi môi trường production.

## 2. Vẽ sơ đồ các tiến trình và ranh giới cấu hình

Trước khi chọn cú pháp `-D`, cần biết ai đang chạy ở đâu.

~~~mermaid
flowchart TD
    U["Shell / IDE / CI job"] --> B["Gradle hoặc Maven build process"]
    B --> J["Forked JVM: JUnit + Spring TestContext"]
    J --> S["Spring Boot app khởi động trong test"]
    J --> C["Testcontainers: PostgreSQL / Kafka"]
    J --> W["HTTP stub: WireMock"]
    S --> C
    S --> W
    B -. "Cấu hình build, không tự động là cấu hình test worker" .-> J
    R["Môi trường staging bên ngoài"] -. "Test HTTP từ xa: it.base-url" .-> J
~~~

Trong sơ đồ:

- **Shell/CI** định nghĩa environment variables và gọi lệnh build.
- **Build process** đọc tham số của Gradle/Maven, cấu hình task/plugin và có thể tạo các JVM khác để chạy test.
- **Test JVM** chứa JUnit, Spring TestContext và các system properties **của chính nó**.
- **Ứng dụng Spring khởi động trong `@SpringBootTest`** có thể nằm cùng test JVM nhưng chạy HTTP server trên thread khác; Spring có cơ chế property resolution riêng.
- **PostgreSQL/Kafka container** hoặc HTTP stub có endpoint riêng, thường được cấp phát động.
- **Ứng dụng triển khai bên ngoài** có endpoint khác với dependency của test.

Phần lớn lỗi “tôi đã truyền property mà test không nhìn thấy” là lỗi **nhầm ranh giới tiến trình**. Phần lớn lỗi “CI kết nối sai cổng” là lỗi **nhầm ranh giới mạng**.

## 3. So sánh các kênh truyền cấu hình

| Kênh | Ví dụ | Ai đọc được? | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Environment variable** | `IT_BASE_URL=http://test-api:8080` | Tiến trình nhận biến môi trường và các process con nếu được kế thừa/truyền | Phù hợp cấu hình CI, token/credential qua secret store |
| **Java system property** | `-Dit.base-url=http://test-api:8080` | JVM nhận tham số đó; đọc bằng `System.getProperty` | Là trạng thái **theo JVM**; phải đến đúng test JVM |
| **JVM argument** | `-Xmx768m`, `-ea`, `--add-opens=...` | JVM khi khởi động | Điều chỉnh runtime, không phải tham số nghiệp vụ thông thường |
| **Application argument** | `--server.port=9090` sau `-jar` | Phương thức `main(String[] args)`, Spring Boot nếu được truyền vào app | Không tự động đến JUnit hay process khác |
| **Gradle project property** | `-PitBaseUrl=http://test-api:8080` | Build script Gradle | Cần ánh xạ bằng `systemProperty(...)` hoặc `environment(...)` tới task `Test` |
| **Gradle JVM system property** | `./gradlew -Dit.base-url=... test` | Gradle JVM/daemon theo cấu hình | **Không được giả định** tự chuyển sang forked Test JVM |
| **Maven user property** | `mvn -Dit.base-url=... verify` | Maven build/plugin | Nên cấu hình Surefire/Failsafe chuyển giá trị cho test JVM rõ ràng |
| **Spring property** | `spring.datasource.url`, `clients.email.base-url` | Spring `Environment` trong application context | Có thể đến từ file, environment, system properties, test annotations hoặc dynamic source |
| **JUnit Platform configuration** | `junit.jupiter.execution.parallel.enabled=false` | JUnit Platform/Jupiter | Điều khiển engine test, không thay thế property nghiệp vụ của Spring |

Hai khái niệm dễ lẫn:

- `-Dname=value` là **một JVM launch option dùng để tạo Java system property**. Nó cũng là dạng cú pháp được Gradle/Maven nhận trong lệnh build, nhưng tác động đến process nào phụ thuộc cách build tool xử lý.
- `-Xmx768m` là **JVM argument** điều chỉnh heap. `System.getProperty("Xmx")` không phải cách đọc heap. Dùng `Runtime.getRuntime().maxMemory()` nếu muốn kiểm tra bộ nhớ tối đa thực tế.

### Ví dụ: JVM argument trước, application argument sau

~~~bash
java -Xms128m -Xmx768m -Dspring.profiles.active=it \
  -jar order-service.jar --server.port=9090
~~~

Trong một shell hỗ trợ dấu nối dòng trên, `-Xms`, `-Xmx` và `-Dspring.profiles.active` dành cho JVM khởi động ứng dụng; `--server.port` là application argument do Spring Boot hiểu. Khi chạy JUnit qua Gradle, không copy nguyên cụm `--server.port` vào `jvmArgs` và kỳ vọng JUnit hiểu nó.

> Trên PowerShell/Windows, lệnh nối dòng khác Bash. Hãy dùng một dòng hoặc cú pháp nối dòng phù hợp shell đang sử dụng.

## 4. Nhận diện endpoint nào cần truyền

Một test có thể có **ba endpoint khác nhau**:

1. **Endpoint của SUT** (system under test): địa chỉ được test gọi đến, ví dụ `https://orders-staging.example.test` khi test một service đã deploy.
2. **Endpoint của dependency**: datasource URL PostgreSQL, Kafka bootstrap servers hoặc Email API stub mà ứng dụng dưới kiểm thử gọi ra.
3. **Endpoint phụ trợ của test harness**: WireMock admin/request journal, broker consumer dành riêng cho test, metrics/test coordination.

| Tình huống | Cần truyền gì? | Không nên làm gì? |
| --- | --- | --- |
| `@SpringBootTest(RANDOM_PORT)` | Spring tự tạo cổng HTTP; test dùng `TestRestTemplate` hoặc `@LocalServerPort` | Hard-code `http://localhost:8080` cho SUT |
| API đã chạy ở staging | Truyền `it.base-url` để JUnit biết địa chỉ SUT | Dùng mặc định URL production khi property thiếu |
| PostgreSQL Testcontainers | Dùng `postgres.getJdbcUrl()`, username, password qua dynamic properties | Giả định container luôn ở `localhost:5432` |
| Kafka Testcontainers | Dùng giá trị bootstrap servers của container cho Spring Kafka | Hard-code `localhost:9092` trên CI |
| Email/Payment HTTP stub | Truyền URL stub vào cấu hình outbound client của Spring | Vẫn để client thực gọi dịch vụ ngoài do thiếu override |
| SUT chạy bên trong Docker network | Chọn hostname/alias mà **SUT trong network** nhìn thấy | Dùng `localhost` của host để trỏ sang container khác mà không ánh xạ |

**Quy tắc:** endpoint được truyền phải là địa chỉ **nhìn từ tiến trình tiêu thụ nó**. `localhost` bên trong một container không có nghĩa là `localhost` trên máy CI, và cũng không mặc nhiên là địa chỉ của container PostgreSQL khác.

## 5. Gradle: truyền property đến đúng JVM của JUnit

Gradle thường chạy test bằng một hoặc nhiều **forked test JVMs**. Vì vậy, giá trị xuất hiện ở Gradle daemon không được coi là tự động có mặt trong `System.getProperty` của JUnit test.

### 5.1. Ví dụ với task `integrationTest` đã tồn tại

Giả sử dự án đã cấu hình task Gradle kiểu `Test` tên là `integrationTest`. Trong `build.gradle.kts`:

~~~kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    // Đọc Gradle project property và chuyển sang test JVM.
    val baseUrl = providers.gradleProperty("itBaseUrl").orNull
    if (!baseUrl.isNullOrBlank()) {
        systemProperty("it.base-url", baseUrl)
    }

    val timeoutMs = providers.gradleProperty("itConnectTimeoutMs").orNull
    if (!timeoutMs.isNullOrBlank()) {
        systemProperty("it.connect-timeout-ms", timeoutMs)
    }

    // Tùy chỉnh chính JVM thực thi JUnit:
    minHeapSize = "128m"
    maxHeapSize = "768m"
    jvmArgs("-ea")
}
~~~

Lệnh chạy:

~~~bash
./gradlew integrationTest \
  -PitBaseUrl=http://127.0.0.1:9080 \
  -PitConnectTimeoutMs=5000 \
  --tests "com.example.it.OrderApiIT"
~~~

Với cấu hình này:

- `-PitBaseUrl=...` được Gradle đọc, sau đó `systemProperty("it.base-url", baseUrl)` truyền giá trị tới **test JVM**.
- `System.getProperty("it.base-url")` trong JUnit nhận URL đã truyền.
- `-PitConnectTimeoutMs=5000` được ánh xạ thành `it.connect-timeout-ms`.
- `minHeapSize`, `maxHeapSize` và `jvmArgs` tác động tới JVM chạy task test, không phải business properties của API.

**Điều kiện:** ví dụ `tasks.named<Test>("integrationTest")` chỉ hợp lệ khi task này **đã được đăng ký**. Nếu dự án chỉ có task `test`, thay bằng `tasks.named<Test>("test")` và chọn class thuộc source set của task đó. Việc tạo một source set và task `integrationTest` mới là phần cấu hình build riêng; không tự giả định nó có sẵn.

### 5.2. Truyền dạng `-D` của Gradle khi có chủ đích

Nếu quy ước của dự án dùng:

~~~bash
./gradlew integrationTest -Dit.base-url=http://127.0.0.1:9080
~~~

Hãy ánh xạ **system property của Gradle process** vào task:

~~~kotlin
tasks.named<Test>("integrationTest") {
    val fromGradleJvm = providers.systemProperty("it.base-url").orNull
    if (!fromGradleJvm.isNullOrBlank()) {
        systemProperty("it.base-url", fromGradleJvm)
    }
}
~~~

Nếu thiếu ánh xạ này hoặc một cơ chế chuyển tiếp khác được cấu hình rõ, việc truyền `-D` cho Gradle **không phải bằng chứng** JUnit test worker đã nhận property.

### 5.3. Phân biệt ba vùng cấu hình Gradle

| Cú pháp/thuộc tính | Tác động chính | Dùng khi |
| --- | --- | --- |
| `-Pname=value` / `providers.gradleProperty(...)` | Build project configuration | Người chạy chọn môi trường; build script chuyển giá trị |
| `-Dname=value` / `providers.systemProperty(...)` | System property của JVM chạy Gradle | Build logic cần đọc property hoặc chuyển tiếp có chủ đích |
| `systemProperty("name", value)` trong task `Test` | JVM chạy JUnit | Test/Spring cần property cụ thể |
| `environment("NAME", value)` trong task `Test` | Environment của JVM chạy JUnit | Test cần environment variable riêng |
| `jvmArgs(...)` / `maxHeapSize` trong task `Test` | JVM flags của test worker | Heap, module access hoặc JVM behavior |
| `org.gradle.jvmargs` | JVM của Gradle daemon | Điều chỉnh heap và flags của build daemon, **không thay cho Test.jvmArgs** |
| `--tests "package.ClassName"` | Lọc test method/class | Chạy subset JUnit, **không phải JVM arg** |

Nếu test profile phải được bật ở Spring, có thể truyền `spring.profiles.active` bằng `systemProperty(...)` của task test hoặc dùng `@ActiveProfiles("it")` khi profile gắn cố định với lớp test. Không cần làm cả hai nếu chúng dễ gây mâu thuẫn.

### 5.4. Không đưa credential vào command line khi có lựa chọn tốt hơn

Các URL có token, password hoặc API key không nên được ghi trong command line hay log của CI. Khi cần secret, dùng secret store của CI cung cấp **environment variable** (hoặc file credential có quyền hạn thích hợp) cho tiến trình test:

~~~kotlin
tasks.named<Test>("integrationTest") {
    val token = providers.environmentVariable("IT_API_TOKEN").orNull
    if (!token.isNullOrBlank()) {
        environment("IT_API_TOKEN", token)
    }
}
~~~

Bản thân code test nên đọc token qua cấu hình an toàn của ứng dụng, không in nguyên value trong assertion failure, URL query string hoặc log. Không commit secret vào `application-it.yml`.

## 6. Maven: cấu hình Surefire/Failsafe và system properties

Trong Maven, unit tests thường chạy qua Surefire, còn integration tests được tách vào Failsafe với vòng đời `integration-test` và `verify`. Điều quan trọng là **khai báo system property muốn test JVM nhận** trong cấu hình plugin, thay vì trông chờ mọi tham số build đều trở thành runtime property.

Ví dụ một đoạn `pom.xml` khi dự án đã quản lý version của Failsafe plugin:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-failsafe-plugin</artifactId>
  <configuration>
    <systemPropertyVariables>
      <it.base-url>${it.base-url}</it.base-url>
      <it.connect-timeout-ms>${it.connect-timeout-ms}</it.connect-timeout-ms>
    </systemPropertyVariables>
    <argLine>-Xmx768m</argLine>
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

Lệnh minh họa:

~~~bash
mvn verify \
  -Dit.base-url=http://127.0.0.1:9080 \
  -Dit.connect-timeout-ms=5000
~~~

- Maven nhận các user properties và plugin ánh xạ chúng qua `systemPropertyVariables`.
- `argLine` quy định JVM options cho quá trình chạy test forked (nếu cấu hình fork phù hợp). Khi dự án dùng công cụ instrumentation như JaCoCo, phải tích hợp `argLine` với cấu hình công cụ đó, không ghi đè cẩu thả.
- Kết quả integration test thường cần chạy tới pha `verify` để Failsafe báo kết quả kiểm thử theo vòng đời mong đợi.
- Trong ví dụ, hai property bắt buộc phải được truyền giá trị hợp lệ; khi không được cung cấp, không nên mặc định một URL ngoài ý muốn. Cấu hình thực tế cần có validation/fail-fast.

Nếu dùng Surefire cho test nằm trong task `test`, cấu hình tương tự dưới plugin `maven-surefire-plugin`. Các quy tắc chọn class, tên tập tin `*IT` và profile build cần tuân theo cấu hình thực của dự án; không suy ra tất cả project Maven đều mặc định chạy integration test.

## 7. Spring TestContext: nguồn property và thứ tự áp dụng

Cấu hình từ build chỉ có giá trị khi Spring đọc đúng tên property.

Các nguồn thường dùng trong integration test:

- `application.yml` và `application-it.yml`: giá trị mặc định theo profile, thích hợp cho cấu hình ổn định và không nhạy cảm.
- `@ActiveProfiles("it")`: khai báo profile cho một lớp test Spring.
- `@SpringBootTest(properties = "...")` hoặc `@TestPropertySource(properties = "...")`: cấu hình tĩnh dành riêng cho test.
- `@DynamicPropertySource`: truyền **giá trị động** từ container, stub hoặc nguồn khởi tạo lúc runtime vào Spring `Environment`.
- Environment variables và JVM system properties: cấu hình từ CI hoặc task build.
- Spring Boot application arguments: áp dụng cho ứng dụng được khởi động cùng các arguments đó; không tự động là arguments của Gradle task.

### Ví dụ về một property có nhiều nguồn

Giả sử `clients.email.base-url` được khai báo trong `application-it.yml`, đồng thời test định nghĩa bằng `@DynamicPropertySource`. Trong Spring TestContext, dynamic property có mức ưu tiên cao đối với các nguồn cấu hình test phổ biến; giá trị được cấp từ stub sẽ được sử dụng khi bean HTTP client được khởi tạo.

Không nên dựa vào trí nhớ về thứ tự ưu tiên để khắc phục config trùng lặp: **thiết kế một nguồn chịu trách nhiệm cho mỗi endpoint trong từng loại test**, sau đó assert hoặc log *tên nguồn và endpoint đã rút gọn an toàn* khi cần debug. Tránh cấu hình cùng một endpoint ở Gradle, profile, environment và annotation rồi không biết nguồn nào đang thắng.

**Quan trọng:** Spring bean đọc cấu hình khi application context khởi tạo có thể đã giữ giá trị URL trong field hoặc constructor. Gọi `System.setProperty(...)` sau khi context đã được dựng **không bảo đảm** làm endpoint đang sử dụng thay đổi. Hơn nữa, `System.setProperty` là trạng thái toàn JVM, dễ gây race nếu JUnit chạy song song. Truyền property **trước** khi tạo context, hoặc dùng cơ chế override được TestContext quản lý.

## 8. Testcontainers: ưu tiên endpoint động thay vì hard-code port

### 8.1. PostgreSQL Testcontainers kết hợp @DynamicPropertySource

Ví dụ sau kiểm tra luồng Spring Boot HTTP → service → PostgreSQL. Database được Testcontainers cấp endpoint khi chạy; JUnit không phải truyền `jdbc:postgresql://localhost:5432/...` bằng tay.

Giả định ứng dụng có `POST /orders` và migration tạo `products(sku, price, stock)`, `orders(id, request_key, total_amount, ...)` và outbox. Cấu hình `app.outbox.publisher.enabled=false` trong ví dụ chỉ là **test switch giả định**, không phải thuộc tính chuẩn của Spring Boot; nó tạm dừng publisher để kiểm tra riêng transaction database.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderApiIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void configureDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    @Test
    void createsOrderUsingDynamicallyMappedDatabase() {
        String sku = "SKU-" + UUID.randomUUID();
        String requestKey = "it-" + UUID.randomUUID();

        // Fixture đã commit; tránh transaction test chưa commit
        // khiến server thread không thấy dữ liệu.
        jdbc.update(
            "INSERT INTO products(sku, price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), 5
        );

        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var payload = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers), String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );

        assertThat(count).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("250000.00");
    }
}
~~~

**Những gì ví dụ chứng minh:**

1. `PostgreSQLContainer` sở hữu database test với port ánh xạ động; `@DynamicPropertySource` chuyển URL, username/password tương ứng vào **Spring context của ứng dụng**.
2. `TestRestTemplate` kết nối HTTP server được Spring Boot khởi tạo trên `RANDOM_PORT`; không cần `it.base-url` cho **SUT nhúng trong test này**.
3. SQL assertion thực sự đọc PostgreSQL sau request, thay vì chỉ kiểm tra mock invocation.
4. `@DirtiesContext(AFTER_CLASS)` được dùng để hạn chế cached context trỏ vào container class-scoped đã dừng. Nếu suite dùng chiến lược container chung theo JVM, lựa chọn context lifecycle có thể khác.
5. Test chưa kiểm tra Kafka/email và không minh họa cleanup toàn bộ schema. Với suite lớn/chạy song song, fixture phải được dọn theo request key hoặc dùng database/schema riêng.

Không dùng `@Transactional` trên test method để trông đợi rollback request HTTP: `RANDOM_PORT` xử lý request ở thread/transaction khác. Với môi trường Testcontainers tạm thời, có thể bỏ toàn bộ DB sau class, nhưng các test dùng chung class vẫn phải cô lập dữ liệu.

### 8.2. Kafka Testcontainers và địa chỉ bootstrap

Để kiểm tra publisher hoặc consumer qua Kafka thật, truyền **bootstrap servers mà Kafka container báo về** cho cấu hình Spring:

~~~java
@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
        "spring.kafka.bootstrap-servers",
        kafkaContainer::getBootstrapServers
    );
}
~~~

Đoạn mã giả định `kafkaContainer` là container Kafka được test harness khởi động đúng lifecycle. API khởi tạo Kafka container và package class cụ thể tùy phiên bản Testcontainers; phải chọn dependency tương thích và không đưa một biến chưa khởi tạo vào dự án thật.

Nếu JUnit chạy trên host còn ứng dụng chạy **bên trong container khác**, địa chỉ broker từ góc nhìn host không nhất thiết là địa chỉ ứng dụng bên trong Docker network có thể dùng. Khi đó cần cấu hình network alias/advertised listeners và endpoint theo ranh giới mạng của SUT, không đơn giản copy `localhost`.

### 8.3. HTTP stub có cổng ngẫu nhiên

Với WireMock chạy cổng động, test harness phải truyền URL stub vào **outbound client**:

~~~java
// Giả sử emailStub được tạo và start trước khi Spring context sử dụng.
@DynamicPropertySource
static void outboundProperties(DynamicPropertyRegistry registry) {
    registry.add("clients.email.base-url", emailStub::baseUrl);
}
~~~

Tên `clients.email.base-url` là cấu hình **giả định của ứng dụng**, không phải thuộc tính Spring Boot có sẵn. Thời điểm start stub phải bảo đảm `baseUrl()` hợp lệ trước khi Spring tạo HTTP client. Dừng stub sau khi các tác vụ bất đồng bộ và application context không còn dùng nó; nếu context cache vượt vòng đời stub, lớp test tiếp theo có thể giữ URL cũ.

Các dependency hiện đại có thể được Spring Boot tự nối bằng cơ chế service connection khi được cấu hình phù hợp. Dù dùng service connection hay `@DynamicPropertySource`, nguyên tắc vẫn là: **runtime tạo endpoint, Spring nhận endpoint, test xác minh đường đi thực**.

## 9. Khi nào nên truyền endpoint của SUT từ build?

Nếu đang kiểm tra một API **đã deploy** trong staging/preview environment, JUnit thường không khởi động Spring Boot application nội bộ. Khi đó test phải nhận URL từ runner, chẳng hạn `it.base-url`. Không nên dùng `@SpringBootTest(RANDOM_PORT)` cho test vốn cần gọi remote deployment: nó sẽ mở một ứng dụng khác ngay trong JVM test.

Ví dụ JUnit dùng Java HTTP client chuẩn:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import org.junit.jupiter.api.Test;

class RemoteApiSmokeIT {

    @Test
    void remoteServiceRespondsToHealthCheck() throws Exception {
        String baseUrl = System.getProperty("it.base-url");

        assertThat(baseUrl)
            .as("Phải truyền it.base-url cho test JVM; không fallback production")
            .isNotBlank();

        URI health = URI.create(
            baseUrl.replaceAll("/+$", "") + "/actuator/health"
        );

        var client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        var request = HttpRequest.newBuilder(health)
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        var response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        assertThat(response.statusCode()).isBetween(200, 299);
    }
}
~~~

**Lưu ý về Java version:** `HttpClient` của JDK 17 không triển khai `AutoCloseable`, nên ví dụ không đặt nó trong `try-with-resources`. Với ứng dụng cần tái sử dụng HTTP client lâu dài, hãy quản lý lifecycle và executor phù hợp với phiên bản JDK. Điểm chính của ví dụ là **kiểm tra URL bắt buộc trước khi gọi**.

Health check này chỉ xác nhận endpoint trả mã `2xx` theo hợp đồng; nó **không chứng minh nghiệp vụ tạo đơn đúng** hoặc các dependency đều sẵn sàng nếu endpoint không kiểm tra chúng. Cần integration test hành vi riêng cho HTTP → database → Kafka khi đó là mục tiêu.

### Fail-fast thay vì skip im lặng

Một anti-pattern nguy hiểm trong CI là:

~~~java
String url = System.getProperty(
    "it.base-url",
    "https://production.example.com"
);
~~~

Nếu người vận hành quên truyền property, test có thể gọi nhầm production. Cũng không nên mặc định `Assumptions.assumeTrue(url != null)` để biến job integration test thành `SKIPPED` rồi coi pipeline xanh, trừ khi pipeline có chính sách skip rõ ràng và giám sát được.

Hãy quy định `it.base-url` là **bắt buộc** đối với remote test, kiểm tra scheme, hostname/domain cho phép, thiếu giá trị thì fail sớm với thông báo hữu ích. Tránh ghi URL có credential, token hoặc query string nhạy cảm ra log.

## 10. JVM arguments: dùng đúng mục đích và đúng process

### 10.1. Các nhóm JVM flags thường gặp

| Nhóm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Heap | `-Xms128m`, `-Xmx768m` | Dung lượng heap khởi tạo/tối đa của test JVM |
| Java assertions | `-ea` | Bật Java `assert` keyword, không thay thế JUnit/AssertJ assertions |
| Java modules | `--add-opens=java.base/java.time=ALL-UNNAMED` | Mở package cho reflection khi thực sự cần |
| Encoding/locale | `-Dfile.encoding=UTF-8`, `-Duser.timezone=UTC` | Ảnh hưởng hành vi runtime theo JDK; cần nhất quán nếu test phụ thuộc |
| System properties | `-Dit.base-url=...`, `-Dspring.profiles.active=it` | Cấp giá trị cấu hình cho JVM nhận flag |
| Diagnostics | `-XX:+HeapDumpOnOutOfMemoryError` | Giúp điều tra lỗi bộ nhớ, nhưng phải quản lý artifact chứa dữ liệu nhạy cảm |

Một số flags phụ thuộc phiên bản JDK. Đừng thêm `--add-opens` hoặc flags JVM nội bộ chỉ để “cho test chạy qua” mà không hiểu lỗi reflection, version hoặc dependency gây ra.

### 10.2. Gradle daemon JVM khác Test worker JVM

Trong `gradle.properties`:

~~~properties
org.gradle.jvmargs=-Xmx2g
~~~

Dòng trên cấu hình bộ nhớ của **Gradle daemon**, không có nghĩa JUnit test worker được cấp heap 2 GB. Để cấp heap cho task test:

~~~kotlin
tasks.named<Test>("integrationTest") {
    maxHeapSize = "768m"
    jvmArgs("-ea")
}
~~~

Nếu tăng heap của daemon nhưng test vẫn `OutOfMemoryError`, xem lại `Test.maxHeapSize`, `maxParallelForks`, số container chạy đồng thời và giới hạn bộ nhớ của CI runner. Không tăng đồng loạt mọi mức mà bỏ qua nguyên nhân rò rỉ state hoặc quá nhiều fork.

### 10.3. Application arguments khác JVM arguments

Với ứng dụng chạy bằng `java -jar`:

~~~bash
java -Xmx768m -Dspring.profiles.active=it \
  -jar order-service.jar --server.port=9090
~~~

Với JUnit chạy qua task `Test`, các tham số `--server.port` không phải tham số Gradle `--tests` và cũng không phải JVM option của test worker. Nếu cần override port cho Spring Boot test context, dùng property Spring (ví dụ `@SpringBootTest(properties=...)`) hoặc `RANDOM_PORT`; không chèn command-line app args vào `jvmArgs`.

## 11. Cấu hình CI có thể tái tạo và an toàn

Một quy trình hữu ích là **sinh endpoint theo môi trường**, **forward đúng process**, **fail-fast khi thiếu**, và **lưu đủ bằng chứng để chẩn đoán**.

~~~mermaid
flowchart TD
    A["CI chuẩn bị JDK / Docker / secrets"] --> B{"Test kiểu gì?"}
    B -->|"Spring Boot embedded + Testcontainers"| C["Tạo container và port động"]
    C --> D["@DynamicPropertySource / service connection"]
    B -->|"Remote staging API"| E["CI cung cấp it.base-url"]
    E --> F["Gradle/Maven chuyển property vào test JVM"]
    D --> G["JUnit + Spring TestContext"]
    F --> G
    G --> H["Kiểm tra property/endpoint bắt buộc"]
    H --> I["Chạy API / DB / Kafka / HTTP stub"]
    I --> J["Assertion + cleanup"]
~~~

### Cấu hình nào nên để ở đâu?

| Dữ liệu cấu hình | Nguồn khuyến nghị | Lý do |
| --- | --- | --- |
| PostgreSQL URL Testcontainers | `@DynamicPropertySource`/service connection | Cổng cấp động, thay đổi mỗi lần chạy |
| Kafka bootstrap servers | Testcontainers runtime config | Không hard-code broker |
| Email API stub URL | Test harness dynamic property | Không gọi dịch vụ ngoài thật |
| URL staging/preview SUT | CI variable chuyển vào test JVM | Thay đổi theo deployment |
| Token API test | CI secret → environment/credential source | Tránh lộ token trong lệnh chạy hoặc repository |
| Heap/flags JVM JUnit | Gradle task `Test` hoặc Maven test plugin | Tác động đúng test worker |
| Test timeout/JUnit parallel mode | `junit-platform.properties` hoặc test configuration tương ứng | Chính sách test nhất quán |
| Quy tắc nghiệp vụ/expected values | Fixture và assertion | Không trộn expected result với endpoint configuration |

### JUnit Platform configuration

JUnit 5 có thể dùng `junit-platform.properties` trong classpath test, ví dụ:

~~~properties
junit.jupiter.execution.parallel.enabled=false
junit.jupiter.execution.timeout.default=30 s
~~~

Đây là cấu hình hành vi của JUnit Platform/Jupiter, không tự tạo URL PostgreSQL hay truyền URL Email API. Khi thiết kế suite có Kafka, shared stub hoặc database chung, bật parallel phải đi kèm chiến lược fixture/correlation ID và resource isolation. Timeout tổng thể của JUnit cũng không thay thế timeout HTTP client, JDBC, Kafka hoặc Awaitility.

## 12. Gỡ lỗi khi property truyền sai

Khi một test pass ở máy cá nhân nhưng fail trong CI, kiểm tra theo thứ tự:

1. **Task/process:** có chắc chạy đúng Gradle `test`/`integrationTest` hoặc Maven Surefire/Failsafe profile không?
2. **Tên property:** `it.base-url` khác `it.baseUrl`, khác environment variable `IT_BASE_URL` nếu không có cơ chế binding phù hợp.
3. **Forward:** build script/plugin có truyền giá trị sang JVM của JUnit hay chỉ đọc ở daemon?
4. **Thời điểm khởi tạo Spring:** property có được cung cấp **trước khi** context/bean HTTP client được tạo?
5. **Giá trị endpoint từ góc nhìn process:** test JVM ở host, container network hay CI service container?
6. **Cổng động:** container đã start; có sử dụng URL từ `getJdbcUrl()` hoặc `getBootstrapServers()`?
7. **Spring property precedence:** profile/test annotation/dynamic source có override giá trị khác không?
8. **Bảo mật:** có token hoặc URL có credentials bị in trong log/exception không?
9. **Readiness và timeout:** endpoint đúng nhưng dependency chưa sẵn sàng hay test chờ quá ngắn?
10. **State/caching:** có cached ApplicationContext giữ URL của container đã stop hoặc HTTP stub của class trước không?

### Ma trận lỗi và cách chẩn đoán

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý |
| --- | --- | --- |
| `System.getProperty("it.base-url") == null` | Chỉ truyền `-P` hoặc `-D` vào Gradle mà không forward | Thêm `systemProperty(...)` trong task `Test` |
| `NoSuchBeanDefinition`/profile bean sai | Profile Spring không được bật trong test context | Dùng `@ActiveProfiles` hoặc forward `spring.profiles.active` trước context |
| `Connection refused localhost:5432` | DB container dùng mapped port khác hoặc process khác network | Dùng `getJdbcUrl()` và `@DynamicPropertySource` |
| Kafka consumer không kết nối broker | Bootstrap servers sai từ góc nhìn SUT | Kiểm tra advertised listeners, container network, dynamic endpoint |
| Test gọi Email API thật | Stub URL không override client config | Tách property outbound, dùng HTTP stub và fail-fast |
| Pass riêng, fail theo suite | Spring context cache giữ endpoint cũ của container/stub đã dừng | Đồng bộ lifecycle context và dependency; `@DirtiesContext` khi cần |
| Test heap OOM dù daemon có 2 GB | `org.gradle.jvmargs` không cấu hình test worker | Dùng `Test.maxHeapSize`, đánh giá forks/container |
| HTTP health 200 nhưng nghiệp vụ fail | Smoke endpoint không bao phủ transaction/broker | Viết integration test hành vi và kiểm tra DB/message |
| Test CI skip vì thiếu endpoint | Assumption che lỗi cấu hình | Fail-fast khi remote test được yêu cầu chạy |
| Secret xuất hiện trong build log | Truyền token trong command line hoặc in environment | CI secret binding, redact log, tránh query-string credentials |

### In diagnostic có chọn lọc

Có thể assert **sự hiện diện** của property và thông tin **không nhạy cảm**:

~~~java
String target = System.getProperty("it.base-url");
assertThat(target)
    .as("Thiếu it.base-url trong test JVM")
    .isNotBlank();

// Khi lỗi: có thể log tên property và hostname đã được cho phép,
// nhưng không in token, password, cookie hoặc toàn bộ URL nhạy cảm.
~~~

Đừng ghi `System.getProperties()` hoặc toàn bộ `Environment` ra CI log. Trong hệ thống thực, có thể có DB passwords, token hoặc nội dung kết nối nằm trong đó.

## 13. Bài tập thực hành

**Bài toán:** một pipeline cần chạy hai nhóm integration test:

- Nhóm A khởi động Spring Boot bằng `@SpringBootTest(RANDOM_PORT)` và sử dụng PostgreSQL Testcontainers, Kafka Testcontainers và WireMock.
- Nhóm B gọi một deployment preview có URL thay đổi mỗi lần chạy, ví dụ `https://preview-123.example.test`.

Hãy thiết kế cách truyền cấu hình cho hai nhóm.

### Yêu cầu

1. Với nhóm A, giải thích vì sao không nên truyền thủ công PostgreSQL/Kafka port và URL outbound stub; chọn một cách cung cấp giá trị runtime phù hợp.
2. Với nhóm B, xác định property bắt buộc và cách Gradle/Maven chuyển tới test JVM.
3. Cho biết lệnh nào cần JVM heap 768 MB và cách cài vào **test worker** thay vì chỉ Gradle daemon.
4. Mô tả điều gì xảy ra khi property URL của nhóm B bị thiếu và cách tránh gọi nhầm production.
5. Giải thích vì sao một test dùng `System.setProperty(...)` giữa các method có thể flaky khi Spring context được cache hoặc suite bật parallel.

### Gợi ý đáp án

| Câu | Hướng trả lời |
| --- | --- |
| 1 | Dùng dynamic properties/service connection cho PostgreSQL/Kafka; dùng dynamic stub URL và cấu hình HTTP client |
| 2 | `it.base-url` bắt buộc; Gradle `-PitBaseUrl` → `systemProperty` hoặc Maven `-Dit.base-url` → `systemPropertyVariables` |
| 3 | `maxHeapSize = "768m"` của Gradle `Test` hoặc `argLine` của Maven plugin test |
| 4 | Fail sớm với thông báo thiếu cấu hình; không fallback sang production, không skip im lặng |
| 5 | Global system properties tồn tại theo JVM; cached bean có thể đã giữ URL cũ, chạy song song gây race |

Mở rộng: chia một suite thành hai CI jobs chạy song song. Hãy thiết kế namespace, Kafka group ID, request key và HTTP stub URL để không có trạng thái hoặc endpoint của job này bị dùng bởi job kia.

## 14. Checklist trước khi đưa test vào CI

- [ ] Đã phân biệt endpoint SUT, endpoint dependency và endpoint của test harness.
- [ ] Biết rõ tiến trình nào đọc mỗi property: Gradle/Maven, test JVM hay Spring application.
- [ ] Với Gradle, property từ `-P`/`-D` được forward rõ tới task `Test` nếu JUnit cần.
- [ ] Với Maven, Surefire/Failsafe nhận system properties và JVM args theo cấu hình plugin.
- [ ] JVM heap/module flags đặt cho test worker, không lẫn với Gradle daemon.
- [ ] Database/Kafka Testcontainers truyền endpoint từ runtime, không hard-code host port.
- [ ] HTTP stub URL được cung cấp trước khi Spring tạo outbound client.
- [ ] `@SpringBootTest(RANDOM_PORT)` không dùng nhầm `it.base-url` của remote deployment.
- [ ] Các test gọi remote API fail-fast khi URL/credential bắt buộc bị thiếu.
- [ ] Không in secret, JDBC password, toàn bộ system properties hoặc URL chứa token.
- [ ] Spring profile, property source và lifecycle context không mâu thuẫn nhau.
- [ ] Test chạy độc lập và trong suite, kể cả khi container mapping và CI host thay đổi.
- [ ] Timeout, readiness, transaction và cleanup được kiểm soát tại đúng ranh giới.
- [ ] Test CI không vô tình gọi dịch vụ production hoặc gây side effect ngoài mong đợi.

**Nguyên tắc cốt lõi:** truyền cấu hình cho integration test không chỉ là thêm một chuỗi `-D...` vào command line. Hãy xác định **đúng tiến trình tiêu thụ property**, **đúng endpoint nhìn từ tiến trình đó** và **đúng thời điểm Spring/JUnit khởi tạo**. Khi sử dụng Gradle/Maven để forward rõ ràng, Testcontainers để cung cấp endpoint động và JUnit/Spring TestContext để quản lý vòng đời, bộ test sẽ dễ tái hiện và ổn định hơn trong CI.
