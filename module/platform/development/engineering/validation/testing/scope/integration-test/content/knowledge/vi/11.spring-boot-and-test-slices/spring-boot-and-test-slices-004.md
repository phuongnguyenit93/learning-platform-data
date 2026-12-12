# @DataJpaTest, @JdbcTest và giới hạn của slice dữ liệu

## 1. Đặt vấn đề: kiểm tra đúng lớp dữ liệu mà không khởi động cả hệ thống

Một ứng dụng Spring Boot phục vụ thao tác đặt hàng có thể đi qua controller, validation, application service, transaction manager, JPA repository, PostgreSQL, outbox publisher và Kafka. Nếu một bài test chỉ cần xác minh câu query của repository hoặc ánh xạ một bản ghi JDBC, việc khởi động **toàn bộ** ứng dụng có thể tốn thời gian và kéo theo những dependency không liên quan.

Spring Boot cung cấp các **test slice** để tạo một `ApplicationContext` thu gọn cho mục tiêu cụ thể. Trong nhóm liên quan persistence, hai annotation thường gặp là:

- **`@DataJpaTest`:** tập trung kiểm tra Spring Data JPA, entity mapping, JPA repository và tương tác với database.
- **`@JdbcTest`:** tập trung kiểm tra hạ tầng JDBC như `DataSource`, `JdbcTemplate`, named-parameter template và mã SQL/JDBC được đưa vào slice.

Hai annotation đều hữu ích, nhưng không nên suy luận rằng “test xanh” nghĩa là **API → service → transaction → database → messaging** đã hoạt động đúng. Một slice chỉ bảo vệ các ranh giới thực sự nằm trong context và được kích hoạt bởi kịch bản.

Bài học nằm trong chương **Spring Boot và test slice**, thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Mục tiêu lớn hơn của module là thiết kế integration test với JUnit, Spring TestContext, Testcontainers, fixture, transaction và dữ liệu cô lập, để xác minh tương tác thực giữa API, service, database, messaging và phụ thuộc ngoài một cách ổn định trên CI.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt phạm vi `@DataJpaTest`, `@JdbcTest`, `@DataJdbcTest` và `@SpringBootTest`.
2. Giải thích bean nào thường được tải, bean nào bị loại khỏi slice và tại sao.
3. Viết test JPA repository với PostgreSQL thật, kiểm tra flush, constraint và query.
4. Viết test JDBC với `JdbcTemplate` hoặc repository JDBC được import có chủ đích.
5. Phát hiện sai lệch khi test với database nhúng thay vì PostgreSQL production.
6. Hiểu tác động của transaction rollback trong slice và những gì rollback **chưa chứng minh**.
7. Quyết định khi nào cần mở rộng sang full application integration test.
8. Quản lý Testcontainers, fixture, Spring context cache và CI mà không biến slice thành full context trá hình.

## 2. Test slice là gì?

**Test slice** là một cấu hình kiểm thử chỉ bật tập auto-configuration, component và infrastructure phù hợp với một nhóm trách nhiệm. Mục tiêu không phải chỉ “mock mọi thứ”, mà là **giữ các thành phần thật ở đúng ranh giới cần kiểm tra** và loại bỏ phần không liên quan.

~~~mermaid
flowchart LR
    API[HTTP Controller] --> S[Application Service]
    S --> R[JPA / JDBC Repository]
    R --> TX[Transaction + DataSource]
    TX --> DB[(PostgreSQL)]
    S --> EV[Outbox / Kafka]
    subgraph SliceData[Data test slice]
        R
        TX
    end
    subgraph Outside[Thường nằm ngoài slice]
        API
        S
        EV
    end
~~~

Hình trên minh họa ranh giới điển hình: data slice chú trọng repository và database infrastructure. Nó không cam kết tự tải controller, application service, producer hoặc consumer của toàn ứng dụng.

### 2.1. Ba cấp test thường bị đánh đồng

| Kiểu kiểm thử | Điểm bắt đầu | Thành phần thật | Điều bảo vệ |
| --- | --- | --- | --- |
| Unit test repository helper | Gọi logic thuần Java | Java method, mock nếu cần | Mapping/logic nhỏ, không phải SQL thật |
| Data slice test | Gọi JPA repository / JdbcTemplate | Persistence infrastructure + database được chọn | Mapping, query, constraint, SQL, một số transaction behavior |
| Full integration test | Gọi API/service/listener | Nhiều lớp Spring và dependency thật cần thiết | Hành vi end-to-end **trong phạm vi hệ thống được kích hoạt** |

Một data slice kết nối PostgreSQL qua Testcontainers **vẫn là integration test ở ranh giới persistence**. “Slice” mô tả phạm vi context, không đồng nghĩa “mock test” hoặc “không cần hạ tầng”.

### 2.2. Một phương pháp chọn scope

Hãy phát biểu mục tiêu dưới dạng:

> Tôi cần chứng minh rằng **[hành vi]** đi qua **[ranh giới thật]** và tạo **[kết quả quan sát được]**.

Ví dụ:

- “Repository tra cứu đơn theo `clientOrderId` và chỉ trả về order chưa bị hủy” → `@DataJpaTest` + database.
- “Câu SQL JDBC phân trang đúng với khóa ghép” → `@JdbcTest` + database.
- “Đơn và outbox event được commit trong một transaction do service quản lý” → thường phải kiểm tra **application service + transaction boundary** thực, không chỉ repository slice.
- “`POST /api/orders` từ chối JSON sai với HTTP 400” → `@WebMvcTest` hoặc API integration test, không phải `@DataJpaTest`.
- “Kafka listener nhận event rồi cập nhật trạng thái order” → context có listener/broker/DB thật, không phải `@JdbcTest` đơn thuần.

## 3. `@DataJpaTest`: phạm vi và khả năng

`@DataJpaTest` là annotation của Spring Boot dành cho JPA-oriented tests. Trong cấu hình điển hình, nó:

- Tìm và cấu hình các JPA entity/repository liên quan tới ứng dụng.
- Cung cấp JPA infrastructure, Hibernate/JPA `EntityManager`, transaction infrastructure và các bean cần thiết.
- Có thể tự cấu hình `TestEntityManager` từ `spring-boot-test-autoconfigure` nếu điều kiện hỗ trợ thỏa mãn.
- Mặc định đánh dấu test transaction để mỗi phương thức test **rollback** khi hoàn tất (trừ khi thay đổi cấu hình transaction).
- Thường ưu tiên/thay database application bằng database nhúng nếu có embedded-driver phù hợp, theo chính sách `@AutoConfigureTestDatabase`.
- Không khởi tạo toàn bộ controller/service/HTTP client/Kafka listener mặc định như một full `@SpringBootTest`.

Các chi tiết auto-configuration có thể phụ thuộc phiên bản Spring Boot và dependencies trên classpath. Cần kiểm tra môi trường thật, không suy luận hoàn toàn từ tên annotation.

### 3.1. Cấu trúc tối giản

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest
class OrderRepositoryTest {

    @Autowired
    OrderRepository orders;

    @Test
    void findsOrderByClientOrderId() {
        // Given: persist fixture.
        // When: repository query.
        // Then: assert kết quả.
    }
}
~~~

Trong ví dụ, `OrderRepository` là Spring Data JPA repository của dự án; annotation không tự tạo interface này nếu ứng dụng chưa khai báo.

### 3.2. Sự khác nhau giữa `save`, `flush` và `clear`

JPA sử dụng *persistence context* và cơ chế *write-behind*. Gọi `repository.save(entity)` **không luôn đồng nghĩa** SQL `INSERT` hoặc `UPDATE` đã được gửi tới database tại chính dòng đó.

Các thao tác thường dùng trong test:

- `save`: đưa entity vào trạng thái được quản lý hoặc merge theo semantics của repository.
- `flush`: đồng bộ pending changes trong persistence context xuống database transaction.
- `clear`: tách các entity đã được quản lý; lần đọc sau không thể chỉ lấy object đã nằm trong persistence context.
- `saveAndFlush`: giúp gửi thay đổi xuống DB sớm hơn, nhưng **không tự commit transaction**.

Nếu kiểm tra unique constraint mà không flush, test có thể vô tình pass dù một statement gây lỗi chưa được thực thi ở điểm assert.

### 3.3. Ví dụ entity và repository giả định

Ứng dụng có bảng `orders` với unique constraint cho `client_order_id`. Đây là dạng lớp rút gọn để giải thích test; mỗi lớp cần nằm trong file/package phù hợp.

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "client_order_id", nullable = false, unique = true)
    private String clientOrderId;

    @Column(name = "status", nullable = false)
    private String status;

    protected OrderEntity() { }

    public OrderEntity(String clientOrderId, String status) {
        this.clientOrderId = clientOrderId;
        this.status = status;
    }

    public Long getId() { return id; }
    public String getClientOrderId() { return clientOrderId; }
    public String getStatus() { return status; }
}
~~~

~~~java
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface OrderRepository extends JpaRepository<OrderEntity, Long> {
    Optional<OrderEntity> findByClientOrderId(String clientOrderId);
}
~~~

Cần database schema/migration phù hợp với entity. Đối với project thực, không nên chỉ dùng Hibernate `ddl-auto=create` trong test rồi kết luận migration production đúng; có thể yêu cầu Flyway/Liquibase chạy trên PostgreSQL thật.

## 4. Dùng PostgreSQL thật với `@DataJpaTest`

### 4.1. Vì sao database nhúng có thể gây kết quả sai lệch?

Với database nhúng như H2, nhiều repository query chạy tốt, nhưng PostgreSQL production có thể khác về:

- Kiểu dữ liệu: `JSONB`, `UUID`, arrays, enum, timestamp và timezone.
- SQL dialect, hàm, toán tử, query native và behavior của pagination.
- Collation, case sensitivity và order/null behavior.
- Constraint, index, transaction isolation, locking và deadlock.
- Trigger, sequence, generated columns hoặc behavior của migration.

H2 có thể hữu ích để nhận feedback nhanh, nhưng **không được xem là phép thay thế hoàn hảo PostgreSQL** nếu mục tiêu là compatibility với PostgreSQL.

### 4.2. Ngăn tự động thay datasource test

Khi muốn Testcontainers PostgreSQL là database duy nhất cho slice, dùng:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class OrderRepositoryPostgresTest {
    // ...
}
~~~

`replace = NONE` yêu cầu không thay `DataSource` đang được auto-configured bằng một embedded test datasource. Cần **cấp connection details thật**; annotation này một mình không khởi động PostgreSQL.

Hành vi database replacement mặc định có thể khác giữa các phiên bản Spring Boot và theo nguồn datasource (test-created/production configuration). `Replace.NONE` làm ý định dùng PostgreSQL rõ ràng và dễ review hơn.

### 4.3. Một cấu hình Testcontainers do Spring Boot quản lý

Với **Spring Boot 3.1+** có dependency `spring-boot-testcontainers` và Testcontainers modules tương thích, có thể tạo test configuration:

~~~java
package com.example.shop.testsupport;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
public class PostgresTestConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

`@ServiceConnection` cung cấp `ConnectionDetails` để datasource được cấu hình từ container cho các cơ chế hỗ trợ. Container bean có lifecycle gắn với Spring application context của test, giúp giảm nguy cơ JUnit dừng container quá sớm khi context được cache qua lớp khác.

Với Spring Boot/JUnit phiên bản khác có thể dùng static `@Container` và `@DynamicPropertySource`; khi đó phải hiểu rõ **lifecycle của container so với Spring TestContext cache**.

### 4.4. Ví dụ JPA test đầy đủ theo phạm vi repository

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.testsupport.PostgresTestConfig;
import java.util.UUID;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresTestConfig.class)
class OrderRepositoryIT {

    @Autowired OrderRepository orders;
    @Autowired EntityManager entityManager;

    @Test
    void findsOrderByUniqueBusinessKey() {
        String key = "order-" + UUID.randomUUID();
        orders.save(new OrderEntity(key, "CREATED"));

        // Buộc JPA gửi SQL, tránh chỉ kiểm tra đối tượng trong context.
        entityManager.flush();
        entityManager.clear();

        var found = orders.findByClientOrderId(key);

        assertThat(found).isPresent();
        assertThat(found.orElseThrow().getStatus()).isEqualTo("CREATED");
    }
}
~~~

