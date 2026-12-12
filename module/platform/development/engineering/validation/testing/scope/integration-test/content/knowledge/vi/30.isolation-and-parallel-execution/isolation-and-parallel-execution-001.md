# Chọn phạm vi chia sẻ context, container và dữ liệu

> **Chương:** Cô lập và thực thi song song  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — học thiết kế kiểm thử tích hợp nhằm xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để giữ bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt ba phạm vi chia sẻ **Spring ApplicationContext**, **hạ tầng container** và **dữ liệu/side effect**; giải thích vì sao có thể chia sẻ một thành phần mà phải cô lập hai thành phần còn lại.
2. Chọn mức chia sẻ cho từng loại integration test theo mức **mutable state**, startup cost, tính song song và rủi ro nhiễm dữ liệu giữa các ca kiểm thử.
3. Hiểu cách Spring TestContext cache context và các điều kiện khiến `@DirtiesContext`, bean override, profile, property hoặc dynamic configuration làm tái sử dụng context kém an toàn.
4. Xây dựng chính sách vòng đời Testcontainers (theo test, theo class, theo Spring context hoặc theo CI worker), không nhầm startup/lifecycle với dữ liệu sạch.
5. Cô lập fixture PostgreSQL, Redis, Kafka, HTTP stub và asynchronous side effect bằng owner key, schema/namespace/topic/group khi phù hợp; kiểm tra đúng dữ liệu **đã commit**.
6. Cấu hình chạy song song JUnit Jupiter/Gradle có chủ đích, dùng `@ResourceLock`/`@Isolated` cho tài nguyên không thể tách, và phát hiện shared-state race.
7. Thiết kế bộ test có khả năng lặp lại trên CI: cleanup đúng ownership, timeout hữu hạn, correlation và fault diagnostics, tránh giải pháp “tắt hết parallel” khi chưa xác định lỗi.

**Thông điệp chính:** việc **tái sử dụng context**, **tái sử dụng container** và **tái sử dụng dữ liệu** là **ba quyết định độc lập**. Có thể chia sẻ context và PostgreSQL container để tăng tốc nhưng vẫn cấp bản ghi, key và schema fixture riêng cho từng test. Ngược lại, tạo context mới không đảm bảo dữ liệu sạch nếu các context cùng trỏ về một database hoặc Kafka topic dùng chung.

## 2. Một ví dụ cho thấy ba phạm vi khác nhau

Giả sử hệ thống có Spring Boot Order API, PostgreSQL, Kafka và Redis:

~~~mermaid
flowchart TD
    A[JUnit test A] --> C[Spring TestContext / ApplicationContext]
    B[JUnit test B] --> C
    C --> P[PostgreSQL Testcontainer]
    C --> K[Kafka Testcontainer]
    C --> R[Redis Testcontainer]
    A --> DA[Fixture A - requestKey A, eventId A]
    B --> DB[Fixture B - requestKey B, eventId B]
    DA --> P
    DB --> P
~~~

Nếu cả hai test cùng dùng `request_key='it-order'`, test B có thể đụng unique constraint từ test A; nếu consumer đọc record của test A mà test B kiểm tra `count(*) > 0`, test B có thể PASS giả. Cả hai hiện tượng xảy ra dù Spring context chỉ được khởi tạo một lần và container khỏe.

Có ba câu hỏi khác nhau:

- **Context:** các test có thể dùng cùng hệ bean, property, `DataSource`, listener, clock, cache và client configuration không?
- **Container:** các test có thể dùng cùng server process PostgreSQL/Kafka/Redis để tiết kiệm startup không?
- **Dữ liệu:** hai test có thể cùng nhìn, cập nhật, xóa một row/key/topic/offset/state không?

Với nhiều suite integration: **chia sẻ application context có cấu hình bất biến; chia sẻ container đã chạy; cô lập mọi dữ liệu ghi được theo từng scenario** là lựa chọn cơ bản hiệu quả. Đây không phải quy tắc tuyệt đối cho những bài test đổi transaction isolation, migration, fault injection vào container hay consumer-group offsets.

### 2.1. Một bảng quyết định trực quan

| Trục | Có thể chia sẻ khi | Phải cô lập hoặc khóa khi | Chi phí thường gặp |
|---|---|---|---|
| Spring `ApplicationContext` | Cùng bean graph, profile, property, clock mode; không mutate shared singleton | Test thay bean/config/profile, thay mutable singleton hoặc dùng `@DirtiesContext` | Khởi tạo Spring context, entity manager, connections, listeners |
| PostgreSQL/Kafka/Redis container | Cùng engine/version/config và mọi test có namespace riêng, không phá server | Test cần server config khác, restart, network chaos, kill broker, global reset | Docker startup, image pull, migration/health |
| Dữ liệu/fixture | Chỉ chia sẻ **reference data bất biến** và không ai được xóa/sửa | Mutable rows, keys, events, offsets, queue, balances, clock state | Tạo/cleanup fixture và thiết kế key |
| Process/JVM static state | Bất biến, thread-safe | Mutable static flags, System properties, TZ/default Locale, static fake queues | Dễ gây nhiễm chéo cả khi context khác |
| Test execution scheduler | State thread-safe và boundary rõ | Race có ý nghĩa, shared mock, resource độc quyền | Serialization một nhóm tests |

**Lưu ý:** “không có race theo quan sát một lần chạy” chưa chứng minh thread safety. Phải làm rõ **quyền sở hữu state** và thiết kế oracle có thể phát hiện lỗi khi test chạy song song.

## 3. Các lớp phạm vi: method, class, context, JVM và CI worker

Một tài nguyên có thể tồn tại ở nhiều mức:

~~~text
Pipeline / test job
  └─ CI worker / JVM process
       ├─ Spring ApplicationContext cache (có thể có nhiều contexts)
       │    ├─ singleton beans và bean-scoped caches
       │    ├─ connection pools, Kafka listeners, HTTP clients
       │    └─ Testcontainers beans nếu context sở hữu chúng
       ├─ Test class A
       │    ├─ test method A1
       │    └─ test method A2
       └─ Test class B
            ├─ test method B1
            └─ test method B2
~~~

Phạm vi “test class” **không nhất thiết bằng** phạm vi Spring context: hai class có thể dùng chung context từ cache. Phạm vi “JVM” cũng không nhất thiết bằng một Gradle invocation: `maxParallelForks` có thể chạy nhiều test worker JVM, mỗi process có static state và context cache riêng, nhưng chúng vẫn có thể cùng trỏ vào cùng database hoặc broker ngoài process.

### 3.1. Câu hỏi ownership cho từng mutable state

Hãy hỏi:

1. Ai **tạo** state?
2. Ai **được sửa** state?
3. Ai **có quyền xóa/khởi động lại**?
4. State tồn tại đến khi method, class, context, JVM hay CI job kết thúc?
5. Test khác có quan sát được state không?
6. Có **key/namespace độc nhất** hoặc lock để ngăn hai test va nhau không?
7. Nếu test fail giữa chừng, ai dọn phần còn lại?

Nếu không thể trả lời, chưa nên bật parallel cho nhóm test đó.

### 3.2. Reference data khác fixture data

Một bảng `countries` bất biến, cùng version migration, có thể được chia sẻ đọc giữa nhiều test. Nhưng `orders`, `stock`, `sessions`, `processed_events` và `outbox_events` là dữ liệu thay đổi theo scenario; phải có owner key hoặc database/schema riêng. Đừng dùng `delete from orders` không có `WHERE` để cleanup khi mọi test cùng chia sẻ DB.

## 4. Nguyên tắc quyết định: chia sẻ bất biến, cô lập biến đổi

Một cách nghĩ thực dụng là so sánh **lợi ích startup** với **chi phí phát hiện và sửa flaky**.

| Trường hợp | Context | Container | Dữ liệu | Lý do |
|---|---|---|---|---|
| Nhiều test HTTP+DB đọc/ghi row riêng | Có thể chia sẻ | Có thể chia sẻ | Per-method owner key | Khởi động nhanh, ít nhiễm chéo |
| Repository tests có schema riêng mỗi class | Có thể riêng do datasource/profile | Container chung hoặc riêng | Per-class schema | Migration/cleanup có ranh giới |
| Test thay profile/bean graph | Tách context | Có thể cùng DB/broker nếu cô lập | Theo test | Context cache không còn tương đương |
| Test restart/kill PostgreSQL | Tách context và server ownership | Container riêng cho fault test | DB riêng | Không phá test khác |
| Test Kafka consumer group rebalance | Theo listener config | Broker có thể chung | Topic/group riêng, event ID riêng | Offset/group là mutable shared state |
| Test Redis cache eviction toàn instance | Context tùy mục tiêu | Redis riêng nếu reset global | Keyspace riêng không đủ cho global eviction | Chính sách eviction tác động mọi key |
| Test production migration | Context riêng theo schema version | DB/container riêng hoặc clean database | Database schema riêng | Thay cấu trúc ảnh hưởng nhiều test |
| Test dùng HTTP mock response queue | Context có thể chung | Không phải Docker bắt buộc | Stub server/queue per-test hoặc scoped | Response queue FIFO dễ bị test khác tiêu thụ |

Không dùng một nguyên tắc “mỗi test luôn tạo container mới” cho mọi suite: chi phí sẽ cao và không nhất thiết giảm nhiễm chéo nếu tài nguyên ngoài container còn chung. Cũng không dùng “một database chung, cleanup cuối class” cho mọi test nếu có parallel writes.

### 4.1. Khi nào không thể chia sẻ container?

Các phép thử cần toàn quyền thay server, ví dụ:

