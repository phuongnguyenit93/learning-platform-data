# Vòng đời container theo test, lớp và toàn bộ phiên chạy

## 1. Vì sao cần chủ động thiết kế vòng đời container?

Trong kiểm thử tích hợp, *Testcontainers* cho phép JUnit và Spring TestContext sử dụng những phụ thuộc thật như PostgreSQL, Kafka, Redis hay một dịch vụ HTTP chạy trong container. Nhờ đó, bài test có thể phát hiện các lỗi SQL, transaction, serialization, routing và cấu hình mà mock không mô phỏng được.

Tuy nhiên, container cần thời gian khởi động và có trạng thái sống lâu hơn một lời gọi phương thức. Nếu khởi động mới PostgreSQL cho từng test, bộ test có thể chậm đáng kể. Nếu chia sẻ PostgreSQL cho nhiều lớp, dữ liệu cũ có thể khiến test sau thất bại hoặc vượt qua sai. Nếu container bị dừng sau lớp đầu tiên trong khi Spring vẫn cache application context, lớp tiếp theo có thể cố kết nối đến một container đã dừng.

**Câu hỏi chính của bài học:** container nên được tạo, khởi động và dừng ở cấp **mỗi test**, **mỗi lớp**, hay **toàn bộ phiên chạy test**?

Bài thuộc chương **Testcontainers** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, có mục tiêu học cách dùng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để kiểm chứng tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài, đồng thời giữ bộ test ổn định trong CI.

Sau khi học, bạn có thể:

1. Mô tả chính xác vòng đời của container khi dùng `@Testcontainers` và `@Container` với field instance hoặc static.
2. Áp dụng mẫu container dùng chung trong một JVM test mà không nhầm với cơ chế **reusable containers** giữa nhiều phiên.
3. Chọn phạm vi vòng đời theo mục tiêu test, chi phí startup và yêu cầu cô lập trạng thái.
4. Nhận biết lỗi Spring TestContext cache giữ URL/port của container đã bị dừng.
5. Thiết kế fixture, cleanup, transaction và cách chạy song song phù hợp với container dùng chung.
6. Xây dựng một chiến lược có thể giải thích và đo được trong CI.

## 2. Ba phạm vi vòng đời khác nhau ở điểm nào?

### 2.1. Theo từng test method (*per-test*)

Mỗi phương thức `@Test` có một container riêng. Testcontainers khởi động container trước bài test và dừng sau bài test. Điều này giúp hạn chế tác động trạng thái giữa các bài, nhưng mỗi test có thể phải trả chi phí startup.

### 2.2. Theo từng lớp (*per-class*)

Các test method trong cùng một lớp chia sẻ một container. Container khởi động trước các test của lớp và dừng sau khi lớp hoàn thành. Bài test vẫn cần cleanup hoặc định danh riêng vì state database, topic, cache có thể tồn tại qua các method.

### 2.3. Theo toàn bộ phiên chạy (*per-run / per-test-JVM*)

Các lớp test sử dụng **một container được khởi động một lần trong cùng JVM hoặc class loader**. Chẳng hạn, một singleton Java dùng `static` để start PostgreSQL và để tất cả các integration test class dùng cùng JDBC URL.

Điều quan trọng là hiểu chữ “phiên”: nếu Gradle tạo nhiều test JVM fork, chạy hai test task khác nhau hoặc CI chia test thành nhiều job, mỗi JVM/job có thể có container khác nhau. Việc chia sẻ ở cấp Java static **không** tự động vượt qua ranh giới process.

### 2.4. Bảng so sánh

| Tiêu chí | Per-test | Per-class | Per-run trong JVM |
| --- | --- | --- | --- |
| Điểm start | Trước từng test method | Trước các test của lớp | Khi singleton hoặc test infrastructure chung được khởi tạo |
| Điểm stop | Sau từng test method | Sau tất cả test trong lớp | Theo cơ chế teardown toàn JVM/suite hoặc resource reaper, tùy cách triển khai |
| Chi phí startup | Cao nhất khi nhiều test | Một lần mỗi lớp | Có thể thấp nhất khi nhiều lớp dùng chung |
| State giữa method | Mặc định được tách theo container | Được chia sẻ | Được chia sẻ giữa các lớp |
| Cô lập dữ liệu | Mạnh hơn nhưng không tự động giải quyết dịch vụ ngoài container | Phải làm rõ fixture và cleanup | Phải thiết kế isolation kỹ hơn |
| Spring context cache | Phức tạp khi datasource đổi theo từng method | Có nguy cơ context sống lâu hơn container | Thường dễ phối hợp với context cache nếu một container sống đủ lâu |
| CI song song | Tốn tài nguyên, cần quản lý số container | Các method cùng lớp có thể tranh chấp state | Nhiều lớp có thể tranh chấp state và connection |
| Hợp với | Kịch bản cần môi trường hoàn toàn mới, phá schema | Nhóm test dùng cùng hạ tầng, fixture riêng | Suite lớn, nhiều lớp dùng cùng DB/broker và có cơ chế isolation rõ |

**Không có lựa chọn tốt nhất cho mọi ca.** Chọn vòng đời sao cho phụ thuộc thật vẫn kiểm tra được rủi ro, trong khi trạng thái và chi phí chạy có thể kiểm soát.

## 3. Hình dung thời điểm start và stop

~~~mermaid
sequenceDiagram
    participant J as JUnit
    participant A as Test A
    participant B as Test B
    participant C as Container

    rect rgb(241, 246, 255)
        Note over J,C: Per-test
        J->>C: Start container A
        J->>A: Run test A
        J->>C: Stop container A
        J->>C: Start container B
        J->>B: Run test B
        J->>C: Stop container B
    end
~~~

~~~mermaid
sequenceDiagram
    participant J as JUnit
    participant A as Test A
    participant B as Test B
    participant C as Container

    rect rgb(242, 250, 242)
        Note over J,C: Per-class
        J->>C: Start once before class
        J->>A: Run test A
        J->>B: Run test B
        J->>C: Stop after class
    end