**Các điều kiện để chạy ví dụ:**

- Ứng dụng có `OrderEntity`, `OrderRepository` và schema phù hợp.
- PostgreSQL container runtime, driver, Testcontainers PostgreSQL, JUnit và Spring Boot Test có sẵn.
- DataSource trỏ tới PostgreSQL Testcontainers thông qua service connection.
- Migration hoặc cơ chế schema initialization phù hợp được bật.
- Test và entity đặt trong package mà Spring Boot có thể xác định cấu hình gốc và scan đúng repository/entity.

**Điều được chứng minh:** JPA mapping, SQL persistence và derived query hoạt động với PostgreSQL thật trong phạm vi transaction của slice.

**Điều chưa được chứng minh:** order đã commit sau khi method test kết thúc; `@DataJpaTest` mặc định rollback. Cũng chưa chứng minh controller, service orchestration hoặc Kafka broker đã hoạt động.

### 4.5. Kiểm tra database constraint với flush

~~~java
@Test
void rejectsDuplicateClientOrderId() {
    String key = "duplicate-" + UUID.randomUUID();

    orders.saveAndFlush(new OrderEntity(key, "CREATED"));

    assertThatThrownBy(() ->
        orders.saveAndFlush(new OrderEntity(key, "CREATED"))
    ).isInstanceOf(DataIntegrityViolationException.class);
}
~~~

Ví dụ cần các static imports AssertJ và import exception `org.springframework.dao.DataIntegrityViolationException`. Loại exception chính xác phụ thuộc đường dịch exception của JPA/Spring và loại constraint; có thể gặp wrapper khác nếu thao tác không đi qua Spring repository abstraction.

**Quan trọng:** sau SQL constraint violation trên PostgreSQL, transaction hiện tại có thể ở trạng thái aborted. Đừng tiếp tục thực hiện các query/assertion trong **cùng transaction đã lỗi** như thể nó còn hoạt động bình thường. Tách negative case ra test riêng, cho transaction rollback, hoặc xử lý transaction boundary có chủ đích khi cần quan sát state sau lỗi.

## 5. `@JdbcTest`: tập trung vào JDBC infrastructure

`@JdbcTest` là slice cho **JDBC-oriented tests**, tập trung vào infrastructure như:

- `DataSource` và connection management.
- `JdbcTemplate`, `NamedParameterJdbcTemplate` khi auto-configuration/dependency phù hợp.
- JDBC transaction infrastructure.
- Các thành phần database initialization/migration theo những auto-configurations và dependencies hỗ trợ.
- Test-managed transaction mặc định rollback, giống nhiều data slice tests.

Nó **không mặc nhiên component-scan toàn bộ `@Service`, `@Controller` hoặc các custom repository/application beans của ứng dụng**.

### 5.1. `@JdbcTest` không phải `@DataJdbcTest`

Đây là điểm phân biệt rất quan trọng:

| Annotation | Tập trung vào | Khi nào phù hợp |
| --- | --- | --- |
| `@JdbcTest` | Hạ tầng JDBC, `JdbcTemplate`, câu SQL và mã JDBC được import tường minh | Kiểm tra SQL/query bằng template hoặc DAO JDBC tự viết |
| `@DataJdbcTest` | Spring Data JDBC repositories và mapping theo Spring Data JDBC | Ứng dụng dùng Spring Data JDBC repository abstraction |
| `@DataJpaTest` | JPA/Hibernate, entity, repository Spring Data JPA | Ứng dụng dùng JPA |
| `@SpringBootTest` | Application context rộng/full theo configuration | Cần nhiều tầng application tương tác thật |

Nếu ứng dụng sử dụng `JpaRepository`, thường chọn `@DataJpaTest`. Nếu dùng `JdbcTemplate` và custom DAO, `@JdbcTest` phù hợp. Nếu dùng `CrudRepository` thuộc Spring Data JDBC, cân nhắc `@DataJdbcTest` thay vì mong `@JdbcTest` tự cấu hình toàn bộ repository infrastructure.

### 5.2. Ví dụ test SQL trực tiếp bằng `JdbcTemplate`

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.testsupport.PostgresTestConfig;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.jdbc.JdbcTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;

@JdbcTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import(PostgresTestConfig.class)
class OrderQueryJdbcIT {

    @Autowired JdbcTemplate jdbc;

    @Test
    void findsOrderByBusinessKey() {
        String id = "jdbc-" + UUID.randomUUID();

        jdbc.update(
                """
                INSERT INTO orders(client_order_id, status)
                VALUES (?, ?)
                """,
                id, "PENDING");

        String status = jdbc.queryForObject(
                """
                SELECT status FROM orders WHERE client_order_id = ?
                """,
                String.class, id);

        assertThat(status).isEqualTo("PENDING");
    }
}
~~~

Đây là code dành cho schema tối giản; bảng thật có thể yêu cầu thêm các cột `NOT NULL`, foreign keys hoặc audit fields. `@JdbcTest` không tạo bảng `orders` chỉ vì câu SQL có tên bảng đó; phải chạy schema migration hoặc setup được thiết kế phù hợp.

Đối với `JdbcTemplate`, lệnh `update` thường gửi statement tới database ngay; tuy nhiên trong test-managed transaction, dữ liệu được ghi vẫn **chưa chắc đã commit** và mặc định được rollback sau phương thức.

### 5.3. Kiểm tra custom JDBC repository

Giả sử production có một class đọc dữ liệu bằng JDBC:

~~~java
package com.example.shop.ordering;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderLookupJdbcRepository {

    private final JdbcTemplate jdbc;

    public OrderLookupJdbcRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public String findStatus(String clientOrderId) {
        return jdbc.queryForObject(
                "SELECT status FROM orders WHERE client_order_id = ?",
                String.class, clientOrderId);
    }
}
~~~

Nếu `@JdbcTest` không scan tự động custom component này, **import có chủ đích**:

~~~java
@JdbcTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Import({PostgresTestConfig.class, OrderLookupJdbcRepository.class})
class OrderLookupJdbcRepositoryIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderLookupJdbcRepository repository;

    @Test
    void returnsStatusFromDatabase() {
        String key = "jdbc-repo-" + UUID.randomUUID();

        jdbc.update(
                "INSERT INTO orders(client_order_id, status) VALUES (?, ?)",
                key, "CREATED");

        assertThat(repository.findStatus(key)).isEqualTo("CREATED");
    }
}
~~~

Ví dụ này cần import `@Test`, `@Autowired`, AssertJ và các annotation theo phần trước. Mục tiêu của `@Import` là bổ sung **đúng custom DAO đang được thử**, không import toàn bộ application services vào slice một cách vô thức.

### 5.4. Khi nào nên test JDBC ở PostgreSQL thật?

Đặc biệt cần PostgreSQL nếu SQL sử dụng:

- `INSERT ... ON CONFLICT` hoặc `RETURNING`.
- `FOR UPDATE SKIP LOCKED`, transaction locking và queue polling.
- PostgreSQL JSONB operators, arrays, native UUID.
- Index hoặc collation ảnh hưởng query plan/ordering.
- Constraint/transaction semantics mà database nhúng có thể mô phỏng khác.

Test `JdbcTemplate` bằng H2 có thể hữu ích cho câu SQL đơn giản, nhưng không chứng minh các đặc tính này tương thích với PostgreSQL production.

## 6. So sánh chi tiết JPA slice và JDBC slice

| Tiêu chí | `@DataJpaTest` | `@JdbcTest` |
| --- | --- | --- |
| Điểm kích hoạt thường gặp | `JpaRepository` / `EntityManager` | `JdbcTemplate` / DAO JDBC |
| ORM mapping | Có JPA/Hibernate khi dependencies phù hợp | Không tự cung cấp JPA entity mapping |
| Spring Data JPA repository | Được tập trung cấu hình/scan | Không phải mục tiêu |
| Spring Data JDBC repository | Không phải mục tiêu | Không tự thay `@DataJdbcTest` |
| Native SQL | Có thể qua JPA query | Trực tiếp qua JDBC |
| Flush/persistence context | Quan trọng để test phản ánh SQL thật | Không có JPA persistence context |
| Transaction rollback mặc định | Có | Có |
| Database nhúng theo mặc định | Thường được tự cấu hình/thay thế nếu khả dụng | Thường được tự cấu hình/thay thế nếu khả dụng |
| PostgreSQL Testcontainers | Cấu hình được, dùng `Replace.NONE` khi cần | Cấu hình được, dùng `Replace.NONE` khi cần |
| Controller, MVC filters | Không được tải như full app mặc định | Không được tải như full app mặc định |
| Application services | Không mặc định full scan | Không mặc định full scan |
| Kafka/HTTP external client | Không mặc định | Không mặc định |
| Phù hợp bảo vệ | Entity mapping, JPA query, schema/constraint | Câu SQL, row mapping, JDBC query/update |

Điều quan trọng không phải “annotation nào mạnh hơn”. Cần chọn annotation phản ánh **persistence abstraction đang được ứng dụng sử dụng**.

## 7. Hạn chế lớn nhất: slice không chạy toàn bộ application behavior

### 7.1. Repository xanh chưa chứng minh service orchestration

Giả sử ứng dụng:

~~~mermaid
sequenceDiagram
    participant C as HTTP Client
    participant API as Order Controller
    participant S as Order Service
    participant R as JPA Repository
    participant DB as PostgreSQL
    participant O as Outbox Publisher
    participant K as Kafka

    C->>API: POST /orders
    API->>S: createOrder()
    S->>R: save(order)
    R->>DB: INSERT order
    S->>DB: INSERT outbox (same tx)
    API-->>C: 201 Created
    O->>DB: Read outbox
    O->>K: Publish OrderCreated
~~~

Một `@DataJpaTest` kiểm tra `save(order)` và `findById` có thể pass, nhưng:

- Controller có thể dùng URL hoặc JSON mapping sai.
- Validation/security có thể chặn request hợp lệ.
- Service có thể quên ghi outbox.
- `@Transactional` có thể đặt sai ranh giới khiến order và outbox commit không nguyên tử.
- Publisher có thể gửi sai topic/key/serializer.
- HTTP client ngoài có thể sai header hoặc error handling.

**Slice data không phát hiện những lỗi trên nếu thành phần tương ứng không được kích hoạt thật.**

### 7.2. Dùng `@Import(Service.class)` có biến slice thành full test không?

Không. Import thêm một application service vào `@DataJpaTest` có thể giúp kiểm tra logic service + JPA ở phạm vi hẹp, nhưng:

- Controller, web server, MVC security và messaging vẫn chưa tự xuất hiện.
- Service có thể phụ thuộc các bean khác chưa có trong slice.
- Nếu phải import nhiều service/client/mock để “lắp” cả ứng dụng, thiết kế đang đi ngược mục tiêu slice.

Khi muốn bảo vệ hành vi thật xuyên nhiều tầng, `@SpringBootTest` với dependency thật tối thiểu liên quan là lựa chọn dễ hiểu hơn.

### 7.3. Đừng cho rằng rollback mặc định chứng minh atomic commit

Một slice test:

~~~java
@DataJpaTest
class OrderRepositoryTest {

    @Test
    void savesOrder() {
        repository.save(order);
        assertThat(repository.findById(order.getId())).isPresent();
    }
}
~~~

thường chạy trong một **test-managed transaction** rồi rollback. Trạng thái đọc trong cùng transaction có thể thấy pending changes; không chứng minh API đã commit hoặc order tồn tại qua kết nối độc lập.

Nếu mục tiêu là chứng minh service transaction vừa lưu order vừa ghi outbox và rollback khi outbox insert lỗi, hãy kiểm tra transaction boundary thực với PostgreSQL thật. Tránh bọc toàn bộ test trong `@Transactional` nếu điều đó làm bài test tham gia cùng transaction cần chứng minh commit. Sử dụng fixture, lỗi có kiểm soát và quan sát kết quả **sau** transaction phù hợp.

### 7.4. Dữ liệu từ consumer ở thread khác

