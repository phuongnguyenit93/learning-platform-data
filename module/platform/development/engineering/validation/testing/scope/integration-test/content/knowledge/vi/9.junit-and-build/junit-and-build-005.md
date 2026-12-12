# Maven Failsafe và vòng đời `integration-test`, `verify`

## 1. Vì sao integration test cần một vòng đời build riêng?

Khi làm việc với Java/Spring, nhóm phát triển thường có hai nhu cầu song song: chạy những bài kiểm thử đơn giản để nhận phản hồi nhanh, và xác minh rằng những thành phần thật như API, service, database, messaging hoặc HTTP client có thể phối hợp với nhau. Nhóm thứ hai có thể cần một ứng dụng đã đóng gói, PostgreSQL/Kafka khởi động thành công, fixture được chuẩn bị và các tài nguyên được dọn dẹp sau khi kiểm tra.

Nếu toàn bộ integration test chỉ được đưa vào pha `test` thông thường, nhóm có thể gặp vấn đề khi cần khởi động một server trước test và **dừng server ngay cả khi test thất bại**. Nếu chỉ chạy `mvn integration-test`, Maven có thể dừng trước khi bước dọn dẹp và bước kết luận test được thực thi.

**Maven Failsafe Plugin** hỗ trợ kiểu kiểm thử này bằng hai goal:

- `failsafe:integration-test`: thực thi integration tests và ghi kết quả, thường ở pha `integration-test`.
- `failsafe:verify`: đọc kết quả của Failsafe và kết luận build ở pha `verify`.

Thiết kế này cho phép Maven đi qua pha `post-integration-test` để thực hiện teardown trước khi báo build thất bại do assertion trong integration test.

Bài học thuộc chương **JUnit và build** trong module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi học của module là thiết kế integration test với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm xác minh tương tác thật giữa API, service, PostgreSQL, messaging và phụ thuộc ngoài, đồng thời xây dựng bộ test ổn định trong CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Maven Surefire và Maven Failsafe theo mục đích, pha thực thi và cách phát hiện class test.
2. Giải thích thứ tự `test`, `package`, `pre-integration-test`, `integration-test`, `post-integration-test` và `verify`.
3. Cấu hình `maven-failsafe-plugin` đúng cách trong `pom.xml` để JUnit 5 integration test chạy bằng `mvn verify`.
4. Chỉ ra vì sao `mvn integration-test` thường chưa đủ cho một vòng integration test hoàn chỉnh.
5. Tạo bài kiểm thử dùng Spring Boot, JUnit 5 và PostgreSQL Testcontainers với dữ liệu riêng.
6. Chạy hoặc bỏ qua integration test có chủ đích bằng Maven properties và kiểm tra report.
7. Thiết kế pipeline CI không bỏ sót test, không chạy trùng và có teardown an toàn.

## 2. Hiểu thứ tự các pha Maven

Maven phân biệt **lifecycle**, **phase** và **plugin goal**:

- *Lifecycle* là quy trình build có các pha theo thứ tự.
- *Phase* là mốc trong quy trình, ví dụ `test` hoặc `verify`.
- *Plugin goal* là công việc cụ thể, ví dụ `surefire:test` hoặc `failsafe:integration-test`, có thể được gắn (*bind*) vào một phase.

Một phần của Maven default lifecycle:

~~~text
validate
   |
compile
   |
test-compile
   |
test                     ← Surefire thường thực thi unit tests
   |
package                  ← Đóng gói JAR/WAR nếu cấu hình phù hợp
   |
pre-integration-test     ← Chuẩn bị môi trường nếu có plugin bind
   |
integration-test         ← Failsafe thực thi integration tests
   |
post-integration-test    ← Teardown nếu có plugin bind
   |
verify                   ← Failsafe kiểm tra test results
~~~

Khi bạn yêu cầu Maven chạy **một phase**, Maven chạy các pha đứng trước nó trong cùng lifecycle. Mỗi pha chỉ thực hiện công việc nếu có goal phù hợp được bind vào đó (thông qua packaging defaults hoặc cấu hình POM).

### 2.1. Bảng ý nghĩa các lệnh

| Lệnh | Maven chạy đến pha nào? | Điều cần nhớ |
| --- | --- | --- |
| `mvn test` | `test` | Chạy Surefire theo cấu hình, chưa chạy pha dành cho Failsafe. |
| `mvn package` | `package` | Tạo artifact, chưa đến `integration-test`. |
| `mvn integration-test` | `integration-test` | Chưa chạy `post-integration-test` và `verify`. |
| `mvn verify` | `verify` | Đi qua setup, integration tests, teardown và final verification nếu các goal đã được bind. |
| `mvn failsafe:integration-test` | Gọi trực tiếp một goal | Không tự động chạy toàn bộ lifecycle chuẩn bị. |
| `mvn failsafe:verify` | Gọi trực tiếp một goal | Không tự động chạy IT trước đó. |

**Quy tắc vận hành:** khi Failsafe đã được cấu hình đúng, dùng `mvn verify` cho một vòng kiểm thử tích hợp đầy đủ, đặc biệt trong CI.

### 2.2. Sơ đồ lifecycle tích hợp

~~~mermaid
flowchart TD
    A[validate / compile / test-compile] --> B[test: Surefire]
    B --> C[package]
    C --> D[pre-integration-test: chuẩn bị tài nguyên]
    D --> E[integration-test: Failsafe chạy IT]
    E --> F[post-integration-test: thu dọn]
    F --> G[verify: Failsafe xét kết quả]
    G --> H{Báo cáo hợp lệ và đạt?}
    H -- Có --> I[BUILD SUCCESS]
    H -- Không --> J[BUILD FAILURE]
~~~