~~~

~~~mermaid
sequenceDiagram
    participant J as Test JVM
    participant X as Class X
    participant Y as Class Y
    participant C as Shared container

    rect rgb(255, 250, 240)
        Note over J,C: Per-run trong một JVM
        J->>C: Start once
        J->>X: Run tests in class X
        J->>Y: Run tests in class Y
        Note over C: Cùng DB/broker vẫn sống
        J->>C: Cleanup tại cuối vòng đời được quản lý
    end
~~~

Sơ đồ minh họa thứ tự logic trong một phiên chạy tuần tự. Nếu cho phép chạy nhiều lớp/method song song, chúng có thể cùng truy cập một container; lúc đó vấn đề cô lập trạng thái càng quan trọng.

## 4. Điều Testcontainers JUnit 5 thực sự quản lý

Với **Testcontainers JUnit Jupiter extension**, hai annotation thường dùng là:

- `@Testcontainers` trên lớp để kích hoạt extension.
- `@Container` trên field để extension quản lý việc start/stop.

Phân biệt field là **instance** hay **static**:

~~~java
@Testcontainers
class ExampleTest {

    @Container
    PostgreSQLContainer<?> methodDatabase =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final GenericContainer<?> classDependency =
            new GenericContainer<>("redis:7-alpine")
                    .withExposedPorts(6379);
}
~~~

- `methodDatabase` là **instance field**: extension quản lý theo từng test method.
- `classDependency` là **static field**: extension quản lý theo vòng đời lớp.

Bên cạnh đó, JUnit Jupiter mặc định tạo một instance test class mới cho từng test method. Khi tùy chỉnh `@TestInstance(PER_CLASS)`, object test có thể được dùng lại, nhưng chính sách quản lý container của Testcontainers extension vẫn phải được hiểu rõ; không nên suy luận “instance field đồng nghĩa tự động start một lần cho cả class”.

Một field **không gắn** `@Container` có thể được khởi động bằng `start()` thủ công. Khi ấy Testcontainers JUnit extension **không tự quản lý** vòng đời của field đó; người thiết kế chịu trách nhiệm cho thời điểm start, cleanup và việc tránh stop quá sớm.

## 5. Cách 1 — Container theo từng test method

### 5.1. Ví dụ JUnit 5 + PostgreSQL

Giả sử cần chứng minh ràng buộc unique trong PostgreSQL thật. Ta tạo một container mới cho mỗi test:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.sql.Statement;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class UniqueConstraintPerMethodTest {

    @Container
    PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void rejectsDuplicatedEmail() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
             Statement statement = connection.createStatement()) {

            statement.execute("""
                    CREATE TABLE accounts (
                        id INTEGER PRIMARY KEY,
                        email VARCHAR(120) UNIQUE
                    )
                    """);

            statement.executeUpdate("""
                    INSERT INTO accounts(id, email)
                    VALUES (1, 'same@example.test')
                    """);

            assertThatThrownBy(() -> statement.executeUpdate("""
                    INSERT INTO accounts(id, email)
                    VALUES (2, 'same@example.test')
                    """)).isInstanceOf(SQLException.class);
        }
    }
}
~~~

Giả định dự án đã có dependencies JUnit 5, AssertJ, Testcontainers PostgreSQL/JUnit Jupiter và PostgreSQL JDBC driver; máy chạy có Docker hoặc container runtime tương thích.

Ở đây:

1. JUnit tạo instance của lớp test.
2. Extension thấy instance field `@Container` và start PostgreSQL trước phương thức.
3. Test mở JDBC connection thật, tạo schema tối thiểu và kiểm tra unique constraint.
4. Phương thức kết thúc; extension dừng container.
5. Nếu lớp có thêm phương thức test khác, với JUnit `PER_METHOD` mặc định, phương thức đó có container mới.

Ví dụ tự tạo bảng nhằm minh họa lifecycle và tương tác PostgreSQL. Với ứng dụng thực, cần dùng schema/migration của sản phẩm khi đó là thứ cần được xác minh.

### 5.2. Khi nào chọn per-test?

Phù hợp khi:

- Bài test thay đổi schema hoặc cấu hình hệ thống ở mức khó hoàn tác.
- Cần một database/topic/cache tuyệt đối mới cho mỗi scenario.
- Số bài ít và chi phí khởi động trong ngân sách cho phép.
- Test có nguy cơ làm bẩn state của nhau mà không có chiến lược cleanup đáng tin.

Đổi lại, nhiều test sẽ khởi động nhiều instance. Nếu container khởi động lâu, bộ test sẽ chậm; với CI chạy song song, có thể vượt giới hạn bộ nhớ, CPU hoặc số kết nối Docker.

### 5.3. Cẩn thận khi ghép per-test với Spring Boot context

Trong `@SpringBootTest`, Spring TestContext khởi tạo và cache application context dựa trên cấu hình. Nếu từng method đổi PostgreSQL URL/port mà Spring vẫn dùng một `DataSource` từ context cũ, test có thể kết nối đến container đã dừng.

Phương thức `@DynamicPropertySource` thông thường là static và đăng ký property cho application context, không tự động tạo một context hoàn toàn mới cho mỗi test method. Vì vậy:

- Per-method container rất thuận tiện với JDBC/client test thuần, không cần context dài hạn.
- Nếu cần mỗi method có Spring context + database khác, phải thiết kế lifecycle context tương ứng. Việc đánh dấu context dirty có thể khiến Spring reload nhiều lần, làm chi phí tăng.
- Trong ứng dụng Spring Boot lớn, dùng **per-class hoặc per-run container với dữ liệu cô lập** thường dễ duy trì hơn per-method container.

Không áp dụng per-method một cách máy móc chỉ để tránh viết cleanup.

## 6. Cách 2 — Container theo từng lớp test

