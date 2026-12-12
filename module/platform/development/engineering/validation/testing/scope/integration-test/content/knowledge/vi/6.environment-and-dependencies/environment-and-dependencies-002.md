# Quản lý phiên bản database, broker, cache và dịch vụ phụ trợ

## 1. Vì sao phiên bản của môi trường là một phần của kiểm thử tích hợp?

Trong chương **Môi trường và dependency** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta học cách thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và các phụ thuộc bên ngoài. Những công cụ như **JUnit, Spring TestContext, Testcontainers**, fixture, transaction và cơ chế cô lập dữ liệu giúp thiết lập môi trường có thể tái hiện trong CI. Tuy nhiên, một suite test chạy xanh chỉ đáng tin khi biết chính xác **nó đã chạy với phiên bản phụ thuộc nào**.

Xét một ứng dụng Spring Boot đặt hàng:

- PostgreSQL lưu đơn hàng và bảng outbox.
- Kafka truyền sự kiện `OrderCreated`.
- Redis lưu dữ liệu cache với TTL.
- Một HTTP client gọi dịch vụ thanh toán.

Trên máy lập trình viên, test có thể chạy với PostgreSQL 16, Redis 7, một Kafka image cũ và stub thanh toán. Trên CI, nếu image tag hoặc package được nâng cấp tự động, cùng commit có thể được thực thi trên một tập hành vi khác. Khi đó, một test đỏ khó phân biệt **hồi quy của mã nguồn** với **thay đổi của phụ thuộc**; một test xanh cũng có thể che giấu sai lệch so với production.

Mục tiêu quản lý phiên bản không phải khiến mọi môi trường giống nhau tuyệt đối. Mục tiêu là:

1. **Biết rõ và tái tạo được** tập phiên bản đã dùng để tạo ra kết quả kiểm thử.
2. **Giữ những điểm tương thích quan trọng** giữa môi trường test và nơi triển khai.
3. **Phát hiện thay đổi có chủ đích** bằng kiểm thử nâng cấp, thay vì để image hoặc dependency tự trôi không kiểm soát.
4. **Khoanh vùng nguyên nhân** khi CI thất bại: thay đổi application, schema, protocol, cấu hình hay runtime?

> **Nguyên tắc:** Một kết quả integration test phải gắn với phiên bản mã ứng dụng, phiên bản dịch vụ thật, schema/contract, cấu hình và dữ liệu đã sử dụng. Việc khóa phiên bản tạo khả năng tái hiện; việc kiểm tra tương thích tạo sự tin cậy.

## 2. Phân biệt các loại phiên bản đang cùng tồn tại

Nói “dùng PostgreSQL 16” mới trả lời được một phần. Ít nhất cần phân biệt:

| Loại phiên bản | Ví dụ | Nếu lệch có thể gây lỗi gì? |
| --- | --- | --- |
| **Runtime/service image** | PostgreSQL 16.x, Kafka broker, Redis 7.x | Cú pháp, cách xử lý transaction, protocol, tính năng server, mặc định cấu hình thay đổi. |
| **Client/driver/library** | PostgreSQL JDBC driver, Kafka client, Redis client/Lettuce | Driver không hỗ trợ tính năng server, serialization/protocol, connection hoặc TLS khác. |
| **Framework/test tooling** | Spring Boot, Spring Data JPA, Testcontainers, JUnit | Auto-configuration, API annotation, container startup và cơ chế tiêm kết nối thay đổi. |
| **Schema/migration** | Flyway/Liquibase migration `V12`, DB extension | Bảng/cột/constraint thiếu, query không chạy hoặc dữ liệu không tương thích. |
| **Wire contract** | OpenAPI `v2`, JSON event schema `v3` | Producer và consumer không hiểu field mới/cũ, request bị từ chối. |
| **Configuration/topology** | Kafka 1 broker hay cluster, Redis standalone hay cluster, DB isolation level | Khác biệt về retry, failover, partition, eviction hoặc transaction semantics. |
| **Dữ liệu và fixture** | Dataset schema version, test seed, clock/timezone | Test đỗ giả hoặc lỗi không tái hiện khi dữ liệu/locale khác. |

Cần phân biệt **compatibility** (có hoạt động với nhau không) với **reproducibility** (có chạy lại được cùng điều kiện không). Khóa PostgreSQL tại cùng bản vá không tự động bảo đảm JDBC driver, migration và SQL đều tương thích. Ngược lại, một phiên bản mới hơn vẫn có thể tương thích về giao thức nhưng khiến test khó tái tạo nếu nó thay đổi giữa hai lần chạy mà không được ghi nhận.

### 2.1. Ba câu hỏi trước khi chọn phiên bản