- `docker stop/restart` database/broker.
- Tắt mạng container hoặc inject latency/toxiproxy vào kết nối dùng chung.
- Đổi PostgreSQL global config, schema migration phá vỡ compatibility.
- Test failover/rebalance broker hoặc Redis eviction/cold start toàn instance.
- Xóa/reset mọi Kafka topic/group hoặc Redis `FLUSHALL`.
- Chạy load test có thể ảnh hưởng deadline của test correctness khác.

Những test này cần **container riêng hoặc lock resource rất rõ**, và nên phân nhóm resilience suite chạy trên CI worker riêng.

## 5. Spring TestContext: cache context đem lại tốc độ nhưng không phải isolation

Spring TestContext có cơ chế cache `ApplicationContext` theo khóa cấu hình. Những test class có cùng effective context configuration có thể dùng lại cùng bean instances, connection pools và listener containers.

### 5.1. Các yếu tố ảnh hưởng reuse

Trong thực tế, context cache key được tạo từ nhiều phần của Spring test configuration, như:

- Classes/locations `@ContextConfiguration`.
- `@ActiveProfiles`.
- Property sources và inline test properties.
- Context initializers, parent hierarchy.
- Customizers, kể cả bean overrides của các tiện ích mock và `@DynamicPropertySource`.
- Web resource base path, tùy loại context.

Hai class đều có `@SpringBootTest` **chưa chắc** dùng cùng context: thêm `@MockitoBean`/`@MockBean` (tùy version), profile hoặc property khác có thể làm cache key khác. Ngược lại, hai class có key tương đương có thể dùng cùng singleton dù chúng nằm ở package/class khác.

### 5.2. Trạng thái singleton không tự reset giữa tests

Ví dụ:

~~~java
@Component
public class InMemoryThrottle {
    private final ConcurrentMap<String, Integer> counts =
        new ConcurrentHashMap<>();

    public void increment(String key) {
        counts.merge(key, 1, Integer::sum);
    }

    public int count(String key) {
        return counts.getOrDefault(key, 0);
    }
}
~~~

Nếu test A dùng `key="default"` và tăng counter, test B query cùng key sẽ nhìn thấy state của A khi dùng chung context. Dù map thread-safe, **test vẫn nhiễm state**. Giải pháp: per-test key, reset scoped ownership, hoặc test-specific bean/context tùy mục tiêu.

Đừng cho rằng `@BeforeEach` tạo một test class instance mới là đủ: singleton bean vẫn sống trong cached context.

### 5.3. Khi nào nên dùng `@DirtiesContext`?

`@DirtiesContext` cho Spring biết context đã “bẩn” và không nên giữ cache như cũ. Nó hữu ích khi test **thực sự thay global singleton/context-managed state** mà không có cách reset an toàn. Tuy nhiên:

- Cache eviction gây khởi tạo lại context và tài nguyên liên quan.
- Nó không tự xóa DB rows/Kafka topics/Redis keys nằm trong server ngoài context.
- Một test class khác có thể đang dùng cùng context trong parallel execution; đóng context khi test đó hoạt động có thể gây lỗi.
- Không coi nó là cách thay thế fixture cleanup.

Nếu state có thể namespace theo request ID hoặc reset trong đúng owner, ưu tiên cách đó. Với test cố ý thay context config/beans, dùng context khác hoặc `@DirtiesContext` theo lifecycle có chủ đích và tránh chạy đồng thời với class chia sẻ context.

### 5.4. Spring context cache không xuyên JVM fork

Gradle có thể tạo nhiều JVM test workers. Cache context tồn tại **trong mỗi JVM**, không phải một cache duy nhất giữa các fork. Tăng `maxParallelForks` có thể làm nhiều bản context/container cùng khởi động; ngược lại, nếu container bên ngoài JVM là một shared service, các fork lại tranh cùng dữ liệu của nó. Chọn parallelism bằng đo throughput và mức độ contention, không chỉ số CPU cores.

## 6. Testcontainers: chọn lifecycle dựa trên quyền sở hữu

Testcontainers điều khiển server process thật. Một PostgreSQL container đang chạy **không có nghĩa DB trống**, và restart Spring context **không nhất thiết restart DB**.

### 6.1. Ba kiểu lifecycle thường gặp

| Kiểu | Ví dụ | Tái sử dụng | Cảnh báo |
|---|---|---|---|
| Per-test method | Container instance/nonstatic `@Container` trong JUnit test | Ít | Chậm; setup/migration mỗi method, nhưng sạch khi process mới |
| Per-test class | `static @Container` với `@Testcontainers` | Trong class | Khi test class xong container dừng, nhưng Spring context có thể vẫn cache các client/URL |
| Per-Spring context | Container là bean trong `@TestConfiguration`, Spring quản lý lifecycle | Theo cached context | Tương thích tốt với context caching nếu cấu hình đúng, nhưng dữ liệu vẫn tồn tại qua tests |
| Per-CI worker/suite | Container shared/static harness hoặc remote service | Nhiều classes/processes tùy kiến trúc | Phải quản ownership, credentials, namespace và teardown |

### 6.2. Cấu hình container là bean của Spring context

Ví dụ minh họa Spring Boot hỗ trợ `@ServiceConnection`:

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class SharedPgITConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

~~~java
@SpringBootTest
@Import(SharedPgITConfig.class)
class OrderRepositoryIT {
    // Spring-managed container sống theo context.
}
~~~

Khi config đồng nhất, Spring có thể cache context/bean container. Nếu chạy nhiều class trong cùng cache, không dừng container thủ công trong `@AfterAll` của class A; class B có thể đang dùng các JDBC connections được cấp từ container đó.

**Version caveat:** `@ServiceConnection` và container-bean integration cần Spring Boot/Testcontainers versions tương thích, dependency `spring-boot-testcontainers` và đúng connection details. Nếu project không hỗ trợ, dùng cơ chế `@DynamicPropertySource`/container lifecycle tương ứng. Ví dụ là skeleton học tập, không thay migrations/application beans đã có trong project.

### 6.3. Cẩn trọng với static container + cached context

~~~java
@Testcontainers
@SpringBootTest
class ExampleIT {
    @Container
    static PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void register(DynamicPropertyRegistry r) {
        r.add("spring.datasource.url", db::getJdbcUrl);
        r.add("spring.datasource.username", db::getUsername);
        r.add("spring.datasource.password", db::getPassword);
    }
}
~~~

Kiểu này thường đúng cho một class. Nhưng nếu Spring cache context đã giữ `DataSource`/JDBC URL còn class container được Testcontainers JUnit extension dừng sau `@AfterAll`, một class tiếp theo tái sử dụng context có thể kết nối tới container đã dừng. **Không mặc định** @DynamicPropertySource làm cached context tự khởi động lại container; phải chọn lifecycle compatible hoặc tách/dirty context có chủ đích.

### 6.4. Reusable containers không phù hợp mặc định cho CI

Testcontainers có chế độ reusable container phục vụ một số workflow developer nếu được bật rõ ràng. Reuse qua nhiều test sessions có thể giữ database/topic/cache state cũ; nên tránh mặc định trong CI correctness suite. Nếu dùng, phải có cơ chế reset/namespace chứng minh được, tránh tự coi cleanup cuối test đủ trong trường hợp JVM bị kill.

### 6.5. Không hard-code host ports

Dùng `getJdbcUrl()`, `getBootstrapServers()`, `getHost()` và `getMappedPort(...)` tùy container; hard-code `localhost:5432` hay `9092` dễ va chạm với các job chạy song song. Khi cần expose endpoint cho application, Spring properties phải nhận **đúng địa chỉ mapped** từ container tương ứng.

## 7. Dữ liệu: đặt ownership ở nơi mutable state thực sự sống

Cô lập dữ liệu thường có nhiều lớp:

| Mức | Ví dụ PostgreSQL | Ví dụ Kafka | Ví dụ Redis | Ưu/nhược |
|---|---|---|---|---|
| Per-record/key | `request_key='it-<uuid>'` | event ID/correlation riêng | Key prefix `it:<run>:<test>:...` | Nhanh, phải lọc query đúng owner |
| Per-schema/namespace | Schema `it_case_123` | Topic + consumer group riêng | Key prefix/instance DB phù hợp | Cô lập mạnh hơn, cần provisioning |
| Per-database/container | DB/container riêng | Broker/container riêng | Redis container riêng | Cô lập lỗi/reset tốt, startup tốn |
| Shared immutable fixture | Country/currency reference data | Contract schema artifact | Constant lookup key read-only | Có thể reuse, tuyệt đối không mutate |

Không nhất thiết có một “namespace” được broker/database hỗ trợ đồng nhất. Với Kafka, topic và consumer group ID là các namespace có semantics riêng; với Redis, prefix chỉ là quy ước ứng dụng chứ **không chặn** ai khác gọi `FLUSHALL`; với PostgreSQL, schema không tự cách ly session/global setting và connection pool nếu config sai.

### 7.1. Tách fixture setup, behavior và cleanup

~~~text
Prepare: tạo fixture có ownerKey riêng, đã commit
Act:     gửi API/event qua boundary thật
Observe: đợi terminal state/transaction commit, query theo ownerKey
Assert:  kiểm tra status, dữ liệu, side effect, idempotency
Cleanup: xóa đúng child/parent rows có ownerKey; luôn sau assert
~~~

Một fixture phải được seed **trước** khi consumer/API chạy và khi cần phải commit. Không để test query row chưa commit trong một transaction riêng rồi suy rằng downstream đã xử lý xong.

### 7.2. Không dùng “test run đã xong” làm bảo đảm cleanup