Sơ đồ thể hiện mối quan hệ logic. Maven **không tự khởi động Docker hay server** chỉ vì đến phase `pre-integration-test`. Việc đó chỉ xảy ra nếu có plugin goal được cấu hình hoặc JUnit/Testcontainers tự quản lý tài nguyên bên trong test.

## 3. Surefire và Failsafe: cùng chạy test nhưng khác trách nhiệm

Hai Maven plugin này có thể chạy JUnit Platform/JUnit Jupiter khi dependencies và provider tương thích. Khác biệt quan trọng nằm ở **giai đoạn build** và **thời điểm báo thất bại**.

| Tiêu chí | Surefire | Failsafe |
| --- | --- | --- |
| Vai trò phổ biến | Unit test, test chạy nhanh | Integration test |
| Goal chạy test | `surefire:test` | `failsafe:integration-test` |
| Phase điển hình | `test` | `integration-test` |
| Goal kết luận IT | Không có bước riêng kiểu Failsafe | `failsafe:verify` ở `verify` |
| Khi assertion thất bại | Thường fail ngay tại `test` | Ghi kết quả và hoãn failure đến `verify` |
| Mẫu tên class mặc định | `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java` | `IT*.java`, `*IT.java`, `*ITCase.java` |
| Báo cáo mặc định | `target/surefire-reports/` | `target/failsafe-reports/` |
| Lệnh sử dụng | `mvn test` | `mvn verify` khi cấu hình bind goals |

### 3.1. Ví dụ quy ước tên

~~~text
src/test/java/com/example/shop/
├── pricing/
│   └── PriceCalculatorTest.java       # Surefire
├── ordering/
│   ├── OrderValidationTest.java       # Surefire
│   ├── OrderPersistenceIT.java        # Failsafe
│   └── OrderOutboxAtomicityIT.java    # Failsafe
└── payment/
    └── PaymentConsumerIT.java        # Failsafe
~~~

Một class có `@SpringBootTest` hoặc `@Testcontainers` **không tự động được Failsafe chọn**; Failsafe cần được khai báo trong POM, test nằm ở source set phù hợp và class phải khớp rule tìm test. Tương tự, `@Tag("integration")` chỉ có tác dụng lọc khi runner được cấu hình đọc tag đó.

### 3.2. Không đồng nhất "integration" với test phải chạy chậm

Một `@WebMvcTest` có thể kiểm tra tích hợp của routing, validation và JSON trong thời gian ngắn; theo chiến lược dự án, nó có thể chạy cùng Surefire. Một class kiểm tra migration/transaction với PostgreSQL thật nên đi qua Failsafe nếu nhóm muốn có giai đoạn hạ tầng rõ ràng.

Quyết định tên/runner dựa vào **chính sách build và rủi ro cần xác minh**, không chỉ sự xuất hiện của annotation.

## 4. Tại sao Failsafe hoãn báo lỗi đến `verify`?

### 4.1. Vấn đề khi test thất bại trước teardown

Giả sử một bài test HTTP thực yêu cầu:

1. `pre-integration-test`: khởi động JAR thành server trên cổng test.
2. `integration-test`: gửi request tới server, kiểm tra response và database.
3. `post-integration-test`: dừng server, giải phóng port và tài nguyên.
4. `verify`: báo kết quả test cuối cùng.

Nếu runner ngắt build ngay khi test ở bước 2 fail, bước 3 có thể không chạy. Failsafe được thiết kế để ghi lại thất bại trong quá trình thực thi IT và chỉ biến thất bại đó thành kết quả Maven tại goal `verify`.

~~~mermaid
sequenceDiagram
    participant M as Maven
    participant S as Plugin chuẩn bị
    participant F as Failsafe
    participant T as Plugin dọn dẹp
    M->>S: pre-integration-test
    S-->>M: Ứng dụng sẵn sàng
    M->>F: failsafe:integration-test
    F-->>M: Ghi summary có test fail
    Note over M,F: Hoãn kết luận test failure
    M->>T: post-integration-test
    T-->>M: Dừng app, đóng tài nguyên
    M->>F: failsafe:verify
    F-->>M: BUILD FAILURE
~~~

### 4.2. Giới hạn của cơ chế này

Failsafe giúp xử lý **test failures được runner ghi nhận**; nó không đảm bảo teardown luôn chạy trong mọi tình huống:

- Compile hoặc unit test thất bại ở pha trước có thể làm Maven dừng trước khi setup IT.
- Plugin setup ở `pre-integration-test` bị lỗi có thể ngăn các pha sau.
- JVM bị kill, máy CI hết bộ nhớ hoặc container runtime crash có thể phá vỡ lifecycle.
- Teardown plugin thất bại có thể làm build lỗi trước khi tới `verify`.

Với hạ tầng tự tạo ngoài JVM test, nên có thêm phương án cleanup ở cấp CI job khi bị hủy hoặc lỗi hệ thống. Với Testcontainers, để JUnit/Testcontainers quản lý container theo scope phù hợp nếu không có lý do phải dùng setup/teardown Maven thủ công.

### 4.3. Không dừng ở `mvn integration-test`

Một tình huống nguy hiểm:

~~~bash
mvn integration-test
~~~

Dù Failsafe đã chạy class `*IT`, lệnh này **chưa đi đến** `post-integration-test` và `failsafe:verify`. Kết quả exit code của Maven có thể chưa phản ánh assertion failures của IT và teardown đã bind cũng chưa chạy.

Nên dùng:

~~~bash
mvn verify
~~~

Phân biệt mục tiêu kỹ thuật: **thực thi test** xảy ra ở `integration-test`; **xác định trạng thái build theo kết quả IT** xảy ra ở `verify`.

## 5. Cấu hình Failsafe tối thiểu trong `pom.xml`

Một fragment cấu hình cơ bản:

~~~xml
<build>
  <plugins>
    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-surefire-plugin</artifactId>
      <version>3.5.2</version>
    </plugin>

    <plugin>
      <groupId>org.apache.maven.plugins</groupId>
      <artifactId>maven-failsafe-plugin</artifactId>
      <version>3.5.2</version>
      <executions>
        <execution>
          <id>integration-tests</id>
          <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
          </goals>
        </execution>
      </executions>
    </plugin>
  </plugins>
</build>
~~~

Ví dụ dùng phiên bản `3.5.2` để minh họa một cấu hình cụ thể; đây **không phải tuyên bố phiên bản mới nhất**. Dự án thực tế phải chọn phiên bản được phê duyệt và tương thích với JDK/JUnit.

Đây là fragment đặt trong `pom.xml` đã có `project`, dependencies và cấu hình khác. Maven Failsafe bind goal `integration-test` và `verify` vào các phase tương ứng theo metadata của plugin; với khai báo goals như trên, `mvn verify` sẽ chạy cả hai.

### 5.1. Khai báo JUnit 5

Nếu ứng dụng dùng Spring Boot parent/BOM, dependency test thông thường:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-test</artifactId>
  <scope>test</scope>
</dependency>
~~~

Nếu không dùng Spring Boot, có thể khai báo JUnit Jupiter riêng và quản lý version phù hợp:

~~~xml
<dependency>
  <groupId>org.junit.jupiter</groupId>
  <artifactId>junit-jupiter</artifactId>
  <version>5.11.4</version>
  <scope>test</scope>
</dependency>
~~~

Phiên bản JUnit này là ví dụ. Khi dùng Spring Boot BOM, thường nên để BOM quản lý phiên bản thay vì ép nhiều version JUnit Platform/Jupiter riêng rẽ. Test phải có JUnit Jupiter engine/provider phù hợp để được Maven phát hiện.

### 5.2. Quy tắc phát hiện test mặc định

Failsafe thường tìm:

~~~text
**/IT*.java
**/*IT.java
**/*ITCase.java
~~~

Surefire mặc định tìm:

~~~text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
~~~

Ví dụ `OrderPersistenceIT.java` sẽ phù hợp với Failsafe, còn `OrderServiceTest.java` phù hợp với Surefire.

Đặt file ở package tên `integration` không đủ để Failsafe tìm nếu tên class không khớp. Cũng đừng assume mọi suffix `*IntegrationTest` là Failsafe: suffix đó kết thúc bằng `Test` và thường được Surefire chọn theo mặc định.

### 5.3. Khi muốn dùng tên `*IntegrationTest`

Có thể đổi rule Failsafe:

~~~xml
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
    <includes>
      <include>**/*IntegrationTest.java</include>
      <include>**/*IT.java</include>
    </includes>
  </configuration>
</plugin>
~~~

Nhưng Surefire mặc định cũng chọn `*IntegrationTest.java` (vì khớp `*Test.java`). Để không chạy trùng, cấu hình exclude tương ứng trong Surefire:

~~~xml
<plugin>
  <groupId>org.apache.maven.plugins</groupId>
  <artifactId>maven-surefire-plugin</artifactId>
  <version>3.5.2</version>
  <configuration>
    <excludes>
      <exclude>**/*IntegrationTest.java</exclude>
    </excludes>
  </configuration>
</plugin>
~~~

Một dự án mới thường dễ vận hành hơn khi chọn một convention đơn giản: `*Test` cho Surefire, `*IT` cho Failsafe. Tùy convention nào cũng cần kiểm tra reports để tránh **một class bị chạy hai lần** hoặc **không được chạy lần nào**.

## 6. Ví dụ integration test Spring Boot, JUnit 5 và PostgreSQL Testcontainers

### 6.1. Hợp đồng giả định

Ứng dụng cung cấp:

- API `POST /api/orders` với `clientOrderId`, `sku`, `quantity`.
- Request hợp lệ trả HTTP `201 Created`.
- Service lưu một row vào bảng `orders` có trạng thái `CREATED`.
- Service lưu một row `OrderCreated` trong `outbox_events` cùng transaction.
- Spring Boot có migration tạo schema cho PostgreSQL khi application context khởi động.

Mục tiêu test: chứng minh tương tác API → service → PostgreSQL và outbox persistence. Chưa kiểm tra Kafka publisher hoặc HTTP socket thực.

### 6.2. Dependencies liên quan

Trong một ứng dụng Spring Boot đã được quản lý dependencies phù hợp:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
~~~

Ví dụ này sử dụng naming của Testcontainers 1.x; phiên bản thực của dự án có thể dùng artifact/module khác, cần quản lý thống nhất với BOM hoặc dependency management. Ứng dụng còn phải có Spring MVC, JDBC/JPA và migration dependencies tương ứng; nếu các starter đó đã có trong POM thì không cần thêm trùng.

### 6.3. Test class theo convention Failsafe

Đặt tại `src/test/java/com/example/orders/OrderPersistenceIT.java`:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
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

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mockMvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndCorrespondingOutboxEvent() throws Exception {
        String id = UUID.randomUUID().toString();

        String body = """
                {
                  "clientOrderId": "%s",
                  "sku": "BOOK-001",
                  "quantity": 2
                }
                """.formatted(id);

        mockMvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated());

        Integer orderCount = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM orders
                WHERE client_order_id = ? AND status = 'CREATED'
                """,
                Integer.class, id);

        Integer eventCount = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM outbox_events
                WHERE aggregate_key = ? AND event_type = 'OrderCreated'
                """,
                Integer.class, id);

        assertThat(orderCount).isEqualTo(1);
        assertThat(eventCount).isEqualTo(1);
    }
}
~~~

**Giới hạn ví dụ:** đây là test minh họa cho ứng dụng có controller, schema, migration và business logic đúng như mô tả; không phải đoạn Java chạy độc lập trong dự án trống. Test container là PostgreSQL thật, nhưng `MockMvc` chạy Spring MVC trong test process và không mở HTTP socket thực. Với yêu cầu kiểm tra web server/socket/TLS, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` và HTTP client thật.

### 6.4. Tại sao không đặt `@Transactional` trên test này?

Một test-managed transaction có thể rollback sau test, và nếu MVC/service chạy cùng thread, assertion đọc được dữ liệu **chưa commit**. Khi cần chứng minh persistence bền vững qua transaction boundary, phải hiểu thread và connection của phép đọc, tránh lấy rollback của test làm bằng chứng commit.

Trong test nhiều lớp sử dụng chung Testcontainer, cũng cần đảm bảo Spring context cache không giữ datasource tới container đã stop sau class trước; lựa chọn vòng đời container, context và fixture phù hợp với cả suite.

### 6.5. Lịch thực thi khi chạy Maven

~~~text
mvn test
  └── Surefire: chạy *Test, thường bỏ OrderPersistenceIT

mvn verify
  ├── Surefire: chạy *Test
  ├── package
  ├── pre-integration-test (nếu có goal setup)
  ├── Failsafe: tìm OrderPersistenceIT
  │   ├── Testcontainers khởi động PostgreSQL
  │   ├── Spring Boot khởi động context và migration
  │   └── JUnit chạy createsOrderAndCorrespondingOutboxEvent
  ├── post-integration-test (nếu có goal teardown)
  └── Failsafe verify: kết luận kết quả integration tests
~~~

Trong ví dụ, Testcontainers do extension quản lý ở vòng đời lớp, không cần tạo plugin start/stop Docker trong POM.

## 7. `pre-integration-test` và `post-integration-test` dùng lúc nào?

Hai phase này đặc biệt hữu ích khi cần **dịch vụ ngoài JVM test** như một Spring Boot JAR chạy riêng trên random/fixed port, ứng dụng mẫu, HTTP gateway hoặc environment phục vụ kiểm tra.

| Phase | Goal ví dụ (tùy plugin thật sự có) | Vai trò |
| --- | --- | --- |
| `pre-integration-test` | Start ứng dụng đã package và chờ readiness | Chuẩn bị môi trường |
| `integration-test` | `failsafe:integration-test` | Gửi HTTP request/test business |
| `post-integration-test` | Stop ứng dụng và dọn resources | Teardown |
| `verify` | `failsafe:verify` | Đánh giá summary, báo build |

Không có plugin start/stop mặc định cho mọi ứng dụng. Khi dùng Spring Boot Maven Plugin, Cargo hoặc plugin Docker khác, cần cấu hình goal/port/lifecycle dựa trên chính plugin và hệ thống đang dùng.

### 7.1. Readiness khác container started

Nếu test cần PostgreSQL/Kafka thật, chỉ thấy container `running` hoặc port mở chưa chứng minh database đã chấp nhận JDBC hoặc Kafka topic/consumer đã sẵn sàng.

Các điều kiện thường cần:

- PostgreSQL: kết nối JDBC thật, migration thành công, schema có bảng cần thiết.
- Kafka: broker metadata/topic phù hợp, listener assignment khi bài test phụ thuộc vào subscription.
- HTTP stub: server nghe cổng và mappings của scenario đã được đăng ký.
- Spring app: context khởi động thành công, readiness có ý nghĩa theo dependency đang được kiểm tra.

Dùng wait strategy/polling có deadline khi cần. `Thread.sleep(5000)` không chứng minh readiness.

### 7.2. Khi setup fail thì teardown có bảo đảm không?

Không. Nếu plugin setup ở `pre-integration-test` lỗi trước khi Failsafe chạy, Maven có thể dừng và không đi tới `post-integration-test`. Khi CI bị hủy đột ngột cũng không nên kỳ vọng Maven luôn dọn được. Với tài nguyên ngoài test JVM, cần phương án cleanup bổ sung ở tầng runner hoặc infrastructure, ví dụ job cleanup chạy khi thất bại/hủy theo chính sách CI.

### 7.3. Khi không cần setup/teardown Maven

Nếu mỗi class dùng `@Testcontainers` và `@Container`, Testcontainers quản lý start/stop theo vòng đời JUnit; đôi khi không cần bất kỳ goal nào ở hai pha setup/teardown của Maven. Failsafe vẫn có nhiệm vụ chọn, chạy, ghi report và verify kết quả test.

## 8. Lệnh Maven quan trọng để làm việc và debug

Giả sử POM đã cấu hình Surefire/Failsafe:

| Lệnh | Kết quả mong đợi | Lưu ý |
| --- | --- | --- |
| `mvn test` | Chạy Surefire ở phase `test` | Phù hợp fast feedback. |
| `mvn package` | Kiểm tra sớm và build artifact | Không đến Failsafe phase. |
| `mvn verify` | Chạy các phase qua `verify` | Quy trình IT đầy đủ. |
| `mvn clean verify` | Dọn output cũ và chạy đến verify | Phù hợp CI sạch. |
| `mvn -DskipITs verify` | Bỏ chạy Failsafe IT nhưng vẫn chạy những phần build khác | Không được báo là đã pass IT. |
| `mvn -Dit.test=OrderPersistenceIT verify` | Chọn một class test của Failsafe | Dùng khi debug. |
| `mvn -DskipTests verify` | Thường bỏ chạy Surefire và Failsafe tests | Không phải kết quả kiểm thử xanh. |
| `mvn -Dmaven.test.skip=true package` | Bỏ cả compile test sources và chạy tests trong những plugin hỗ trợ | Chỉ dùng khi có chủ đích. |

### 8.1. `-Dtest` và `-Dit.test`

~~~bash
mvn -Dtest=OrderServiceTest test
mvn -Dit.test=OrderPersistenceIT verify
~~~

- `-Dtest` là selector thường dùng cho Surefire.
- `-Dit.test` là selector của Failsafe.

Nếu chạy module chỉ có IT, Surefire có thể không tìm được class theo rule mặc định và không chạy gì ở pha `test`; điều đó không nhất thiết là lỗi. Vẫn phải xác nhận Failsafe đã chạy những IT mong đợi.

### 8.2. Không lạm dụng skip properties

- `skipITs`: dùng để bỏ qua Failsafe integration test.
- `skipTests`: thường bỏ chạy tests ở cả Surefire/Failsafe, nhưng test code vẫn có thể được compile.
- `maven.test.skip`: có thể bỏ cả test compilation tùy plugin, ảnh hưởng kiểm tra khả năng biên dịch test.

Nếu pipeline gate có các properties này, phải thể hiện trạng thái **skipped**, không in một kết luận đánh lừa rằng integration test đã thành công.

### 8.3. Chạy một class IT nhưng vẫn đến verify

~~~bash
mvn -B -ntp -Dit.test=OrderPersistenceIT verify
~~~

`-B` là batch mode, `-ntp` tắt transfer progress phù hợp CI. Việc chọn class không thay đổi nhu cầu chạy đến pha `verify` để Failsafe quyết định kết quả.

## 9. Báo cáo test và điều kiện thất bại

Các thư mục báo cáo mặc định điển hình:

~~~text
target/
├── surefire-reports/
│   ├── TEST-*.xml
│   └── *.txt
└── failsafe-reports/
    ├── TEST-*.xml
    ├── *.txt
    └── failsafe-summary.xml
~~~

- `surefire-reports` ghi unit/fast test results của Surefire.
- `failsafe-reports` ghi execution result của IT.
- `failsafe-summary.xml` chứa summary mà `failsafe:verify` dùng để xác định kết quả.

Đường dẫn và file thực tế có thể được đổi trong plugin config hoặc thay đổi theo provider/version. Khi debug, ưu tiên đọc XML report và log Maven tương ứng với module chạy test.

### 9.1. Điều gì xảy ra nếu test IT fail?

Ví dụ `OrderPersistenceIT` thất bại do SQL constraint:

~~~text
maven-surefire-plugin:test            → unit tests pass
maven-failsafe-plugin:integration-test → OrderPersistenceIT FAIL
post-integration-test                 → teardown nếu được bind
maven-failsafe-plugin:verify          → BUILD FAILURE
target/failsafe-reports/              → XML, stack trace, summary
~~~

Vì thế **đừng nhìn một dòng log của `failsafe:integration-test` mà kết luận toàn build đã thành công**; cần xem exit code ở cuối `mvn verify`.

### 9.2. Trường hợp đáng sợ: "0 tests" mà build vẫn xanh

Những nguyên nhân thường gặp:

- Đặt tên `OrderPersistenceIntegrationTest` nhưng chỉ cấu hình Failsafe mặc định cho `*IT`.
- Thiếu Failsafe execution hoặc execution chỉ có goal `verify`.
- Một Maven profile không được bật.
- `skipITs` hoặc `skipTests` đã được truyền ngầm từ CI.
- Includes, excludes hoặc JUnit tag filter loại hết class.

Với module **bắt buộc phải có IT**, có thể cấu hình:

~~~xml
<configuration>
  <failIfNoTests>true</failIfNoTests>
</configuration>
~~~

Đặt trong Failsafe plugin của module đó. Không bật máy móc cho mọi module nếu một số module hợp lệ chỉ có unit tests; chúng có thể fail chỉ vì không có integration tests. CI nên đọc **số lượng IT đã thực thi** từ reports và so với mức mong đợi, bên cạnh việc kiểm tra exit code.

### 9.3. Không dùng `testFailureIgnore` để làm gate xanh giả

Một build không phát hiện lỗi IT nếu:

- Chỉ gọi `mvn integration-test` nhưng bỏ qua `verify`.
- Tắt test bằng skip flags.
- Dùng testFailureIgnore mà không có kiểm tra báo cáo độc lập.
- Chạy Failsafe với filter sai và không giám sát số test.
- Lọc các test thất bại ra khỏi suite mà không có chính sách rõ ràng.

Có thể bỏ qua test có chủ đích trong một workflow chỉ để build artifact, nhưng không thể xem workflow đó là bằng chứng các tích hợp đang hoạt động.

## 10. JUnit 5 tags và cách chia nhóm khi dùng Failsafe

Có thể gắn tags cho test:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("db")
class OrderPersistenceIT {
    @Test
    void persistsOrder() {
        // ...
    }
}

@Tag("kafka")
class PaymentConsumerIT {
    @Test
    void handlesPaymentEvent() {
        // ...
    }
}
~~~

Theo naming mặc định, cả hai class đều được Failsafe tìm vì hậu tố `IT`. Nếu muốn chỉ chạy nhóm `db`, có thể cấu hình Failsafe:

~~~xml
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
    <groups>db</groups>
  </configuration>
</plugin>
~~~

`groups` được provider JUnit Platform hỗ trợ để lọc tag trong cấu hình tương ứng. **Lưu ý:** cấu hình cố định `db` sẽ loại nhóm `kafka`. Dùng profile hoặc CI job rõ ràng khi phân nhóm và có một gate tổng hợp chạy đầy đủ nhóm bắt buộc.

Ba trục tổ chức nên tách bạch:

| Trục | Ví dụ | Dùng để làm gì |
| --- | --- | --- |
| Runner/lifecycle | `*Test`, `*IT` | Surefire hoặc Failsafe |
| Loại dependency | `db`, `kafka`, `external-http` | Chạy nhóm hạ tầng cần thiết |
| Nghiệp vụ | `ordering`, `payment` | Tìm test khi thay đổi tính năng |

Đặt tag không có nghĩa test tự được discover hoặc tự chạy trong Maven phase khác.

## 11. Testcontainers trong vòng đời Failsafe

### 11.1. Maven điều phối build, JUnit quản lý test, Testcontainers quản lý container

| Cơ chế | Vòng đời sở hữu | Ví dụ |
| --- | --- | --- |
| Maven | Build phases và plugin goals | `pre-integration-test`, `verify` |
| Failsafe | Discovery, execution, results | `OrderPersistenceIT` |
| JUnit Jupiter | Test class/method lifecycle | `@BeforeEach`, `@AfterAll` |
| Testcontainers extension | Container theo test/class | Instance/static `@Container` |
| Spring TestContext | Application context và cache | `@SpringBootTest` |
| Fixture/cleanup | Dữ liệu nghiệp vụ của scenario | Order ID, event ID, Kafka topic/key |

Một JVM có thể giữ Spring context sau khi JUnit extension dừng container cuối class. Khi class sau reuse context, datasource trỏ tới container cũ có thể khiến test fail. Để tránh mismatch, chọn container lifecycle sống đủ lâu so với context (ví dụ singleton per-JVM hoặc Spring-managed container khi phù hợp), hoặc quản lý context invalidation có chủ đích.

### 11.2. Container started chưa đồng nghĩa readiness

Test có thể fail trước `@Test` do Spring context hoặc migration. Đừng đổ lỗi cho Failsafe discovery khi log chỉ ra database chưa sẵn sàng.

Kiểm tra theo lớp:

1. Container runtime hoạt động.
2. Container có protocol readiness (PostgreSQL JDBC, Kafka bootstrap).
3. Schema/migrations hoặc topic/mappings đã sẵn sàng.
4. Spring context khởi động thành công.
5. Fixture riêng đã được tạo và commit khi cần.
6. Business assertion được thực hiện.

### 11.3. Async messaging cần chờ business state

Giả sử một IT publish Kafka message rồi xác minh consumer cập nhật đơn hàng:

~~~java
String eventId = UUID.randomUUID().toString();

kafkaTemplate.send(
        "payments.captured", eventId,
        new PaymentCaptured(eventId, orderId))
    .get(5, TimeUnit.SECONDS);

// Producer ack không có nghĩa consumer đã xử lý xong.
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderProbe.statusOf(orderId)).isEqualTo("PAID"));
~~~

Đoạn trên là ví dụ lõi scenario; cần cấu hình KafkaTemplate, listener, Awaitility, fixture, database và serializers phù hợp. Chờ consumer readiness/assignment nếu rủi ro của test phụ thuộc vào subscription được thiết lập. Đừng thay điều kiện chờ bằng `Thread.sleep` cố định.

### 11.4. Chia sẻ container không có nghĩa chia sẻ fixture

Một PostgreSQL container có thể phục vụ nhiều class IT, nhưng mỗi test vẫn cần `clientOrderId` riêng, query theo ID và cleanup dữ liệu của chính mình. Với Kafka, Redis hoặc WireMock, message key, consumer group, cache key và mapping/journal phải có isolation phù hợp. Failsafe không tự cô lập state nghiệp vụ.

## 12. Cấu trúc CI dùng Surefire + Failsafe

Một pipeline đơn giản:

~~~mermaid
flowchart TD
    A[Pull request] --> B[Checkout, JDK, Maven]
    B --> C[Compile + Surefire]
    C --> D{Fast tests pass?}
    D -- Không --> E[Fail, lưu Surefire reports]
    D -- Có --> F[Verify: Failsafe với hạ tầng thật]
    F --> G{Integration tests pass?}
    G -- Không --> H[Fail, lưu Failsafe + container logs]
    G -- Có --> I[Merge gate đạt]
~~~

### 12.1. Lệnh tối thiểu trong CI

~~~bash
mvn -B -ntp clean verify
~~~

CI runner cần có JDK/Maven tương thích, Docker hoặc container runtime nếu test dùng Testcontainers, quyền pull image, CPU/RAM và network cần thiết. Secrets/credentials phải đi qua CI secret store, không hardcode hoặc in log.

### 12.2. Có thể tách fast lane và infra lane

Một thiết kế:

~~~text
Job A: mvn -B -ntp test
Job B: mvn -B -ntp verify
~~~

Job A cho phản hồi sớm. Job B chạy cả Surefire ở phase `test` (trừ khi đã cấu hình khác) rồi Failsafe; điều này có thể khiến unit tests chạy lặp. Nếu tối ưu để tránh lặp, cần cấu hình lựa chọn test rõ và kiểm tra **không có nhóm bắt buộc nào bị bỏ sót**.

Các job khác nhau thường chạy trong process/JVM riêng: Testcontainers singleton static trong Job A không được xem là cùng instance với Job B, và artifact/package có thể cần được tái tạo hoặc chuyển giao đúng cách.

### 12.3. Chạy một phần suite theo rủi ro

Một PR đổi schema nên chạy DB IT; PR đổi Kafka event schema nên chạy producer/consumer IT. Tuy nhiên, nếu cả hai nhóm đều bắt buộc trước merge thì chúng phải được gate ở đâu đó trước merge, không nên để lỗi quan trọng chỉ xuất hiện khi nightly chạy.

Khi dùng Maven profiles để bật nhóm nặng, phải khai báo profiles thật trong POM và giữ tên/tiêu chí rõ ràng. `mvn -Pextended verify` chỉ có tác dụng nếu `extended` đã được định nghĩa.

## 13. Maven reactor nhiều module

Ví dụ repository:

~~~text
commerce-parent/
├── pom.xml
├── domain/
│   └── pom.xml
├── order-service/
│   └── pom.xml
└── payment-worker/
    └── pom.xml
~~~

- `domain` có thể chỉ có unit tests.
- `order-service` cần PostgreSQL IT.
- `payment-worker` cần Kafka + PostgreSQL IT.

Từ root:

~~~bash
mvn -B -ntp verify
~~~

Maven chạy reactor theo dependency graph. Plugin executions phải **có hiệu lực trong module chứa IT**. Parent dùng `pluginManagement` để thống nhất version/configuration nhưng chỉ đặt một version trong `pluginManagement` **không tự động bind Failsafe goals** vào mọi child module.

### 13.1. Cấu hình parent và module

Ví dụ phần quản lý version ở parent:

~~~xml
<build>
  <pluginManagement>
    <plugins>
      <plugin>
        <groupId>org.apache.maven.plugins</groupId>
        <artifactId>maven-failsafe-plugin</artifactId>
        <version>3.5.2</version>
      </plugin>
    </plugins>
  </pluginManagement>
</build>
~~~

Module nào cần Failsafe phải có plugin/execution có hiệu lực, có thể khai báo trong `<build><plugins>` của module hoặc kế thừa cấu hình thực thi phù hợp từ parent. Cần cẩn thận với `failIfNoTests` nếu module thuần domain không chứa IT.

### 13.2. Chọn module liên quan

~~~bash
mvn -pl order-service -am verify
~~~

`-pl` chọn module; `-am` cũng xây dựng các module trong reactor mà module được chọn phụ thuộc. Lệnh này **không có nghĩa** đã chạy IT của mọi module khác, chẳng hạn `payment-worker` nếu không nằm trong tập được build.

Đọc báo cáo IT theo từng module để biết thực tế những class nào đã chạy.

## 14. Các lỗi cấu hình hay gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `mvn test` không chạy `OrderPersistenceIT` | Surefire không chọn `*IT` mặc định | Dùng `mvn verify` với Failsafe. |
| `mvn verify` chạy 0 IT | Chưa bind goals, sai tên class, skip hoặc tag filter | Kiểm tra POM, logs, Failsafe reports. |
| Một IT chạy hai lần | `*IntegrationTest` được cả hai plugin include | Đổi convention hoặc thêm excludes. |
| `mvn integration-test` kết thúc xanh dù test assertion fail | Chưa tới `failsafe:verify` | Chạy `mvn verify`. |
| Server không được dừng | Không tới `post-integration-test` hoặc plugin teardown lỗi | Bind teardown, thêm cleanup CI. |
| Spring context fail trước test method | DB, migration hoặc bean config hỏng | Kiểm tra startup exception/container logs. |
| `No tests were executed` | JUnit dependencies/provider hoặc filters sai | Kiểm tra discovery và dependency alignment. |
| Build xanh với 0 IT | Failsafe không phát hiện class, `failIfNoTests` chưa cấu hình | Thêm kiểm tra test counts tại module bắt buộc. |
| Docker unavailable trên CI | Runner không có container runtime/permissions | Sửa môi trường runner, không tắt IT lặng lẽ. |
| Kafka test flaky | Consumer chưa assigned, async state chưa đạt | Readiness, unique IDs, polling đúng điều kiện. |
| Test chạy riêng xanh, suite lỗi | Shared state, Spring context cache và container lifecycle lệch | Cô lập fixture và đồng bộ lifecycle. |
| Job skip IT nhưng báo passed | Skip flags được dùng không rõ ràng | Báo trạng thái skipped, bỏ skip ở merge gate. |

### 14.1. Quy trình chẩn đoán khi Failsafe không chạy test

1. Xác minh class nằm trong `src/test/java` và khớp `*IT` hoặc pattern đã cấu hình.
2. Xác minh POM có Failsafe execution bind **cả hai goals**.
3. Chạy `mvn clean verify` trong module đúng.
4. Xem logs có `maven-failsafe-plugin:integration-test` và `maven-failsafe-plugin:verify` không.
5. Đọc `target/failsafe-reports`, tìm số test/summary/stack trace.
6. Kiểm tra `-DskipITs`, `-DskipTests`, `groups`, includes/excludes và profiles.
7. Nếu class vẫn không được tìm, kiểm tra dependency JUnit Jupiter/JUnit Platform và version plugin.
8. Khi đã chạy được, xác minh exit code cuối của `verify` phản ánh một test fail có chủ đích trong môi trường thử nghiệm an toàn.

Không coi chỉ số `BUILD SUCCESS` là bằng chứng đầy đủ nếu suite được kỳ vọng có IT nhưng report cho biết **0 bài đã chạy**.

## 15. Ví dụ chiến lược test cho nghiệp vụ đặt hàng

Giả sử yêu cầu gồm: request không hợp lệ bị từ chối; order + outbox ghi nguyên tử; publisher công bố event; consumer nhận payment và cập nhật order.

| Tên class | Runner | Điểm bắt đầu | Điều được kiểm tra | Hạ tầng |
| --- | --- | --- | --- | --- |
| `OrderValidationTest` | Surefire | Spring MVC slice | HTTP `400` cho request sai | Spring MVC |
| `OrderPersistenceIT` | Failsafe | API/service | Order và outbox tồn tại | PostgreSQL |
| `OrderRollbackIT` | Failsafe | API/service có lỗi outbox | Không partial commit | PostgreSQL |
| `OrderPublisherIT` | Failsafe | Publisher | Kafka record đúng key/payload | Kafka, DB nếu cần |
| `PaymentConsumerIT` | Failsafe | Publish event | Order thành `PAID` | Kafka + PostgreSQL |

Định nghĩa test theo rủi ro ở từng ranh giới giúp Failsafe report lỗi đúng vùng. Không cần một class duy nhất mở PostgreSQL, Kafka, Redis, WireMock cho mọi scenario.

Một CI đáng tin sẽ chạy Surefire thường xuyên và Failsafe cho những tích hợp bắt buộc trước merge. Unit test pass chỉ chứng minh các phần đã được Surefire kiểm tra; IT pass phải được xác nhận riêng bởi Failsafe `verify` và reports.

## 16. Bài tập thực hành

### Bài tập 1 — Lệnh nào thực hiện teardown?

Một dự án cấu hình plugin start server ở `pre-integration-test`, Failsafe ở `integration-test`, stop server ở `post-integration-test` và verify ở `verify`. Nhóm chạy:

~~~bash
mvn integration-test
~~~

Một integration test fail, server vẫn còn chạy, exit code Maven trông có vẻ thành công.

**Câu hỏi:** vì sao? Thay lệnh bằng gì?

**Gợi ý:** `integration-test` là phase trước `post-integration-test` và `verify`; Failsafe hoãn kết luận test failure. Dùng `mvn verify` để chạy teardown và kiểm tra summary.

### Bài tập 2 — Test nào được chạy bởi plugin nào?

Có ba class:

~~~text
OrderServiceTest.java
OrderPersistenceIT.java
OrderPersistenceIntegrationTest.java
~~~

POM dùng Surefire/Failsafe mặc định.

**Câu hỏi:** class nào được Surefire và Failsafe chọn? Đổi tên/classification như thế nào để DB IT chỉ chạy trong Failsafe?

**Gợi ý:** `OrderServiceTest` và `OrderPersistenceIntegrationTest` kết thúc bằng `Test` nên Surefire có thể chọn. `OrderPersistenceIT` thuộc Failsafe. Dùng suffix `IT` cho DB IT hoặc cấu hình includes/excludes đồng bộ.

### Bài tập 3 — Nhận diện false green

CI chạy:

~~~bash
mvn -B -DskipITs verify
~~~

Dashboard báo "All integration tests passed".

**Câu hỏi:** kết luận này có đúng không?

**Gợi ý:** không; Failsafe IT bị skip. Job có thể build thành công nhưng không xác minh integration. Bỏ skip ở gate bắt buộc, đọc reports/số test và thể hiện skip đúng nghĩa.

### Bài tập 4 — Không có IT trong module

Parent Maven bật `failIfNoTests=true` cho Failsafe trên toàn reactor; module `domain` chỉ chứa unit tests.

**Câu hỏi:** vấn đề nào có thể xảy ra? Cách thiết kế tốt hơn?

**Gợi ý:** module không có IT hợp lệ có thể bị fail. Chỉ bắt buộc có IT ở các module chịu trách nhiệm integration tests, hoặc kiểm tra count theo module/profile trong CI.

### Bài tập 5 — Lỗi khởi động DB khác lỗi assertion

Một `OrderPersistenceIT` dùng `@SpringBootTest` và PostgreSQL Testcontainers. Trước khi JUnit vào method, Flyway migration lỗi vì bảng chưa có quyền tạo index.

**Câu hỏi:** có nên tăng `Thread.sleep(30_000)` để sửa không? Cần xem gì?

**Gợi ý:** đây là migration/config failure, không phải bằng chứng DB cần thêm thời gian. Đọc exception khởi động context, JDBC URL, user permissions, migration logs và container logs. Fix root cause rồi mới chạy test.

## 17. Checklist đưa Failsafe vào dự án và CI

- [ ] Quy ước tên `*Test` và `*IT` rõ ràng, không chạy trùng hoặc bỏ sót class.
- [ ] POM dùng phiên bản Surefire/Failsafe tương thích với JUnit 5.
- [ ] Failsafe execution có cả `integration-test` và `verify` goals.
- [ ] CI chạy đến `verify`, không dừng ở `integration-test`.
- [ ] Setup và teardown ngoài JVM được bind đúng vào `pre-integration-test` và `post-integration-test`.
- [ ] Có phương án dọn tài nguyên khi CI bị hủy hoặc setup fail.
- [ ] Testcontainers/DB/broker đã ready và migrations/topic/stub mapping hợp lệ.
- [ ] Spring context và container lifecycle tương thích khi cache context giữa các lớp.
- [ ] Fixture sử dụng ID/correlation riêng, không lấy dữ liệu test khác làm bằng chứng.
- [ ] Transaction, commit/rollback và cleanup phù hợp với mục tiêu integration test.
- [ ] Với messaging async, test chờ business state bằng deadline hữu hạn.
- [ ] Lệnh debug `-Dit.test` và selector JUnit/filters hoạt động đúng.
- [ ] Surefire và Failsafe reports được lưu ở CI, cùng logs container khi fail.
- [ ] Các module bắt buộc có IT không được pass giả với `0 tests`.
- [ ] Skip flags được sử dụng có chủ đích và không bị dashboard báo thành passed.
- [ ] Các integration tests quan trọng về schema, transaction, messaging được gate trước merge theo chính sách.

## 18. Kết luận

**Maven Surefire** thường thực thi test ở pha `test`. **Maven Failsafe** thực thi integration tests ở pha `integration-test`, ghi kết quả để Maven có thể đi tiếp qua `post-integration-test`, rồi **kết luận thất bại hoặc thành công ở pha `verify`**.

Để tổ chức integration test JUnit/Spring/Testcontainers đáng tin cậy, cần phối hợp ba lớp trách nhiệm: Maven điều phối lifecycle, Failsafe phát hiện/thực thi/verify bài test, và JUnit/Spring/Testcontainers quản lý môi trường cùng dữ liệu theo đúng ranh giới. Dùng `mvn verify` trong CI, kiểm tra báo cáo để biết test thực sự đã chạy, đồng thời cô lập fixture, transaction và asynchronous state.

**Build xanh chỉ có giá trị khi các integration test cần thiết đã được chạy, kết quả được Failsafe xác minh và tài nguyên kiểm thử được quản lý đúng vòng đời.**