`@DataJpaTest` và `@JdbcTest` mặc định rollback transaction test nhưng không bao trùm Kafka consumer hoặc HTTP server chạy ở thread/process khác. Nếu setup dữ liệu trong test transaction chưa commit rồi publish event, consumer có thể không thấy order fixture.

Ví dụ cần xét:

~~~text
Test transaction:
  INSERT order PENDING (chưa commit)
  ↓
Publish PaymentCaptured
  ↓
Kafka listener transaction khác:
  SELECT order → không thấy row
  ↓
Test rollback
~~~

Muốn kiểm tra consumer: fixture phải được commit trước khi event được gửi, listener và broker thật phải được đưa vào test context phù hợp, và assertion cần chờ trạng thái nghiệp vụ cuối.

## 8. Cách xác định có thật đang dùng database mong muốn

### 8.1. Khi H2 “vô tình” thay PostgreSQL

Một project có H2 test dependency, production PostgreSQL datasource và class:

~~~java
@DataJpaTest
class OrderRepositoryTest {
    // Không chỉ định datasource.
}
~~~

Tùy cấu hình auto replacement của phiên bản Spring Boot và classpath, slice có thể kết nối tới H2. Test pass lúc đó **không chứng minh** PostgreSQL migration/constraint/dialect hoạt động.

Để chủ động kiểm tra:

1. Khai báo Testcontainers PostgreSQL hoặc datasource test PostgreSQL thật.
2. Dùng `@AutoConfigureTestDatabase(replace = NONE)` nếu cần giữ datasource.
3. Quan sát JDBC URL/driver/database product name trong log hoặc test probe an toàn.
4. Đảm bảo migration/schema được tạo theo cách ứng dụng thực sử dụng.
5. Tránh tạo bảng bằng một DDL riêng có khác biệt so với production mà không giải thích.

### 8.2. Một assertion phụ để nhận diện database product

~~~java
@Autowired DataSource dataSource;

@Test
void usesPostgresForDialectSensitiveQueries() throws Exception {
    try (var connection = dataSource.getConnection()) {
        assertThat(connection.getMetaData().getDatabaseProductName())
                .containsIgnoringCase("PostgreSQL");
    }
}
~~~

Đây là một **sanity check** hỗ trợ chẩn đoán, không thay thế assertion nghiệp vụ về query/constraint. Dùng nó khi test thực sự phụ thuộc PostgreSQL behavior; không cần lặp ở mọi method.

### 8.3. Migration và Hibernate DDL không phải một việc

- Hibernate `ddl-auto=create` hoặc `create-drop` dựng schema từ entity mapping cho test, có thể che lỗi migration.
- Flyway/Liquibase migrations mô tả thay đổi schema của ứng dụng cần triển khai.
- `ddl-auto=validate` có thể giúp phát hiện lệch entity/schema khi migration đã chạy, nếu được cấu hình thích hợp.
- Một số test slice auto-configuration có hỗ trợ migration theo dependencies; phải xác minh version và properties của dự án thật.

Nếu yêu cầu cần bảo vệ là “migrations deploy được trên PostgreSQL sạch”, cần bài test chạy migration thật trong database sạch. Một slice JPA chỉ sử dụng DDL tự động từ entity không đủ chứng minh yêu cầu đó.

## 9. Transaction, flush và các lỗi “test xanh sai”

### 9.1. Flush chưa phải commit

~~~text
JPA save()
    ↓
Entity tồn tại trong persistence context
    ↓
flush() → SQL được gửi trong transaction
    ↓
clear() → cache cấp 1 của EntityManager được xóa
    ↓
query() → truy cập DB trong cùng transaction
    ↓
JUnit method kết thúc
    ↓
Test-managed transaction rollback (mặc định)
~~~

Flush/clear giúp kiểm tra SQL và mapping thay vì chỉ các object trong bộ nhớ, nhưng **không biến một test rollback thành test commit**.

### 9.2. Lazy loading có thể làm test đánh giá sai

Khi test chạy trong transaction và persistence context luôn mở, code có thể truy cập lazy association thành công. Trong HTTP API production, khi transaction/session đã kết thúc, truy cập lazy association ở tầng serialization có thể thất bại hoặc gây query ngoài ý muốn tùy cấu hình.

JPA slice phù hợp để kiểm tra mapping/fetch plan, nhưng không tự xác minh JSON serialization của controller và tình huống transaction scope ở web layer. Nếu rủi ro thuộc API response, cần test kích hoạt API với transaction boundary tương đương production.

### 9.3. Constraint chỉ được kiểm tra khi DB thực thi SQL

Một test chỉ gọi `repository.save` mà không flush có thể chưa gây violation tại điểm assert. Khi kiểm tra constraint:

- Đưa test qua repository/`EntityManager` thật.
- Sử dụng `flush` hoặc `saveAndFlush` khi appropriate.
- Với PostgreSQL thật, xác minh unique/foreign key/check constraint theo yêu cầu.
- Đối với lỗi trong transaction, không tiếp tục query trong transaction đã aborted.
- Đảm bảo cleanup/rollback sau negative scenario.

### 9.4. Transaction propagation của service có thể cần full test

Nếu production service dùng nhiều transaction propagation, `REQUIRES_NEW`, external calls hoặc outbox, test slice tự bọc một transaction từ JUnit có thể thay đổi kết quả quan sát. Cân nhắc chạy `@SpringBootTest`, gọi service thật và quan sát bằng connection/transaction độc lập sau operation.

Không mặc định cho rằng “test dùng PostgreSQL thật” nghĩa là “test có transaction topology giống production”.

## 10. Quản lý Testcontainers, context cache và fixture

### 10.1. Context và container có vòng đời khác nhau

Với JUnit 5:

- Instance field `@Container` thường được quản lý theo test method.
- Static field `@Container` thường được quản lý theo test class.
- Spring TestContext có thể cache application context để dùng qua nhiều class.

Nếu một container bị dừng sau class A nhưng Spring context chứa datasource cũ được reuse bởi class B, test B có thể gặp `Connection refused`. Không dùng sleep để khắc phục container đã stop; cần đồng bộ lifecycle.