### 6.1. Ví dụ container static

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class SharedInOneClassPostgresTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void canExecuteFirstQuery() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
             Statement statement = connection.createStatement();
             ResultSet result = statement.executeQuery("SELECT 1")) {
            assertThat(result.next()).isTrue();
            assertThat(result.getInt(1)).isEqualTo(1);
        }
    }

    @Test
    void canExecuteSecondQueryOnSameContainer() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                    postgres.getJdbcUrl(),
                    postgres.getUsername(),
                    postgres.getPassword());
             Statement statement = connection.createStatement();
             ResultSet result = statement.executeQuery("SELECT 2")) {
            assertThat(result.next()).isTrue();
            assertThat(result.getInt(1)).isEqualTo(2);
        }
    }
}
~~~

Vòng đời:

- Trước khi chạy các method trong `SharedInOneClassPostgresTest`, extension start `postgres`.
- Hai test dùng cùng database server và cùng database mặc định.
- Sau khi kết thúc lớp, extension stop `postgres`.

**Lưu ý:** các kết nối JDBC riêng không làm dữ liệu mặc định trở nên độc lập. Nếu method thứ nhất insert một dòng, method thứ hai có thể nhìn thấy dòng đó nếu không có rollback/cleanup/cô lập thích hợp.

### 6.2. Ví dụ Spring Boot + Testcontainers cho một lớp