1. **Production đang dùng gì và sẽ nâng cấp lên gì?** Baseline nên bám theo phiên bản và tính năng thật sự cần tương thích, đồng thời có kế hoạch kiểm tra phiên bản đích.
2. **Điểm rủi ro nằm ở đâu?** Nếu SQL dùng JSONB, index đặc thù PostgreSQL, không nên thay PostgreSQL bằng H2 chỉ để chạy nhanh. Nếu producer dùng tính năng mới của Kafka, cần chọn broker hỗ trợ tính năng đó.
3. **Ai kiểm soát được phiên bản?** Ta có thể khóa container DB/broker trong test; với SaaS thanh toán, có thể chỉ kiểm soát phiên bản API và dữ liệu stub, không kiểm soát ngày triển khai server của nhà cung cấp.

## 3. Quản lý một danh mục phiên bản có thể kiểm chứng

Một nhóm có thể dùng bảng dưới đây ngay trong tài liệu kiến trúc/test plan hoặc manifest cấu hình đã quản lý trong repository. Bảng là **ví dụ minh họa**, không khẳng định đây là bộ phiên bản mới nhất hoặc phù hợp mọi dự án:

| Phụ thuộc | Baseline kiểm thử (ví dụ) | Cần ghi thêm | Kiểu kiểm thử trọng tâm |
| --- | --- | --- | --- |
| PostgreSQL | `postgres:16.4` | JDBC driver, migration level, extension, timezone, isolation | Query, mapping, constraint, transaction, migration. |
| Kafka | `confluentinc/cp-kafka:7.6.1` | Kafka client, protocol, serialization/schema, số partition | Publish/consume, key/header, retry, redelivery. |
| Redis | `redis:7.2.5` | Redis client, ACL, TTL/eviction, standalone/cluster | Cache round trip, expiration, invalidation. |
| Dịch vụ HTTP phụ trợ | WireMock cố định theo dependency của dự án | API contract version, fixture/stub revision, auth/TLS mode | Request/response mapping, lỗi `429`/`500`, timeout. |
| Database schema | Migration hiện hành của commit | Trạng thái migration đã apply và checksum | Khởi tạo DB trống, migrate và CRUD. |

Các tag là bản phát hành **mẫu để minh họa cách pin**; trước khi dùng trong dự án thật phải kiểm tra tag tồn tại, image phù hợp kiến trúc CPU, phạm vi hỗ trợ và khả năng tương thích với dependency đang quản lý. Không nên copy một bản vá chỉ vì thấy trong tài liệu học.

Nên lưu danh mục phiên bản trong **một nguồn sự thật** do repository quản lý: ví dụ các biến cấu hình image có tên rõ ràng, dependency management/BOM cho Java, và tài liệu mapping giữa baseline test với production. Tránh định nghĩa cùng một phiên bản ở nhiều chỗ rồi nâng cấp sót một chỗ.

### 3.1. Tag, digest và thay đổi ngầm

Ví dụ:

```text
postgres:latest                     # Trôi theo thời gian; tránh cho baseline CI.
postgres:16                         # Khóa major, minor/patch có thể dịch chuyển.
postgres:16.4                       # Rõ release hơn, nhưng tag vẫn có thể bị repush.
postgres:16.4@sha256:<digest-thật>  # Khóa đúng nội dung image sau khi đã xác minh digest.
```

`<digest-thật>` là **chỗ điền minh họa**, không phải giá trị chạy được. Digest SHA-256 phải lấy từ registry/manifest của image được chọn. Một tag “cố định” có thể vẫn được nhà phát hành build lại; digest mang lại tính bất biến mạnh hơn. Nếu chọn pin digest cho CI, phải có lịch cập nhật chủ động để nhận bản vá bảo mật và kiểm thử tác động của chúng.

Phân biệt pin image với pin **dữ liệu**: cùng một image nhưng database volume còn lại từ lần chạy trước có thể chứa schema và bản ghi khác. Với integration test cần tái hiện, trạng thái ban đầu phải được kiểm soát qua migration/fixture/reset, không chỉ qua image tag.

### 3.2. Không nhầm image version với protocol version

`confluentinc/cp-kafka:7.6.1` là phiên bản **phân phối container Confluent Platform** trong ví dụ, không có nghĩa broker Apache Kafka mang đúng số phiên bản `7.6.1`. Broker, client protocol, schema registry và các service liên quan cần được ghi nhận theo version tương ứng của chúng. Tương tự, tên image Redis không tự mô tả phiên bản Lettuce/Jedis được nạp trong JVM.

## 4. Database: đồng bộ engine, driver và migration

### 4.1. Những khác biệt thường làm test xanh nhưng production lỗi