Một exception trước `@AfterEach`, process kill hoặc CI cancellation có thể để lại rows/messages. Per-test namespace độc nhất giúp lần chạy sau không bị chặn bởi residue. Cleanup có thể chạy best effort; khi cần môi trường sạch tuyệt đối, dùng schema/database/container có lifecycle theo job. Không xóa broad shared state để bù cho việc không quản ownership.

## 8. Cô lập PostgreSQL: owner key, schema và database

Dữ liệu PostgreSQL có thể nhiễm chéo ngay cả khi từng test “tự cleanup”: một test khác có thể đọc hoặc cập nhật cùng row **trước khi** cleanup chạy. Với nhiều API/DB integration tests, phương án mặc định tốt là **row-level ownership** bằng key độc nhất cộng unique constraints.

### 8.1. Mỗi test có request key và aggregate riêng

~~~java
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;

class ScenarioKeys {
    String requestKey;
    UUID orderId;

    @BeforeEach
    void ownNewScenario() {
        requestKey = "it-" + UUID.randomUUID();
        orderId = UUID.randomUUID();
    }
}
~~~

Key nên được tạo trong `@BeforeEach` hoặc trong method/fixture, không dùng static mutable variable chia sẻ giữa parallel test methods. Nó phải đi qua request payload, service, outbox event và SQL assertions. Nếu hai test cùng gửi request key có nghĩa vụ idempotency riêng, mỗi test phải dùng key riêng; bài test duplicate/idempotency chủ động sẽ gửi **cùng key trong đúng một scenario**.

### 8.2. Query theo owner, không đếm toàn bảng

Sai:

~~~sql
select count(*) from orders;
delete from orders;
~~~

Nếu CI chạy hai test, một test đang chuẩn bị order thì test kia có thể xóa mất row; `count(*) = 1` cũng không xác định order thuộc ai.

Đúng hơn:

~~~sql
select id, request_key, status, total_minor_units
from orders
where request_key = :request_key;

select count(*) from event_outbox
where request_key = :request_key;
~~~

Với nhiều row liên quan, mỗi row nên lưu `request_key`, `source_event_id` hoặc FK đủ để truy từ owner. Nếu một bảng không có owner key, cleanup bằng join qua aggregate ID có scope rõ.

### 8.3. Ví dụ Spring Boot MockMvc → service → PostgreSQL

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(SharedPgITConfig.class)
class OrderApiIsolationIT {
    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private String requestKey;

    @BeforeEach
    void assignOwner() {
        requestKey = "it-order-" + UUID.randomUUID();
    }

    @Test
    void commitsOnlyRowsOfThisScenario() throws Exception {
        String json = """
            {"requestKey":"%s",
             "sku":"IT-SKU-73","quantity":2}
            """.formatted(requestKey);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isCreated());

        Long orders = jdbc.queryForObject(
            "select count(*) from orders where request_key = ?",
            Long.class, requestKey);
        Long events = jdbc.queryForObject(
            "select count(*) from event_outbox " +
            "where request_key = ?",
            Long.class, requestKey);

        assertThat(orders).isEqualTo(1L);
        assertThat(events).isEqualTo(1L);
    }

    @AfterEach
    void cleanupOwnedRows() {
        if (requestKey == null) return;
        // Giả định event_outbox tham chiếu orders.
        jdbc.update(
            "delete from event_outbox where request_key = ?",
            requestKey);
        jdbc.update(
            "delete from orders where request_key = ?",
            requestKey);
    }
}
~~~

Ví dụ gắn với một **application có sẵn**: cần controller `/orders`, migration tạo bảng `orders` và `event_outbox`, các bean phụ thuộc, và fixture SKU nếu contract cần. Nó **chưa phải file Java độc lập có thể chạy**. Không gắn `@Transactional` lên test class/method trong ví dụ này: mục tiêu là kiểm tra API service đã **commit** order/outbox qua transaction thực, sau đó JDBC query ở ranh giới riêng.

Nếu application dùng asynchronous publisher/consumer còn xử lý dữ liệu của cùng key sau HTTP response, `@AfterEach` **không được xóa ngay** trước khi đợi terminal state. Hãy chờ consumer hoàn tất hoặc dùng topic/schema isolation mạnh hơn; rollback hay cleanup trước khi side effect dừng có thể tạo ghost events hoặc false positives.

### 8.4. Fixture liên kết và thứ tự cleanup

Một order thường có:

~~~text
tenant -> customer -> orders -> order_items
                         └── event_outbox
                         └── payments
~~~

Nếu nhiều tests chia sẻ tenant/customer bất biến, đừng xóa parent này trong teardown của một scenario. Cleanup các child **thuộc đúng order/request** trước rồi mới xóa parent order. FK `ON DELETE CASCADE` có thể đơn giản hóa nhưng cũng làm phạm vi xóa rộng hơn; phải biết contract trước khi dựa vào cascade.

### 8.5. Khi nào per-row không đủ?

Per-row ownership không ngăn được:

- Test A chạy `UPDATE stock SET quantity=0 WHERE sku='shared-sku'`, test B đang dùng cùng stock row.
- Test A thay PostgreSQL `search_path`/session settings trong connection pool dùng chung.
- Test A dùng migration `ALTER TABLE` trong khi test B query bảng đó.
- Test A chạy `TRUNCATE orders CASCADE`, tác động cả dữ liệu B.
- Test A giữ advisory lock/global lock mà B cũng dùng.
- Test A thay global sequence assumptions hoặc shared reference data.

Khi thao tác vượt phạm vi row, nâng isolation lên **per-schema, per-database/container**, hoặc resource lock có phạm vi tương ứng; không chỉ đổi request key.

## 9. Transaction rollback trong JUnit không phải công cụ cách ly toàn hệ thống

Spring TestContext có thể quản lý test transaction:

~~~java
@SpringBootTest
@Transactional
class RepositorySliceIT {
    // Các thao tác repository trong test transaction
    // có thể rollback sau method.
}
~~~

Điều này có giá trị cho repository integration tests, nhưng có giới hạn:

1. Test-managed transaction thuộc **test thread**. HTTP server thực, asynchronous listener, scheduler và worker thread thường dùng transaction/connection riêng; không tự động tham gia rollback của test.
2. Với `MockMvc` chạy in-process, một phần request code có thể chạy cùng thread và tham gia test-managed transaction; vì vậy kiểm chứng “commit thật” có thể sai lệch so với deployment.
3. `REQUIRES_NEW` có thể commit độc lập với transaction bao ngoài; nó không tự rollback cùng test.
4. `@BeforeAll`/`@AfterAll` và các thao tác trước/sau transaction boundary có thể không nằm trong test transaction; phải hiểu extension lifecycle.
5. Redis, Kafka, SMTP, HTTP provider, filesystem không bị rollback cùng JDBC transaction.
6. Sau rollback, message đã publish có thể còn trong broker và consumer đã làm side effect ở DB khác.

**Nguyên tắc:** dùng rollback để giữ fixture sạch khi bài test nhằm vào query/repository; dùng committed fixture + explicit ownership/cleanup khi bài test nhằm vào **API/service/transaction + downstream side effects**.

### 9.1. Mô hình query từ một transaction độc lập

~~~text
JUnit test thread
  setup fixture -> COMMIT
  call application API
       Spring service -> transaction -> COMMIT
  query committed rows by requestKey
  assert
  cleanup own rows -> COMMIT
~~~

Đừng assert dựa trên `EntityManager` đã giữ entity cache/first-level persistence context: nó có thể phản ánh state chưa flush hoặc snapshot cũ. Dùng `JdbcTemplate` ngoài test-managed transaction, `EntityManager.clear()` khi phù hợp, hoặc một process/connection probe độc lập theo yêu cầu.

## 10. Schema-per-class hoặc database-per-worker

Khi nhiều test cùng dùng logical keys như `customer_id=1` hoặc cần migration riêng, schema-per-class có thể an toàn hơn per-row. Nhưng phải cấu hình **mọi connection** của test đi đến đúng schema.

### 10.1. PostgreSQL schema isolation không chỉ là CREATE SCHEMA

Các bước cần:

1. Tạo schema độc nhất như `it_order_api_5be2` trong một database mà test có quyền.
2. Trỏ `DataSource`/JDBC URL hoặc connection initialization đến schema đó; kiểm soát `search_path`.
3. Chạy migration cho schema đúng (Flyway/Liquibase schema config) trước khi test gửi request.
4. Bảo đảm background listeners, schedulers và async tasks dùng **cùng schema/tenant resolution**, không dùng default `public`.
5. Query và assert trong schema của mình, chờ terminal side effects.
6. Sau test, stop tasks/consumers sở hữu schema rồi mới drop schema nếu có quyền.

Nếu chỉ gọi `SET search_path` trên **một** JDBC connection, các connection khác trong pool không tự thay đổi. Nếu schema được chọn bằng `currentSchema` trong JDBC URL, context cache và DataSource configuration cần riêng cho mỗi schema; đừng thay system property global giữa parallel tests rồi trông chờ mỗi connection đọc đúng lúc.

### 10.2. Per-database và per-container

Per-database thường mạnh hơn schema nếu bài test cần quyền DDL rộng, các extensions/config khác, hoặc chức năng không hoàn toàn schema-scoped. Per-container phù hợp test server restart/crash/version/chaos. Tuy nhiên trong cả hai trường hợp, những phụ thuộc **ngoài container** (Kafka broker, Redis hoặc provider sandbox) vẫn phải được cô lập riêng.

### 10.3. Chi phí và throughput

Giả sử một Spring context cần 4 giây để startup, PostgreSQL container và migrations cần 8 giây. Tạo context+container mỗi test cho 200 ca có thể chiếm phần lớn thời gian CI; nhưng chia sẻ quá mức làm nhiều ca flaky và rerun gây tốn hơn.