Một cấu hình phổ biến khi kiểm tra API → service → database:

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
class PlaceOrderWithClassScopedDatabaseTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOrderAndPersistsIt() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();

        mvc.perform(post("/api/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                            {
                              "clientOrderId": "%s",
                              "sku": "BOOK-001",
                              "quantity": 1
                            }
                            """.formatted(clientOrderId)))
                .andExpect(status().isCreated());

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE client_order_id = ?",
                Integer.class,
                clientOrderId);

        assertThat(count).isEqualTo(1);
    }
}
~~~

Đây là ví dụ ứng dụng giả định: `POST /api/orders`, bảng `orders` và migration tương ứng phải tồn tại; Spring Boot phải cấu hình các dependencies cần thiết. `MockMvc` bao phủ Spring MVC nhưng không dùng HTTP socket thật. Nếu rủi ro cần kiểm tra mạng HTTP, chuyển sang web environment random port và client thực.

### 6.3. Ưu điểm của per-class

- Một lần khởi động hạ tầng cho nhiều test method liên quan.
- Dễ thiết kế fixture dùng trong một nhóm chức năng.
- Có thể kết hợp Spring test context và datasource ổn định trong **phạm vi lớp**.
- Lỗi được định vị trong một class có ranh giới rõ, ví dụ `OrderPersistenceIntegrationTest` hoặc `PaymentConsumerIntegrationTest`.

Nhược điểm là state được chia sẻ. Nếu một method cleanup bằng cách truncate toàn bảng và test khác cùng lớp chạy song song, test có thể hỏng ngẫu nhiên. Cần chọn isolation/cấu hình parallel phù hợp.

## 7. Cạm bẫy lớn: Spring context cache sống lâu hơn container của lớp

Spring TestContext có thể giữ application context trong cache để tái sử dụng giữa nhiều lớp test khi cấu hình của chúng tương thích. Điều đó thường giúp test nhanh hơn, nhưng có thể xung đột với lifecycle container theo lớp.

Xét tình huống:

1. Lớp A dùng static `@Container` PostgreSQL, URL do `@DynamicPropertySource` cấp.
2. Spring khởi tạo `DataSource` trong context cho lớp A.
3. JUnit extension dừng PostgreSQL khi lớp A kết thúc.
4. Lớp B có cấu hình đủ tương thích để Spring reuse context chứa `DataSource` cũ.
5. Lớp B query DB và gặp connection refused hoặc port không còn hợp lệ.

~~~mermaid
sequenceDiagram
    participant A as Test class A
    participant TC as JUnit Testcontainers extension
    participant SC as Spring context cache
    participant DB as PostgreSQL container
    participant B as Test class B

    TC->>DB: Start for A
    A->>SC: Create/cache ApplicationContext
    SC->>DB: DataSource points to DB
    A-->>TC: All tests completed
    TC->>DB: Stop after class A
    B->>SC: Reuse compatible context
    B->>DB: Query using cached DataSource
    DB--xB: Connection refused: DB stopped
~~~

Đây là một **nguy cơ phụ thuộc cách cấu hình context cache và vòng đời test cụ thể**, không phải mọi bộ test dùng static `@Container` đều mắc lỗi. Nhưng khi gặp hiện tượng “chạy riêng lớp B thì xanh, chạy cả suite thì đỏ”, đây là nguyên nhân đáng kiểm tra.

### 7.1. Hướng xử lý

- **Phù hợp nhất khi chia sẻ context giữa nhiều lớp:** sử dụng container sống đủ lâu, ví dụ singleton per-JVM, hoặc container được Spring quản lý cùng vòng đời context.
- **Nếu thực sự cần per-class container:** bảo đảm context phù hợp được tạo mới hoặc được loại bỏ khi container dừng; có thể dùng `@DirtiesContext` có chủ đích, chấp nhận chi phí context reload.
- **Không áp dụng một static `@Container` trong base class cho nhiều subclass một cách vô thức:** Testcontainers extension có thể start/stop theo từng lớp, còn Spring cache lại mang vòng đời khác.
- **Không đặt URL/port cố định:** sử dụng `getJdbcUrl()` hoặc các mapped port do Testcontainers cung cấp.

Điểm cốt lõi là **lifecycle của dependency phải bao phủ lifecycle của client/context đang dùng dependency đó**.

## 8. Cách 3 — Một container dùng chung toàn bộ phiên JVM test

### 8.1. Mẫu singleton khởi động một lần

Khi nhiều test class cần cùng PostgreSQL và muốn Spring context cache hoạt động ổn định, có thể tạo một helper dùng chung trong JVM.

~~~java
package com.example.shop.testinfra;

import org.testcontainers.containers.PostgreSQLContainer;

public final class SuitePostgres {

    public static final PostgreSQLContainer<?> INSTANCE =
            new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        INSTANCE.start();
    }

    private SuitePostgres() {
    }
}
~~~

Điểm khác biệt so với ví dụ per-class:

- Không gắn `@Container` vào singleton này.
- Không dùng `@Testcontainers` để extension stop singleton sau một lớp.
- `static` initializer chạy khi class được khởi tạo trong class loader; các test class tham chiếu cùng field trong JVM sẽ dùng cùng container.
- Container không được JUnit extension stop sau mỗi lớp. Phải có chính sách teardown đúng ở cấp suite/process; mặc định Testcontainers thường có cơ chế resource reaper dọn tài nguyên khi JVM kết thúc nếu được bật/cấu hình hoạt động.

**Không** gọi `INSTANCE.stop()` trong `@AfterAll` của một lớp nếu các lớp khác vẫn cần container. Khi đó singleton vẫn tồn tại nhưng container đã dừng.

### 8.2. Chia sẻ connection properties với Spring

~~~java
package com.example.shop.testinfra;

import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

public abstract class PostgresSuiteBase {

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        var container = SuitePostgres.INSTANCE;

        registry.add("spring.datasource.url", container::getJdbcUrl);
        registry.add("spring.datasource.username", container::getUsername);
        registry.add("spring.datasource.password", container::getPassword);
    }
}
~~~

Các lớp test kế thừa base:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class PlaceOrderIntegrationTest extends PostgresSuiteBase {

    @Test
    void persistsOrderAndOutbox() {
        // Fixture riêng, gọi API/service và assert dữ liệu theo test ID.
    }
}

@SpringBootTest
class FindOrderIntegrationTest extends PostgresSuiteBase {

    @Test
    void readsPersistedOrder() {
        // Fixture riêng; không dựa trên dữ liệu test lớp trên.
    }
}
~~~

Chú ý một số điểm:

- `@DynamicPropertySource` static ở base có thể được Spring TestContext áp dụng cho lớp kế thừa.
- Khi `SuitePostgres.INSTANCE` được đọc, JVM đảm bảo class initialization trước khi sử dụng; container được start ở static initializer.
- Các lớp vẫn cần Spring configuration, datasource/JPA/JDBC dependencies và những bean ứng dụng thích hợp.
- Hai lớp có thể tạo **hai application context khác nhau** nếu các annotation/config khác nhau. Container vẫn dùng chung trong một JVM.
- Khi cùng một Spring context được cache và reuse, container per-JVM vẫn sống, tránh tình huống URL trỏ về instance đã stop sau class trước.
- Những trường hợp khác nhau về active profile, schema hoặc property có thể cần context riêng; singleton container không có nghĩa mọi test đều phải chia sẻ bean/config.

Mẫu này phù hợp với suite có nhiều lớp cùng xác minh API → service → PostgreSQL hoặc repository → database thật.

### 8.3. “Một phiên” không có nghĩa là một container cho mọi nơi

Trong Gradle, thử hình dung:

~~~text
Gradle build
├── test task → Test JVM #1
│   └── SuitePostgres.INSTANCE (container A)
├── integrationTest task → Test JVM #2
│   └── SuitePostgres.INSTANCE (container B)
└── integrationTest fork #2 → Test JVM #3
    └── SuitePostgres.INSTANCE (container C)
~~~

Các trường hợp sau không tự chia sẻ cùng singleton:

- Chạy hai lệnh `./gradlew test` và `./gradlew integrationTest` ở hai process khác nhau.
- Thiết lập `maxParallelForks > 1` khiến Gradle dùng nhiều worker JVM.
- Thiết lập `forkEvery` khiến Gradle tạo JVM mới sau một số class.
- Hai CI job ở hai runner/máy khác nhau.
- Tạo nhiều class loader độc lập mà mỗi class loader nạp singleton riêng.

Nếu cố ép chia sẻ một container giữa nhiều process, cần một cơ chế điều phối tài nguyên/endpoint/cleanup khác và các rủi ro state cùng quyền truy cập mạng sẽ tăng. Singleton static không giải quyết bài toán đó.

## 9. Per-run singleton khác Testcontainers reusable containers

Hai khái niệm dễ bị nhầm:

### 9.1. Singleton per-JVM

- Một container được start một lần trong JVM test.
- Nhiều lớp trong JVM dùng chung.
- Khi JVM kết thúc, tài nguyên thường được Testcontainers resource reaper dọn nếu cơ chế này được bật và hoạt động.
- Những lần chạy JVM khác **không có cam kết** reuse container cũ.

### 9.2. Reusable containers giữa nhiều phiên chạy

Testcontainers có tùy chọn reuse container phục vụ vòng phát triển local. Một cấu hình có thể có dạng:

~~~java
PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
                .withReuse(true);
postgres.start();
~~~

Tính năng reuse cần cấu hình cho phép reuse ở môi trường Testcontainers. Đây là cơ chế đặc biệt và có những giới hạn/lưu ý vận hành; không nên xem nó là mặc định thay thế cho lifecycle test có thể lặp lại trong CI.

**Lựa chọn thực tế cho CI:** ưu tiên container được quản lý bởi test run, dữ liệu/phiên bản image có thể kiểm soát, và cleanup đáng tin cậy. Reuse container xuyên lần chạy có thể giữ dữ liệu cũ, làm hỏng kỳ vọng sạch hoặc che lỗi migration.

Không nên trộn một singleton per-JVM với `withReuse(true)` rồi kết luận “JUnit sẽ dọn container khi test xong”. Cơ chế reuse thay đổi kỳ vọng cleanup; cần quản lý chủ động theo chính sách sử dụng.

## 10. Spring Boot ServiceConnection và vòng đời do Spring quản lý

Với các phiên bản Spring Boot có hỗ trợ Testcontainers service connections (ví dụ Spring Boot 3.1+), có thể để container là bean trong test configuration:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgresContainer() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Trong lớp test:

~~~java
@SpringBootTest
@Import(PostgresTestConfig.class)
class OrderPersistenceIntegrationTest {
    // Test dựa vào Spring-managed connection details.
}
~~~

Với cách này, Spring Boot test integration có thể quản lý container bean cùng vòng đời application context và cung cấp connection details cho auto-configuration tương thích.

**Cần phân biệt:** vòng đời container gắn với **Spring context** khác với vòng đời JUnit class. Nếu context được cache để dùng tiếp, container của context vẫn có thể tiếp tục sống cho các test class phù hợp. Khi context bị đóng hoặc được đánh dấu dirty, tài nguyên của context sẽ bị giải phóng theo cơ chế liên quan.

Đây là một lựa chọn đáng cân nhắc khi dự án đang dùng Spring Boot hỗ trợ `@ServiceConnection`. Nếu không có tính năng đó, `@DynamicPropertySource` + singleton per-JVM cũng là cách hợp lệ.

Không nên cùng lúc để JUnit extension và Spring cùng tranh quyền quản lý start/stop một instance container, trừ khi đã hiểu chính xác tương tác của hai cơ chế.

## 11. Cô lập dữ liệu khi container được chia sẻ

Container khởi động lại không phải cơ chế cô lập dữ liệu duy nhất, và chia sẻ container không có nghĩa test phải phụ thuộc nhau. Cần tách **vòng đời process** khỏi **vòng đời state nghiệp vụ**.

### 11.1. Dùng fixture riêng và khóa duy nhất

Ví dụ khi nhiều lớp cùng truy cập bảng `orders`:

~~~java
String clientOrderId = UUID.randomUUID().toString();
String eventId = UUID.randomUUID().toString();
~~~

Sau khi gọi API, query theo ID riêng:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE client_order_id = ?;
~~~

Tránh:

~~~sql
SELECT COUNT(*) FROM orders;
~~~

Query tổng có thể đọc dữ liệu test khác, khiến ca thất bại hoặc pass sai khi có nhiều bài song song.

### 11.2. Cleanup theo scope sở hữu

| Loại trạng thái | Cách cô lập thường phù hợp | Điều cần tránh |
| --- | --- | --- |
| PostgreSQL hàng nghiệp vụ | ID riêng, cleanup theo ID, schema riêng khi cần | `TRUNCATE` bảng chung khi test khác đang chạy |
| PostgreSQL schema/migration | Container riêng hoặc schema namespace có vòng đời rõ | Một test đổi schema đang được test khác dùng |
| Kafka event | Key/eventId/correlation riêng | Xác nhận message bất kỳ trên topic chung |
| Kafka consumer group | Group riêng nếu test kiểm soát offset/assignment | Dùng chung group khiến test đọc/đẩy offset của nhau |
| Redis cache | Prefix riêng + TTL + cleanup theo prefix | `FLUSHALL` trên Redis dùng chung |
| WireMock | Stub/port riêng hoặc reset tuần tự có kiểm soát | `resetAll` trong một test làm mất mapping test khác |
| Object storage | Bucket/prefix riêng; cleanup theo test ID | Xóa toàn bucket dùng chung |

Có thể dùng container per-class nhưng mỗi test dùng unique key và cleanup riêng. Với per-run, cần bảo vệ cả **khả năng chạy song song giữa các lớp**.

### 11.3. Tranh chấp khi chạy song song

Khi nhiều test class dùng cùng PostgreSQL singleton:

- Không dùng cùng một fixture ID có thể ghi đè.
- Không giả định test class A chạy trước B.
- Không cleanup toàn bảng sau mỗi test nếu các test chạy đồng thời.
- Nếu một test chủ động thay đổi database schema, cấp container riêng hoặc serialize nhóm đó.
- Nếu test kiểm tra concurrency/locking, dùng transaction và connection riêng, đồng bộ bằng cơ chế xác định, không dùng sleep tùy ý.
- Với Kafka, cần phân biệt broker đã ready và consumer đã subscribe/được gán partition.

JUnit Jupiter cùng Testcontainers extension không nên được xem là đảm bảo tự động tính an toàn của mọi container khi bật parallel execution. Dù container đã sống đủ lâu, **state và test setup vẫn có thể tranh chấp**.

## 12. Transaction rollback không luôn thay thế cleanup

Một cách phổ biến là đặt `@Transactional` trên integration test và để Spring test transaction rollback cuối phương thức. Điều đó có tác dụng trong những trường hợp cụ thể nhưng không nên áp dụng như một luật chung.

### 12.1. Khi rollback test hữu ích

Với test repository chạy trong transaction do Spring TestContext quản lý, các thao tác cùng transaction có thể được rollback sau bài test. Điều này giúp giữ database sạch mà không cần thao tác xóa thủ công.

### 12.2. Khi rollback test không đủ

- Nếu test gọi HTTP server thật chạy ở thread khác, transaction test không tự bao quanh transaction phía server.
- Nếu Kafka consumer ghi DB trong background thread, transaction test không rollback giúp xử lý consumer.
- Nếu test dùng `MockMvc` trong cùng thread, lời gọi service có thể tham gia transaction test nên assertion đọc được dữ liệu **chưa commit**.
- Nếu mục tiêu là xác minh outbox và order cùng commit, dùng rollback của test có thể làm sai ý nghĩa bằng chứng.
- Nếu connection/transaction bị chia sẻ sai trong test concurrency, rollback test không chứng minh được isolation thật.

Phải xác định **transaction nào chứa hành vi đang kiểm tra**, sau đó đọc state bằng đường quan sát thích hợp. Khi dùng container shared, có thể cleanup theo ID ở cuối test hoặc sử dụng schema/database tách biệt.

### 12.3. Ví dụ fixture và cleanup có chủ đích

Một test consumer có thể chuẩn bị một order trạng thái `PENDING` rồi publish event:

~~~text
Given:
  Order ID = X, trạng thái PENDING, đã commit ở DB
  Event ID = E chưa từng xử lý
When:
  Gửi PaymentCaptured(eventId=E, orderId=X) vào Kafka thật
Then:
  Chờ order X thành PAID trong giới hạn thời gian
  Kiểm tra chỉ một tác động thanh toán tương ứng E
Finally:
  Dọn đúng các dòng/record do test này sở hữu
~~~

Dù dùng per-class hay per-run Kafka/PostgreSQL, bài test phải **tự sở hữu fixture** và kiểm tra business state thay vì số record bất kỳ trong database.

## 13. Chiến lược vòng đời cho nhiều phụ thuộc

Giả sử tính năng cần:

- PostgreSQL để kiểm tra transaction và outbox.
- Kafka để kiểm tra publish/consume.
- Redis để kiểm tra cache.
- WireMock để mô phỏng HTTP shipping provider.

Không bắt mỗi test phải khởi động tất cả các phụ thuộc.

~~~mermaid
flowchart TD
    O[Integration suite] --> P[API → PostgreSQL tests]
    O --> K[Kafka → Consumer → DB tests]
    O --> R[Redis cache tests]
    O --> H[Shipping HTTP client tests]
    P --> DB[(Shared Postgres)]
    K --> DB
    K --> BK[(Kafka)]
    R --> RC[(Redis)]
    H --> WM[WireMock]
~~~

Vòng đời có thể khác nhau theo dependency:

| Nhóm test | Scope gợi ý | Lý do |
| --- | --- | --- |
| Một test làm thay đổi schema độc lập | Per-test hoặc per-class | Đảm bảo môi trường riêng |
| Nhiều test repository cùng lớp | Per-class | Giảm startup, cleanup theo method |
| Nhiều lớp kiểm tra API + persistence | Per-run PostgreSQL | Phối hợp Spring context cache, giảm chi phí |
| Nhiều lớp consumer/event dùng chung broker | Per-run Kafka với group/topic isolation | Giảm startup broker, vẫn phân biệt sự kiện |
| HTTP stub có mapping thay đổi mạnh theo scenario | Per-test/per-class server | Dễ cô lập mappings và request journal |
| Redis cache tests độc lập | Per-class/per-run Redis với prefix riêng | Giữ dữ liệu phân biệt, tránh `FLUSHALL` |

Các lựa chọn này là **điểm xuất phát**, không phải quy tắc bắt buộc. Ví dụ Kafka per-run có thể nguy hiểm nếu các test dùng cùng consumer group và offset. Khi chưa cô lập được, per-class hoặc chạy tuần tự có thể đúng hơn.

### 13.1. Đảm bảo dependency đã ready

“Container được start” chưa nhất thiết có nghĩa schema/topic/stub mapping đã sẵn sàng. Với Testcontainers có thể dùng wait strategy như wait port, HTTP health hoặc container-specific startup logic. Sau đó cần đảm bảo migration, Kafka topic và fixture theo mục tiêu test đã được chuẩn bị.

Đừng dùng `Thread.sleep(5000)` để đoán container sẽ ready. Với xử lý bất đồng bộ, dùng polling có timeout để chờ điều kiện nghiệp vụ.

## 14. Chi phí chạy: startup, context và cleanup

Thời gian thực thi một suite có thể ước lượng theo mô hình:

\[
T_{\text{suite}} \approx T_{\text{startup}} + T_{\text{context}} + T_{\text{scenarios}} + T_{\text{cleanup}}
\]

Nếu dùng per-test container cho \(N\) bài, chi phí startup có thể bị lặp gần \(N\) lần. Với per-class, chi phí lặp khoảng số lớp có container. Với per-run, startup có thể chỉ một lần **mỗi JVM** cho mỗi dependency set.

Đây chỉ là mô hình trực quan: chi phí thực tế còn phụ thuộc Docker cache, tài nguyên CI, số JVM fork, network, migrations, context cache và khả năng chạy song song. Hãy đo thay vì giả định.

### 14.1. Một ví dụ ước tính

Giả sử một container PostgreSQL cần trung bình 4 giây để sẵn sàng trên CI, các test assertion nhỏ chạy tổng cộng 12 giây, chưa tính context và cleanup:

| Quy mô | Số lần startup PostgreSQL | Startup lý thuyết |
| --- | ---: | ---: |
| 60 test per-test | 60 | 240 giây |
| 10 lớp per-class | 10 | 40 giây |
| Một per-run JVM | 1 | 4 giây |

Số liệu **giả định để minh họa**, không phải benchmark của Testcontainers. Tối ưu vòng đời có thể có lợi lớn, nhưng nếu per-run gây flakiness do shared state thì lợi ích thời gian không đủ bù mất độ tin cậy.

### 14.2. Đo những gì?

- Số lần thực sự start từng loại container trong CI.
- Thời gian container startup và readiness.
- Số lần Spring application context được tạo lại.
- Thời gian fixture setup và cleanup.
- Tổng runtime và P95 của suite trong CI.
- Tỷ lệ flaky failures, retry và lỗi do shared state.

Kết quả tốt là **nhanh hơn mà các scenario vẫn độc lập, quan sát đúng và thất bại có thể giải thích**.

## 15. Gradle, JVM fork và CI

### 15.1. JVM fork ảnh hưởng định nghĩa per-run

Với Gradle Java test task, cấu hình như:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 1
}
~~~

giúp test task chạy với tối đa một worker JVM cùng lúc, nhưng các cấu hình khác hoặc tác vụ riêng có thể tạo thêm JVM. Nó không phải cam kết chia sẻ Java static giữa hai lệnh build độc lập.

Nếu tăng:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 4
}
~~~

Gradle có thể phân test vào nhiều worker JVM; singleton static được tạo theo từng JVM. Hệ quả:

- Có thể có nhiều PostgreSQL container được start.
- Mỗi JVM có Spring context cache riêng.
- Resource usage có thể tăng nhiều lần.
- Nếu các worker cùng tác động đến một hệ thống ngoài container được chia sẻ, phải thiết kế isolation.

Không đổi `maxParallelForks` chỉ để “chạy nhanh hơn” mà không quan sát tài nguyên và độ ổn định của suite.

### 15.2. Hai test task thường không chia sẻ singleton

Một dự án có:

~~~bash
./gradlew test
./gradlew integrationTest
~~~

Mỗi task có thể sử dụng test worker JVM riêng; một static field trong task `test` không phải cùng object với static field của task `integrationTest`. Vì thế, báo cáo “container per-run chỉ start một lần” cần nói rõ **run nào, task nào, fork nào**.

### 15.3. Dọn tài nguyên trong CI

- Dùng Testcontainers resource management phù hợp với môi trường CI.
- Không bật reuse xuyên lần chạy một cách tùy tiện trên CI runner dùng chung.
- Giữ logs container khi test fail để biết lỗi startup hay nghiệp vụ.
- Đặt timeout hợp lý cho Docker readiness, Spring context và async assertions.
- Nếu CI cấm resource reaper hoặc Docker API hạn chế, cần cấu hình cleanup phù hợp; không giả định container luôn biến mất ngay sau từng lớp.
- Không hardcode mapped port; dùng API của Testcontainers để lấy địa chỉ thực.

## 16. Lỗi phổ biến theo từng loại vòng đời

| Triệu chứng | Scope hay gặp | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- | --- |
| Test riêng lẻ xanh, chạy cả suite lỗi connection refused | Per-class + Spring cache | Context giữ DataSource tới container đã stop | Kiểm tra context reuse, chuyển per-run hoặc đồng bộ lifecycle |
| Suite quá chậm dù mỗi test ngắn | Per-test | Docker/container/context startup lặp | Đo startup, gom per-class, cân nhắc per-run |
| Test B pass nhờ data của A | Per-class/per-run | Shared fixture/state | Unique ID, cleanup scoped, assert theo ID |
| Test chạy song song mất bảng | Per-run | Một test chạy migration/drop/truncate ảnh hưởng test khác | Tách schema/container hoặc serialize test |
| Kafka consumer test flaky | Per-class/per-run broker | Consumer chưa assigned, offset/group dùng chung | Readiness, group isolation, poll business state |
| Port conflict khi chạy nhiều JVM | Bất kỳ scope | Hardcode host port | Dùng mapped ports do Testcontainers cấp |
| Container được start nhiều lần ngoài dự kiến | Per-run nhiều fork | Singleton là static trong từng JVM | Kiểm tra `maxParallelForks`, task, class loader |
| Docker image/state tồn tại giữa nhiều build | Reuse | Reusable container hoặc runner không được dọn | Kiểm tra reuse config, teardown/cleanup |
| Cleanup cuối test làm bài khác fail | Per-run/per-class | Truncate/reset toàn cục khi parallel | Cleanup theo test ID hoặc cô lập environment |
| Test đọc dữ liệu chưa commit rồi kết luận persistence đúng | Bất kỳ | Test-managed transaction cùng thread | Quan sát sau commit bằng đường độc lập |

### 16.1. Chẩn đoán context cache mismatch

Khi nghi ngờ stale datasource:

1. Ghi nhận JDBC URL/mapped port khi container start.
2. Kiểm tra điểm extension stop container theo test/class.
3. Kiểm tra Spring TestContext cache có tái sử dụng context không.
4. Xác minh DataSource đang trỏ đến địa chỉ nào ở thời điểm fail.
5. Chọn container và context lifecycle tương thích, thay vì tăng sleep.

Không nên cố chữa lỗi “container đã stop” bằng sleep. Vấn đề là **vòng đời** chứ không phải thời gian chờ.

## 17. Quy trình chọn vòng đời cho một nhóm test mới

Sử dụng các bước:

1. **Viết mục tiêu:** ví dụ “Order và outbox phải được lưu trong cùng transaction”.
2. **Chọn dependency thật:** PostgreSQL đủ để kiểm tra atomic persistence; chưa cần Kafka.
3. **Liệt kê test classes/methods:** có bao nhiêu bài dùng cùng PostgreSQL?
4. **Xác định mức thay đổi state:** insert dữ liệu đơn hàng hay phá schema/role/config?
5. **Đánh giá Spring context:** nhiều lớp có chia sẻ context không? Có static container dừng sớm không?
6. **Chọn scope:** per-test nếu cần môi trường hoàn toàn mới, per-class cho nhóm nhỏ, per-run nếu nhiều lớp dùng chung và có isolation.
7. **Thiết kế fixture/cleanup:** ID duy nhất, transaction boundary rõ, không phụ thuộc thứ tự.
8. **Xác định parallelism:** class/method/task/JVM nào có thể chạy đồng thời?
9. **Thêm readiness:** connection thật, migration/topic/stub chuẩn bị trước scenario.
10. **Đo trên CI:** startup, context load, runtime và flakiness; điều chỉnh khi có bằng chứng.

### 17.1. Ví dụ quyết định cho hệ thống đặt hàng

| Kịch bản | Scope ban đầu | Lý do |
| --- | --- | --- |
| Test migration thay đổi schema phức tạp | Per-class hoặc per-test DB | Ngăn migration/test khác tác động chéo |
| 12 test API → service → PostgreSQL trong 3 lớp | Per-run PostgreSQL | Giảm startup, phù hợp context cache, fixture theo ID |
| 4 test consumer Kafka độc lập | Per-class Kafka + DB hoặc per-run với isolation rõ | Cân bằng startup và offset/state |
| 1 test Redis TTL có clock/time behavior | Per-class Redis | Ít test, key riêng |
| Nhiều HTTP client tests với WireMock mapping khác nhau | Per-test/per-class stub | Dễ reset mapping đúng phạm vi |
| E2E xuyên nhiều service có dữ liệu phá hủy | Environment riêng | Mức cô lập cao hơn, không ghép vô shared JVM singleton |

Bắt đầu từ mức đơn giản nhất đáp ứng mục tiêu; chỉ tăng phạm vi chia sẻ khi hiểu rõ state và lifecycle của consumer/context.

## 18. Bài tập thực hành

### Bài tập 1 — Nhận diện scope

Xét hai khai báo:

~~~java
@Testcontainers
class A {
    @Container
    PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}

@Testcontainers
class B {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

**Câu hỏi:** class A và B khác nhau thế nào về số lần container được start khi mỗi class có 8 test method?

**Gợi ý:** với JUnit Jupiter `PER_METHOD` mặc định, A dùng container instance và extension quản lý theo từng method, nên có thể start 8 lần. B dùng static field, start một lần trước toàn bộ method và stop sau class. Các lớp độc lập không tự chia sẻ cùng instance container.

### Bài tập 2 — Spring context bị tái sử dụng sai

Class X dùng static `@Container` và `@DynamicPropertySource`; Spring context được cache. Sau X, Testcontainers dừng DB. Class Y dùng lại context có DataSource trỏ vào DB cũ.

**Câu hỏi:** tại sao Y có thể bị connection refused, và hai phương án thiết kế nào giải quyết được?

**Gợi ý:** container ngắn tuổi hơn context. Dùng singleton per-JVM sống đủ lâu để context reuse, hoặc quản lý container như Spring bean trong cùng vòng đời context. Nếu vẫn dùng per-class, đảm bảo context cũ bị loại bỏ đúng lúc.

### Bài tập 3 — Tối ưu thời gian nhưng giữ tính đúng

Suite có 20 lớp, mỗi lớp 5 test kiểm tra persistence và cần PostgreSQL; mỗi lần startup DB mất vài giây. Nhóm đề xuất một singleton per-JVM, nhưng các test đang dọn bằng `TRUNCATE orders` ở `@AfterEach`.

**Câu hỏi:** trước khi chuyển per-run, phải sửa gì?

**Gợi ý:** chuyển sang fixture theo ID và cleanup theo quyền sở hữu, hoặc tách schema/database; tránh truncate chung khi lớp chạy song song. Xác định transaction commit và tình huống async. Sau đó đo lại runtime/flakiness trên CI.

### Bài tập 4 — Singleton nhưng CI vẫn start nhiều container

Nhóm dùng `SuitePostgres.INSTANCE`, nhưng khi chạy với `maxParallelForks = 4` thấy bốn PostgreSQL container.

**Câu hỏi:** đây có nhất thiết là bug Testcontainers không?

**Gợi ý:** không. Java static thuộc một JVM/class loader; nhiều test worker JVM có thể tạo nhiều singleton. Kiểm tra fork/task trước khi thay code, rồi cân nhắc giới hạn parallelism, tài nguyên CI hoặc chiến lược khác.

### Bài tập 5 — Phân biệt state và lifecycle

Hai lớp consumer test cùng dùng Kafka broker per-run. Lớp đầu kiểm tra `PaymentCaptured`, lớp sau kiểm tra `PaymentCancelled`. Cả hai cùng dùng topic và consumer group tên `integration-test`.

**Câu hỏi:** vì sao test vẫn có thể flaky dù broker không bao giờ restart?

**Gợi ý:** message và consumer offsets/group assignment là state dùng chung. Dùng event ID/correlation, consumer group hoặc topic riêng khi cần, kiểm soát fixture và thời điểm consumer ready. Container sống ổn định chỉ giải quyết vòng đời process.

## 19. Checklist trước khi chốt một vòng đời container

- [ ] Biết container do ai quản lý: JUnit extension, Spring context hay mã tự start.
- [ ] Biết scope: test method, class, JVM/class loader hay container reusable xuyên phiên.
- [ ] Không nhầm field static `@Container` với singleton không được extension quản lý.
- [ ] Container sống đủ lâu cho các client/DataSource/application context sử dụng nó.
- [ ] Với Spring context cache, không reuse connection settings tới container đã stop.
- [ ] Test chỉ start những dependency thật sự liên quan đến ranh giới kiểm tra.
- [ ] Fixture có ID riêng, không phụ thuộc vào kết quả của bài test khác.
- [ ] Cleanup không xóa state của test chạy song song.
- [ ] Transaction rollback của test không bị dùng sai để chứng minh dữ liệu đã commit.
- [ ] Kafka group/topic/offset, Redis key và WireMock mapping được cô lập khi dùng chung.
- [ ] Startup và readiness có timeout hữu hạn; các thông số host/port được lấy động.
- [ ] JVM fork, test task và CI job được tính vào số lần container được start.
- [ ] Đã phân biệt per-run singleton và experimental reusable containers.
- [ ] Đo được startup time, context reload, runtime và flakiness trên CI.
- [ ] Khi test fail, có log đủ để phân biệt lỗi Docker, Spring context, readiness và nghiệp vụ.

## 20. Kết luận

**Vòng đời container là quyết định cân bằng giữa thời gian khởi động, độ cô lập dữ liệu và tính tương thích với client/context đang sử dụng container.**

- **Per-test:** cô lập process/state tốt, nhưng chi phí startup cao; thích hợp kịch bản cần hạ tầng mới.
- **Per-class:** khởi động một lần cho nhóm test, phải cleanup state giữa các method và chú ý context cache.
- **Per-run trong JVM:** giảm startup cho suite lớn và thường phối hợp tốt với Spring context cache, nhưng đòi hỏi chiến lược fixture, transaction, namespace và parallelism rõ ràng.

Với JUnit, Spring TestContext và Testcontainers, hãy chọn scope theo **ranh giới tích hợp cần bảo vệ**, không theo thói quen dùng annotation. Khi container sống đủ lâu, dữ liệu được cô lập và readiness rõ ràng, bộ integration test mới vừa có tốc độ hợp lý vừa đáng tin cậy trong CI.