**Giải pháp tham khảo:**

- Dùng container bean trong `@TestConfiguration` với `@ServiceConnection` để gắn với Spring context khi framework hỗ trợ.
- Hoặc dùng singleton per-JVM sống đủ lâu nếu chọn `@DynamicPropertySource` manual.
- Nếu thực sự cần container khác cho mỗi lớp, đảm bảo Spring context không reuse sai datasource cũ, chấp nhận chi phí load thêm.
- Chỉ tạo dependency mà test slice cần; `@DataJpaTest` không cần Kafka nếu chỉ kiểm tra repository.

### 10.2. Dữ liệu test phải độc lập

Ngay cả khi các lớp reuse cùng PostgreSQL container, mỗi test cần ID riêng:

~~~java
String clientOrderId = UUID.randomUUID().toString();
~~~

Assertion theo ID:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE client_order_id = ?;
~~~

Không dùng `SELECT COUNT(*) FROM orders` làm bằng chứng một request vừa tạo order, vì dữ liệu có thể thuộc test khác.

Với `@DataJpaTest` hoặc `@JdbcTest` rollback mặc định, fixture trong cùng test transaction có thể tự được hoàn tác. Nhưng nếu test tắt transaction, gọi `REQUIRES_NEW` hoặc có background work, cần cleanup theo quyền sở hữu. Không `TRUNCATE` schema dùng chung khi các test chạy song song.

### 10.3. `@Sql` và fixture

`@Sql` có thể nạp dữ liệu tham chiếu hoặc fixture phục vụ repository test, nhưng cần:

- Phân biệt seed dùng chung bất biến với dữ liệu riêng của từng scenario.
- Hiểu thời điểm thực thi script, transaction semantics và cleanup.
- Không để nhiều test thay đổi cùng một row tham chiếu.
- Với consumer/server khác thread, commit fixture trước khi phát event/request nếu cần.

Tạo fixture tối thiểu theo yêu cầu test, không import cả database dump khó kiểm soát.

### 10.4. Spring TestContext cache vẫn hữu ích cho slices

Hai lớp `@DataJpaTest` có cấu hình tương thích có thể reuse context. Nhưng khác `@ActiveProfiles`, `@TestPropertySource`, bean override, `@Import` hoặc dynamic property methods có thể tạo cache key khác. Đừng tùy tiện thêm cấu hình riêng mỗi class vì sẽ làm suite khởi động lại nhiều context.

`@DirtiesContext` đóng/loại context khỏi cache khi cần, nhưng **không xóa dữ liệu database** trong container sống độc lập. Không dùng annotation đó như cơ chế cleanup mặc định.

## 11. Chiến lược nhiều cấp test: slice bảo vệ gì và full integration bảo vệ gì?

Một bộ test đáng tin cho ứng dụng đặt hàng nên có nhiều lớp mục tiêu:

| Rủi ro | Test phù hợp | Bằng chứng cần quan sát |
| --- | --- | --- |
| JPA mapping của `OrderEntity` sai | `@DataJpaTest` + PostgreSQL | Save, flush, clear, reload và field mapping |
| Derived query lọc sai trạng thái | `@DataJpaTest` | Dữ liệu fixture có nhiều status, query đúng subset |
| SQL JDBC dùng `ON CONFLICT` sai | `@JdbcTest` + PostgreSQL | Upsert thực, constraint và kết quả row |
| Spring Data JDBC repository mapping sai | `@DataJdbcTest` + PostgreSQL | Repository save/load behavior |
| Controller validation sai | `@WebMvcTest` hoặc HTTP API IT | Status/body/error contract |
| Service ghi order/outbox không nguyên tử | `@SpringBootTest` + PostgreSQL | Cả hai commit hoặc đều rollback |
| Kafka producer serialize sai payload | Context có producer + Kafka thật | Record đọc được từ broker |
| Kafka consumer xử lý trùng event | Context consumer + Kafka + PostgreSQL | Một tác động theo `eventId` sau hai delivery |
| HTTP shipping client sai headers | HTTP client thật + stub server | Captured request đúng path/header/body |
| Migrations không chạy trên schema sạch | Test migration với PostgreSQL sạch | Schema version, bảng/index đúng |

**Một bài test không cần làm hết mọi thứ.** Dùng slice cho ranh giới persistence, và dùng full integration test cho những tương tác đa tầng mà slice không chứa.

### 11.1. Ví dụ luồng chia rủi ro

Giả sử requirement:

> Khi client tạo đơn hợp lệ, hệ thống tạo một order, ghi outbox event trong cùng transaction; nếu outbox ghi lỗi thì không lưu order.

Thiết kế test:

1. `OrderRepositoryIT` (`@DataJpaTest`): lưu/query order trên PostgreSQL thật, kiểm tra unique key.
2. `OutboxJdbcIT` (`@JdbcTest`): kiểm tra SQL outbox hoặc locking query khi sử dụng JDBC.
3. `CreateOrderApiIT` (`@SpringBootTest`): gọi `POST /api/orders`, kiểm tra order và outbox sau operation.
4. `CreateOrderRollbackIT` (`@SpringBootTest`): gây lỗi outbox có kiểm soát, assert cả order/outbox không còn sau rollback.
5. `OutboxPublisherIT`: kích hoạt publisher qua Kafka thật và kiểm tra message trên broker.

Tách như vậy giúp test fail có thể định vị và giảm chi phí: repository tests không phải chờ Kafka, còn messaging tests vẫn giữ ranh giới thật cần bảo vệ.

## 12. Khi nào tuyệt đối không nên dùng slice thay full integration test?

Không nên dùng `@DataJpaTest` hoặc `@JdbcTest` làm bằng chứng duy nhất khi yêu cầu xoay quanh:

- **HTTP API contract:** URL, JSON, filters, security và validation.
- **Application transaction orchestration:** nhiều repository trong một service transaction, compensation và rollback xuyên nhiều thao tác.
- **Messaging:** publisher/consumer, topic/key/serializer, retry và duplicate delivery.
- **HTTP client ngoài:** request mapping, headers, timeout và xử lý response thực.
- **Security context:** phân quyền và tenant boundaries của request thực.
- **Sự kiện bất đồng bộ:** background job/consumer cần fixture đã commit và polling theo state cuối.
- **Lifecycle/health/readiness:** ứng dụng có thể khởi động đầy đủ và dependency cần thiết ready.
- **Spring bean wiring ở full app:** configuration của những bean bị loại khỏi slice.