- **Sai database engine:** H2 có thể chấp nhận một kiểu SQL hoặc transaction khác PostgreSQL. Test ghi/đọc trên H2 không chứng minh query PostgreSQL đúng.
- **Lệch major/minor:** câu lệnh SQL, extension, collation, behavior của query planner hay cấu hình có thể khác theo phiên bản.
- **Schema không đồng bộ:** test để Hibernate tự sinh bảng (`ddl-auto=create`), trong khi production chạy migration thật; thiếu index, constraint hoặc cột không được phát hiện.
- **Driver/JPA khác:** Hibernate dialect, mapping timestamp/timezone, enum, array và kiểu JSON có thể hoạt động khác.
- **Khác cấu hình:** timezone, encoding, isolation level, connection pool và quyền DB user ảnh hưởng tính đúng và lỗi.
- **Trạng thái còn sót:** migration đã apply trong volume cũ nhưng fresh database CI không apply thành công.

Với integration test của persistence, nên dùng **cùng họ DB engine** và schema được xây dựng bằng migration như môi trường triển khai. Khi migration là một phần yêu cầu, phải thử từ database trống và cả đường nâng cấp từ schema đang sử dụng, chứ không chỉ kiểm tra dữ liệu đã được tạo sẵn.

### 4.2. Kiểm chứng migration theo hai đường

| Bài kiểm tra | Given | When | Then |
| --- | --- | --- | --- |
| **Fresh installation** | Database mới rỗng | Chạy đầy đủ Flyway/Liquibase migration | Schema tạo thành công, constraints/indexes có mặt, repository query chạy. |
| **Upgrade migration** | Snapshot/schema từ phiên bản ứng dụng được hỗ trợ | Apply migration mới | Dữ liệu cũ được bảo toàn, truy vấn mới hoạt động, migration không phá contract. |
| **Backward-compatibility window** | Các version ứng dụng cũ/mới cùng chạy trong khoảng triển khai cuốn chiếu (nếu có) | Nâng schema theo chiến lược expand/contract | Cả hai version cùng đọc/ghi trong giai đoạn chuyển tiếp theo thiết kế. |

Test tạo schema mới hoàn toàn không thay cho test nâng cấp có dữ liệu thực tế. Ví dụ thêm cột `NOT NULL` thiếu default có thể thành công với bảng rỗng nhưng thất bại khi bảng production chứa hàng cũ.

### 4.3. Transaction: kiểm tra đúng ranh giới

Spring `@Transactional` trên method test thường khiến dữ liệu thử rollback sau test, nhưng không tự chứng minh service đã commit trong request HTTP thật. Với `@SpringBootTest(webEnvironment = RANDOM_PORT)`, request HTTP chạy ở luồng server khác; transaction của test không tự bao trùm ghi dữ liệu ở server. Nếu mục tiêu là kiểm chứng commit/rollback, dùng request và phép đọc DB **sau** khi transaction nghiệp vụ kết thúc, hoặc dùng test điều khiển transaction rõ ràng.

Định danh fixture duy nhất giúp query không nhầm với dữ liệu còn sót và giảm xung đột khi chạy song song.

## 5. Broker: version server chưa đủ, phải xét client và contract sự kiện

Với Kafka hoặc RabbitMQ, thứ cần tương thích không chỉ là “client kết nối được”:

| Lớp | Câu hỏi cần xác minh |
| --- | --- |
| **Broker runtime** | Broker image và cấu hình bật/tắt tính năng nào, topology mấy node, cơ chế quorum/replication? |
| **Client compatibility** | Version client producer/consumer có hỗ trợ broker và protocol cần dùng không? |
| **Topic/queue metadata** | Partition, replication, retention, dead-letter policy, routing key có đúng không? |
| **Message contract** | Key, headers, JSON/Avro/Protobuf schema version, field optional/default có tương thích không? |
| **Delivery semantics** | Ack/commit offset, redelivery, retry, idempotency, dead-letter có đúng trong tình huống được thử không? |
| **Security/network** | SASL/SSL, ACL, bootstrap server, advertised listeners có tương thích môi trường không? |

Một lần `KafkaTemplate.send(...).get()` thành công chỉ chứng minh gửi được theo ack cấu hình của producer; nó chưa chứng minh consumer đã xử lý đúng hoặc tác dụng phụ nghiệp vụ được commit. Để kiểm tra consumer, phải quan sát kết quả mà consumer tạo ra sau khi message được gửi.

### 5.1. Vì sao test broker đơn node vẫn có ích nhưng có giới hạn?

Testcontainers thường cung cấp broker đơn giản để test giao thức, serializer, listener và xử lý message. Tuy nhiên, broker một node không tái hiện failover, mất quorum, leader election hoặc hành vi khi nhiều partition/nhiều consumer cùng tải. Các rủi ro này cần bài test riêng với topology phù hợp hoặc kiểm thử trong môi trường staging.

Với **RabbitMQ**, còn phải ghi version plugin, exchanges, bindings, queue arguments và chính sách dead-letter/quorum; với **Kafka**, cần ghi event schema, topic configuration, broker/client và cách commit offset. Không được coi hai hệ là tương đương chỉ vì đều gọi là “message broker”.

### 5.2. Kiểm thử tính tương thích khi nâng cấp broker

Một kế hoạch tối thiểu:

1. Chạy suite producer/consumer trên **broker baseline**.
2. Chạy lại trên **broker phiên bản đích**, giữ nguyên application commit và event fixtures.
3. Kiểm tra message cũ còn đọc được bởi consumer mới; nếu hỗ trợ triển khai cuốn chiếu, kiểm tra trường hợp producer/consumer khác phiên bản.
4. Với những thay đổi lớn về protocol, schema, auth hoặc topology, bổ sung tình huống retry/redelivery và lỗi mạng.

Nếu bản nâng cấp làm test đỏ, kết quả có ý nghĩa vì **chỉ một trục phiên bản thay đổi**. Không nên đồng thời thay broker, Redis, PostgreSQL và Spring Boot trong một phép thử tương thích duy nhất rồi mong xác định nguyên nhân chính xác.

## 6. Cache: phiên bản Redis, TTL và topology có thể thay đổi kết quả

Cache thường bị coi là phụ thuộc “phụ” nên được thay bằng in-memory map ở mọi test. Điều đó bỏ sót các lỗi đặc trưng của Redis:

- Serializer sai khiến dữ liệu đọc ra khác kiểu/encoding đã ghi.
- Key prefix hoặc namespace làm hai test/service dùng trùng key.
- TTL tính theo đơn vị khác, expire sớm/muộn so với yêu cầu.
- Eviction policy, memory limit, transaction hoặc Lua script hành xử khác.
- ACL/auth, TLS, Sentinel/Cluster hoặc cơ chế connection pool chỉ hỏng khi chạy thực.
- Redis server và client (Lettuce/Jedis) khác version dẫn tới command không hỗ trợ.

**Chọn ranh giới theo yêu cầu:** nếu test chỉ cần logic nghiệp vụ khi cache hit/miss, fake cache có thể đủ. Nếu yêu cầu là “đối tượng được serialize, set TTL và lấy lại bằng Redis thật”, dùng Redis container và assert giá trị/TTL. Test với Redis standalone không chứng minh khả năng hoạt động khi failover của Redis Cluster hoặc Sentinel.

### 6.1. Không kiểm tra TTL bằng giấc ngủ cứng tùy tiện

```text
Mục tiêu: key được tạo với TTL 60 giây.
Test mạnh: ghi key → đọc TTL từ Redis → assert TTL thuộc khoảng hợp lý
           (không âm, không lớn hơn ngưỡng cấu hình và có dung sai).
Test dễ flaky: Thread.sleep(60000) → assert key không còn tồn tại.
```

Đồng hồ chạy và scheduler phụ thuộc môi trường. Nếu cần kiểm tra **hành vi sau khi hết hạn**, tách test riêng có TTL rất ngắn, chờ theo điều kiện với timeout hữu hạn và một khoảng dung sai hợp lý. Không kiểm tra chính xác tuyệt đối số mili giây trong CI.

## 7. Dịch vụ phụ trợ HTTP: khóa contract và cách mô phỏng, không chỉ khóa URL

Đối với dịch vụ thanh toán, email, tìm kiếm hoặc identity provider, thường có ba cấp độ:

| Cấp độ | Có thể kiểm soát phiên bản gì? | Bằng chứng nhận được |
| --- | --- | --- |
| **HTTP stub** (ví dụ WireMock) | Version WireMock, tập mapping, fixture response, contract version giả lập | Ứng dụng tạo request và xử lý những response đã dựng đúng theo assertion. |
| **Provider sandbox/test account** | API version, client library, credentials, cấu hình của sandbox trong phạm vi nhà cung cấp cho phép | Tương thích thực tế với môi trường thử nghiệm của provider tại thời điểm chạy. |
| **Production dependency** | Thường chỉ cấu hình/client/API version công bố, không kiểm soát server deployment | Cần quan sát thực tế, contract monitoring, canary và vận hành khi tích hợp thay đổi. |

Ví dụ, để test client thanh toán:

```text
Given: provider stub nhận POST /v2/payments và trả HTTP 429 + Retry-After.
When:  payment client gọi API.
Then:  request có Authorization/Idempotency-Key như contract;
       retry/backoff hoặc exception mapping đúng yêu cầu.
```

Test này chứng minh cách **ứng dụng phản ứng với mô phỏng**, không chứng minh provider thực đang chấp nhận request. Vì vậy cần ghi rõ version OpenAPI/schema, fixture và quy tắc auth/header dùng trong stub; kiểm tra định kỳ với sandbox khi contract hoặc client đổi.

### 7.1. Không pin được provider thật thì xử lý thế nào?

