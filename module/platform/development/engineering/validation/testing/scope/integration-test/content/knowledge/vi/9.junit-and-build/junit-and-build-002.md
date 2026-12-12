# Tag và quy tắc lựa chọn bộ integration test

## 1. Vì sao cần một quy tắc chọn test rõ ràng?

Trong chương **JUnit và build** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, mục tiêu là kiểm tra tương tác thực giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cơ chế cô lập dữ liệu giúp xây dựng bộ integration test ổn định trong CI. Khi bộ test lớn dần, vấn đề không chỉ là **viết test nào**, mà còn là **khi nào, ở đâu và theo điều kiện gì test đó được chạy**.

Ví dụ một dự án có:

- Các unit test chạy nhanh, không khởi động Spring context.
- Integration test với PostgreSQL Testcontainers để kiểm tra schema, repository và transaction.
- Test với Kafka/Redis để kiểm tra publish, consume, cache và cô lập trạng thái.
- Test gọi sandbox của đối tác thanh toán, cần credentials và có thể chịu rate limit.
- Một số kịch bản tích hợp quan trọng phải chạy ở mỗi pull request; những kịch bản khác có chi phí cao hoặc phụ thuộc môi trường.

Nếu chạy **mọi thứ** ở mọi commit, vòng phản hồi có thể chậm và không ổn định vì phụ thuộc bên ngoài. Nếu chỉ chạy unit test, lỗi wiring Spring, migration, SQL thực, protocol và event serialization có thể lọt qua. Cần một chính sách phân nhóm có thể **đọc, thực thi và kiểm chứng bằng báo cáo CI**.

**JUnit 5 `@Tag`** cung cấp metadata để phân loại test. **JUnit Platform** thực hiện lọc theo tag; Gradle, Maven hoặc công cụ CI quyết định bộ lọc nào được áp dụng. Tag **không** thay đổi logic test, không tự khởi tạo Docker và không chứng minh test đã thực sự chạy.

> Một chính sách tốt trả lời được ba câu hỏi: **Test thuộc nhóm nào? Job nào phải chạy nhóm đó? Báo cáo nào chứng minh nhóm được chọn đã thực thi?**

## 2. Phân biệt phân loại, chọn chạy và điều kiện thực thi

Ba lớp này liên quan nhau nhưng không thay thế nhau:

| Lớp | Công cụ/thông tin | Câu hỏi nó trả lời |
| --- | --- | --- |
| **Phân loại** | `@Tag("integration")`, `@Tag("db")`, `@Tag("smoke")` | Test này thuộc loại/rủi ro/phụ thuộc nào? |
| **Lựa chọn** | JUnit Platform tag expression; Gradle/Maven test task | Một lần chạy sẽ chọn những test nào? |
| **Điều kiện môi trường** | Docker, Testcontainers, secrets, profile, migration, fixture | Các test được chọn có đủ điều kiện chạy đáng tin cậy không? |

```mermaid
flowchart TD
    S["Tập test trong repository"] --> M["Metadata: JUnit @Tag + tên test"]
    M --> P{"Chính sách pipeline"}
    P --> U["PR: unit + integration smoke"]
    P --> F["Main: integration đầy đủ trong môi trường cô lập"]
    P --> N["Nightly / release: external, resilience, kịch bản đắt"]
    U --> E["JUnit Platform thực thi bộ lọc"]
    F --> E
    N --> E
    E --> D["Cấp dependency, fixture, Docker/credentials"]
    D --> R["JUnit report, số test được chạy và bằng chứng failure"]
```

Tag là **nhãn có chủ đích**, trong khi filter là **quy tắc lựa chọn**. Ví dụ `@Tag("db")` nói rằng kịch bản liên quan đến database; nó không bắt buộc test dùng PostgreSQL thật. Phạm vi tích hợp phải được xác minh từ cấu hình và hành vi kiểm thử, chẳng hạn dùng PostgreSQL Testcontainers rồi đọc trạng thái DB thực.

## 3. Thiết kế taxonomy tag vừa đủ dùng

Không cần tạo hàng chục nhãn từ đầu. Hãy chọn ít nhãn, mỗi nhãn có định nghĩa rõ và có ít nhất một quyết định thực thi cụ thể.

