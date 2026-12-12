# Service connection với container khi phiên bản Spring Boot hỗ trợ

> **Chương:** Spring Boot và test slice  
> **Phạm vi module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Nội dung minh họa bằng JUnit Jupiter, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **service connection** trong Spring Boot và lý do nó giúp kết nối bean ứng dụng với container dùng trong integration test.
2. Xác định điều kiện phiên bản: Spring Boot **3.1 giới thiệu** `@ServiceConnection` cùng module `spring-boot-testcontainers`; không dùng annotation này như thể nó có sẵn ở mọi phiên bản Spring Boot.
3. Khai báo PostgreSQL Testcontainers dưới dạng bean `@TestConfiguration` có `@ServiceConnection`, để datasource của Spring nhận URL, port và credentials do container cấp.
4. Phân biệt phạm vi kiểm thử của `@DataJpaTest`, `@JdbcTest` và `@SpringBootTest`, tránh test slice thay database thật hoặc bỏ qua các bean nghiệp vụ cần kiểm tra.
5. So sánh `@ServiceConnection` với `@DynamicPropertySource`, xử lý container tùy biến không được nhận diện tự động, và kiểm soát lifecycle khi Spring TestContext cache context.
6. Viết smoke test kết nối PostgreSQL thật và tổ chức fixture, transaction, cleanup, CI theo ranh giới cần kiểm chứng.

## 2. Vấn đề: container chạy nhưng Spring kết nối vào đâu?

Một integration test có thể khởi động PostgreSQL bằng Testcontainers:

~~~java
PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
postgres.start();
~~~

Nhưng **container đang chạy không tự đồng nghĩa datasource của ứng dụng đã dùng nó**. Spring cần cấu hình kết nối JDBC thích hợp:

- Host và mapped port thực tế của container.
- Tên database, username và password.
- Loại driver và các thuộc tính datasource cần thiết.
- Trong một số hệ thống, cấu hình R2DBC hoặc client khác thay cho JDBC.

Docker có thể ánh xạ cổng `5432` trong container sang một cổng host bất kỳ, ví dụ `32783`. Nếu test cố định `spring.datasource.url=jdbc:postgresql://localhost:5432/app`, ứng dụng có thể kết nối sai database, hoặc thất bại dù container vẫn khỏe.

~~~mermaid
flowchart TD
    J[JUnit + Spring TestContext] --> T[Testcontainers PostgreSQL]
    T --> D[(PostgreSQL thật trong Docker)]
    T --> CD[Service connection / ConnectionDetails]
    CD --> DS[Spring DataSource]
    DS --> R[Repository / Service]
    R --> D
    X["application.yml với port cố định"] -. "Có thể sai endpoint" .-> DS
~~~

`@ServiceConnection` giúp Spring Boot cung cấp **connection details** từ container cho các auto-configuration phù hợp, để ứng dụng dùng endpoint động do Testcontainers tạo. Nó không thay thế việc quyết định test đang kiểm tra tầng nào, và cũng không tự bảo đảm transaction hay dữ liệu fixture được cô lập.

## 3. Service connection thực chất là gì?

Trong Spring Boot có hỗ trợ Testcontainers integration, một container được đánh dấu `@ServiceConnection` được xem là nguồn mô tả kết nối đến một dịch vụ. Spring Boot dùng các **ContainerConnectionDetailsFactory** thích hợp để tạo bean thuộc nhóm **ConnectionDetails**; auto-configuration tiêu thụ chúng thay vì phải tìm host/port/credentials trong cấu hình tĩnh.

Đối với PostgreSQL dùng JDBC, đầu ra cần thiết là kết nối datasource. Với một số dịch vụ khác, Spring Boot có factory phù hợp cho Redis, Kafka, MongoDB, v.v., tùy phiên bản Boot và các thư viện hiện diện.

~~~mermaid
sequenceDiagram
    participant T as TestContext
    participant C as PostgreSQLContainer bean
    participant F as ConnectionDetails factory
    participant D as DataSource auto-config
    participant R as Repository
    T->>C: Tạo và khởi động container
    T->>F: Phát hiện @ServiceConnection
    F->>C: Lấy URL / credentials / mapped port
    F-->>D: JDBC ConnectionDetails
    D->>R: Cấp DataSource kết nối DB thật
    R->>C: Thực thi SQL qua JDBC
~~~

**Phân biệt:**

| Thành phần | Vai trò | Không tự làm |
|---|---|---|
| Testcontainers | Tạo/quản lý dependency chạy trong container | Không tự chọn datasource trong mọi ứng dụng |
| `@ServiceConnection` | Đánh dấu container để tạo connection details | Không tự sửa schema, seed fixture hay assert |
| `ConnectionDetails` | Cung cấp endpoint/credential cho auto-config tương ứng | Không tạo logic retry/idempotency |
| Spring datasource auto-config | Xây dựng `DataSource` từ connection details | Không tự kiểm tra yêu cầu nghiệp vụ |
| Spring TestContext | Khởi tạo và cache application context khi cấu hình tương đương | Không tự làm sạch mọi dữ liệu giữa các method |
| JUnit assertion | Quan sát và kết luận đúng/sai | Không tự chứng minh database thật nếu chỉ kiểm tra mock |

Với những connection details được nhận diện, cấu hình động từ service connection có ưu tiên phù hợp so với các thuộc tính kết nối thông thường. Tuy vậy không nên mặc định **mọi bean client tùy biến** sẽ tự đọc ConnectionDetails: nếu ứng dụng tự xây client từ chuỗi cấu hình riêng, bạn vẫn phải nối cấu hình đó với endpoint test theo đúng API hiện có.

## 4. Điều kiện phiên bản và dependency

### 4.1. Kiểm tra phiên bản trước khi chọn cách làm