- **Pin phần mình sở hữu:** API version header, client SDK version, schema và test fixture.
- **Theo dõi thay đổi của provider:** deprecation, version negotiation, chính sách retry/rate limit và thông báo breaking change.
- **Tách test có mạng bên ngoài khỏi baseline CI quan trọng:** sandbox có thể timeout hoặc rate limit, làm suite không ổn định dù mã không lỗi. Chạy theo lịch hoặc pipeline riêng với tiêu chí thất bại và quyền truy cập rõ ràng.
- **Giữ tình huống lỗi tại stub:** mô phỏng timeout, `401`/`403`, `429`, `500`, JSON lỗi, empty body; điều này cho phép test deterministic mà không phụ thuộc nhà cung cấp lúc đó.

## 8. Dùng Testcontainers để cấp đúng phiên bản phụ thuộc cho Spring TestContext

Testcontainers khởi chạy container thật nhưng **không tự lựa chọn phiên bản phù hợp cho dự án**. Nhóm phải chỉ định image, điều khiển cấu hình và xác minh rằng Spring trỏ vào container vừa tạo.

Sơ đồ dòng kết nối:

```mermaid
flowchart TD
    T["JUnit 5 + @Testcontainers"] --> P["PostgreSQL image đã chọn"]
    T --> R["Redis image đã chọn"]
    T --> K["Kafka image đã chọn khi cần"]
    P --> DP["@DynamicPropertySource"]
    R --> DP
    K --> DP
    DP --> SC["Spring TestContext / Application"]
    SC --> Q["Integration test assertions"]
```

### 8.1. Ví dụ cấu hình PostgreSQL và Redis qua container