| Tag gợi ý | Ý nghĩa | Dùng để chọn gì? |
| --- | --- | --- |
| `integration` | Có kiểm tra giao tiếp giữa các thành phần thật trong phạm vi đã định | Lọc khỏi tác vụ unit nhanh, đưa vào suite tích hợp. |
| `smoke` | Đại diện cho một hợp đồng tích hợp quan trọng, chạy nhanh/tin cậy trong điều kiện PR | Chọn tập integration thiết yếu khi phản hồi nhanh. |
| `db` | Cần database thật, schema/transaction/SQL là thành phần của phép thử | Định tuyến job cần database và hỗ trợ chẩn đoán. |
| `messaging` | Kiểm tra broker/producer/consumer hoặc contract message | Chọn job có broker thực. |
| `cache` | Kiểm tra cache backend thật, TTL, serialization hoặc invalidation | Chọn job có Redis hoặc backend tương ứng. |
| `external` | Cần sandbox/dịch vụ bên ngoài do nhóm không hoàn toàn kiểm soát | Chỉ chạy ở job có credentials và giới hạn môi trường phù hợp. |
| `slow` | Thời gian/tài nguyên vượt ngân sách suite thông thường đã thống nhất | Dời sang suite đầy đủ hoặc chạy theo lịch. |
| `quarantine` | Test đang có lỗi không ổn định, được theo dõi trong thời hạn xử lý | Chạy và báo cáo riêng; không âm thầm coi là đã được bảo vệ. |

Đây là **tên nhãn đề xuất**, không phải bộ tag cố định của JUnit. Nhóm có thể dùng `postgres`/`kafka` thay cho `db`/`messaging` nếu cách gọi đó giúp lựa chọn job chính xác hơn. Cần công bố một từ điển tag ngắn, giữ nhất quán và tránh các tên cùng ý nghĩa như `it`, `integration-test`, `integrationTest` nếu chưa có lý do.

### 3.1. Không trộn tất cả tiêu chí thành một nhãn

`@Tag("slowKafkaDbProductionOnly")` vừa nói về tốc độ, vừa nói về công nghệ, vừa ám chỉ môi trường. Nhãn đó khó tái sử dụng trong chính sách chọn test. Tách thành `integration`, `messaging`, `slow` hoặc `external` theo những chiều thực sự có ích.

Ngược lại, không bắt buộc gắn mọi nhãn có thể nghĩ ra. Nếu không có job nào lọc theo `repository`, `service` hoặc `controller`, các nhãn này dễ trở thành gánh nặng bảo trì. Đối với một bộ test nhỏ, chỉ `integration` và `smoke` có thể đã đủ.

### 3.2. Giữ tag theo **phạm vi thực** thay vì tên lớp

Test `@SpringBootTest` sử dụng `@MockitoBean` để mock mọi adapter không tự động xác nhận PostgreSQL hoặc Kafka thật. Đừng gắn `db` chỉ vì có Spring context. Tương tự, test dùng `@DataJpaTest` với H2 có thể là kiểm thử tích hợp JPA với H2, nhưng nó không cung cấp bằng chứng tương thích PostgreSQL production. Tag, tên và mô tả phạm vi cần đúng với phụ thuộc được chạy.

## 4. Gắn `@Tag` ở cấp class và method bằng JUnit Jupiter

Ví dụ dưới đây giả định ứng dụng Spring Boot có bảng `orders` được tạo bằng migration và cấu hình datasource qua Testcontainers. Test tập trung vào việc xác minh một thao tác ghi/đọc thực trong PostgreSQL; nó minh họa cách gắn tag chứ không đại diện mọi điều kiện nghiệp vụ.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Tag;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@SpringBootTest
@Testcontainers
@Tag("integration")
@Tag("db")
class OrderPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    JdbcTemplate jdbc;

    @Test
    @Tag("smoke")
    void storesOnePendingOrder() {
        String requestId = UUID.randomUUID().toString();
        try {
            jdbc.update(
                    "insert into orders(request_id, status) values (?, ?)",
                    requestId, "PENDING"
            );

            String actual = jdbc.queryForObject(
                    "select status from orders where request_id = ?",
                    String.class,
                    requestId
            );

            assertThat(actual).isEqualTo("PENDING");
        } finally {
            jdbc.update(
                    "delete from orders where request_id = ?",
                    requestId
            );
        }
    }

    @Test
    void rejectsDuplicateRequestIdAtDatabaseBoundary() {
        // Cần unique constraint trên cột request_id.
        String requestId = UUID.randomUUID().toString();
        try {
            jdbc.update(
                    "insert into orders(request_id, status) values (?, ?)",
                    requestId, "PENDING"
            );
            assertThatThrownBy(() -> jdbc.update(
                    "insert into orders(request_id, status) values (?, ?)",
                    requestId, "PENDING"
            )).isInstanceOf(DataIntegrityViolationException.class);

            Integer count = jdbc.queryForObject(
                    "select count(*) from orders where request_id = ?",
                    Integer.class,
                    requestId
            );
            assertThat(count).isEqualTo(1);
        } finally {
            jdbc.update(
                    "delete from orders where request_id = ?",
                    requestId
            );
        }
    }
}
```

Ví dụ giả định bảng `orders(request_id, status)` đã tồn tại và `request_id` có unique constraint, `@SpringBootTest` tải được context, Docker hoạt động và dự án đã có các dependency test tương ứng (Spring Boot Test, JDBC, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL). Test đầu dùng JDBC trực tiếp nên chứng minh đường JDBC → PostgreSQL, **chưa** chứng minh controller, service hoặc JPA adapter thực hiện đúng một use case. Test thứ hai xác nhận database từ chối insert trùng ID; nó không tự chứng minh API trả mã lỗi hay thông điệp theo hợp đồng. Khi kiểm tra use case, hãy gọi service/API thật và assert tác dụng phụ của nó.

Các nhãn có hiệu lực ở test đầu:

```text
Class:  integration, db
Method: smoke
=> storesOnePendingOrder: integration + db + smoke