| Môi trường dự án | Lựa chọn thực tế | Lưu ý |
|---|---|---|
| Spring Boot **3.1+**, có integration tương ứng | `@ServiceConnection` và `spring-boot-testcontainers` | Cách dùng, factory được hỗ trợ và cơ chế test database replacement có thể khác giữa các bản Boot |
| Spring Boot **3.0 hoặc 2.x** | `@DynamicPropertySource` hoặc cấu hình thủ công được hỗ trợ bởi phiên bản đó | Không import `@ServiceConnection` vì annotation chưa có |
| Spring Framework TestContext không dùng Spring Boot auto-config | `@DynamicPropertySource` và wiring client theo cấu hình thật | Không có cơ chế service connection của Spring Boot một cách mặc định |
| Container/image không được factory nhận diện | `@ServiceConnection(name = ...)` khi factory hỗ trợ, hoặc `@DynamicPropertySource` | Không mặc định mọi Docker image đều có factory |

**Giới hạn tương thích:** Spring Boot 3.1 là mốc xuất hiện của `@ServiceConnection`, nhưng không có nghĩa mọi tính năng mở rộng của các bản mới đều có trong 3.1. Spring Boot 4.x, các phiên bản Testcontainers và package/module có thể có thay đổi tương thích; khi áp dụng thực tế phải theo BOM và tài liệu của **phiên bản dự án đang dùng**, không sao chép nhiều phiên bản phụ thuộc khác nhau vào cùng classpath.

### 4.2. Ví dụ dependency với Gradle (Groovy DSL)

Giả định dự án Spring Boot quản lý versions thông qua BOM/dependency management phù hợp:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-jpa'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:postgresql'

    // Chỉ cần module này nếu dùng @Testcontainers và @Container
    // từ JUnit Jupiter extension.
    testImplementation 'org.testcontainers:junit-jupiter'

    // Nếu PostgreSQL JDBC driver chưa có trên runtime/test classpath.
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Các dependency trên **không phải file cấu hình bắt buộc của mọi dự án**. Ví dụ repository thuần JDBC có thể dùng `spring-boot-starter-jdbc` thay vì JPA; ứng dụng chính thường đã khai báo PostgreSQL driver ở runtime. Nếu Maven, quản lý phiên bản theo Spring Boot BOM rồi khai báo artifact tương ứng trong test scope.

Các điều kiện bên ngoài thư viện cũng cần đúng: Docker Engine/Docker Desktop hoặc runtime hỗ trợ Docker API phải chạy được image; CI runner phải được cấp quyền, mạng, CPU/RAM và khả năng pull image.

## 5. Ví dụ chuẩn: PostgreSQL bean với `@ServiceConnection`

### 5.1. Tập trung container trong `@TestConfiguration`

Với Spring Boot 3.1+ và `spring-boot-testcontainers`:

~~~java
// src/test/java/com/example/orders/support/PostgresITConfig.java
package com.example.orders.support;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Khi import configuration này vào Spring TestContext, container bean được quản lý theo vòng đời context và có thể dùng để tạo datasource connection details. Không cần viết đoạn thủ công gọi `postgres.start()` trong method test để bắt đầu container bean kiểu này.

**Tại sao nên khai báo kiểu trả về cụ thể `PostgreSQLContainer<?>`?** Spring Boot có thể chọn factory dựa trên **loại container**. Nếu bạn khai báo một bean `GenericContainer<?>`, việc suy ra dịch vụ từ image có thể cần thêm `name`, như phần 9.

### 5.2. Import vào bài integration test đầy đủ

~~~java
// src/test/java/com/example/orders/integration/DataSourceSmokeIT.java
package com.example.orders.integration;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.orders.support.PostgresITConfig;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest
@Import(PostgresITConfig.class)
class DataSourceSmokeIT {

    @Autowired JdbcTemplate jdbc;

    @Test
    void actualSpringDataSourceConnectsToPostgresContainer() {
        String serverInfo = jdbc.queryForObject(
            "select version()", String.class);

        assertThat(serverInfo).contains("PostgreSQL");
        assertThat(jdbc.queryForObject(
            "select 1", Integer.class)).isEqualTo(1);
    }
}
~~~

Phép thử này không chỉ kiểm tra container chạy mà còn xác minh **Spring DataSource thực sự truy vấn PostgreSQL**. Query `select version()` phản ánh engine được kết nối; `select 1` chứng minh JDBC hoạt động. Nó chưa kiểm chứng migration, business service, transaction commit hoặc Kafka.

Nếu service hiện tại không dùng `JdbcTemplate`, có thể autowire `DataSource` và thực thi truy vấn bằng JDBC chuẩn. Điều quan trọng là dùng **cùng DataSource mà application production code sẽ nhận từ Spring**, không tự mở một connection riêng tới container bằng URL ngoài Spring rồi kết luận app đã wired đúng.

### 5.3. Không suy luận dữ liệu/schema chỉ từ service connection

Ngay cả khi smoke test PASS:

- Chưa chắc migration Flyway/Liquibase đã chạy đúng toàn bộ schema nghiệp vụ.
- Chưa chắc JPA mapping, unique/FK constraint và repository query hoạt động.
- Chưa chắc controller dùng bean đúng hoặc một service bị mock ngoài ý muốn.
- Chưa chắc transaction đã commit hoặc listener `AFTER_COMMIT` đã chạy.

Sau smoke test, mở rộng bằng integration test theo mục tiêu: repository constraint, API → service → database hoặc outbox → Kafka. Giữ ranh giới test rõ ràng, thay vì xem một cấu hình Testcontainers là “test integration tự động hoàn chỉnh”.

## 6. `@DataJpaTest` và test slice có nhận service connection không?

### 6.1. Ý nghĩa của test slice

`@DataJpaTest` thường chỉ tạo **một lát cắt** context liên quan JPA, repository, entity manager và auto-configuration dữ liệu cần thiết. Nó không khởi tạo mọi controller/service/broker như `@SpringBootTest`. Mục đích là thử mapping, SQL, query và constraint nhanh hơn khi chỉ cần tầng persistence.