Ví dụ sau dùng Spring Boot test, JUnit Jupiter và Testcontainers. Các tag là **giá trị minh họa có chủ đích**, cần được dự án kiểm tra và quản lý tập trung trước khi sử dụng. App giả định có Spring JDBC và Redis auto-configuration; hai phép thử chỉ kiểm tra khả năng kết nối/round-trip phụ thuộc, chưa xác minh một use case nghiệp vụ:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest
@Testcontainers
class DependencySmokeIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>(
                    DockerImageName.parse("postgres:16.4")
            );

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7.2.5")
            ).withExposedPorts(6379);

    @DynamicPropertySource
    static void configureDependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.data.redis.host", redis::getHost);
        registry.add("spring.data.redis.port",
                () -> redis.getMappedPort(6379));
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redisTemplate;

    @Test
    void postgresConnectionExecutesRealSql() {
        Integer result = jdbc.queryForObject(
                "select 1", Integer.class
        );
        assertThat(result).isEqualTo(1);
    }

    @Test
    void redisConnectionWritesAndReadsKey() {
        String key = "it:dependency:" + UUID.randomUUID();
        try {
            redisTemplate.opsForValue().set(
                    key, "ok", Duration.ofSeconds(30)
            );
            assertThat(redisTemplate.opsForValue().get(key))
                    .isEqualTo("ok");
        } finally {
            redisTemplate.delete(key);
        }
    }
}
```

Các container được đánh dấu `@Container` và có lifecycle do JUnit extension quản lý; `@DynamicPropertySource` cung cấp địa chỉ/port động cho Spring TestContext. Việc dùng `getMappedPort(6379)` giúp code không phụ thuộc cổng cố định trên máy host hoặc CI. Khi chạy container ở một Docker host từ xa hoặc có môi trường mạng đặc biệt, phải dùng chính địa chỉ/port do Testcontainers cung cấp.

Đoạn trích cần các dependency test phù hợp: `spring-boot-starter-test`, `spring-boot-starter-data-jpa` hoặc JDBC starter nếu sử dụng `JdbcTemplate`, `spring-boot-starter-data-redis`, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter/PostgreSQL và Docker khả dụng. Nếu ứng dụng có bean phụ thuộc Kafka hay HTTP client bắt buộc khi khởi tạo context, phải cấp những dependency ấy hoặc thu hẹp test slice phù hợp.

**Điểm cần hiểu:** test trên chứng minh SQL `select 1` chạy trên datasource được cấu hình và Redis có thể ghi/đọc key. Nó **chưa** chứng minh migration đúng, transaction commit, Redis eviction theo tải hoặc luồng HTTP → service → database hoạt động. Mỗi yêu cầu đó cần test có assertion phù hợp.

### 8.2. Kafka và các container khác

Với Kafka, nên dùng loại container tích hợp Kafka được **phiên bản Testcontainers đang dùng** hỗ trợ (chẳng hạn container dành cho Apache Kafka hoặc Confluent Kafka) và image tương ứng. Kết nối được truyền vào `spring.kafka.bootstrap-servers`, ví dụ:

```java
// Giả sử kafka là container được tạo bằng module Kafka tương thích
// và có phương thức getBootstrapServers().
@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
    );
}
```

Đây là **mẫu cấu hình**, không phải class đầy đủ có thể biên dịch độc lập; phải khai báo `kafka` với class và image được module Testcontainers/Kafka sử dụng hỗ trợ. Tên package/API container có thể khác giữa các phiên bản Testcontainers, vì vậy cần lấy theo BOM và tài liệu chính thức của version đã chọn.

Không hard-code `localhost:9092` khi không biết Kafka được map ra cổng nào. Với Kafka, advertised listeners và bootstrap address đặc biệt quan trọng: client có thể kết nối bootstrap ban đầu nhưng lỗi khi nhận metadata và truy cập broker address không thể định tuyến.

### 8.3. Đừng dùng reuse của container để che trạng thái dùng chung

Việc tái sử dụng container giúp giảm thời gian khởi động, nhưng **không tự cô lập dữ liệu**. Nếu cho test dùng chung database/schema/topic hoặc Redis key, suite có thể phụ thuộc thứ tự và làm CI đỏ ngẫu nhiên. Lựa chọn cần phù hợp mức cô lập:

- Container theo test class hoặc nhóm test với data reset rõ ràng.
- Schema/database riêng, ID/namespace/topic riêng khi chạy song song.
- Migration chạy nhất quán trước khi fixture được đưa vào.
- Không dựa vào trạng thái volume hoặc container cũ để làm test đỗ.
- Log/diagnostic gắn với test để nhận biết container nào phục vụ phiên chạy.

## 9. Đồng bộ phiên bản Java dependency và runtime services

Quản lý Docker image mà bỏ qua dependency Java vẫn gây lệch môi trường. Ví dụ nâng Spring Boot có thể thay đổi JDBC driver, Hibernate, Spring Kafka, Lettuce hoặc Testcontainers được quản lý bởi dependency BOM. Những thay đổi này có thể làm test khác hành vi dù image không đổi.

Một phương án triển khai ổn định:

1. **Chọn một nguồn quản lý dependency Java**: ví dụ Spring Boot dependency management/BOM, hoặc BOM riêng có quy tắc override rõ ràng.
2. **Khóa release được phép dùng**: tránh dynamic dependency như `1.+`, `latest.release` hoặc version range không kiểm soát trong baseline CI.
3. **Ghi nhận resolved dependencies** bằng báo cáo dependency/lockfile khi toolchain hỗ trợ; ưu tiên xác minh artifact checksum và nguồn cung cấp đáng tin.
4. **Kiểm tra bộ ba client–framework–server** trong compatibility matrix của nhà phát hành, đặc biệt khi nâng major.
5. **Thay từng trục có chủ đích** và chạy bộ test liên quan trước khi thay đồng loạt.

Ví dụ thay đổi từ Spring Boot A sang B nhưng giữ Redis image có thể vẫn tác động đến serializer vì Redis client/Spring Data đã đổi. Ghi cả **image version lẫn resolved dependency version** trong log/build artifact sẽ giúp truy nguyên failure.

## 10. Thiết kế ma trận tương thích cho CI mà không làm pipeline quá tải

Không nên thử mọi tổ hợp của DB × broker × cache × framework trong mỗi commit. Số tổ hợp tăng theo cấp số nhân và sẽ tạo suite chậm, khó chẩn đoán. Chia bài kiểm tra thành các mức có mục tiêu:

| Pipeline | Phiên bản chạy | Mục tiêu | Khi nào chạy |
| --- | --- | --- | --- |
| **Baseline integration** | Bộ phiên bản cố định, đã được nhóm hỗ trợ | Bắt hồi quy application nhanh, tái hiện được | Mỗi PR/commit quan trọng. |
| **Upgrade candidate** | Chỉ thay một dependency từ baseline sang version đích | Phát hiện bất tương thích do nâng cấp | Khi đề xuất nâng cấp hoặc theo lịch. |
| **Version boundary** | Những tổ hợp cũ/mới cần hỗ trợ theo rollout | Kiểm tra data/schema/protocol tương thích trong giai đoạn chuyển tiếp | Trước major upgrade hoặc rollout cuốn chiếu. |
| **Topology/resilience** | Cluster, network fault, failover gần tình huống vận hành | Thử rủi ro không xuất hiện với single-node container | Theo kế hoạch chuyên biệt, không nhất thiết mọi PR. |
| **External sandbox** | API version/sandbox provider thực | Kiểm tra contract ngoài hệ thống do mình quản lý | Khi contract thay đổi, trước release hoặc định kỳ. |

Ví dụ muốn nâng PostgreSQL từ baseline A lên B:

```text
Build A: application commit X + JDBC driver Y + PostgreSQL A
Build B: application commit X + JDBC driver Y + PostgreSQL B

So sánh:
  - migration fresh/upgrade
  - repository query, mapping, constraint
  - transaction/rollback
  - latency cơ bản nếu có yêu cầu