Hãy đo số context cache hits/misses, container starts, migration time, fixture setup/teardown, lock-contention waits, pool saturation, flaky rate, rerun cost và toàn bộ suite throughput khi bật 1, 2, 4 workers.

## 11. Kafka: topic, consumer group, partition và event ID là các mức state khác nhau

Kafka có nhiều nguồn mutable state:

| Thành phần | Bị chia sẻ thế nào? | Cách cô lập |
|---|---|---|
| Topic records | Mọi group subscribe đều có thể đọc record | Topic per-class/job hoặc event ID filter + offset riêng |
| Consumer group offsets | Consumers cùng group phối hợp assignment/commit | Group ID per scenario/worker khi cần |
| Partition assignment | Consumer instances rebalance khi join/leave | Tránh group dùng chung giữa test độc lập |
| Retried/re-delivered event | Cùng event ID có thể được giao nhiều lần | Handler idempotent + dedup marker |
| DLT/DLQ topic | Poison message từ nhiều tests | DLT per scope hoặc correlation filter |
| Schema registry subjects | Subject/version là mutable state | Subject namespace/registry riêng hoặc immutable setup |

### 11.1. Topic riêng không tự cô lập consumer group, và ngược lại

- Cùng topic, **group ID khác**: các group nhận stream độc lập nhưng đều nhìn thấy records của test khác; consumer handler cần filter/correlation và không được tạo effect sai.
- Cùng group, **topic khác**: offsets tách theo topic-partition nhưng group membership/rebalance có thể ảnh hưởng nếu listeners cấu hình chia sẻ group.
- Topic riêng + group riêng: thường tốt cho suite kiểm chứng consumer behavior, retry, DLT và offset.
- Một broker container chung có thể phục vụ nhiều topic/group độc lập, nhưng test restart broker, alter global config hoặc exhaust resources cần container riêng.

### 11.2. Chờ side effect đúng event ID

~~~java
UUID eventId = UUID.randomUUID();
String requestKey = "it-msg-" + UUID.randomUUID();

producer.send(topic, aggregateKey, event)
    .get(5, TimeUnit.SECONDS); // Broker acknowledgement.

await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        EventOutcome outcome = outcomeProbe.find(eventId)
            .orElseThrow();
        assertThat(outcome.status()).isEqualTo("APPLIED");
        assertThat(outcome.requestKey()).isEqualTo(requestKey);
    });
~~~

Broker acknowledgement **không đồng nghĩa** consumer đã commit. Test phải poll terminal downstream effect, theo đúng `eventId`/`requestKey`. Không đếm `select count(*) from projection` trên toàn bảng; một record của test khác có thể khiến assertion PASS giả.

### 11.3. Consumer group dùng chung có thể làm test “không nhận message”

Nếu hai test classes dùng cùng group ID và cùng topic, mỗi partition chỉ do một consumer group member sở hữu tại một thời điểm. Record dành cho test A có thể được handler của test B nhận nếu listeners dùng logic khác nhau hoặc không có correlation gate. Không thể chữa bằng tăng `Awaitility.atMost`. Phải tách group/topic theo quyền sở hữu hoặc dùng một consumer app xử lý tất cả event và test chỉ quan sát output theo key.

### 11.4. DLT và retries cần ownership rõ

Nếu error handler gửi poison event vào `orders.DLT` dùng chung, test A chỉ nên nhận DLT record có event ID của A. Một test xóa toàn DLT topic hoặc reset group offsets khi B chạy sẽ phá B. Với retry, ghi attempt, original topic-partition-offset, event ID và status terminal; không nhầm “chưa có projection” với business rejection.

### 11.5. Kafka transactions không mặc định bao gồm PostgreSQL

Kafka producer transactions/EOS có thể phối hợp Kafka records và consumed offsets trong phạm vi Kafka, nhưng không tự tạo ACID transaction chung với JDBC database. Dedup marker và side effect DB cần atomic trong **một DB transaction**, còn offset commit là boundary khác. Nếu consumer commit DB rồi crash trước offset commit, duplicate delivery có thể xảy ra; test isolation nên xác minh idempotency chứ không kỳ vọng delivery chỉ một lần.

## 12. Redis: key namespace không phải server isolation

Redis state bao gồm keys/values/TTL, application caches, distributed locks, rate-limit counters, streams, consumer groups, server-wide memory/eviction policy và các lệnh reset toàn server.

### 12.1. Key prefix per scenario

~~~java
String runId = System.getProperty("it.runId", "local");
String scenario = UUID.randomUUID().toString();

String cacheKey =
    "it:" + runId + ":" + scenario + ":inventory:BOOK-73";
String lockKey =
    "it:" + runId + ":" + scenario + ":lock:order";
~~~

Đưa namespace vào **mọi đường tạo key của application**, không chỉ vào test query. Nếu application cache key vẫn là `inventory:BOOK-73` thì test có prefix `it:...` riêng cũng không tạo isolation thật.

### 12.2. Không dùng `FLUSHALL` trên Redis chia sẻ

Sai:

~~~java
@BeforeEach
void clearRedis() {
    redisTemplate.getConnectionFactory()
        .getConnection().serverCommands().flushAll();
}
~~~

Nếu hai tests chạy song song, A có thể xóa cache/session/lock của B. Tốt hơn: xóa **chính xác** các keys của scenario, dùng keyspace riêng/Redis database number khi phù hợp, hoặc Redis container riêng cho test cần reset toàn server.

**Cảnh báo:** Redis logical database index không bảo đảm cô lập mọi server-wide behavior, và Redis Cluster có giới hạn riêng với logical databases. Nếu test thay eviction policy, restart hoặc memory pressure của Redis, key prefix cũng không đủ.

### 12.3. TTL test phải phân biệt application time với Redis server time

Freeze Java `Clock` không tự freeze TTL expiration clock của Redis server. Khi test chờ key hết hạn, dùng bounded condition/poll theo TTL thực thay vì `Thread.sleep(TTL + 1)`; lưu key/TTL, Redis image/version, clock mode và expected deadline. Nếu mục tiêu chỉ là business expiry logic, test fake Clock với service đơn lẻ thường gọn hơn.

## 13. HTTP stub, MockWebServer và response queue

Một HTTP integration test có thể dùng MockWebServer hoặc WireMock để thay **provider ở ranh giới HTTP thật**. Stub cũng có mutable state: response queue, recorded requests, WireMock scenarios, fault injection, request count, port/server lifecycle và reset mappings.

### 13.1. Response queue dùng chung là race ngay cả khi API đúng

~~~text
Test A enqueue HTTP 200 approved
Test B enqueue HTTP 503 outage

Thread B gửi request trước Thread A
=> B nhận HTTP 200, A nhận HTTP 503
~~~

Bộ test fail vì **stub response queue FIFO không gắn với request ownership**, không nhất thiết vì HTTP client sai. Khi chạy parallel:

1. Mỗi test tạo MockWebServer riêng trên port động.
2. Dùng WireMock mappings match request header/path/requestKey riêng.
3. Dùng per-scenario queue/router có correlation và thread-safe state.
4. Nếu không tách được, áp resource lock cho shared stub/server.

Không gọi `resetAll` trên WireMock dùng chung trong `@BeforeEach` khi test khác còn đang chạy.

### 13.2. Test HTTP stub scoped per-method

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import java.util.concurrent.TimeUnit;

@Test
void usesThisScenarioStub() throws Exception {
    try (MockWebServer stub = new MockWebServer()) {
        stub.start();
        stub.enqueue(new MockResponse()
            .setResponseCode(503)
            .setBody("temporary outage"));

        // Client test được tạo với base URL của stub.
        GatewayClient gateway =
            new GatewayClient(stub.url("/").toString());

        assertThatThrownBy(gateway::fetch)
            .isInstanceOf(ProviderUnavailableException.class);

        RecordedRequest actual =
            stub.takeRequest(2, TimeUnit.SECONDS);
        assertThat(actual).isNotNull();
    }
}
~~~

Ví dụ dùng API kiểu MockWebServer 4.x và application-specific `GatewayClient`/exception; cần cấu hình/phiên bản phù hợp. Đây là skeleton minh họa phạm vi. Mỗi method có stub socket/queue riêng; Spring context có thể vẫn được chia sẻ nếu gateway client được cấp base URL theo test mà không mutate singleton toàn cục. Nếu production gateway là singleton trong Spring context với base URL cố định, muốn đổi sang stub per-method phải cấp injection boundary/bean scope tương ứng; không thay system property global giữa parallel tests.

### 13.3. HTTP connection pool cũng có state

HTTP keep-alive connections, DNS cache và TLS sessions có thể tồn tại qua nhiều requests. Khi test cần chứng minh connect timeout, phải ép tạo connection mới hoặc tách client/pool; gửi request thứ hai qua keep-alive có thể không đi qua TCP connect. Chỉ dùng stub riêng nhưng reuse một singleton client trỏ đến URL cũ cũng không bảo đảm isolation.

## 14. Clock, cache, feature flag và state “ẩn” trong context

Một suite có dữ liệu PostgreSQL riêng vẫn có thể flaky vì state nằm trong **singleton hoặc JVM**:

- Mutable Clock bean do test A advance, test B đọc cùng object.
- `@Cacheable` cache entries không có test namespace hoặc tenant key.
- Retry counter/circuit breaker state giữ giữa tests.
- Feature flags/beans chứa mutable setting.
- Static sequence generator, static mocks, thread-local context.
- `Locale.setDefault(...)`, `TimeZone.setDefault(...)`, `System.setProperty(...)`.
- Scheduled tasks/background executors còn chạy sau teardown.

### 14.1. Chia sẻ immutable Clock, không dùng mutable global Clock