Theo cấu hình mặc định của các phiên bản Spring Boot, data slice có thể **thay datasource bằng embedded test database** nếu tìm thấy; chính sách thay thế này đã có thay đổi giữa các phiên bản. Nếu yêu cầu kiểm chứng PostgreSQL thật, hãy tường minh:

~~~java
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresITConfig.class)
class RepositorySliceIT {
    // Các test về JPA/repository với PostgreSQL thật.
}
~~~

`replace = NONE` thể hiện rõ chủ đích không cho cơ chế test database replacement ghi đè datasource đã cấp từ container. Một số phiên bản Spring Boot mới phân biệt datasource đến từ môi trường test và không thay nó theo default; dùng cấu hình tường minh vẫn giúp tránh mơ hồ khi dự án đổi version.

### 6.2. Smoke test trong slice

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresITConfig.class)
class RepositorySliceIT {

    @Autowired DataSource dataSource;

    @Test
    void repositorySliceUsesPostgres() throws Exception {
        try (Connection c = dataSource.getConnection();
             Statement statement = c.createStatement();
             ResultSet rs = statement.executeQuery("select version()")) {
            assertThat(rs.next()).isTrue();
            assertThat(rs.getString(1)).contains("PostgreSQL");
        }
    }
}
~~~

Đây là smoke test xác minh datasource trong **slice**, không phải kiểm thử repository nghiệp vụ. Nếu viết test thật của repository, hãy thêm các assertion về insert/update, FK, unique, optimistic locking, SQL query hoặc mapping theo nhu cầu.

**Lưu ý transaction:** `@DataJpaTest` thường chạy mỗi test trong test-managed transaction được rollback khi method kết thúc. Điều này tiện cho nhiều repository test nhưng **không đủ** để chứng minh dữ liệu đã commit hoặc một listener `AFTER_COMMIT` đã chạy. Khi mục tiêu là commit/rollback của service, hãy dùng ranh giới transaction phù hợp và query sau commit từ giao dịch độc lập.

### 6.3. `@JdbcTest` và `@DataJdbcTest`

Nếu hệ thống dùng Spring JDBC hoặc Spring Data JDBC, có thể chọn `@JdbcTest` hoặc `@DataJdbcTest` để chỉ tạo các bean liên quan. Với datasource thật, tư duy vẫn giống nhau: import cấu hình container, tránh thay database ngoài ý muốn và xác minh loại database bằng query. Không dùng JPA slice chỉ vì ví dụ có sẵn khi ứng dụng không dùng JPA.

### 6.4. Khi nào test slice không đủ?

| Mục tiêu | Kiểu test nên cân nhắc | Ranh giới thật cần có |
|---|---|---|
| JPA mapping, SQL, constraint | `@DataJpaTest` + PostgreSQL Testcontainers | Entity/repository → PostgreSQL |
| JDBC repository, SQL mapper | `@JdbcTest`/`@DataJdbcTest` + PostgreSQL | JDBC component → PostgreSQL |
| Mapping/request/response MVC riêng | `@WebMvcTest` với mock dependency phù hợp | Controller + MVC, **không mặc nhiên** DB |
| API tạo đơn và ghi outbox cùng transaction | `@SpringBootTest` + `@AutoConfigureMockMvc` | MVC → service → PostgreSQL |
| HTTP socket thực và filter/network behavior | `@SpringBootTest(webEnvironment = RANDOM_PORT)` | HTTP server → service → DB |
| Producer/broker/consumer | Spring integration + Kafka Testcontainers theo phạm vi | Messaging protocol thật và side effect |

Nếu `@DataJpaTest` không scan một `OrderService`, đó thường là **hành vi đúng của slice**, không phải lỗi Spring. Không chữa bằng cách import toàn ứng dụng hoặc mock mọi dependency nếu mục tiêu thực chỉ là repository. Ngược lại, nếu cần proxy `@Transactional` của service, dùng full context hoặc import service mục tiêu một cách có chủ đích rồi kiểm soát những bean đi kèm.

## 7. Kết hợp service connection với API → service → database test

Để xác minh một luồng tích hợp thực, cần nhiều hơn việc `select 1` thành công. Giả sử ứng dụng có:

1. `POST /orders` nhận JSON chứa `requestKey`, `sku` và `quantity`.
2. Service kiểm tra tồn kho, lưu đơn `PENDING_PAYMENT` và ghi outbox `OrderCreated` trong **cùng transaction**.
3. API trả HTTP `201` khi tạo đơn; khi không đủ hàng, trả `409` theo hợp đồng.
4. Một publisher xử lý outbox bất đồng bộ; trong bài test API–DB, nó được tắt **bằng cấu hình ứng dụng có hỗ trợ thật** để kết quả trên database ổn định.

Migration ví dụ:

~~~sql
create table inventory (
    sku varchar(100) primary key,
    available integer not null check (available >= 0)
);

create table orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(100) not null references inventory(sku),
    quantity integer not null check (quantity > 0),
    status varchar(40) not null
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null
);
~~~

Các controller/service, migration và property sau đây đều là **ví dụ để hiểu kiến trúc**, không phải những file đã được tạo trong repository. Chúng cần được triển khai tương ứng trước khi code test có thể chạy.

~~~yaml
# src/test/resources/application-it.yml
spring:
  flyway:
    enabled: true
  jpa:
    hibernate:
      ddl-auto: validate

orders:
  outbox:
    publisher:
      enabled: false
~~~

`orders.outbox.publisher.enabled` là property **giả định**: phải có conditional configuration/feature flag thật trong ứng dụng để dừng publisher. Nếu đặt property nhưng ứng dụng không đọc nó, background worker vẫn có thể làm thay đổi outbox hoặc gửi event ra broker.