Chỉ sau khi hiểu kết quả mới đổi driver/framework (nếu cần).
```

Mô hình này giúp xác định thay đổi version nào gây lỗi. Khi một nâng cấp **bắt buộc** phải thay đồng thời nhiều thành phần (ví dụ protocol mới yêu cầu client mới), ghi rõ **cặp tương thích** và chạy thêm kiểm thử migration/cross-version; không giả định mọi trục luôn nâng độc lập được.

### 10.1. Một integration test CI có thể tái hiện cần những gì?

Checklist môi trường:

- **Image rõ:** tag cố định; digest nếu cần bất biến mạnh, có quy trình nâng cấp.
- **Thư viện rõ:** version/BOM resolved, lock/checksum khi có.
- **Schema rõ:** migration áp dụng từ database sạch và phiên bản schema đã kiểm tra.
- **Cấu hình rõ:** timezone, locale, port map động, feature flags, isolation, profile.
- **Fixture rõ:** seed tự tạo, ID duy nhất, clock điều khiển được khi cần, không phụ thuộc dữ liệu còn sót.
- **Startup rõ:** chờ dependency thật sẵn sàng, không dùng `Thread.sleep(10000)` như bảo đảm chung.
- **Dọn dữ liệu rõ:** rollback/cleanup/schema isolation, tương thích chạy song song.
- **Logs rõ:** mỗi thất bại có container logs, correlation ID, ứng dụng commit và danh mục phiên bản.

Thông tin trên nên xuất hiện trong artifact/báo cáo CI của job thất bại. Không cần đổ secrets vào logs; chỉ ghi metadata không nhạy cảm như tên image, digest, client version, migration level, profile và thời điểm thực thi.

## 11. Cách phân tích một lỗi môi trường theo triệu chứng

| Triệu chứng | Kiểm tra trước | Nhóm nguyên nhân thường gặp |
| --- | --- | --- |
| PostgreSQL báo “relation/column does not exist” | Migration level, schema hiện hành, datasource thực tế | Chưa chạy migration, test trỏ DB sai, schema drift. |
| SQL chạy trên H2 nhưng thất bại trên PostgreSQL | DB engine/config, SQL dialect, kiểu dữ liệu | Test double không đại diện DB production. |
| Kafka producer kết nối được nhưng consumer không thấy event | Bootstrap/advertised listener, topic, group, serializer | Sai broker address, schema mismatch, ACL hoặc consumer chưa subscribe. |
| Redis ghi được nhưng đọc ra object sai | Client serializer và object schema | Thay version serializer, key prefix hoặc kiểu dữ liệu. |
| TTL test đỏ ngẫu nhiên | TTL config, clock, tải CI, timeout | Assertion thời gian quá chặt, chờ cố định, key bị test khác đụng. |
| HTTP client trả `404`/`400` sau nâng cấp | API version, URL path, header, fixture stub | Contract thay đổi hoặc client mapping sai. |
| Chỉ CI thất bại khi local xanh | Docker image digest, architecture, mapped port, startup logs | Tag drift, platform khác, readiness/tài nguyên/port hard-code. |
| Test lỗi sau nâng Spring Boot | Resolved JDBC/Kafka/Redis/Testcontainers dependencies | Auto-config/client behavior thay đổi dù service image giữ nguyên. |

Nên phân tích bằng **thông tin phiên bản thực tế đã chạy**, không chỉ nhìn các tag trong file cấu hình. Một container cũ, cache image local hoặc profile khác có thể khiến runtime khác dự kiến. Hãy lấy thông tin version từ DB/broker/client hoặc metadata container khi cần chẩn đoán.

## 12. Quy trình nâng cấp có kiểm soát

Giả sử nhóm muốn đổi Redis server hoặc PostgreSQL minor version. Một quy trình vừa đủ:

1. **Xác định đích nâng cấp.** Ghi version cũ, version mới, ràng buộc client/framework và lý do nâng cấp; kiểm tra tương thích từ tài liệu nhà phát hành.
2. **Ghi baseline.** Chạy suite trên version hiện tại, lưu commit, image, migration level và kết quả.
3. **Thay đổi phiên bản có chủ đích.** Ưu tiên một phụ thuộc/một ranh giới; dùng tag/digest được xác minh.
4. **Chạy test sát rủi ro.** DB: schema/query/transaction; broker: producer/consumer/schema/redelivery; cache: serialization/TTL; HTTP provider: request/error contract.
5. **Kiểm tra đường nâng cấp dữ liệu.** Với DB và các hệ stateful, thử dữ liệu/schema đang dùng, không chỉ fresh install.
6. **Chạy suite component flow có liên quan.** Xác minh ứng dụng vẫn thực sự phối hợp với dependency mới.
7. **Đánh giá phát hành.** Ghi thay đổi, kết quả, giới hạn và phương án quay lại tương thích. Chỉ cập nhật baseline chính sau khi các điều kiện chấp nhận đã đạt.

Nếu có rolling deployment, cần thử khoảng thời gian tồn tại đồng thời các version ứng dụng hoặc schema. Một migration “đúng khi đã lên phiên bản mới hoàn toàn” vẫn có thể gây downtime nếu phá tương thích với instance cũ còn đang phục vụ traffic.

### 12.1. Sai lầm phổ biến cần tránh

**Dùng `latest` cho CI để luôn mới.** Có thể khiến cùng commit chạy với image khác ở thời điểm khác nhau, khó tái hiện. Muốn phát hiện bản mới, tạo job nâng cấp có chủ đích.

**Chỉ khóa Docker image, bỏ qua migration.** Hai DB cùng version nhưng schema khác vẫn cho kết quả khác. Migration/fixture phải được quản lý như một phần của trạng thái môi trường.

**Cho rằng Testcontainers luôn giống production.** Container thật giúp kiểm thử protocol/query hơn fake, nhưng topology một node, dataset nhỏ, tài nguyên và bảo mật khác production. Ghi giới hạn rõ.

**Đổi đồng thời nhiều dependency rồi mới chạy test.** Khi lỗi, rất khó xác định nguyên nhân. Chia nâng cấp theo nhóm rủi ro hoặc ghi ràng buộc bắt buộc phải nâng cùng nhau.

**Dựa vào trạng thái còn sót của test khác.** Cùng version vẫn có thể flaky vì fixture/shared cache/topic. Dùng dữ liệu độc lập và reset có kiểm soát.

**Chỉ kiểm tra service khởi động.** Một container “healthy” không chứng minh serializer, migration, consumer hay nghiệp vụ đúng. Cần assertion tác dụng thật ở từng ranh giới.

## 13. Bài tập thực hành: chẩn đoán thất bại khi nâng phiên bản

### Tình huống A — Database

Ứng dụng dùng PostgreSQL, nhưng test local chạy H2. Sau khi thêm query với `ON CONFLICT`, unit test và integration test H2 vẫn xanh, CI với PostgreSQL báo lỗi.

**Câu hỏi:** cần thay đổi điều gì trong môi trường test?

**Gợi ý:** chọn PostgreSQL container phiên bản baseline phù hợp sản phẩm; chạy migration thật; viết test repository/adapter chứa query `ON CONFLICT` và assert bản ghi/constraint. Kiểm tra JDBC driver và query thật, tránh suy luận từ H2.

### Tình huống B — Kafka

Producer test xanh sau khi nâng Kafka client, nhưng consumer trên broker môi trường thử nghiệm không deserialize được message mới.

**Câu hỏi:** có đủ khi khóa broker image không?

**Gợi ý:** chưa đủ. Cần ghi version của producer/consumer client và schema event; thử một message cũ với consumer mới, một message mới với consumer đang được hỗ trợ, cùng các cấu hình serializer, headers và schema registry nếu có.

### Tình huống C — Redis

Một job CI đôi khi thất bại vì cache key `order:123` chứa dữ liệu từ bài test khác; thay Redis image không sửa được.

**Câu hỏi:** vấn đề là version hay isolation?

**Gợi ý:** vấn đề chính là cô lập trạng thái. Dùng prefix/ID riêng cho test và cleanup có giới hạn; nếu suite dùng chung container, thiết kế namespace hoặc database tách biệt theo khả năng Redis deployment và môi trường.

### Tình huống D — Dịch vụ thanh toán

WireMock vẫn trả `200` cho endpoint cũ, nhưng provider sandbox yêu cầu header version mới và trả `400`.

**Câu hỏi:** làm sao tránh CI xanh sai nghĩa?

**Gợi ý:** cập nhật và quản lý contract version/fixture của stub, kiểm tra header bắt buộc ở adapter-focused test, bổ sung sandbox contract test định kỳ; phát biểu rõ một test với stub chứng minh điều gì.

### Bài tập tổng hợp

Thiết kế một “compatibility record” cho một lần chạy integration test với các trường: application commit, Spring Boot/Testcontainers version, PostgreSQL image và migration level, Kafka broker/client và event schema, Redis image/client, HTTP API contract và fixture revision. Viết hai test riêng: một test xác minh PostgreSQL migration trên database mới và một test xác minh message `OrderCreated` được consumer xử lý với broker trong phạm vi đã chọn. Hãy chỉ ra phần nào được pin, phần nào chỉ được mô phỏng và phần nào vẫn phải kiểm tra ngoài CI.

## Kết luận

Quản lý phiên bản dependency trong integration test là quản lý **một hệ điều kiện thực thi có thể tái hiện**: runtime image, client/framework, schema, giao thức, cấu hình và dữ liệu. PostgreSQL cần đồng bộ engine–driver–migration; Kafka cần xét broker–client–event contract; Redis cần xét server–client–serializer–TTL/topology; dịch vụ HTTP bên ngoài cần quản lý API contract và giới hạn của stub/sandbox. Khi baseline được khóa rõ, nâng cấp được thử có chủ đích và các tình huống kiểm tra quan sát đúng ranh giới tích hợp, CI cung cấp bằng chứng đáng tin cậy hơn và lỗi phiên bản có thể được truy nguyên nhanh hơn.