~~~java
@Bean
Clock businessClock() {
    return Clock.fixed(
        Instant.parse("2026-12-12T00:00:00Z"),
        ZoneOffset.UTC);
}
~~~

Immutable `Clock.fixed` có thể được chia sẻ khi các tests dùng cùng business instant. Nếu A cần `00:00Z` còn B cần `01:00Z`, đừng advance một mutable singleton dùng chung. Dùng context/config khác, method-scoped clock dependency hoặc domain service constructor injection với Clock riêng.

### 14.2. Cache key cần ghi đủ chiều dữ liệu

Giả sử response phụ thuộc tenant, locale, feature flag và `sku`; key chỉ có SKU khiến test A tenant X nhận cache của B tenant Y. Bài test cache integration cần assert key strategy. Trong cùng context, namespace theo tenant/test owner khi phù hợp; nếu test muốn đánh giá cross-tenant isolation, không được chỉ reset cache trước test rồi cho PASS.

### 14.3. Static/system state không bị `@DirtiesContext` xóa

Tạo Spring context mới không reset static mutable map hoặc Java system property. Với tài nguyên global bắt buộc phải đổi, dùng `@ResourceLock`/`@Isolated` ở mức JUnit và khôi phục giá trị cũ trong `finally`. Resource locks trong một JVM **không phối hợp với Gradle test workers khác**; nếu nhiều processes cùng sửa external state, cần process-level isolation hoặc external lock mechanism.

### 14.4. Mutable mocks và bean overrides

Dùng một Spring context có mock singleton rồi đổi `when(...).thenReturn(...)` trong hai tests chạy song song có thể khiến invocation của A nhận behavior vừa được B cập nhật. Mock framework có thể hỗ trợ concurrent calls, nhưng việc **đổi stubbing/reset cùng mock** khi test khác đang chạy là state race. Chọn per-test mock instance/context hoặc không bật parallel cho nhóm dùng chung mutable stubbing.

## 15. JUnit Jupiter: bật parallel có chủ đích

JUnit Jupiter hỗ trợ chạy tests concurrently theo cấu hình và annotations; **đừng mặc định mọi test JUnit 5 tự chạy song song**.

Ví dụ `junit-platform.properties` trong test resources:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
~~~

Đây là **ví dụ cấu hình**, không phải yêu cầu bắt buộc. Trước khi bật, cần xác định mỗi suite/class có shared mutable state nào. Các mode default/classes ảnh hưởng cách JUnit schedule methods và classes theo quy tắc JUnit Jupiter; method lifecycle, test ordering, extensions và `@TestInstance` cũng có thể thay đổi semantics.

### 15.1. Đánh dấu class/method được phép chạy concurrent

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.CONCURRENT)
class PerKeyOrderIT {

    @Test
    void orderA() {
        // Fixture và keys riêng.
    }

    @Test
    void orderB() {
        // Fixture và keys riêng.
    }
}
~~~

**Điều kiện:** methods không chia sẻ mutable fields, không reset same stub queue, không xóa broad table/topic. JUnit mặc định tạo test class instance per method; nếu chuyển sang `@TestInstance(PER_CLASS)`, nhiều methods có thể cùng sửa instance fields. JUnit có những ràng buộc parallel đặc biệt với lifecycle này trừ khi chỉ rõ `@Execution(CONCURRENT)`; cần đọc policy version thực và thử với test phù hợp.

### 15.2. `@ResourceLock` cho tài nguyên không thể namespace

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.parallel.ResourceAccessMode;

class LegacyProviderIT {

    @Test
    @ResourceLock(
        value = "global-provider-stub",
        mode = ResourceAccessMode.READ_WRITE)
    void configuresSharedProviderForFailure() {
        // Một test giữ lock exclusive tại một thời điểm.
    }

    @Test
    @ResourceLock(
        value = "global-provider-stub",
        mode = ResourceAccessMode.READ_WRITE)
    void configuresSharedProviderForSuccess() {
        // Không overlap với method trên trong cùng engine.
    }
}
~~~

Các tests cần lock **phải cùng dùng đúng tên resource**; thêm lock ở A nhưng không ở B thì B vẫn có thể truy cập state đang được A sửa. `READ` cho nhiều readers và `READ_WRITE` cho writer exclusive trong scheduler khi access mode được khai báo đúng.

Lock là cách giảm xung đột khi thiết kế chưa tách được state, không phải giải pháp tối ưu lâu dài. Nó không khóa các test chạy ở **JVM khác** hoặc ứng dụng bên ngoài JUnit.

### 15.3. `@Isolated` dành cho lớp test phải độc quyền trên JUnit engine

~~~java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated
class MutatesProcessGlobalTimeZoneIT {
    // Thay default timezone toàn JVM theo scope test.
}
~~~

`@Isolated` (trong JUnit Jupiter versions hỗ trợ) yêu cầu không chạy test class này song song với các classes khác trong cùng JUnit engine; nó không bảo đảm external server không bị job khác dùng. Với process-global state, vẫn cần restore trong `try/finally` và cân nhắc fork riêng.

### 15.4. Test ordering không tạo isolation

`@TestMethodOrder` hoặc `@Order` chỉ ảnh hưởng thứ tự thực thi được JUnit hỗ trợ; chúng **không** làm test độc lập. Nếu B cần A chạy trước để có dữ liệu, seed fixture riêng cho B hoặc tách thành một scenario có nhiều bước trong cùng test. Bật parallel sẽ phơi bày coupling mà việc sắp xếp thứ tự trước đây che đi.

## 16. Gradle forks, CPU quota và tài nguyên ngoài JVM

Trong Gradle, `maxParallelForks` điều khiển số test worker JVM processes cho một `Test` task; đây là cấp khác với parallel execution threads của JUnit trong **một JVM**.

~~~groovy
tasks.withType(Test).configureEach {
    useJUnitPlatform()

    // Ví dụ: hai worker JVM. Đo năng lực CI runner trước.
    maxParallelForks = 2

    // forkEvery có thể dùng khi cần isolate process state,
    // nhưng tăng startup cost.
    // forkEvery = 1
}
~~~

Nếu mỗi fork chạy bốn methods song song, tổng áp lực lên PostgreSQL connection pool/Kafka consumers có thể vượt dự kiến, dù con số fork chỉ là hai. Một job có thể đồng thời có nhiều Gradle tasks hoặc CI shards trên cùng host.

### 16.1. Capacity planning cho connection pools

Giả sử mỗi test mở hai transaction song song, mỗi worker JVM có Hikari pool `maximumPoolSize=4`, và CI bật 4 JUnit threads + 3 Gradle forks. Hệ thống có thể tạo nhiều DB connections/lock waits hơn database container chịu được. Kết quả là timeout do **resource saturation**, không phải business bug.

Khi tuning:

- Đo connections active/waiting và PostgreSQL max_connections.
- Giới hạn concurrency theo I/O/CPU resource, không chỉ số core.
- Tránh worker thread giữ DB transaction trong lúc đợi HTTP provider timeout.
- Ghi latency/pool metrics khi fail.
- Ưu tiên fixture/key isolation để giảm lock contention; không dùng tăng timeout vô hạn.

### 16.2. JVM locks không vượt qua fork boundaries

Hai tests ở hai Gradle fork có thể cùng ghi Redis server, Kafka topic hoặc PostgreSQL schema, mặc dù mỗi JVM có `@ResourceLock("global-redis")`. Nếu muốn shared external service:

- Cấp namespace theo fork/CI shard/test.
- Cấp database/schema/container riêng theo worker.
- Hoặc dùng external coordination resource lock có phạm vi cả job/cluster.

Không mặc định JUnit annotations bảo vệ toàn CI pipeline.

### 16.3. Context/container startup amplification

Bật parallel có thể làm nhiều Spring contexts/Testcontainers start đồng thời. Docker image pulls, migrations, CPU, memory và network congestion có thể làm cả suite **chậm hơn**. Đo test task elapsed và flaky rate trước/sau; tối ưu context reuse có thể đem lại lợi ích lớn hơn tăng số threads.

## 17. Async side effect: cleanup cần chờ terminal state

Trong HTTP → DB → Kafka → consumer flow, nhiều side effects xảy ra **sau** API response. Dù mỗi test có unique request key, các background workers vẫn có thể giữ quyền truy cập DB/topic khi `@AfterEach` chạy.

### 17.1. Ví dụ timeline tạo false positive hoặc leak

~~~mermaid
sequenceDiagram
    participant T as Test A
    participant API as Order API
    participant K as Kafka
    participant C as Consumer
    participant DB as DB
    T->>API: POST requestKey=A
    API->>DB: COMMIT order/outbox A
    API-->>T: HTTP 201
    T->>DB: DELETE fixture A
    API->>K: publish OrderCreated A
    K->>C: deliver A
    C->>DB: insert projection for A
    Note over T,DB: Side effect xuất hiện sau cleanup
~~~

Nếu test B dùng cùng aggregate ID hoặc query global count, record của A xuất hiện muộn có thể làm B fail hoặc PASS giả. Sử dụng unique event ID và **chờ terminal state** trước cleanup, hoặc cấp database/topic riêng khi không có terminal API.

### 17.2. Awaitility chờ đúng owner và committed outcome

~~~java
String requestKey = "it-order-" + UUID.randomUUID();
UUID eventId = UUID.randomUUID();

startWorkflow(requestKey, eventId);

await()
    .alias("consumer effect committed for " + eventId)
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow projection = probe.findByEventId(eventId)
            .orElseThrow();
        assertThat(projection.requestKey())
            .isEqualTo(requestKey);
        assertThat(projection.status())
            .isEqualTo("APPLIED");
    });