Class:  integration, db
Method: (không có tag bổ sung)
=> rejectsDuplicateRequestIdAtDatabaseBoundary: integration + db
```

Gắn `smoke` ở **method** khi chỉ một vài kịch bản trong class thuộc tập smoke. Nếu gắn `@Tag("smoke")` lên cả class, tất cả test method của class đều được chọn bởi filter `smoke`, kể cả những method chậm hoặc chưa thích hợp cho PR.

### 4.1. Custom meta-annotation để tránh quên tag nền

Nếu có nhiều integration test, một annotation chung giúp giữ nhãn ổn định:

```java
import org.junit.jupiter.api.Tag;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target({ElementType.TYPE, ElementType.METHOD})
@Retention(RetentionPolicy.RUNTIME)
@Tag("integration")
public @interface IntegrationTest {
}
```

Sử dụng:

```java
@IntegrationTest
@Tag("messaging")
class OrderEventPublisherIT {

    @Test
    @Tag("smoke")
    void publishesOrderCreatedWithCorrectKey() {
        // Publish vào broker thật và assert message key/payload.
    }
}
```

`@IntegrationTest` là annotation do **dự án tự định nghĩa**. Nó chỉ bổ sung metadata `integration`. Phương thức kiểm thử vẫn cần `@Test` (hoặc annotation test Jupiter khác), và broker/Spring fixture vẫn phải được cấu hình theo yêu cầu. Tránh dùng một custom annotation có tên hấp dẫn nhưng bên trong lại tự tạo môi trường hoặc mock ngoài dự kiến mà người đọc không biết.

## 5. Biểu thức lọc tag của JUnit Platform

JUnit Platform hỗ trợ biểu thức logic để kết hợp tag. Các toán tử thường dùng:

- `!`: phủ định một nhãn/biểu thức.
- `&`: giao, yêu cầu đồng thời.
- `|`: hợp, chấp nhận một trong hai.
- `(...)`: gom nhóm và làm rõ thứ tự đánh giá.

| Biểu thức | Ý nghĩa | Ví dụ test được chọn |
| --- | --- | --- |
| `integration` | Tất cả test mang tag integration | DB, messaging, cache, smoke tích hợp. |
| `integration & smoke` | Vừa là integration, vừa thuộc smoke | Kịch bản cốt lõi được chạy ở PR. |
| `integration & !external` | Integration không cần dịch vụ external | Tập tích hợp cô lập trong CI. |
| `integration & (db \| messaging)` | Integration liên quan DB hoặc broker | Nhóm job cấp DB và/hoặc broker. |
| `integration & !slow & !external` | Integration không gắn slow/external | Tập nhanh, tự quản lý được. |
| `integration & external` | Integration gọi môi trường bên ngoài | Sandbox contract test có secrets phù hợp. |
| `integration & quarantine` | Test đã gắn quarantine | Job theo dõi lỗi riêng, báo cáo tình trạng. |

Khi dùng biểu thức trong Markdown, dấu `\|` được escape trong bảng để không tạo cột mới; biểu thức thật là `integration & (db | messaging)`.

**Lưu ý quan trọng:** ở API `includeTags("integration", "smoke")`, các đối số là các điều kiện chấp nhận theo **OR**; cách viết này không bắt buộc mỗi test phải có cả hai tag. Muốn chọn **giao** của hai nhãn, hãy dùng một biểu thức: `includeTags("integration & smoke")`.

Với filter vừa include vừa exclude, điều kiện exclude có thể loại bỏ test ngay cả khi test thỏa include. Ví dụ chọn `integration` nhưng loại `external` nghĩa là những test đồng thời mang `integration` và `external` **không được chạy**. Do đó, cần xem kỹ kết quả lọc trong CI và không coi một job “PASS” có nghĩa toàn bộ tập integration đã được kiểm tra.

### 5.1. Điều gì xảy ra với test không có tag?

Nếu job chỉ dùng `includeTags("integration")`, test không được gắn `integration` sẽ không được chọn, kể cả khi tên class là `OrderRepositoryIT`. Đây là lý do quy tắc “mọi integration test phải có tag nền” cần được review hoặc kiểm tra tự động.

Ngược lại, test method có `@Tag("smoke")` nhưng **không** có `integration` sẽ không nằm trong tập `integration & smoke`. Vì thế gắn tag nền ở class, sau đó gắn tag mức độ ở các method cần thiết thường dễ bảo trì hơn.

Một test có nhiều tag không tự động chạy nhiều lần trong **cùng một** test plan; nhưng nó có thể được chạy lại ở **những tác vụ hoặc job khác nhau** nếu các bộ lọc cùng chọn nó. Điều này không sai, miễn chi phí, dữ liệu và báo cáo được thiết kế có chủ đích.

## 6. Gradle: tách tác vụ unit và integration bằng JUnit Platform

Ví dụ dùng **Gradle Groovy DSL**, JUnit 5 và source set `test` chung. Mỗi tác vụ chọn một phần các class test từ cùng classpath; không cần di chuyển file ngay khi bắt đầu áp dụng tag:

```groovy
plugins {
    id 'java'
}

tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration'
    }
}

tasks.register('integrationTest', Test) {
    group = 'verification'
    description = 'Run integration tests in isolated dependencies'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration'
        excludeTags 'external', 'quarantine'
    }
    shouldRunAfter tasks.named('test')
}

tasks.register('integrationSmokeTest', Test) {
    group = 'verification'
    description = 'Run the essential integration smoke scenarios'

    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath

    useJUnitPlatform {
        includeTags 'integration & smoke'
        excludeTags 'external', 'quarantine'
    }
    shouldRunAfter tasks.named('test')
}
```

Đây là cấu hình **minh họa có thể điều chỉnh**; dự án cần khai báo các dependency JUnit Platform/Jupiter và thư viện test trong build script thực tế. Những project dùng Kotlin DSL phải viết cú pháp tương ứng. Các lệnh liên quan:

```bash
# Chỉ unit/nhóm không mang integration:
./gradlew test

# Tập smoke của integration trong môi trường cô lập:
./gradlew integrationSmokeTest

# Tập integration (trừ external/quarantine):
./gradlew integrationTest
```

Trong mẫu này, `integrationSmokeTest` và `integrationTest` dùng **chung compiled test classes**, nên test smoke cũng có thể chạy lại trong full suite. Không phải bug; đó là chủ đích chọn chồng lấp giữa cổng PR và cổng main. Nếu muốn tối ưu chi phí, có thể sắp xếp pipeline để main chỉ chạy full suite một lần thay vì cả smoke và full.

**Điểm dễ nhầm:** `shouldRunAfter` là quy tắc **thứ tự khi cả hai task cùng được lên lịch**, không tạo quan hệ phụ thuộc. Nếu muốn task `check` luôn chạy integration, phải thiết lập `dependsOn` có chủ đích:

```groovy
// Chỉ bật khi quy định dự án yêu cầu full integration là một phần của check:
tasks.named('check') {
    dependsOn tasks.named('integrationTest')
}
```

Khi thêm vào `check`, lệnh `./gradlew build` có thể kéo theo `integrationTest` qua lifecycle verification. Trước khi áp dụng, phải bảo đảm runner có Docker, tài nguyên, migration/fixture phù hợp; nếu không, một thay đổi ở build graph sẽ làm cả luồng build thường ngày chậm hoặc thất bại vì thiếu hạ tầng.

### 6.1. Khi nên tách source set `integrationTest`?

Một source set riêng phù hợp khi cần:

- Dependency chỉ dùng cho integration test: Testcontainers, driver, broker client.
- Phân biệt đường chạy và classpath rõ ràng với unit test.
- Tài nguyên/fixture, timeout và báo cáo theo nhóm khác nhau.
- Tránh quên `@Tag("integration")` trong hàng trăm class test.

Tuy nhiên, source set là **cơ chế tổ chức và biên dịch**; tag vẫn có giá trị để chọn `smoke`, `db`, `messaging` hoặc `external` **bên trong** source set. Không nhất thiết phải dùng cả hai từ đầu nếu bộ test nhỏ. Với một source set riêng, cần cấu hình `testClassesDirs`, `classpath` và dependencies đúng; chỉ tạo một thư mục mới không tự làm Gradle chạy test ở đó.

### 6.2. Không suy ra tốc độ từ nhãn

Một test `smoke` vẫn có thể chậm nếu mỗi method khởi động nhiều container hoặc tải fixture lớn. Cần đo thời gian CI và số lần flaky trước khi xem `smoke` là cổng phản hồi nhanh. Tận dụng Spring TestContext cache và cơ chế container phù hợp khi có ích, nhưng luôn cô lập dữ liệu; việc dùng container chung không được biến thành phụ thuộc thứ tự test.

## 7. Maven: phối hợp Surefire và Failsafe để tránh chọn trùng hoặc bỏ sót

Trong Maven, hai plugin thường đảm nhiệm hai thời điểm khác nhau:

- **Surefire** chạy test trong phase `test`; thường dùng cho unit test.
- **Failsafe** thường chạy integration tests trong phase `integration-test` và kiểm tra kết quả tại phase `verify`.

**Tag không thay thế quy tắc class discovery.** Nếu Failsafe chỉ nhận class `*IT`, một class tên `PaymentSandboxTest` dù có `@Tag("integration")` vẫn có thể **không được phát hiện** trong job Failsafe. Ngược lại, nếu Surefire được cấu hình discovery quá rộng, test tích hợp có thể bị chạy ngoài ý muốn trước khi hạ tầng sẵn sàng.

Ví dụ `pom.xml` minh họa cách phối hợp **tên class `*IT`** và **tag `integration`**:

```xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <configuration>
        <excludedGroups>integration</excludedGroups>
      </configuration>
    </plugin>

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
      <configuration>
        <includes>
          <include>**/*IT.java</include>
        </includes>
        <groups>integration</groups>
        <excludedGroups>external | quarantine</excludedGroups>
      </configuration>
    </plugin>
  </plugins>
</build>
```

Trong dự án thật phải **khóa phiên bản Surefire/Failsafe tương thích với JUnit Platform** trong POM hoặc pluginManagement. Đoạn trên lược `<version>` để tập trung vào cơ chế lựa chọn, nên cần ghép vào build đã có quản lý phiên bản plugin. Nếu dự án có quy tắc đặt tên khác (ví dụ `*IntegrationTest`), phải cập nhật phần `includes` và kiểm tra discovery thực tế.

```bash
# Surefire: nhóm unit/non-integration.
mvn test

# Chạy toàn bộ lifecycle cần thiết, bao gồm Failsafe integration và verify.
mvn verify
```

**Không dừng ở `mvn integration-test` để kết luận toàn bộ integration đã PASS**, vì Failsafe kiểm tra/report failure tại mục tiêu `verify` trong cấu hình lifecycle thông thường. `mvn verify` là điểm kết thúc thích hợp của ví dụ.

Đối với Maven, nhóm cần kiểm tra các lớp không khớp pattern, test không có tag, việc include/exclude trong từng plugin và số test thực sự chạy. Nếu áp dụng cả pattern lẫn tag, đó là **giao** của hai điều kiện chọn lọc: class phải được phát hiện **và** thỏa filter tag.

### 7.1. Maven và Gradle có cần cùng tên task/tag không?

Tên tác vụ có thể khác theo build tool, nhưng **taxonomy và chính sách** nên thống nhất. Ví dụ cả hai có thể dùng `integration`, `smoke`, `db` và `external`; task/job tự quyết định áp dụng:

```text
PR:      integration & smoke & !external & !quarantine
Main:    integration & !external & !quarantine
Nightly: integration & external
Audit:   integration & quarantine
```

Đoạn trên diễn đạt **chính sách logic**, không phải lệnh Maven/Gradle có thể chạy trực tiếp. Cần cấu hình plugin hoặc runner thực thi biểu thức đó trong từng môi trường.

## 8. Thiết kế chính sách CI theo rủi ro và ngân sách

Một chiến lược thực tế nên xác định **điều kiện chấp nhận** cho từng lớp pipeline, thay vì chỉ tạo tag rồi không ai biết ai chạy.

| Thời điểm | Bộ kiểm thử mục tiêu | Điều kiện môi trường | Ý nghĩa của kết quả xanh |
| --- | --- | --- | --- |
| **Mỗi pull request** | Unit + `integration & smoke & !external` | Docker và DB/broker cần cho smoke; fixture cô lập | Các luồng tích hợp cốt lõi đã qua trên thay đổi mới. |
| **Nhánh chính / trước merge tùy chính sách** | `integration & !external & !quarantine` | Môi trường nội bộ có PostgreSQL/Kafka/Redis theo baseline | Tập tích hợp do nhóm kiểm soát đã được thử đầy đủ. |
| **Nightly hoặc release candidate** | Integration chậm/resilience, phụ thuộc ngoài khi hợp lệ | Runner có tài nguyên lớn hơn; credentials/sandbox được phân quyền | Thêm bằng chứng cho các kịch bản đắt/đặc biệt. |
| **External contract** | `integration & external` | Sandbox được phép sử dụng; rate limit, credentials | Client tương tác được với provider trong phiên thử đó. |
| **Quarantine monitoring** | `integration & quarantine` | Môi trường đủ để tái hiện test | Thấy tình trạng lỗi/flaky; **không** tính như cổng pass chính thức. |

Các hàng là ví dụ để nhóm chọn ngân sách phù hợp. Không mặc định rằng `slow` hoặc `external` có thể bỏ qua vô thời hạn. Nếu một contract thanh toán rất quan trọng, cần có lịch và gate trước phát hành tương xứng rủi ro. Một test nằm ở nightly không có nghĩa là “ít quan trọng”; có thể đơn giản vì nó cần môi trường hoặc tài nguyên mà job PR không có.

### 8.1. Luồng chọn test mẫu

```mermaid
flowchart TD
    A["CI được kích hoạt"] --> B{"Loại pipeline?"}
    B -->|Pull request| C["Unit + integration smoke"]
    B -->|Main/release| D["Full integration nội bộ"]
    B -->|Theo lịch/đặc biệt| E["External / slow / quarantine riêng"]
    C --> F["Provision dependency đúng phiên bản"]
    D --> F
    E --> F
    F --> G["Chạy JUnit Platform với tag filter"]
    G --> H{"Có test thực sự được chạy?"}
    H -->|Không| I["Báo discovery/tag sai; không coi là đã kiểm chứng"]
    H -->|Có| J["Phân tích pass/fail, lưu report và logs"]
```

**Vì sao cần kiểm tra số test được chọn?** Một task trả exit code 0 nhưng không phát hiện test nào có thể tạo cảm giác CI xanh. Mỗi job quan trọng cần xuất số test discovered/executed, số skipped, filter đang áp dụng và kết quả; nếu bộ smoke được kỳ vọng có test nhưng số thực thi bằng 0, chính sách nên xem đó là lỗi cấu hình. Có thể kiểm bằng tooling của JUnit Platform hoặc kiểm tra report XML/Gradle/Maven theo cách phù hợp dự án.

### 8.2. Không trộn điều kiện không có hạ tầng với trạng thái test thất bại

Nếu PR job không có quyền dùng sandbox thanh toán, chọn `!external` ngay từ policy và chạy nhóm external ở job riêng. Đừng viết test tự phát hiện thiếu credentials rồi `return` như thể đã kiểm tra thành công. Nếu điều kiện thực thi bắt buộc nhưng không được đáp ứng ở job **có trách nhiệm** kiểm tra chúng, báo lỗi setup hoặc nêu test bị vô hiệu hóa một cách minh bạch.

Đối với Docker/Testcontainers, khi container startup thất bại cần lưu lỗi và log hạ tầng; không gắn `quarantine` chỉ vì một lần CI thiếu Docker. `Quarantine` nên có thời hạn, người chịu trách nhiệm và bằng chứng flaky rõ ràng.

## 9. Tránh phân nhóm khiến test quan trọng bị bỏ lọt

### 9.1. Bẫy: tên class `*IT` nhưng quên `@Tag("integration")`

Giả sử Gradle `integrationTest` chỉ dùng `includeTags 'integration'`. Một class tên `OrderRepositoryIT` không gắn tag sẽ bị bỏ qua. Giải pháp: thống nhất custom annotation `@IntegrationTest` cho class, kiểm tra code review hoặc một rule quét test class theo quy ước. Không dựa vào tên class làm bằng chứng rằng test đã chạy.

### 9.2. Bẫy: `@Tag("smoke")` ở cả class

Gắn smoke lên `PaymentGatewayIT` khi chỉ một method xác minh request cơ bản có thể vô tình kéo cả test timeout/retry/rate-limit vào PR. Tách tag smoke ở method cốt lõi; vẫn giữ `integration` và `external` ở class nếu mọi method của class đều có cùng phụ thuộc ngoài.

### 9.3. Bẫy: dùng nhiều đối số include để mô tả giao

```java
// Chọn test có "integration" HOẶC "smoke".
TagFilter.includeTags("integration", "smoke");

// Chọn test đồng thời có cả hai tag.
TagFilter.includeTags("integration & smoke");
```

Đây là ví dụ **JUnit Platform API**; có thể sử dụng tương tự trong launcher hoặc test task hỗ trợ biểu thức tag. Một cấu hình OR sai có thể khiến unit test gắn `smoke` chạy trong job integration, hoặc toàn bộ integration bị chạy trong job smoke.

### 9.4. Bẫy: một test có tag `integration` nhưng dùng mock cho ranh giới quan trọng

Nếu mục tiêu là xác minh repository–PostgreSQL hoặc Kafka producer–broker, phải dùng phụ thuộc thật. `@Tag("integration")` không kiểm chứng ranh giới. Cần assert trên database/event hoặc hành vi đầu ra; giải thích rõ phụ thuộc nào được stub để tránh kết luận vượt quá bằng chứng.

### 9.5. Bẫy: xem `@Disabled` giống tag chọn lọc

`@Disabled` có thể ngăn test thực thi trên mọi job, bất kể filter tag. `@Tag("quarantine")` lại là metadata có thể dùng để chọn một suite theo dõi riêng. Hai cơ chế phục vụ mục đích khác nhau. Với test lỗi không ổn định, ghi nguyên nhân, issue và ngày review; không để test quan trọng bị `@Disabled` vô thời hạn mà không có bằng chứng thay thế.

### 9.6. Bẫy: filter được cấu hình ở build nhưng không được dùng trong CI

Gradle có task `integrationTest` không có nghĩa `./gradlew test` sẽ chạy nó. Maven có Failsafe không có nghĩa `mvn test` đã đi qua `verify`. Kiểm tra lệnh pipeline thật và report thực thi, đồng thời bảo đảm cổng bắt buộc được thiết lập thành required check khi có chính sách.

## 10. Lựa chọn test phải đi cùng quản lý fixture và tài nguyên

Chọn nhóm integration có thể làm thay đổi tính độc lập của suite: tập smoke chạy một mình nhưng full suite chạy song song có thể phơi bày trùng key, thứ tự fixture và tranh chấp tài nguyên.

| Rủi ro | Ảnh hưởng khi lọc tag | Cách khắc phục |
| --- | --- | --- |
| Dữ liệu DB dùng chung | Một test chỉ pass nếu test khác tạo dữ liệu trước | Dùng fixture riêng, ID duy nhất, setup/cleanup rõ ràng. |
| Container reuse thiếu reset | Chạy smoke sau full suite nhận state cũ | Reset schema/key/topic hoặc cô lập container/namespace có chủ đích. |
| Test `@Transactional` và HTTP thật khác transaction | Đọc trong test không phản ánh commit của server | Quan sát DB sau request; cleanup riêng theo ID của test. |
| Broker async và fixed sleep | Chọn ít/nhiều test làm thay đổi timing | Await điều kiện có timeout, correlation ID và log hữu ích. |
| Cùng tag kéo nhiều container nặng | PR job chậm do nhiều Spring context/container startup | Chọn smoke thực sự đại diện; tối ưu setup mà vẫn bảo đảm cô lập dữ liệu. |
| Job không có Docker/credentials | Test fail ngay ở startup hoặc bị skip sai | Chỉ định dependency và runner đúng cho từng job, báo rõ setup failure. |

**Quy tắc quan trọng:** cùng một test phải có thể chạy độc lập (sau khi môi trường của nó được cấp đầy đủ), chạy trong suite và chạy theo tag mà vẫn cho cùng kết quả trong điều kiện tương đương. Một test chỉ xanh khi chạy sau test khác là vấn đề fixture/isolation, không phải lỗi của tag filter.

### 10.1. Có nên tách container theo tag `db`, `messaging`?

Có thể tách job nếu giúp kiểm soát tài nguyên, nhưng không nên mặc định mỗi tag = một container mới hoặc mỗi test class = một pipeline. Ví dụ kịch bản `createOrderAndPublishEvent` có cả `db` và `messaging`: nếu chia job độc lập chỉ cấp một phụ thuộc theo tag, nó sẽ thiếu môi trường.

Tag mô tả **phụ thuộc cần thiết**; orchestration phải bảo đảm **hợp của các phụ thuộc** mà test được chọn sử dụng. Khi kết hợp filter `db | messaging`, job có thể chạy những test chỉ cần DB, chỉ cần Kafka hoặc cần cả hai. Phải tính tài nguyên theo toàn bộ tập được chọn, không suy từ một nhãn.

## 11. Một chính sách tag có thể review và kiểm chứng

Hãy ghi chính sách bằng lời và bằng cấu hình:

1. **Mọi integration test có tag nền `integration`**, trực tiếp hoặc qua custom annotation; khi dùng Maven, class name cũng khớp discovery pattern được công bố.
2. **Smoke chỉ gắn cho hành vi cốt lõi, ổn định**, có assertion nghiệp vụ và phụ thuộc có thể cấp trong PR; không dùng `smoke` đồng nghĩa “test nhỏ”.
3. **Tag công nghệ mô tả phụ thuộc thật** cần thiết, ví dụ `db`, `messaging`, `cache`. Nếu test có nhiều phụ thuộc, gắn đủ những nhãn hữu ích cho job orchestration.
4. **External được tách khỏi PR mặc định** khi cần sandbox/credentials; job riêng vẫn phải chạy có lịch hoặc gate phát hành phù hợp rủi ro.
5. **Quarantine có chủ sở hữu và thời hạn**; suite theo dõi không được coi là bảo vệ release nếu test còn flaky.
6. **Build tool và CI phải khớp**: task được gọi đúng, include/exclude đúng, có Docker/resources, report ghi lại số test đã chạy.
7. **Trường hợp bộ test được chọn rỗng phải được phát hiện** khi policy kỳ vọng có test. Một job xanh với 0 integration test không được dùng làm bằng chứng tích hợp đã được kiểm tra.

### 11.1. Mẫu bảng kiểm cho người review pull request

- [ ] Test mới có tên và tag đúng với **ranh giới tích hợp thật**.
- [ ] Có `integration` trên class/method hoặc custom annotation tương ứng.
- [ ] Nếu đánh dấu `smoke`, test chạy được trong ngân sách PR với fixture độc lập.
- [ ] Nếu có `external`, job riêng có điều kiện sandbox và quyền truy cập phù hợp.
- [ ] Không vô tình kéo test chậm vào smoke bằng tag ở cấp class.
- [ ] Không có xung đột giữa tên class/discovery pattern và filter tag.
- [ ] Lệnh Gradle/Maven được dùng trong CI thực sự chạy nhóm cần thiết.
- [ ] Report có số lượng executed/skipped và log failure có thể điều tra.
- [ ] Không để pass phụ thuộc vào thứ tự test, DB state dùng chung hoặc sleep cố định.

## 12. Bài tập thực hành

Giả sử repository có các test dưới đây:

| Test | Tag hiện tại | Phụ thuộc thật | Hợp đồng chính |
| --- | --- | --- | --- |
| `PriceCalculatorTest` | Không có | Không | Tính giá trong memory. |
| `OrderRepositoryIT` | `integration`, `db`, `smoke` | PostgreSQL Testcontainers | Ghi/đọc order. |
| `OrderRollbackIT` | `integration`, `db`, `slow` | PostgreSQL Testcontainers | Rollback khi lỗi ở bước hai. |
| `OrderEventIT` | `integration`, `messaging` | Kafka Testcontainers | Message có key/payload đúng. |
| `PaymentSandboxIT` | `integration`, `external` | Payment sandbox thật | Client tương thích API ở thời điểm chạy. |
| `OrderValidationTest` | `smoke` | Không | Validate input trong memory. |

**Câu hỏi A:** filter `integration & smoke` sẽ chọn test nào?

**Đáp án:** `OrderRepositoryIT`. `OrderValidationTest` có smoke nhưng thiếu integration; `OrderRollbackIT` có integration nhưng không có smoke.

**Câu hỏi B:** filter `integration & !external & !slow` sẽ chọn những test nào?

**Đáp án:** `OrderRepositoryIT` và `OrderEventIT`. Test rollback bị loại vì `slow`; payment bị loại vì `external`. Lưu ý `OrderEventIT` không phải smoke, vì thế có thể được chọn trong full nội bộ nhưng không nằm ở PR smoke.

**Câu hỏi C:** dự án dùng Maven Failsafe chỉ nhận `*IT`, nhưng class mới tên `InventorySyncTest` có `@Tag("integration")`. Nó có chạy trong Failsafe không?

**Đáp án:** không thể kết luận từ tag; với discovery pattern chỉ nhận `*IT`, class đó **không được chọn** dù tag phù hợp. Đổi tên theo quy ước hoặc sửa pattern rồi xác minh báo cáo thực thi.

**Câu hỏi D:** tại sao `includeTags("integration", "smoke")` không thay thế được `includeTags("integration & smoke")`?

**Đáp án:** biến thể có hai đối số chọn theo **OR**; biến thể biểu thức một chuỗi yêu cầu **AND**. Chúng tạo tập test khác nhau và ảnh hưởng ngân sách lẫn độ tin cậy của CI.

**Bài tập mở rộng:** chia các test trong bảng thành ba job: PR nhanh, full nội bộ và external sandbox. Với từng job, viết biểu thức tag, danh sách phụ thuộc cần cấp, điều kiện để job được coi là pass và cách phát hiện khi có 0 test được thực thi. Sau đó tạo một test mới `OrderEventSmokeIT` cần cả PostgreSQL và Kafka, gắn tag `integration`, `smoke`, `db`, `messaging`; xác định job nào phải cấp **cả hai** phụ thuộc.

## Kết luận

Tag của JUnit là **ngôn ngữ phân loại** giúp build tool và CI chọn đúng những kiểm thử tích hợp cần chạy ở từng thời điểm. Một chiến lược đáng tin cậy bắt đầu từ taxonomy nhỏ, gắn `@Tag` đúng ranh giới thực, hiểu ngữ nghĩa của biểu thức `&`/`|`/`!`, đồng bộ với Gradle hoặc Maven discovery và công bố rõ cổng PR/main/nightly. Quan trọng nhất, phải xác minh **những test nào đã thực sự chạy**, với dependency/fixture nào và bằng chứng gì. Nhờ vậy, suite có thể cho phản hồi nhanh ở PR mà vẫn duy trì được chiều sâu xác minh API, service, database, messaging và phụ thuộc ngoài trong CI.