### 7.1. Ví dụ bài test MockMvc và PostgreSQL container

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("it")
@Import(PostgresITConfig.class)
class CreateOrderApiIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void createsOneOrderAndOutboxEventWithRealPostgres()
            throws Exception {
        String sku = "sku-it-" + UUID.randomUUID();
        String key = "req-it-" + UUID.randomUUID();

        // Given: dữ liệu của test có định danh duy nhất.
        jdbc.update(
            "insert into inventory(sku, available) values (?, ?)",
            sku, 5);

        try {
            // When: đi qua MVC và service của ứng dụng.
            String request = """
                {"requestKey":"%s","sku":"%s","quantity":2}
                """.formatted(key, sku);

            mvc.perform(post("/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(request))
                .andExpect(status().isCreated());

            // Then: query dữ liệu PostgreSQL sau request.
            Integer orderRows = jdbc.queryForObject(
                "select count(*) from orders " +
                "where request_key = ? and sku = ? " +
                "and quantity = 2 and status = 'PENDING_PAYMENT'",
                Integer.class, key, sku);
            Integer stock = jdbc.queryForObject(
                "select available from inventory where sku = ?",
                Integer.class, sku);
            Integer eventRows = jdbc.queryForObject(
                "select count(*) from outbox_events " +
                "where event_type = 'OrderCreated' " +
                "and order_id in " +
                "(select id from orders where request_key = ?)",
                Integer.class, key);

            assertThat(orderRows).isEqualTo(1);
            assertThat(stock).isEqualTo(3);
            assertThat(eventRows).isEqualTo(1);
        } finally {
            // Cleanup theo FK, chỉ dữ liệu thuộc test.
            jdbc.update(
                "delete from outbox_events where order_id in " +
                "(select id from orders where request_key = ?)", key);
            jdbc.update("delete from orders where request_key = ?", key);
            jdbc.update("delete from inventory where sku = ?", sku);
        }
    }
}
~~~

Ví dụ có thể rút gọn thêm bằng fixture, API client và probe để test rõ Given–When–Then. `@ServiceConnection` đảm nhận phần **wiring datasource**, không biến dữ liệu SQL seed thành fixture có cleanup tự động.

**Lưu ý transaction:** không gắn `@Transactional` lên toàn bài API–DB test này nếu cần chứng minh order và outbox **đã commit**. Với `MockMvc`, test và ứng dụng có thể chạy trong cùng process/thread và có thể tham gia test-managed transaction; khi test rollback cuối method, trạng thái đọc trong test không nhất thiết phản ánh hành vi after-commit của production. Để kiểm chứng commit/after-commit nghiêm ngặt, chọn transaction boundary và probe độc lập phù hợp.

### 7.2. Thế nào là ranh giới test thật?

`MockMvc` sử dụng Spring MVC không mở HTTP socket thật. Nếu cần kiểm tra giao thức HTTP qua cổng mạng, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` và HTTP client. Service connection vẫn cấp PostgreSQL cho application context, nhưng transaction của HTTP server thread **không bị rollback** chỉ vì test client có transaction.

Với Kafka, thay vì cho API test phụ thuộc broker không cần thiết, tách một bài khác có Kafka Testcontainers, producer/consumer và assertion theo `eventId`. Outbox row đã commit **không tự chứng minh** broker nhận event hoặc consumer tạo payment downstream.

## 8. Cách thay thế: `@DynamicPropertySource`

`@ServiceConnection` làm giảm lượng code wiring, nhưng không phải lúc nào cũng sử dụng được. Với Spring Boot chưa hỗ trợ annotation hoặc container/dịch vụ không có connection-details factory thích hợp, Spring TestContext có thể lấy các property động từ `@DynamicPropertySource` (nếu phiên bản Spring Framework của dự án hỗ trợ).

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class DataSourceWithDynamicPropertiesIT {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void someIntegrationTest() {
        // Chạy qua application beans để kiểm chứng phạm vi dự kiến.
    }
}
~~~

**Điểm khác:** `@DynamicPropertySource` đăng ký supplier cho các **property có tên cụ thể**, còn `@ServiceConnection` tạo các **ConnectionDetails bean** dùng bởi auto-configuration tương ứng. Cách property tường minh có lợi khi ứng dụng dùng tên cấu hình riêng hoặc dịch vụ không có factory.

### 8.1. Vòng đời container với static field

Trong ví dụ `@Testcontainers` và `@Container`, JUnit extension quản lý container theo vòng đời test class (đối với `static` field). Spring TestContext **có thể cache application context** để dùng lại ở test class khác. Nếu context/DataSource được cache trong khi static container của một class đã bị dừng, một test khác có thể cố kết nối đến endpoint đã không còn.

Do đó:

- Ưu tiên **container bean thuộc Spring context** khi nhiều class tái sử dụng context với cùng service connection.
- Nếu chọn static field + JUnit extension, hiểu rõ cache key và vòng đời; không ngầm tái sử dụng datasource sau khi container đã dừng.
- Nếu chủ động dùng singleton container dài hạn, phải có chính sách startup/cleanup và tránh dữ liệu giữa test bị chia sẻ không kiểm soát.
- Không sử dụng `@DirtiesContext` tràn lan chỉ để làm sạch dữ liệu: nó phá cache và làm khởi động container lại nhiều lần.

### 8.2. Không trộn hai cơ chế mà không có chủ đích

Ví dụ **khó chẩn đoán**:

~~~java
@ServiceConnection
PostgreSQLContainer<?> postgres = /* ... */;

@DynamicPropertySource
static void override(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url",
                 () -> "jdbc:postgresql://localhost:5432/wrong-db");
}
~~~

Trong môi trường thật, việc kết hợp ConnectionDetails và property có thứ tự ưu tiên theo auto-configuration cụ thể; điều này có thể khiến một override không có hiệu lực hoặc khiến người đọc hiểu sai datasource được dùng. Nếu một dịch vụ đã có service connection hoạt động, đừng tiếp tục duy trì một URL tĩnh cạnh tranh chỉ vì copy từ cấu hình cũ. Hãy **kiểm tra DataSource thực sự** bằng query và chỉ giữ cơ chế wiring cần thiết.

## 9. Khi container không được nhận diện tự động

Spring Boot không thể tạo ConnectionDetails cho **mọi** image Docker. Nó cần factory biết dịch vụ nào đang chạy và client nào cần cấu hình.

Một ví dụ thường gặp là `GenericContainer<?>`. Với container bean, Spring Boot không gọi method `@Bean` chỉ để kiểm tra image name trước giai đoạn lựa chọn factory; vì vậy trong các trường hợp dựa trên image name phải chỉ rõ `name`.

### 9.1. Ví dụ Redis dạng GenericContainer

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.GenericContainer;

@TestConfiguration(proxyBeanMethods = false)
class RedisITConfig {
    @Bean
    @ServiceConnection(name = "redis")
    GenericContainer<?> redis() {
        return new GenericContainer<>("redis:7-alpine")
            .withExposedPorts(6379);
    }
}
~~~

Ví dụ chỉ có tác dụng khi phiên bản Spring Boot có **factory cho Redis** và auto-configuration Redis/client liên quan đã hiện diện. `name="redis"` hỗ trợ nhận diện đúng dịch vụ; nó không làm một ứng dụng thiếu Redis starter tự xuất hiện bean Redis client.

Nếu dùng private registry/mirror cho image, tên image có thể không trùng tên chuẩn mà factory nhận diện. Với factory dựa trên image name, thêm `name` phù hợp. Với container subclass được nhận diện **bằng kiểu**, chẳng hạn `PostgreSQLContainer<?>`, Spring Boot có thể chọn factory qua type mà không cần suy từ repository name.

### 9.2. Khi nào phải quay về dynamic property?

| Tình huống | Hướng xử lý |
|---|---|
| Container type hỗ trợ, auto-config đọc ConnectionDetails | `@ServiceConnection` |
| GenericContainer được factory nhận diện theo tên dịch vụ | `@ServiceConnection(name = "...")` và dependency client phù hợp |
| HTTP stub tùy biến không có factory | Khởi động server/container và đăng ký base URL qua `@DynamicPropertySource` |
| Ứng dụng tự tạo client từ `custom.api.base-url` | Đưa host/mapped port vào property riêng hoặc viết adapter tương ứng |
| Dự án Spring Boot trước 3.1 | `@DynamicPropertySource` theo phiên bản Spring Framework hoặc cách cấu hình được hỗ trợ |
| Nhiều container cùng một loại dịch vụ | Phân biệt bean/connection role rõ và chỉ định nguồn đúng theo cấu hình; không trông chờ auto-chọn ngẫu nhiên |

Với các auto-configuration tạo **nhiều loại ConnectionDetails** từ cùng container hoặc môi trường có cả JDBC/R2DBC, có thể giới hạn loại connection details khi API phiên bản đang dùng hỗ trợ. Tuy nhiên chỉ nên thêm cấu hình chi tiết sau khi xác định một factory đăng ký nhầm hoặc có nhiều bean cạnh tranh; không tạo abstraction trước nhu cầu.

## 10. Kafka, messaging và dependency bên ngoài

Khi kiểm tra producer/consumer, Testcontainers có thể tạo broker Kafka và Spring Boot có thể cung cấp Kafka connection details nếu module/factory tương ứng hỗ trợ trong phiên bản dự án. **Không nên sao chép import class KafkaContainer từ ví dụ khác phiên bản** mà không kiểm tra API: Testcontainers từng có biến thể Kafka container và package khác nhau theo phiên bản.

Trong mọi phiên bản, nguyên tắc kiểm thử vẫn giống:

1. Khởi động broker mà client test/application thật có thể kết nối.
2. Cung cấp **bootstrap servers động**, không cố định `localhost:9092`.
3. Dùng topic/consumer group và `eventId`/correlation ID rõ cho từng scenario.
4. Chờ publish/consume bằng điều kiện có timeout hữu hạn, không dùng `Thread.sleep` cố định.
5. Assert sự kiện, serialization và side effect ở **đúng boundary** được yêu cầu.

~~~mermaid
flowchart TD
    IT[Integration test] --> SC[ServiceConnection / DynamicProperty]
    SC --> K[Kafka client auto-config]
    K --> B[(Kafka Testcontainers)]
    IT --> A[API/service thật]
    A --> DB[(PostgreSQL Testcontainers)]
    A --> O[Outbox đã commit]
    O --> B
    B --> C[Consumer test hoặc consumer ứng dụng]
    C --> P[Side effect / payment DB]
~~~

**Phân biệt ba mốc:** outbox đã commit, broker đã nhận event và consumer đã xử lý thành công. Một service connection chỉ giúp cấu hình endpoint; nó không bảo đảm exactly-once effect hay transaction xuyên database và Kafka. Với at-least-once delivery, consumer thường cần idempotency.

HTTP stub cũng tương tự: nếu dùng WireMock/MockServer trong một container hoặc server riêng, URL động phải đi vào HTTP client của ứng dụng; không giả định `@ServiceConnection` có factory cho một HTTP API tùy biến. Nếu không có factory, sử dụng `@DynamicPropertySource` hoặc cơ chế cấu hình test tương đương.

## 11. Vòng đời container và Spring TestContext cache

### 11.1. Ba vòng đời khác nhau

Khi đọc một bài integration test dùng Testcontainers, hãy phân biệt:

| Thành phần | Vòng đời điển hình | Sai lầm dễ gặp |
|---|---|---|
| JUnit method | Mỗi lần chạy test method | Coi dữ liệu của method trước tự biến mất |
| Spring ApplicationContext | Có thể được **cache và tái sử dụng** giữa test class cấu hình tương đương | Nghĩ context được tạo lại cho mỗi method |
| Testcontainers container | Do JUnit extension, Spring bean lifecycle hoặc mã tự quản lý quyết định | Dừng container rồi tiếp tục dùng DataSource cached |

Khi sử dụng bean `@ServiceConnection` trong `@TestConfiguration`, lifecycle container được gắn với application context của Spring theo cơ chế hỗ trợ của phiên bản Boot tương ứng. Cách này thuận lợi khi nhiều test cùng cấu hình context và dùng một datasource, vì endpoint do container cung cấp tồn tại cùng vòng đời context.

### 11.2. Context reuse không có nghĩa fixture reuse

Giả sử hai test dùng cùng PostgreSQL container:

~~~text
JUnit A:
  Given inventory SKU-A = 5
  When đặt quantity 2
  Then inventory SKU-A = 3

JUnit B:
  Given inventory SKU-B = 1
  When đặt quantity 2
  Then không có order được tạo
~~~

Hai test có thể dùng chung **hạ tầng** mà không dùng chung **dữ liệu nghiệp vụ**. Mỗi test phải có SKU, request key, event ID và cleanup theo owner, hoặc dùng schema/database khác nhau. Nếu B dùng `SKU-A` với trạng thái còn từ A, kết quả bị phụ thuộc thứ tự chạy.

Các chiến lược phổ biến:

1. Với repository slice, có thể dùng test-managed transaction rollback khi oracle không yêu cầu commit/after-commit.
2. Với API integration, seed fixture trong transaction đã commit, gọi API và query sau request; cleanup có scope hoặc cô lập database.
3. Với messaging, bảo vệ topic/group/correlation ID và downstream side effect, vì rollback PostgreSQL không xóa Kafka message.
4. Với test làm thay đổi bean/configuration, cân nhắc context riêng hoặc `@DirtiesContext` khi thực sự cần; không dùng nó thay cho cleanup row dữ liệu.

### 11.3. Parallel execution và trạng thái toàn cục

Nếu runner bật parallel test, tránh:

- Biến `static currentOrderId` hoặc `static requestKey` mutable chia sẻ giữa test.
- Một phương thức `cleanup()` có lệnh `delete from orders` không có điều kiện owner.
- Cùng một topic/consumer group khiến các test tranh message hoặc offset.
- Sửa cùng một WireMock server mapping dùng chung mà không cô lập/reset.
- Bật reusable Testcontainers database trong CI mà không có chiến lược phân vùng dữ liệu.

Nếu suite nhiều integration test dùng chung một context nhưng có dữ liệu riêng, cần kiểm tra cả **chạy đơn lẻ, chạy lại và chạy song song**. Caching tốt cho tốc độ, nhưng không thay thế việc thiết kế fixture đúng.

## 12. Chẩn đoán: vì sao cấu hình container chưa hoạt động?

### 12.1. Tiến trình kiểm tra có thứ tự

~~~mermaid
flowchart TD
    A[JUnit test không kết nối được dependency] --> B{Docker daemon khả dụng?}
    B -->|Không| B1[Kiểm tra Docker, quyền, registry, CI runner]
    B -->|Có| C{Container thật đã start và ready?}
    C -->|Không| C1[Kiểm tra image, logs, wait strategy]
    C -->|Có| D{Có ServiceConnection/Property đúng?}
    D -->|Không| D1[Kiểm tra Boot version, dependency, factory, @Import]
    D -->|Có| E{DataSource/Client trỏ đúng endpoint?}
    E -->|Không| E1[Kiểm tra test database replacement, custom client, host port]
    E -->|Có| F{Migration/fixture/request đúng?}
    F -->|Không| F1[Kiểm tra schema, transaction, SQL và data isolation]
    F -->|Có| G[Phân tích assertion nghiệp vụ]
~~~

Một lỗi `Connection refused` không nhất thiết do `@ServiceConnection`. Ngược lại, container chạy khỏe cũng không chứng minh Spring client đang dùng đúng endpoint. Hãy xác định **lớp nào lỗi** trước khi đổi code.

### 12.2. Các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra đúng |
|---|---|---|
| Không tìm thấy annotation `ServiceConnection` lúc compile | Spring Boot trước 3.1 hoặc thiếu `spring-boot-testcontainers` | Kiểm tra Boot BOM và dependency test; dùng fallback phù hợp |
| Test khởi động, nhưng vẫn dùng H2 | Test database replacement hoặc datasource test cấu hình khác | Thêm `replace = NONE` nếu cần, chạy `select version()` trên DataSource |
| Container start nhưng Spring dùng URL cũ | ConnectionDetails không được áp dụng cho client/custom datasource | Kiểm tra bean được auto-config hay tự tạo và nguồn property |
| Spring không nhận ra `GenericContainer` | Factory cần tên image/service hoặc loại container | Dùng `name` theo factory được hỗ trợ hoặc dynamic property |
| `NoSuchBeanDefinition` cho service trong `@DataJpaTest` | Slice cố ý không load service nghiệp vụ | Chọn full `@SpringBootTest` nếu cần API/service |
| Postgres container đã dừng nhưng datasource còn | Context cache và vòng đời static `@Container` không khớp | Dùng bean lifecycle theo context hoặc quản lý cache/lifecycle có chủ đích |
| Container không kéo được image | Registry, proxy, DNS, image architecture | Kiểm tra pull/log từ **đúng runner** |
| Database chạy nhưng migration fail | Schema/dialect/version migration không tương thích | Xem lỗi Flyway/Liquibase, chạy trên cùng Postgres thật |
| Test chạy riêng PASS, suite FAIL | Fixture, shared context, cleanup hoặc background worker làm nhiễu | Tách key, dọn theo owner, kiểm tra parallel execution |
| Kafka producer khởi động được, không thấy event | Topic/group/serializer/broker advertised listener hoặc consumer chưa xử lý | Quan sát event ID, offset, consumer logs và side effect |

### 12.3. Kiểm tra đúng process đang chạy test

Trên laptop, lệnh `docker info` trong PowerShell có thể PASS nhưng JUnit chạy trong WSL, IDE hoặc container CI lại không truy cập được cùng daemon. Hãy kiểm tra môi trường của **JVM thực thi test** và chạy một smoke test Testcontainers từ chính môi trường đó.

Không tự ý cấu hình Docker API TCP không xác thực hoặc mở quyền socket Docker cho mọi user để “chữa” Testcontainers. Docker socket cho quyền quản trị mạnh trên host; trong CI cần runner cô lập và cơ chế cấp quyền theo chính sách.

### 12.4. Bắt đúng lỗi, không biến lỗi hạ tầng thành “test bị skip”

Nếu integration job bắt buộc kiểm chứng PostgreSQL hoặc Kafka thật, thiếu Docker là **lỗi môi trường CI**, không phải lý do âm thầm đánh dấu pipeline thành công. Một số dự án có chính sách chỉ chạy unit test trên máy không có Docker; khi đó phải tách test task/CI job rõ để integration suite bắt buộc vẫn được chạy ở runner hỗ trợ.

Đừng giải quyết startup timeout bằng `Thread.sleep` cố định hoặc tăng timeout vô hạn. Cần đọc logs, xác nhận wait strategy, tài nguyên CPU/RAM và kết nối từ JVM tới mapped port. Mục tiêu là sửa nguyên nhân, không che tín hiệu.

## 13. Mẫu thiết kế suite CI có service connection

Một pipeline có thể chia theo phạm vi:

| Nhóm | Thành phần thật | Cấu hình Spring | Tần suất theo rủi ro |
|---|---|---|---|
| Unit tests | Không cần Docker | Không cần Spring context nếu logic thuần | Mọi commit |
| Repository IT | PostgreSQL Testcontainers | `@DataJpaTest`/`@JdbcTest` + service connection | PR thay SQL/schema và pipeline bắt buộc |
| API integration | PostgreSQL, Spring MVC/service | `@SpringBootTest` + `@AutoConfigureMockMvc` | PR/nhánh chính |
| Messaging integration | PostgreSQL và Kafka khi cần | Spring context + service connection/broker test | Theo phạm vi messaging |
| E2E | Hệ thống nhiều dịch vụ | Triển khai môi trường tích hợp riêng | Theo mức rủi ro trước/sau release |

### 13.1. Preflight ở runner

Trước bài Testcontainers, CI cần:

1. Java/Gradle/Maven phiên bản phù hợp và phụ thuộc Testcontainers có thể tải.
2. Docker daemon chạy, user có quyền gọi Docker API.
3. Image PostgreSQL/broker được phép pull, kiến trúc CPU tương thích.
4. Đủ RAM/CPU/disk cho số container chạy đồng thời.
5. Kết nối từ process JUnit tới mapped port hoạt động.

Một kiểm tra cơ bản, chỉ là ví dụ cho runner có Docker:

~~~bash
docker version
docker info
docker run --rm alpine:3.20 uname -s
~~~

Các lệnh trên không thay thế JUnit smoke test `select version()`: Docker có thể chạy Linux container nhưng JDBC của ứng dụng vẫn trỏ nhầm endpoint.

### 13.2. Tối ưu hiệu suất không làm mất tính đúng

- **Pin image** PostgreSQL theo phiên bản/digest được tổ chức chấp nhận; tránh image `latest` khó tái lập.
- Dùng một cấu hình container chuẩn cho các test có cùng boundary để tận dụng context cache.
- Tránh khởi động Kafka trong mọi repository slice nếu không cần broker.
- Chạy migration thực trong test môi trường phù hợp; không tự tạo schema khác production chỉ để test PASS.
- Giữ fixture nhỏ, mỗi test có ID riêng; cleanup theo FK và ownership.
- Không mặc định `@Transactional` + rollback ở test API/consumer khi cần chứng minh after-commit.
- Thu thập container logs và application logs khi thất bại; log key/correlation ID nhưng không ghi credential.
- Đặt timeout hữu hạn cho Docker startup, message polling và các tác vụ bất đồng bộ.

### 13.3. Không bỏ sót integration test do naming convention

`*IT.java` là tên dễ nhận biết nhưng Maven Surefire/Failsafe hay Gradle test task có quy tắc discovery riêng. Một pipeline **compile PASS** không chứng minh nó đã chạy đúng bài `*IT`. Kiểm tra log báo số bài JUnit được thực thi; với các nhóm chạy riêng, cấu hình build task/fail condition tương ứng.

## 14. Quy trình chọn giữa service connection và dynamic property

Khi bắt đầu một test tích hợp mới, làm theo thứ tự:

1. **Xác định boundary:** đang kiểm tra repository, API–DB hay messaging?
2. **Kiểm tra Spring Boot version:** 3.1+ và đã có `spring-boot-testcontainers` chưa?
3. **Chọn dependency thực:** PostgreSQL, Redis, Kafka hoặc HTTP stub có cần chạy trong container không?
4. **Kiểm tra factory nhận diện:** container type/service name có tạo được ConnectionDetails cho client mục tiêu không?
5. **Khai báo container:** ưu tiên bean `@TestConfiguration` + `@ServiceConnection` khi phù hợp với Spring context lifecycle.
6. **Fallback đúng:** nếu factory không hỗ trợ hoặc framework cũ, dùng `@DynamicPropertySource`/cấu hình endpoint động.
7. **Chọn test scope:** `@DataJpaTest`/`@JdbcTest` khi chỉ cần data slice; `@SpringBootTest` khi cần service/API.
8. **Kiểm tra datasource/client thật:** query `select version()` từ bean ứng dụng thay vì tin vào việc container start.
9. **Thêm fixture và oracle nghiệp vụ:** dữ liệu riêng, transaction đúng và assertion sau ranh giới phù hợp.
10. **Kiểm tra CI:** Docker, image, test discovery, parallel execution, logs và cleanup.

~~~mermaid
flowchart TD
    A[Chọn dependency và boundary] --> B{Boot hỗ trợ @ServiceConnection?}
    B -->|Không| C[DynamicPropertySource hoặc cấu hình tương ứng]
    B -->|Có| D{Có factory cho container/client?}
    D -->|Có| E[TestConfiguration + ServiceConnection]
    D -->|Không| C
    E --> F{Chỉ kiểm tra persistence?}
    C --> F
    F -->|Có| G[Data slice + Postgres thật]
    F -->|Không| H[Full SpringBootTest / messaging integration]
    G --> I[Query endpoint thật + assertion]
    H --> I
    I --> J[Fixture riêng + CI có Docker]
~~~

## 15. Bài tập thực hành

### Bài tập A — Đánh giá cấu hình bị sai

Một test khai báo:

~~~java
@DataJpaTest
class InventoryRepositoryIT {
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryRepository repository;
}
~~~

Nhưng không có `@Container`, `@ServiceConnection`, `@DynamicPropertySource` hay cơ chế start/wiring nào khác. Dự án cũng có H2 trong test classpath.

**Câu hỏi:**

1. Vì sao chỉ khai báo field container chưa đủ?
2. Tại sao repository có thể đang dùng H2 và test vẫn PASS?
3. Với Spring Boot 3.1+, bạn sẽ thêm những annotation/configuration nào?
4. Bằng chứng nào cho thấy đã dùng PostgreSQL thật?

**Hướng giải:** khai báo bean container `@ServiceConnection` trong `@TestConfiguration`, import vào slice, dùng `@AutoConfigureTestDatabase(replace = NONE)` nếu cần để không thay datasource; đảm bảo dependency `spring-boot-testcontainers` và PostgreSQL driver phù hợp. Sau đó gọi `select version()` qua `DataSource` được Spring inject. Nếu project cũ, dùng static `@Container` với `@Testcontainers` và `@DynamicPropertySource` theo phiên bản hỗ trợ.

### Bài tập B — Thêm Kafka vào đúng nhóm test

Một ứng dụng có ba nhóm: unit validation, repository inventory và Kafka consumer xử lý `OrderCreated`. Hiện toàn bộ test cùng import một cấu hình PostgreSQL + Kafka dù unit tests không dùng broker.

Hãy đề xuất tách:

- Unit tests không cần khởi tạo Spring context hoặc Docker.
- Repository slice chỉ dùng PostgreSQL service connection.
- Kafka integration chỉ khởi động broker và các database thực sự được handler sử dụng.
- Consumer test dùng `eventId`/correlation ID riêng, kiểm tra một side effect cuối cùng, không chỉ xác nhận producer gửi thành công.

**Câu hỏi mở:** Khi Kafka consumer có transaction độc lập với test gửi event, `@Transactional` trên test client có tự rollback payment do consumer đã commit không? **Không**; cần cô lập và cleanup ở downstream, hoặc môi trường chuyên biệt.

### Bài tập C — Chuyển dự án cũ sang service connection

Một project có:

~~~java
@DynamicPropertySource
static void database(DynamicPropertyRegistry registry) {
    registry.add("spring.datasource.url", postgres::getJdbcUrl);
    registry.add("spring.datasource.username", postgres::getUsername);
    registry.add("spring.datasource.password", postgres::getPassword);
}
~~~

Hãy kiểm tra mốc phiên bản Boot, dependency test, cách khai báo lifecycle container và datasource replacement policy. Sau đó cân nhắc chuyển sang bean `@ServiceConnection` **nếu project thực sự dùng phiên bản hỗ trợ**. Không để lại hai nguồn cấu hình endpoint không còn cần thiết. Xác minh bằng smoke test và chạy lại các scenario về migration, transaction và parallel fixture.

## 16. Checklist trước khi chấp nhận bài integration test

- [ ] Phiên bản Spring Boot hỗ trợ `@ServiceConnection` (3.1+) hoặc có fallback phù hợp.
- [ ] `spring-boot-testcontainers`, module Testcontainers và JDBC/driver của dịch vụ có trên test classpath.
- [ ] Docker daemon, registry, quyền runner và kiến trúc image phù hợp để khởi động container.
- [ ] Container bean được import vào đúng Spring test context, hoặc static container có lifecycle được quản lý đúng.
- [ ] Auto-configuration có factory tương ứng với service/container; GenericContainer được khai báo `name` khi cần.
- [ ] `@DataJpaTest`/`@JdbcTest` không vô tình thay PostgreSQL bằng embedded database.
- [ ] Bean `DataSource`/client của ứng dụng được xác minh bằng thao tác thật với container.
- [ ] Test slice được chọn đúng: không dùng repository slice để kết luận API/service đã được kiểm thử.
- [ ] Spring TestContext cache và vòng đời container không lệch nhau.
- [ ] Fixture có khóa riêng, dọn đúng ownership và thứ tự FK; không dựa vào dữ liệu từ lần chạy trước.
- [ ] Test kiểm chứng commit không bị rollback mặc định của test-managed transaction che mất bằng chứng.
- [ ] Messaging và HTTP dependency được cấu hình đúng boundary, có event ID và timeout hữu hạn.
- [ ] CI thực sự chạy các class integration test, không chỉ compile, và lưu diagnostics khi lỗi.

## 17. Tổng kết

`@ServiceConnection` là cơ chế **kết nối tự động dựa trên ConnectionDetails** được giới thiệu cùng tích hợp Testcontainers của Spring Boot 3.1. Khi phiên bản và factory thích hợp, Spring có thể lấy JDBC URL, credentials và mapped port của PostgreSQL container trực tiếp để cấu hình datasource, giảm code wiring và tránh hard-code cổng. Tuy nhiên, nó **không tự chọn test slice, không seed dữ liệu, không bảo đảm commit và không thay thế assertion nghiệp vụ**. Với dự án cũ hoặc dịch vụ chưa có factory, `@DynamicPropertySource` vẫn là lựa chọn phù hợp. Muốn bộ integration test ổn định trong CI, hãy kết hợp connection details đúng, test scope đúng, PostgreSQL/Kafka thật khi cần, fixture có ownership và kiểm chứng kết quả ở ranh giới transaction hoặc messaging thực sự.