~~~

`startWorkflow` và `probe` ở đây là application-specific helpers; cần định nghĩa theo domain thật. Query phải đọc trạng thái **đã commit** ngoài test-managed transaction. Không coi `producer.send().get()` là consumer completion. Nếu business outcome là từ chối, chờ `REJECTED` kèm code và sau đó kiểm tra không có side effect trái phép.

### 17.3. Quản lý cleanup khi test timeout

Nếu Awaitility hết hạn trong khi consumer vẫn chạy, cleanup một row có thể gây FK error hoặc thay đổi bài test khác. Khi timeout:

1. Chụp diagnostic hiện có (eventId, topic, group, last outcome, errors).
2. Nếu có thể, ngừng/cancel worker thuộc scenario rồi xác nhận nó đã dừng.
3. Cleanup chỉ dữ liệu thuộc owner bằng bounded best-effort procedure.
4. Nếu không thể bảo đảm worker dừng, để dữ liệu trong isolated schema/container và hủy toàn môi trường đó sau test/job.
5. Không `TRUNCATE` shared tables hay xóa topic dùng chung để “dọn cho nhanh”.

### 17.4. Subscriber/listener lifecycle

Khi Spring context cache giữ `@KafkaListener` hoặc scheduler background sống qua nhiều test classes, listener tiếp tục đọc topic ngay cả khi method test A đã kết thúc. Nếu test khác dùng cùng group/topic với config khác, hai contexts có thể tranh assignment. Cần tách topic/group theo context, hoặc quản listener containers (start/stop) có owner và lock rõ. Không dừng listener context-wide khi test khác vẫn cần.

## 18. Chọn mức isolation bằng một decision flow

~~~mermaid
flowchart TD
    A[Test có side effect ở đâu?] --> B{Mutable state?}
    B -->|Không - read-only| C[Share context/container/reference data]
    B -->|Có| D{Có owner key/namespace đủ?}
    D -->|Có| E[Share context/container; isolate data]
    D -->|Không| F{Có thể tách schema/topic/group?}
    F -->|Có| G[Share server; isolate namespace/context config]
    F -->|Không| H{Test thay global server/process state?}
    H -->|Có| I[Dedicated container/CI worker]
    H -->|Không| J[Exclusive resource lock; plan refactor]
    E --> K[Bounded wait + committed assertions + cleanup owner]
    G --> K
    I --> K
    J --> K
~~~

### 18.1. Bảy câu hỏi quyết định trước khi bật parallel

1. **Context:** các tests có cùng effective bean graph, profile, datasource, listener, clock và feature flags không?
2. **Server:** container có được restart/reconfigure/flush toàn cục bởi bất kỳ test nào không?
3. **Keys:** mỗi test có unique request/event/aggregate/key prefix không?
4. **Transactions:** dữ liệu seed/side effect đã commit ở connection nào, test có `@Transactional` làm sai boundary không?
5. **Async:** consumer/scheduler có còn chạy sau method không; có terminal outcome để chờ không?
6. **Cleanup:** có xóa đúng owner không; process crash để lại residue có làm fail test sau không?
7. **Parallel scope:** JUnit threads, Gradle forks và CI shards có cùng external state không; locks có hiệu lực qua các scope đó không?

Nếu một câu trả lời không rõ, ưu tiên instrument/tách scope trước khi tăng concurrency. Không phải mọi test phải chạy parallel; quan trọng là **biết vì sao một test được hoặc không được chạy song song**.

## 19. Ma trận test cần chạy để kiểm tra isolation thật

| ID | Mục tiêu | Phạm vi chia sẻ hợp lệ | Fault/interference cần kiểm | Oracle |
|---|---|---|---|---|
| ISO-01 | Hai API tests cùng context, DB container | Context + container | Khác request key | Mỗi test chỉ thấy own order/outbox |
| ISO-02 | Hai tests chung immutable reference data | Context + container + reference rows | Cùng đọc bảng catalog | Không thay nội dung reference data |
| ISO-03 | Cleanup per-key | Container chung | A cleanup khi B có row | Row của B còn nguyên |
| ISO-04 | Test-managed transaction | Container chung | Async worker transaction riêng | Chỉ kết luận committed state qua probe |
| ISO-05 | Spring context cache | Effective config giống nhau | Singleton state còn lại | Không có state bleed hoặc reset đúng owner |
| ISO-06 | Context config khác | Container có thể chung | Profile/feature flags khác nhau | Bean graph/behavior phù hợp từng config |
| ISO-07 | Container lifecycle | Context + container nhất quán | Class A kết thúc, B còn dùng pool | Container không bị stop sớm |
| ISO-08 | Kafka consumer group | Broker chung | Hai listener cùng group/topic | Không tranh record hoặc isolation có chủ đích |
| ISO-09 | Kafka DLT | Broker có thể chung | Hai poison events | Mỗi DLT record gắn đúng event ID |
| ISO-10 | Redis namespace | Redis instance chung | A xóa key của A | Cache/lock của B còn nguyên |
| ISO-11 | Redis global reset | Container riêng | Gọi `FLUSHALL` | Test khác không bị ảnh hưởng |
| ISO-12 | HTTP stub queue | Stub per-test | A 200, B 503 chạy concurrent | A/B nhận đúng response theo request |
| ISO-13 | Mutable Clock | Context tách hoặc clock riêng | A advance clock, B assert expiry | Không có ảnh hưởng chéo |
| ISO-14 | `@ResourceLock` trong một JVM | Context tùy test | Shared global port/stub | Không overlap trong engine |
| ISO-15 | Gradle multiple forks | Namespace per worker | Hai processes dùng chung DB | Không có cross-fork state bleed |
| ISO-16 | Async cleanup | Context/container có thể chung | Consumer chạy sau HTTP response | Test chờ terminal outcome trước cleanup |
| ISO-17 | Schema-per-class | Database server chung | A chạy migration riêng | Schema B không đổi |
| ISO-18 | Container crash/restart | Container riêng | Kill broker/PostgreSQL | Correctness tests khác không bị mất service |

Đây là **ma trận kiểm chứng ý tưởng**, không phải danh sách những test bắt buộc trong mọi repo. Chọn case theo mutable state thật của ứng dụng và tách các bài fault injection hạ tầng khỏi fast integration suite.

### 19.1. Test đối kháng A/B để phát hiện nhiễm chéo

Một cách kiểm tra đơn giản:

1. Cho A và B cùng chạy trên context/container shared theo thiết kế.
2. A tạo `requestKey=A`, B tạo `requestKey=B` và các fixture disjoint.
3. A cleanup đúng A trong khi B còn dữ liệu.
4. B tiếp tục query/order/update state của B và assert không đổi.
5. Chạy đảo thứ tự A/B và chạy concurrent ở nhiều seeds/timing có kiểm soát.

Nếu A cleanup làm B fail, isolation sai. Nếu B PASS chỉ vì row A tồn tại và test dùng global count, oracle của B sai. Cần ghi correlation ID, expected rows và actual rows để phân biệt hai trường hợp.

### 19.2. Kiểm tra anti-regression cho cleanup

Một SQL probe đáng có:

~~~java
long beforeB = countOrders("it-B");

cleanupOwned("it-A");

long afterB = countOrders("it-B");
assertThat(afterB).isEqualTo(beforeB);
~~~

`cleanupOwned` và `countOrders` là helpers minh họa; test thật phải xây dữ liệu synthetic đủ để có owner A/B, đã commit trước khi assert. Nếu bảng có FK/cascade, kiểm tra thêm child rows, không chỉ parent count.

## 20. Antipatterns thường gây flaky khi chạy song song

### 20.1. Một context mới nhưng cùng database và cùng fixture key

~~~text
Test A: @DirtiesContext -> recreate Spring context
Test B: @DirtiesContext -> recreate Spring context
Both: JDBC URL trỏ vào cùng PostgreSQL database
Both: INSERT orders(request_key='it-default')
~~~

Hai context khác nhau không ngăn unique constraint collision. Cần owner key/schema/database khác, không chỉ `@DirtiesContext`.

### 20.2. Container chung nhưng class A dừng trong AfterAll

~~~java
@AfterAll
static void stopSharedDb() {
    sharedPostgres.stop();
}
~~~

Nếu class B (hoặc cached Spring context) vẫn dùng DataSource được cấu hình bằng container này, nó gặp connection refused. Quyền stop phải thuộc **lifecycle owner**: Spring context, dedicated suite harness hoặc CI worker, không phải một class bất kỳ dùng server.

### 20.3. Test mỗi method rollback nhưng consumer vẫn ghi DB

~~~text
Test thread: BEGIN → insert fixture → invoke service → ROLLBACK
Consumer thread: consume Kafka → BEGIN → insert projection → COMMIT
~~~

Test-managed rollback không rollback consumer transaction. Không được coi `@Transactional` trên test là fixture isolation hoàn chỉnh cho asynchronous workflow.

### 20.4. Thay System property giữa two parallel tests

~~~java
System.setProperty("service.mode", "fast");
runTestA();

// Đồng thời B:
System.setProperty("service.mode", "safe");
runTestB();
~~~

System property là global state của JVM. Hơn nữa Spring có thể đọc property ở startup và cache trong bean, nên đổi runtime không nhất thiết làm bean config đổi. Dùng test-specific property và context variant; nếu thực sự phải thay JVM global, lock/restore và không chạy parallel/fork cạnh tranh.

### 20.5. Redis `FLUSHALL`, Kafka topic delete và SQL `TRUNCATE`

Những thao tác global reset dễ làm suite “đơn lẻ PASS, toàn bộ FAIL”. Nếu test **thật sự cần** reset instance/DB/topic, cấp resource riêng. Nếu chỉ muốn xóa fixture, dùng per-owner cleanup và kiểm tra không làm thay đổi data của B.