Có thể import một hoặc hai class để kiểm tra mã persistence phức tạp, nhưng không ép một slice trở thành full context trá hình bằng hàng loạt `@Import` và mock các dependency cần kiểm chứng.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `@DataJpaTest` báo không tìm thấy `OrderService` | Service không thuộc JPA slice mặc định | Test repository trực tiếp hoặc chuyển sang `@SpringBootTest` nếu cần service |
| `@JdbcTest` không inject custom DAO | Slice không scan bean tùy chỉnh | `@Import(CustomDao.class)` có chủ đích |
| `@JdbcTest` không có Spring Data JDBC repository | Nhầm `@JdbcTest` với `@DataJdbcTest` | Dùng slice Spring Data JDBC phù hợp |
| Test JPA pass nhưng production PostgreSQL fail | Đang dùng H2/embedded DB hoặc schema khác | Testcontainers PostgreSQL + `Replace.NONE` |
| Không thấy SQL unique violation sau `save` | JPA chưa flush | `flush`/`saveAndFlush` trong negative case |
| PostgreSQL báo transaction aborted sau constraint violation | Test tiếp tục query trong transaction đã lỗi | Rollback/đổi transaction, tách scenario |
| `relation orders does not exist` | Migration/schema chưa chạy hoặc sai schema | Kiểm tra Flyway/Liquibase logs, search_path, datasource |
| Test pass dù order chưa commit | Cùng test-managed transaction và persistence context | Quan sát sau transaction, dùng test scope đúng |
| Repository bean không được scan | Entity/repository package khác boot root configuration | Kiểm tra `@EntityScan`/repository config nếu thực sự cần, test bootstrap |
| Slice start chậm bất thường | Nhiều imports, khác cache keys, container restart | Kiểm tra context cache logs và vòng đời container |
| Test class B bị connection refused sau A | Spring context cache trỏ tới container đã stop | Đồng bộ lifecycle container/context |
| Test này đọc order của test khác | Fixture dùng ID chung hoặc query quá rộng | UUID/correlation riêng, query theo test ID |
| Tắt rollback mà không cleanup | Dữ liệu tích tụ giữa tests | Cleanup theo ID/schema hoặc container riêng |

### 13.1. Khi gặp lỗi khởi tạo context

Kiểm tra lần lượt:

1. Test dùng annotation nào: `@DataJpaTest`, `@JdbcTest` hay `@SpringBootTest`?
2. Bean bị thiếu có **thuộc slice đó** không? Nếu không, việc thiếu có thể đúng thiết kế.
3. DataSource thật đang trỏ đến H2 hay PostgreSQL?
4. Schema migration/DDL có được áp dụng trên datasource đang dùng?
5. Có `@Import` hoặc `@MockitoBean` làm thay đổi context ngoài ý muốn không?
6. Testcontainer có được start và còn sống khi context dùng nó không?
7. Transaction đang do JUnit/Spring TestContext hay service quản lý?
8. Bài test đang assert SQL thật, state đã commit hay chỉ object trong persistence context?

Không tăng timeout trước khi biết nguyên nhân: thiếu bean do slice scope sẽ không tự xuất hiện chỉ vì đợi lâu hơn.

## 14. Thực hành chọn slice cho từng ca test

### Tình huống A — Derived query và lazy association

Cần kiểm tra `OrderRepository.findByCustomerIdAndStatus(...)` và ánh xạ `Order.items`.

**Đề xuất:** `@DataJpaTest` + PostgreSQL thật khi query/fetch strategy phụ thuộc database. Tạo hai khách hàng, nhiều trạng thái, flush/clear rồi query. Kiểm tra collection/fetch theo hợp đồng JPA. Nếu mục tiêu còn có JSON API trả order items, thêm API test riêng vì slice không xác nhận serialization và web transaction boundary.

### Tình huống B — SQL poll outbox bằng `SKIP LOCKED`

DAO dùng `JdbcTemplate` thực thi:

~~~sql
SELECT id, aggregate_key
FROM outbox_events
WHERE published_at IS NULL
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED
LIMIT ?;
~~~

**Đề xuất:** `@JdbcTest` + PostgreSQL Testcontainers; import DAO và thiết lập fixture có nhiều record. Nếu cần chứng minh concurrent workers không lấy cùng record, dùng các kết nối/transaction riêng với đồng bộ rõ ràng. H2 không phải oracle đáng tin cho PostgreSQL-specific lock semantics.

### Tình huống C — Consumer chuyển đơn sang PAID

Kafka listener nhận `PaymentCaptured` rồi gọi service và repository cập nhật order. Cần retry và idempotency.

**Đề xuất:** test có Kafka + PostgreSQL thật và Spring listener/service đầy đủ. Fixture order đã commit trước khi publish, mỗi test dùng `eventId` riêng, chờ database state bằng Awaitility với deadline. `@DataJpaTest` không khởi động consumer mặc định, nên không thể dùng nó như bằng chứng kết nối Kafka hoạt động.

### Tình huống D — Kiểm tra schema migration

Dự án dùng Flyway, migration thêm unique index và enum type. Không muốn H2 che lỗi.

**Đề xuất:** PostgreSQL mới, chạy Flyway như trong ứng dụng, xác minh schema/index/constraint. Có thể dùng một slice hoặc test bootstrap phù hợp để khởi tạo migration, nhưng **đừng** để Hibernate tự sinh schema thay migration trong khi tuyên bố đã test migration.

## 15. Bài tập thực hành

### Bài 1 — Chọn đúng annotation

Một DAO sử dụng `NamedParameterJdbcTemplate` để lấy danh sách đơn hàng chờ xử lý. Một repository khác mở rộng `JpaRepository`. Một test thứ ba gọi `POST /api/orders` rồi kiểm tra outbox.

**Câu hỏi:** annotation nào phù hợp với từng bài? Giải thích boundary.