### 20.6. Tắt parallel cho mọi test để che race

Tắt song song là **biện pháp tạm thời hợp lệ** khi cần ổn định CI, nhưng phải ghi ticket nguyên nhân, scope bị khóa và kế hoạch cô lập. Nếu production service có race thật (lost update, duplicate payment, cache leak), chạy tuần tự làm test xanh không chứng minh code production an toàn.

### 20.7. Chờ 500 ms rồi xóa dữ liệu

~~~java
producer.send(event).get();
Thread.sleep(500);
deleteFixture(eventId);
~~~

Nếu consumer chậm hơn, side effect vẫn có thể xuất hiện sau cleanup. Chờ terminal business outcome có timeout và dùng correlation; nếu không có terminal state, cân nhắc thiết kế observability/fault boundary trước.

### 20.8. Mock reset xuyên tests

Một `@MockBean`/`@MockitoBean` singleton (tùy Spring Boot/Spring Framework version) được reset/đổi stubbing bởi các methods concurrent có thể làm verify count lẫn nhau. Cân nhắc mock state per test, bean injection tách context hoặc một resource lock đúng phạm vi.

## 21. CI rollout: tăng parallelism theo mức an toàn

Không cần bật toàn bộ concurrent ngay lập tức. Một quy trình thử nghiệm:

1. **Baseline:** chạy suite tuần tự, ghi runtime, số context loads, container starts, flaky cases và tài nguyên peak.
2. **Classify:** đánh dấu tests pure/read-only, per-owner mutable, shared-global/migration/fault.
3. **Isolate:** thêm owner IDs, query theo key, cleanup scoped, schema/topic/group namespaces và terminal probes.
4. **Group:** fast integration tests an toàn có thể concurrent; infrastructure chaos tests dùng container/worker riêng; tests không thể tách dùng resource locks.
5. **Enable:** tăng JUnit parallel threads hoặc Gradle forks **một trục một lần**.
6. **Stress:** chạy lặp với randomized class order/shards và các tình huống A/B; không suy correctness từ một run PASS.
7. **Observe:** so sánh runtime, CPU/memory, connection pool, Kafka lag, context cache misses, timeout và flakiness.
8. **Codify:** ghi isolation policy và test tags để người thêm test mới biết có được chia sẻ tài nguyên không.

### 21.1. Stress run và reproducibility

Một bug có thể chỉ xuất hiện khi nhiều tests đụng nhau theo đúng interleaving. Khi CI gặp failure, ghi:

~~~text
runId=ci-46831
shard=2-of-5
test=OrderApiIsolationIT.commitsOnlyRowsOfThisScenario
attempt=1
requestKey=it-order-6a2...
eventId=1e8...
junitParallelism=4
gradleMaxParallelForks=2
springContextId=application-2
postgresImage=postgres:16-alpine
kafkaTopic=it-orders-ci-46831-2
consumerGroup=it-orders-consumer-ci-46831-2
lastObservedState=OUTBOX_COMMITTED
failure=AwaitilityTimeout
~~~

Đây là **manifest mẫu**, không phải kết quả test thực. Các tên/version phải lấy từ runtime; không điền giả “consumer đã commit” nếu chưa có DB probe xác nhận. Cần bảo toàn attempt đầu ngay cả khi CI rerun thành công.

### 21.2. Rerun không giải quyết state ownership

Nếu một test fail trong full suite nhưng PASS khi chạy đơn lẻ:

- So sánh context cache key/profile và container lifetime.
- Chạy class theo nhiều order, một JVM rồi nhiều forks.
- Kiểm tra fixture keys, Kafka group/topic và Redis prefixes.
- Xem test khác có `TRUNCATE`, `FLUSHALL`, reset mappings hay `@DirtiesContext` không.
- Kiểm tra background scheduler/listener chưa hoàn tất trước cleanup.
- Đọc committed DB state/offset theo correlation.
- Nếu chỉ fail khi CPU bận, kiểm tra deadline/pool và không nhầm saturation với business logic.

Nếu reproducibility thấp, tạo **controlled interference test** với barrier/latch và resource ownership thay vì tăng `Thread.sleep`.

### 21.3. Failure evidence cần redaction

Ghi test/run ID, request/event IDs synthetic, bean/context identity, container image/version, topic/group, SQLSTATE, statuses, timing, thread ID và last outcome. **Không dump** toàn bộ Spring Environment, credentials, Docker env, raw request chứa PII, auth tokens hoặc customer data để điều tra flaky test. Giữ artifacts theo retention và quyền truy cập đã quy định.

## 22. Hai kiến trúc suite mẫu

### 22.1. Suite API–DB integration chạy thường xuyên

**Mục tiêu:** kiểm chứng HTTP controller → service → PostgreSQL transaction/outbox, với thời gian CI thấp.

- Một `@SpringBootTest` config bất biến được tái sử dụng.
- PostgreSQL Testcontainer là context-managed bean hoặc suite-managed server có lifecycle tương thích.
- Migrations chạy một lần theo database/schema khi context được dựng.
- Mỗi method có `requestKey`/`orderId` riêng, fixture đã commit.
- Dữ liệu reference đọc chung bất biến; mutable rows truy theo owner.
- Không dùng test-managed `@Transactional` khi muốn chứng minh service commit.
- Dùng MockMvc/API thật cho behavior, SQL query independent cho committed state.
- Cleanup đúng rows của scenario sau assertions và sau khi async effects liên quan đạt terminal.
- JUnit methods concurrent chỉ khi app/test helper thread-safe; không sửa singleton clock/mock state.

**Kết luận được phép:** transaction và business behavior đã được kiểm chứng trong một context/container có data isolation. Không được kết luận Kafka consumer đã xử lý nếu test chưa dùng broker/consumer thật.

### 22.2. Suite Kafka consumer + DB integration

**Mục tiêu:** kiểm chứng event deserialize, handler commit side effect, retry/DLT và idempotency.

- Kafka và PostgreSQL containers thật, có thể dùng chung ở mức suite/context.
- Topic/group riêng theo test class/job nếu cần kiểm group/offset.
- Event ID/aggregate ID riêng cho mỗi scenario; cùng event ID chỉ trong duplicate test.
- Consumer listener cùng effective config như production trong phạm vi cần test.
- Awaitility chờ terminal outcome/committed projection theo event ID.
- Retry/DLT assertion dùng đúng topic, event ID và attempt metadata.
- Không xóa topic/offset toàn cục khi class khác dùng chung broker.
- Fault injection làm broker restart hoặc corrupt config dùng **container riêng**.
- Dữ liệu DB được cleanup sau consumer terminal state; không giả định broker ack là hoàn tất.

**Kết luận được phép:** consumer xử lý message qua broker thật và ghi side effect đúng theo event ID. Không tự động kết luận toàn workflow payment ngoài hệ thống đã hoàn tất nếu chưa quan sát provider/ledger đó.

## 23. Bài tập thực hành và tình huống phỏng vấn

### Bài tập A — Chọn context/container/data scope

Có 60 integration tests kiểm chứng Order API. Chúng dùng cùng Spring profile, PostgreSQL version và application configuration. Mỗi test tạo order bằng `requestKey` khác nhau; không test nào thay cấu hình database hoặc global bean.

**Yêu cầu:** chọn phạm vi chia sẻ context, container và dữ liệu; giải thích cách assert/cleanup để bật JUnit parallel.

**Hướng giải:** có thể **share ApplicationContext và PostgreSQL container**, nhưng mỗi test có owner `requestKey/orderId` riêng; fixture seed đã commit; assertions query theo owner; cleanup scoped sau terminal effects. Không cần container per-method nếu không có test restart/flush/migration đặc biệt.

### Bài tập B — `@DirtiesContext` có đủ không?

Hai Spring Boot classes đều dùng `@DirtiesContext` nhưng cùng JDBC URL trỏ vào database `integration_test`; cả hai dùng `sku='ABC'` và cập nhật stock row đó.

**Câu hỏi:** vì sao vẫn race? Nêu hai cách sửa.

**Hướng giải:** context cache eviction không cách ly database row. Cách sửa 1: SKU/stock row riêng theo scenario với FK relations. Cách sửa 2: schema/database/container riêng nếu không thể tách stock. `@ResourceLock` có thể dùng tạm trong cùng JVM nhưng không bảo vệ forks.

### Bài tập C — JUnit threads và Gradle forks

CI chạy 3 Gradle forks, mỗi fork có JUnit parallelism 4. Mỗi test cập nhật Redis lock `lock:stock` và dùng `@ResourceLock("stock-lock")`.

**Câu hỏi:** lock có ngăn tất cả 12 test tranh Redis lock không?

**Đáp án:** không. `@ResourceLock` điều phối trong một JUnit engine/JVM; các forks không chia sẻ registry lock. Cần key namespace, Redis instance riêng per worker hoặc external coordination nếu thật sự dùng shared lock.

### Bài tập D — Kafka consumer group và topic

Test A và B có event ID riêng nhưng cùng topic `it-orders`, cùng group ID `it-consumer`. Topic có một partition, hai consumer instances đang active. Test A publish event rồi chờ listener riêng của A nhận record; đôi khi timeout.

**Yêu cầu:** giải thích dựa trên group assignment, thiết kế lại isolation.

**Hướng giải:** trong một group, mỗi partition được assign cho một member; event không chắc đến listener A. Nếu muốn kiểm listener logic riêng, dùng topic/group riêng hoặc một listener thực duy nhất, còn tests quan sát side effect theo event ID. Không chữa bằng sleep hoặc tăng timeout.

### Bài tập E — HTTP stub race

Test A enqueue HTTP 200, test B enqueue HTTP 503 vào cùng MockWebServer, chạy song song. Thỉnh thoảng A nhận 503.

**Yêu cầu:** chọn giải pháp: per-test stub, request-aware mapping hay `@ResourceLock`. Đánh đổi startup/độ phức tạp.

**Hướng giải:** per-test MockWebServer là cách đơn giản nếu gateway client per test hoặc injection boundary có sẵn. Request-aware mappings dùng cho shared HTTP server với correlation. Lock chỉ hợp lệ nếu cả A/B đều khai báo cùng lock, không bảo vệ multi-JVM.

### Bài tập F — Phân tích rollback trong API + Kafka

Test được chú thích `@Transactional` tạo fixture, gọi API rồi publish event. Sau test, PostgreSQL order fixture rollback, nhưng Kafka consumer đã commit payment projection.

**Câu hỏi:** có bug Spring transaction manager không? Phải sửa test như thế nào?

**Hướng giải:** không nhất thiết. Kafka consumer và HTTP server thread có transaction độc lập, không thuộc test-managed rollback. Cần seed/commit fixture riêng, chạy API/consumer, chờ terminal outcome, assert committed DB side effects và cleanup theo owner. Nếu cần atomic order+event, thiết kế/test outbox đúng boundary.

### Bài tập G — Redis cleanup đối kháng

Cho test A và B chạy song song trên cùng Redis. Cả hai tạo keys có prefix riêng. Test A gọi `FLUSHALL` trong `@AfterEach`.

**Yêu cầu:** viết assertion chứng minh B bị ảnh hưởng và đề xuất thay đổi.

**Hướng giải:** tạo key B, chạy cleanup A, assert key B còn tồn tại. `FLUSHALL` làm B mất key; đổi cleanup sang xóa exact keys A hoặc cấp Redis container riêng nếu test phải reset server.

### Bài tập H — Cache và clock

Test A đổi mutable singleton Clock từ 10:00 sang 11:00. Test B đang kiểm expired tại 10:30; cả hai dùng cached Spring context.

**Yêu cầu:** nhận diện hidden shared state và chọn hai thiết kế mới.

**Hướng giải:** dùng Clock immutable/config tách context, hoặc pass Clock per scenario qua domain service; không dùng mutable global clock cho concurrent tests. Cần xét cache entries dựa trên thời gian nữa: reset scoped hoặc key/clock identity phù hợp.

### Bài tập I — Khi nào phải cấp container riêng?

Một test resilience cần kill PostgreSQL giữa transaction; 40 API integration tests khác đang dùng PostgreSQL container đó.

**Hướng giải:** cấp container và context client riêng cho resilience test. Không dùng `@ResourceLock` chỉ ở class resilience để tin rằng tất cả tests khác tự dừng, đặc biệt khi forks/shards khác nhau. Cần hạ tầng riêng hoặc CI suite scheduling rõ ràng.

### Bài tập J — Thiết kế test “không xóa dữ liệu của người khác”

Với bảng:

~~~sql
create table orders(
    id uuid primary key,
    request_key text not null unique
);

create table outbox_events(
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_id uuid not null unique
);
~~~

Hãy viết setup tạo A/B và cleanup chỉ A, sau đó assert B vẫn có order/outbox. Hãy xét FK ordering, duplicate ID và test giữa chừng fail. **Hướng giải:** owner ID riêng; xóa outbox của A theo order ID trước rồi order A; query B theo requestKey/eventId. Không dùng global `TRUNCATE`.

### Bài tập K — Gherkin cho parallel isolation

~~~gherkin
Feature: Concurrent order integration tests do not leak state

  Scenario: Two independent requests share infrastructure safely
    Given one Spring application context and one PostgreSQL test server
    And scenario A owns requestKey A and orderId A
    And scenario B owns requestKey B and orderId B
    When A and B submit orders concurrently
    Then A observes only its committed order and outbox
    And B observes only its committed order and outbox
    When A cleans up its own fixture
    Then B's committed order and outbox remain unchanged
    And neither scenario deletes shared reference data
~~~

Để biến thành JUnit integration test, cần kiểm mốc concurrent execution (barrier/latch nếu race quan trọng), transaction commits độc lập, owner-scoped SQL assertions và timeout hữu hạn. Không chỉ so sánh HTTP 201 của cả hai.

## 24. Checklist thiết kế cô lập cho integration test

### 24.1. Context và bean lifecycle

- [ ] Tôi biết các test classes nào có thể dùng chung effective Spring context cache key.
- [ ] Các singleton beans được share đều immutable/thread-safe hoặc state có namespace rõ.
- [ ] Profile, properties, bean overrides, feature flags và Clock mode là những giá trị có chủ đích.
- [ ] Không dùng `@DirtiesContext` như thay thế database/broker cleanup.
- [ ] Nếu context cache được tái sử dụng, container do context sở hữu không bị class khác dừng sớm.
- [ ] Static maps, system properties, Locale, TimeZone và thread-local state được cô lập/restore.

### 24.2. Container và external services

- [ ] Container startup/stop có owner cụ thể: method, class, Spring context hay suite/CI worker.
- [ ] Testcontainers image/version/connection details nhất quán với module cần test.
- [ ] Không hard-code host ports nếu dùng Testcontainers mapped port.
- [ ] Test fault injection/restart/flush/DDL global dùng resource riêng hoặc coordination đủ phạm vi.
- [ ] Không bật reusable containers mặc định trong CI correctness suite khi chưa có reset/namespace đáng tin cậy.
- [ ] Container dùng chung có đủ capacity cho connections, consumers, CPU và memory.

### 24.3. Dữ liệu và transactions

- [ ] Mỗi test có owner key, event ID/aggregate ID riêng cho mutable data.
- [ ] Shared reference data là read-only; không bị cleanup xóa.
- [ ] SQL assertions theo requestKey/eventId/tenant; không dùng global count làm oracle.
- [ ] Cleanup child trước parent và chỉ xóa row thuộc scenario.
- [ ] Không có `TRUNCATE`/`DELETE` thiếu owner scope trong shared database.
- [ ] Fixture cần downstream đọc đã commit trước khi Act.
- [ ] Test-managed `@Transactional` không làm sai ý nghĩa commit cần kiểm chứng.
- [ ] Test query committed state bằng connection/context thích hợp, không đọc cache chưa flush.
- [ ] Nếu per-schema, migration, connection pool và async workers cùng dùng schema đúng.
- [ ] Failure giữa test không làm dữ liệu cũ va chạm run tiếp theo vì key/namespace khác.

### 24.4. Messaging, Redis và HTTP stubs

- [ ] Kafka topic/group/DLT/consumer offsets được cô lập theo yêu cầu test.
- [ ] Mọi event có event ID ổn định qua retries/redeliveries.
- [ ] Consumer side effect được chờ theo terminal outcome, không dùng broker ack thay completion.
- [ ] Redis key namespace được application dùng thật; không gọi `FLUSHALL` trên server shared.
- [ ] MockWebServer response queue hoặc WireMock scenarios không bị test khác tiêu thụ/reset.
- [ ] HTTP clients/base URLs/connection pools phù hợp lifecycle của stub.

### 24.5. Parallel execution và CI

- [ ] JUnit parallel modes, class lifecycle và Gradle `maxParallelForks` được cấu hình có chủ đích.
- [ ] `@ResourceLock`/`@Isolated` chỉ được xem là JVM-scope, không bảo vệ external workers/shards.
- [ ] Test async có bounded wait, last-known-state diagnostics và cleanup sau terminal.
- [ ] Tôi đã chạy A/B interference checks để phát hiện cleanup hoặc state bleed.
- [ ] Tôi biết nhóm tests nào cần chạy riêng do restart/migration/global config.
- [ ] CI ghi run/shard/test ID, correlation, context/container version, failure type và owner keys.
- [ ] Không log credentials, tokens, PII hoặc full environment dump trong diagnostics.
- [ ] Quyết định share/isolate dựa trên đo throughput và flakiness, không chỉ cảm giác test nhanh.
- [ ] Kết luận test được giới hạn ở **boundary và side effect thực sự đã quan sát**.

## 25. Tổng kết

**Chọn phạm vi chia sẻ context, container và dữ liệu là bài toán về quyền sở hữu trạng thái, không chỉ về tốc độ khởi động.** Spring TestContext cache giúp tái sử dụng bean graph và connection pools; Testcontainers giúp tái sử dụng server process; nhưng cả hai không tự ngăn mutable rows, Kafka offsets, Redis keys, HTTP stub queues hay singleton clocks nhiễm chéo giữa các scenario.

Lựa chọn thường hiệu quả cho integration tests chạy liên tục trong CI là: **chia sẻ context có cấu hình tương đương và bất biến; chia sẻ containers nếu không có reset/fault injection toàn cục; cô lập dữ liệu theo request/event/aggregate ID hoặc schema/topic/group khi cần**. Nâng mức isolation lên database/container/CI worker khi một test phải thay server-wide state. Dùng JUnit resource locks cho tài nguyên hiếm không tách được nhưng hiểu rõ giới hạn trong một JVM; không coi lock đó là coordination xuyên Gradle forks.

Khi đi qua API, database, messaging và phụ thuộc ngoài, luôn chờ và assert **side effect đã commit theo owner ID** trước cleanup, đồng thời ghi context/correlation để điều tra CI race. Một suite có thể chạy nhanh và song song **chỉ khi các test không được quyền phá state của nhau**; mục tiêu cuối cùng là kiểm thử chính xác, tái lập và dễ chẩn đoán, không phải đạt con số threads cao nhất.