**Gợi ý:** DAO JDBC → `@JdbcTest`, JPA repository → `@DataJpaTest`, API + service + outbox → `@SpringBootTest` và PostgreSQL thật. Không dùng một slice cho tất cả chỉ vì chúng cùng truy cập database.

### Bài 2 — Test JPA xanh nhưng constraint không bị kiểm tra

Đoạn test:

~~~java
repository.save(new OrderEntity("same-id", "CREATED"));
repository.save(new OrderEntity("same-id", "CREATED"));
assertThat(repository.count()).isEqualTo(2);
~~~

**Câu hỏi:** tại sao điều này chưa đáng tin để kiểm tra unique constraint và cách sửa?

**Gợi ý:** JPA có thể trì hoãn SQL tới flush; ID generation cũng ảnh hưởng thời điểm insert. Dùng PostgreSQL thật, flush sau insert đầu và bắt exception ở flush/second save, không query tiếp trong transaction đã bị abort.

### Bài 3 — `@JdbcTest` thiếu repository

Một dự án dùng Spring Data JDBC `CrudRepository`. Test `@JdbcTest` báo không có repository bean.

**Câu hỏi:** nên import bean thủ công hay đổi annotation?

**Gợi ý:** nếu đang muốn test Spring Data JDBC repository infrastructure, cân nhắc `@DataJdbcTest`. `@JdbcTest` hợp với `JdbcTemplate` hoặc DAO JDBC được import; không tự có full Spring Data JDBC setup.

### Bài 4 — Database nhúng che lỗi native SQL

Query sử dụng PostgreSQL `jsonb_path_exists`. Trong CI, `@DataJpaTest` khởi động H2 vì H2 có trên test classpath.

**Câu hỏi:** vì sao đây là sai lệch phạm vi, và thay đổi test thế nào?

**Gợi ý:** dùng PostgreSQL Testcontainers, cấu hình datasource và `@AutoConfigureTestDatabase(replace=NONE)`; xác minh connection metadata và test đúng SQL production.

### Bài 5 — Rollback của slice không chứng minh commit

Một test `@DataJpaTest` lưu order, query lại thấy row và ghi “đã chứng minh API lưu đơn thành công”.

**Câu hỏi:** kết luận nào hợp lệ, kết luận nào vượt phạm vi?

**Gợi ý:** hợp lệ: JPA repository/persistence behavior trong test transaction hoạt động. Vượt phạm vi: HTTP API, service transaction, commit xuyên request hoặc outbox Kafka. Cần test ở ranh giới thích hợp và quan sát sau transaction.

### Bài 6 — Cô lập fixture khi nhiều lớp chia PostgreSQL

Hai lớp JPA IT cùng dùng PostgreSQL container per-JVM. Cả hai insert `clientOrderId = "ORDER-001"` và dọn bảng bằng `TRUNCATE` trong `@AfterEach`.

**Câu hỏi:** vì sao chạy song song có thể flaky? Sửa thế nào?

**Gợi ý:** dùng UUID riêng mỗi test, query/delete theo ownership; tránh truncate chung, hoặc tách schema/container nếu một test thay đổi schema toàn cục.

## 16. Checklist trước khi chấp nhận data slice test

- [ ] Đã chọn annotation theo persistence abstraction thật: JPA, JDBC template hay Spring Data JDBC.
- [ ] Biết những bean được tải và những bean bị loại khỏi test slice.
- [ ] Mục tiêu test chỉ nằm trong ranh giới persistence được kích hoạt.
- [ ] Nếu phụ thuộc PostgreSQL-specific behavior, test sử dụng PostgreSQL thật.
- [ ] Không vô tình để embedded database thay datasource đang cần kiểm tra.
- [ ] Migration/schema test nhất quán với cơ chế triển khai production.
- [ ] `@DataJpaTest` kiểm tra flush/clear khi cần xác nhận SQL và mapping.
- [ ] Constraint negative case không tiếp tục dùng transaction đã bị abort.
- [ ] `@JdbcTest` chỉ import custom DAO cần kiểm tra, không import toàn bộ ứng dụng.
- [ ] Đã phân biệt `@JdbcTest` với `@DataJdbcTest`.
- [ ] Không suy ra commit thật chỉ từ một assertion trong test-managed transaction.
- [ ] Fixture có ID riêng; không đọc tổng dữ liệu của suite làm bằng chứng chính.
- [ ] Cleanup, rollback, background work và concurrency có vòng đời rõ.
- [ ] Testcontainers sống đủ lâu so với Spring context đang dùng datasource.
- [ ] Không lạm dụng `@DirtiesContext` để thay fixture cleanup.
- [ ] Khi yêu cầu thuộc API/service/messaging, có test bổ sung ngoài data slice.
- [ ] CI có báo cáo đầy đủ, nhận diện test không chạy và lỗi startup/database.
- [ ] Không tối ưu tốc độ bằng cách mock mất chính ranh giới cần bảo vệ.

## 17. Tổng kết

**`@DataJpaTest` và `@JdbcTest` giúp kiểm tra sâu ranh giới dữ liệu với Spring context thu gọn**: một bên tập trung JPA/Hibernate/repository mapping, bên kia tập trung JDBC templates và mã SQL/JDBC. Nếu ứng dụng dùng Spring Data JDBC repositories, cần phân biệt thêm `@DataJdbcTest`.

Khi test cần đặc tính PostgreSQL, hãy sử dụng Testcontainers cùng datasource configuration rõ ràng, kiểm tra migration, flush và constraint đúng thời điểm. Đồng thời hiểu rằng transaction rollback của slice và việc đọc lại một entity **không tự chứng minh** service đã commit, controller trả đúng API contract hay Kafka consumer hoạt động.

Một chiến lược integration test vững chắc kết hợp **data slices cho persistence**, **test slice chuyên biệt cho các ranh giới khác**, và **full integration tests cho luồng nghiệp vụ đa tầng**. Mỗi bài test chỉ nên tuyên bố những gì các thành phần thật và điểm quan sát của nó thực sự chứng minh; đó là cách vừa giảm chi phí CI vừa giữ độ tin cậy của bộ kiểm thử.
